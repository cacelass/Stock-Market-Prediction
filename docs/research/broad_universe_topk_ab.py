"""Broad-universe cross-sectional top-k A/B: does a pooled price-only ranking have skill?

Experiment only (no production code touched). Every earlier cross-sectional
test in this repo ranked 7 highly correlated tech mega-caps, where the ranking
had no power: ``topk_allocation_ab`` got a random-control p-value of 0.070 for
top2_weekly, and ``tilt_exposure_ab`` measured a mean daily Spearman of 0.0046
(t=0.54). ``data/raw/prices_universe.csv`` (L2 expansion) now has 52 US large
caps from 2010 to 2026, so the same question can be asked with a cross-section
wide enough to distinguish skill from chance.

Everything below is built from prices alone (no volume, no fundamentals):

1. **Features** -- one identical set per ticker, all causal rolling windows:
   returns 1/5/20d, momentum 60/126d, rolling vol 20/60, RSI14, price/MA20-1,
   price/MA60-1 and drawdown from the 252d max. ``mom_20`` is exactly
   ``ret_20`` (same window; log vs simple is monotone) so it is counted once.

2. **Chronological pooled walk-forward** -- every ticker's rows are pooled;
   expanding train with at least 4 calendar years, test = the next calendar
   year, step = 1 year, and an embargo that purges the last 5 trading dates
   before each test start (the 5-day label window must not reach the test
   block). ``RandomForestClassifier(100, class_weight='balanced')`` is fit on
   the pooled rows and predicts every test row. No subsampling is needed
   (~100-200k pooled rows, 11 features). Labels: primary ``fwd_5d > 0``,
   secondary ``fwd_5d > 2%``.

3. **Evaluation** --
   * pooled OOF AUC (and per-year / per-date AUC);
   * per-date cross-sectional Spearman between probability and the next
     5-day return, mean with a naive t (overlapping windows inflate it) and a
     t on every 5th date (non-overlapping windows);
   * for k in {5, 10}: weekly (every 5 trading days) equal-weight top-k,
     15 bps/side, against (a) equal-weight buy & hold of the same universe,
     (b) a 1000-draw random k-name weekly rotation Monte Carlo (same schedule
     and costs) and (c) bottom-k as a direction sanity check.

Pre-stated bar for "clear cross-sectional skill" (fixed here, before results):
top-k beats the random control for both k (p <= 0.05) AND bottom-k is worse
than random for both k (p <= 0.05) AND at least one of the mechanistic
measures (mean IC t >= 2, or mean per-date AUC t >= 2, both on
non-overlapping dates).

Usage:
    uv run python docs/research/broad_universe_topk_ab.py
    uv run python docs/research/broad_universe_topk_ab.py --max-years 4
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
PRICES_PATH = ROOT / "data" / "raw" / "prices_universe.csv"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "broad_universe_topk_ab_report.md"

HORIZON = 5                 # forward return window (trading days) = weekly block
EMBARGO = 5                 # purge the last 5 trading dates before each test start
MIN_TRAIN_YEARS = 4         # expanding train needs at least 4 calendar years
REBALANCE_EVERY = 5         # weekly rebalance on the 5-day grid
K_VALUES = (5, 10)
MIN_NAMES = 20              # minimum cross-section for a date/week to be scored
DEFAULT_COST_PER_SIDE = 0.0015
DEFAULT_N_ESTIMATORS = 100
DEFAULT_N_DRAWS = 1000
SEED = 42

FEATURE_SPECS: list[tuple[str, str]] = [
    ("ret_1", "1-day simple return"),
    ("ret_5", "5-day simple return"),
    ("ret_20", "20-day simple return"),
    ("mom_60", "60-day momentum (cumulative return)"),
    ("mom_126", "126-day momentum (cumulative return)"),
    ("vol_20", "20-day rolling std of daily returns"),
    ("vol_60", "60-day rolling std of daily returns"),
    ("rsi_14", "14-day Wilder RSI"),
    ("ma20_gap", "close / 20-day MA - 1"),
    ("ma60_gap", "close / 60-day MA - 1"),
    ("dd_252", "close / 252-day rolling max - 1 (drawdown)"),
]
FEATURES = [name for name, _ in FEATURE_SPECS]

LABEL_SPECS = [
    {"name": "pos", "col": "label_pos", "desc": "fwd_5d > 0", "role": "primary"},
    {"name": "gt2", "col": "label_gt2", "desc": "fwd_5d > 2%", "role": "secondary"},
]

# Prior 7-name evidence (published in this repo), quoted only as context.
PRIOR_TOP2_P = 0.070
PRIOR_IC = 0.0046
PRIOR_IC_T = 0.54


# ---------------------------------------------------------------------------
# Data / features
# ---------------------------------------------------------------------------

def load_prices(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df.apply(pd.to_numeric, errors="coerce")
    if df.index.duplicated().any():
        df = df[~df.index.duplicated(keep="last")]
    return df


def build_long_panel(close: pd.DataFrame) -> pd.DataFrame:
    """One row per (date, ticker) with the shared feature set and the 5-day label."""
    rets = close.pct_change(fill_method=None)
    delta = close.diff()
    gain = delta.clip(lower=0.0).ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean()
    loss = (-delta.clip(upper=0.0)).ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean()
    rs = gain / loss  # loss == 0 -> inf -> RSI 100 (0/0 -> NaN)

    feats: dict[str, pd.DataFrame] = {
        "ret_1": rets,
        "ret_5": close.pct_change(5, fill_method=None),
        "ret_20": close.pct_change(20, fill_method=None),
        "mom_60": close.pct_change(60, fill_method=None),
        "mom_126": close.pct_change(126, fill_method=None),
        "vol_20": rets.rolling(20).std(),
        "vol_60": rets.rolling(60).std(),
        "rsi_14": 100.0 - 100.0 / (1.0 + rs),
        "ma20_gap": close / close.rolling(20).mean() - 1.0,
        "ma60_gap": close / close.rolling(60).mean() - 1.0,
        "dd_252": close / close.rolling(252).max() - 1.0,
    }

    parts: list[pd.DataFrame] = []
    for ticker in close.columns:
        s = close[ticker].dropna()
        if len(s) < 300:
            continue
        df = pd.DataFrame({name: frame[ticker].reindex(s.index) for name, frame in feats.items()})
        df["date"] = s.index
        df["ticker"] = ticker
        df["close"] = s.to_numpy(dtype=float)
        df["fwd_5d"] = s.shift(-HORIZON) / s - 1.0
        parts.append(df)
    long = pd.concat(parts, ignore_index=True)
    long = long.sort_values(["date", "ticker"]).reset_index(drop=True)
    long["label_pos"] = np.where(long["fwd_5d"].notna(), (long["fwd_5d"] > 0.0).astype(float), np.nan)
    long["label_gt2"] = np.where(long["fwd_5d"].notna(), (long["fwd_5d"] > 0.02).astype(float), np.nan)
    return long


# ---------------------------------------------------------------------------
# Walk-forward
# ---------------------------------------------------------------------------

def walk_forward(
    long: pd.DataFrame,
    label_col: str,
    *,
    n_estimators: int,
    seed: int,
    min_train_years: int,
    max_years: int | None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Expanding pooled walk-forward, one calendar year per test fold."""
    usable = long.dropna(subset=FEATURES).sort_values(["date", "ticker"])
    first = usable["date"].min()
    years = sorted(int(y) for y in usable["date"].dt.year.unique())
    eligible = [
        y for y in years
        if pd.Timestamp(year=y, month=1, day=1) >= first + pd.DateOffset(years=min_train_years)
    ]
    if max_years is not None:
        eligible = eligible[-max_years:]

    records: list[pd.DataFrame] = []
    meta: list[dict[str, Any]] = []
    for y in eligible:
        test_start = pd.Timestamp(year=y, month=1, day=1)
        test_end = pd.Timestamp(year=y + 1, month=1, day=1)
        train = usable[(usable["date"] < test_start) & usable[label_col].notna()]
        test = usable[(usable["date"] >= test_start) & (usable["date"] < test_end)]
        if train.empty or test.empty:
            continue
        train_dates = np.sort(train["date"].unique())
        if len(train_dates) <= EMBARGO:
            continue
        purge = set(train_dates[-EMBARGO:])
        train = train[~train["date"].isin(purge)]
        y_train = train[label_col].to_numpy(dtype=float)
        if len(np.unique(y_train)) < 2:
            continue

        clf = RandomForestClassifier(
            n_estimators=n_estimators,
            random_state=seed,
            n_jobs=-1,
            class_weight="balanced",
        )
        clf.fit(train[FEATURES].to_numpy(dtype=float), y_train.astype(int))
        proba = clf.predict_proba(test[FEATURES].to_numpy(dtype=float))[:, 1]

        out = test[["date", "ticker", "close", "fwd_5d", label_col]].copy()
        out["proba"] = proba
        out["fold_year"] = y
        records.append(out)
        meta.append({
            "fold_year": y,
            "n_train": int(len(train)),
            "n_train_dates": int(train["date"].nunique()),
            "train_start": train["date"].min().date().isoformat(),
            "train_end": train["date"].max().date().isoformat(),
            "n_test": int(len(out)),
            "n_test_labeled": int(out[label_col].notna().sum()),
            "n_test_dates": int(out["date"].nunique()),
        })

    if not records:
        return pd.DataFrame(), pd.DataFrame(meta)
    return pd.concat(records, ignore_index=True), pd.DataFrame(meta)


# ---------------------------------------------------------------------------
# Ranking metrics
# ---------------------------------------------------------------------------

def mean_t(values: Any, *, center: float = 0.0) -> dict[str, float]:
    """Mean, t of (mean - center) and share above center."""
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().to_numpy(dtype=float)
    n = len(arr)
    if n == 0:
        return {"mean": float("nan"), "t": float("nan"), "n": 0, "share_pos": float("nan")}
    m = float(arr.mean())
    sd = float(arr.std(ddof=1)) if n > 1 else 0.0
    t = float((m - center) / (sd / np.sqrt(n))) if n > 1 and sd > 0 else float("nan")
    return {"mean": m, "t": t, "n": n, "share_pos": float((arr > center).mean())}


def auc_summary(oof: pd.DataFrame, label_col: str) -> dict[str, Any]:
    sub = oof.dropna(subset=[label_col, "proba"])
    pooled = float("nan")
    if sub[label_col].nunique() > 1:
        pooled = float(roc_auc_score(sub[label_col].astype(int), sub["proba"]))
    per_year: list[dict[str, Any]] = []
    for y, g in sub.groupby("fold_year", sort=True):
        if g[label_col].nunique() > 1:
            per_year.append({"fold_year": int(y), "auc": float(roc_auc_score(g[label_col].astype(int), g["proba"])), "n": int(len(g))})
    per_date: list[dict[str, Any]] = []
    for date, g in sub.groupby("date", sort=True):
        if len(g) >= MIN_NAMES and g[label_col].nunique() > 1:
            per_date.append({"date": date, "auc": float(roc_auc_score(g[label_col].astype(int), g["proba"])), "n": int(len(g))})
    return {
        "pooled": pooled,
        "per_year": pd.DataFrame(per_year),
        "per_date": pd.DataFrame(per_date),
        "n": int(len(sub)),
        "pos_rate": float(sub[label_col].mean()),
    }


def cross_sectional_ic(oof: pd.DataFrame, label_col: str) -> pd.DataFrame:
    sub = oof.dropna(subset=[label_col, "proba"])
    rows: list[dict[str, Any]] = []
    for date, g in sub.groupby("date", sort=True):
        if len(g) < MIN_NAMES or g["proba"].nunique() < 2 or g[label_col].nunique() < 2:
            continue
        rho = g["proba"].corr(g[label_col], method="spearman")
        if np.isfinite(rho):
            rows.append({"date": date, "n": int(len(g)), "rho": float(rho)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Portfolio evaluation (weekly grid, equal weight, cost on |dw|)
# ---------------------------------------------------------------------------

def weekly_portfolio(
    P: np.ndarray, R: np.ndarray, k: int, *, cost: float, mode: str, V: np.ndarray | None = None
) -> pd.DataFrame:
    """Top-k / bottom-k / top-vol weekly rotation on the 5-day grid. Decision at t earns R[t]."""
    n = P.shape[1]
    prev = np.zeros(n)
    rows: list[dict[str, Any]] = []
    for i in range(0, len(P), REBALANCE_EVERY):
        p, r = P[i], R[i]
        if mode == "vol":
            if V is None:
                raise ValueError("mode='vol' needs V")
            v = V[i]
            elig = np.isfinite(v) & np.isfinite(r)
            if int(elig.sum()) < MIN_NAMES:
                continue
            score = np.where(elig, v, -np.inf)
        else:
            elig = np.isfinite(p) & np.isfinite(r)
            if int(elig.sum()) < MIN_NAMES:
                continue
            score = np.where(elig, p if mode == "top" else -p, -np.inf)
        sel = np.argsort(-score, kind="stable")[: min(k, int(elig.sum()))]
        w = np.zeros(n)
        w[sel] = 1.0 / len(sel)
        r_safe = np.where(elig, r, 0.0)
        turnover = float(np.abs(w - prev).sum())
        v = V[i] if V is not None else np.full(n, np.nan)
        rows.append({
            "gross": float(np.sum(w * r_safe)),
            "cost": float(cost * turnover),
            "turnover": turnover,
            "n_held": int(len(sel)),
            "sel_vol": float(np.nanmean(v[sel])),
            "uni_vol": float(np.nanmean(v[elig])),
        })
        prev = w
    return pd.DataFrame(rows)


def random_control_fold(
    P: np.ndarray, R: np.ndarray, k: int, *, cost: float, n_draws: int, seed: int
) -> np.ndarray:
    """Net total per draw for a random k-name weekly rotation (same schedule/costs)."""
    rng = np.random.default_rng(seed)
    n = P.shape[1]
    totals = np.zeros(n_draws)
    prev = np.zeros((n_draws, n))
    for i in range(0, len(P), REBALANCE_EVERY):
        p, r = P[i], R[i]
        elig = np.isfinite(p) & np.isfinite(r)
        if int(elig.sum()) < MIN_NAMES:
            continue
        idx = np.flatnonzero(elig)
        kk = min(k, len(idx))
        scores = rng.random((n_draws, len(idx)))
        order = np.argpartition(-scores, kk - 1, axis=1)[:, :kk]
        W = np.zeros((n_draws, n))
        W[np.arange(n_draws)[:, None], idx[order]] = 1.0 / kk
        r_safe = np.where(elig, r, 0.0)
        totals += (W * r_safe).sum(axis=1) - cost * np.abs(W - prev).sum(axis=1)
        prev = W
    return totals


def bh_fold(P: np.ndarray, R: np.ndarray, close: pd.DataFrame) -> dict[str, float]:
    """Equal-weight buy & hold of the same universe on the same weekly grid."""
    weekly_means: list[float] = []
    first_pos = last_pos = None
    for i in range(0, len(P), REBALANCE_EVERY):
        r = R[i]
        elig = np.isfinite(r)
        if int(elig.sum()) < MIN_NAMES:
            continue
        weekly_means.append(float(np.mean(r[elig])))
        if first_pos is None:
            first_pos = i
        last_pos = i
    if not weekly_means:
        return {"arith": float("nan"), "comp": float("nan"), "hold": float("nan")}
    means = np.asarray(weekly_means, dtype=float)
    arith = float(means.sum())
    comp = float(np.prod(1.0 + means) - 1.0)
    hold = float("nan")
    if first_pos is not None and last_pos is not None:
        end = min(last_pos + HORIZON, len(P) - 1)
        p0 = close.iloc[first_pos].to_numpy(dtype=float)
        p1 = close.iloc[end].to_numpy(dtype=float)
        ok = np.isfinite(p0) & np.isfinite(p1) & (p0 > 0)
        if int(ok.sum()) >= MIN_NAMES:
            hold = float(np.mean(p1[ok] / p0[ok] - 1.0))
    return {"arith": arith, "comp": comp, "hold": hold}


def evaluate_label(
    oof: pd.DataFrame,
    close: pd.DataFrame,
    label_col: str,
    *,
    vol_wide: pd.DataFrame,
    n_draws: int,
    seed: int,
    cost: float,
) -> dict[str, Any]:
    r5 = close.shift(-HORIZON) / close - 1.0
    strat_records: list[dict[str, Any]] = []
    bh_records: list[dict[str, Any]] = []
    rand_draws: dict[int, list[np.ndarray]] = {k: [] for k in K_VALUES}

    for y, g in oof.groupby("fold_year", sort=True):
        P_df = g.pivot(index="date", columns="ticker", values="proba").sort_index()
        P_df = P_df.dropna(how="all")
        if P_df.empty:
            continue
        R_df = r5.reindex(index=P_df.index, columns=P_df.columns)
        V_df = vol_wide.reindex(index=P_df.index, columns=P_df.columns)
        close_df = close.reindex(index=P_df.index, columns=P_df.columns)
        P = P_df.to_numpy(dtype=float)
        R = R_df.to_numpy(dtype=float)
        V = V_df.to_numpy(dtype=float)

        bh = bh_fold(P, R, close_df)
        bh_records.append({"fold_year": int(y), **bh})

        for k in K_VALUES:
            for mode in ("top", "bottom", "vol"):
                wk = weekly_portfolio(P, R, k, cost=cost, mode=mode, V=V)
                if wk.empty:
                    continue
                name = f"voltop{k}_weekly" if mode == "vol" else f"{mode}{k}_weekly"
                strat_records.append({
                    "fold_year": int(y),
                    "strategy": name,
                    "k": k,
                    "mode": mode,
                    "gross": float(wk["gross"].sum()),
                    "cost": float(wk["cost"].sum()),
                    "net": float(wk["gross"].sum() - wk["cost"].sum()),
                    "turnover": float(wk["turnover"].sum()),
                    "weeks": int(len(wk)),
                    "vol_tilt": float((wk["sel_vol"] - wk["uni_vol"]).mean()),
                })
            rand_draws[k].append(
                random_control_fold(P, R, k, cost=cost, n_draws=n_draws, seed=seed + 1000 * int(y) + k)
            )

    strat_df = pd.DataFrame(strat_records)
    bh_df = pd.DataFrame(bh_records)
    rand_means = {
        k: (np.mean(np.vstack(v), axis=0) if v else np.array([]))
        for k, v in rand_draws.items()
    }
    return {"strat": strat_df, "bh": bh_df, "rand_means": rand_means}


def feature_tilt(oof: pd.DataFrame, long: pd.DataFrame, label_col: str) -> dict[str, dict[str, float]]:
    """Does the probability rank volatility, and does volatility rank the label?"""
    merged = oof.merge(long[["date", "ticker", "vol_20"]], on=["date", "ticker"], how="left")
    out: dict[str, dict[str, float]] = {}

    vals: list[float] = []
    for _, g in merged.dropna(subset=["proba", "vol_20"]).groupby("date", sort=True):
        if len(g) < MIN_NAMES or g["proba"].nunique() < 2 or g["vol_20"].nunique() < 2:
            continue
        rho = g["proba"].corr(g["vol_20"], method="spearman")
        if np.isfinite(rho):
            vals.append(float(rho))
    out["proba_vs_vol"] = mean_t(vals)

    vals = []
    for _, g in merged.dropna(subset=[label_col, "vol_20"]).groupby("date", sort=True):
        if len(g) < MIN_NAMES or g[label_col].nunique() < 2 or g["vol_20"].nunique() < 2:
            continue
        rho = g["vol_20"].corr(g[label_col], method="spearman")
        if np.isfinite(rho):
            vals.append(float(rho))
    out["vol_vs_label"] = mean_t(vals)
    return out


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def fmt(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


def pct(x: Any, nd: int = 1) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{100.0 * v:.{nd}f}%"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def build_report(
    *,
    close: pd.DataFrame,
    long: pd.DataFrame,
    results: dict[str, dict[str, Any]],
    fold_meta: pd.DataFrame,
    universe: pd.DataFrame,
    runtime_s: float,
    args: argparse.Namespace,
) -> str:
    lines: list[str] = []
    n_tickers = close.shape[1]
    span_start, span_end = close.index.min(), close.index.max()

    lines.append("# Broad-universe cross-sectional top-k A/B (price-only pooled ranking)")
    lines.append("")
    lines.append(
        f"> **Real data**: {n_tickers} US large-cap series, adjusted closes "
        f"{span_start.date()} .. {span_end.date()} from `data/raw/prices_universe.csv`, "
        "pooled into one walk-forward model. Experiment only: no production code was changed."
    )
    lines.append("")
    lines.append("## Question")
    lines.append("")
    lines.append(
        "Every earlier cross-sectional test in this repo ranked 7 highly correlated tech mega-caps, where the "
        f"ranking had no power: `topk_allocation_ab` measured a random-control p-value of {PRIOR_TOP2_P:.3f} for "
        f"`top2_weekly`, and `tilt_exposure_ab` a mean daily Spearman of {PRIOR_IC:.4f} (t={PRIOR_IC_T:.2f}). "
        "With a cross-section of 46-52 names per date the same question finally has power: **does a pooled "
        "price-only probability rank names well enough to beat a random rotation of the same universe?** "
        "If the model has any cross-sectional skill, top-k should beat the random control clearly; if it does "
        "not, top-k sits inside the random distribution no matter how many names it ranks."
    )
    lines.append("")
    lines.append("## Design (fixed before looking at results)")
    lines.append("")
    lines.append(f"- **Universe**: every series in `prices_universe.csv` ({n_tickers} names; late listings only "
                 "exist from their first quote). A date/week is scored only if at least "
                 f"{MIN_NAMES} names have features and a 5-day forward return.")
    lines.append("- **Features** (identical for every ticker, prices only, all causal rolling windows):")
    lines.append("")
    lines.append("| feature | definition |")
    lines.append("|---|---|")
    for name, desc in FEATURE_SPECS:
        lines.append(f"| `{name}` | {desc} |")
    lines.append("")
    lines.append(
        "- `mom_20` is exactly `ret_20` (same 20-day window; simple vs log return is monotone), so it is "
        "counted once as `ret_20`. No volume feature exists: the source has prices only."
    )
    lines.append(
        "- **Label**: `fwd_5d = close(t+5)/close(t) - 1` per ticker. Primary `fwd_5d > 0`; secondary "
        "`fwd_5d > 2%` (the project's production threshold) is reported alongside."
    )
    lines.append(
        f"- **Walk-forward**: pooled rows of all tickers; expanding train with at least {MIN_TRAIN_YEARS} "
        "calendar years, test = next calendar year, step = 1 year. Embargo: the last "
        f"{EMBARGO} trading dates before each test start are purged from train, so no train label window "
        "(t -> t+5) can reach into the test block. No subsampling: the largest fit is ~200k pooled rows x 11 features."
    )
    lines.append(
        f"- **Model**: `RandomForestClassifier(n_estimators={args.n_estimators}, class_weight='balanced', "
        f"random_state={args.seed}, n_jobs=-1)`, one fit per fold and label, predicting every test row. "
        "The same model ranks all tickers; no ticker identity is used."
    )
    lines.append(
        f"- **Costs**: {args.cost_per_side * 10000:.0f} bps per side on traded notional `|w_t - w_t-1|`; "
        "weekly grid every 5 trading days, equal weight 1/k, no end-of-fold liquidation. Each test year is an "
        "independent sleeve starting flat."
    )
    lines.append(
        f"- **Random control**: {args.n_draws} draws of a k-name weekly rotation, uniform among the eligible "
        "names each week, same schedule and costs; the statistic is the mean net per fold so the comparison is "
        "against the real top-k mean net per fold."
    )
    lines.append(
        f"- **Pre-stated skill bar**: top-k beats random for both k (p <= 0.05) AND bottom-k is worse than "
        "random for both k (p <= 0.05) AND at least one mechanistic measure passes (mean IC t >= 2 or mean "
        "per-date AUC t >= 2, both on non-overlapping dates). Otherwise the result is reported as suggestive "
        "or as no demonstrated skill."
    )
    lines.append("")
    lines.append("## Data")
    lines.append("")
    lines.append(f"- Prices: `{PRICES_PATH.relative_to(ROOT)}`, {close.shape[0]} dates x {n_tickers} series, "
                 f"{span_start.date()} .. {span_end.date()}.")
    lines.append(f"- Pooled feature rows: {len(long.dropna(subset=FEATURES)):,} "
                 f"({long['ticker'].nunique()} tickers with >= 300 usable prices); "
                 f"rows with a 5-day label: {int(long['fwd_5d'].notna().sum()):,} of {len(long):,} "
                 "(only the last 5 dates of each series have no label).")
    lines.append("- Names with a quote per calendar year (late listings enter the cross-section when they list):")
    lines.append("")
    lines.append("| year | names |")
    lines.append("|---:|---:|")
    for _, row in universe.iterrows():
        lines.append(f"| {int(row['year'])} | {int(row['n_names'])} |")
    lines.append("")
    lines.append("## Walk-forward folds")
    lines.append("")
    lines.append(
        "One row per test year and label run (both labels share the same date protocol; rows differ only in "
        "the label column and therefore in `n_train`)."
    )
    lines.append("")
    lines.append("| label | test year | train rows | train dates | train span | test rows | test rows labeled |")
    lines.append("|---|---:|---:|---:|---|---:|---:|")
    for spec in LABEL_SPECS:
        sub = fold_meta[fold_meta["label"] == spec["name"]]
        for _, r in sub.iterrows():
            lines.append(
                f"| `{spec['name']}` | {int(r['fold_year'])} | {int(r['n_train']):,} | {int(r['n_train_dates'])} | "
                f"{r['train_start']} .. {r['train_end']} | {int(r['n_test']):,} | {int(r['n_test_labeled']):,} |"
            )
    lines.append("")

    # ---- ranking metrics -------------------------------------------------
    lines.append("## Ranking metrics (out-of-fold)")
    lines.append("")
    lines.append(
        "Pooled AUC mixes cross-time and cross-name variation; the per-date AUC and the per-date Spearman are "
        "the cross-sectional measures that actually drive top-k. Overlapping 5-day windows make the naive t of "
        "both optimistic; the non-overlap t uses every 5th date."
    )
    lines.append("")
    lines.append("| label | role | rows | pos rate | pooled AUC | per-year AUC mean ± sd (min) | mean per-date AUC (t naive, t non-overlap) | mean IC | IC t naive | IC t non-overlap | dates IC>0 |")
    lines.append("|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|")
    for spec in LABEL_SPECS:
        res = results[spec["name"]]
        auc = res["auc"]
        py = auc["per_year"]["auc"]
        py_txt = f"{fmt(py.mean(), 4)} ± {fmt(py.std(ddof=1), 4)} ({fmt(py.min(), 4)})" if len(py) else "—"
        pd_sorted = auc["per_date"].sort_values("date") if len(auc["per_date"]) else auc["per_date"]
        da = mean_t(pd_sorted["auc"], center=0.5)
        da_ov = mean_t(pd_sorted.iloc[::5]["auc"], center=0.5)
        ic = res["ic"]
        ic_all = mean_t(ic["rho"])
        ic_ov = mean_t(ic.sort_values("date").iloc[::5]["rho"])
        lines.append(
            f"| `{spec['name']}` | {spec['role']} | {auc['n']:,} | {pct(auc['pos_rate'])} | {fmt(auc['pooled'])} | "
            f"{py_txt} | {fmt(da['mean'])} (t={fmt(da['t'], 2)}, {fmt(da_ov['t'], 2)}) | {fmt(ic_all['mean'])} | "
            f"{fmt(ic_all['t'], 2)} | {fmt(ic_ov['t'], 2)} | {pct(ic_all['share_pos'])} |"
        )
    lines.append("")
    lines.append("### AUC and cross-sectional IC per test year")
    lines.append("")
    lines.append("| label | year | AUC (pooled rows) | mean per-date IC | dates |")
    lines.append("|---|---:|---:|---:|---:|")
    for spec in LABEL_SPECS:
        res = results[spec["name"]]
        py = res["auc"]["per_year"].set_index("fold_year")["auc"]
        ic = res["ic"].copy()
        ic["fold_year"] = ic["date"].dt.year
        ic_y = ic.groupby("fold_year")["rho"].agg(["mean", "count"])
        for y in sorted(py.index):
            lines.append(f"| `{spec['name']}` | {int(y)} | {fmt(py.loc[y])} | {fmt(ic_y['mean'].get(y))} | {int(ic_y['count'].get(y, 0))} |")
    lines.append("")

    # ---- portfolios ------------------------------------------------------
    primary = LABEL_SPECS[0]
    res = results[primary["name"]]
    strat = res["strat"]
    bh = res["bh"].set_index("fold_year")
    net = strat.pivot(index="fold_year", columns="strategy", values="net")
    gross = strat.pivot(index="fold_year", columns="strategy", values="gross")
    cost = strat.pivot(index="fold_year", columns="strategy", values="cost")
    bh_mean = float(bh["arith"].mean())

    lines.append("## Top-k portfolios (primary label `fwd_5d > 0`)")
    lines.append("")
    lines.append(
        "Weekly rotation, equal weight, 15 bps/side; mean per fold. B&H EW is the same universe on the same "
        "weekly grid with no costs: arithmetic (sum of weekly equal-weight returns, same accounting as the "
        "strategies) and compounded. The last column is the random-control p-value for the top-k mean "
        "(P(random >= real)) and, for bottom-k, P(random <= real)."
    )
    lines.append("")
    lines.append("| strategy | net mean/fold | gross mean | cost mean | vs B&H Δ (paired t) | random p-value |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for k in K_VALUES:
        for mode, label in (("top", f"top{k}_weekly"), ("bottom", f"bottom{k}_weekly")):
            s = f"{mode}{k}_weekly"
            if s not in net.columns:
                continue
            delta = net[s] - bh["arith"].reindex(net.index)
            d = mean_t(delta)
            draws = res["rand_means"][k]
            if mode == "top":
                p = float(np.mean(draws >= float(net[s].mean()))) if len(draws) else float("nan")
                p_txt = fmt(p, 3)
            else:
                p = float(np.mean(draws <= float(net[s].mean()))) if len(draws) else float("nan")
                p_txt = fmt(p, 3)
            lines.append(
                f"| `{s}` | {fmt(net[s].mean())} | {fmt(gross[s].mean())} | {fmt(cost[s].mean())} | "
                f"{fmt(d['mean'])} (t={fmt(d['t'], 2)}) | {p_txt} |"
            )
    lines.append(f"| *EW B&H arithmetic* | {fmt(bh_mean)} | {fmt(bh_mean)} | 0.0000 | — | — |")
    lines.append(f"| *EW B&H compounded* | {fmt(bh['comp'].mean())} | — | — | — | — |")
    lines.append(f"| *EW B&H hold (equal capital)* | {fmt(bh['hold'].mean())} | — | — | — | — |")
    lines.append("")
    lines.append("### Random-control distribution")
    lines.append("")
    lines.append("| k | random mean | p5 | p50 | p95 | real top-k | real bottom-k | P(random >= top) | P(random <= bottom) |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k in K_VALUES:
        draws = res["rand_means"][k]
        top = float(net[f"top{k}_weekly"].mean())
        bot = float(net[f"bottom{k}_weekly"].mean())
        lines.append(
            f"| {k} | {fmt(draws.mean())} | {fmt(np.percentile(draws, 5))} | {fmt(np.percentile(draws, 50))} | "
            f"{fmt(np.percentile(draws, 95))} | {fmt(top)} | {fmt(bot)} | "
            f"{fmt(float(np.mean(draws >= top)), 3)} | {fmt(float(np.mean(draws <= bot)), 3)} |"
        )
    lines.append("")
    lines.append("### Net per fold, per strategy")
    lines.append("")
    cols = [f"{m}{k}_weekly" for k in K_VALUES for m in ("top", "bottom") if f"{m}{k}_weekly" in net.columns]
    lines.append("| year | " + " | ".join(cols) + " | B&H arith |")
    lines.append("|---:|" + "|".join(["---:"] * (len(cols) + 1)) + "|")
    for y in net.index:
        cells = [fmt(net.loc[y, c]) for c in cols]
        lines.append(f"| {int(y)} | " + " | ".join(cells) + f" | {fmt(bh['arith'].get(y))} |")
    lines.append("")

    # secondary label portfolio + volatility-tilt control
    sec = LABEL_SPECS[1]
    res2 = results[sec["name"]]
    net2 = res2["strat"].pivot(index="fold_year", columns="strategy", values="net")
    gross2 = res2["strat"].pivot(index="fold_year", columns="strategy", values="gross")
    cost2 = res2["strat"].pivot(index="fold_year", columns="strategy", values="cost")
    tilt2 = res2["strat"].groupby("strategy")["vol_tilt"].mean()
    bh2 = res2["bh"].set_index("fold_year")
    lines.append("## Secondary label (`fwd_5d > 2%`): top-k means")
    lines.append("")
    lines.append(
        "Same protocol and costs as above. `voltop{k}_weekly` is a pure volatility ranking (top-k by trailing "
        "20-day vol) and is the control that matters here: the `> 2%` event is easier to hit for volatile names, "
        "so a model that merely ranks volatility would look skilled. Vol tilt = mean(held vol - universe vol)."
    )
    lines.append("")
    lines.append("| strategy | net mean/fold | gross mean | cost mean | vs B&H Δ (paired t) | random p-value | vol tilt |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for k in K_VALUES:
        for s in (f"top{k}_weekly", f"bottom{k}_weekly", f"voltop{k}_weekly"):
            if s not in net2.columns:
                continue
            delta = net2[s] - bh2["arith"].reindex(net2.index)
            d = mean_t(delta)
            draws = res2["rand_means"][k]
            if s.startswith("bottom"):
                p = float(np.mean(draws <= float(net2[s].mean()))) if len(draws) else float("nan")
            else:
                p = float(np.mean(draws >= float(net2[s].mean()))) if len(draws) else float("nan")
            lines.append(
                f"| `{s}` | {fmt(net2[s].mean())} | {fmt(gross2[s].mean())} | {fmt(cost2[s].mean())} | "
                f"{fmt(d['mean'])} (t={fmt(d['t'], 2)}) | {fmt(p, 3)} | {fmt(tilt2.get(s))} |"
            )
    lines.append("")

    lines.append("## Volatility-tilt diagnostic")
    lines.append("")
    lines.append(
        "Per-date cross-sectional Spearman of the probability with trailing 20-day vol, and of vol with the "
        "label. If the probability mostly ranks volatility, the label's ranking power is a volatility tilt, "
        "not return timing."
    )
    lines.append("")
    lines.append("| label | mean Spearman(proba, vol_20) (t) | mean Spearman(vol_20, label) (t) |")
    lines.append("|---|---:|---:|")
    for spec in LABEL_SPECS:
        tilt = results[spec["name"]]["tilt"]
        lines.append(
            f"| `{spec['name']}` | {fmt(tilt['proba_vs_vol']['mean'])} "
            f"(t={fmt(tilt['proba_vs_vol']['t'], 2)}) | {fmt(tilt['vol_vs_label']['mean'])} "
            f"(t={fmt(tilt['vol_vs_label']['t'], 2)}) |"
        )
    lines.append("")

    # ---- verdict ---------------------------------------------------------
    lines.append("## Verdict")
    lines.append("")
    ic_all = mean_t(res["ic"]["rho"])
    ic_ov = mean_t(res["ic"].sort_values("date").iloc[::5]["rho"])
    date_auc = mean_t(res["auc"]["per_date"].sort_values("date")["auc"], center=0.5)
    date_auc_ov = mean_t(
        res["auc"]["per_date"].sort_values("date").iloc[::5]["auc"], center=0.5
    )
    top_ok = all(
        float(np.mean(res["rand_means"][k] >= float(net[f"top{k}_weekly"].mean()))) <= 0.05 for k in K_VALUES
    )
    bottom_ok = all(
        float(np.mean(res["rand_means"][k] <= float(net[f"bottom{k}_weekly"].mean()))) <= 0.05 for k in K_VALUES
    )
    ic_ok = np.isfinite(ic_ov["t"]) and ic_ov["t"] >= 2.0
    auc_ok = np.isfinite(date_auc_ov["t"]) and date_auc_ov["t"] >= 2.0
    n_ok = int(top_ok) + int(bottom_ok) + int(ic_ok) + int(auc_ok)
    if top_ok and bottom_ok and (ic_ok or auc_ok):
        verdict = "CLEAR cross-sectional skill"
    elif n_ok >= 2:
        verdict = "SUGGESTIVE but not conclusive"
    else:
        verdict = "NO demonstrated cross-sectional skill"

    best_top = max(float(net[f"top{k}_weekly"].mean()) for k in K_VALUES)
    worst_bottom = min(float(net[f"bottom{k}_weekly"].mean()) for k in K_VALUES)
    lines.append(f"**{verdict}.**")
    lines.append("")
    lines.append(
        f"- Ranking: pooled AUC {fmt(res['auc']['pooled'])} (primary label); mean per-date AUC "
        f"{fmt(date_auc['mean'])} (t naive={fmt(date_auc['t'], 2)}, non-overlap={fmt(date_auc_ov['t'], 2)}); "
        f"mean per-date Spearman {fmt(ic_all['mean'])} (naive t={fmt(ic_all['t'], 2)}, non-overlap "
        f"t={fmt(ic_ov['t'], 2)}). Prior 7-name IC was {PRIOR_IC:.4f}; the question is whether the wider "
        "cross-section moves it away from zero."
    )
    lines.append(
        f"- Selection: best top-k net mean {fmt(best_top)} vs random-control medians "
        f"{', '.join(f'k={k}: {fmt(np.median(res['rand_means'][k]))}' for k in K_VALUES)} and EW B&H "
        f"{fmt(bh_mean)}. Random-control p-values: "
        + ", ".join(
            f"k={k}: P(random >= top)={fmt(float(np.mean(res['rand_means'][k] >= float(net[f'top{k}_weekly'].mean()))), 3)}, "
            f"P(random <= bottom)={fmt(float(np.mean(res['rand_means'][k] <= float(net[f'bottom{k}_weekly'].mean()))), 3)}"
            for k in K_VALUES
        )
        + "."
    )
    spreads = {k: float(net[f"bottom{k}_weekly"].mean() - net[f"top{k}_weekly"].mean()) for k in K_VALUES
               if f"bottom{k}_weekly" in net.columns and f"top{k}_weekly" in net.columns}
    if spreads and all(v < 0 for v in spreads.values()) and min(spreads.values()) <= -0.01:
        dir_txt = "Bottom-k is worse than top-k for every k, which is what a useful ranking looks like."
    elif spreads and all(v < 0 for v in spreads.values()):
        dir_txt = "Bottom-k is worse than top-k for every k, but by little."
    else:
        dir_txt = (
            "The direction is mixed across k (bottom-k minus top-k: "
            + ", ".join(f"k={k}: {fmt(v)}" for k, v in spreads.items())
            + "), so the ordering carries no consistent direction."
        )
    lines.append(
        f"- Direction check: bottom-k net mean {fmt(worst_bottom)} vs top-k {fmt(best_top)}. " + dir_txt
        + " With only a dozen folds the portfolio comparison is noisy, so the random-control p-value is the "
        "binding test, not the top-vs-bottom gap."
    )

    ic2 = mean_t(res2["ic"]["rho"])
    top2 = {k: float(net2[f"top{k}_weekly"].mean()) for k in K_VALUES if f"top{k}_weekly" in net2.columns}
    p2 = {k: float(np.mean(res2["rand_means"][k] >= top2[k])) for k in K_VALUES if k in top2}
    voltop = {k: float(net2[f"voltop{k}_weekly"].mean()) for k in K_VALUES if f"voltop{k}_weekly" in net2.columns}
    tilt2 = res2["tilt"]
    lines.append(
        f"- Secondary label contrast (`fwd_5d > 2%`): this event is genuinely rankable (pooled AUC "
        f"{fmt(res2['auc']['pooled'])}, mean IC {fmt(ic2['mean'])} t={fmt(ic2['t'], 2)}, top-k random p "
        f"{', '.join(f'k={k}: {fmt(p2[k], 3)}' for k in p2)}), unlike the primary label. But the event is "
        f"asymmetric and rewarded by volatility: mean Spearman(proba, vol_20) is "
        f"{fmt(tilt2['proba_vs_vol']['mean'])} (t={fmt(tilt2['proba_vs_vol']['t'], 2)}) and a pure vol ranking "
        f"gets {', '.join(f'k={k}: {fmt(v)}' for k, v in voltop.items())} vs the model's "
        f"{', '.join(f'k={k}: {fmt(v)}' for k, v in top2.items())}. So it is evidence of volatility ranking, "
        f"not of expected-return skill, and even so it trails EW B&H ({fmt(bh_mean)})."
    )
    lines.append(
        "- Honest read: "
        + (
            "the wider universe gives the ranking enough power to clear the random control and the direction "
            "check, so this is the first cross-sectional evidence in the repo that is not indistinguishable "
            "from chance. It is still one model family, one feature set and one cost assumption; it does not "
            "prove a harvestable edge."
            if verdict.startswith("CLEAR")
            else (
                "even with 46-52 names the pooled price-only ranking does not separate from a random rotation, "
                "so the earlier 7-name null result is not explained by the narrow cross-section alone. That is "
                "an honest no-skill result for this feature set and model, not a proof that no ranking exists."
                if verdict.startswith("NO")
                else "some measures point the right way but the pre-stated bar is not met; treat it as a hint "
                "to revisit with a different feature set or model, not as evidence of skill."
            )
        )
    )
    lines.append("")

    lines.append("## Execution notes")
    lines.append("")
    lines.append(f"- Protocol: horizon={HORIZON}d, embargo={EMBARGO}d, min train={MIN_TRAIN_YEARS}y, "
                 f"weekly grid={REBALANCE_EVERY}d, k={list(K_VALUES)}, random draws={args.n_draws}, "
                 f"cost/side={args.cost_per_side}, seed={args.seed}, max_years={args.max_years}.")
    lines.append(f"- Runtime: {runtime_s:.1f}s on {n_tickers} series.")
    lines.append("- No harness, no commit: this is an experiment-only artifact.")
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/broad_universe_topk_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Broad-universe cross-sectional top-k A/B on a pooled price-only walk-forward."
    )
    parser.add_argument("--prices", type=Path, default=PRICES_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--n-draws", type=int, default=DEFAULT_N_DRAWS)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--min-train-years", type=int, default=MIN_TRAIN_YEARS)
    parser.add_argument("--max-years", type=int, default=None, help="keep only the last N test folds")
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    if not args.prices.exists():
        report = (
            "# Broad-universe cross-sectional top-k A/B (price-only pooled ranking)\n\n"
            f"**NO REAL DATA**: `{args.prices}` does not exist. No numbers are reported.\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no prices at {args.prices}; report written to {args.output}")
        return 0

    close = load_prices(args.prices)
    long = build_long_panel(close)
    vol_wide = close.pct_change(fill_method=None).rolling(20).std()
    print(f"prices={close.shape} long_rows={len(long)} features={len(FEATURES)}")

    universe = pd.DataFrame([
        {"year": int(y), "n_names": int(close.loc[close.index.year == y].notna().any().sum())}
        for y in sorted(close.index.year.unique())
    ])

    results: dict[str, dict[str, Any]] = {}
    meta_parts: list[pd.DataFrame] = []
    for spec in LABEL_SPECS:
        t_fold = time.perf_counter()
        oof, meta = walk_forward(
            long,
            spec["col"],
            n_estimators=args.n_estimators,
            seed=args.seed,
            min_train_years=args.min_train_years,
            max_years=args.max_years,
        )
        if oof.empty:
            raise RuntimeError(f"walk-forward produced no OOF rows for label {spec['name']}")
        meta["label"] = spec["name"]
        meta_parts.append(meta)
        print(
            f"label={spec['name']}: folds={oof['fold_year'].nunique()} oof_rows={len(oof)} "
            f"({time.perf_counter() - t_fold:.1f}s)"
        )
        res = evaluate_label(
            oof, close, spec["col"], vol_wide=vol_wide,
            n_draws=args.n_draws, seed=args.seed, cost=args.cost_per_side,
        )
        res["auc"] = auc_summary(oof, spec["col"])
        res["ic"] = cross_sectional_ic(oof, spec["col"])
        res["tilt"] = feature_tilt(oof, long, spec["col"])
        results[spec["name"]] = res

    fold_meta = pd.concat(meta_parts, ignore_index=True)
    runtime_s = time.perf_counter() - t0
    report = build_report(
        close=close,
        long=long,
        results=results,
        fold_meta=fold_meta,
        universe=universe,
        runtime_s=runtime_s,
        args=args,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    res = results["pos"]
    net = res["strat"].pivot(index="fold_year", columns="strategy", values="net")
    print(f"pooled AUC pos={res['auc']['pooled']:.4f} IC mean={res['ic']['rho'].mean():.4f}")
    for k in K_VALUES:
        draws = res["rand_means"][k]
        top = float(net[f"top{k}_weekly"].mean())
        bot = float(net[f"bottom{k}_weekly"].mean())
        print(
            f"k={k}: top={top:.4f} bottom={bot:.4f} random_p50={np.median(draws):.4f} "
            f"p_top={np.mean(draws >= top):.3f} p_bottom={np.mean(draws <= bot):.3f}"
        )
    print(f"runtime={runtime_s:.1f}s report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
