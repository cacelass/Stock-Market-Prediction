"""Threshold / regime decision-layer A/B on canonical walk-forward OOF probabilities.

Experiment only (no production code touched). Question: with the same OOF
probabilities as ``reports/walk_forward_canonical.md``, does a better
*decision layer* recover net return that the fixed 0.60/0.40 probability band
leaves on the table? Three decision layers are compared against that band:

1. ``base``   fixed band 0.60/0.40 (baseline, stateful hysteresis, daily).
2. ``thr``    train-window-optimized entry threshold. For each test fold, the
              entry threshold is chosen from a grid (0.50..0.75 step 0.025,
              exit fixed at 0.40) to maximize NET return over the *expanding
              set of prior folds' OOF predictions* only (the OOF history before
              the current test window), subject to a minimum-trades
              constraint. The chosen threshold is then applied to the test
              fold: no test-window information enters the choice.
3. ``reg``    regime-scaled exposure: band position multiplied by a factor
              from the realized-volatility phase (21d rolling std of daily
              returns, causal). Phase cut points (terciles) come from the
              fold's TRAIN window only; mapping is pre-registered:
              low vol -> 1.0, mid -> 0.75, high -> 0.5.
4. ``combo``  the same regime scaling on top of the optimized threshold; the
              threshold for this variant is selected on the regime-scaled net
              of the prior OOF folds (each prior fold scaled with its own
              train-window cut points), so the combination is chosen jointly
              without test leakage.

Protocol is identical to ``scripts/walk_forward_canonical.py`` (read-only
reuse of its approach, not edited): rolling train=500 / test=63 / step=63,
embargo=5, ``RandomForestClassifier(n_estimators=100,
class_weight='balanced')`` retrained per fold, features from
``available_feature_cols`` on ``data/interim/features_*_ml_ready.csv``.
One recorded OOF probability pass per ticker; every decision layer is then
applied analytically to those probabilities (no retraining per variant).

Accounting (identical to the holding/smoothing experiment): a decision at
close of day t (from p_t) determines the position earning the t -> t+1
close-to-close return; the last test day's decision earns nothing inside the
fold. Each fold starts flat (cash). Every position change is charged
``cost_per_side`` (default 0.0015 = 15 bps): for binary positions one full
side per change, for fractional regime exposures ``|Δposition| * cost``
(proportional to the traded notional). No forced liquidation at fold end.
Variant net per fold = sum(position * daily return) - cost.

The canonical long/cash rule is reproduced as a check against the current
``reports/walk_forward_canonical.md`` summary table (parsed at runtime, not
hardcoded: the earlier holding/smoothing report predates the Dec-2026 schema
freeze and its hardcoded reference constants are stale).

Usage:
    uv run python docs/research/threshold_regime_ab.py
    uv run python docs/research/threshold_regime_ab.py --tickers AAPL MSFT
    uv run python docs/research/threshold_regime_ab.py --max-folds 5
"""

from __future__ import annotations

import argparse
import re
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
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "threshold_regime_ab_report.md"

# Decision layer (pre-registered before looking at results).
ENTER = 0.60
EXIT_ = 0.40
GRID = tuple(round(float(x), 3) for x in np.arange(0.50, 0.7501, 0.025))
MIN_TRADES_PER_FOLD = 0.5  # a candidate threshold needs >= 0.5 trades/prior fold on average
MIN_SELECTION_FOLDS = 2  # need >= 2 prior OOF folds before optimizing anything
VOL_WINDOW = 21
VOL_MIN_PERIODS = 10
REGIME_FACTORS = (1.0, 0.75, 0.5)  # low / mid / high volatility phase
VARIANTS = [
    ("base", "fixed band 0.60/0.40 (baseline)"),
    ("thr", "train-window-optimized entry threshold"),
    ("reg", "regime-scaled exposure"),
    ("combo", "optimized threshold + regime"),
]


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
# Decision layers and fold accounting
# ---------------------------------------------------------------------------

def positions_band(p: np.ndarray, enter: float, exit_: float) -> np.ndarray:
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


def evaluate_positions(pos: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Net/gross/cost/trades/turnover/cash/exposure for one fold.

    Decisions pos[:-1] earn the close-to-close return; the last day earns
    nothing in-fold. Each position change costs ``|Δpos| * cost_per_side``.
    """
    pos = np.asarray(pos, dtype=float)
    prices = np.asarray(close, dtype=float)
    d = pos[:-1]
    if len(d) == 0 or len(prices) < 2:
        return {"gross": 0.0, "net": 0.0, "cost": 0.0, "trades": 0, "turnover": 0.0, "cash_frac": 1.0, "exposure": 0.0}
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(d * daily[: len(d)]))
    changes = d - np.concatenate([[0.0], d[:-1]])
    turnover = float(np.sum(np.abs(changes)))
    trades = int(np.sum(np.abs(changes) > 1e-12))
    cost = turnover * float(cost_per_side)
    return {
        "gross": gross,
        "net": gross - cost,
        "cost": cost,
        "trades": trades,
        "turnover": turnover,
        "cash_frac": float(np.mean(d == 0)),
        "exposure": float(np.mean(d)),
    }


def canonical_fold_net(preds: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Exact replication of the canonical long/cash rule (reproduction check)."""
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


def realized_vol(close: np.ndarray, window: int = VOL_WINDOW, min_periods: int = VOL_MIN_PERIODS) -> np.ndarray:
    """Causal rolling std of daily returns (uses close up to and including t)."""
    ret = pd.Series(np.asarray(close, dtype=float)).pct_change()
    return ret.rolling(window, min_periods=min_periods).std().to_numpy(dtype=float)


def regime_factor(vol: np.ndarray, q_lo: float, q_hi: float) -> np.ndarray:
    """Map vol phase (cut points from the train window) to an exposure factor."""
    factor = np.ones(len(vol), dtype=float)
    if not (np.isfinite(q_lo) and np.isfinite(q_hi) and q_hi > q_lo):
        return factor
    factor[(vol >= q_lo) & (vol <= q_hi)] = REGIME_FACTORS[1]
    factor[vol > q_hi] = REGIME_FACTORS[2]
    return factor


def choose_threshold(
    totals: dict[float, float],
    trades: dict[float, int],
    n_prior: int,
) -> tuple[float, bool]:
    """Best-net threshold on the prior OOF folds under the min-trades constraint.

    Ties are broken toward the baseline 0.60 (then the smaller threshold), so
    the choice is deterministic. Falls back to 0.60 when nothing is feasible.
    """
    need = max(1, int(np.ceil(MIN_TRADES_PER_FOLD * n_prior)))
    feasible = [tau for tau in GRID if trades[tau] >= need]
    if not feasible:
        return ENTER, False
    best = max(totals[tau] for tau in feasible)
    candidates = [tau for tau in feasible if totals[tau] >= best - 1e-12]
    return min(candidates, key=lambda t: (abs(t - ENTER), t)), True


def prepare_frame(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    if "timestamp" in out.columns:
        out["timestamp"] = pd.to_datetime(out["timestamp"])
        out = out.sort_values("timestamp").set_index("timestamp")
    else:
        out.index = pd.to_datetime(out.index)
        out = out.sort_index()
    return out.dropna(subset=[*feature_cols, "target", "close"])


# ---------------------------------------------------------------------------
# Shared OOF pass + analytic decision layers per ticker
# ---------------------------------------------------------------------------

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
    """One recorded OOF pass; returns one row per fold x variant (+ refs)."""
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

    close_all = prep["close"].to_numpy(dtype=float)
    vol_all = realized_vol(close_all)

    folds: list[dict[str, Any]] = []
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = TRAIN_SIZE + EMBARGO + i * STEP_SIZE
        train_pos = i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        close = test_df["close"].to_numpy(dtype=float)
        p = np.asarray(sink[i]["proba"], dtype=float)
        preds = np.asarray(sink[i]["preds"])
        vol_test = vol_all[test_pos : test_pos + TEST_SIZE]
        train_vol = vol_all[train_pos : train_pos + TRAIN_SIZE]
        finite_train_vol = train_vol[np.isfinite(train_vol)]
        if len(finite_train_vol) >= 20:
            q_lo, q_hi = (float(q) for q in np.quantile(finite_train_vol, [1.0 / 3.0, 2.0 / 3.0]))
        else:
            q_lo, q_hi = float("nan"), float("nan")
        folds.append(
            {
                "ticker": ticker,
                "fold": int(r["period"]),
                "test_start": pd.Timestamp(r["test_start"]),
                "test_end": pd.Timestamp(r["test_end"]),
                "p": p,
                "close": close,
                "factor": regime_factor(vol_test, q_lo, q_hi),
                "vol_train_q_lo": q_lo,
                "vol_train_q_hi": q_hi,
                "buy_hold": buy_and_hold(close),
                "canonical": canonical_fold_net(preds, close, cost_per_side),
            }
        )

    # Pre-compute each fold's OOF decision outcome for every grid threshold,
    # plain and regime-scaled (each fold scaled with its own train cut points).
    decision_cache: list[dict[str, dict[float, dict[str, dict[str, float]]]]] = []
    for f in folds:
        cache: dict[str, dict[float, dict[str, float]]] = {"plain": {}, "reg": {}}
        for tau in GRID:
            pos = positions_band(f["p"], tau, EXIT_)
            cache["plain"][tau] = evaluate_positions(pos, f["close"], cost_per_side)
            cache["reg"][tau] = evaluate_positions(pos * f["factor"], f["close"], cost_per_side)
        decision_cache.append(cache)

    # Expanding selection: fold k is chosen using folds 0..k-1 only.
    totals = {"plain": {tau: 0.0 for tau in GRID}, "reg": {tau: 0.0 for tau in GRID}}
    trade_counts = {"plain": {tau: 0 for tau in GRID}, "reg": {tau: 0 for tau in GRID}}
    rows: list[dict[str, Any]] = []
    for k, f in enumerate(folds):
        n_prior = k
        if n_prior >= MIN_SELECTION_FOLDS:
            tau_opt, thr_feasible = choose_threshold(totals["plain"], trade_counts["plain"], n_prior)
            tau_combo, combo_feasible = choose_threshold(totals["reg"], trade_counts["reg"], n_prior)
        else:
            tau_opt, thr_feasible = ENTER, False
            tau_combo, combo_feasible = ENTER, False

        chosen = {
            "base": positions_band(f["p"], ENTER, EXIT_),
            "thr": positions_band(f["p"], tau_opt, EXIT_),
            "reg": positions_band(f["p"], ENTER, EXIT_) * f["factor"],
            "combo": positions_band(f["p"], tau_combo, EXIT_) * f["factor"],
        }
        row: dict[str, Any] = {
            "ticker": ticker,
            "fold": f["fold"],
            "test_start": f["test_start"],
            "test_end": f["test_end"],
            "buy_hold": f["buy_hold"],
            "canonical_net": f["canonical"]["net"],
            "canonical_gross": f["canonical"]["gross"],
            "canonical_cost": f["canonical"]["cost"],
            "canonical_trades": f["canonical"]["trades"],
            "n_prior_oof_folds": n_prior,
            "tau_opt": tau_opt,
            "tau_opt_feasible": bool(thr_feasible),
            "tau_combo": tau_combo,
            "tau_combo_feasible": bool(combo_feasible),
            "regime_factor_mean": float(np.mean(f["factor"])),
            "vol_train_q_lo": f["vol_train_q_lo"],
            "vol_train_q_hi": f["vol_train_q_hi"],
        }
        for name, _ in VARIANTS:
            ev = evaluate_positions(chosen[name], f["close"], cost_per_side)
            for metric in ("net", "gross", "cost", "trades", "turnover", "cash_frac", "exposure"):
                row[f"{name}_{metric}"] = ev[metric]
        rows.append(row)

        for kind in ("plain", "reg"):
            for tau in GRID:
                totals[kind][tau] += decision_cache[k][kind][tau]["net"]
                trade_counts[kind][tau] += decision_cache[k][kind][tau]["trades"]

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Stats / report helpers
# ---------------------------------------------------------------------------

def stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().to_numpy(dtype=float)
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "max": float("nan"), "median": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "min": float(arr.min()),
        "max": float(arr.max()),
        "median": float(np.median(arr)),
        "n": int(len(arr)),
    }


def fmt(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


def paired_delta(candidate: pd.Series, baseline: pd.Series) -> dict[str, float]:
    delta = (candidate.astype(float) - baseline.astype(float))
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


def parse_canonical_summary(path: Path) -> dict[str, dict[str, float]]:
    """Parse the per-ticker summary table of the current canonical report."""
    out: dict[str, dict[str, float]] = {}
    if not path.exists():
        return out
    text = path.read_text(encoding="utf-8")
    match = re.search(r"## Resumen por ticker.*?\n(.*?)\n## ", text, flags=re.S)
    if not match:
        return out
    for line in match.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 16 or not re.fullmatch(r"[A-Z]+", cells[0]):
            continue
        try:
            out[cells[0]] = {
                "folds": float(cells[1]),
                "net_mean": float(cells[8]),
                "bh_mean": float(cells[11]),
            }
        except ValueError:
            continue
    return out


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def build_report(
    *,
    per_fold: pd.DataFrame,
    canonical_check: list[dict[str, Any]],
    notes: list[str],
    runtime_s: float,
    cost_per_side: float,
    n_estimators: int,
    max_folds: int | None,
    tickers_run: list[str],
    n_features: dict[str, int],
    n_rows: dict[str, int],
    canonical_ref_found: bool,
) -> str:
    lines: list[str] = []
    lines.append("# Threshold / regime decision-layer A/B on canonical WF folds")
    lines.append("")
    lines.append(
        "> **Real data**, one shared OOF probability pass per ticker on the canonical "
        "folds of `reports/walk_forward_canonical.md` (train=500, test=63, step=63, "
        "embargo=5, RF(100, `class_weight='balanced')` per fold, seed=42). "
        "Experiment only: no production code was changed."
    )
    lines.append("")
    lines.append("## Variants (pre-registered definitions)")
    lines.append("")
    lines.append(
        "Decision at close of day t from OOF probability p_t earns the t->t+1 return; "
        "each fold starts flat; each position change costs "
        f"{cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps) times the traded notional "
        "(`|Δposition|`, i.e. one full side for binary switches, half a side for a "
        "1.0 -> 0.5 exposure change); no fold-end liquidation cost. Net/fold = gross - cost."
    )
    lines.append("")
    lines.append("| variant | rule |")
    lines.append("|---|---|")
    lines.append("| `base` (baseline) | fixed band: enter p>=0.60, exit p<=0.40, else hold; daily |")
    lines.append(
        "| `thr` | entry threshold from {0.50, 0.525, ..., 0.75} maximizing NET on the "
        "expanding prior OOF folds (exit fixed 0.40), then applied to the test fold |"
    )
    lines.append(
        "| `reg` | band position x volatility-phase factor: low vol 1.0, mid 0.75, "
        "high 0.5; tercile cut points from the fold's TRAIN window only, 21d causal vol |"
    )
    lines.append(
        "| `combo` | `thr` selection re-run on the regime-scaled net of prior OOF folds, "
        "then regime scaling applied to the test fold |"
    )
    lines.append("")
    lines.append("## Threshold-selection protocol (no test leakage)")
    lines.append("")
    lines.append(
        f"- For test fold k, the selection window is the concatenation of the OOF predictions of folds "
        f"0..k-1 (each prior test block is 63 days, immediately preceding the current test block in time; "
        f"no current-test information is used). Selection needs >= {MIN_SELECTION_FOLDS} prior folds; "
        "before that the baseline 0.60 is used."
    )
    lines.append(
        f"- Objective: total NET return over the prior folds (each fold starts flat, {cost_per_side:.4f}/side). "
        f"- Constraint: >= {MIN_TRADES_PER_FOLD} trades per prior fold on average "
        "(max(1, ceil(0.5 x n_prior)) total). If no grid point qualifies, fall back to 0.60."
    )
    lines.append("- Tie-break: closest to 0.60, then smaller threshold (deterministic).")
    lines.append("")
    lines.append("## Reproduction check vs the current canonical WF report")
    lines.append("")
    if canonical_ref_found:
        lines.append(
            "Reference parsed from `reports/walk_forward_canonical.md` (refreshed on the frozen interim schema). "
            "The earlier holding/smoothing report predates that schema freeze, so its hardcoded reference "
            "constants are stale and are not used here."
        )
    else:
        lines.append("Reference table could not be parsed from the canonical report; diffs are not shown.")
    lines.append("")
    lines.append("| ticker | folds run | folds published | canonical net mean (this run) | published | diff | B&H mean (this run) | published |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for c in canonical_check:
        lines.append(
            f"| {c['ticker']} | {c['n']} | {fmt(c['pub_folds'], 0)} | {fmt(c['net_mean'])} | {fmt(c['pub_net'])} "
            f"| {fmt(c['net_diff'])} | {fmt(c['bh_mean'])} | {fmt(c['pub_bh'])} |"
        )
    max_diff = max((abs(c["net_diff"]) for c in canonical_check if np.isfinite(c["net_diff"])), default=float("nan"))
    fold_mismatch = [c["ticker"] for c in canonical_check if np.isfinite(c["pub_folds"]) and int(c["pub_folds"]) != c["n"]]
    lines.append("")
    if max_folds is None:
        lines.append(
            f"Max |diff| on canonical net mean across tickers: {fmt(max_diff)}. A near-zero max diff "
            "confirms this OOF pass uses the identical folds/model as the canonical report."
        )
    else:
        lines.append(
            f"Max |diff| on canonical net mean across tickers: {fmt(max_diff)} (partial run "
            f"with max_folds={max_folds}: published means cover all folds, so a nonzero diff is expected "
            "and is not a reproduction failure)."
        )
    if fold_mismatch:
        lines.append(f"Fold-count mismatch: {', '.join(fold_mismatch)} (report may be stale for those tickers).")
    lines.append("")
    lines.append("## Threshold stability over folds")
    lines.append("")
    lines.append(
        "Selected entry threshold per ticker over its test folds (`thr` variant; 0.600 means the "
        "baseline was used, either as fallback or by choice). `% edge` = share of folds at the grid "
        "boundary 0.50 or 0.75; `mean |Δτ|` = mean absolute change between consecutive folds."
    )
    lines.append("")
    lines.append("| ticker | folds | optimized folds | τ mean | τ std | τ min | τ max | τ last | % at 0.50 | % at 0.75 | % = 0.60 | mean \\|Δτ\\| |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for ticker in tickers_run:
        sub = per_fold[per_fold["ticker"] == ticker]
        taus = sub["tau_opt"].to_numpy(dtype=float)
        s = stats(taus)
        opt = int(sub["tau_opt_feasible"].sum())
        n = len(sub)
        at_lo = float(np.mean(np.isclose(taus, GRID[0])))
        at_hi = float(np.mean(np.isclose(taus, GRID[-1])))
        at_base = float(np.mean(np.isclose(taus, ENTER)))
        mean_abs_change = float(np.mean(np.abs(np.diff(taus)))) if len(taus) > 1 else float("nan")
        lines.append(
            f"| {ticker} | {n} | {opt} | {fmt(s['mean'], 3)} | {fmt(s['std'], 3)} | {fmt(s['min'], 3)} "
            f"| {fmt(s['max'], 3)} | {fmt(taus[-1], 3)} | {fmt(at_lo * 100, 1)}% | {fmt(at_hi * 100, 1)}% "
            f"| {fmt(at_base * 100, 1)}% | {fmt(mean_abs_change, 3)} |"
        )
    lines.append("")
    lines.append("Full per-fold series (fold:τ, 12 per line):")
    lines.append("")
    for ticker in tickers_run:
        sub = per_fold[per_fold["ticker"] == ticker]
        pairs = [f"{int(f)}:{t:.3f}" for f, t in zip(sub["fold"], sub["tau_opt"])]
        lines.append(f"**{ticker}**")
        lines.append("")
        lines.append("```")
        for i in range(0, len(pairs), 12):
            lines.append(" ".join(pairs[i : i + 12]))
        lines.append("```")
        lines.append("")
    lines.append("## Per-ticker results (net return per fold)")
    lines.append("")
    lines.append(
        "Each cell: mean / std / worst of per-fold net. Turnover = mean traded notional "
        "(`Σ|Δpos|`) per fold; trades = total number of position-change events; cash = mean "
        "fraction of decision days flat; exposure = mean position."
    )
    lines.append("")
    for ticker in tickers_run:
        sub = per_fold[per_fold["ticker"] == ticker]
        if sub.empty:
            continue
        lines.append(f"### {ticker} ({n_features.get(ticker, '?')} features, {n_rows.get(ticker, '?')} rows, {int(sub['fold'].nunique())} folds)")
        lines.append("")
        lines.append("| variant | net mean | net std | net worst | gross mean | cost mean | turnover/fold | trades total | cash frac | exposure | gap vs B&H |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        bh_mean = float(sub["buy_hold"].mean())
        for name, _ in VARIANTS:
            net = stats(sub[f"{name}_net"])
            lines.append(
                f"| {name} | {fmt(net['mean'])} | {fmt(net['std'])} | {fmt(net['min'])} "
                f"| {fmt(sub[f'{name}_gross'].mean())} | {fmt(sub[f'{name}_cost'].mean())} "
                f"| {fmt(sub[f'{name}_turnover'].mean(), 2)} | {int(sub[f'{name}_trades'].sum())} "
                f"| {fmt(sub[f'{name}_cash_frac'].mean(), 3)} | {fmt(sub[f'{name}_exposure'].mean(), 3)} "
                f"| {fmt(net['mean'] - bh_mean)} |"
            )
        lines.append("")
    lines.append("## Pooled comparison (all folds, equal weight per fold)")
    lines.append("")
    bh_s = stats(per_fold["buy_hold"])
    lines.append(f"Folds pooled: {bh_s['n']} | B&H mean/std/worst: {fmt(bh_s['mean'])} / {fmt(bh_s['std'])} / {fmt(bh_s['min'])}")
    lines.append("")
    lines.append(
        "| variant | net mean | net std | worst fold | gross mean | cost mean | turnover/fold | "
        "trades total | cash frac | exposure | gap vs B&H | paired Δ vs base (mean, t, win%) | "
        "tickers beating base | tickers beating B&H |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    verdict_lines: list[str] = []
    for name, _ in VARIANTS:
        net = stats(per_fold[f"{name}_net"])
        if name == "base":
            delta_txt = "— (baseline)"
            beats_base = "—"
        else:
            d = paired_delta(per_fold[f"{name}_net"], per_fold["base_net"])
            delta_txt = f"{fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, {fmt(d['win_rate'] * 100, 1)}%)"
            beats_base = sum(
                1 for t in tickers_run
                if float(per_fold.loc[per_fold["ticker"] == t, f"{name}_net"].mean())
                > float(per_fold.loc[per_fold["ticker"] == t, "base_net"].mean())
            )
            material = d["mean_delta"] >= 0.005 and d["t_stat"] >= 2.0 and beats_base >= 4
            verdict_lines.append(
                f"- `{name}` vs `base`: pooled Δmean {fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, "
                f"win {fmt(d['win_rate'] * 100, 1)}% of folds), beats base on {beats_base}/{len(tickers_run)} tickers -> "
                + ("MATERIALLY BETTER by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers)."
                   if material else
                   "not materially better by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers).")
            )
        beats_bh = sum(
            1 for t in tickers_run
            if float(per_fold.loc[per_fold["ticker"] == t, f"{name}_net"].mean())
            > float(per_fold.loc[per_fold["ticker"] == t, "buy_hold"].mean())
        )
        lines.append(
            f"| {name} | {fmt(net['mean'])} | {fmt(net['std'])} | {fmt(net['min'])} "
            f"| {fmt(per_fold[f'{name}_gross'].mean())} | {fmt(per_fold[f'{name}_cost'].mean())} "
            f"| {fmt(per_fold[f'{name}_turnover'].mean(), 2)} | {int(per_fold[f'{name}_trades'].sum())} "
            f"| {fmt(per_fold[f'{name}_cash_frac'].mean(), 3)} | {fmt(per_fold[f'{name}_exposure'].mean(), 3)} "
            f"| {fmt(net['mean'] - bh_s['mean'])} | {delta_txt} | {beats_base} | {beats_bh} |"
        )
    lines.append("")
    lines.append("Per-ticker paired Δ vs `base` (mean net delta per fold and its t):")
    lines.append("")
    header = "| variant | " + " | ".join(f"{t} Δ (t)" for t in tickers_run) + " |"
    lines.append(header)
    lines.append("|---|" + "---|" * len(tickers_run))
    for name, _ in VARIANTS:
        if name == "base":
            continue
        cells = []
        for t in tickers_run:
            sub = per_fold[per_fold["ticker"] == t]
            d = paired_delta(sub[f"{name}_net"], sub["base_net"])
            cells.append(f"{fmt(d['mean_delta'])} ({fmt(d['t_stat'], 1)})")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        "Pre-stated materiality bar (same as the holding experiment): pooled mean Δ vs `base` >= +0.005/fold, "
        f"paired t >= 2, and better mean net than `base` on >= 4/{len(tickers_run)} tickers."
    )
    lines.append("")
    for vl in verdict_lines:
        lines.append(vl)
    best_name, best_delta = "base", 0.0
    for name, _ in VARIANTS:
        if name == "base":
            continue
        d = paired_delta(per_fold[f"{name}_net"], per_fold["base_net"])
        if np.isfinite(d["mean_delta"]) and d["mean_delta"] > best_delta:
            best_name, best_delta = name, d["mean_delta"]
    lines.append("")
    lines.append("### Honest reading")
    lines.append("")
    if best_name == "base" or best_delta < 0.005:
        lines.append(
            f"- Nothing beats the fixed 0.60/0.40 band materially: the best variant is `{best_name}` with a pooled "
            f"Δ of {fmt(best_delta)}/fold vs the baseline. The baseline remains the best evidenced decision layer "
            "in this experiment."
        )
    else:
        lines.append(
            f"- The best variant by pooled Δ is `{best_name}` (+{fmt(best_delta)}/fold vs baseline); see the "
            "verdict lines above for whether it clears the full bar."
        )
        best_d = paired_delta(per_fold[f"{best_name}_net"], per_fold["base_net"])
        by_ticker = {
            t: float((per_fold.loc[per_fold["ticker"] == t, f"{best_name}_net"] - per_fold.loc[per_fold["ticker"] == t, "base_net"]).mean())
            for t in tickers_run
        }
        positive = sorted(((v, t) for t, v in by_ticker.items() if np.isfinite(v) and v > 0), reverse=True)
        total_pos = sum(v for v, _ in positive)
        top2 = sum(v for v, _ in positive[:2])
        n_sig = sum(
            1 for t in tickers_run
            if paired_delta(
                per_fold.loc[per_fold["ticker"] == t, f"{best_name}_net"],
                per_fold.loc[per_fold["ticker"] == t, "base_net"],
            )["t_stat"] >= 2
        )
        lines.append(
            f"- Fragility of that pass: median fold Δ {fmt(best_d['median_delta'])}, win rate "
            f"{fmt(best_d['win_rate'] * 100, 1)}% of folds, turnover/fold {fmt(per_fold['base_turnover'].mean(), 2)} -> "
            f"{fmt(per_fold[f'{best_name}_turnover'].mean(), 2)}. The two best tickers "
            f"({', '.join(t for _, t in positive[:2])}) contribute "
            f"{fmt(top2 / total_pos * 100, 1) if total_pos > 0 else '—'}% of the total positive Δ and "
            f"{n_sig}/{len(tickers_run)} tickers reach a paired t >= 2 on their own. A mean carried by a minority "
            "of folds is a much weaker result than the mean alone suggests."
        )
    taus_all = per_fold["tau_opt"].to_numpy(dtype=float)
    tau_std = float(np.std(taus_all, ddof=1))
    edge_share = float(np.mean(np.isclose(taus_all, GRID[0]) | np.isclose(taus_all, GRID[-1])))
    lines.append(
        f"- Threshold stability: across {len(taus_all)} folds the selected τ has mean {fmt(np.mean(taus_all), 3)}, "
        f"std {fmt(tau_std, 3)}, and {fmt(edge_share * 100, 1)}% at a grid boundary. "
        + ("The optimizer is unstable, which is itself evidence against trusting a per-fold threshold."
           if tau_std > 0.05 or edge_share > 0.3 else
           "The optimizer is comparatively stable across folds.")
    )
    reg_d = paired_delta(per_fold["reg_net"], per_fold["base_net"])
    lines.append(
        f"- Regime scaling: cash fraction {fmt(per_fold['base_cash_frac'].mean(), 3)} -> "
        f"{fmt(per_fold['reg_cash_frac'].mean(), 3)}, exposure {fmt(per_fold['base_exposure'].mean(), 3)} -> "
        f"{fmt(per_fold['reg_exposure'].mean(), 3)}, net std {fmt(stats(per_fold['base_net'])['std'])} -> "
        f"{fmt(stats(per_fold['reg_net'])['std'])}, worst fold {fmt(stats(per_fold['base_net'])['min'])} -> "
        f"{fmt(stats(per_fold['reg_net'])['min'])} (Δ {fmt(reg_d['mean_delta'])}, t={fmt(reg_d['t_stat'], 2)}). "
        + ("It damped the tails but gave up more mean than it saved: the factor shrank a positive-exposure "
           "stream instead of avoiding crashes."
           if reg_d["mean_delta"] < 0 and stats(per_fold["reg_net"])["std"] < stats(per_fold["base_net"])["std"] else
           "The volatility factor did not buy a better net/risk trade-off.")
    )
    bh_counts = {
        name: sum(
            1 for t in tickers_run
            if float(per_fold.loc[per_fold["ticker"] == t, f"{name}_net"].mean())
            > float(per_fold.loc[per_fold["ticker"] == t, "buy_hold"].mean())
        )
        for name, _ in VARIANTS
    }
    lines.append(
        f"- B&H context: pooled B&H is {fmt(bh_s['mean'])}/fold. "
        + (
            "No variant beats B&H on any ticker, so nothing here changes the 'no evidenced OOS edge over buy & hold' state."
            if all(c == 0 for c in bh_counts.values()) else
            "Tickers beating B&H: " + ", ".join(f"{k} {v}/{len(tickers_run)}" for k, v in bh_counts.items()) + "."
        )
    )
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    for n in notes:
        lines.append(f"- {n}")
    lines.append(
        f"- Runtime (single OOF pass, all decision layers analytic): {runtime_s:.1f}s. "
        f"n_estimators={n_estimators}, seed={SEED}, max_folds={max_folds}, cost/side={cost_per_side:.4f}."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/threshold_regime_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Threshold/regime decision-layer A/B on canonical WF OOF probabilities.")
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
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Threshold / regime decision-layer A/B on canonical WF folds\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing was fabricated).\n",
            encoding="utf-8",
        )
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
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Threshold / regime decision-layer A/B on canonical WF folds\n\n**NO FOLDS**: interim files present but no fold fitted.\n\n"
            + "\n".join(f"- {n}" for n in notes) + "\n",
            encoding="utf-8",
        )
        print(f"no folds; report written to {args.output}")
        return 0

    wide = pd.concat(all_rows, ignore_index=True).sort_values(["ticker", "fold"]).reset_index(drop=True)

    canonical_ref = parse_canonical_summary(CANONICAL_REPORT)
    canonical_check: list[dict[str, Any]] = []
    for ticker in sorted(frames):
        sub = wide[wide["ticker"] == ticker]
        if sub.empty:
            continue
        ref = canonical_ref.get(ticker, {})
        pub_net = float(ref.get("net_mean", float("nan")))
        pub_bh = float(ref.get("bh_mean", float("nan")))
        pub_folds = float(ref.get("folds", float("nan")))
        canonical_check.append({
            "ticker": ticker,
            "n": int(len(sub)),
            "net_mean": float(sub["canonical_net"].mean()),
            "pub_net": pub_net,
            "net_diff": float(sub["canonical_net"].mean()) - pub_net if np.isfinite(pub_net) else float("nan"),
            "bh_mean": float(sub["buy_hold"].mean()),
            "pub_bh": pub_bh,
            "pub_folds": pub_folds,
        })

    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        per_fold=wide,
        canonical_check=canonical_check,
        notes=notes,
        runtime_s=runtime_s,
        cost_per_side=args.cost_per_side,
        n_estimators=args.n_estimators,
        max_folds=args.max_folds,
        tickers_run=sorted(frames),
        n_features=n_features,
        n_rows=n_rows,
        canonical_ref_found=bool(canonical_ref),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    print(f"tickers={sorted(frames)} folds={len(wide)} runtime={runtime_s:.1f}s")
    for name, _ in VARIANTS:
        print(f"{name}: pooled net mean={float(wide[f'{name}_net'].mean()):.4f} (B&H {float(wide['buy_hold'].mean()):.4f})")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
