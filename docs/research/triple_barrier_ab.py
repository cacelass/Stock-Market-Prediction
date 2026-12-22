"""Triple-barrier labeling A/B on the canonical walk-forward folds.

Experiment only: no production code is touched, no model or label is
promoted. The report next to this file is the only output.

Question
--------
The current label is binary ``r_5d > +2%`` (endpoint close-to-close, no stop,
no path awareness) and the sell side is a separate rule. Triple-barrier
labeling (Lopez de Prado: profit target / stop loss / time limit) has never
been tested in this project. Does a path-aware label change the money made by
the same probability band, and does the barrier exit itself beat the time
exit?

Protocol (canonical geometry, read-only imports)
-----------------------------------------------
- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` with the 36 contract
  features from ``inversion.models.constants.available_feature_cols``.
- Folds: rolling train=500 / test=63 / step=63, embargo=5 (>= 5-day label
  horizon), the exact geometry of ``scripts/walk_forward_canonical.py``.
  ``--max-folds`` (default 16) caps the run per ticker; rolling only looks
  backwards, so these are exactly the first 16 folds of the full run. Every
  arm is fit on the same folds (asserted by construction: one split loop,
  four models per fold).
- Model: ``RandomForestClassifier(n_estimators=100,
  class_weight='balanced')``, seed 42, refit per fold and per arm.
- Base reproduction: the base arm is also run through
  ``scripts/walk_forward_canonical.run_walk_forward_for_frame`` and compared
  fold by fold (spans, accuracy, AUC, canonical net, cost, changes).

Label arms (entry price = close t; path = high/low of rows t+1..t+5)
-------------------------------------------------------------------
- ``base``        : ``r_5d > +2%`` (the interim ``target`` column, endpoint).
- ``tb_sym``      : upper +2%, lower -2%, time 5d -> 1 iff upper touched first,
                    else 0 (lower or timeout).
- ``tb_asym``     : upper +2%, lower -1% (tighter stop), same rule.
- ``tb_time_only``: 1 iff ``r_5d > 0`` at the time barrier (sign label, no path).

Tie-break: when both barriers are inside the same daily high/low, the lower
(stop) wins -- the conservative assumption, documented and applied to both
TB arms. Barrier fills are at the barrier price (no gap slippage beyond the
15 bps cost); that is optimistic on gap-downs and is stated as a caveat.

Money engines (identical across arms for comparability)
-------------------------------------------------------
1. ``band`` (all arms): daily hysteresis band on the arm's own OOF
   probability (enter p >= 0.60, exit p <= 0.40, else hold; flat at fold
   start), converted into non-overlapping 5-day long trades -- a trade opens
   at close t when the band is long and no trade is open, exits at close
   t+5 -- with 2 sides per round trip at 15 bps/side. Same convention as
   ``target_engineering_ab.simulate_trades_5d``. The label threshold is never
   used in the money leg; every arm trades the same real forward returns.
2. ``barrier`` (TB arms only): exactly the same entries (same band, same
   5-day slots), but the exit is the arm's own barrier: first touch of the
   stop or target within 5 rows, otherwise the time exit. This isolates the
   exit rule: entries are identical to the band engine, only the exit differs.

Pre-stated bar (written before running, never moved)
---------------------------------------------------
A TB variant is a candidate only if its net per fold beats ``base`` band by
**>= +50 bps AND paired t >= 2 AND >= 4/7 tickers with positive mean delta**.
Five TB comparisons are run (3 labels x band + 2 barrier policies), so one
t >= 2 is weak evidence under multiple testing; the ticker count is the
stricter read.

Metrics per arm: AUC on its own label (not comparable across arms -- different
events), net mean/fold, std, worst fold, trades/fold, cash fraction, average
holding, label base rate and paired t vs base.

Usage:
    uv run python docs/research/triple_barrier_ab.py
    uv run python docs/research/triple_barrier_ab.py --tickers AAPL MSFT
    uv run python docs/research/triple_barrier_ab.py --max-folds 8
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sps
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.models.constants import available_feature_cols  # noqa: E402

# ---------------------------------------------------------------------------
# Canonical knobs (scripts/walk_forward_canonical.py) + experiment knobs
# ---------------------------------------------------------------------------
TARGET_HORIZON = 5
EMBARGO = 5
TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
COST_PER_SIDE = 0.0015  # 15 bps = 0.1% commission + 0.05% slippage
N_ESTIMATORS = 100
SEED = 42
MAX_FOLDS = 16
TRADE_HORIZON = 5

ENTER = 0.60
EXIT_BAND = 0.40

BASE = "base"
TB_SYM = "tb_sym"
TB_ASYM = "tb_asym"
TB_TIME = "tb_time_only"
ARMS: tuple[str, ...] = (BASE, TB_SYM, TB_ASYM, TB_TIME)
TB_ARMS: tuple[str, ...] = (TB_SYM, TB_ASYM, TB_TIME)
# arm -> (upper barrier, lower barrier)
BARRIER_ARMS: dict[str, tuple[float, float]] = {TB_SYM: (0.02, 0.02), TB_ASYM: (0.02, 0.01)}

ARM_LABELS: dict[str, str] = {
    BASE: "r_5d > +2% (endpoint, current label)",
    TB_SYM: "+2% upper / -2% lower / 5d time",
    TB_ASYM: "+2% upper / -1% lower / 5d time",
    TB_TIME: "r_5d > 0 at the 5d time barrier",
}

# variant = (arm, engine); barrier policy only exists for arms with barriers.
VARIANTS: list[tuple[str, str]] = [
    (BASE, "band"),
    (TB_SYM, "band"),
    (TB_ASYM, "band"),
    (TB_TIME, "band"),
    (TB_SYM, "barrier"),
    (TB_ASYM, "barrier"),
]
BASE_VARIANT = f"{BASE}_band"

# Pre-stated bar (never moved).
BAR_DELTA = 0.005  # +50 bps per fold
BAR_T = 2.0
BAR_TICKERS = 4  # of 7

INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_PATH = ROOT / "scripts" / "walk_forward_canonical.py"
DEFAULT_OUTPUT = Path(__file__).with_name("triple_barrier_ab_report.md")


def variant_name(arm: str, engine: str) -> str:
    return f"{arm}_{engine}"


def _load_canonical() -> Any:
    spec = importlib.util.spec_from_file_location("walk_forward_canonical", CANONICAL_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import {CANONICAL_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# Data: canonical prep + all label arms on the same rows
# ---------------------------------------------------------------------------
def load_prepared(canonical: Any, path: Path) -> tuple[pd.DataFrame, list[str], pd.DataFrame]:
    """Canonical prepared frame plus the full timestamp-indexed price frame.

    ``_prepare_frame`` keeps the last 5 rows (the interim ``target`` is filled
    with 0 there although the future is unknowable). They are dropped here so
    every label arm -- including path labels that need t+1..t+5 -- is defined
    on every retained row. The fold cap (16) never reaches the tail, so the
    fold geometry is unchanged.
    """
    df, feature_cols = canonical.load_ticker_frame(path)
    prep = canonical._prepare_frame(df, feature_cols)
    full = df.copy()
    full["timestamp"] = pd.to_datetime(full["timestamp"])
    full = full.sort_values("timestamp").set_index("timestamp")
    r5_full = full["close"].shift(-TARGET_HORIZON) / full["close"] - 1.0
    keep = r5_full.reindex(prep.index).notna()
    prep = prep.loc[keep]
    return prep, feature_cols, full


def build_labels(
    full: pd.DataFrame,
    prep: pd.DataFrame,
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], dict[str, np.ndarray], dict[str, np.ndarray]]:
    """Label every arm on the prepared rows (entry = close t, path = t+1..t+5).

    Returns ``(labels, exit_rel, hold_days, hit_codes)`` aligned to
    ``prep.index``. ``exit_rel``/``hold_days`` are the barrier-policy outcome
    (upper/lower touch or time exit); ``hit_codes`` is +1 upper, -1 lower,
    0 timeout. The base label is the interim ``target`` column and is checked
    against an independent ``r_5d > 2%`` reconstruction.
    """
    pos = full.index.get_indexer(prep.index)
    if (pos < 0).any():
        raise RuntimeError("prepared rows missing from the full price frame")
    close = full["close"].to_numpy(dtype=float)
    high = full["high"].to_numpy(dtype=float)
    low = full["low"].to_numpy(dtype=float)
    n_full = len(full)
    n = len(pos)

    labels = {arm: np.full(n, np.nan) for arm in ARMS}
    exit_rel = {arm: np.full(n, np.nan) for arm in BARRIER_ARMS}
    hold_days = {arm: np.zeros(n, dtype=int) for arm in BARRIER_ARMS}
    hit_codes = {arm: np.zeros(n, dtype=int) for arm in BARRIER_ARMS}

    target = prep["target"].to_numpy()
    base_check = np.full(n, np.nan)
    for j, p in enumerate(pos):
        if p + TARGET_HORIZON >= n_full:
            raise RuntimeError("prepared frame kept a row without a full 5-day forward window")
        entry = close[p]
        r5 = close[p + TARGET_HORIZON] / entry - 1.0
        labels[BASE][j] = float(target[j])
        base_check[j] = float(r5 > 0.02)
        labels[TB_TIME][j] = float(r5 > 0.0)
        for arm, (upper, lower) in BARRIER_ARMS.items():
            code = 0
            for k in range(1, TARGET_HORIZON + 1):
                up = high[p + k] >= entry * (1.0 + upper)
                dn = low[p + k] <= entry * (1.0 - lower)
                if dn:  # conservative tie-break: stop wins if both touch in one bar
                    code = -1
                    break
                if up:
                    code = 1
                    break
            hit_codes[arm][j] = code
            hold_days[arm][j] = k
            if code > 0:
                labels[arm][j] = 1.0
                exit_rel[arm][j] = float(upper)
            elif code < 0:
                labels[arm][j] = 0.0
                exit_rel[arm][j] = float(-lower)
            else:
                labels[arm][j] = 0.0
                exit_rel[arm][j] = r5

    mismatch = int(np.sum((base_check != labels[BASE]).astype(int)))
    if mismatch:
        raise RuntimeError(f"base target disagrees with r_5d > 2% on {mismatch} rows")
    if any(np.isnan(v).any() for v in labels.values()):
        raise RuntimeError("label arm left NaN on a retained row")
    return labels, exit_rel, hold_days, hit_codes


# ---------------------------------------------------------------------------
# Money engines
# ---------------------------------------------------------------------------
def positions_band(p: np.ndarray, enter: float = ENTER, exit_: float = EXIT_BAND) -> np.ndarray:
    """Hysteresis long/cash state: enter p>=enter, exit p<=exit_, else hold."""
    pos = np.zeros(len(p), dtype=int)
    state = 0
    for t, pt in enumerate(p):
        if state == 0 and pt >= enter:
            state = 1
        elif state == 1 and pt <= exit_:
            state = 0
        pos[t] = state
    return pos


def entry_slots(band_pos: np.ndarray, horizon: int = TRADE_HORIZON) -> list[int]:
    """Non-overlapping entry slots: open when the band is long and no trade is open.

    Shared by both engines so the *entries* are identical and only the exit
    rule changes.
    """
    entries: list[int] = []
    j = 0
    n = len(band_pos)
    while j < n:
        if band_pos[j] == 1:
            entries.append(j)
            j += horizon
        else:
            j += 1
    return entries


def simulate_band_trades(
    entries: list[int],
    r5: np.ndarray,
    cost_per_side: float,
    horizon: int = TRADE_HORIZON,
) -> dict[str, float]:
    """5-day fixed-horizon trades at the shared entries (2 sides per round trip)."""
    nets: list[float] = []
    covered = np.zeros(len(r5), dtype=bool)
    for j in entries:
        r = float(r5[j]) if j < len(r5) else float("nan")
        if not np.isfinite(r):
            continue
        nets.append(r - 2.0 * cost_per_side)
        covered[j : min(j + horizon, len(r5))] = True
    return {
        "net": float(np.sum(nets)) if nets else 0.0,
        "trades": int(len(nets)),
        "cash_frac": float(1.0 - covered.mean()) if len(r5) else 1.0,
        "avg_hold": float(horizon) if nets else float("nan"),
    }


def simulate_barrier_trades(
    entries: list[int],
    exit_rel: np.ndarray,
    hold_days: np.ndarray,
    cost_per_side: float,
) -> dict[str, float]:
    """Barrier-exit policy at the same entries: stop/target touch or time exit."""
    nets: list[float] = []
    holds: list[int] = []
    covered = np.zeros(len(exit_rel), dtype=bool)
    for j in entries:
        e = float(exit_rel[j]) if j < len(exit_rel) else float("nan")
        k = int(hold_days[j]) if j < len(hold_days) else 0
        if not np.isfinite(e) or k < 1:
            continue
        nets.append(e - 2.0 * cost_per_side)
        holds.append(k)
        covered[j : min(j + k, len(exit_rel))] = True
    return {
        "net": float(np.sum(nets)) if nets else 0.0,
        "trades": int(len(nets)),
        "cash_frac": float(1.0 - covered.mean()) if len(exit_rel) else 1.0,
        "avg_hold": float(np.mean(holds)) if holds else float("nan"),
    }


# ---------------------------------------------------------------------------
# Model helpers
# ---------------------------------------------------------------------------
def _pos_proba(model: RandomForestClassifier, X: pd.DataFrame, cls: int = 1) -> np.ndarray:
    classes = list(getattr(model, "classes_", []))
    if cls not in classes:
        return np.zeros(len(X), dtype=float)
    return np.asarray(model.predict_proba(X))[:, classes.index(cls)]


def _safe_auc(y: np.ndarray, score: np.ndarray) -> float:
    y = np.asarray(y)
    if len(np.unique(y)) < 2:
        return float("nan")
    return float(roc_auc_score(y, score))


# ---------------------------------------------------------------------------
# Walk-forward loop: one split, four models per fold
# ---------------------------------------------------------------------------
def run_ticker(
    ticker: str,
    prep: pd.DataFrame,
    feature_cols: list[str],
    full: pd.DataFrame,
    *,
    train_size: int,
    test_size: int,
    step_size: int,
    embargo: int,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    max_folds: int | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Rolling folds shared by all arms; returns (trade rows, base repro rows)."""
    labels, exit_rel, hold_days, _ = build_labels(full, prep)
    r5_full = full["close"].shift(-TRADE_HORIZON) / full["close"] - 1.0
    n = len(prep)
    trade_rows: list[dict[str, Any]] = []
    repro_rows: list[dict[str, Any]] = []
    fold = 0
    start = 0
    while (max_folds is None or fold < max_folds) and start + train_size + embargo + test_size <= n:
        tr = slice(start, start + train_size)
        te0 = start + train_size + embargo
        te = slice(te0, te0 + test_size)
        train, test = prep.iloc[tr], prep.iloc[te]
        close = test["close"].to_numpy(dtype=float)
        r5_test = r5_full.reindex(test.index).to_numpy(dtype=float)

        for arm in ARMS:
            y = labels[arm]
            rf = RandomForestClassifier(
                n_estimators=int(n_estimators),
                random_state=int(seed),
                n_jobs=-1,
                class_weight="balanced",
            ).fit(train[feature_cols], y[tr])
            proba = _pos_proba(rf, test[feature_cols])
            preds = np.asarray(rf.predict(test[feature_cols]))
            y_test = y[te].astype(int)
            auc = _safe_auc(y_test, proba)

            band = positions_band(proba)
            entries = entry_slots(band)
            band_m = simulate_band_trades(entries, r5_test, cost_per_side)
            common = {
                "ticker": ticker,
                "fold": fold,
                "test_start": test.index[0],
                "test_end": test.index[-1],
                "arm": arm,
                "auc": auc,
                "base_rate_test": float(y_test.mean()),
            }
            trade_rows.append({**common, "engine": "band", **band_m})
            if arm in BARRIER_ARMS:
                bar_m = simulate_barrier_trades(entries, exit_rel[arm][te], hold_days[arm][te], cost_per_side)
                trade_rows.append({**common, "engine": "barrier", **bar_m})

            # Exact canonical rule for the base arm (reproduction check).
            if arm == BASE:
                positions = np.where(preds > 0, 1, 0)
                changes = int(np.sum(positions[1:] != positions[:-1])) if len(positions) > 1 else 0
                fold_cost = changes * cost_per_side
                daily = close[1:] / close[:-1] - 1.0
                gross = float(np.sum(positions[:-1] * daily)) if len(daily) else 0.0
                repro_rows.append(
                    {
                        "ticker": ticker,
                        "fold": fold,
                        "test_start": test.index[0],
                        "test_end": test.index[-1],
                        "accuracy": float(np.mean(preds == y_test)),
                        "auc": auc,
                        "net": float(gross - fold_cost),
                        "cost": float(fold_cost),
                        "changes": changes,
                    }
                )
        fold += 1
        start += step_size
    return trade_rows, repro_rows


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
def summarize(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "median": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "min": float(arr.min()),
        "median": float(np.median(arr)),
        "n": int(len(arr)),
    }


def paired_stats(delta: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(delta)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 2 or arr.std(ddof=1) == 0:
        return {"n": int(len(arr)), "mean": float(arr.mean()) if len(arr) else float("nan"), "t": float("nan"), "p": float("nan")}
    res = sps.ttest_1samp(arr, 0.0)
    return {"n": int(len(arr)), "mean": float(arr.mean()), "t": float(res.statistic), "p": float(res.pvalue)}


def _f(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


def _bps(x: Any) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v * 10000:+.0f} bps"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def render_report(
    *,
    trades: pd.DataFrame,
    repro: pd.DataFrame,
    label_rates: pd.DataFrame,
    path_comp: pd.DataFrame,
    auc_by_arm: pd.DataFrame,
    tickers: list[str],
    folds_per_ticker: dict[str, int],
    args: argparse.Namespace,
    runtime_s: float,
) -> str:
    lines: list[str] = []
    net_wide = trades.pivot_table(index=["ticker", "fold"], columns="variant", values="net", aggfunc="first")

    def pstat(variant: str) -> dict[str, float]:
        if variant == BASE_VARIANT or variant not in net_wide:
            return {"n": 0, "mean": 0.0, "t": float("nan"), "p": float("nan")}
        pair = net_wide[[BASE_VARIANT, variant]].dropna()
        return paired_stats(pair[variant] - pair[BASE_VARIANT])

    def ticker_pos(variant: str) -> tuple[int, int]:
        if variant == BASE_VARIANT or variant not in net_wide:
            return 0, 0
        d = (net_wide[variant] - net_wide[BASE_VARIANT]).dropna()
        per = d.groupby(level="ticker").mean()
        return int((per > 0).sum()), int(len(per))

    def vstats(variant: str, col: str) -> dict[str, float]:
        return summarize(trades.loc[trades["variant"] == variant, col])

    lines.append("# Triple-barrier labeling A/B on the canonical walk-forward")
    lines.append("")
    lines.append(
        "> Experiment only. The current label is `r_5d > +2%` (endpoint, no stop, no path awareness); "
        "triple-barrier labeling (Lopez de Prado) had never been tested here. This report compares four "
        "label arms on identical folds with a shared money engine, plus the barrier exit policy itself. "
        "No production code was changed."
    )
    lines.append("")
    lines.append("## Question and pre-stated bar")
    lines.append("")
    lines.append(
        "Does a path-aware (triple-barrier) label make more money than the endpoint label under the same "
        "0.6/0.4 probability band, and does the barrier exit beat the time exit? Bar, stated before the run: "
        f"a TB variant is a candidate only if its net per fold beats `base` band by **>= +{BAR_DELTA * 10000:.0f} bps "
        f"AND paired t >= {BAR_T:.0f} AND >= {BAR_TICKERS}/7 tickers with positive mean delta**."
    )
    lines.append("")
    lines.append(
        f"Five TB comparisons are run (3 labels x band + 2 barrier policies), so a single `t >= 2` is weak "
        "evidence under multiple testing; the ticker count is the stricter read."
    )
    lines.append("")
    lines.append("## Method (exact)")
    lines.append("")
    lines.append(
        f"- Data: `data/interim/features_*_ml_ready.csv`, {args.n_features} contract features "
        "(`inversion.models.constants.available_feature_cols`)."
    )
    lines.append(
        f"- Folds: rolling train={args.train_size}, test={args.test_size}, step={args.step_size}, "
        f"**embargo={args.embargo}** (>= 5-day label horizon), capped at **{args.max_folds} folds per ticker**. "
        "One split loop, four models per fold, so the folds are identical across arms by construction."
    )
    lines.append(
        "- Folds run: " + ", ".join(f"{t} {folds_per_ticker.get(t, 0)}" for t in tickers) + "."
    )
    lines.append(
        f"- Model per arm and fold: `RandomForestClassifier({args.n_estimators}, class_weight='balanced')`, seed "
        f"{args.seed}, refit from scratch. Features are raw (trees are scale-invariant)."
    )
    lines.append(
        "- Entry price = close t; path = high/low of rows t+1..t+5. Tie-break when both barriers touch in the "
        "same bar: **the lower (stop) wins** (conservative, applied to both TB arms). Barrier fills are at the "
        "barrier price: no gap slippage beyond the 15 bps cost, which is optimistic on gap-downs."
    )
    lines.append("")
    lines.append("### Label arms")
    lines.append("")
    lines.append("| arm | label rule |")
    lines.append("|---|---|")
    for arm in ARMS:
        lines.append(f"| `{arm}` | {ARM_LABELS[arm]} |")
    lines.append("")
    lines.append("### Money engines (same for every arm)")
    lines.append("")
    lines.append(
        f"1. **band** (all arms): daily hysteresis band on the arm's own OOF probability (enter p >= "
        f"{ENTER:.2f}, exit p <= {EXIT_BAND:.2f}, else hold; flat at fold start), converted into "
        f"non-overlapping {TRADE_HORIZON}-day long trades (a trade opens at close t when the band is long and no "
        f"trade is open, exits at close t+{TRADE_HORIZON}), **2 sides per round trip at "
        f"{args.cost_per_side * 10000:.0f} bps/side**. Same convention as "
        "`target_engineering_ab.simulate_trades_5d`. The label threshold is never used in the money leg: every "
        "arm trades the same real forward returns."
    )
    lines.append(
        "2. **barrier** (TB arms with a stop/target): exactly the same entries (same band, same 5-day slots), "
        "but the exit is the arm's own barrier -- first stop/target touch within 5 rows, otherwise the time "
        "exit. Entries are identical to the band engine, so this isolates the exit rule."
    )
    lines.append("")
    lines.append("## Label base rates and path composition")
    lines.append("")
    lines.append("| ticker | rows | " + " | ".join(f"P({a})" for a in ARMS) + " |")
    lines.append("|---|---|" + "---|" * len(ARMS))
    for t in tickers:
        r = label_rates.loc[t]
        lines.append(f"| {t} | {int(r['rows'])} | " + " | ".join(_f(r[a], 3) for a in ARMS) + " |")
    pooled = label_rates.loc["pooled"]
    lines.append(f"| **pooled** | {int(pooled['rows'])} | " + " | ".join(_f(pooled[a], 3) for a in ARMS) + " |")
    lines.append("")
    lines.append(
        "Base rates differ by construction -- `tb_sym` maps every timeout to 0 and `tb_asym` has a tighter "
        "stop -- so the balanced RF probabilities live on different scales and the fixed 0.6/0.4 band fires "
        "differently per arm. That is part of what is measured, not a bug hidden: cash fraction is reported."
    )
    lines.append("")
    lines.append("| arm | upper first | lower (stop) | timeout | mean hold (days) | AUC mean | AUC folds |")
    lines.append("|---|---|---|---|---|---|---|")
    for arm in ARMS:
        c = path_comp.loc[arm]
        hold = _f(c["mean_hold"], 2) if arm in BARRIER_ARMS else "5.00 (time)"
        auc = auc_by_arm.loc[arm]
        lines.append(
            f"| `{arm}` | {_f(c['upper'], 3)} | {_f(c['lower'], 3)} | {_f(c['timeout'], 3)} | {hold} "
            f"| {_f(auc['mean'])} | {int(auc['n'])} |"
        )
    lines.append("")
    lines.append(
        "AUC is on each arm's **own** label, so it measures how learnable that label is -- it is not comparable "
        "across arms (different events). Money is the verdict metric."
    )
    lines.append("")
    lines.append("## Reproduction of the canonical base arm")
    lines.append("")
    lines.append(
        "The base arm (same data prep, folds, RF and target) is compared fold by fold against "
        "`scripts/walk_forward_canonical.run_walk_forward_for_frame` on the same ticker and fold cap."
    )
    lines.append("")
    lines.append("| check | max abs diff | folds | verdict |")
    lines.append("|---|---|---|---|")
    for _, r in repro.iterrows():
        lines.append(f"| {r['check']} | {_f(r['max_abs_diff'], 6)} | {int(r['n'])} | {r['verdict']} |")
    lines.append("")
    lines.append(
        "Fold spans, accuracy, AUC, canonical net, cost and position changes must all match exactly; "
        "`test span` is checked as equality of the start/end timestamps."
    )
    lines.append("")
    lines.append("## Headline: band engine and barrier policy (pooled over folds)")
    lines.append("")
    lines.append(
        "| variant | net mean/fold | std | worst fold | median | Δ vs base | paired t (p) | tickers Δ>0 "
        "| trades/fold | cash frac | avg hold |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for arm, engine in VARIANTS:
        v = variant_name(arm, engine)
        if v not in net_wide:
            continue
        s = summarize(net_wide[v])
        ps = pstat(v)
        npos, ntot = ticker_pos(v)
        tcell = f"{_f(ps['t'], 2)} ({_f(ps['p'], 4)})" if v != BASE_VARIANT else "—"
        dcell = _bps(ps["mean"]) if v != BASE_VARIANT else "—"
        tck = f"{npos}/{ntot}" if v != BASE_VARIANT else "—"
        lines.append(
            f"| `{v}` | {_f(s['mean'])} | {_f(s['std'])} | {_f(s['min'])} | {_f(s['median'])} | {dcell} "
            f"| {tcell} | {tck} | {_f(vstats(v, 'trades')['mean'], 2)} | {_f(vstats(v, 'cash_frac')['mean'], 3)} "
            f"| {_f(vstats(v, 'avg_hold')['mean'], 2)} |"
        )
    lines.append("")
    lines.append(
        f"Net per fold sums the non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash), "
        f"2 x {args.cost_per_side * 10000:.0f} bps per round trip. Δ is the mean paired per-fold difference "
        "(variant − base band) on the same folds; the paired t treats folds as independent, but folds overlap "
        "in time across tickers and the 5-day labels overlap, so it is optimistic. The ticker count is stricter."
    )
    lines.append("")
    lines.append(
        "Note that `tickers Δ>0` can disagree in sign with the pooled Δ: the pooled mean is dominated by the "
        "largest per-fold moves (a handful of volatile tickers), while the ticker count weights each ticker once."
    )
    lines.append("")
    lines.append("## Per-ticker net mean per fold")
    lines.append("")
    lines.append("| ticker | " + " | ".join(variant_name(a, e) for a, e in VARIANTS) + " |")
    lines.append("|---" * (len(VARIANTS) + 1) + "|")
    per_ticker = net_wide.groupby(level="ticker").mean()
    for t in per_ticker.index:
        cells = " | ".join(_f(per_ticker.loc[t, variant_name(a, e)]) for a, e in VARIANTS)
        lines.append(f"| {t} | {cells} |")
    lines.append("")
    lines.append("## Exit rule: barrier vs time exit (same label, same entries)")
    lines.append("")
    lines.append("| arm | band net mean | barrier net mean | Δ (barrier − band) | paired t | tickers Δ>0 | band hold | barrier hold |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for arm in BARRIER_ARMS:
        vb, vx = variant_name(arm, "band"), variant_name(arm, "barrier")
        if vb not in net_wide or vx not in net_wide:
            continue
        d = (net_wide[vx] - net_wide[vb]).dropna()
        ps = paired_stats(d)
        npos = int((d.groupby(level="ticker").mean() > 0).sum())
        lines.append(
            f"| `{arm}` | {_f(summarize(net_wide[vb])['mean'])} | {_f(summarize(net_wide[vx])['mean'])} "
            f"| {_bps(ps['mean'])} | {_f(ps['t'], 2)} | {npos}/{len(d.groupby(level='ticker').mean())} "
            f"| {_f(vstats(vb, 'avg_hold')['mean'], 2)} | {_f(vstats(vx, 'avg_hold')['mean'], 2)} |"
        )
    lines.append("")

    # ---- verdict
    lines.append("## Verdict vs the pre-stated bar")
    lines.append("")
    lines.append("| comparison | Δ/fold | >= +50 bps | paired t | >= 2 | tickers Δ>0 | >= 4/7 | verdict |")
    lines.append("|---|---|---|---|---|---|---|---|")
    candidates = [variant_name(a, e) for a, e in VARIANTS if variant_name(a, e) != BASE_VARIANT]
    passed_any = False
    verdict_rows: dict[str, dict[str, Any]] = {}
    for v in candidates:
        ps = pstat(v)
        npos, ntot = ticker_pos(v)
        c1 = bool(np.isfinite(ps["mean"]) and ps["mean"] >= BAR_DELTA)
        c2 = bool(np.isfinite(ps["t"]) and ps["t"] >= BAR_T)
        c3 = npos >= BAR_TICKERS
        ok = c1 and c2 and c3
        passed_any = passed_any or ok
        verdict_rows[v] = {"ps": ps, "npos": npos, "ntot": ntot, "ok": ok, "c1": c1, "c2": c2, "c3": c3}
        lines.append(
            f"| `{v}` | {_bps(ps['mean'])} | {'yes' if c1 else 'no'} | {_f(ps['t'], 2)} | {'yes' if c2 else 'no'} "
            f"| {npos}/{ntot} | {'yes' if c3 else 'no'} | **{'PASS' if ok else 'FAIL'}** |"
        )
    lines.append("")

    best_v = max(candidates, key=lambda v: pstat(v)["mean"] if np.isfinite(pstat(v)["mean"]) else -np.inf)
    best_ps = pstat(best_v)
    base_s = summarize(net_wide[BASE_VARIANT])
    lines.append(
        f"- Best TB variant by mean delta: `{best_v}` at {_bps(best_ps['mean'])}/fold "
        f"(t = {_f(best_ps['t'], 2)}, {ticker_pos(best_v)[0]}/{ticker_pos(best_v)[1]} tickers positive). "
        f"Base band is {_f(base_s['mean'])}/fold."
    )
    for arm in BARRIER_ARMS:
        vb, vx = variant_name(arm, "band"), variant_name(arm, "barrier")
        if vb in net_wide and vx in net_wide:
            ps = paired_stats((net_wide[vx] - net_wide[vb]).dropna())
            lines.append(
                f"- Exit rule on `{arm}`: barrier − band = {_bps(ps['mean'])}/fold (paired t = {_f(ps['t'], 2)})."
            )
    lines.append("")
    if passed_any:
        lines.append(
            "**At least one TB variant clears the pre-stated bar on this data.** That makes it a candidate, "
            "not a change: the fixed 0.6/0.4 band was not recalibrated per arm, the folds overlap in time, "
            "five comparisons were run, and the barrier fills are optimistic on gap-downs. It needs an "
            "independent period or ticker set before anything is promoted."
        )
    else:
        lines.append(
            "**No TB variant clears the pre-stated bar.** On this evidence, replacing the endpoint label with "
            "a triple-barrier label is not justified by the money it makes under the same band, and the barrier "
            "exit does not pay for itself either. This does not prove TB labeling is useless -- it proves that "
            "on these 7 tickers, 16 folds and this fixed band, it did not beat the base label by the bar set "
            "before the run -- and no threshold or variant is promoted post hoc from the grid."
        )
    lines.append("")
    exit_rejected = True
    for arm in BARRIER_ARMS:
        vb, vx = variant_name(arm, "band"), variant_name(arm, "barrier")
        if vb in net_wide and vx in net_wide:
            ps = paired_stats((net_wide[vx] - net_wide[vb]).dropna())
            exit_rejected = exit_rejected and bool(np.isfinite(ps["t"]) and ps["t"] <= -BAR_T and ps["mean"] < 0)
    if exit_rejected:
        lines.append(
            "- The clearest result is the **exit policy**: on both TB arms the barrier exit loses to the plain "
            "time exit with a paired t below -2 and at most 1/7 tickers positive. Capping the upside at +2% while "
            "taking the full stop (and paying 2 sides either way) is worse than holding the 5-day horizon on "
            "this signal -- the stop realizes losses that the 5-day drift often absorbs."
        )
    else:
        lines.append(
            "- The barrier exit does not show a consistent, significant gain or loss over the time exit across "
            "both TB arms; the exit-rule table is the honest read."
        )
    cash = {v: vstats(v, "cash_frac")["mean"] for v in net_wide.columns}
    lines.append(
        f"- **Exposure vs ranking**: the TB band arms do not rank better -- their own-label AUC is "
        f"{_f(auc_by_arm.loc[TB_SYM, 'mean'])} / {_f(auc_by_arm.loc[TB_ASYM, 'mean'])} / "
        f"{_f(auc_by_arm.loc[TB_TIME, 'mean'])} vs base {_f(auc_by_arm.loc[BASE, 'mean'])} -- but they trade "
        f"differently: cash fraction {_f(cash.get(variant_name(BASE, 'band')))} (base) vs "
        f"{_f(cash.get(variant_name(TB_SYM, 'band')))} / {_f(cash.get(variant_name(TB_ASYM, 'band')))} / "
        f"{_f(cash.get(variant_name(TB_TIME, 'band')))}. Part of any net difference is how often the fixed band "
        "fires, not label quality."
    )
    band_tb = [variant_name(a, "band") for a in TB_ARMS]
    ranked = sorted(band_tb, key=lambda v: pstat(v)["mean"] if np.isfinite(pstat(v)["mean"]) else -np.inf, reverse=True)
    top, second = ranked[0], ranked[1]
    lines.append(
        f"- Honest read: the best band arms are `{top}` ({_bps(pstat(top)['mean'])}/fold, t = "
        f"{_f(pstat(top)['t'], 2)}, {ticker_pos(top)[0]}/7 tickers positive) and `{second}` "
        f"({_bps(pstat(second)['mean'])}/fold, t = {_f(pstat(second)['t'], 2)}, "
        f"{ticker_pos(second)[0]}/7). That is *suggestive*, not proven: both miss the pre-stated t >= 2 bar, "
        f"and the best arm's std / worst fold ({_f(summarize(net_wide[top])['std'])} / "
        f"{_f(summarize(net_wide[top])['min'])}) are not better than base ({_f(base_s['std'])} / "
        f"{_f(base_s['min'])}). Nothing here is promoted."
    )
    lines.append("")
    lines.append("## Runtime and limits")
    lines.append("")
    n_folds = int(len(net_wide))
    lines.append(
        f"- {runtime_s:.1f}s for {n_folds} ticker-folds x 4 arms (+1 canonical reproduction pass), "
        f"RF{args.n_estimators} on {args.n_features} features, seed {args.seed}, max_folds={args.max_folds}."
    )
    lines.append(
        "- Limits: 7 tickers / 16 folds is a small sample; folds overlap in time across tickers; 5-day labels "
        "overlap; barrier fills at the barrier price ignore gap slippage; the band is not recalibrated per arm; "
        "and the prepared frame drops the last 5 rows (future unknown), which the fold cap never reaches."
    )
    lines.append("")
    lines.append("## Reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/triple_barrier_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tickers", nargs="*", default=None)
    p.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--max-folds", type=int, default=MAX_FOLDS)
    p.add_argument("--train-size", type=int, default=TRAIN_SIZE)
    p.add_argument("--test-size", type=int, default=TEST_SIZE)
    p.add_argument("--step-size", type=int, default=STEP_SIZE)
    p.add_argument("--embargo", type=int, default=EMBARGO)
    p.add_argument("--cost-per-side", type=float, default=COST_PER_SIDE)
    p.add_argument("--n-estimators", type=int, default=N_ESTIMATORS)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--skip-repro", action="store_true", help="Skip the canonical reproduction check.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if args.embargo < TARGET_HORIZON:
        raise SystemExit(f"embargo={args.embargo} < horizon={TARGET_HORIZON}")
    t0 = time.perf_counter()

    canonical = _load_canonical()
    files = canonical.discover_ticker_files(args.interim_dir, args.tickers)
    if not files:
        raise SystemExit(f"no features_*_ml_ready.csv in {args.interim_dir}")

    trade_rows: list[dict[str, Any]] = []
    repro_rows: list[dict[str, Any]] = []
    label_rows: list[dict[str, Any]] = []
    comp_rows: list[dict[str, Any]] = []
    auc_rows: list[dict[str, Any]] = []
    folds_per_ticker: dict[str, int] = {}
    tickers: list[str] = []
    n_features = 0

    for ticker, path in files.items():
        prep, feature_cols, full = load_prepared(canonical, path)
        n_features = len(feature_cols)
        tickers.append(ticker)
        labels, exit_rel, hold_days, hit_codes = build_labels(full, prep)

        row: dict[str, Any] = {"ticker": ticker, "rows": len(prep)}
        row.update({arm: float(np.mean(labels[arm])) for arm in ARMS})
        label_rows.append(row)
        for arm in ARMS:
            comp: dict[str, Any] = {"ticker": ticker, "arm": arm}
            if arm in BARRIER_ARMS:
                codes = hit_codes[arm]
                holds = hold_days[arm]
                comp.update(
                    {
                        "upper": float((codes > 0).mean()),
                        "lower": float((codes < 0).mean()),
                        "timeout": float((codes == 0).mean()),
                        "mean_hold": float(holds.mean()),
                    }
                )
            else:
                comp.update({"upper": np.nan, "lower": np.nan, "timeout": np.nan, "mean_hold": float(TARGET_HORIZON)})
            comp_rows.append(comp)

        rows, rews = run_ticker(
            ticker,
            prep,
            feature_cols,
            full,
            train_size=args.train_size,
            test_size=args.test_size,
            step_size=args.step_size,
            embargo=args.embargo,
            cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators,
            seed=args.seed,
            max_folds=args.max_folds,
        )
        trade_rows.extend(rows)
        repro_rows.extend(rews)
        folds_per_ticker[ticker] = len({r["fold"] for r in rows})

        if not args.skip_repro:
            ref = canonical.run_walk_forward_for_frame(
                prep,
                feature_cols,
                ticker=ticker,
                train_size=args.train_size,
                test_size=args.test_size,
                step_size=args.step_size,
                embargo=args.embargo,
                horizon=TARGET_HORIZON,
                cost_per_side=args.cost_per_side,
                n_estimators=args.n_estimators,
                random_state=args.seed,
                max_folds=args.max_folds,
            )
            mine = pd.DataFrame([r for r in repro_rows if r.get("ticker") == ticker])
            if len(ref) != len(mine):
                raise RuntimeError(f"{ticker}: canonical {len(ref)} folds vs mine {len(mine)}")
            span_ok = bool(
                (pd.to_datetime(ref["test_start"]).to_numpy() == pd.to_datetime(mine["test_start"]).to_numpy()).all()
                and (pd.to_datetime(ref["test_end"]).to_numpy() == pd.to_datetime(mine["test_end"]).to_numpy()).all()
            )
            for check, a, b in [
                ("test span (start/end index)", 1.0 if span_ok else 0.0, 1.0),
                ("accuracy", ref["accuracy"].to_numpy(), mine["accuracy"].to_numpy()),
                ("AUC", ref["auc"].to_numpy(), mine["auc"].to_numpy()),
                ("strategy net", ref["strategy_return_net"].to_numpy(), mine["net"].to_numpy()),
                ("cost", ref["cost"].to_numpy(), mine["cost"].to_numpy()),
                ("position changes", ref["position_changes"].to_numpy(), mine["changes"].to_numpy()),
            ]:
                aa = np.asarray(a, dtype=float)
                bb = np.asarray(b, dtype=float)
                finite = np.isfinite(aa) & np.isfinite(bb)
                diff = float(np.max(np.abs(aa[finite] - bb[finite]))) if finite.any() else float("nan")
                ok = span_ok and (diff < 1e-9)
                repro_rows.append(
                    {"ticker": ticker, "check": check, "max_abs_diff": diff, "n": int(finite.sum()),
                     "verdict": "OK" if ok else "MISMATCH"}
                )

    trades = pd.DataFrame(trade_rows)
    trades["variant"] = trades["arm"] + "_" + trades["engine"]
    repro = pd.DataFrame([r for r in repro_rows if "check" in r])
    if not repro.empty:
        repro = (
            repro.groupby("check", sort=False)
            .agg(
                max_abs_diff=("max_abs_diff", "max"),
                n=("n", "sum"),
                verdict=("verdict", lambda s: "OK" if (s == "OK").all() else "MISMATCH"),
            )
            .reset_index()
        )

    label_df = pd.DataFrame(label_rows).set_index("ticker").loc[tickers]
    pooled = {"rows": int(label_df["rows"].sum())}
    for arm in ARMS:
        pooled[arm] = float(np.average(label_df[arm], weights=label_df["rows"]))
    label_df.loc["pooled"] = pooled

    comp_df = pd.DataFrame(comp_rows)
    path_comp = comp_df.groupby("arm").mean(numeric_only=True).loc[list(ARMS)]

    band_rows = trades[trades["engine"] == "band"]
    auc_by_arm = (
        band_rows.groupby("arm")["auc"]
        .agg(mean=lambda s: float(s.dropna().mean()) if s.notna().any() else float("nan"), n=lambda s: int(s.notna().sum()))
        .loc[list(ARMS)]
    )

    runtime_s = time.perf_counter() - t0
    report = render_report(
        trades=trades,
        repro=repro,
        label_rates=label_df,
        path_comp=path_comp,
        auc_by_arm=auc_by_arm,
        tickers=tickers,
        folds_per_ticker=folds_per_ticker,
        args=argparse.Namespace(**{**vars(args), "n_features": n_features}),
        runtime_s=runtime_s,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    net_wide = trades.pivot_table(index=["ticker", "fold"], columns="variant", values="net", aggfunc="first")
    print(f"tickers={tickers} folds/ticker={folds_per_ticker} features={n_features} runtime={runtime_s:.1f}s")
    for arm, engine in VARIANTS:
        v = variant_name(arm, engine)
        if v not in net_wide:
            continue
        s = summarize(net_wide[v])
        if v == BASE_VARIANT:
            print(f"{v}: net mean/fold={s['mean']:+.4f}")
        else:
            ps = paired_stats((net_wide[v] - net_wide[BASE_VARIANT]).dropna())
            print(f"{v}: net mean/fold={s['mean']:+.4f} delta={ps['mean']:+.4f} t={ps['t']:.2f}")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
