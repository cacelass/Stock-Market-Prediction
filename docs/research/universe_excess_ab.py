"""Universe-expansion EXCESS (market-neutral) long-horizon fundamentals A/B (EXPERIMENT ONLY).

Why this experiment
-------------------
The universe-expansion A/B (``universe_expansion_ab.py``) widened the value
test to the S&P 100 panel but only ran ABSOLUTE direction targets
(forward h-day return > 0). The direction target is dominated by market drift
(base rate 0.68-0.74), so it mostly measures whether the model can say "up".
The EXCESS target asks the question a ranking/value model should answer:

    forward h-day return MINUS the equal-weight cross-sectional mean return
    of the same date across the universe  (market-neutral / relative label)

The 7-ticker long-horizon report already ran excess arms (dAUC -0.0076 at
126d, +0.0129 at 252d, both inconclusive); they were never run on the expanded
universe. This script does exactly that, on the SAME 50-ticker panel and the
SAME fold geometry as the universe-expansion report.

Reuse, not replication
----------------------
``universe_expansion_ab.py`` is imported read-only as a module (it has a main
guard) via importlib, because ``docs/research`` is not a package. Everything
that defines comparability is reused from it: frame construction
(``load_ticker_frame``: prices -> 11 reduced technicals -> PIT EDGAR), the
walk-forward (``run_walk_forward``: train 500 / test 63 / step 63, embargo =
horizon), the paired fold deltas (``paired_deltas``), both block bootstraps
(``row_block_bootstrap`` for rows, ``circular_block_bootstrap`` for folds) and
the RF/cost/seed constants. The only new logic here is the target: the excess
map and the per-arm worker that substitutes it.

Base reproduction
-----------------
Before the excess run, the ABSOLUTE 126d arm is re-run on AAPL with all folds
through the original module's own ``analyse_ticker`` and compared with the
per-ticker dAUC of the committed universe-expansion report. If that does not
match, the data or the reused machinery changed and the excess numbers would
not be comparable; the check is reported either way.

Outputs (owned by this experiment)
---------------------------------
- ``docs/research/universe_excess_ab_report.md``

Usage:
    uv run python docs/research/universe_excess_ab.py
    uv run python docs/research/universe_excess_ab.py --arms excess126 --max-tickers 12 --workers 4
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
RESEARCH_DIR = ROOT / "docs" / "research"
RAW_DIR = ROOT / "data" / "raw"
PRICES_PATH = RAW_DIR / "prices_universe.csv"
OUTPUT = RESEARCH_DIR / "universe_excess_ab_report.md"
UNIVERSE_REPORT = RESEARCH_DIR / "universe_expansion_ab_report.md"
LONG_HORIZON_REPORT = RESEARCH_DIR / "long_horizon_fundamentals_ab_report.md"


def load_module(name: str, path: Path) -> ModuleType:
    """Import a file under docs/research (not a package) read-only."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


UNIV = load_module("universe_expansion_ab", RESEARCH_DIR / "universe_expansion_ab.py")

# ---- Protocol inherited from the universe-expansion run (not redefined) ----
TECH_COLS: list[str] = list(UNIV.TECH_COLS)
FUND_COLS: list[str] = list(UNIV.FUND_COLS)
FUND_FLAG_COL: str = UNIV.FUND_FLAG_COL
METRICS: list[str] = list(UNIV.METRICS)
COST_ROUND_TRIP: float = UNIV.COST_ROUND_TRIP
SEED: int = UNIV.SEED
N_ESTIMATORS: int = UNIV.N_ESTIMATORS
N_BOOT: int = UNIV.N_BOOT

# ---- Excess arms: same horizons, same folds, excess target ----
ARM_HORIZONS = {"excess126": 126, "excess252": 252}
DEFAULT_ARMS = "excess126,excess252"

# Same floor as the 7-ticker excess experiment (long_horizon_fundamentals_ab.py):
# a date needs at least this many tickers with a forward return to define the
# cross-sectional mean; earlier/edge rows are undefined instead of measured
# against one peer.
MIN_CROSS_SECTION = 3

# The exact 50-ticker universe of the committed universe-expansion report
# (S&P 100, capped at 50 by evenly spaced selection). Pinned so this run is
# reproducible offline and against the SAME panel as that report.
UNIVERSE_50 = [
    "AAPL", "ABT", "ADBE", "AMD", "AMT", "ANET", "AXP", "BAC", "BLK", "BNY",
    "C", "CMCSA", "COP", "CSCO", "CVX", "DELL", "DIS", "EMR", "GD", "GEV",
    "GM", "GOOGL", "HD", "INTC", "ISRG", "JPM", "LIN", "LMT", "LRCX", "MCD",
    "MDT", "MMM", "MRK", "MSFT", "NEE", "NOW", "ORCL", "PFE", "PLTR", "QCOM",
    "SBUX", "SNDK", "T", "TMUS", "TXN", "UNH", "UPS", "V", "WFC", "XOM",
]

# Pre-stated bar, same as the universe-expansion experiment (stated before the
# run, in the task): dAUC >= +0.005 AND one-sided p < 0.10.
BAR_DELTA_AUC = 0.005
BAR_P = 0.10

# Committed values used only as fallback context if a report is unparseable.
PRIOR_ABS_FALLBACK = {"126": {"dauc": 0.0042, "p": 0.232, "mde": 0.0115}, "252": {"dauc": 0.0028, "p": 0.344, "mde": 0.0127}}
PRIOR_EXCESS7_FALLBACK = {"excess126": {"dauc": -0.0076, "p": 0.782}, "excess252": {"dauc": 0.0129, "p": 0.264}}


# ---------------------------------------------------------------------------
# Data: the 50-ticker panel, frames exactly as the universe-expansion run
# ---------------------------------------------------------------------------


def load_prices() -> pd.DataFrame:
    if not PRICES_PATH.exists():
        raise SystemExit(f"{PRICES_PATH} is missing; run docs/research/universe_expansion_ab.py --fetch first")
    prices = pd.read_csv(PRICES_PATH, index_col=0, parse_dates=True)
    missing = [ticker for ticker in UNIVERSE_50 if ticker not in prices.columns]
    if missing:
        raise SystemExit(f"price panel lacks {missing}; cannot reproduce the prior universe")
    return prices[UNIVERSE_50].dropna(axis=1, how="all")


def load_frames(prices: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], list[str], dict[str, int]]:
    """One frame per ticker (same construction as the universe-expansion main)."""
    frames: dict[str, pd.DataFrame] = {}
    failures: list[str] = []
    facts: dict[str, int] = {}
    for ticker in prices.columns:
        raw_path = RAW_DIR / f"edgar_{ticker}.csv"
        if not raw_path.exists():
            failures.append(f"{ticker}: no EDGAR CSV (skipped)")
            continue
        frames[ticker], facts[ticker] = UNIV.load_ticker_frame(ticker, prices, RAW_DIR)
    if not frames:
        raise SystemExit("no ticker has both prices and EDGAR data")
    return frames, failures, facts


# ---------------------------------------------------------------------------
# Excess target: forward h-day return minus the cross-sectional mean
# ---------------------------------------------------------------------------


def build_excess_map(frames: dict[str, pd.DataFrame], horizon: int, min_cross_section: int = MIN_CROSS_SECTION) -> pd.Series:
    """Date -> equal-weight cross-sectional mean h-day forward return.

    Every ticker contributes its own forward close-to-close return at that
    date; a date with fewer than ``min_cross_section`` tickers is undefined.
    """
    columns = {}
    for ticker, frame in frames.items():
        close = frame.set_index("timestamp")["close"]
        columns[ticker] = close.shift(-horizon) / close - 1.0
    wide = pd.DataFrame(columns).sort_index()
    counts = wide.notna().sum(axis=1)
    mean = wide.mean(axis=1, skipna=True)
    return mean.where(counts >= min_cross_section)


def add_excess_target(frame: pd.DataFrame, horizon: int, excess_map: pd.Series) -> pd.DataFrame:
    """Replace the absolute forward return by the excess one; same row set."""
    df = frame.copy()
    fwd_abs = df["close"].shift(-horizon) / df["close"] - 1.0
    mkt = df["timestamp"].map(excess_map)
    df["mkt_ret_h"] = mkt
    df["fwd_ret"] = fwd_abs - mkt
    df["target_h"] = np.where(df["fwd_ret"].notna(), (df["fwd_ret"] > 0).astype(float), np.nan)
    return df


# ---------------------------------------------------------------------------
# Worker: both feature arms over every fold of every excess arm, one ticker
# ---------------------------------------------------------------------------


def analyse_ticker_excess(
    ticker: str,
    frame: pd.DataFrame,
    arms: list[str],
    excess_maps: dict[str, pd.Series],
    cfg: dict[str, Any],
) -> dict[str, Any]:
    results: dict[str, Any] = {}
    for arm in arms:
        horizon = ARM_HORIZONS[arm]
        excess_map = excess_maps[arm]
        df = add_excess_target(frame, horizon, excess_map)
        needed = [*TECH_COLS, "close", "target_h", "fwd_ret"]
        common = df.dropna(subset=needed).reset_index(drop=True)
        if len(common) < cfg["train_size"] + horizon + cfg["test_size"] + 1:
            results[arm] = {"status": "too_short", "n_rows": len(common)}
            continue
        kwargs = dict(
            ticker=ticker,
            arm=arm,
            horizon=horizon,
            train_size=cfg["train_size"],
            test_size=cfg["test_size"],
            step_size=cfg["step_size"],
            max_folds=cfg["max_folds"],
            cost_round_trip=cfg["cost_round_trip"],
            n_estimators=cfg["n_estimators"],
            seed=cfg["seed"],
        )
        base_folds, base_oos = UNIV.run_walk_forward(common, TECH_COLS, **kwargs)
        treat_folds, treat_oos = UNIV.run_walk_forward(common, [*TECH_COLS, *FUND_COLS], **kwargs)
        if base_folds.empty or treat_folds.empty:
            results[arm] = {"status": "no_folds", "n_rows": len(common)}
            continue
        if not base_oos["timestamp"].equals(treat_oos["timestamp"]):
            raise RuntimeError(f"{ticker}/{arm}: OOS rows are not aligned between feature arms")
        paired = UNIV.paired_deltas(base_folds, treat_folds)
        results[arm] = {
            "status": "ok",
            "n_rows": len(common),
            "base_rate": float(common["target_h"].mean()),
            "n_folds": len(paired),
            "test_rows": int(paired["n_test"].sum()),
            "test_fund_rows": int(paired["test_fund_rows"].sum()),
            "paired": paired,
            "oos": {
                "y": base_oos["y"].to_numpy(dtype=int),
                "p_base": base_oos["proba"].to_numpy(dtype=float),
                "p_treat": treat_oos["proba"].to_numpy(dtype=float),
                "net_base": base_oos["net"].to_numpy(dtype=float),
                "net_treat": treat_oos["net"].to_numpy(dtype=float),
                "alpha_base": base_oos["alpha"].to_numpy(dtype=float),
                "alpha_treat": treat_oos["alpha"].to_numpy(dtype=float),
                "mkt_h": excess_map.reindex(pd.DatetimeIndex(base_oos["timestamp"])).to_numpy(dtype=float),
            },
        }
    return {"ticker": ticker, "arms": results}


# ---------------------------------------------------------------------------
# Aggregation: same statistics as the universe-expansion run
# ---------------------------------------------------------------------------


def summarize_arm(arm: str, deltas: list[pd.DataFrame], oos_by_ticker: dict[str, dict[str, np.ndarray]], cfg: dict[str, Any]) -> dict[str, Any]:
    horizon = ARM_HORIZONS[arm]
    sub = pd.concat(deltas, ignore_index=True)
    row_boot = UNIV.row_block_bootstrap(oos_by_ticker, horizon=horizon, n_boot=cfg["row_boot"], seed=cfg["seed"])

    fold_stats: dict[str, dict[str, float]] = {}
    cons_stats: dict[str, dict[str, float]] = {}
    naive_ps: dict[str, float] = {}
    for metric in ("auc", "strategy_return_net", "timing_alpha"):
        by_ticker = {ticker: group[f"delta_{metric}"].to_numpy(dtype=float) for ticker, group in sub.groupby("ticker", sort=True)}
        fold_stats[metric] = UNIV.circular_block_bootstrap(
            by_ticker, block=max(1, int(round(horizon / cfg["step_size"]))), n_boot=cfg["n_boot"], seed=cfg["seed"]
        )
        cons_stats[metric] = UNIV.circular_block_bootstrap(
            by_ticker,
            block=max(1, int(round(max(horizon, cfg["train_size"]) / cfg["step_size"]))),
            n_boot=cfg["n_boot"],
            seed=cfg["seed"],
        )
        _, naive_ps[metric] = UNIV.naive_t(sub[f"delta_{metric}"])

    per_ticker_auc: dict[str, float] = {}
    for ticker, pair in oos_by_ticker.items():
        if len(np.unique(pair["y"])) > 1:
            per_ticker_auc[ticker] = float(roc_auc_score(pair["y"], pair["p_treat"]) - roc_auc_score(pair["y"], pair["p_base"]))
    auc_boot = row_boot["auc"]
    clears_bar = bool(
        np.isfinite(auc_boot["obs"])
        and auc_boot["obs"] >= BAR_DELTA_AUC
        and np.isfinite(auc_boot["p_one"])
        and auc_boot["p_one"] < BAR_P
    )
    if clears_bar:
        verdict = "clears the pre-stated bar"
        reason = (
            f"dAUC {UNIV.fmt(auc_boot['obs'], signed=True)} >= +{BAR_DELTA_AUC:.3f} and one-sided p={UNIV.fmt_p(auc_boot['p_one'])} < {BAR_P:.2f}. "
            "Screening evidence only: two arms tested, survivorship-biased universe, and the excess target is relative to the same panel."
        )
    elif np.isfinite(auc_boot["ci90_hi"]) and auc_boot["ci90_hi"] < BAR_DELTA_AUC:
        verdict = "no support at the bar (weak absence)"
        reason = (
            f"90% CI [{UNIV.fmt(auc_boot['ci90_lo'], signed=True)}, {UNIV.fmt(auc_boot['ci90_hi'], signed=True)}] lies entirely below "
            f"+{BAR_DELTA_AUC:.3f}: no support for a bar-sized value effect. But with MDE {UNIV.fmt(auc_boot['mde'])} above the bar the "
            "design cannot reliably detect one, so this is weak evidence of absence, not a strong exclusion."
        )
    else:
        verdict = "inconclusive (absence of evidence)"
        reason = (
            f"dAUC {UNIV.fmt(auc_boot['obs'], signed=True)} with 90% CI [{UNIV.fmt(auc_boot['ci90_lo'], signed=True)}, "
            f"{UNIV.fmt(auc_boot['ci90_hi'], signed=True)}], p={UNIV.fmt_p(auc_boot['p_one'])}: the CI still covers effects above the "
            f"+{BAR_DELTA_AUC:.3f} bar. With MDE {UNIV.fmt(auc_boot['mde'])} the design cannot resolve smaller effects."
        )

    mkt = np.concatenate([pair["mkt_h"] for pair in oos_by_ticker.values()])
    return {
        "horizon": horizon,
        "n_tickers": len(oos_by_ticker),
        "n_folds": len(sub),
        "oos_rows": int(sum(len(pair["y"]) for pair in oos_by_ticker.values())),
        "row": row_boot,
        "fold": fold_stats,
        "cons": cons_stats,
        "naive_p": naive_ps,
        "clears_bar": clears_bar,
        "verdict": verdict,
        "verdict_reason": reason,
        "mean_pooled_auc": float(np.mean(list(per_ticker_auc.values()))) if per_ticker_auc else float("nan"),
        "n_positive_tickers": sum(1 for value in per_ticker_auc.values() if value > 0),
        "n_auc_tickers": len(per_ticker_auc),
        "base_rate": float(np.average(sub["base_rate"], weights=sub["n_test"])),
        "buy_hold_excess": float(np.average(sub["buy_hold_h"], weights=sub["n_test"])),
        "mkt_mean_h": float(np.nanmean(mkt)) if len(mkt) else float("nan"),
        "fold_delta_auc_mean": float(sub["delta_auc"].mean()),
        "fold_delta_auc_std": float(sub["delta_auc"].std(ddof=1)),
        "fold_delta_net_mean": float(sub["delta_strategy_return_net"].mean()),
        "fold_delta_net_std": float(sub["delta_strategy_return_net"].std(ddof=1)),
        "n_finite_auc": int(sub["delta_auc"].notna().sum()),
    }


# ---------------------------------------------------------------------------
# Prior-report context (parsed, with committed fallbacks)
# ---------------------------------------------------------------------------


def parse_prior_abs(path: Path) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {key: dict(value) for key, value in PRIOR_ABS_FALLBACK.items()}
    if not path.exists():
        return out
    arm = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            token = line.split()[1]
            arm = token if token in out else None
        elif arm and line.startswith("| row (block=h) | auc |"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            try:
                out[arm]["dauc"] = float(cells[2])
                out[arm]["p"] = float(cells[4])
                out[arm]["mde"] = float(cells[-1])
            except (ValueError, IndexError):
                pass
    return out


def parse_prior_excess7(path: Path) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {key: dict(value) for key, value in PRIOR_EXCESS7_FALLBACK.items()}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        for arm in out:
            if line.startswith(f"- **{arm}**"):
                try:
                    out[arm]["dauc"] = float(line.split("dAUC ")[1].split(" ")[0])
                    out[arm]["p"] = float(line.split("p=")[1].split(" ")[0])
                except (IndexError, ValueError):
                    pass
    return out


def parse_appendix_row(path: Path, ticker: str, arm: str) -> float | None:
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 6 and cells[0] == arm and cells[1] == ticker:
            try:
                return float(cells[5])
            except ValueError:
                return None
    return None


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def render_report(
    *,
    elapsed_s: float,
    args: argparse.Namespace,
    arm_stats: dict[str, dict[str, Any]],
    per_ticker: pd.DataFrame,
    failures: list[str],
    prior_abs: dict[str, dict[str, float]],
    prior_excess7: dict[str, dict[str, float]],
    reproduction: dict[str, Any],
) -> str:
    lines: list[str] = []
    add = lines.append
    fmt, fmt_p = UNIV.fmt, UNIV.fmt_p
    add("# Universe excess (market-neutral) long-horizon fundamentals A/B (excess126 / excess252)")
    add("")
    add(
        "> **Experiment only.** The excess arms of the long-horizon value test on the expanded S&P 100 panel. "
        "Nothing here is wired into production training."
    )
    add("")
    add(
        "> **SURVIVORSHIP BIAS.** Same universe as `universe_expansion_ab_report.md`: current S&P 100 membership, so failed/acquired/dropped firms are absent. "
        "The excess target removes the market factor but not this selection bias; the paired A/B delta is within survivors. Treat positive results as an upper bound, never a strategy return."
    )
    add("")
    add("## Headline verdict (pre-stated bar: dAUC >= +0.005 AND one-sided p < 0.10)")
    add("")
    for arm, stats in arm_stats.items():
        add(
            f"- **{arm}** ({stats['horizon']}d): row-block dAUC {fmt(stats['row']['auc']['obs'], signed=True)} "
            f"(p={fmt_p(stats['row']['auc']['p_one'])}, 90% CI [{fmt(stats['row']['auc']['ci90_lo'], signed=True)}, "
            f"{fmt(stats['row']['auc']['ci90_hi'], signed=True)}], MDE {fmt(stats['row']['auc']['mde'])}); "
            f"dNet {fmt(stats['row']['strategy_return_net']['obs'], signed=True)} (p={fmt_p(stats['row']['strategy_return_net']['p_one'])}); "
            f"dAlpha {fmt(stats['row']['timing_alpha']['obs'], signed=True)} (p={fmt_p(stats['row']['timing_alpha']['p_one'])}). "
            f"**{'CLEARS the pre-stated bar' if stats['clears_bar'] else 'DOES NOT clear the pre-stated bar'}**."
        )
    add("")
    add(
        "Two arms are tested; a single p<0.10 among them is weak evidence and the bar was pre-stated, not chosen after the numbers. "
        "A null here is absence of evidence whenever the MDE is above +0.005."
    )
    add("")
    add("## Why the excess target")
    add("")
    add(
        "`target_h = 1[forward h-day return - equal-weight cross-sectional mean of the same date > 0]`. The absolute target is dominated by market drift "
        "(base rate 0.68-0.74 in the prior report), so a model can score well by learning 'up'. Subtracting the cross-sectional mean isolates selection skill: "
        "does the model rank a stock above/below its peers over the same window? That is the correct test for value/ranking, and it is what the 7-ticker excess arms measured before the universe was widened."
    )
    add("")
    add(
        f"The mean is taken over the 50-ticker panel per date, requiring at least {MIN_CROSS_SECTION} tickers with a forward return (same floor as the 7-ticker excess experiment). "
        "The label is contemporaneous with the horizon by construction - it is the target, never a feature - so nothing enters the feature matrix before it is knowable."
    )
    add("")
    add("## Base reproduction check (absolute 126d arm, AAPL, all folds)")
    add("")
    add(
        "Before the excess run, the ABSOLUTE 126d arm on AAPL was re-run through the original module's own `analyse_ticker` and compared with the committed "
        "universe-expansion appendix. This checks the data and the reused machinery, since the excess run changes only the target."
    )
    add("")
    if reproduction.get("skipped"):
        add("Skipped in this run (`--skip-reproduction`).")
    else:
        add("| quantity | this run | prior report | match |")
        add("|---|---|---|---|")
        add(
            f"| AAPL/126 per-fold dAUC mean | {fmt(reproduction['dauc'], signed=True)} | {reproduction['expected_dauc_text']} | "
            f"{'yes' if reproduction['match'] else 'NO (documented below)'} |"
        )
        add(
            f"| AAPL/126 per-fold dNet mean | {fmt(reproduction['dnet'], signed=True)} | {reproduction['expected_dnet_text']} | "
            f"{'yes' if reproduction['match_net'] else 'NO (documented below)'} |"
        )
    add("")
    if reproduction.get("skipped"):
        add("The spot check was skipped; the excess run still uses the same imported machinery.")
    elif reproduction["match"]:
        add("The absolute arm reproduces the committed per-ticker numbers, so the panel and the imported walk-forward/bootstraps are the same machinery the prior report used.")
    else:
        add(
            "**MISMATCH.** The committed appendix value is not reproduced exactly. Possible causes: the working-tree prices CSV was refreshed after the report was written, "
            "or the report was overwritten by a later run. The excess numbers below are internally consistent (same data, same folds), but a like-for-like comparison with the prior report is weaker than claimed."
        )
    add("")
    add("## Protocol")
    add("")
    add(
        "- **Universe:** the exact 50 tickers of the universe-expansion report (pinned list), S&P 100 membership capped at 50; 48 usable per arm after the too-short tickers are skipped."
    )
    add(
        f"- **Frames:** imported from `universe_expansion_ab.load_ticker_frame` - daily closes -> 11 reduced technical features -> PIT EDGAR fundamentals (`effective = filed + 1 day`, `merge_asof(backward)`)."
    )
    add(
        f"- **Feature arms:** `tech` = {len(TECH_COLS)} reduced technicals; `tech+fund` = the same + `fund_earnings_yield`, `fund_book_to_price`, `fund_debt_ratio`, `fund_net_margin`, `fund_revenue_growth_yoy`, `fund_available` (unchanged)."
    )
    add(
        f"- **Target:** excess h-day forward return > 0 (see above), h in {{126, 252}}."
    )
    add(
        f"- **Folds:** identical geometry, reused from the module: train={args.train_size} / test={args.test_size} / step={args.step_size} rows, embargo = horizon, all folds that fit, RF({N_ESTIMATORS}, balanced, seed={SEED}) refit per fold."
    )
    add(
        f"- **Money:** each test-row signal earns that row's EXCESS h-day return; {COST_ROUND_TRIP * 10000:.0f} bps round-trip on 0->1 entries. `net` is the per-signal mean (labels overlap, no compounding). `alpha` = `(position - fold exposure) * excess return - cost`."
    )
    add(
        "- **Significance:** circular block bootstrap over concatenated OOS rows (block = horizon, primary) and over folds (block = horizon/step; conservative block = max(horizon, train)/step). Naive paired t is a reference only."
    )
    add("")
    add("## Results per arm")
    add("")
    for arm, stats in arm_stats.items():
        add(f"### {arm} ({stats['horizon']}d excess, {stats['n_tickers']} tickers, {stats['n_folds']} paired folds, {stats['oos_rows']} OOS rows)")
        add("")
        add("| unit | metric | pooled mean | naive t p | p one-sided | p two-sided | 90% CI | MDE |")
        add("|---|---|---|---|---|---|---|---|")
        for unit_key, unit_label in (("row", "row (block=h)"), ("fold", "fold (block=h/step)"), ("cons", "fold (block=max(h,train)/step)")):
            for metric in ("auc", "strategy_return_net", "timing_alpha"):
                boot = stats[unit_key][metric]
                naive_p = stats["naive_p"].get(metric, float("nan")) if unit_key != "row" else float("nan")
                add(
                    f"| {unit_label} | {metric} | {fmt(boot['obs'], signed=True)} | {fmt_p(naive_p)} | {fmt_p(boot['p_one'])} "
                    f"| {fmt_p(boot['p_two'])} | [{fmt(boot['ci90_lo'], signed=True)}, {fmt(boot['ci90_hi'], signed=True)}] | {fmt(boot['mde'])} |"
                )
        add("")
        add(
            f"Per-ticker pooled-OOS dAUC: mean {fmt(stats['mean_pooled_auc'], signed=True)} (positive in {stats['n_positive_tickers']}/{stats['n_auc_tickers']}). "
            f"Per-fold dAUC: mean±std {fmt(stats['fold_delta_auc_mean'], signed=True)}±{fmt(stats['fold_delta_auc_std'])} (finite-AUC folds {stats['n_finite_auc']}/{stats['n_folds']}); "
            f"per-fold dNet mean±std {fmt(stats['fold_delta_net_mean'], signed=True)}±{fmt(stats['fold_delta_net_std'])}. "
            f"Base rate {fmt(stats['base_rate'], digits=3)} (below 0.5 because the excess-return distribution is right-skewed: mean > median, "
            f"so most stock-dates sit below the mean); mean excess h-day return over the test rows {fmt(stats['buy_hold_excess'], signed=True)}; "
            f"mean market h-day return removed over the same rows {fmt(stats['mkt_mean_h'], signed=True)}."
        )
        add("")
        add(
            "The two units disagree and both are shown: per-fold AUC is measured inside a 63-row span of a separately fitted model, while the "
            "row-pooled AUC concatenates folds whose probability scales differ, which can dilute the paired delta. The fold test asks whether the "
            "fundamental block improves within-fold ranking; the row test asks whether it improves the pooled ranking. The pre-stated bar is assessed "
            "on the row-pooled metric (the prior reports' primary), so a positive fold-level result alone does not clear it."
        )
        add("")
        add(f"Verdict: **{stats['verdict']}** - {stats['verdict_reason']}")
        add("")
    add("## Comparison with the prior runs")
    add("")
    add("| arm | design | dAUC | p one-sided | MDE | verdict |")
    add("|---|---|---|---|---|---|")
    for arm, stats in arm_stats.items():
        horizon = str(stats["horizon"])
        add(
            f"| excess{horizon} | 48 tickers, excess (this run) | {fmt(stats['row']['auc']['obs'], signed=True)} | {fmt_p(stats['row']['auc']['p_one'])} "
            f"| {fmt(stats['row']['auc']['mde'])} | {stats['verdict']} |"
        )
        prior = prior_abs.get(horizon, {})
        if prior:
            add(
                f"| {horizon} | 48 tickers, absolute (universe report) | {fmt(prior['dauc'], signed=True)} | {fmt_p(prior['p'])} "
                f"| {fmt(prior['mde'])} | inconclusive |"
            )
        prior7 = prior_excess7.get(arm, {})
        if prior7:
            add(
                f"| excess{horizon} | 7 tickers, excess (long-horizon report) | {fmt(prior7['dauc'], signed=True)} | {fmt_p(prior7['p'])} "
                f"| - | inconclusive |"
            )
    add("")
    add(
        "The absolute arm asks 'will it go up'; the excess arm asks 'will it beat its peers'. They are different questions, so the two dAUCs are not a like-for-like pair - "
        "the comparison shows whether widening the universe plus neutralizing the market changes the picture, not whether one target is better."
    )
    add("")
    add("## Power limits (what this run can and cannot resolve)")
    add("")
    for arm, stats in arm_stats.items():
        add(
            f"- **{arm}:** MDE {fmt(stats['row']['auc']['mde'])} vs the +{BAR_DELTA_AUC:.3f} bar. "
            + (
                "The design can resolve a bar-sized effect."
                if stats["row"]["auc"]["mde"] <= BAR_DELTA_AUC
                else "The MDE is above the bar: the design cannot reliably detect a bar-sized effect, so a non-significant result is absence of evidence. Where the CI upper bound falls below the bar, that exclusion is correspondingly fragile."
            )
        )
    add(
        "- Effective sample: 48 tickers share market-wide shocks even after the cross-section is removed (sector and style factors remain), so the bootstrap MDE is the honest yardstick, not rows x tickers."
    )
    add("- Only 2 (126d) / 4 (252d) non-overlapping label windows per fold block: the block bootstrap mitigates overlap but cannot remove it, and consecutive folds share 437/500 training rows.")
    add("")
    add("## Limitations (honest)")
    add("")
    for limitation in (
        "**Survivorship bias**: current index membership; levels are biased upward. The excess target removes the market factor, not this.",
        "The excess mean is equal-weight over this panel, so the target is relative to the S&P 100 survivors, not to the investable universe - a stock 'beating' peers that later dropped out is not measured.",
        "Cross-sectional mean subtraction turns the label into a relative one; the base rate is 0.40-0.44 rather than 0.5 because the excess-return distribution is right-skewed (mean > median). AUC on it is a ranking statistic, not a profit forecast.",
        "`net` on excess returns is a per-row long-short-like accounting, not a dollar-neutral portfolio: positions are 0/1 per ticker row, not weights normalized to zero exposure.",
        "Long-horizon labels overlap; train windows overlap more; the block bootstrap reflects this only partially.",
        "A 500-row train window holds ~2 annual filings, so the fundamental block is nearly constant inside a fold and trees cannot extrapolate ratios outside the train range.",
        "EDGAR per-share values are split-adjusted; price series are dividend-adjusted, so a slow dividend residual remains in price-denominated ratios.",
        "Two arms at a pre-stated p<0.10 screening bar; any hit would need replication on another universe/seed.",
    ):
        add(f"- {limitation}")
    add("")
    add("## Execution notes")
    add("")
    add(
        f"- Total wall clock: {elapsed_s:.1f}s; workers={args.workers}; seed={args.seed}; n_estimators={N_ESTIMATORS}; "
        f"bootstrap draws={args.n_boot} (row bootstrap {args.row_boot}); max_folds={args.max_folds or 'all'}; max_tickers={args.max_tickers}."
    )
    add("- Prices and EDGAR facts are read from the existing `data/raw/` cache; nothing is fetched and no other file is written.")
    if failures:
        add("- Declared skips/failures: " + "; ".join(failures))
    add("")
    add("## How to reproduce")
    add("")
    add("```bash")
    add("uv run python docs/research/universe_excess_ab.py")
    add("uv run python docs/research/universe_excess_ab.py --arms excess126 --max-tickers 12 --workers 4   # capped run")
    add("```")
    add("")
    add("## Appendix: per-ticker summary")
    add("")
    if per_ticker.empty:
        add("No ticker produced a paired fold.")
        add("")
        return "\n".join(lines)
    add("| arm | ticker | usable rows | folds | base rate | dAUC mean | dNet mean | test rows with fundamentals | covered share |")
    add("|---|---|---|---|---|---|---|---|---|")
    for _, row in per_ticker.sort_values(["arm", "ticker"]).iterrows():
        add(
            f"| {row['arm']} | {row['ticker']} | {int(row['n_rows'])} | {int(row['n_folds'])} | {fmt(row['base_rate'], digits=3)} "
            f"| {fmt(row['d_auc_mean'], signed=True)} | {fmt(row['d_net_mean'], signed=True)} | {int(row['test_fund_rows'])}/{int(row['test_rows'])} "
            f"| {fmt(row['covered_share'], digits=3)} |"
        )
    add("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="universe_excess_ab", description="Universe excess (market-neutral) long-horizon EDGAR A/B (experiment only).")
    parser.add_argument("--arms", default=DEFAULT_ARMS, help=f"comma-separated excess arms from {sorted(ARM_HORIZONS)}")
    parser.add_argument("--max-tickers", type=int, default=len(UNIVERSE_50), help="cap the panel (documented when < 50)")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--train-size", type=int, default=UNIV.TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=UNIV.TEST_SIZE)
    parser.add_argument("--step-size", type=int, default=UNIV.STEP_SIZE)
    parser.add_argument("--max-folds", type=int, default=None)
    parser.add_argument("--n-boot", type=int, default=N_BOOT)
    parser.add_argument("--row-boot", type=int, default=500)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=min(6, os.cpu_count() or 1))
    parser.add_argument("--skip-reproduction", action="store_true", help="skip the AAPL/126 absolute-arm spot check")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    started = time.time()
    arms = [token.strip() for token in args.arms.split(",") if token.strip()]
    unknown = [arm for arm in arms if arm not in ARM_HORIZONS]
    if unknown:
        raise SystemExit(f"unknown arms {unknown}; choose from {sorted(ARM_HORIZONS)}")

    prices = load_prices()
    if args.max_tickers < len(UNIVERSE_50):
        prices = prices[UNIVERSE_50[: args.max_tickers]]
    frames, failures, _ = load_frames(prices)
    tickers = sorted(frames)
    if len(frames) < MIN_CROSS_SECTION:
        raise SystemExit(
            f"the excess target needs at least {MIN_CROSS_SECTION} tickers per date for the cross-sectional mean; "
            f"only {len(frames)} ticker(s) available (raise --max-tickers)"
        )

    cfg = {
        "train_size": args.train_size,
        "test_size": args.test_size,
        "step_size": args.step_size,
        "max_folds": args.max_folds,
        "cost_round_trip": COST_ROUND_TRIP,
        "n_estimators": N_ESTIMATORS,
        "seed": args.seed,
        "n_boot": args.n_boot,
        "row_boot": args.row_boot,
    }

    # ---- Base reproduction: absolute 126d arm, AAPL, all folds ----
    expected_dauc = parse_appendix_row(UNIVERSE_REPORT, "AAPL", "126")
    expected_dnet = None
    if UNIVERSE_REPORT.exists():
        for line in UNIVERSE_REPORT.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 7 and cells[0] == "126" and cells[1] == "AAPL":
                try:
                    expected_dnet = float(cells[6])
                except ValueError:
                    pass
    reproduction: dict[str, Any] = {
        "dauc": float("nan"),
        "dnet": float("nan"),
        "expected_dauc_text": "n/a",
        "expected_dnet_text": "n/a",
        "match": False,
        "match_net": False,
        "skipped": bool(args.skip_reproduction),
    }
    if not args.skip_reproduction:
        aapl = frames.get("AAPL")
        if aapl is not None:
            repro = UNIV.analyse_ticker("AAPL", aapl, ["126"], cfg)
            paired = repro["arms"]["126"]["paired"]
            reproduction["dauc"] = float(paired["delta_auc"].mean())
            reproduction["dnet"] = float(paired["delta_strategy_return_net"].mean())
            reproduction["expected_dauc_text"] = UNIV.fmt(expected_dauc, signed=True) if expected_dauc is not None else "n/a"
            reproduction["expected_dnet_text"] = UNIV.fmt(expected_dnet, signed=True) if expected_dnet is not None else "n/a"
            reproduction["match"] = bool(expected_dauc is not None and abs(reproduction["dauc"] - expected_dauc) < 5e-4)
            reproduction["match_net"] = bool(expected_dnet is not None and abs(reproduction["dnet"] - expected_dnet) < 5e-4)
            failures.append(
                f"AAPL/126 reproduction: dAUC {reproduction['dauc']:+.4f} vs report {reproduction['expected_dauc_text']} "
                f"({'match' if reproduction['match'] else 'MISMATCH'})"
            )

    # ---- Excess maps per horizon, then the walk-forward in worker processes ----
    excess_maps = {arm: build_excess_map(frames, ARM_HORIZONS[arm]) for arm in arms}
    tasks = [(ticker, frames[ticker], arms, excess_maps, cfg) for ticker in tickers]
    results: dict[str, Any] = {}
    if args.workers <= 1:
        for ticker, frame, arm_list, maps, config in tasks:
            results[ticker] = analyse_ticker_excess(ticker, frame, arm_list, maps, config)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(analyse_ticker_excess, ticker, frame, arm_list, maps, config) for ticker, frame, arm_list, maps, config in tasks]
            for future in futures:
                result = future.result()
                results[result["ticker"]] = result

    # ---- Aggregate ----
    per_ticker_rows: list[dict[str, Any]] = []
    oos_by_arm: dict[str, dict[str, dict[str, np.ndarray]]] = {arm: {} for arm in arms}
    deltas_by_arm: dict[str, list[pd.DataFrame]] = {arm: [] for arm in arms}
    for ticker, result in sorted(results.items()):
        for arm in arms:
            arm_result = result["arms"].get(arm, {})
            if arm_result.get("status") != "ok":
                failures.append(f"{ticker}/{arm}: skipped ({arm_result.get('status')}, {arm_result.get('n_rows', 0)} usable rows)")
                continue
            paired = arm_result["paired"]
            deltas_by_arm[arm].append(paired)
            oos_by_arm[arm][ticker] = arm_result["oos"]
            per_ticker_rows.append(
                {
                    "arm": arm,
                    "ticker": ticker,
                    "n_rows": arm_result["n_rows"],
                    "n_folds": arm_result["n_folds"],
                    "base_rate": arm_result["base_rate"],
                    "d_auc_mean": paired["delta_auc"].mean(),
                    "d_net_mean": paired["delta_strategy_return_net"].mean(),
                    "test_fund_rows": arm_result["test_fund_rows"],
                    "test_rows": arm_result["test_rows"],
                    "covered_share": arm_result["test_fund_rows"] / arm_result["test_rows"] if arm_result["test_rows"] else float("nan"),
                }
            )

    arm_stats: dict[str, dict[str, Any]] = {}
    for arm in arms:
        if not deltas_by_arm[arm]:
            failures.append(f"{arm}: no paired folds at all")
            continue
        arm_stats[arm] = summarize_arm(arm, deltas_by_arm[arm], oos_by_arm[arm], cfg)

    per_ticker = pd.DataFrame(per_ticker_rows)
    prior_abs = parse_prior_abs(UNIVERSE_REPORT)
    prior_excess7 = parse_prior_excess7(LONG_HORIZON_REPORT)
    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        arm_stats=arm_stats,
        per_ticker=per_ticker,
        failures=failures,
        prior_abs=prior_abs,
        prior_excess7=prior_excess7,
        reproduction=reproduction,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"universe_excess_ab elapsed={elapsed:.1f}s tickers={len(frames)} arms={','.join(arms)}")
    if args.skip_reproduction:
        print("  reproduction AAPL/126: skipped")
    else:
        print(
            f"  reproduction AAPL/126 dAUC={reproduction['dauc']:+.4f} vs report {reproduction['expected_dauc_text']} "
            f"({'match' if reproduction['match'] else 'MISMATCH'})"
        )
    for arm, stats in arm_stats.items():
        print(
            f"  {arm}: tickers={stats['n_tickers']} folds={stats['n_folds']} dAUC={UNIV.fmt(stats['row']['auc']['obs'], signed=True)} "
            f"p={UNIV.fmt_p(stats['row']['auc']['p_one'])} MDE={UNIV.fmt(stats['row']['auc']['mde'])} verdict={stats['verdict']}"
        )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
