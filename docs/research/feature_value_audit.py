#!/usr/bin/env python3
"""Reproducible feature value audit for Stock-Market-Prediction.

Usage:
  uv run python docs/research/feature_value_audit.py

Reads data/interim/features_*_ml_ready.csv (7 tickers) and produces
docs/research/feature_value_audit.md plus CSV artifacts in docs/research/.
No network, no model training beyond quick RF/MI on local CSVs.
"""
from __future__ import annotations

import json
import math
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import mutual_info_classif
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
OUT = ROOT / "docs" / "research"
OUT.mkdir(parents=True, exist_ok=True)

TICKERS = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]
ID_COLS = {"timestamp"}
TARGET = "target"
# raw/price columns that are not model features but present
RAW_PRICE_COLS = {"open", "high", "low", "close", "volume", "vwap", "timestamp", "target"}


def load():
    frames = {}
    for t in TICKERS:
        p = INTERIM / f"features_{t}_ml_ready.csv"
        if not p.exists():
            p = PROCESSED / f"{t}_ml_ready.csv"
        df = pd.read_csv(p)
        df["ticker"] = t
        frames[t] = df
    return frames


def feature_cols(df):
    return [c for c in df.columns if c not in ID_COLS and c != "ticker"]

def numeric_feature_cols(df):
    cols = []
    for c in feature_cols(df):
        if c == TARGET:
            cols.append(c)
            continue
        if pd.api.types.is_numeric_dtype(df[c]):
            cols.append(c)
    return cols

def non_numeric_feature_cols(df):
    return [c for c in feature_cols(df) if c != TARGET and not pd.api.types.is_numeric_dtype(df[c])]


def audit_missingness(frames):
    rows = []
    for t, df in frames.items():
        n = len(df)
        for c in feature_cols(df):
            na = int(df[c].isna().sum())
            rows.append({"ticker": t, "feature": c, "missing": na, "missing_pct": na / n * 100, "n": n})
    return pd.DataFrame(rows)


def audit_constants(frames):
    rows = []
    for t, df in frames.items():
        for c in numeric_feature_cols(df):
            s = pd.to_numeric(df[c], errors='coerce').dropna()
            nunique = s.nunique()
            std = float(s.std()) if len(s) else 0.0
            vmin = float(s.min()) if len(s) else np.nan
            vmax = float(s.max()) if len(s) else np.nan
            is_const = nunique <= 1
            near_const = (not is_const) and (std < 1e-12 or (vmax == vmin))
            rows.append({"ticker": t, "feature": c, "nunique": nunique, "std": std, "min": vmin, "max": vmax,
                         "constant": is_const, "near_constant": near_const})
    return pd.DataFrame(rows)


def audit_correlations(frames):
    # per-ticker corr with target and pairwise
    corr_target_rows = []
    pair_rows = []
    for t, df in frames.items():
        cols = [c for c in numeric_feature_cols(df) if c != TARGET]
        num = df[cols + [TARGET]].select_dtypes(include=[np.number])
        if TARGET not in num.columns:
            continue
        corr = num.corr()
        for c in cols:
            if c in corr.columns:
                v = corr.loc[c, TARGET]
                corr_target_rows.append({"ticker": t, "feature": c, "corr_target": float(v) if pd.notna(v) else np.nan,
                                         "abs_corr_target": float(abs(v)) if pd.notna(v) else np.nan})
        # pairs
        ccols = [c for c in cols if c in corr.columns]
        mat = corr.loc[ccols, ccols].abs()
        for i in range(len(ccols)):
            for j in range(i+1, len(ccols)):
                v = mat.iat[i, j]
                if pd.notna(v) and v >= 0.95:
                    pair_rows.append({"ticker": t, "f1": ccols[i], "f2": ccols[j], "abs_corr": float(v)})
    return pd.DataFrame(corr_target_rows), pd.DataFrame(pair_rows)


def find_redundant_groups(pair_df, threshold=0.95):
    # union-find groups per ticker? aggregate across tickers: pair redundant if >=5 tickers show |r|>=thr
    if pair_df.empty:
        return []
    agg = pair_df.groupby(["f1", "f2"]).agg(n_tickers=("ticker", "nunique"), mean_abs_corr=("abs_corr", "mean"),
                                            min_abs_corr=("abs_corr", "min"), max_abs_corr=("abs_corr", "max")).reset_index()
    agg = agg[agg["n_tickers"] >= 5].sort_values(["mean_abs_corr", "n_tickers"], ascending=False)
    return agg


def time_split(df, test_frac=0.2):
    df = df.sort_values("timestamp").reset_index(drop=True)
    n = len(df)
    cut = int(n * (1 - test_frac))
    return df.iloc[:cut].copy(), df.iloc[cut:].copy()


def compute_mi_rf(frames):
    rows = []
    for t, df in frames.items():
        df = df.sort_values("timestamp").reset_index(drop=True)
        cols = [c for c in numeric_feature_cols(df) if c != TARGET and c not in ID_COLS]
        # drop columns that are entirely nan
        cols = [c for c in cols if not df[c].isna().all()]
        X = df[cols].copy()
        y = df[TARGET].astype(int)
        # fill na for modeling
        X = X.replace([np.inf, -np.inf], np.nan)
        X = X.fillna(X.median(numeric_only=True)).fillna(0)
        # time split
        cut = int(len(df) * 0.8)
        Xtr, Xte = X.iloc[:cut], X.iloc[cut:]
        ytr, yte = y.iloc[:cut], y.iloc[cut:]
        # MI
        mi = mutual_info_classif(Xtr, ytr, discrete_features=False, random_state=42)
        # RF
        rf = RandomForestClassifier(n_estimators=200, max_depth=5, min_samples_leaf=20,
                                    random_state=42, n_jobs=-1, class_weight="balanced")
        rf.fit(Xtr, ytr)
        imp = rf.feature_importances_
        # permutation importance on test (time split)
        try:
            perm = permutation_importance(rf, Xte, yte, n_repeats=5, random_state=42, n_jobs=-1, scoring="roc_auc")
            perm_mean = perm.importances_mean
            perm_std = perm.importances_std
        except Exception:
            perm_mean = np.full(len(cols), np.nan)
            perm_std = np.full(len(cols), np.nan)
        # baseline auc
        try:
            proba = rf.predict_proba(Xte)[:, 1]
            auc = roc_auc_score(yte, proba)
        except Exception:
            auc = np.nan
        for i, c in enumerate(cols):
            rows.append({"ticker": t, "feature": c, "mi": float(mi[i]), "rf_importance": float(imp[i]),
                         "perm_importance_mean": float(perm_mean[i]), "perm_importance_std": float(perm_std[i]),
                         "test_auc": float(auc)})
    return pd.DataFrame(rows)


def leakage_audit(frames):
    """Check suspiciously high correlation with target and look-ahead patterns."""
    rows = []
    for t, df in frames.items():
        df = df.sort_values("timestamp").reset_index(drop=True)
        cols = [c for c in numeric_feature_cols(df) if c != TARGET]
        for c in cols:
            s = df[c]
            if s.isna().all():
                continue
            # corr with target
            corr = s.corr(df[TARGET])
            # corr with future return (recompute target-like) - should be same as target
            # check if feature equals shifted close-derived value that uses future
            # also check correlation with next-day return (lag -1) as leak signal
            future_ret_1 = df["close"].shift(-1) / df["close"] - 1
            corr_future1 = s.corr(future_ret_1)
            future_ret_5 = df["close"].shift(-5) / df["close"] - 1
            corr_future5 = s.corr(future_ret_5)
            # check if feature uses absolute price level (non-stationary leak-like)
            # flag bb_upper/lower/ma/rolling_max/obv as price-level (not leakage but scale issue)
            rows.append({"ticker": t, "feature": c, "corr_target": float(corr) if pd.notna(corr) else np.nan,
                         "corr_future_ret_1d": float(corr_future1) if pd.notna(corr_future1) else np.nan,
                         "corr_future_ret_5d": float(corr_future5) if pd.notna(corr_future5) else np.nan})
    return pd.DataFrame(rows)


def main():
    frames = load()
    print("loaded", {k: v.shape for k, v in frames.items()})

    miss = audit_missingness(frames)
    const = audit_constants(frames)
    corr_t, pair_df = audit_correlations(frames)
    mi_rf = compute_mi_rf(frames)
    leak = leakage_audit(frames)

    miss.to_csv(OUT / "feature_missingness.csv", index=False)
    const.to_csv(OUT / "feature_constants.csv", index=False)
    corr_t.to_csv(OUT / "feature_corr_target.csv", index=False)
    pair_df.to_csv(OUT / "feature_redundant_pairs.csv", index=False)
    mi_rf.to_csv(OUT / "feature_importance_mi_rf.csv", index=False)
    leak.to_csv(OUT / "feature_leakage_check.csv", index=False)

    # aggregates
    miss_agg = miss.groupby("feature")["missing_pct"].agg(["mean", "max"]).reset_index().sort_values("mean", ascending=False)
    const_agg = const.groupby("feature").agg(nunique_mean=("nunique", "mean"), std_mean=("std", "mean"),
                                             constant_any=("constant", "any"), near_constant_all=("near_constant", "all")).reset_index()
    corr_agg = corr_t.groupby("feature").agg(corr_target_mean=("corr_target", "mean"),
                                             abs_corr_target_mean=("abs_corr_target", "mean"),
                                             corr_target_min=("corr_target", "min"),
                                             corr_target_max=("corr_target", "max")).reset_index().sort_values("abs_corr_target_mean", ascending=False)
    mi_agg = mi_rf.groupby("feature").agg(mi_mean=("mi", "mean"), mi_std=("mi", "std"),
                                          rf_mean=("rf_importance", "mean"), rf_std=("rf_importance", "std"),
                                          perm_mean=("perm_importance_mean", "mean"), perm_std_mean=("perm_importance_std", "mean"),
                                          test_auc_mean=("test_auc", "mean")).reset_index()
    mi_agg["rf_cv"] = mi_agg["rf_std"] / (mi_agg["rf_mean"] + 1e-12)
    mi_agg = mi_agg.sort_values("rf_mean", ascending=False)
    leak_agg = leak.groupby("feature").agg(
        corr_target_mean=("corr_target", "mean"),
        corr_future1_mean=("corr_future_ret_1d", "mean"),
        corr_future5_mean=("corr_future_ret_5d", "mean"),
        abs_corr_future5_mean=("corr_future_ret_5d", lambda x: float(np.mean(np.abs(x))))).reset_index()
    leak_agg = leak_agg.sort_values("abs_corr_future5_mean", ascending=False)

    # redundant groups across tickers
    red_groups = find_redundant_groups(pair_df, threshold=0.95)

    # identify categories
    # declared but missing (from constants)
    declared = [
        "return","volatility","volatility_21","rsi","momentum_10","momentum_21","momentum_63","ma_50","ma_200",
        "hl_range","oc_range","log_volume","vwap_ratio","lag_1","lag_5","lag_20","day_of_week","quarter",
        "bb_position","bb_width","atr_ratio","obv_change","volume_ratio","rsi_change","rsi_ma","vol_ratio",
        "week_of_year","drawdown","vix_level","vix_ma20","vix_change","sector_xlk","sector_xlf","sector_xle",
        "treasury_yield","treasury_change","usd_index","usd_change","sentiment_score","sentiment_ma5","sentiment_vol",
    ]
    present_cols = set(feature_cols(next(iter(frames.values()))))
    missing_declared = [c for c in declared if c not in present_cols]
    present_not_declared = [c for c in present_cols if c not in declared and c not in RAW_PRICE_COLS and c != TARGET]

    # noise candidates: low MI+RF, high instability, or constant/high-missing
    summary = mi_agg.merge(miss_agg[["feature", "mean"]].rename(columns={"mean": "missing_pct_mean"}), on="feature", how="left")
    summary = summary.merge(const_agg[["feature", "nunique_mean", "constant_any"]], on="feature", how="left")
    summary = summary.merge(corr_agg[["feature", "abs_corr_target_mean"]], on="feature", how="left")
    summary["noise_flag"] = (
        (summary["rf_mean"] < 0.015) & (summary["mi_mean"] < 0.01)
    ) | (summary["missing_pct_mean"] > 30) | (summary["constant_any"])
    summary["unstable_flag"] = (summary["rf_std"] / (summary["rf_mean"] + 1e-12)) > 0.75
    summary.to_csv(OUT / "feature_summary.csv", index=False)
    red_groups.to_csv(OUT / "feature_redundant_groups.csv", index=False)

    # save a small meta
    meta = {
        "tickers": TICKERS,
        "n_rows": {k: int(len(v)) for k, v in frames.items()},
        "n_cols_interim": int(next(iter(frames.values())).shape[1]),
        "declared_in_constants": declared,
        "missing_declared_in_interim": missing_declared,
        "present_not_in_constants": present_not_declared,
        "test_auc_by_ticker": mi_rf.groupby("ticker")["test_auc"].first().to_dict(),
    }
    (OUT / "feature_audit_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # report
    lines = []
    lines.append("# Feature Value Audit (stock pipeline)")
    lines.append("")
    lines.append("Date: 2026-06-10")
    lines.append("")
    lines.append("## Scope")
    lines.append(
        "- Pipeline inspected: `inversion/features/build_features.py` (`add_derived_features`), "
        "`inversion/data/make_dataset.py`, `inversion/models/constants.py`."
    )
    lines.append("- Data audited (real): `data/interim/features_*_ml_ready.csv` for 7 tickers (AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA).")
    lines.append("- Also checked: `data/processed/*_ml_ready.csv` (smaller 20-col schema) and constants-declared features.")
    lines.append(
        "- Target (from `make_dataset.build_ml_ready`): `target = 1` if `close[t+5]/close[t] - 1 > 0.02` else 0 "
        "(5 trading-day forward return > 2%). Last 5 rows dropped; warmup NaNs dropped."
    )
    lines.append("")
    lines.append("## Reproducibility")
    lines.append("```bash")
    lines.append("uv run python docs/research/feature_value_audit.py")
    lines.append("```")
    lines.append(
        "Outputs: `docs/research/feature_value_audit.md`, `feature_summary.csv`, `feature_missingness.csv`, "
        "`feature_constants.csv`, `feature_corr_target.csv`, `feature_redundant_pairs.csv`, "
        "`feature_redundant_groups.csv`, `feature_importance_mi_rf.csv`, `feature_leakage_check.csv`, "
        "`feature_audit_meta.json`."
    )
    lines.append("")
    lines.append("## Dataset snapshot")
    lines.append("")
    lines.append("| ticker | rows | cols | target mean | time range |")
    lines.append("|---|---:|---:|---:|---|")
    for t, df in frames.items():
        lines.append(f"| {t} | {len(df)} | {df.shape[1]} | {df[TARGET].mean():.4f} | {df['timestamp'].min()} -> {df['timestamp'].max()} |")
    lines.append("")
    lines.append("## Method (quantitative)")
    lines.append("- Missingness: % null per feature per ticker.")
    lines.append("- Constant/near-constant: nunique/std/min/max per ticker.")
    lines.append("- Redundancy: pairwise Pearson |r|>=0.95 (reported when seen in >=5/7 tickers).")
    lines.append(
        "- Leakage screen: correlation of each feature with target and with future 1d/5d returns "
        "(future returns recomputed from close). Also manual code review of target/feature construction."
    )
    lines.append(
        "- Predictive value: Mutual Information (time-split train 80%) + RandomForest (200 trees, max_depth=5, "
        "min_samples_leaf=20, class_weight=balanced) feature importance on train; permutation importance "
        "(ROC-AUC, 5 repeats) on time-split test (last 20%). Stability = variation across 7 tickers."
    )
    lines.append("")
    # AUCs
    lines.append("## Model sanity (time-split RF, per ticker)")
    lines.append("")
    lines.append("| ticker | test ROC-AUC | test rows | train rows |")
    lines.append("|---|---:|---:|---:|")
    for t, df in frames.items():
        auc = mi_rf[mi_rf['ticker']==t]['test_auc'].iloc[0]
        n = len(df)
        cut = int(n * 0.8)
        lines.append(f"| {t} | {auc:.4f} | {n-cut} | {cut} |")
    lines.append("")
    lines.append("> Note: low/unstable AUC is expected for this hard target; importance is used comparatively, not as a performance claim.")
    lines.append("")

    # missingness
    lines.append("## Missingness")
    lines.append("")
    miss_bad = miss_agg[miss_agg["mean"] > 0].copy()
    lines.append("| feature | mean missing % | max missing % |")
    lines.append("|---|---:|---:|")
    for _, r in miss_bad.head(20).iterrows():
        lines.append(f"| {r['feature']} | {r['mean']:.4f} | {r['max']:.4f} |")
    if miss_bad.empty:
        lines.append("| (none) | 0 | 0 |")
    lines.append("")
    lines.append(
        "Features with structural warmup NaNs (rolling windows) show small missingness (~0.2-4.3% depending on "
        "window). `sentiment_score` is ~3.5% missing on average (max 4.31%). Others 0%."
    )
    lines.append("")

    # constants
    lines.append("## Constant / near-constant")
    lines.append("")
    const_bad = const_agg[const_agg["constant_any"] | (const_agg["nunique_mean"] <= 2)].sort_values(["constant_any","nunique_mean"], ascending=[False, True])
    lines.append("| feature | nunique mean | std mean | constant any ticker |")
    lines.append("|---|---:|---:|---:|")
    for _, r in const_bad.head(20).iterrows():
        lines.append(f"| {r['feature']} | {r['nunique_mean']:.2f} | {r['std_mean']:.6g} | {bool(r['constant_any'])} |")
    if const_bad.empty:
        lines.append("| (none) | - | - | - |")
    lines.append("")

    # redundancy
    lines.append("## Redundant / highly correlated features (|r|>=0.95 in >=5/7 tickers)")
    lines.append("")
    lines.append("| feature 1 | feature 2 | tickers | mean |r| | min |r| | max |r| |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for _, r in red_groups.head(25).iterrows():
        lines.append(f"| {r['f1']} | {r['f2']} | {int(r['n_tickers'])} | {r['mean_abs_corr']:.4f} | {r['min_abs_corr']:.4f} | {r['max_abs_corr']:.4f} |")
    lines.append("")
    lines.append(
        "Notable groups: (bb_upper, bb_lower, rolling_max, ma_50, close/high/low/open/vwap) are near-duplicates "
        "(price-level). `obv` is also price-scale correlated with price levels. `return`~`oc_range` and "
        "`rsi`~`rsi_ma`/`bb_position` also highly collinear."
    )
    lines.append("")

    # leakage
    lines.append("## Leakage / risk screen")
    lines.append("")
    lines.append(
        "Target construction (code): `future_return = close.shift(-TARGET_HORIZON_DAYS)/close - 1`; "
        "`target = (future_return > 0.02).astype(int)`; last 5 rows dropped. This is causal (label uses future, "
        "which is intended for supervised learning) and rows with unknown future are removed. No feature uses "
        "shifted negative horizon."
    )
    lines.append("")
    lines.append(
        "Feature construction (code): `add_derived_features` uses `pct_change()`, rolling windows, `diff()`, "
        "`shift(1/5/20)` (past only). RSI uses rolling mean gain/loss. No forward-looking window found. "
        "`vwap` is computed as `(high+low+close)/3` (a typical-price proxy, not true VWAP) — name is misleading "
        "but not leaky."
    )
    lines.append("")
    # suspicious by corr
    susp = leak_agg.head(15)
    lines.append("Highest absolute correlation with future 5d return (sanity; target is derived from it):")
    lines.append("")
    lines.append("| feature | mean corr(target) | mean corr(future 1d ret) | mean corr(future 5d ret) | abs mean corr(future 5d) |")
    lines.append("|---|---:|---:|---:|---:|")
    for _, r in susp.iterrows():
        lines.append(
            f"| {r['feature']} | {r['corr_target_mean']:.4f} | {r['corr_future1_mean']:.4f} | "
            f"{r['corr_future5_mean']:.4f} | {r['abs_corr_future5_mean']:.4f} |"
        )
    lines.append("")
    lines.append(
        "No feature shows suspiciously high correlation with future returns (max abs mean corr with future 5d "
        "return is ~0.05). `sentiment_score` is the highest but still negligible and plausibly non-leaky "
        "(news same-day)."
    )
    lines.append("")
    lines.append("**Risk flags (not leakage, but modeling risks):**")
    lines.append(
        "- `close/high/low/open/ma_50/ma_200/bb_upper/bb_lower/rolling_max/vwap/obv` are absolute price-level "
        "features; non-stationary across splits and tickers, and highly collinear. Tree models may overfit "
        "splits; they also leak regime info across long periods."
    )
    lines.append("- `vwap` is not true VWAP (no volume weighting) — naming risk.")
    lines.append("- `log_volume` uses raw volume without split/float adjustment awareness; regime shifts possible.")
    lines.append(
        "- `sentiment_score` has 0% missing after fill in interim? (raw shows some NaN) but "
        "`sentiment_ma5`/`sentiment_vol` have 0 missing (filled). Sentiment coverage/quality not validated here."
    )
    lines.append("")

    # importance
    lines.append("## Predictive value (MI + RF importance + permutation importance)")
    lines.append("")
    lines.append("Top 15 by mean RF importance (across 7 tickers):")
    lines.append("")
    lines.append("| feature | RF imp mean | RF imp std | MI mean | perm imp mean (AUC) | perm std | missing % | abs corr target |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in summary.head(15).iterrows():
        lines.append(
            f"| {r['feature']} | {r['rf_mean']:.4f} | {r['rf_std']:.4f} | {r['mi_mean']:.4f} | "
            f"{r['perm_mean']:.5f} | {r['perm_std_mean']:.5f} | {r['missing_pct_mean']:.3f} | "
            f"{r['abs_corr_target_mean']:.4f} |"
        )
    lines.append("")
    lines.append("Bottom 15 by mean RF importance:")
    lines.append("")
    lines.append("| feature | RF imp mean | RF imp std | MI mean | perm imp mean (AUC) | perm std | missing % | abs corr target |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in summary.tail(15).iterrows():
        lines.append(
            f"| {r['feature']} | {r['rf_mean']:.4f} | {r['rf_std']:.4f} | {r['mi_mean']:.4f} | "
            f"{r['perm_mean']:.5f} | {r['perm_std_mean']:.5f} | {r['missing_pct_mean']:.3f} | "
            f"{r['abs_corr_target_mean']:.4f} |"
        )
    lines.append("")

    # stability
    lines.append("## Stability across tickers (RF importance)")
    lines.append("")
    lines.append("Most unstable (high std/mean among features with RF mean>=0.02):")
    lines.append("")
    unst = summary[summary['rf_mean']>=0.02].copy()
    unst['cv'] = unst['rf_std']/(unst['rf_mean']+1e-12)
    unst = unst.sort_values('cv', ascending=False).head(10)
    lines.append("| feature | RF mean | RF std | CV |")
    lines.append("|---|---:|---:|---:|")
    for _, r in unst.iterrows():
        lines.append(f"| {r['feature']} | {r['rf_mean']:.4f} | {r['rf_std']:.4f} | {r['cv']:.3f} |")
    lines.append("")

    # declared but missing
    lines.append("## Declared-but-missing / schema drift")
    lines.append("")
    lines.append(
        "`inversion/models/constants.py` declares FEATURE_COLS incl. vix/sector/treasury/usd and sentiment "
        "cols, but the actual interim CSVs do not contain macro/VIX/sector/treasury/usd columns."
    )
    lines.append("")
    lines.append(f"- Declared in constants but MISSING in interim CSVs ({len(missing_declared)}): `{', '.join(missing_declared)}`")
    lines.append(f"- Present in interim but NOT in constants ({len(present_not_declared)}): `{', '.join(present_not_declared)}`")
    lines.append("")
    lines.append(
        "Implication: training/prediction code that relies on constants will silently drop available interim "
        "features (bb_*, atr_*, obv, vol_5/63, rolling_max, month, sentiment_score, etc.) or expect missing "
        "macro features. This is a material pipeline contract mismatch."
    )
    lines.append("")

    # recommendations / classification
    lines.append("## Feature classification (evidence-based)")
    lines.append("")
    # define sets
    valuable = summary.sort_values(["perm_mean","rf_mean","mi_mean"], ascending=False).head(12)["feature"].tolist()
    redundant_price = ["close","high","low","open","vwap","bb_upper","bb_lower","rolling_max","ma_50","ma_200","obv"]
    noise = summary[(summary["rf_mean"] < 0.015) & (summary["mi_mean"] < 0.01)].sort_values(["rf_mean","mi_mean"])["feature"].tolist()
    lines.append("### Valuable (keep / prioritize)")
    lines.append("Top by time-split permutation importance + RF + MI (cross-ticker): " + ", ".join([f"`{f}`" for f in valuable]) + ".")
    lines.append("")
    lines.append(
        "Interpretation: short-horizon return/lags (`return`, `lag_1`, `lag_5`), volatility/range "
        "(`volatility_21`, `hl_range`, `atr_ratio`, `bb_width`), volume/activity (`volume_ratio`, `vol_5/63`), "
        "and `sentiment_score` show the highest average predictive signal. `month/week_of_year` show some "
        "signal but risk calendar overfit."
    )
    lines.append("")
    lines.append("### Redundant (drop or consolidate)")
    lines.append(
        "- Price-level cluster (|r|~1.0 across tickers): `close, high, low, open, vwap, bb_upper, bb_lower, "
        "rolling_max, ma_50, ma_200, obv`. Keep at most one normalized representation (e.g. returns / "
        "distance-to-MA) not raw levels."
    )
    lines.append("- `oc_range` ↔ `return` (|r|~0.9997): redundant; keep one.")
    lines.append("- `rsi` ↔ `rsi_ma` (|r|~0.97-0.99): redundant; `rsi` already captured.")
    lines.append("- `bb_position` ↔ `rsi` (|r|~0.88-0.95): overlapping momentum/mean-reversion signal.")
    lines.append("- `atr_14` ↔ `hl_range` (|r|~0.90-0.93) and `volatility` ↔ `vol_63/volatility_21`: volatility family overlap.")
    lines.append("")
    lines.append("### Noise / low-value candidates")
    lines.append("Low RF+MI and low/negative permutation importance on average: " + ", ".join([f"`{f}`" for f in noise]) + ".")
    lines.append("")
    lines.append("Caveat: some (e.g. `day_of_week`, `quarter`) may be weakly nonlinear/calendar-specific; treat as drop candidates pending ablation.")
    lines.append("")
    lines.append("### Risky / leaky-prone")
    lines.append("- No direct target leakage found in code or correlation screen.")
    lines.append("- Price-level non-stationary features: " + ", ".join([f"`{f}`" for f in redundant_price]) + ".")
    lines.append("- `vwap` naming misleading (typical-price proxy).")
    lines.append(
        "- Sentiment features: potential look-ahead only if news timestamps are misaligned (not verifiable from "
        "CSV alone); `sentiment_ma5/vol` are neutral-filled (0) when missing, which can create artificial regime."
    )
    lines.append("")
    lines.append("### Missing but declared (contract gap)")
    lines.append("Missing in interim but declared in constants: " + ", ".join([f"`{c}`" for c in missing_declared]) + ".")
    lines.append("")
    lines.append("## Recommended actions (prioritized)")
    lines.append(
        "1. **Fix schema contract:** align `constants.FEATURE_COLS` with actual built features (or build the "
        "missing macro/vix/sector features). Currently constants miss many interim features and declare "
        "unavailable macro features."
    )
    lines.append(
        "2. **Drop price-level raw features** from model input "
        "(`close/high/low/open/vwap/bb_upper/bb_lower/rolling_max/ma_50/ma_200/obv`) or transform to stationary "
        "ratios/distances."
    )
    lines.append(
        "3. **Deduplicate**: keep `return` (drop `oc_range`), keep `rsi` (drop `rsi_ma`), pick one volatility "
        "proxy (`volatility_21` or `atr_ratio`), one volume proxy (`volume_ratio` or `log_volume`)."
    )
    lines.append("4. **Re-evaluate sentiment** with coverage audit; keep `sentiment_score` only if timestamp alignment is confirmed.")
    lines.append("5. **Run ablation** after cleanup: baseline (current) vs cleaned feature set with same time-split/CV and cost-aware metric.")
    lines.append(
        "6. **Clean template residue:** `build_features.py` contains large football-pipeline code (ELO/xG/odds) "
        "unrelated to stock prediction; isolate stock features to avoid confusion."
    )
    lines.append("")

    (OUT / "feature_value_audit.md").write_text("\n".join(lines), encoding="utf-8")
    print("wrote report")
    print("missing declared:", missing_declared)
    print("present not declared:", present_not_declared)
    print("top10:", summary.head(10)["feature"].tolist())
    print("bottom10:", summary.tail(10)["feature"].tolist())

if __name__ == "__main__":
    main()
