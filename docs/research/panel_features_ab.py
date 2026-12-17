"""Pooled walk-forward A/B for panel features never yet evaluated (EXPERIMENT ONLY).

Measures three panel-feature modules that exist in ``inversion/features/`` but
had never been A/B-tested, this time on a *pooled* panel (the prior per-ticker
A/Bs in ``candidate_features_ab.py`` / ``range_candle_ab.py`` could not evaluate
them: they are cross-ticker / panel constructs):

- ``rrqr``: ``RRQRFactors`` (``factor_rrqr.py``) fit **on the train slice only**
  of each fold (train-frozen loadings), transformed on train+test rows. Per
  pooled row ``(t, i)`` the treatment adds ``rrqr_factor_{j}`` (market-wide
  scores, rank auto-selected by the module's default elbow rule per fold),
  ``rrqr_common`` (the row's own ticker common component,
  ``rrqr_common__{i}`` in the transform output) and ``rrqr_residual`` (own
  ticker residual). Rank and loadings are refit per fold on train dates only.
- ``embedding``: ``rolling_market_embedding(panel, window=60, n_components=2)``
  (``market_embedding.py``) on the full timestamp-aligned returns panel.
  Past-only by construction (row ``t`` depends only on rows ``<= t``, window
  refit trailing at ``t``); adds ``market_emb0`` / ``market_emb1``.
- ``neutralization``: ``neutralize_cross_section`` (``neutralization.py``)
  same-day demeaned variants ``<col>_neut`` of every contract column.
  **Addition, not replacement** (chosen design): the pooled model gets both
  the raw contract columns and their neutralized variants.

Baseline arm: exactly the frozen 36-col contract (``available_feature_cols``
intersection across tickers on the uniform 94-col interim files), pooled RF.

Methodology (identical fold splits for every arm — paired):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` (7 tickers), aligned on
  the intersection of timestamps, then restricted to **complete dates**: dates
  where every ticker has finite contract features, finite target and a finite
  entry in the wide returns panel. Common-valid rows (finite in baseline,
  embedding and — by construction — neutralized columns) are used by ALL arms,
  so candidate warmups cannot shift fold row positions.
- Folds are chronological **by date** over the pooled panel (rolling window:
  train 500 trading days, embargo 5 trading days excluded by date, test 63
  trading days; step auto-spread to ``--max-folds`` folds over the full span).
  Because every common-valid date carries all tickers, a 5-date embargo by date
  is a 5-trading-day embargo per ticker series (= target horizon 5), matching
  the per-ticker A/Bs' embargo=5. Test dates start strictly after the embargo
  gap following the train window.
- Model per fold/arm: ``RandomForestClassifier(n_estimators=100,
  class_weight="balanced", random_state=42, n_jobs=-1)`` (canonical WF RF;
  no scaler — RF splits are scale-invariant). No ticker dummies in any arm:
  arms differ *only* in the candidate columns, isolating the panel features.
  Note the production pooled model (``inversion/models/pooled.py``) instead
  drops the non-comparable ``ma_50``/``ma_200``/``log_volume`` and adds ticker
  one-hots; this experiment follows the 36-col contract literally, so absolute
  levels are not production-pooled performance — only the paired deltas count.
- Returns panel for RRQR/embedding: the interim ``return`` column, aligned by
  timestamp into a (T x K) wide frame (ticker ``close`` pct-change fallback if
  ``return`` were absent).
- Metrics per fold: pooled AUC / accuracy @0.5 / Brier on all test rows, plus
  per-ticker AUC within each fold. Deltas are paired (treatment − baseline on
  the same fold; per-ticker deltas paired by fold+ticker).

Neutralization lookahead check (known caveat): ``neutralize_cross_section``
groups by the day key (``timestamp``) only — row ``(t, i)`` uses only day-``t``
contract values of all tickers, all known at close ``t`` (prediction time), no
future rows, no target, no rolling window. It is not lookahead *provided* the
input contract columns are themselves available at ``t`` (neutralization
cannot de-leak a leaky input) — they are the frozen interim contract columns.

Adopt gate (I18-style, per task; stated so raw deltas can be re-read against
stricter bars): ``adopt-candidate`` iff ALL of

- pooled-fold mean ΔAUC > 0,
- worst pooled-fold ΔAUC >= -0.02 (pre-registered worst-fold tolerance), and
- >= 4 tickers with mean per-ticker ΔAUC >= 0 ("AUC not worse").

Otherwise a tested arm is ``no-lift``; ``not-testable`` = < 3 paired folds.
The report also states whether the stricter prior-candidate bar (mean ΔAUC
>= +0.005, Δaccuracy >= 0, ticker-mean ΔAUC >= +0.005, worst-fold >= -0.02)
would pass, for re-reading.

This script writes only its markdown report (default
``docs/research/panel_features_ab_report.md``). It changes no production code.

Usage:
    uv run python docs/research/panel_features_ab.py
    uv run python docs/research/panel_features_ab.py --max-folds 12 --arms rrqr embedding
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.features.factor_rrqr import RRQRFactors  # noqa: E402
from inversion.features.market_embedding import rolling_market_embedding  # noqa: E402
from inversion.features.neutralization import neutralize_cross_section  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402

DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "panel_features_ab_report.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO_DAYS = 5
DEFAULT_TRAIN_DAYS = 500
DEFAULT_TEST_DAYS = 63
DEFAULT_MAX_FOLDS = 16
DEFAULT_N_ESTIMATORS = 100
DEFAULT_EMBEDDING_WINDOW = 60
DEFAULT_EMBEDDING_COMPONENTS = 2

ARM_RRQR = "rrqr"
ARM_EMBEDDING = "embedding"
ARM_NEUTRALIZATION = "neutralization"
ALL_ARMS = (ARM_RRQR, ARM_EMBEDDING, ARM_NEUTRALIZATION)

ARM_LABELS = {
    ARM_RRQR: "(a) +RRQR common factors (train-fit per fold)",
    ARM_EMBEDDING: "(b) +rolling market embedding (window=60, 2 comps)",
    ARM_NEUTRALIZATION: "(c) +same-day neutralization (_neut, addition)",
}

# Adopt gate (I18-style per task) + stricter re-read bar from prior A/Bs.
ADOPT_MIN_TICKERS_NOT_WORSE = 4  # mean per-ticker ΔAUC >= 0
ADOPT_MAX_WORST_FOLD_DROP = 0.02
STRICT_MIN_DELTA_AUC = 0.005
STRICT_MIN_POSITIVE_TICKERS = 4

METRICS = ["auc", "accuracy", "brier"]


# ---------------------------------------------------------------------------
# Data loading: pooled, timestamp-aligned, common-valid
# ---------------------------------------------------------------------------


def load_pooled_panel(
    interim_dir: Path,
    wanted: list[str] | None,
    embedding_window: int,
    embedding_components: int,
) -> tuple[pd.DataFrame, pd.DataFrame, list[str], list[str], list[str], list[dict[str, Any]], list[str]]:
    """Build the pooled common-valid panel + wide returns panel.

    Returns (common_pooled, wide_returns, tickers, contract_cols, emb_cols, inventory, notes).
    ``common_pooled`` carries contract cols, ``*_neut`` cols, embedding cols,
    ``timestamp``, ``ticker``, ``target``; rows are finite in all of them and
    every date carries every ticker.
    """
    notes: list[str] = []
    files = {
        p.stem.removeprefix("features_").removesuffix("_ml_ready").upper(): p
        for p in sorted(interim_dir.glob("features_*_ml_ready.csv"))
    }
    if wanted:
        missing = [t for t in wanted if t not in files]
        if missing:
            notes.append(f"Tickers without interim data (skipped): {', '.join(missing)}.")
        files = {t: files[t] for t in wanted if t in files}
    if not files:
        raise SystemExit(f"no interim files in {interim_dir}")

    tickers = sorted(files)
    raw_by_ticker: dict[str, pd.DataFrame] = {}
    avail_by_ticker: dict[str, list[str]] = {}
    for ticker in tickers:
        path = files[ticker]
        raw = pd.read_csv(path, parse_dates=["timestamp"])
        for col in ("timestamp", "target"):
            if col not in raw.columns:
                raise SystemExit(f"{path}: missing required column {col!r}")
        raw = raw.sort_values("timestamp").reset_index(drop=True)
        raw_by_ticker[ticker] = raw
        avail_by_ticker[ticker] = available_feature_cols(raw)

    # Frozen contract: available cols present for EVERY ticker (order of first).
    contract_cols = [
        c for c in avail_by_ticker[tickers[0]]
        if all(c in avail_by_ticker[t] for t in tickers)
    ]
    only_first = [c for c in avail_by_ticker[tickers[0]] if c not in contract_cols]
    if only_first:
        notes.append(
            f"Contract = intersection of available_feature_cols across tickers "
            f"({len(contract_cols)} cols); dropped (absent somewhere): {', '.join(only_first)}."
        )
    else:
        notes.append(f"Contract = available_feature_cols intersection ({len(contract_cols)} cols, uniform across tickers).")

    aligned_dates = sorted(set.intersection(*[set(raw_by_ticker[t]["timestamp"]) for t in tickers]))
    aligned_index = pd.DatetimeIndex(aligned_dates)
    notes.append(
        f"Timestamp-aligned dates (intersection across {len(tickers)} tickers): {len(aligned_index)} "
        f"({aligned_index.min().date()} → {aligned_index.max().date()})."
    )

    # Wide returns panel (T x K) on aligned dates.
    return_series: dict[str, pd.Series] = {}
    return_source_note = ""
    for ticker in tickers:
        raw = raw_by_ticker[ticker]
        if "return" in raw.columns:
            s = raw.set_index("timestamp")["return"]
            return_source_note = "interim `return` column"
        elif "close" in raw.columns:
            s = raw.sort_values("timestamp").set_index("timestamp")["close"].pct_change()
            return_source_note = "ticker close pct_change (fallback; `return` absent)"
        else:
            raise SystemExit(f"{files[ticker]}: neither `return` nor `close` for the returns panel")
        return_series[ticker] = s[~s.index.duplicated(keep="first")].reindex(aligned_index)
    wide_returns = pd.DataFrame(return_series)[tickers]
    wide_returns.index.name = "timestamp"
    complete_return_dates = wide_returns.index[wide_returns.notna().all(axis=1)]
    notes.append(
        f"Returns panel: {wide_returns.shape[0]} aligned dates x {wide_returns.shape[1]} tickers "
        f"from {return_source_note}; complete-return dates: {len(complete_return_dates)}."
    )

    # Pooled rows on aligned dates, contract cols only.
    frames: list[pd.DataFrame] = []
    aligned_counts: dict[str, int] = {}
    for ticker in tickers:
        raw = raw_by_ticker[ticker]
        sub = raw[raw["timestamp"].isin(aligned_index)][["timestamp", "target", *contract_cols]].copy()
        aligned_counts[ticker] = int(len(sub))
        sub["ticker"] = ticker
        frames.append(sub)
    pooled = pd.concat(frames, ignore_index=True).sort_values(["timestamp", "ticker"]).reset_index(drop=True)

    # Neutralization (addition): same-day demean of contract cols.
    pooled = neutralize_cross_section(
        pooled,
        contract_cols,
        group_col="timestamp",
        ticker_col="ticker",
        method="demean",
        suffix="_neut",
        replace=False,
    )
    neut_cols = [f"{c}_neut" for c in contract_cols]

    # Rolling market embedding on the full aligned wide panel (past-only).
    embedding = rolling_market_embedding(
        wide_returns, window=embedding_window, n_components=embedding_components
    )
    emb_cols = list(embedding.columns)
    emb_warmup_nan_rows = int(embedding.isna().any(axis=1).sum())
    notes.append(
        f"Rolling embedding on full aligned panel (window={embedding_window}, "
        f"n_components={embedding_components}): {len(emb_cols)} cols ({', '.join(emb_cols)}); "
        f"NaN rows before common-valid filtering: {emb_warmup_nan_rows} "
        f"(warmup window-1={embedding_window - 1} plus incomplete-return dates)."
    )
    emb_df = embedding.reset_index()
    if emb_df.columns[0] != "timestamp":
        emb_df = emb_df.rename(columns={emb_df.columns[0]: "timestamp"})
    pooled = pooled.merge(emb_df, on="timestamp", how="left")

    # Common-valid: finite contract+target per row, every ticker valid on the
    # date, complete returns that date, finite embedding that date.
    row_valid = pooled[[*contract_cols, "target"]].notna().all(axis=1)
    pooled["_row_valid"] = row_valid
    date_group = pooled.groupby("timestamp")["_row_valid"]
    date_all_valid = date_group.all()
    date_counts = date_group.count()
    complete_contract_dates = date_all_valid.index[
        date_all_valid.to_numpy() & (date_counts.to_numpy() == len(tickers))
    ]
    emb_finite_dates = embedding.index[embedding.notna().all(axis=1)]
    keep_dates = set(complete_contract_dates) & set(complete_return_dates) & set(emb_finite_dates)
    common = pooled[
        pooled["_row_valid"]
        & pooled["timestamp"].isin(keep_dates)
        & pooled[[*neut_cols, *emb_cols]].notna().all(axis=1)
    ].drop(columns=["_row_valid"]).copy()
    common = common.sort_values(["timestamp", "ticker"]).reset_index(drop=True)
    common_dates = pd.DatetimeIndex(sorted(common["timestamp"].unique()))
    notes.append(
        f"Common-valid panel: {len(common)} rows = {len(common_dates)} complete dates x {len(tickers)} tickers "
        f"({common_dates.min().date()} → {common_dates.max().date()}); dropped vs aligned pooled: "
        f"{len(pooled) - len(common)} rows (contract warmup / incomplete dates / embedding warmup)."
    )
    assert common.groupby("timestamp").size().eq(len(tickers)).all(), "common panel must carry every ticker on every date"

    inventory: list[dict[str, Any]] = []
    for ticker in tickers:
        raw = raw_by_ticker[ticker]
        sub_common = common[common["ticker"] == ticker]
        inventory.append(
            {
                "ticker": ticker,
                "n_raw": int(len(raw)),
                "n_aligned": aligned_counts[ticker],
                "n_common": int(len(sub_common)),
                "date_min_raw": raw["timestamp"].min(),
                "date_max_raw": raw["timestamp"].max(),
                "date_min_common": sub_common["timestamp"].min() if len(sub_common) else None,
                "date_max_common": sub_common["timestamp"].max() if len(sub_common) else None,
            }
        )
    return common, wide_returns, tickers, contract_cols, emb_cols, inventory, notes


# ---------------------------------------------------------------------------
# Fold geometry (by date) and per-fold feature builders
# ---------------------------------------------------------------------------


def build_fold_specs(
    dates: pd.DatetimeIndex,
    *,
    train_days: int,
    test_days: int,
    embargo_days: int,
    step_days_arg: int,
    max_folds: int | None,
) -> tuple[list[dict[str, Any]], int]:
    """Rolling date folds: train window, embargo gap (excluded dates), test window."""
    span = len(dates) - train_days - embargo_days - test_days
    if span < 0:
        return [], 0
    if step_days_arg and step_days_arg > 0:
        step = int(step_days_arg)
    elif max_folds and max_folds > 1:
        step = max(1, span // (max_folds - 1))
    else:
        step = test_days
    specs: list[dict[str, Any]] = []
    start = 0
    fold_id = 0
    while start + train_days + embargo_days + test_days <= len(dates):
        train_dates = dates[start : start + train_days]
        gap_dates = dates[start + train_days : start + train_days + embargo_days]
        test_dates = dates[start + train_days + embargo_days : start + train_days + embargo_days + test_days]
        assert len(train_dates) == train_days and len(test_dates) == test_days
        assert train_dates.max() < (gap_dates.min() if len(gap_dates) else test_dates.min())
        assert (gap_dates.max() if len(gap_dates) else train_dates.max()) < test_dates.min()
        specs.append(
            {
                "fold_id": fold_id,
                "train_dates": train_dates,
                "gap_dates": gap_dates,
                "test_dates": test_dates,
            }
        )
        fold_id += 1
        start += step
        if max_folds is not None and fold_id >= max_folds:
            break
    return specs, step


def rrqr_pooled_features(
    transformed: pd.DataFrame,
    pooled_slice: pd.DataFrame,
    tickers: list[str],
) -> tuple[pd.DataFrame, list[str]]:
    """Map wide RRQR transform output onto pooled rows (own-ticker common/residual).

    Pooled feature names: ``rrqr_factor_{j}`` (market-wide), ``rrqr_common``
    and ``rrqr_residual`` (values of ``rrqr_common__{row ticker}`` /
    ``rrqr_residual__{row ticker}`` for that row).
    """
    factor_cols = [c for c in transformed.columns if c.startswith("rrqr_factor_")]
    out = pd.DataFrame(index=pooled_slice.index)
    ts = pooled_slice["timestamp"]
    for col in factor_cols:
        out[col] = ts.map(transformed[col]).to_numpy()
    common_col = pd.Series(np.nan, index=pooled_slice.index, dtype=float)
    residual_col = pd.Series(np.nan, index=pooled_slice.index, dtype=float)
    for ticker in tickers:
        mask = (pooled_slice["ticker"] == ticker).to_numpy()
        dates_t = ts[mask]
        if f"rrqr_common__{ticker}" in transformed.columns:
            common_col.loc[mask] = dates_t.map(transformed[f"rrqr_common__{ticker}"]).to_numpy()
        residual_col.loc[mask] = dates_t.map(transformed[f"rrqr_residual__{ticker}"]).to_numpy()
    out["rrqr_common"] = common_col.to_numpy()
    out["rrqr_residual"] = residual_col.to_numpy()
    cols = [*factor_cols, "rrqr_common", "rrqr_residual"]
    return out[cols], cols


# ---------------------------------------------------------------------------
# Model / metrics helpers
# ---------------------------------------------------------------------------


def safe_auc(y_true: np.ndarray, proba: np.ndarray) -> float:
    if len(np.unique(y_true)) < 2:
        return float("nan")
    return float(roc_auc_score(y_true, proba))


def fit_predict_proba(x_train: pd.DataFrame, y_train: np.ndarray, x_test: pd.DataFrame, args: argparse.Namespace) -> np.ndarray:
    model = RandomForestClassifier(
        n_estimators=int(args.n_estimators),
        class_weight="balanced",
        random_state=int(args.seed),
        n_jobs=-1,
    )
    model.fit(x_train, y_train)
    if 1 not in model.classes_:
        return np.zeros(len(x_test), dtype=float)
    col = int(np.where(model.classes_ == 1)[0][0])
    return np.asarray(model.predict_proba(x_test)[:, col], dtype=float)


def fold_metrics(y_true: np.ndarray, proba: np.ndarray) -> dict[str, float]:
    y_true = np.asarray(y_true)
    proba = np.asarray(proba, dtype=float)
    return {
        "auc": safe_auc(y_true, proba),
        "accuracy": float(np.mean((proba >= 0.5).astype(int) == y_true)) if len(y_true) else float("nan"),
        "brier": float(np.mean((proba - y_true.astype(float)) ** 2)) if len(y_true) else float("nan"),
    }


def _stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "median": float("nan"), "min": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "median": float(np.median(arr)),
        "min": float(arr.min()),
        "n": int(len(arr)),
    }


# ---------------------------------------------------------------------------
# Paired summaries and verdicts
# ---------------------------------------------------------------------------


def summarize_arm(
    arm: str,
    pooled_base: pd.DataFrame,
    pooled_treat: pd.DataFrame,
    ticker_base: pd.DataFrame,
    ticker_treat: pd.DataFrame,
) -> tuple[dict[str, Any], list[dict[str, Any]], pd.DataFrame, pd.DataFrame]:
    keys = ["fold_id"]
    merged = pooled_base.merge(pooled_treat, on=keys, suffixes=("_base", "_treat"), how="inner")
    pooled_delta = merged[keys].copy()
    for m in METRICS:
        pooled_delta[f"delta_{m}"] = pd.to_numeric(merged[f"{m}_treat"], errors="coerce") - pd.to_numeric(merged[f"{m}_base"], errors="coerce")
        pooled_delta[f"base_{m}"] = pd.to_numeric(merged[f"{m}_base"], errors="coerce")
        pooled_delta[f"treat_{m}"] = pd.to_numeric(merged[f"{m}_treat"], errors="coerce")
    for c in ("test_start", "test_end", "n_train", "n_test"):
        if f"{c}_base" in merged:
            pooled_delta[c] = merged[f"{c}_base"]

    tkeys = ["fold_id", "ticker"]
    tmerged = ticker_base.merge(ticker_treat, on=tkeys, suffixes=("_base", "_treat"), how="inner")
    ticker_delta = tmerged[tkeys].copy()
    ticker_delta["delta_auc"] = pd.to_numeric(tmerged["auc_treat"], errors="coerce") - pd.to_numeric(tmerged["auc_base"], errors="coerce")
    ticker_delta["base_auc"] = pd.to_numeric(tmerged["auc_base"], errors="coerce")
    ticker_delta["treat_auc"] = pd.to_numeric(tmerged["auc_treat"], errors="coerce")

    ticker_rows: list[dict[str, Any]] = []
    for ticker, sub in sorted(ticker_delta.groupby("ticker", sort=True), key=lambda kv: str(kv[0])):
        s = _stats(sub["delta_auc"])
        b = _stats(sub["base_auc"])
        t = _stats(sub["treat_auc"])
        ticker_rows.append(
            {
                "arm": arm,
                "ticker": str(ticker),
                "n_folds": int(s["n"]),
                "base_auc_mean": b["mean"],
                "treat_auc_mean": t["mean"],
                "delta_auc_mean": s["mean"],
                "delta_auc_std": s["std"],
                "delta_auc_min": s["min"],
            }
        )

    pooled_summary: dict[str, Any] = {"arm": arm, "n_folds": int(len(pooled_delta))}
    for m in METRICS:
        s = _stats(pooled_delta[f"delta_{m}"])
        pooled_summary[f"delta_{m}_mean"] = s["mean"]
        pooled_summary[f"delta_{m}_std"] = s["std"]
        pooled_summary[f"base_{m}_mean"] = _stats(pooled_delta[f"base_{m}"])["mean"]
        pooled_summary[f"treat_{m}_mean"] = _stats(pooled_delta[f"treat_{m}"])["mean"]
        if m == "auc":
            pooled_summary["delta_auc_worst"] = s["min"]
            pooled_summary["delta_auc_median"] = s["median"]
    pooled_summary["delta_auc_ticker_mean_of_means"] = (
        float(np.nanmean([r["delta_auc_mean"] for r in ticker_rows])) if ticker_rows else float("nan")
    )
    pooled_summary["tickers_not_worse"] = int(
        sum(1 for r in ticker_rows if np.isfinite(r["delta_auc_mean"]) and r["delta_auc_mean"] >= 0)
    )
    pooled_summary["tickers_positive"] = int(
        sum(1 for r in ticker_rows if np.isfinite(r["delta_auc_mean"]) and r["delta_auc_mean"] > 0)
    )
    pooled_summary["n_tickers"] = int(len(ticker_rows))
    return pooled_summary, ticker_rows, pooled_delta, ticker_delta


def verdict_for_arm(pooled_summary: dict[str, Any]) -> tuple[str, str, str]:
    """I18-style adopt gate per task + stricter-bar re-read note."""
    n_paired = int(pooled_summary.get("n_folds", 0))
    if n_paired < 3:
        return "not-testable", f"only {n_paired} paired folds (< 3)", ""
    d_auc = float(pooled_summary.get("delta_auc_mean", np.nan))
    d_acc = float(pooled_summary.get("delta_accuracy_mean", np.nan))
    d_auc_ticker_mean = float(pooled_summary.get("delta_auc_ticker_mean_of_means", np.nan))
    worst = float(pooled_summary.get("delta_auc_worst", np.nan))
    not_worse = int(pooled_summary.get("tickers_not_worse", 0))
    positive = int(pooled_summary.get("tickers_positive", 0))
    n_tickers = int(pooled_summary.get("n_tickers", 0))

    fails: list[str] = []
    if not (np.isfinite(d_auc) and d_auc > 0):
        fails.append(f"pooled mean ΔAUC {d_auc:.4f} ≤ 0")
    if not (np.isfinite(worst) and worst >= -ADOPT_MAX_WORST_FOLD_DROP):
        fails.append(f"worst pooled-fold ΔAUC {worst:.4f} < -{ADOPT_MAX_WORST_FOLD_DROP:.2f}")
    if not_worse < ADOPT_MIN_TICKERS_NOT_WORSE:
        fails.append(f"AUC not worse (>=0) in only {not_worse}/{n_tickers} tickers (< {ADOPT_MIN_TICKERS_NOT_WORSE})")

    strict_fails: list[str] = []
    if not (np.isfinite(d_auc) and d_auc >= STRICT_MIN_DELTA_AUC):
        strict_fails.append(f"mean ΔAUC {d_auc:.4f} < +{STRICT_MIN_DELTA_AUC:.3f}")
    if not (np.isfinite(d_acc) and d_acc >= 0):
        strict_fails.append(f"mean Δaccuracy {d_acc:.4f} < 0")
    if not (np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= STRICT_MIN_DELTA_AUC):
        strict_fails.append(f"ticker-mean ΔAUC {d_auc_ticker_mean:.4f} < +{STRICT_MIN_DELTA_AUC:.3f}")
    if positive < STRICT_MIN_POSITIVE_TICKERS:
        strict_fails.append(f"ΔAUC>0 in only {positive}/{n_tickers} tickers")
    if not (np.isfinite(worst) and worst >= -ADOPT_MAX_WORST_FOLD_DROP):
        strict_fails.append(f"worst-fold ΔAUC {worst:.4f} < -{ADOPT_MAX_WORST_FOLD_DROP:.2f}")
    strict_note = (
        "stricter prior-candidate bar (>= +0.005 etc.): PASS"
        if not strict_fails
        else "stricter prior-candidate bar: FAIL (" + "; ".join(strict_fails) + ")"
    )
    if fails:
        return "no-lift", "; ".join(fails), strict_note
    return "adopt-candidate", "all I18-style criteria met (mean ΔAUC>0, worst-fold >= -0.02, >=4 tickers not worse)", strict_note


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------


def _fmt(value: Any, signed: bool = False) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(number):
        return "—"
    return f"{number:+.4f}" if signed else f"{number:.4f}"


def _fmt_date(value: Any) -> str:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "—"
    try:
        ts = pd.Timestamp(value)
    except Exception:
        return str(value)
    return "—" if pd.isna(ts) else str(ts.date())


def render_report(
    *,
    elapsed_s: float,
    args: argparse.Namespace,
    tickers: list[str],
    contract_cols: list[str],
    inventory: list[dict[str, Any]],
    fold_specs: list[dict[str, Any]],
    step_days: int,
    pooled_summaries: dict[str, dict[str, Any]],
    ticker_summaries: dict[str, list[dict[str, Any]]],
    pooled_deltas: dict[str, pd.DataFrame],
    rrqr_fold_info: list[dict[str, Any]],
    verdicts: dict[str, tuple[str, str, str]],
    arms_run: list[str],
    arm_feature_counts: dict[str, Any],
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Pooled panel features A/B — walk-forward experiment (no production wiring)")
    lines.append("")
    lines.append(
        "> **Experiment only.** `RRQRFactors`, `rolling_market_embedding` and "
        "`neutralize_cross_section` exist in `inversion/features/` but are NOT wired into training "
        "defaults. This report measures them on a pooled panel against the frozen 36-col contract "
        "baseline on identical chronological-by-date folds. Nothing here changes production code."
    )
    lines.append("")
    lines.append("## Headline verdicts")
    lines.append("")
    lines.append(
        "| arm | verdict | pooled ΔAUC (mean±std, folds) | pooled Δaccuracy | pooled ΔBrier | "
        "worst-fold ΔAUC | tickers AUC not worse (≥0) | tickers ΔAUC>0 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for arm in arms_run:
        verdict, _reason, _strict = verdicts.get(arm, ("not-tested", "", ""))
        ps = pooled_summaries.get(arm, {})
        lines.append(
            f"| {ARM_LABELS[arm]} | **{verdict}** | {_fmt(ps.get('delta_auc_mean'), signed=True)}±{_fmt(ps.get('delta_auc_std'))} "
            f"({ps.get('n_folds', 0)}) | {_fmt(ps.get('delta_accuracy_mean'), signed=True)} "
            f"| {_fmt(ps.get('delta_brier_mean'), signed=True)} | {_fmt(ps.get('delta_auc_worst'), signed=True)} "
            f"| {ps.get('tickers_not_worse', 0)}/{ps.get('n_tickers', 0)} | {ps.get('tickers_positive', 0)}/{ps.get('n_tickers', 0)} |"
        )
    lines.append("")
    for arm in arms_run:
        if arm in verdicts:
            verdict, reason, strict_note = verdicts[arm]
            lines.append(f"- **{arm}**: {verdict} — {reason}. {strict_note}.")
    lines.append("")
    lines.append(
        "_ΔBrier < 0 is an improvement (lower Brier is better); ΔAUC/Δaccuracy > 0 is an improvement._"
    )
    lines.append("")
    lines.append("## Methodology")
    lines.append("")
    lines.append(
        f"- Data: `data/interim/features_<TICKER>_ml_ready.csv`, {len(tickers)} tickers "
        f"({', '.join(tickers)}), timestamp-aligned on the intersection of dates, then complete dates only "
        f"(every ticker finite in contract features, target and the wide returns panel, finite embedding). "
        f"Contract cols ({len(contract_cols)}): {', '.join(contract_cols)}."
    )
    lines.append(
        f"- Folds (identical for all arms, paired): chronological by date over the pooled panel, rolling "
        f"train={args.train_days} trading days, embargo={args.embargo_days} trading days excluded by date "
        f"(= target horizon {TARGET_HORIZON}; every common date carries all tickers, so this is a 5-trading-day "
        f"embargo per ticker series), test={args.test_days} trading days, step={step_days} days "
        f"(auto-spread), planned folds={len(fold_specs)} (max_folds={args.max_folds}). "
        f"Model per fold/arm: RandomForestClassifier(n_estimators={args.n_estimators}, "
        f"class_weight='balanced', random_state={args.seed}, n_jobs=-1). "
        f"Elapsed wall time: {elapsed_s:.1f}s."
    )
    lines.append(
        "- Arms: **baseline** = contract cols only; **rrqr** = contract + RRQR pooled cols "
        "(below); **embedding** = contract + `market_emb0/1`; **neutralization** = contract + "
        "`<col>_neut` demeaned variants **in addition** to the raw cols (chosen design — pooled model "
        "gets both raw and neutralized; not a replacement test)."
    )
    lines.append(
        "- RRQR: `RRQRFactors` (module defaults: lags=(0,1,2), rtol=0.05 auto-elbow rank) fit **per fold on "
        "the train slice's wide returns panel only**, loadings frozen, then transformed on train+test dates. "
        "Pooled row (t,i) receives market-wide `rrqr_factor_{j}` scores plus its own ticker's "
        "`rrqr_common__{i}` / `rrqr_residual__{i}` values (named `rrqr_common` / `rrqr_residual` in the pooled "
        "frame). Auto rank may vary by fold (see appendix) — that is the module's intended use, and the reason "
        "this A/B exists."
    )
    lines.append(
        f"- Embedding: `rolling_market_embedding(wide_returns, window={args.embedding_window}, "
        f"n_components={args.embedding_components})` on the full aligned returns panel before folding — "
        "past-only by construction (each row's loadings refit on the trailing window ending at that row; "
        "warmup rows are NaN and excluded by common-valid filtering)."
    )
    lines.append(
        "- Neutralization lookahead check: `neutralize_cross_section(method='demean', group_col='timestamp')` "
        "uses only same-day (close t) contract values across tickers — no future rows, no target, no window. "
        "At close t every ticker's day-t features are known, so this is not lookahead **provided prediction "
        "happens after close t** (the same timing the contract features themselves assume) and provided the "
        "inputs are non-leaky (neutralization cannot de-leak an input). On complete dates the cross-section "
        "is all tickers."
    )
    lines.append(
        f"- Adopt gate (I18-style): pooled-fold mean ΔAUC > 0 AND worst pooled-fold ΔAUC >= "
        f"-{ADOPT_MAX_WORST_FOLD_DROP:.2f} AND >= {ADOPT_MIN_TICKERS_NOT_WORSE} tickers with mean per-ticker "
        f"ΔAUC >= 0. Otherwise **no-lift**; **not-testable** = < 3 paired folds. Δaccuracy / ΔBrier are "
        "reported alongside for re-reading against stricter bars (see verdict lines)."
    )
    lines.append(
        "- No ticker dummies / no non-comparable-col dropping in any arm (production "
        "`inversion/models/pooled.py` does both): arms differ only in candidate columns, so only paired "
        "deltas are interpretable, not absolute pooled levels vs production."
    )
    feat_note = "; ".join(
        f"{arm}={arm_feature_counts.get(arm)}" for arm in ["baseline", *arms_run] if arm in arm_feature_counts
    )
    lines.append(f"- Feature counts per arm (baseline / treatments; RRQR varies by fold rank): {feat_note}.")
    lines.append("")
    lines.append("## Data inventory per ticker")
    lines.append("")
    lines.append("| ticker | raw rows | aligned rows | common-valid rows | raw span | common span |")
    lines.append("|---|---|---|---|---|---|")
    for info in inventory:
        lines.append(
            f"| {info['ticker']} | {info['n_raw']} | {info['n_aligned']} | {info['n_common']} "
            f"| {_fmt_date(info['date_min_raw'])} → {_fmt_date(info['date_max_raw'])} "
            f"| {_fmt_date(info['date_min_common'])} → {_fmt_date(info['date_max_common'])} |"
        )
    lines.append("")
    lines.append("## Per-ticker paired ΔAUC (mean of per-fold per-ticker AUC deltas)")
    lines.append("")
    for arm in arms_run:
        rows = ticker_summaries.get(arm, [])
        ps = pooled_summaries.get(arm, {})
        lines.append(f"### {arm} — verdict: **{verdicts.get(arm, ('—', '', ''))[0]}**")
        lines.append("")
        lines.append(
            "| ticker | valid folds | base AUC (mean fold) | treat AUC (mean fold) | ΔAUC mean±std | worst-fold ΔAUC |"
        )
        lines.append("|---|---|---|---|---|---|")
        for r in rows:
            lines.append(
                f"| {r['ticker']} | {r['n_folds']} | {_fmt(r.get('base_auc_mean'))} | {_fmt(r.get('treat_auc_mean'))} "
                f"| {_fmt(r.get('delta_auc_mean'), signed=True)}±{_fmt(r.get('delta_auc_std'))} | {_fmt(r.get('delta_auc_min'), signed=True)} |"
            )
        lines.append(
            f"| **POOLED folds ({ps.get('n_folds', 0)})** | {ps.get('n_folds', 0)} | {_fmt(ps.get('base_auc_mean'))} "
            f"| {_fmt(ps.get('treat_auc_mean'))} | {_fmt(ps.get('delta_auc_mean'), signed=True)}±{_fmt(ps.get('delta_auc_std'))} "
            f"| {_fmt(ps.get('delta_auc_worst'), signed=True)} |"
        )
        lines.append(
            f"| ticker-mean-of-means ΔAUC | | | | {_fmt(ps.get('delta_auc_ticker_mean_of_means'), signed=True)} | |"
        )
        lines.append("")
    lines.append("## Pooled fold-level deltas (appendix)")
    lines.append("")
    for arm in arms_run:
        deltas = pooled_deltas.get(arm)
        lines.append(f"### {arm}")
        lines.append("")
        if deltas is None or deltas.empty:
            lines.append("_No paired folds._\n")
            continue
        lines.append(
            "| fold | test span | n_test | base AUC | treat AUC | ΔAUC | Δaccuracy | ΔBrier |"
        )
        lines.append("|---|---|---|---|---|---|---|---|")
        for _, r in deltas.sort_values("fold_id").iterrows():
            lines.append(
                f"| {int(r['fold_id'])} | {_fmt_date(r.get('test_start'))} → {_fmt_date(r.get('test_end'))} | {int(r.get('n_test', 0))} "
                f"| {_fmt(r.get('base_auc'))} | {_fmt(r.get('treat_auc'))} | {_fmt(r.get('delta_auc'), signed=True)} "
                f"| {_fmt(r.get('delta_accuracy'), signed=True)} | {_fmt(r.get('delta_brier'), signed=True)} |"
            )
        lines.append("")
    if rrqr_fold_info:
        lines.append("## RRQR per-fold fit info (train-only fits)")
        lines.append("")
        lines.append("| fold | train span | test span | rank_ | factor cols |")
        lines.append("|---|---|---|---|---|")
        for info in rrqr_fold_info:
            lines.append(
                f"| {info['fold_id']} | {_fmt_date(info['train_start'])} → {_fmt_date(info['train_end'])} "
                f"| {_fmt_date(info['test_start'])} → {_fmt_date(info['test_end'])} | {info['rank']} | {info['n_factor_cols']} |"
            )
        lines.append("")
    lines.append("## Caveats")
    lines.append("")
    lines.append(
        "- Neutralization is same-day cross-sectional (all tickers at close t): not lookahead under "
        "after-close prediction timing, but it does use other tickers' day-t features — a pooled-model "
        "assumption, not a per-ticker one."
    )
    lines.append(
        "- Embedding loadings refit every row (rolling); sign is normalized per refit but components with "
        "similar eigenvalues can swap/rotate between neighboring rows (module-documented limitation)."
    )
    lines.append(
        "- RRQR rank is data-chosen per fold (auto elbow, module default); fold-to-fold rank changes mean "
        "the treatment feature set is not literally identical across folds — ranks are listed above."
    )
    lines.append(
        "- Absolute pooled AUC levels are not comparable to per-ticker canonical WF (different panel, "
        "no ticker dummies, contract cols include price-level columns); only paired deltas are read."
    )
    lines.append("")
    if notes:
        lines.append("## Execution notes")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/panel_features_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="panel_features_ab",
        description="Pooled WF A/B for panel features (RRQR, rolling embedding, neutralization). Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to pool (default: every interim ticker).")
    parser.add_argument("--arms", nargs="*", default=list(ALL_ARMS), choices=list(ALL_ARMS), help="Treatment arms to test (default: all).")
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Markdown report to write.")
    parser.add_argument("--train-days", type=int, default=DEFAULT_TRAIN_DAYS)
    parser.add_argument("--test-days", type=int, default=DEFAULT_TEST_DAYS)
    parser.add_argument("--embargo-days", type=int, default=DEFAULT_EMBARGO_DAYS, help="Trading days excluded between train and test (by date).")
    parser.add_argument("--step-days", type=int, default=0, help="Fixed step between folds in days (default 0 = auto-spread max-folds).")
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help="Pooled folds (default 16; 0 = all that fit).")
    parser.add_argument("--embedding-window", type=int, default=DEFAULT_EMBEDDING_WINDOW)
    parser.add_argument("--embedding-components", type=int, default=DEFAULT_EMBEDDING_COMPONENTS)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    started = time.time()
    embargo_days = max(int(args.embargo_days), TARGET_HORIZON) if int(args.embargo_days) > 0 else TARGET_HORIZON
    if embargo_days != int(args.embargo_days):
        args.embargo_days = embargo_days
    max_folds: int | None = int(args.max_folds) if int(args.max_folds) > 0 else None
    arms_run = [a for a in dict.fromkeys(args.arms)]
    wanted = [t.upper() for t in args.tickers] if args.tickers else None

    common, wide_returns, tickers, contract_cols, emb_cols, inventory, notes = load_pooled_panel(
        args.interim_dir, wanted, args.embedding_window, args.embedding_components
    )
    neut_cols = [f"{c}_neut" for c in contract_cols]

    dates = pd.DatetimeIndex(sorted(common["timestamp"].unique()))
    fold_specs, step_days = build_fold_specs(
        dates,
        train_days=int(args.train_days),
        test_days=int(args.test_days),
        embargo_days=int(args.embargo_days),
        step_days_arg=int(args.step_days),
        max_folds=max_folds,
    )
    notes.append(
        f"Fold geometry: {len(dates)} common dates, train={args.train_days}d test={args.test_days}d "
        f"embargo={args.embargo_days}d step={step_days}d -> {len(fold_specs)} pooled folds."
    )
    if not fold_specs:
        raise SystemExit("no folds fit the requested geometry")

    arm_feature_counts: dict[str, Any] = {"baseline": len(contract_cols)}
    if ARM_EMBEDDING in arms_run:
        arm_feature_counts[ARM_EMBEDDING] = len(contract_cols) + len(emb_cols)
    if ARM_NEUTRALIZATION in arms_run:
        arm_feature_counts[ARM_NEUTRALIZATION] = len(contract_cols) + len(neut_cols)

    pooled_results: dict[str, list[dict[str, Any]]] = {"baseline": []}
    ticker_results: dict[str, list[dict[str, Any]]] = {"baseline": []}
    for arm in arms_run:
        pooled_results[arm] = []
        ticker_results[arm] = []
    rrqr_fold_info: list[dict[str, Any]] = []
    rrqr_feature_counts: list[int] = []

    date_series = common["timestamp"]
    for spec in fold_specs:
        fold_id = spec["fold_id"]
        train_dates: pd.DatetimeIndex = spec["train_dates"]
        test_dates: pd.DatetimeIndex = spec["test_dates"]
        train_mask = date_series.isin(train_dates).to_numpy()
        test_mask = date_series.isin(test_dates).to_numpy()
        train_pool = common.loc[train_mask].copy()
        test_pool = common.loc[test_mask].copy()
        assert train_pool["timestamp"].max() < test_pool["timestamp"].min()
        assert len(spec["gap_dates"]) == int(args.embargo_days)

        extras: dict[str, tuple[pd.DataFrame, pd.DataFrame, list[str]]] = {}
        if ARM_RRQR in arms_run:
            train_wide = wide_returns.loc[train_dates]
            estimator = RRQRFactors().fit(train_wide.loc[train_wide.notna().all(axis=1)])
            assert estimator.tickers_ == tickers
            needed_dates = train_dates.append(test_dates)
            transformed = estimator.transform(wide_returns.loc[needed_dates])
            tr_extra, rrqr_cols = rrqr_pooled_features(transformed, train_pool, tickers)
            te_extra, _ = rrqr_pooled_features(transformed, test_pool, tickers)
            extras[ARM_RRQR] = (tr_extra, te_extra, rrqr_cols)
            rrqr_feature_counts.append(len(contract_cols) + len(rrqr_cols))
            rrqr_fold_info.append(
                {
                    "fold_id": fold_id,
                    "train_start": train_dates.min(),
                    "train_end": train_dates.max(),
                    "test_start": test_dates.min(),
                    "test_end": test_dates.max(),
                    "rank": int(estimator.rank_),
                    "n_factor_cols": int(estimator.rank_),
                }
            )
        if ARM_EMBEDDING in arms_run:
            extras[ARM_EMBEDDING] = (
                train_pool[emb_cols].copy(),
                test_pool[emb_cols].copy(),
                list(emb_cols),
            )
        if ARM_NEUTRALIZATION in arms_run:
            extras[ARM_NEUTRALIZATION] = (
                train_pool[neut_cols].copy(),
                test_pool[neut_cols].copy(),
                list(neut_cols),
            )

        y_train = train_pool["target"].to_numpy(dtype=int)
        y_test = test_pool["target"].to_numpy(dtype=int)
        arm_specs: list[tuple[str, pd.DataFrame, pd.DataFrame, list[str]]] = [
            ("baseline", train_pool[contract_cols].copy(), test_pool[contract_cols].copy(), list(contract_cols))
        ]
        for arm in arms_run:
            tr_extra, te_extra, extra_cols = extras[arm]
            x_train = pd.concat([train_pool[contract_cols].reset_index(drop=True), tr_extra.reset_index(drop=True)], axis=1)
            x_test = pd.concat([test_pool[contract_cols].reset_index(drop=True), te_extra.reset_index(drop=True)], axis=1)
            arm_specs.append((arm, x_train, x_test, [*contract_cols, *extra_cols]))

        for arm_name, x_train, x_test, feat_cols in arm_specs:
            nonfinite = int((~np.isfinite(x_train.to_numpy(dtype=float))).sum() + (~np.isfinite(x_test.to_numpy(dtype=float))).sum())
            if nonfinite:
                notes.append(f"WARNING fold {fold_id} arm {arm_name}: {nonfinite} non-finite feature values filled with 0.")
                x_train = x_train.replace([np.inf, -np.inf], np.nan).fillna(0.0)
                x_test = x_test.replace([np.inf, -np.inf], np.nan).fillna(0.0)
            proba = fit_predict_proba(x_train.astype(float), y_train, x_test.astype(float), args)
            m = fold_metrics(y_test, proba)
            pooled_results[arm_name].append(
                {
                    "fold_id": fold_id,
                    "test_start": test_dates.min(),
                    "test_end": test_dates.max(),
                    "n_train": int(len(train_pool)),
                    "n_test": int(len(test_pool)),
                    **m,
                }
            )
            test_tickers = test_pool["ticker"].to_numpy()
            for ticker in tickers:
                tmask = test_tickers == ticker
                tm = fold_metrics(y_test[tmask], proba[tmask])
                ticker_results[arm_name].append(
                    {"fold_id": fold_id, "ticker": ticker, "n_test": int(tmask.sum()), **tm}
                )
        print(
            f"fold {fold_id}: train {_fmt_date(train_dates.min())}→{_fmt_date(train_dates.max())} "
            f"test {_fmt_date(test_dates.min())}→{_fmt_date(test_dates.max())} "
            f"n_train={len(train_pool)} n_test={len(test_pool)} done",
            flush=True,
        )

    if rrqr_feature_counts:
        arm_feature_counts[ARM_RRQR] = (
            f"{min(rrqr_feature_counts)}–{max(rrqr_feature_counts)} by fold "
            f"(contract {len(contract_cols)} + RRQR cols; ranks "
            f"{sorted({i['rank'] for i in rrqr_fold_info})})"
        )

    pooled_dfs = {k: pd.DataFrame(v) for k, v in pooled_results.items()}
    ticker_dfs = {k: pd.DataFrame(v) for k, v in ticker_results.items()}

    pooled_summaries: dict[str, dict[str, Any]] = {}
    ticker_summaries: dict[str, list[dict[str, Any]]] = {}
    pooled_deltas: dict[str, pd.DataFrame] = {}
    verdicts: dict[str, tuple[str, str, str]] = {}
    for arm in arms_run:
        ps, trows, pdelta, _tdelta = summarize_arm(
            arm, pooled_dfs["baseline"], pooled_dfs[arm], ticker_dfs["baseline"], ticker_dfs[arm]
        )
        pooled_summaries[arm] = ps
        ticker_summaries[arm] = trows
        pooled_deltas[arm] = pdelta
        verdicts[arm] = verdict_for_arm(ps)

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        tickers=tickers,
        contract_cols=contract_cols,
        inventory=inventory,
        fold_specs=fold_specs,
        step_days=step_days,
        pooled_summaries=pooled_summaries,
        ticker_summaries=ticker_summaries,
        pooled_deltas=pooled_deltas,
        rrqr_fold_info=rrqr_fold_info,
        verdicts=verdicts,
        arms_run=arms_run,
        arm_feature_counts=arm_feature_counts,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    base = pooled_dfs["baseline"]
    print(f"panel_features_ab elapsed={elapsed:.1f}s folds={len(fold_specs)} step_days={step_days}")
    print(f"baseline: mean pooled AUC={_fmt(_stats(base['auc'])['mean'])} folds={len(base)}")
    for arm in arms_run:
        verdict, reason, strict_note = verdicts[arm]
        ps = pooled_summaries[arm]
        print(
            f"{arm}: verdict={verdict} pooled_dAUC={_fmt(ps.get('delta_auc_mean'), signed=True)}±{_fmt(ps.get('delta_auc_std'))} "
            f"dACC={_fmt(ps.get('delta_accuracy_mean'), signed=True)} dBrier={_fmt(ps.get('delta_brier_mean'), signed=True)} "
            f"worstFold_dAUC={_fmt(ps.get('delta_auc_worst'), signed=True)} "
            f"notWorse={ps.get('tickers_not_worse', 0)}/{ps.get('n_tickers', 0)} "
            f"positive={ps.get('tickers_positive', 0)}/{ps.get('n_tickers', 0)} ({reason}; {strict_note})"
        )
        for r in ticker_summaries[arm]:
            print(
                f"  {r['ticker']}: folds={r['n_folds']} baseAUC={_fmt(r.get('base_auc_mean'))} "
                f"treatAUC={_fmt(r.get('treat_auc_mean'))} dAUC={_fmt(r.get('delta_auc_mean'), signed=True)}±{_fmt(r.get('delta_auc_std'))}"
            )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
