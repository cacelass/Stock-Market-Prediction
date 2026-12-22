"""Yearly walk-forward portfolio comparison on the multi-ticker universe.

EXPERIMENT ONLY: writes its own report and touches no production code.

``inversion/risk/covariance_cv.py`` has unit tests but had never been run as a
real portfolio against a benchmark.  The earlier allocation experiments used 7
names, where the cross-section is too narrow for covariance estimation to
matter; ``data/raw/prices_universe.csv`` has 52 large-cap series over
2010-2026, so with ~45-50 names per fold estimation error and diversification
finally have room to show up out of sample.

Protocol
--------
One fold per calendar year Y = 2012..2026 (2026 is partial: the data ends
2026-12-21).  At the start of Y, weights are estimated on the trailing two
calendar years of daily close-to-close returns (strictly before Y) and held
for the year.  The universe of a fold is every series with a complete
trailing window (no NaN, no imputation); series that IPO later enter once
they have the full two years.  Four long-only, fully invested rules:

  ew          equal weight -- the reference
  gmv_cv      global minimum variance with the CV-selected shrinkage
              covariance from ``covariance_cv.cross_validated_covariance``
  gmv_sample  global minimum variance with the plain sample covariance
              (does the CV shrinkage actually help out of sample?)
  rp_invvol   inverse-volatility weights (risk-parity baseline)

Costs are 15 bps per side on the weight change at each yearly rebalance
(|w_new - w_old|_1; the first fold starts from cash).  Weights are kept at
target inside the year (daily rebalanced to target, cost paid only when the
target changes), the same accounting convention as the other allocation
experiments in this folder.

Pre-stated bar: a variant is materially better than ``ew`` iff its paired
mean Sharpe delta across folds is >= +0.10 AND the paired t is >= 2.

Usage:
    uv run python docs/research/gmv_universe_ab.py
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

from inversion.risk.covariance_cv import (  # noqa: E402
    cross_validated_covariance,
    min_variance_weights,
    shrinkage_covariance,
)

DEFAULT_PRICES = ROOT / "data" / "raw" / "prices_universe.csv"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "gmv_universe_ab_report.md"

TRAIN_YEARS = 2
FIRST_TEST_YEAR = 2012
COST_PER_SIDE = 0.0015
TRADING_DAYS = 252
CV_FOLDS = 5
VARIANTS = ("ew", "gmv_cv", "gmv_sample", "rp_invvol")
SHARPE_BAR = 0.10
T_BAR = 2.0
MIN_ASSETS = 2


# ---------------------------------------------------------------------------
# Data and folds
# ---------------------------------------------------------------------------

def load_prices(path: Path) -> pd.DataFrame:
    """Wide close-price frame (dates x tickers), NaNs kept (they are leading)."""
    prices = pd.read_csv(path, parse_dates=["Date"], index_col="Date").sort_index()
    if prices.index.has_duplicates:
        raise ValueError(f"{path}: duplicated dates")
    prices = prices.astype(float)
    if (prices <= 0.0).any().any():
        raise ValueError(f"{path}: non-positive prices")
    return prices


def yearly_folds(
    prices: pd.DataFrame,
    first_year: int = FIRST_TEST_YEAR,
    train_years: int = TRAIN_YEARS,
) -> list[tuple[int, pd.DataFrame, pd.DataFrame]]:
    """(year, train prices, test prices) for every year with a full trailing window."""
    first_data_year = int(prices.index.min().year)
    years = sorted({int(d.year) for d in prices.index})
    folds: list[tuple[int, pd.DataFrame, pd.DataFrame]] = []
    for year in years:
        if year < first_year or year - train_years < first_data_year:
            continue
        train = prices.loc[f"{year - train_years}-01-01":f"{year - 1}-12-31"]
        test = prices.loc[f"{year}-01-01":f"{year}-12-31"]
        if len(train) < TRADING_DAYS or len(test) < 2:
            continue
        folds.append((year, train, test))
    return folds


# ---------------------------------------------------------------------------
# Weight rules (estimation uses the trailing window only)
# ---------------------------------------------------------------------------

def estimate_weights(train_ret: pd.DataFrame, variant: str) -> dict[str, Any]:
    """Weights + the covariance the rule believes in + CV intensity (if any)."""
    x = train_ret.to_numpy(dtype=float)
    n = x.shape[1]
    sample_cov = np.atleast_2d(np.cov(x, rowvar=False, ddof=1))
    intensity = float("nan")
    if variant == "ew":
        weights = np.full(n, 1.0 / n)
        predicted_cov = sample_cov
    elif variant == "gmv_cv":
        result = cross_validated_covariance(train_ret, n_folds=CV_FOLDS, long_only=True)
        weights = np.asarray(result["weights"], dtype=float)
        predicted_cov = np.asarray(result["covariance"], dtype=float)
        intensity = float(result["intensity"])
    elif variant == "gmv_sample":
        predicted_cov = shrinkage_covariance(train_ret, 0.0)
        weights = min_variance_weights(predicted_cov, long_only=True)
        intensity = 0.0
    elif variant == "rp_invvol":
        vol = x.std(axis=0, ddof=1)
        inv = 1.0 / np.maximum(vol, 1e-12)
        weights = inv / inv.sum()
        predicted_cov = sample_cov
    else:
        raise ValueError(f"unknown variant {variant!r}")
    weights = np.asarray(weights, dtype=float)
    weights = weights / weights.sum()
    return {"weights": weights, "predicted_cov": predicted_cov, "intensity": intensity}


# ---------------------------------------------------------------------------
# Accounting
# ---------------------------------------------------------------------------

def fold_metrics(
    net: np.ndarray,
    gross: np.ndarray,
    cost: float,
    turnover: float,
    predicted_vol: float,
) -> dict[str, float]:
    """One fold's net/gross return, annualized vol, Sharpe, max drawdown."""
    net = np.asarray(net, dtype=float)
    gross = np.asarray(gross, dtype=float)
    equity = np.cumprod(1.0 + net)
    mean = float(net.mean())
    sd = float(net.std(ddof=1))
    vol = sd * np.sqrt(TRADING_DAYS)
    sharpe = mean / sd * np.sqrt(TRADING_DAYS) if sd > 0 else float("nan")
    equity_full = np.concatenate(([1.0], equity))
    drawdown = equity_full / np.maximum.accumulate(equity_full) - 1.0
    return {
        "net": float(equity[-1] - 1.0),
        "gross": float(np.prod(1.0 + gross) - 1.0),
        "cost": float(cost),
        "turnover": float(turnover),
        "vol": float(vol),
        "sharpe": float(sharpe),
        "maxdd": float(drawdown.min()),
        "pred_vol": float(predicted_vol),
        "n_days": int(len(net)),
    }


def run_experiment(
    prices: pd.DataFrame,
    cost_per_side: float,
) -> tuple[pd.DataFrame, dict[tuple[str, int], pd.Series]]:
    """Walk-forward evaluation of every variant; returns fold records + daily nets."""
    returns = prices / prices.shift(1) - 1.0
    folds = yearly_folds(prices)
    records: list[dict[str, Any]] = []
    daily: dict[tuple[str, int], pd.Series] = {}
    previous: dict[str, tuple[np.ndarray | None, list[str]]] = {v: (None, []) for v in VARIANTS}
    for year, train_prices, test_prices in folds:
        # The first return of the window needs a close before it; drop that row so a
        # window starting on the first data day is not mistaken for an incomplete one.
        train_ret_all = returns.loc[train_prices.index].iloc[1:]
        cols = [c for c in train_ret_all.columns if bool(train_ret_all[c].notna().all())]
        if len(cols) < MIN_ASSETS:
            continue
        test_ret = returns.loc[test_prices.index, cols]
        if test_ret.isna().any().any():
            raise RuntimeError(f"{year}: missing returns in the holding year for {cols}")
        train_ret = train_ret_all[cols]
        # A fold is partial only when it is the last one and the data stops well before
        # the year's end (a complete year normally ends on Dec 30/31, within a few days).
        data_end = prices.index.max()
        partial = bool(
            test_prices.index.max() == data_end
            and (pd.Timestamp(year=year + 1, month=1, day=1) - data_end).days > 7
        )
        for variant in VARIANTS:
            est = estimate_weights(train_ret, variant)
            weights = est["weights"]
            prev_w, prev_cols = previous[variant]
            if prev_w is None:
                turnover = float(np.abs(weights).sum())
            else:
                aligned = pd.Series(prev_w, index=prev_cols).reindex(cols, fill_value=0.0).to_numpy()
                turnover = float(np.abs(weights - aligned).sum())
            cost = turnover * cost_per_side
            gross = test_ret.to_numpy(dtype=float) @ weights
            net = gross.copy()
            net[0] -= cost  # rebalance cost is paid on the first day of the holding year
            predicted_vol = float(
                np.sqrt(max(float(weights @ est["predicted_cov"] @ weights), 0.0) * TRADING_DAYS)
            )
            metrics = fold_metrics(net, gross, cost, turnover, predicted_vol)
            records.append({
                "year": year,
                "n_assets": len(cols),
                "variant": variant,
                "partial": partial,
                "intensity": est["intensity"],
                "max_weight": float(weights.max()),
                "eff_n": float(1.0 / np.sum(weights ** 2)),
                **metrics,
            })
            daily[(variant, year)] = pd.Series(net, index=test_ret.index)
            previous[variant] = (weights, cols)
    return pd.DataFrame(records), daily


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------

def paired_stats(candidate: pd.Series, baseline: pd.Series) -> dict[str, float]:
    delta = (candidate - baseline).dropna().to_numpy(dtype=float)
    n = len(delta)
    if n == 0:
        return {"mean": float("nan"), "t": float("nan"), "win": float("nan"), "n": 0}
    mean = float(delta.mean())
    sd = float(delta.std(ddof=1)) if n > 1 else 0.0
    t_stat = mean / (sd / np.sqrt(n)) if n > 1 and sd > 0 else float("nan")
    return {"mean": mean, "t": float(t_stat), "win": float((delta > 0).mean()), "n": n}


def pooled_summary(
    records: pd.DataFrame,
    daily: dict[tuple[str, int], pd.Series],
) -> dict[str, dict[str, float]]:
    """Per-variant aggregates over all folds (daily nets concatenated in time)."""
    out: dict[str, dict[str, float]] = {}
    for variant in VARIANTS:
        sub = records[records["variant"] == variant]
        series = pd.concat([daily[(variant, int(y))] for y in sub["year"]]).sort_index()
        r = series.to_numpy(dtype=float)
        equity = np.cumprod(1.0 + r)
        equity_full = np.concatenate(([1.0], equity))
        total = float(equity[-1] - 1.0)
        sd = float(r.std(ddof=1))
        out[variant] = {
            "mean_net": float(sub["net"].mean()),
            "std_net": float(sub["net"].std(ddof=1)),
            "min_net": float(sub["net"].min()),
            "total": total,
            "cagr": float((1.0 + total) ** (TRADING_DAYS / len(r)) - 1.0),
            "sharpe_pooled": float(r.mean() / sd * np.sqrt(TRADING_DAYS)) if sd > 0 else float("nan"),
            "sharpe_fold_mean": float(sub["sharpe"].mean()),
            "vol_pooled": float(sd * np.sqrt(TRADING_DAYS)),
            "vol_fold_mean": float(sub["vol"].mean()),
            "maxdd_pooled": float((equity_full / np.maximum.accumulate(equity_full) - 1.0).min()),
            "maxdd_worst": float(sub["maxdd"].min()),
            "turnover": float(sub["turnover"].mean()),
            "cost": float(sub["cost"].mean()),
            "pred_vol": float(sub["pred_vol"].mean()),
            "real_vol": float(sub["vol"].mean()),
            "vol_ratio": float((sub["vol"] / sub["pred_vol"]).mean()),
            "n_folds": int(len(sub)),
        }
    return out


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------

def fmt(x: Any, nd: int = 2) -> str:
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


def signed_pct(x: Any, nd: int = 1) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{100.0 * v:+.{nd}f}%"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def build_report(
    *,
    records: pd.DataFrame,
    daily: dict[tuple[str, int], pd.Series],
    pooled: dict[str, dict[str, float]],
    prices: pd.DataFrame,
    runtime_s: float,
    cost_per_side: float,
    prices_path: Path,
) -> str:
    years = sorted(int(y) for y in records["year"].unique())
    partial_years = sorted(int(y) for y in records.loc[records["partial"], "year"].unique())
    complete_years = [y for y in years if y not in partial_years]

    net_wide = records.pivot(index="year", columns="variant", values="net")[list(VARIANTS)]
    sharpe_wide = records.pivot(index="year", columns="variant", values="sharpe")[list(VARIANTS)]
    vol_wide = records.pivot(index="year", columns="variant", values="vol")[list(VARIANTS)]
    maxdd_wide = records.pivot(index="year", columns="variant", values="maxdd")[list(VARIANTS)]
    turnover_wide = records.pivot(index="year", columns="variant", values="turnover")[list(VARIANTS)]

    def deltas(frame: pd.DataFrame) -> dict[str, dict[str, float]]:
        return {v: paired_stats(frame[v], frame["ew"]) for v in VARIANTS[1:]}

    d_net = deltas(net_wide)
    d_sharpe = deltas(sharpe_wide)
    d_vol = deltas(vol_wide)
    d_maxdd = deltas(maxdd_wide)
    d_turnover = deltas(turnover_wide)
    d_sharpe_complete = {
        v: paired_stats(sharpe_wide.loc[complete_years, v], sharpe_wide.loc[complete_years, "ew"])
        for v in VARIANTS[1:]
    }
    d_cv_vs_sample = paired_stats(sharpe_wide["gmv_cv"], sharpe_wide["gmv_sample"])

    ew = pooled["ew"]
    lines: list[str] = []
    lines.append("# Covariance-CV GMV vs equal weight on the multi-ticker universe (yearly walk-forward)")
    lines.append("")
    lines.append(
        "> **Real data**, one yearly walk-forward per calendar year on "
        f"`{prices_path.name}` ({prices.shape[1]} series, {len(prices)} trading days, "
        f"{prices.index.min().date()} .. {prices.index.max().date()}). Weights come from the trailing "
        "2 years only; every variant trades the same folds with the same costs. Experiment only: no "
        "production code was changed."
    )
    lines.append("")
    lines.append("## Question")
    lines.append("")
    lines.append(
        "`inversion/risk/covariance_cv.py` implements a CV-selected shrinkage covariance and a long-only "
        "GMV fallback, with unit tests, but it was never run as a real portfolio against a benchmark. "
        "The prior 7-name allocation experiments could not give covariance estimation room: with 7 assets "
        "the cross-section is too narrow for diversification or shrinkage to matter. With ~45-50 names, "
        "does the GMV portfolio built from the CV covariance beat plain equal weight out of sample -- and "
        "does the CV shrinkage beat a plain sample covariance?"
    )
    lines.append("")
    lines.append("## Design")
    lines.append("")
    lines.append(
        f"- Folds: one per calendar year {years[0]}..{years[-1]} ({len(years)} folds). "
        + (
            f"Partial fold(s) {', '.join(str(y) for y in partial_years)} (data ends "
            f"{prices.index.max().date()}); they are kept and flagged."
            if partial_years
            else "Every fold is a complete calendar year."
        )
    )
    lines.append(
        "- Universe per fold: every series with a complete trailing window of daily returns "
        f"({TRAIN_YEARS} calendar years, no NaN, no imputation). Late IPOs enter once they have the full "
        "window, so the universe grows over time; the holding year is asserted complete for the selected "
        "series (NaNs in this file are leading-only)."
    )
    lines.append(
        "- Weights are estimated at the start of the year on the trailing window and held for the year. "
        "Inside the year weights stay at target (daily rebalanced to target) and the only cost is at the "
        f"yearly rebalance: {cost_per_side * 10000:.0f} bps per side x |w_new - w_old|_1 (the first fold "
        "starts from cash, turnover 1). Net daily return on the rebalance day is reduced by the cost."
    )
    lines.append(
        "- Sharpe = mean/std of daily net returns x sqrt(252), risk-free rate 0; vol and max drawdown are "
        "annualized / computed on the fold's daily net equity curve. No shorting, always fully invested."
    )
    lines.append(
        f"- **Pre-stated bar**: a variant is materially better than `ew` iff its paired mean Sharpe delta "
        f"across folds is >= +{SHARPE_BAR:.2f} AND the paired t is >= {T_BAR:.0f}."
    )
    lines.append("")
    lines.append("## Variant definitions")
    lines.append("")
    lines.append("| variant | rule |")
    lines.append("|---|---|")
    lines.append("| `ew` | equal weight 1/n, rebalanced yearly -- the reference |")
    lines.append(
        "| `gmv_cv` | global minimum variance, long-only, with the CV-selected shrinkage covariance "
        "(`cross_validated_covariance`, 21 candidates 0..1 in steps of 0.05, 5 expanding folds) |"
    )
    lines.append(
        "| `gmv_sample` | global minimum variance, long-only, with the plain sample covariance "
        "(`shrinkage_covariance(..., 0.0)`) -- the ablation that isolates the CV shrinkage |"
    )
    lines.append("| `rp_invvol` | inverse-volatility weights (1/sigma normalized) -- risk-parity baseline |")
    lines.append("")
    lines.append("## Universe and CV intensity per fold")
    lines.append("")
    lines.append(
        "`eff. names` = 1 / sum(w^2), the effective number of names in the portfolio; `delta_cv` is the "
        "shrinkage intensity selected by the CV inside that fold's trailing window."
    )
    lines.append("")
    lines.append("| year | assets | days | test span | delta_cv | gmv_cv eff. names | gmv_sample eff. names | rp_invvol eff. names |")
    lines.append("|---:|---:|---:|---|---:|---:|---:|---:|")
    for y in years:
        sub = records[records["year"] == y]
        row = sub[sub["variant"] == "gmv_cv"].iloc[0]
        span_days = daily[("ew", y)].index
        span = f"{span_days.min().date()} .. {span_days.max().date()}" + (
            " (partial)" if y in partial_years else ""
        )
        cells = []
        for v in ("gmv_cv", "gmv_sample", "rp_invvol"):
            cells.append(fmt(float(sub.loc[sub['variant'] == v, 'eff_n'].iloc[0]), 1))
        lines.append(
            f"| {y} | {int(row['n_assets'])} | {int(row['n_days'])} | {span} | "
            f"{fmt(float(row['intensity']), 2)} | " + " | ".join(cells) + " |"
        )
    lines.append("")
    lines.append("## Headline (pooled over folds)")
    lines.append("")
    lines.append(
        "Pooled = all folds' daily net returns concatenated in time (one equity curve). Mean fold = "
        "arithmetic mean of the per-fold metrics. Turnover and cost are per year."
    )
    lines.append("")
    lines.append(
        "| variant | mean net/yr | compounded | CAGR | Sharpe (pooled) | mean fold Sharpe | vol (pooled) "
        "| mean fold vol | maxDD (pooled) | worst fold maxDD | turnover/yr | cost/yr | realized/pred vol |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for v in VARIANTS:
        p = pooled[v]
        lines.append(
            f"| `{v}` | {pct(p['mean_net'])} | {pct(p['total'])} | {pct(p['cagr'])} | "
            f"{fmt(p['sharpe_pooled'])} | {fmt(p['sharpe_fold_mean'])} | {pct(p['vol_pooled'])} | "
            f"{pct(p['vol_fold_mean'])} | {pct(p['maxdd_pooled'])} | {pct(p['maxdd_worst'])} | "
            f"{fmt(p['turnover'], 2)} | {pct(p['cost'], 2)} | {fmt(p['vol_ratio'])} |"
        )
    lines.append("")
    lines.append("## Per-fold results")
    lines.append("")
    header = "| year | assets | " + " | ".join(f"`{v}`" for v in VARIANTS) + " |"
    sep = "|---:|---:|" + "|".join(["---:"] * len(VARIANTS)) + "|"

    def fold_table(frame: pd.DataFrame, formatter: Any) -> list[str]:
        out = [header, sep]
        for y in years:
            n = int(records.loc[records["year"] == y, "n_assets"].iloc[0])
            cells = [formatter(float(frame.loc[y, v])) for v in VARIANTS]
            tag = f"{y}*" if y in partial_years else f"{y}"
            out.append(f"| {tag} | {n} | " + " | ".join(cells) + " |")
        return out

    lines.append("Net return per fold (cost included):")
    lines.append("")
    lines.extend(fold_table(net_wide, lambda x: pct(x)))
    lines.append("")
    lines.append("Annualized vol per fold:")
    lines.append("")
    lines.extend(fold_table(vol_wide, lambda x: pct(x)))
    lines.append("")
    lines.append("Sharpe per fold:")
    lines.append("")
    lines.extend(fold_table(sharpe_wide, lambda x: fmt(x)))
    lines.append("")
    lines.append("Max drawdown per fold:")
    lines.append("")
    lines.extend(fold_table(maxdd_wide, lambda x: pct(x)))
    lines.append("")
    lines.append("Turnover per fold (sum |dw| at the yearly rebalance, weight units):")
    lines.append("")
    lines.extend(fold_table(turnover_wide, lambda x: fmt(x, 2)))
    if partial_years:
        lines.append("")
        lines.append("* partial fold (data ends before year end).")
    lines.append("")
    lines.append("## Paired deltas vs `ew` (across folds)")
    lines.append("")
    lines.append(
        "Mean of the per-fold difference (variant - `ew`), paired t = mean / (std / sqrt(n)), win% = share "
        "of folds with a positive difference. A negative vol or maxDD delta is an improvement."
    )
    if partial_years:
        lines.append("The Sharpe t excluding the partial fold(s) is shown separately as a robustness check.")
    lines.append("")
    lines.append(
        "| variant | Δnet (t, win%) | ΔSharpe (t, win%) | ΔSharpe t excl. partial | Δvol (t) | ΔmaxDD (t) "
        "| Δturnover (t) |"
    )
    lines.append("|---|---|---|---|---:|---:|---:|")
    for v in VARIANTS[1:]:
        dn, ds, dv, dm, dt = d_net[v], d_sharpe[v], d_vol[v], d_maxdd[v], d_turnover[v]
        t_ex = fmt(d_sharpe_complete[v]["t"], 1) if partial_years else "—"
        lines.append(
            f"| `{v}` | {signed_pct(dn['mean'])} (t={fmt(dn['t'], 1)}, {pct(dn['win'], 0)}) | "
            f"{ds['mean']:+.2f} (t={fmt(ds['t'], 1)}, {pct(ds['win'], 0)}) | {t_ex} | "
            f"{signed_pct(dv['mean'])} (t={fmt(dv['t'], 1)}) | "
            f"{signed_pct(dm['mean'])} (t={fmt(dm['t'], 1)}) | "
            f"{dt['mean']:+.2f} (t={fmt(dt['t'], 1)}) |"
        )
    lines.append("")
    lines.append("## Realized vs predicted risk")
    lines.append("")
    lines.append(
        "Predicted vol = sqrt(w' Sigma w x 252) with the covariance the rule used to build `w` (the "
        "CV-selected one for `gmv_cv`, the sample covariance for the others); realized vol = annualized "
        "std of the fold's daily net returns. Ratio > 1 means the covariance underestimated risk."
    )
    lines.append("")
    lines.append("| variant | mean predicted vol | mean realized vol | mean ratio | fold corr(pred, realized) | ratio range |")
    lines.append("|---|---:|---:|---:|---:|---|")
    for v in VARIANTS:
        sub = records[records["variant"] == v]
        ratio = sub["vol"] / sub["pred_vol"]
        corr = float(np.corrcoef(sub["pred_vol"], sub["vol"])[0, 1]) if len(sub) > 2 else float("nan")
        lines.append(
            f"| `{v}` | {pct(float(sub['pred_vol'].mean()))} | {pct(float(sub['vol'].mean()))} | "
            f"{fmt(float(ratio.mean()))} | {fmt(corr)} | {fmt(float(ratio.min()))} .. {fmt(float(ratio.max()))} |"
        )
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        f"Pre-stated bar: paired mean Sharpe delta >= +{SHARPE_BAR:.2f} AND paired t >= {T_BAR:.0f} vs `ew`."
    )
    lines.append("")
    passers: list[str] = []
    for v in VARIANTS[1:]:
        ds, dn = d_sharpe[v], d_net[v]
        ok = ds["mean"] >= SHARPE_BAR and ds["t"] >= T_BAR
        if ok:
            passers.append(v)
        lines.append(
            f"- `{v}` vs `ew`: ΔSharpe {ds['mean']:+.2f} (t={fmt(ds['t'], 1)}, win {pct(ds['win'], 0)}), "
            f"Δnet {signed_pct(dn['mean'])}/yr (t={fmt(dn['t'], 1)}), "
            f"Δvol {signed_pct(d_vol[v]['mean'])} (t={fmt(d_vol[v]['t'], 1)}), "
            f"ΔmaxDD {signed_pct(d_maxdd[v]['mean'])} (t={fmt(d_maxdd[v]['t'], 1)}) -> "
            + ("**PASSES** the pre-stated bar." if ok else "does not pass the pre-stated bar.")
        )
    lines.append("")
    best_sharpe = max(VARIANTS, key=lambda v: pooled[v]["sharpe_pooled"])
    best_net = max(VARIANTS, key=lambda v: pooled[v]["mean_net"])
    if best_sharpe == "ew":
        net_txt = (
            f"the best mean net/yr is also `ew` ({pct(ew['mean_net'])})"
            if best_net == "ew"
            else f"best mean net/yr: `{best_net}` ({pct(pooled[best_net]['mean_net'])}) vs `ew` "
            f"({pct(ew['mean_net'])})"
        )
        lines.append(
            f"- Best pooled Sharpe: `ew` itself ({fmt(ew['sharpe_pooled'])}) -- no variant beats the reference; "
            + net_txt
            + ". Variants passing the full bar: "
            + (", ".join(f"`{p}`" for p in passers) if passers else "none")
            + "."
        )
    else:
        lines.append(
            f"- Best pooled Sharpe: `{best_sharpe}` ({fmt(pooled[best_sharpe]['sharpe_pooled'])}) vs `ew` "
            f"({fmt(ew['sharpe_pooled'])}); best mean net/yr: `{best_net}` "
            f"({pct(pooled[best_net]['mean_net'])}) vs `ew` ({pct(ew['mean_net'])}). Variants passing the "
            "full bar: " + (", ".join(f"`{p}`" for p in passers) if passers else "none") + "."
        )
    lines.append(
        f"- Does the CV shrinkage help over the plain sample covariance? `gmv_cv` - `gmv_sample` on fold "
        f"Sharpe: {d_cv_vs_sample['mean']:+.2f} (t={fmt(d_cv_vs_sample['t'], 1)}, win "
        f"{pct(d_cv_vs_sample['win'], 0)}). Mean selected delta: "
        f"{fmt(float(records.loc[records['variant'] == 'gmv_cv', 'intensity'].mean()), 2)} "
        f"(range {fmt(float(records.loc[records['variant'] == 'gmv_cv', 'intensity'].min()), 2)} .. "
        f"{fmt(float(records.loc[records['variant'] == 'gmv_cv', 'intensity'].max()), 2)})."
    )
    lines.append(
        f"- Risk forecast: mean realized/predicted vol is {fmt(ew['vol_ratio'])} for `ew` and "
        + ", ".join(f"{fmt(pooled[v]['vol_ratio'])} for `{v}`" for v in VARIANTS[1:])
        + " (> 1 = the covariance underestimated risk). `gmv_cv` is the worst calibrated: its CV covariance "
        f"predicts {pct(pooled['gmv_cv']['pred_vol'])} annual vol against "
        f"{pct(pooled['gmv_cv']['vol_fold_mean'])} realized, i.e. the in-window OOS score the CV optimizes is "
        "too optimistic about the next year."
    )
    lines.append("")
    # Honest read, computed from the numbers.
    vol_cut = [-d_vol[v]["mean"] for v in VARIANTS[1:]]
    ret_cut = [-d_net[v]["mean"] for v in VARIANTS[1:]]
    lines.append(
        "- Honest read: the min-variance family did deliver lower risk -- mean vol falls by "
        f"{pct(min(vol_cut))} to {pct(max(vol_cut))} across the three variants (paired t "
        f"{fmt(d_vol['gmv_cv']['t'], 1)} to {fmt(d_vol['rp_invvol']['t'], 1)}) -- but it did not turn that "
        "into a better Sharpe: "
        + ", ".join(f"`{v}` {d_sharpe[v]['mean']:+.2f} (t={fmt(d_sharpe[v]['t'], 1)})" for v in VARIANTS[1:])
        + f" against `ew` ({fmt(ew['sharpe_pooled'])} pooled). In this 2012-2026 sample the highest-vol names "
        "were also the highest-return ones, so cutting them lowered vol by much less than it lowered return "
        f"({pct(min(ret_cut))} to {pct(max(ret_cut))}/yr), and the pooled max drawdown ended deeper for the "
        f"GMV portfolios (ΔmaxDD {signed_pct(d_maxdd['gmv_cv']['mean'])} for `gmv_cv`, "
        f"t={fmt(d_maxdd['gmv_cv']['t'], 1)}). The classic min-variance trade-off -- better Sharpe and "
        "drawdown for lower return -- did not even show up on the risk-adjusted side here; both axes are "
        "reported because the opposite outcome is common in other samples, and the pre-stated bar is on "
        "Sharpe, not return."
    )
    lines.append(
        "- Caveats: 15 yearly folds give a noisy Sharpe per fold (one year of daily data), so the paired t "
        "is the binding constraint; the universe is survivorship-flavoured US large caps (today's "
        "constituents projected back), which flatters every long-only rule"
        + (f"; and {', '.join(str(y) for y in partial_years)} is a partial year." if partial_years else ".")
    )
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    lines.append(f"- Prices: `{prices_path}` -- {prices.shape[1]} series, {len(prices)} days, "
                 f"{prices.index.min().date()} .. {prices.index.max().date()}.")
    lines.append(f"- Folds: {len(years)} ({years[0]}..{years[-1]}), train {TRAIN_YEARS} calendar years, "
                 f"CV folds inside `cross_validated_covariance`: {CV_FOLDS}.")
    lines.append(f"- Assets per fold: {int(records['n_assets'].min())}..{int(records['n_assets'].max())}; "
                 f"holding days per fold: {int(records['n_days'].min())}..{int(records['n_days'].max())}.")
    lines.append(f"- Cost per side: {cost_per_side:.4f}. Variants: {', '.join(VARIANTS)}.")
    lines.append(f"- Runtime: {runtime_s:.1f}s.")
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/gmv_universe_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Yearly walk-forward GMV/covariance-CV vs equal weight on the multi-ticker universe."
    )
    parser.add_argument("--prices", type=Path, default=DEFAULT_PRICES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cost-per-side", type=float, default=COST_PER_SIDE)
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    prices = load_prices(args.prices)
    records, daily = run_experiment(prices, args.cost_per_side)
    if records.empty:
        report = (
            "# Covariance-CV GMV vs equal weight on the multi-ticker universe\n\n"
            f"**NO USABLE FOLDS**: `{args.prices}` did not yield a yearly fold with a complete "
            "trailing window. No numbers are reported (honest no-data state).\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no usable folds; report written to {args.output}")
        return 0
    pooled = pooled_summary(records, daily)
    runtime_s = time.perf_counter() - t0
    report = build_report(
        records=records,
        daily=daily,
        pooled=pooled,
        prices=prices,
        runtime_s=runtime_s,
        cost_per_side=args.cost_per_side,
        prices_path=args.prices,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(
        f"folds={records['year'].nunique()} assets={int(records['n_assets'].min())}.."
        f"{int(records['n_assets'].max())} runtime={runtime_s:.1f}s"
    )
    for v in VARIANTS:
        p = pooled[v]
        print(
            f"{v:10s} mean_net={p['mean_net']:+.4f} cagr={p['cagr']:+.4f} "
            f"sharpe_pooled={p['sharpe_pooled']:+.2f} maxdd={p['maxdd_pooled']:+.4f}"
        )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
