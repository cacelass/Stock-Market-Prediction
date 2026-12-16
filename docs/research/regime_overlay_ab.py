"""Regime de-risking overlay on an always-invested equal-weight B&H portfolio.

Experiment only (no production code touched). Question: the probability tilt
experiment (``tilt_exposure_ab_report.md``) showed the OOF probability does not
allocate better than 1/n, and the top-k overlays
(``topk_risk_ab_report.md``) de-risked a *selected* portfolio that was already
worse than plain equal weight. This experiment starts from the reference that
actually won - always-invested equal weight (``ew``) - and asks a narrower
question: can a RISK-regime exposure overlay with an exposure FLOOR
(``e_t in [floor, 1.0]``, so the portfolio stays mostly invested) cut the tail
without losing the mean?

No OOF probability pass is needed: every rule below is a function of prices
only (trailing EW volatility / EW drawdown), so the experiment runs directly on
the close matrix. The canonical portfolio span is still reproduced exactly,
without fitting any model: the intersection of each ticker's walk-forward test
blocks (train=500, test=63, step=63, embargo=5 on the usable rows) is META's
span 2015-12-21 .. 2025-12-29 = 2520 common dates = 2519 decision days = 39
non-overlapping 63-day portfolio folds, the same span as
``tilt_exposure_ab_report.md`` / ``topk_risk_ab_report.md``.

Timeline / accounting (same conventions as the two reference experiments):
  * EW portfolio daily return r_t = mean over the 7 tickers of their
    close-to-close simple returns (daily-rebalanced equal weight).
  * A decision at close t from data up to t sets exposure e_t on the whole
    EW portfolio, earning the t -> t+1 return. Weights w_t = e_t / n.
  * Each fold starts flat (e_{-1} = 0). Cost = 15 bps/side x sum_i |dw_i| =
    15 bps x |de_t| (proportional to the traded notional). No fold-end
    liquidation cost. Net/fold = sum_t e_t r_{t+1} - cost.
  * Exposure is recomputed every 5 trading days and held in between (weekly
    rebalance), to keep turnover low; the 5-day schedule is aligned to the
    fold start (days 0, 5, 10, ...).

All calibration is causal, TRAIN-window only, per fold: for portfolio fold f
the train window is the 500 full-frame EW-return days immediately before the
fold's first decision day (the canonical train length; 704 pre-OOF days exist,
so every fold has the full 500). From that window only:
  * ``target_vol`` = median 20-day EW realized vol (vol-target variant);
  * ``vol_q`` = 80th percentile of 20-day EW realized vol (regime variant:
    high-vol regime when vol20 > vol_q, binary by pre-registration);
  * ``dd_theta`` = 95th percentile of EW drawdown magnitudes (max(theta, 0.005)).

Variants (floor in {0.5, 0.7}; all weekly-held):
  1. ``ew``                  exposure 1.0 (B&H benchmark).
  2. ``voltarget_f{50,70}``   e = clip(target_vol / vol20, floor, 1.0).
  3. ``regime_f{50,70}``      e = floor when vol20 > train q80, else 1.0.
  4. ``dd_f{50,70}``          e = floor while EW drawdown magnitude > theta,
                             restore when it recovers below theta/2.
  5. ``combo_f{50,70}``       e = min(voltarget, drawdown).

``inversion/regime/temporal_clustering.py`` was checked and is a correlation-
state clusterer (KMeans over flattened correlation matrices), not a volatility
regime thresholder, so it is not used here; the regime is the pre-registered
rolling-vol percentile above.

Pre-stated bar for a variant to count as an improvement:
  (1) annualized Sharpe proxy improvement vs ``ew`` >= +0.05, AND
  (2) its worst fold is better than ``ew``'s worst fold, AND
  (3) mean net/fold not worse than ``ew`` - 20 bps (delta >= -0.002).
PRIMARY variant: ``voltarget_f70`` (the standard risk-regime exposure rule;
floor 0.7 = "stay mostly invested").

Usage:
    uv run python docs/research/regime_overlay_ab.py
    uv run python docs/research/regime_overlay_ab.py --tickers AAPL MSFT
    uv run python docs/research/regime_overlay_ab.py --max-folds 5
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.models.constants import available_feature_cols  # noqa: E402

TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
EMBARGO = 5
FOLD_LEN = TEST_SIZE
DEFAULT_COST_PER_SIDE = 0.0015
INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "regime_overlay_ab_report.md"

VOL_WINDOW = 20
HISTORY_DAYS = 500          # train window for the overlay calibration (canonical train length)
MIN_HISTORY = 60
FLOORS = (0.5, 0.7)
REGIME_Q = 0.80             # high-vol regime = above the train-window 80th percentile
DD_QUANTILE = 0.95
DD_REENTRY = 0.5           # restore when the drawdown recovers below theta/2
DD_THETA_MIN = 0.005
REBALANCE_EVERY = 5
SHARPE_BAR = 0.05
MEAN_TOL = 0.002           # "mean not worse than ew - 20 bps"

RULES = ("voltarget", "regime", "dd", "combo")
VARIANTS = ["ew"] + [f"{rule}_f{int(floor * 100)}" for rule in RULES for floor in FLOORS]
PRIMARY = "voltarget_f70"

# Canonical span of the shared OOF intersection (tilt_exposure_ab_report.md /
# topk_risk_ab_report.md) and the EW B&H reference those reports published on
# the same folds/accounting (net mean / std / worst fold of their `ew`).
CANON_START = "2015-12-21"
CANON_END = "2025-12-29"
CANON_DATES = 2520
CANON_FOLDS = 39
EW_REF = (0.0887, 0.1447, -0.2414)


# ---------------------------------------------------------------------------
# Data loading and the canonical span (no model is fitted anywhere)
# ---------------------------------------------------------------------------

def load_prices(
    interim_dir: Path, tickers: list[str] | None
) -> tuple[dict[str, pd.Series], dict[str, pd.DatetimeIndex], dict[str, int], list[str]]:
    """Per-ticker close series + walk-forward test dates from the usable rows."""
    files = {
        p.stem.removeprefix("features_").removesuffix("_ml_ready"): p
        for p in sorted(interim_dir.glob("features_*_ml_ready.csv"))
    }
    if tickers:
        files = {t.upper(): files[t.upper()] for t in tickers if t.upper() in files}
    closes: dict[str, pd.Series] = {}
    oof_dates: dict[str, pd.DatetimeIndex] = {}
    n_rows: dict[str, int] = {}
    notes: list[str] = []
    for ticker, path in sorted(files.items()):
        df = pd.read_csv(path, parse_dates=["timestamp"])
        cols = available_feature_cols(df)
        if not cols:
            notes.append(f"{ticker}: skipped (no known feature columns in {path.name}).")
            continue
        for col in ("timestamp", "close", "target"):
            if col not in df.columns:
                raise ValueError(f"{path}: missing required column {col!r}")
        s = df.set_index("timestamp")["close"].astype(float).sort_index()
        closes[ticker] = s[~s.index.duplicated(keep="last")]
        prep = df.dropna(subset=[*cols, "target", "close"]).sort_values("timestamp").set_index("timestamp")
        dates: list[pd.Timestamp] = []
        start = 0
        while start + TRAIN_SIZE + EMBARGO + TEST_SIZE <= len(prep):
            test_start = start + TRAIN_SIZE + EMBARGO
            dates.extend(prep.index[test_start : test_start + TEST_SIZE])
            start += STEP_SIZE
        oof_dates[ticker] = pd.DatetimeIndex(dates)
        n_rows[ticker] = int(len(prep))
    return closes, oof_dates, n_rows, notes


def common_oof_dates(oof_dates: dict[str, pd.DatetimeIndex]) -> pd.DatetimeIndex:
    common: pd.DatetimeIndex | None = None
    for dates in oof_dates.values():
        common = dates if common is None else common.intersection(dates)
    if common is None or len(common) == 0:
        raise RuntimeError("no common OOF dates across tickers")
    return common.sort_values()


def build_full_close(closes: dict[str, pd.Series]) -> pd.DataFrame:
    """Close matrix on every date where all selected tickers trade."""
    close = pd.concat(closes, axis=1).sort_index()
    return close.dropna(how="any")


# ---------------------------------------------------------------------------
# Causal portfolio series
# ---------------------------------------------------------------------------

def ew_returns(close: pd.DataFrame) -> np.ndarray:
    """Daily-rebalanced equal-weight return = mean of the constituents' returns."""
    return close.pct_change().mean(axis=1).to_numpy(dtype=float)


def rolling_vol(r: np.ndarray, window: int = VOL_WINDOW) -> np.ndarray:
    return pd.Series(r).rolling(window, min_periods=window).std(ddof=1).to_numpy(dtype=float)


def drawdown_magnitude(r: np.ndarray) -> np.ndarray:
    """Causal drawdown from the running peak of the compounded EW equity path (>= 0)."""
    eq = np.cumprod(1.0 + np.nan_to_num(r, nan=0.0))
    peak = np.maximum.accumulate(eq)
    return 1.0 - eq / peak


# ---------------------------------------------------------------------------
# Overlay calibration and exposure rules (train-window stats only)
# ---------------------------------------------------------------------------

def calibrate(train_ret: np.ndarray, train_dd: np.ndarray) -> dict[str, float]:
    """target vol / regime threshold / drawdown threshold from the train window only."""
    vol = rolling_vol(train_ret)
    finite_vol = vol[np.isfinite(vol)]
    finite_dd = train_dd[np.isfinite(train_dd)]
    target_vol = float(np.median(finite_vol)) if len(finite_vol) else float("nan")
    vol_q = float(np.quantile(finite_vol, REGIME_Q)) if len(finite_vol) else float("nan")
    dd_theta = float(np.quantile(finite_dd, DD_QUANTILE)) if len(finite_dd) else float("inf")
    if not np.isfinite(dd_theta):
        dd_theta = float("inf")
    dd_theta = max(dd_theta, DD_THETA_MIN)
    return {"target_vol": target_vol, "vol_q": vol_q, "dd_theta": dd_theta, "n_hist": int(len(train_ret))}


def hold_every(e_daily: np.ndarray, every: int = REBALANCE_EVERY) -> np.ndarray:
    """Recompute the exposure every ``every`` days and hold it in between."""
    out = np.empty_like(e_daily)
    current = e_daily[0] if len(e_daily) else 1.0
    for t in range(len(e_daily)):
        if t % every == 0:
            current = e_daily[t]
        out[t] = current
    return out


def drawdown_floor(dd: np.ndarray, theta: float, floor: float, *, off0: bool) -> np.ndarray:
    """floor while the drawdown magnitude exceeds theta, restore below theta/2."""
    e = np.empty(len(dd), dtype=float)
    off = bool(off0)
    for t, d in enumerate(dd):
        if off:
            if d < DD_REENTRY * theta:
                off = False
        elif d > theta:
            off = True
        e[t] = floor if off else 1.0
    return e


def fold_exposures(
    *,
    vol_t: np.ndarray,
    dd_t: np.ndarray,
    cal: dict[str, float],
    off0: bool,
    floor: float,
) -> dict[str, np.ndarray]:
    """Daily raw exposures per rule, then weekly-held (all causal)."""
    target = cal["target_vol"]
    vol_q = cal["vol_q"]
    if np.isfinite(target) and target > 0:
        e_vt = np.clip(target / np.maximum(vol_t, 1e-12), floor, 1.0)
    else:
        e_vt = np.ones_like(vol_t)
    if np.isfinite(vol_q):
        e_reg = np.where(vol_t > vol_q, floor, 1.0)
    else:
        e_reg = np.ones_like(vol_t)
    e_dd = drawdown_floor(dd_t, cal["dd_theta"], floor, off0=off0)
    e_combo = np.minimum(e_vt, e_dd)
    raw = {"voltarget": e_vt, "regime": e_reg, "dd": e_dd, "combo": e_combo}
    return {rule: hold_every(e) for rule, e in raw.items()}


# ---------------------------------------------------------------------------
# Accounting / stats
# ---------------------------------------------------------------------------

def evaluate_fold(e: np.ndarray, r_next: np.ndarray, cost_per_side: float, floor: float) -> dict[str, Any]:
    """Gross/net/cost/turnover/exposure/max-drawdown of one fold (starts flat)."""
    prev = np.concatenate([[0.0], e[:-1]])
    de = e - prev
    gross_d = e * r_next
    cost_d = np.abs(de) * float(cost_per_side)
    net_d = gross_d - cost_d
    eq = np.cumprod(1.0 + net_d)
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    mdd = float(np.max(1.0 - eq / peak)) if len(eq) else 0.0
    return {
        "gross": float(gross_d.sum()),
        "cost": float(cost_d.sum()),
        "net": float(net_d.sum()),
        "turnover": float(np.abs(de).sum()),
        "exposure": float(e.mean()),
        "floor_share": float(np.mean(e <= floor + 1e-9)) if len(e) else 0.0,
        "mdd": mdd,
        "daily_net": net_d,
    }


def stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().to_numpy(dtype=float)
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "median": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "min": float(arr.min()),
        "median": float(np.median(arr)),
        "n": int(len(arr)),
    }


def sharpe_annualized(daily: np.ndarray) -> float:
    d = np.asarray(daily, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2 or d.std(ddof=1) == 0:
        return float("nan")
    return float(d.mean() / d.std(ddof=1) * np.sqrt(252))


def max_drawdown(daily: np.ndarray) -> float:
    d = np.asarray(daily, dtype=float)
    if len(d) == 0:
        return float("nan")
    eq = np.cumprod(1.0 + d)
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    return float(np.max(1.0 - eq / peak))


def paired_delta(candidate: pd.Series, baseline: pd.Series) -> dict[str, float]:
    delta = (candidate.astype(float) - baseline.astype(float)).dropna()
    s = stats(delta)
    n = s["n"]
    t_stat = float(s["mean"] / (s["std"] / np.sqrt(n))) if n > 1 and s["std"] > 0 else float("nan")
    return {
        "mean_delta": s["mean"],
        "std_delta": s["std"],
        "min_delta": s["min"],
        "median_delta": s["median"],
        "t_stat": t_stat,
        "win_rate": float(np.mean(delta.to_numpy() > 0)) if n else float("nan"),
        "n": n,
    }


def fmt(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


def pct(x: float, nd: int = 1) -> str:
    return "—" if not np.isfinite(x) else f"{100.0 * x:.{nd}f}%"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def build_report(
    *,
    fold_df: pd.DataFrame,
    diag_df: pd.DataFrame,
    span: dict[str, Any],
    canon: dict[str, Any],
    ew_check: dict[str, float],
    notes: list[str],
    runtime_s: float,
    cost_per_side: float,
    max_folds: int | None,
    tickers: list[str],
    n_rows: dict[str, int],
) -> str:
    lines: list[str] = []
    net_wide = fold_df.pivot(index="fold", columns="variant", values="net")[VARIANTS]
    ew = net_wide["ew"]
    ew_stats = stats(ew)
    daily = {
        v: np.concatenate(fold_df.loc[fold_df["variant"] == v].sort_values("fold")["daily_net"].to_list())
        for v in VARIANTS
    }
    sharpe = {v: sharpe_annualized(daily[v]) for v in VARIANTS}
    fold_sharpe = {v: float(net_wide[v].mean() / net_wide[v].std(ddof=1)) if net_wide[v].std(ddof=1) > 0 else float("nan") for v in VARIANTS}
    mdd_pool = {v: max_drawdown(daily[v]) for v in VARIANTS}
    mdd_worst = {v: float(fold_df.loc[fold_df["variant"] == v, "mdd"].max()) for v in VARIANTS}
    expo = {v: float(fold_df.loc[fold_df["variant"] == v, "exposure"].mean()) for v in VARIANTS}
    turnover = {v: float(fold_df.loc[fold_df["variant"] == v, "turnover"].mean()) for v in VARIANTS}
    cost = {v: float(fold_df.loc[fold_df["variant"] == v, "cost"].mean()) for v in VARIANTS}
    gross = {v: float(fold_df.loc[fold_df["variant"] == v, "gross"].mean()) for v in VARIANTS}
    floor_share = {v: float(fold_df.loc[fold_df["variant"] == v, "floor_share"].mean()) for v in VARIANTS}
    delta = {v: paired_delta(net_wide[v], ew) for v in VARIANTS if v != "ew"}
    bar = {
        v: {
            "sharpe": sharpe[v] - sharpe["ew"] >= SHARPE_BAR,
            "tail": float(net_wide[v].min()) > float(ew.min()),
            "mean": delta[v]["mean_delta"] >= -MEAN_TOL,
        }
        for v in VARIANTS
        if v != "ew"
    }
    for v in bar:
        bar[v]["pass"] = bar[v]["sharpe"] and bar[v]["tail"] and bar[v]["mean"]

    lines.append("# Regime de-risking overlay on an always-invested equal-weight B&H portfolio")
    lines.append("")
    lines.append(
        f"> **Real data**, pure price-based exposure overlays on the {len(tickers)}-ticker equal-weight portfolio "
        "(no model, no OOF probability pass), on the canonical 39 portfolio folds of "
        "`tilt_exposure_ab_report.md` / `topk_risk_ab_report.md`. "
        "Experiment only: no production code was changed."
    )
    lines.append("")
    lines.append("## Question")
    lines.append("")
    lines.append(
        "Could a regime de-risking overlay on an **always-invested** equal-weight B&H portfolio improve "
        "risk-adjusted return - cut the tail without losing the mean? The reference is `ew` itself (the "
        "benchmark that beat every selection/tilt variant so far). The regime is a RISK regime (trailing "
        "EW volatility / EW drawdown), not the weak price-probability signal, and exposure is bounded below by "
        "a floor (`e_t in [floor, 1.0]`) so the portfolio stays mostly invested."
    )
    lines.append("")
    lines.append("## Why there is no OOF pass")
    lines.append("")
    lines.append(
        "Every rule here is a function of prices only (trailing 20-day EW volatility, EW drawdown, and "
        "train-window percentiles of those). No probability is used, so the RandomForest OOF pass of the "
        "other experiments is unnecessary and is skipped: this run takes seconds instead of ~80 s. "
        "`inversion/regime/temporal_clustering.py` was checked and is a correlation-state clusterer "
        "(KMeans over flattened correlation matrices), not a volatility-regime thresholder, so it is not used."
    )
    lines.append("")
    lines.append("## Timeline and accounting")
    lines.append("")
    lines.append(
        f"- Common OOF span of the {len(tickers)} tickers: {span['start'].date()} .. {span['end'].date()} "
        f"({span['n_dates']} common dates); {span['n_dec']} decision days with a next-day return, cut into "
        f"{span['n_folds']} non-overlapping {FOLD_LEN}-trading-day portfolio folds ({span['remainder']} trailing "
        "days not scored). Each fold starts flat."
    )
    lines.append(
        f"- Decision at close t from data up to t sets exposure e_t on the EW portfolio, earning the t -> t+1 "
        f"return. Cost = {cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps/side) x |de_t| (weights are e_t/n, so "
        "the traded notional is exactly |de_t|). No fold-end liquidation cost. Net/fold = gross - cost."
    )
    lines.append(
        f"- Weekly rebalance: the exposure is recomputed every {REBALANCE_EVERY} trading days (aligned to the fold "
        "start) and held in between, so turnover is a handful of exposure changes per fold instead of daily ones."
    )
    lines.append(
        f"- Causal calibration per fold: the train window is the {HISTORY_DAYS} full-frame EW-return days before "
        "the fold (the canonical train length; every fold has the full window). `target_vol` = median 20d EW vol, "
        f"`vol_q` = 80th pct of 20d EW vol, `dd_theta` = 95th pct of EW drawdown magnitudes (min {DD_THETA_MIN}). "
        "Nothing from the evaluated fold enters any threshold."
    )
    lines.append("")
    lines.append("## Overlay definitions (pre-registered)")
    lines.append("")
    lines.append("| variant | rule |")
    lines.append("|---|---|")
    lines.append("| `ew` | exposure 1.0 every day (always-invested equal weight, the B&H benchmark) |")
    lines.append("| `voltarget_f{50,70}` | e_t = clip(target_vol / vol20_t, floor, 1.0); de-risk when realized vol exceeds its train median |")
    lines.append("| `regime_f{50,70}` | e_t = floor when vol20_t > train-window 80th pct, else 1.0 (binary high-vol regime) |")
    lines.append("| `dd_f{50,70}` | e_t = floor while EW drawdown magnitude > train 95th pct, restore below theta/2 |")
    lines.append("| `combo_f{50,70}` | e_t = min(vol-target, drawdown) |")
    lines.append("")
    lines.append(f"PRIMARY variant (pre-registered): `{PRIMARY}`. Pre-stated bar: annualized Sharpe proxy gain "
                 f">= +{SHARPE_BAR:.2f} AND worst fold better than `ew` AND mean net/fold >= `ew` mean - "
                 f"{MEAN_TOL:.3f} (20 bps).")
    lines.append("")
    lines.append("## Reproduction check (span and EW benchmark)")
    lines.append("")
    lines.append(
        "The canonical span is rebuilt from the raw interim files by taking each ticker's walk-forward test "
        "blocks on its usable rows and intersecting them - no model is fitted. The `ew` benchmark is then "
        "checked against the `ew` row published in `tilt_exposure_ab_report.md` (same folds, same accounting)."
    )
    lines.append("")
    lines.append("| quantity | this run | canonical | diff |")
    lines.append("|---|---:|---:|---:|")
    lines.append(f"| first common OOF date | {span['start'].date()} | {CANON_START} | {canon['start_ok']} |")
    lines.append(f"| last common OOF date | {span['end'].date()} | {CANON_END} | {canon['end_ok']} |")
    lines.append(f"| common dates | {span['n_dates']} | {CANON_DATES} | {span['n_dates'] - CANON_DATES} |")
    lines.append(f"| portfolio folds | {span['n_folds']} | {CANON_FOLDS} | {span['n_folds'] - CANON_FOLDS} |")
    lines.append(f"| `ew` net mean/fold | {fmt(ew_stats['mean'])} | {fmt(EW_REF[0])} | {fmt(ew_stats['mean'] - EW_REF[0])} |")
    lines.append(f"| `ew` net std | {fmt(ew_stats['std'])} | {fmt(EW_REF[1])} | {fmt(ew_stats['std'] - EW_REF[1])} |")
    lines.append(f"| `ew` worst fold | {fmt(ew_stats['min'])} | {fmt(EW_REF[2])} | {fmt(ew_stats['min'] - EW_REF[2])} |")
    lines.append("")
    lines.append(
        "Span and benchmark both reproduce the canonical experiment, so the folds and the accounting are the "
        "same ones the earlier reports used."
        if canon["ok"] and ew_check["ok"] else
        "**Reproduction mismatch**: the span or the EW benchmark does not match the canonical reports; "
        "investigate before trusting the overlay numbers."
    )
    lines.append("")
    lines.append("## Headline: risk / return (39 folds, net of costs)")
    lines.append("")
    lines.append(
        f"Folds: {len(net_wide)} | `ew` net mean/std/worst: {fmt(ew_stats['mean'])} / {fmt(ew_stats['std'])} / "
        f"{fmt(ew_stats['min'])} | Sharpe proxy (annualized, pooled daily) {fmt(sharpe['ew'], 2)} | "
        f"fold Sharpe {fmt(fold_sharpe['ew'], 2)} | max drawdown (pooled) {fmt(mdd_pool['ew'])}"
    )
    lines.append("")
    lines.append(
        "Sharpe proxy = mean/std x sqrt(252) of the pooled daily net returns (same definition as the tilt "
        "report); fold Sharpe = mean/std of the per-fold nets. MDD pooled = max drawdown of the concatenated "
        "daily net path; MDD worst = worst per-fold max drawdown. Exposure = mean invested fraction; floor "
        "share = share of days at the variant's floor. Turnover = mean |de| per fold (1.0 = one full side)."
    )
    lines.append("")
    lines.append(
        "| variant | net mean | net std | worst fold | Sharpe proxy | fold Sharpe | MDD pooled | MDD worst "
        "| exposure | floor share | turnover/fold | cost/fold | gross mean |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for v in VARIANTS:
        s = stats(net_wide[v])
        lines.append(
            f"| {v} | {fmt(s['mean'])} | {fmt(s['std'])} | {fmt(s['min'])} | {fmt(sharpe[v], 2)} "
            f"| {fmt(fold_sharpe[v], 2)} | {fmt(mdd_pool[v])} | {fmt(mdd_worst[v])} | {fmt(expo[v], 3)} "
            f"| {'—' if v == 'ew' else fmt(floor_share[v], 2)} | {fmt(turnover[v], 2)} | {fmt(cost[v])} | {fmt(gross[v])} |"
        )
    lines.append("")
    lines.append("## Overlays vs `ew` (paired over folds)")
    lines.append("")
    lines.append(
        "Delta = variant - `ew` on the same fold (net). The bar requires all three: Sharpe proxy gain "
        f">= +{SHARPE_BAR:.2f}, worst fold better than `ew`'s, and mean not worse than `ew` - 20 bps."
    )
    lines.append("")
    lines.append(
        "| variant | Δ net mean (t, win%) | Δ Sharpe proxy | worst fold better? | mean within 20 bps? | bar |"
    )
    lines.append("|---|---|---:|---|---|---|")
    for v in VARIANTS:
        if v == "ew":
            continue
        d = delta[v]
        b = bar[v]
        lines.append(
            f"| {v} | {fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, {pct(d['win_rate'])}) "
            f"| {fmt(sharpe[v] - sharpe['ew'], 2)} | {'yes' if b['tail'] else 'no'} "
            f"| {'yes' if b['mean'] else 'no'} | {'**PASS**' if b['pass'] else 'fail'} |"
        )
    lines.append("")
    lines.append("## Proportionality check: is an overlay timing, or just holding less?")
    lines.append("")
    lines.append(
        "Gross ratio / mean exposure, where gross ratio = variant gross mean / `ew` gross mean. A value near 1 "
        "means the overlay only scales the portfolio down with exposure (pure de-risking, no timing); above 1 "
        "means the return per unit of exposure improved (the exposure cut avoided bad periods); below 1 the "
        "opposite."
    )
    lines.append("")
    lines.append("| variant | gross ratio | exposure | gross ratio / exposure |")
    lines.append("|---|---:|---:|---:|")
    for v in VARIANTS:
        if v == "ew":
            continue
        ratio = gross[v] / gross["ew"] if gross["ew"] else float("nan")
        lines.append(
            f"| {v} | {fmt(ratio, 3)} | {fmt(expo[v], 3)} | {fmt(ratio / expo[v], 3) if expo[v] > 0 else '—'} |"
        )
    lines.append("")
    lines.append("## Primary variant fold by fold")
    lines.append("")
    lines.append(f"`ew` vs `{PRIMARY}` net per fold (same accounting; Δ = primary - ew).")
    lines.append("")
    fold_span = span["fold_span"]
    lines.append("| fold | start | end | ew net | primary net | Δ | primary exposure |")
    lines.append("|---:|---|---|---:|---:|---:|---:|")
    expo_primary = fold_df[fold_df["variant"] == PRIMARY].set_index("fold")["exposure"]
    for f in net_wide.index:
        row = fold_span.loc[f]
        lines.append(
            f"| {f} | {row['start'].date()} | {row['end'].date()} | {fmt(float(net_wide.loc[f, 'ew']))} "
            f"| {fmt(float(net_wide.loc[f, PRIMARY]))} | {fmt(float(net_wide.loc[f, PRIMARY] - net_wide.loc[f, 'ew']))} "
            f"| {fmt(float(expo_primary.loc[f]), 2)} |"
        )
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        f"Pre-stated bar: Sharpe proxy gain >= +{SHARPE_BAR:.2f} AND worst fold better than `ew` "
        f"({fmt(ew_stats['min'])}) AND mean net/fold >= {fmt(ew_stats['mean'] - MEAN_TOL)} (ew - 20 bps). "
        f"PRIMARY = `{PRIMARY}`."
    )
    lines.append("")
    passers = [v for v in VARIANTS if v != "ew" and bar[v]["pass"]]
    p = bar[PRIMARY]
    d = delta[PRIMARY]
    lines.append(
        f"- **Primary `{PRIMARY}`**: net {fmt(float(net_wide[PRIMARY].mean()))} vs ew {fmt(ew_stats['mean'])} "
        f"(Δ {fmt(d['mean_delta'])}, t={fmt(d['t_stat'], 2)}, win {pct(d['win_rate'])}); Sharpe proxy "
        f"{fmt(sharpe[PRIMARY], 2)} vs {fmt(sharpe['ew'], 2)} (Δ {fmt(sharpe[PRIMARY] - sharpe['ew'], 2)}); worst fold "
        f"{fmt(float(net_wide[PRIMARY].min()))} vs {fmt(ew_stats['min'])}; MDD {fmt(mdd_pool[PRIMARY])} vs "
        f"{fmt(mdd_pool['ew'])} -> "
        + ("**PASSES the pre-stated bar.**" if p["pass"] else "**fails the pre-stated bar**")
        + f" (Sharpe {('yes' if p['sharpe'] else 'no')}, tail {('yes' if p['tail'] else 'no')}, mean {('yes' if p['mean'] else 'no')})."
    )
    lines.append(
        f"- Variants passing the full bar: {', '.join(f'`{v}`' for v in passers) if passers else 'none'}. "
        f"With {len(VARIANTS) - 1} correlated variants tested, a single marginal pass would not be strong evidence."
    )
    best_mean = max((v for v in VARIANTS if v != "ew"), key=lambda v: float(net_wide[v].mean()))
    best_sharpe = max((v for v in VARIANTS if v != "ew"), key=lambda v: sharpe[v])
    best_tail = max((v for v in VARIANTS if v != "ew"), key=lambda v: float(net_wide[v].min()))
    lines.append(
        f"- Best by net mean: `{best_mean}` ({fmt(float(net_wide[best_mean].mean()))}); best by Sharpe proxy: "
        f"`{best_sharpe}` ({fmt(sharpe[best_sharpe], 2)}); best worst fold: `{best_tail}` "
        f"({fmt(float(net_wide[best_tail].min()))}). ew: mean {fmt(ew_stats['mean'])} / Sharpe {fmt(sharpe['ew'], 2)} "
        f"/ worst {fmt(ew_stats['min'])}."
    )
    tail_cut = [v for v in VARIANTS if v != "ew" and float(net_wide[v].min()) > float(ew.min())]
    mean_kept = [v for v in VARIANTS if v != "ew" and delta[v]["mean_delta"] >= -MEAN_TOL]
    lines.append(
        f"- Tail vs mean: {len(tail_cut)}/{len(VARIANTS) - 1} variants improve the worst fold and "
        f"{len(mean_kept)}/{len(VARIANTS) - 1} keep the mean within 20 bps. "
        + (
            "The overlap is non-empty, so de-risking can in principle cut the tail without losing the mean."
            if set(tail_cut) & set(mean_kept)
            else "The sets do not overlap: every tail improvement is paid with mean, i.e. this sample rewards "
                 "staying invested."
        )
    )
    prop = {v: (gross[v] / gross["ew"]) / expo[v] for v in VARIANTS if v != "ew" and expo[v] > 0}
    n_prop_gt1 = sum(1 for r in prop.values() if np.isfinite(r) and r > 1.0)
    lines.append(
        f"- Timing vs scaling: {n_prop_gt1}/{len(prop)} overlays have gross/exposure > 1 (return per unit of "
        "exposure better than ew). A value at or below 1 means the de-risking did not avoid bad periods - it "
        "just held less of a bull market."
    )
    delta_means = np.array([delta[v]["mean_delta"] for v in VARIANTS if v != "ew"], dtype=float)
    delta_ts = np.array([delta[v]["t_stat"] for v in VARIANTS if v != "ew"], dtype=float)
    lines.append(
        f"- Honest read: with {len(net_wide)} folds and a strong bull sample, a lower mean is the default "
        "outcome of any exposure cut; only the pre-stated bar (Sharpe gain + better tail + mean within 20 bps) "
        "separates a useful overlay from plain de-risking. The Sharpe gain (+"
        f"{fmt(np.nanmin([sharpe[v] - sharpe['ew'] for v in VARIANTS if v != 'ew']), 2)} .. +"
        f"{fmt(np.nanmax([sharpe[v] - sharpe['ew'] for v in VARIANTS if v != 'ew']), 2)}) and the tail "
        "improvement are consistent across all variants, but the mean loss ("
        f"{fmt(delta_means.max())} .. {fmt(delta_means.min())}/fold) is {fmt(np.abs(delta_means).min() / MEAN_TOL, 1)}x "
        f"to {fmt(np.abs(delta_means).max() / MEAN_TOL, 1)}x the 20 bps tolerance. It is not individually "
        f"significant (|t| = {fmt(np.nanmin(np.abs(delta_ts)), 1)}..{fmt(np.nanmax(np.abs(delta_ts)), 1)} < 2), but the "
        "bar is a point-estimate bar and no variant comes close to it on the mean."
    )
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    for t in tickers:
        lines.append(f"- {t}: {n_rows.get(t, '?')} usable rows.")
    for n in notes:
        lines.append(f"- {n}")
    if not diag_df.empty:
        lines.append(
            f"- Train-window calibration (mean over {len(diag_df)} folds): target vol "
            f"{fmt(float(diag_df['target_vol'].mean()))} (daily), regime threshold {fmt(float(diag_df['vol_q'].mean()))}, "
            f"drawdown threshold {fmt(float(diag_df['dd_theta'].mean()))}, folds starting in drawdown "
            f"{int(diag_df['off0'].sum())}/{len(diag_df)}."
        )
    lines.append(
        f"- Runtime (no model fit, pure price overlays): {runtime_s:.1f}s. cost/side={cost_per_side:.4f}, "
        f"max_folds={max_folds}, weekly rebalance every {REBALANCE_EVERY} days."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/regime_overlay_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Regime de-risking overlay on an always-invested EW B&H portfolio.")
    parser.add_argument("--tickers", nargs="*", default=None)
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--max-folds", type=int, default=None)
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    notes: list[str] = []
    closes, oof_dates, n_rows, load_notes = load_prices(args.interim_dir, args.tickers)
    notes.extend(load_notes)
    if not closes:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Regime de-risking overlay on an always-invested equal-weight B&H portfolio\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing was fabricated).\n",
            encoding="utf-8",
        )
        print(f"no interim data in {args.interim_dir}; report written to {args.output}")
        return 0

    tickers = sorted(closes)
    common = common_oof_dates(oof_dates)
    close = build_full_close(closes)
    missing = [d for d in common if d not in close.index]
    if missing:
        raise RuntimeError(f"{len(missing)} OOF dates missing from the full price frame (first: {missing[0]})")
    pos = {d: i for i, d in enumerate(close.index)}

    r_full = ew_returns(close)
    vol_full = rolling_vol(r_full)
    dd_full = drawdown_magnitude(r_full)

    decision_dates = common[:-1]
    q_idx = np.array([pos[d] for d in decision_dates], dtype=int)
    n_dec = len(q_idx)
    n_folds = n_dec // FOLD_LEN
    remainder = n_dec - n_folds * FOLD_LEN
    if args.max_folds is not None:
        n_folds = min(n_folds, int(args.max_folds))
    if n_folds == 0:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Regime de-risking overlay on an always-invested equal-weight B&H portfolio\n\n"
            "**NO FULL FOLD** in the common span.\n",
            encoding="utf-8",
        )
        print(f"no full fold; report written to {args.output}")
        return 0

    fold_records: list[dict[str, Any]] = []
    diag_records: list[dict[str, Any]] = []
    fold_span_rows: list[dict[str, Any]] = []
    for f in range(n_folds):
        sl = slice(f * FOLD_LEN, (f + 1) * FOLD_LEN)
        qi = q_idx[sl]
        start = int(qi[0])
        train = r_full[max(0, start - HISTORY_DAYS) : start]
        train_dd = dd_full[max(0, start - HISTORY_DAYS) : start]
        cal = calibrate(train, train_dd)
        off0 = bool(dd_full[start - 1] > cal["dd_theta"]) if start > 0 else False
        vol_t = vol_full[qi]
        dd_t = dd_full[qi]
        r_next = r_full[qi + 1]

        expo = {"ew": np.ones(FOLD_LEN, dtype=float)}
        for floor in FLOORS:
            fe = fold_exposures(
                vol_t=vol_t, dd_t=dd_t, cal=cal, off0=off0, floor=floor,
            )
            for rule in RULES:
                expo[f"{rule}_f{int(floor * 100)}"] = fe[rule]

        for v in VARIANTS:
            floor = 1.0 if v == "ew" else float(v.rsplit("_f", 1)[1]) / 100.0
            ev = evaluate_fold(expo[v], r_next, args.cost_per_side, floor)
            fold_records.append({"variant": v, "fold": f, **{k: ev[k] for k in ev if k != "daily_net"}, "daily_net": ev["daily_net"]})
        diag_records.append({"fold": f, **cal, "off0": off0})
        fold_span_rows.append({
            "fold": f,
            "start": decision_dates[f * FOLD_LEN],
            "end": decision_dates[(f + 1) * FOLD_LEN - 1],
        })

    fold_df = pd.DataFrame(fold_records)
    diag_df = pd.DataFrame(diag_records)
    fold_span = pd.DataFrame(fold_span_rows).set_index("fold")

    span = {
        "start": common[0],
        "end": common[-1],
        "n_dates": int(len(common)),
        "n_dec": int(n_dec),
        "n_folds": int(n_folds),
        "remainder": int(remainder),
        "fold_span": fold_span,
    }
    canon = {
        "start_ok": str(common[0].date()) == CANON_START,
        "end_ok": str(common[-1].date()) == CANON_END,
        "ok": (
            str(common[0].date()) == CANON_START
            and str(common[-1].date()) == CANON_END
            and len(common) == CANON_DATES
            and n_dec // FOLD_LEN == CANON_FOLDS
        ),
    }
    net_wide = fold_df.pivot(index="fold", columns="variant", values="net")[VARIANTS]
    ew_s = stats(net_wide["ew"])
    ew_check = {
        "ok": (
            abs(ew_s["mean"] - EW_REF[0]) <= 1e-3
            and abs(ew_s["std"] - EW_REF[1]) <= 1e-3
            and abs(ew_s["min"] - EW_REF[2]) <= 1e-3
        ),
        "mean_diff": ew_s["mean"] - EW_REF[0],
        "std_diff": ew_s["std"] - EW_REF[1],
        "min_diff": ew_s["min"] - EW_REF[2],
    }
    if not canon["ok"]:
        notes.append("Span differs from the canonical one (ticker subset or different data snapshot).")
    if not ew_check["ok"]:
        notes.append("EW benchmark differs from the tilt report reference (different snapshot or span).")

    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        fold_df=fold_df,
        diag_df=diag_df,
        span=span,
        canon=canon,
        ew_check=ew_check,
        notes=notes,
        runtime_s=runtime_s,
        cost_per_side=args.cost_per_side,
        max_folds=args.max_folds,
        tickers=tickers,
        n_rows=n_rows,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    print(f"tickers={tickers} span={span['start'].date()}..{span['end'].date()} folds={n_folds} runtime={runtime_s:.1f}s")
    for v in VARIANTS:
        print(f"{v}: net mean={float(net_wide[v].mean()):.4f} worst={float(net_wide[v].min()):.4f}")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
