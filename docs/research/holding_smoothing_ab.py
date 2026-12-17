"""Holding-period / smoothing A/B on canonical walk-forward OOF probabilities.

Experiment only (no production code touched). Question (audit W1,
``docs/research/improvements_audit_dec2026.md``): does reducing daily churn —
via a minimum holding period, a wider hysteresis band, or probability
smoothing — improve net-of-cost performance over the daily long/cash strategy
on the *same* canonical walk-forward folds?

Protocol is identical to ``scripts/walk_forward_canonical.py`` (read-only
reuse of its approach, not edited): rolling train=500 / test=63 / step=63,
embargo=5, ``RandomForestClassifier(n_estimators=100,
class_weight='balanced')`` retrained per fold, features from
``available_feature_cols`` on ``data/interim/features_*_ml_ready.csv``.
One recorded OOF probability pass per ticker is made; all variants are then
applied analytically to those probabilities (no retraining per variant).

Accounting (identical for every probability variant): a decision taken at
close of day t (from p_t) determines the position earning the t -> t+1
close-to-close return; the last test day's decision earns nothing inside the
fold and is ignored. Each fold starts flat (cash). Every position change
that takes effect inside the fold — including the initial entry from cash —
is charged ``cost_per_side`` (default 0.0015 = 15 bps). No forced liquidation
cost is charged at fold end (matching canonical convention). Variant net per
fold = sum(position * daily return) - (n_changes * cost_per_side).

Variants (all stateful long/cash, start flat):
  1. ``daily``          baseline: enter when p >= 0.60, exit when p <= 0.40,
                        otherwise hold previous position; evaluated daily.
  2. ``min_hold_5d``    same 0.60/0.40 bands, but once long the position must
                        be held at least 5 trading days (5 earned daily
                        returns) before a normal exit (p <= 0.40) is allowed.
                        Kill-switch: p <= 0.20 exits immediately regardless
                        of holding time ("strongly opposite" signal).
  3. ``hysteresis_wide`` enter p >= 0.65, exit p <= 0.35, else hold; daily.
  4. ``smoothed_5d``    p replaced by its 5-day rolling mean within the fold
                        (``min_periods=1``: expanding mean over available
                        within-fold OOF probas for the first 4 days), then
                        the 0.60/0.40 daily rule of variant 1.

A ``canonical`` reference column replicates the published canonical rule
exactly (long iff previous day's RF prediction == 1, framework cost =
position changes inside the 63 predictions x 15 bps) purely as a
reproduction check against ``reports/walk_forward_canonical.md``; it is not
one of the compared variants.

Usage:
    uv run python docs/research/holding_smoothing_ab.py
    uv run python docs/research/holding_smoothing_ab.py --tickers AAPL MSFT
    uv run python docs/research/holding_smoothing_ab.py --max-folds 5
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

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.backtest.walk_forward_framework import validate_no_lookahead, walk_forward_validate  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402

TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
EMBARGO = 5
HORIZON = 5
DEFAULT_COST_PER_SIDE = 0.0015
DEFAULT_N_ESTIMATORS = 100
SEED = 42
INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "holding_smoothing_ab_report.md"

# Published canonical per-ticker means (reports/walk_forward_canonical.md
# summary table) used only as a reproduction check for the OOF pass.
PUBLISHED_CANONICAL_NET_MEAN = {
    "AAPL": -0.0010, "AMZN": 0.0004, "GOOGL": 0.0059, "META": 0.0037,
    "MSFT": 0.0073, "NVDA": 0.0152, "TSLA": 0.0363,
}
PUBLISHED_CANONICAL_BH_MEAN = {
    "AAPL": 0.0644, "AMZN": 0.0714, "GOOGL": 0.0593, "META": 0.0745,
    "MSFT": 0.0537, "NVDA": 0.1402, "TSLA": 0.1061,
}

ENTER = 0.60
EXIT = 0.40
KILL = 0.20
MIN_HOLD = 5
WIDE_ENTER = 0.65
WIDE_EXIT = 0.35
SMOOTH_WINDOW = 5
VARIANTS = ["daily", "min_hold_5d", "hysteresis_wide", "smoothed_5d"]


# ---------------------------------------------------------------------------
# Recording wrapper (same pattern as scripts/walk_forward_canonical.py)
# ---------------------------------------------------------------------------

class _RecordingClassifier:
    """Records predictions/probas during ``walk_forward_validate``."""

    def __init__(self, base: Any, sink: list[dict[str, Any]]) -> None:
        self._base = base
        self._sink = sink

    def fit(self, X: Any, y: Any) -> "_RecordingClassifier":
        self._base.fit(X, y)
        return self

    def predict(self, X: Any) -> np.ndarray:
        preds = np.asarray(self._base.predict(X))
        self._sink.append({"preds": preds, "proba": self._pos_proba(X)})
        return preds

    def predict_proba(self, X: Any) -> np.ndarray:
        return np.asarray(self._base.predict_proba(X))

    def _pos_proba(self, X: Any) -> np.ndarray:
        classes = list(getattr(self._base, "classes_", [0, 1]))
        if len(classes) == 1:
            return np.full(len(X), 1.0 if classes[0] == 1 else 0.0)
        proba = np.asarray(self._base.predict_proba(X))
        col = classes.index(1) if 1 in classes else proba.shape[1] - 1
        return proba[:, col]


# ---------------------------------------------------------------------------
# Position generators (decision at close t earns return t -> t+1)
# ---------------------------------------------------------------------------

def positions_threshold(p: np.ndarray, enter: float, exit_: float) -> np.ndarray:
    """Stateful hysteresis: enter at p>=enter, exit at p<=exit_, else hold."""
    pos = np.zeros(len(p), dtype=int)
    state = 0
    for t, pt in enumerate(p):
        if state == 0 and pt >= enter:
            state = 1
        elif state == 1 and pt <= exit_:
            state = 0
        pos[t] = state
    return pos


def positions_min_hold(
    p: np.ndarray,
    enter: float = ENTER,
    exit_: float = EXIT,
    kill: float = KILL,
    min_hold: int = MIN_HOLD,
) -> np.ndarray:
    """Enter at p>=enter; exit at p<=exit_ only after >=min_hold earned days,
    or immediately on the kill-switch p<=kill. `held` counts earned daily
    returns in the current position at each decision point."""
    pos = np.zeros(len(p), dtype=int)
    state = 0
    held = 0
    for t, pt in enumerate(p):
        if state == 0:
            if pt >= enter:
                state = 1
                held = 0
        else:
            if pt <= kill or (pt <= exit_ and held >= min_hold):
                state = 0
                held = 0
        pos[t] = state
        if state == 1:
            held += 1  # return earned overnight t -> t+1
    return pos


def smoothed(p: np.ndarray, window: int = SMOOTH_WINDOW) -> np.ndarray:
    return pd.Series(p).rolling(window, min_periods=1).mean().to_numpy(dtype=float)


def variant_positions(name: str, p: np.ndarray) -> np.ndarray:
    if name == "daily":
        return positions_threshold(p, ENTER, EXIT)
    if name == "min_hold_5d":
        return positions_min_hold(p)
    if name == "hysteresis_wide":
        return positions_threshold(p, WIDE_ENTER, WIDE_EXIT)
    if name == "smoothed_5d":
        return positions_threshold(smoothed(p), ENTER, EXIT)
    raise ValueError(f"unknown variant {name!r}")


# ---------------------------------------------------------------------------
# Fold evaluation
# ---------------------------------------------------------------------------

def evaluate_positions(pos: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Net/gross/cost/trades for decision positions over one fold.

    Uses decisions pos[:-1] (last day earns nothing in-fold). Trades count
    changes vs previous decision, starting flat (initial entry counts).
    """
    d = np.asarray(pos[:-1], dtype=int)
    prices = np.asarray(close, dtype=float)
    if len(d) == 0 or len(prices) < 2:
        return {"gross": 0.0, "net": 0.0, "cost": 0.0, "trades": 0, "cash_frac": 1.0}
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(d * daily[: len(d)]))
    prev = np.concatenate([[0], d[:-1]])
    trades = int(np.sum(d != prev))
    cost = trades * float(cost_per_side)
    return {
        "gross": gross,
        "net": gross - cost,
        "cost": cost,
        "trades": trades,
        "cash_frac": float(np.mean(d == 0)),
    }


def canonical_fold_net(preds: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Exact replication of the canonical rule (reproduction check only)."""
    preds = np.asarray(preds)
    prices = np.asarray(close, dtype=float)
    positions_prev = np.where(preds[:-1] > 0, 1.0, 0.0)
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(positions_prev * daily[: len(positions_prev)]))
    all_pos = np.where(preds > 0, 1, 0)
    changes = int(np.sum(all_pos[1:] != all_pos[:-1])) if len(all_pos) > 1 else 0
    cost = changes * float(cost_per_side)
    return {"gross": gross, "net": gross - cost, "cost": cost, "trades": changes}


def buy_and_hold(close: np.ndarray) -> float:
    prices = np.asarray(close, dtype=float)
    if len(prices) < 2 or prices[0] == 0:
        return 0.0
    return float(prices[-1] / prices[0] - 1.0)


# ---------------------------------------------------------------------------
# OOF pass per ticker (one RF fit per fold, shared by all variants)
# ---------------------------------------------------------------------------

def prepare_frame(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    if "timestamp" in out.columns:
        out["timestamp"] = pd.to_datetime(out["timestamp"])
        out = out.sort_values("timestamp").set_index("timestamp")
    else:
        out.index = pd.to_datetime(out.index)
        out = out.sort_index()
    return out.dropna(subset=[*feature_cols, "target", "close"])


def run_ticker(
    df: pd.DataFrame,
    feature_cols: list[str],
    *,
    ticker: str,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    max_folds: int | None,
) -> pd.DataFrame:
    """One recorded OOF pass; returns one row per fold x variant (+ canonical/B&H refs)."""
    prep = prepare_frame(df, feature_cols)
    if max_folds is not None:
        needed = TRAIN_SIZE + EMBARGO + (max_folds - 1) * STEP_SIZE + TEST_SIZE
        prep = prep.iloc[:needed]

    sink: list[dict[str, Any]] = []

    def factory() -> _RecordingClassifier:
        base = RandomForestClassifier(
            n_estimators=int(n_estimators),
            random_state=int(seed),
            n_jobs=-1,
            class_weight="balanced",
        )
        return _RecordingClassifier(base, sink)

    results = walk_forward_validate(
        prep,
        feature_cols,
        "target",
        factory,
        train_size=TRAIN_SIZE,
        test_size=TEST_SIZE,
        step_size=STEP_SIZE,
        embargo=EMBARGO,
        cost_bps=float(cost_per_side) * 10000.0,
    )
    if results.empty:
        return pd.DataFrame()
    validate_no_lookahead(results, min_embargo=EMBARGO, index=prep.index)
    if len(sink) != len(results):
        raise RuntimeError(f"{ticker}: recorded {len(sink)} folds for {len(results)} results")

    rows: list[dict[str, Any]] = []
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = TRAIN_SIZE + EMBARGO + i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        close = test_df["close"].to_numpy(dtype=float)
        p = np.asarray(sink[i]["proba"], dtype=float)
        preds = np.asarray(sink[i]["preds"])
        bh = buy_and_hold(close)
        can = canonical_fold_net(preds, close, cost_per_side)
        row: dict[str, Any] = {
            "ticker": ticker,
            "fold": int(r["period"]),
            "test_start": pd.Timestamp(r["test_start"]),
            "test_end": pd.Timestamp(r["test_end"]),
            "buy_hold": bh,
            "canonical_net": can["net"],
            "canonical_gross": can["gross"],
            "canonical_cost": can["cost"],
            "canonical_trades": can["trades"],
        }
        for name in VARIANTS:
            ev = evaluate_positions(variant_positions(name, p), close, cost_per_side)
            row.update(
                {
                    f"{name}_net": ev["net"],
                    f"{name}_gross": ev["gross"],
                    f"{name}_cost": ev["cost"],
                    f"{name}_trades": ev["trades"],
                    f"{name}_cash_frac": ev["cash_frac"],
                }
            )
        rows.append(row)
    return pd.DataFrame(rows)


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


def fmt(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def paired_delta(candidate: pd.Series, baseline: pd.Series) -> dict[str, float]:
    delta = (candidate - baseline).astype(float)
    s = stats(delta)
    n = s["n"]
    t_stat = float(s["mean"] / (s["std"] / np.sqrt(n))) if n > 1 and s["std"] > 0 else float("nan")
    return {
        "mean_delta": s["mean"],
        "std_delta": s["std"],
        "min_delta": s["min"],
        "t_stat": t_stat,
        "win_rate": float(np.mean(delta.to_numpy() > 0)) if n else float("nan"),
        "n": n,
    }


def build_report(
    *,
    per_ticker: pd.DataFrame,
    canonical_check: list[dict[str, Any]],
    notes: list[str],
    runtime_s: float,
    cost_per_side: float,
    n_estimators: int,
    max_folds: int | None,
    tickers_run: list[str],
    n_features: dict[str, int],
    n_rows: dict[str, int],
) -> str:
    lines: list[str] = []
    lines.append("# Holding-period / smoothing A/B on canonical WF folds (W1 experiment)")
    lines.append("")
    lines.append(
        "> **Real data**, one shared OOF probability pass per ticker on the canonical "
        "folds of `reports/walk_forward_canonical.md` (train=500, test=63, step=63, "
        "embargo=5, RF(100, `class_weight='balanced')` per fold, seed=42). "
        "Experiment only: no production code was changed."
    )
    lines.append("")
    lines.append("## Variants (precise definitions)")
    lines.append("")
    lines.append(
        "Decision at close of day t from OOF probability p_t earns the t->t+1 return; "
        "each fold starts flat; every in-fold position change (including initial entry) "
        f"costs {cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps/side); no fold-end "
        "liquidation cost. Net/fold = gross - cost."
    )
    lines.append("")
    lines.append("| variant | rule |")
    lines.append("|---|---|")
    lines.append("| `daily` (baseline) | enter p>=0.60, exit p<=0.40, else hold; checked daily |")
    lines.append(
        "| `min_hold_5d` | enter p>=0.60; exit p<=0.40 only after >=5 earned holding days; "
        "kill-switch exit at p<=0.20 regardless of holding time |"
    )
    lines.append("| `hysteresis_wide` | enter p>=0.65, exit p<=0.35, else hold; checked daily |")
    lines.append(
        "| `smoothed_5d` | 5d rolling mean of p within fold (min_periods=1), then daily 0.60/0.40 rule |"
    )
    lines.append("")
    lines.append(
        "Note on the baseline label: the published canonical rule is long iff the previous "
        "day's RF *prediction* is 1 (p>0.5), not a 0.60/0.40 band. `daily` above is the "
        "probability-band daily-churn rule specified for this experiment; the exact "
        "canonical rule is reproduced separately below as a check."
    )
    lines.append("")
    lines.append("## Reproduction check vs published canonical WF")
    lines.append("")
    lines.append("| ticker | folds | canonical net mean (this run) | published | diff | B&H mean (this run) | published |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for c in canonical_check:
        lines.append(
            f"| {c['ticker']} | {c['n']} | {fmt(c['net_mean'])} | {fmt(c['pub_net'])} | {fmt(c['net_diff'])} "
            f"| {fmt(c['bh_mean'])} | {fmt(c['pub_bh'])} |"
        )
    max_diff = max((abs(c["net_diff"]) for c in canonical_check if np.isfinite(c["net_diff"])), default=float("nan"))
    lines.append("")
    if max_folds is None:
        lines.append(
            f"Max |diff| on canonical net mean across tickers: {fmt(max_diff)}. A near-zero "
            "max diff confirms this OOF pass uses the identical folds/model as the canonical report."
        )
    else:
        lines.append(
            f"Max |diff| on canonical net mean across tickers: {fmt(max_diff)} (partial run "
            f"with max_folds={max_folds}: published means cover all folds, so a nonzero diff "
            "is expected here and is not a reproduction failure)."
        )
    lines.append("")
    lines.append("## Per-ticker results (net return per fold)")
    lines.append("")
    lines.append(
        "Each cell: mean / std / min of per-fold net. Turnover = position-change sides "
        "per fold (mean); trades = total sides over the ticker's folds; cash = mean "
        "fraction of decision days flat."
    )
    lines.append("")
    for ticker in tickers_run:
        sub = per_ticker[per_ticker["ticker"] == ticker]
        if sub.empty:
            continue
        lines.append(f"### {ticker} ({n_features.get(ticker, '?')} features, {n_rows.get(ticker, '?')} rows, {int(sub['fold'].nunique())} folds)")
        lines.append("")
        lines.append("| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | cash frac | vs B&H mean gap |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        bh_mean = float(sub["buy_hold"].mean())
        for v in VARIANTS:
            net = stats(sub[f"{v}_net"])
            lines.append(
                f"| {v} | {fmt(net['mean'])} | {fmt(net['std'])} | {fmt(net['min'])} "
                f"| {fmt(sub[f'{v}_gross'].mean())} | {fmt(sub[f'{v}_cost'].mean())} "
                f"| {fmt(sub[f'{v}_trades'].mean(), 2)} | {int(sub[f'{v}_trades'].sum())} "
                f"| {fmt(sub[f'{v}_cash_frac'].mean(), 3)} | {fmt(net['mean'] - bh_mean)} |"
            )
        lines.append("")
    lines.append("## Pooled comparison (all folds, equal weight per fold)")
    lines.append("")
    pooled_folds = per_ticker
    bh_s = stats(pooled_folds["buy_hold"])
    lines.append(
        f"Folds pooled: {bh_s['n']} | B&H mean/std/min: {fmt(bh_s['mean'])} / {fmt(bh_s['std'])} / {fmt(bh_s['min'])}"
    )
    lines.append("")
    lines.append(
        "| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | "
        "cash frac | gap vs B&H | paired Δ vs daily (mean, t, win%) | tickers beating daily | "
        "tickers beating B&H |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    verdict_lines: list[str] = []
    for v in VARIANTS:
        net = stats(pooled_folds[f"{v}_net"])
        gross_m = float(pooled_folds[f"{v}_gross"].mean())
        cost_m = float(pooled_folds[f"{v}_cost"].mean())
        turn_m = float(pooled_folds[f"{v}_trades"].mean())
        trades_t = int(pooled_folds[f"{v}_trades"].sum())
        cash_m = float(pooled_folds[f"{v}_cash_frac"].mean())
        if v == "daily":
            delta_txt = "— (baseline)"
            beats_daily, beats_bh = "—", sum(
                1 for t in tickers_run
                if float(per_ticker.loc[per_ticker["ticker"] == t, f"{v}_net"].mean())
                > float(per_ticker.loc[per_ticker["ticker"] == t, "buy_hold"].mean())
            )
        else:
            d = paired_delta(pooled_folds[f"{v}_net"], pooled_folds["daily_net"])
            delta_txt = f"{fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, {fmt(d['win_rate'] * 100, 1)}%)"
            beats_daily = sum(
                1 for t in tickers_run
                if float(per_ticker.loc[per_ticker["ticker"] == t, f"{v}_net"].mean())
                > float(per_ticker.loc[per_ticker["ticker"] == t, "daily_net"].mean())
            )
            beats_bh = sum(
                1 for t in tickers_run
                if float(per_ticker.loc[per_ticker["ticker"] == t, f"{v}_net"].mean())
                > float(per_ticker.loc[per_ticker["ticker"] == t, "buy_hold"].mean())
            )
            material = d["mean_delta"] >= 0.005 and d["t_stat"] >= 2.0 and beats_daily >= 4
            verdict_lines.append(
                f"- `{v}` vs `daily`: pooled Δmean {fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, "
                f"win {fmt(d['win_rate'] * 100, 1)}% of folds), beats daily on {beats_daily}/7 tickers, "
                f"beats B&H on {beats_bh}/7 tickers -> "
                + ("MATERIALLY BETTER than churn by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers)."
                   if material else
                   "not materially better than churn by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers).")
            )
        lines.append(
            f"| {v} | {fmt(net['mean'])} | {fmt(net['std'])} | {fmt(net['min'])} | {fmt(gross_m)} | {fmt(cost_m)} "
            f"| {fmt(turn_m, 2)} | {trades_t} | {fmt(cash_m, 3)} | {fmt(net['mean'] - bh_s['mean'])} | {delta_txt} | {beats_daily} | {beats_bh} |"
        )
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    lines.append("Pre-stated materiality bar: pooled mean Δ vs `daily` >= +0.005/fold, paired t >= 2, and better mean net than `daily` on >=4/7 tickers.")
    lines.append("")
    for vl in verdict_lines:
        lines.append(vl)
    best = None
    best_gap = float("inf")
    for v in VARIANTS:
        gap = abs(float(pooled_folds[f"{v}_net"].mean()) - bh_s["mean"])
        if gap < best_gap:
            best, best_gap = v, gap
    lines.append(
        f"- Closest variant to pooled B&H ({fmt(bh_s['mean'])} mean/fold): `{best}` at "
        f"{fmt(float(pooled_folds[f'{best}_net'].mean()))} (gap {fmt(float(pooled_folds[f'{best}_net'].mean()) - bh_s['mean'])}). "
        "None of the variants is judged 'approaching B&H' unless its pooled gap is small "
        "relative to the daily baseline's gap and it beats B&H on a majority of tickers; "
        "see the pooled table."
    )
    lines.append(
        "- Cost side: compare `cost mean` and `turnover/fold` across variants in the pooled "
        "table — a variant that only cuts cost/gross share but still trails B&H is a cheaper "
        "failure, not an improvement (audit W1 criterion)."
    )
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    for n in notes:
        lines.append(f"- {n}")
    lines.append(
        f"- Runtime (single OOF pass, all variants analytic): {runtime_s:.1f}s. "
        f"n_estimators={n_estimators}, seed={SEED}, max_folds={max_folds}."
    )
    lines.append(f"- Cost per side: {cost_per_side:.4f}.")
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/holding_smoothing_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Holding-period/smoothing A/B on canonical WF OOF probabilities (W1 experiment).")
    parser.add_argument("--tickers", nargs="*", default=None)
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--max-folds", type=int, default=None)
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    notes: list[str] = []
    files = {p.stem.removeprefix("features_").removesuffix("_ml_ready"): p for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))}
    if args.tickers:
        files = {t.upper(): files[t.upper()] for t in args.tickers if t.upper() in files}
    if not files:
        report = (
            "# Holding-period / smoothing A/B on canonical WF folds (W1 experiment)\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing was fabricated).\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data in {args.interim_dir}; report written to {args.output}")
        return 0

    frames: dict[str, tuple[pd.DataFrame, list[str]]] = {}
    n_features: dict[str, int] = {}
    n_rows: dict[str, int] = {}
    for ticker, path in sorted(files.items()):
        df = pd.read_csv(path, parse_dates=["timestamp"])
        cols = available_feature_cols(df)
        if not cols:
            notes.append(f"{ticker}: skipped (no known feature columns in {path.name}).")
            continue
        for col in ("timestamp", "close", "target"):
            if col not in df.columns:
                raise ValueError(f"{path}: missing required column {col!r}")
        frames[ticker] = (df, cols)
        n_features[ticker] = len(cols)
        n_rows[ticker] = int(len(df.dropna(subset=[*cols, "target", "close"])))
        notes.append(f"{ticker}: {path.name}, {n_features[ticker]} features, {n_rows[ticker]} usable rows.")

    all_rows: list[pd.DataFrame] = []
    for ticker in sorted(frames):
        df, cols = frames[ticker]
        fold_df = run_ticker(
            df, cols, ticker=ticker, cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators, seed=args.seed, max_folds=args.max_folds,
        )
        if fold_df.empty:
            notes.append(f"{ticker}: 0 folds.")
            continue
        all_rows.append(fold_df)
        notes.append(f"{ticker}: {int(fold_df['fold'].nunique())} folds through the shared OOF pass.")

    if not all_rows:
        report = (
            "# Holding-period / smoothing A/B on canonical WF folds (W1 experiment)\n\n"
            "**NO FOLDS**: interim files present but no fold fitted.\n\n"
            + "\n".join(f"- {n}" for n in notes)
            + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no folds; report written to {args.output}")
        return 0

    # Fold-level wide frame: one row per (ticker, fold) with every variant column.
    wide = pd.concat(all_rows, ignore_index=True).sort_values(["ticker", "fold"]).reset_index(drop=True)

    canonical_check: list[dict[str, Any]] = []
    for ticker in sorted(frames):
        sub = wide[wide["ticker"] == ticker]
        if sub.empty:
            continue
        pub_net = PUBLISHED_CANONICAL_NET_MEAN.get(ticker, float("nan"))
        pub_bh = PUBLISHED_CANONICAL_BH_MEAN.get(ticker, float("nan"))
        canonical_check.append({
            "ticker": ticker,
            "n": int(len(sub)),
            "net_mean": float(sub["canonical_net"].mean()),
            "pub_net": pub_net,
            "net_diff": float(sub["canonical_net"].mean()) - pub_net if np.isfinite(pub_net) else float("nan"),
            "bh_mean": float(sub["buy_hold"].mean()),
            "pub_bh": pub_bh,
        })

    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        per_ticker=wide,
        canonical_check=canonical_check,
        notes=notes,
        runtime_s=runtime_s,
        cost_per_side=args.cost_per_side,
        n_estimators=args.n_estimators,
        max_folds=args.max_folds,
        tickers_run=sorted(frames),
        n_features=n_features,
        n_rows=n_rows,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    print(f"tickers={sorted(frames)} folds={len(wide)} runtime={runtime_s:.1f}s")
    for v in VARIANTS:
        print(f"{v}: pooled net mean={float(wide[f'{v}_net'].mean()):.4f} (B&H {float(wide['buy_hold'].mean()):.4f})")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
