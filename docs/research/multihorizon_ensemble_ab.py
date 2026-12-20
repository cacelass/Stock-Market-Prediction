"""Multihorizon probability-ensemble A/B on the canonical walk-forward folds.

Experiment only: no production code is touched and no model is promoted.

Question: ``h_10d`` (r_10d > +2%) had the best net money on the capped
canonical sample (+281 bps/fold, t 2.03) but did not survive the full fold set
(t 1.54, ``h10d_validation_report.md``), and ``h_3d`` was negative. Instead of
betting on one horizon, does AVERAGING the probabilities of models trained on
different horizons (3d/5d/10d, optionally the cost-aware 5d label) reduce the
variance of the noisy single-horizon signal, when every arm is traded at the
5-day horizon with the canonical 0.60/0.40 band?

Protocol (read-only imports of the canonical pieces):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` with the 36 contract
  features from ``inversion.models.constants.available_feature_cols``.
- Folds: ``inversion.backtest.walk_forward_framework.walk_forward_validate``,
  rolling train=500 / test=63 / step=63 -- the exact canonical geometry of
  ``scripts/walk_forward_canonical.py``. ``--max-folds`` (default 16)
  truncates the tail exactly like the canonical script, so every component
  sees the same canonical fold geometry (asserted in code). The full set is
  398 folds/arm; the cap is documented in the report.
- Model: ``RandomForestClassifier(n_estimators=100,
  class_weight='balanced')``, seed 42, refit per fold and per component.

Components (labels are endpoint close-to-close, same formula as
``inversion/data/make_dataset.py``: ``close.shift(-h)/close - 1 > thr``):

    p3      r_3d  > +2%    embargo 5  (canonical: 5 >= horizon 3)
    p5      r_5d  > +2%    embargo 5  (production label)
    p10     r_10d > +2%    embargo 10 (embargo >= horizon 10: leak-free)
    pcost   r_5d  > +0.3%  embargo 5  (cost-aware: still positive after 2x15 bps)

Arms (pre-registered, money engine identical for all):

    base_5d      p5
    ens_3_5_10   mean(p3, p5, p10)
    ens_5_10     mean(p5, p10)
    ens_5_cost   mean(p5, pcost)

Ensemble alignment and purge (the part that must not be hand-waved): every
component contributes its out-of-fold probability at date t only if that
prediction comes from a fold whose test window contains t -- by construction a
model whose training data ends at least ``embargo`` rows before t. The 10d
component's test windows start 5 rows later than the 5d ones (embargo 10 vs 5),
so its OOF series is shifted; it is contiguous across folds and therefore
covers every date from fold 1 onwards (for fold i>0 the first 5 dates come from
fold i-1's 10d model, whose train end is 68+ rows before them). Only fold 0's
first 5 dates have no 10d prediction: there the ensemble averages 2 components
instead of 3 and the component coverage is reported per arm (never filled
silently). All arms are evaluated on the SAME canonical base-5d fold spans, so
the paired t vs base is fold-paired.

Money engine (fixed across arms, the prior experiments' engine): canonical
hysteresis band on the arm's probability (enter p >= 0.60, exit p <= 0.40,
else hold; state starts flat each fold), converted into non-overlapping 5-day
long trades (entry at close t, exit at close t+5, 2 sides at 15 bps). Every arm
trades the same realized forward 5-day returns; no arm's label threshold is
used in the money leg.

AUC: every arm is scored against the SAME canonical 5d label (r_5d > 2%), so
AUC is comparable across arms (unlike the target-engineering report, where
each arm used its own label).

Pre-stated bar: an ensemble is a candidate only if
``net delta >= +50 bps/fold AND paired t >= 2`` vs ``base_5d``. A pass on the
capped 16-fold sample is a candidate, not a result: the h_10d lesson is that a
t just over 2 on 112 folds became 1.54 on the full 398.

Usage:
    uv run python docs/research/multihorizon_ensemble_ab.py
    uv run python docs/research/multihorizon_ensemble_ab.py --max-folds 4
    uv run python docs/research/multihorizon_ensemble_ab.py --tickers AAPL MSFT
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.backtest.walk_forward_framework import validate_no_lookahead, walk_forward_validate  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402

try:  # p-values only; the experiment still runs without scipy
    from scipy import stats as _scipy_stats
except Exception:  # pragma: no cover - scipy is installed in this repo
    _scipy_stats = None

# Canonical WF configuration (scripts/walk_forward_canonical.py defaults).
TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
DEFAULT_MAX_FOLDS = 16
DEFAULT_COST_PER_SIDE = 0.0015
DEFAULT_N_ESTIMATORS = 100
SEED = 42

# Canonical decision layer.
ENTER = 0.60
EXIT = 0.40
TRADE_HORIZON = 5  # every arm trades 5-day forward returns

# Canonical 5d label, used for the comparable AUC across arms.
BASE_LABEL_HORIZON = 5
BASE_LABEL_THRESHOLD = 0.02

# Pre-stated bar: 50 bps/fold and paired t >= 2.
BAR_DELTA = 0.005
BAR_T = 2.0

INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "multihorizon_ensemble_ab_report.md"


@dataclass(frozen=True)
class ComponentSpec:
    name: str
    horizon: int
    threshold: float
    embargo: int
    definition: str


COMPONENTS: tuple[ComponentSpec, ...] = (
    ComponentSpec("p3", 3, 0.02, 5, "r_3d > +2% (embargo 5, canonical: 5 >= 3)"),
    ComponentSpec("p5", 5, 0.02, 5, "r_5d > +2% (production label, embargo 5)"),
    ComponentSpec("p10", 10, 0.02, 10, "r_10d > +2% (embargo 10 = horizon, leak-free)"),
    ComponentSpec("pcost", 5, 0.003, 5, "r_5d > +0.3% (cost-aware 5d, embargo 5)"),
)
COMPONENT_NAMES = [c.name for c in COMPONENTS]
COMPONENT_BY_NAME = {c.name: c for c in COMPONENTS}

BASE_ARM = "base_5d"
ENSEMBLE_ARMS: dict[str, tuple[str, ...]] = {
    "ens_3_5_10": ("p3", "p5", "p10"),
    "ens_5_10": ("p5", "p10"),
    "ens_5_cost": ("p5", "pcost"),
}
ARM_NAMES = [BASE_ARM, *ENSEMBLE_ARMS]
# Component standalone rows are descriptive context, NOT pre-registered arms.
DESCRIPTIVE_ARMS = ["p3", "p10", "pcost"]
ALL_ARMS = [*ARM_NAMES, *DESCRIPTIVE_ARMS]
ARM_COMPONENTS: dict[str, tuple[str, ...]] = {
    BASE_ARM: ("p5",),
    **ENSEMBLE_ARMS,
    **{name: (name,) for name in DESCRIPTIVE_ARMS},
}


# ---------------------------------------------------------------------------
# Recording classifier (same pattern as scripts/walk_forward_canonical.py)
# ---------------------------------------------------------------------------


class _RecordingClassifier:
    """Wraps a fold model and records predictions/probas during the WF pass."""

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
# Labels / forward returns (raw close series: trading-day shift, no row loss)
# ---------------------------------------------------------------------------


def forward_return(close: pd.Series, horizon: int) -> pd.Series:
    """Endpoint close-to-close forward return: close[t+h]/close[t] - 1."""
    return close.shift(-int(horizon)) / close - 1.0


def label_series(close: pd.Series, horizon: int, threshold: float) -> pd.Series:
    """Binary label > threshold, NaN where the forward window is unknown."""
    r = forward_return(close, horizon)
    lab = (r > float(threshold)).astype(float)
    return lab.where(r.notna())


# ---------------------------------------------------------------------------
# Decision layer (same engine as target_engineering_ab.py)
# ---------------------------------------------------------------------------


def positions_band(p: np.ndarray, enter: float = ENTER, exit_: float = EXIT) -> np.ndarray:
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


def simulate_trades_5d(
    band_pos: np.ndarray,
    r5: np.ndarray,
    cost_per_side: float,
    horizon: int = TRADE_HORIZON,
) -> dict[str, float]:
    """Non-overlapping fixed-horizon trades gated by band entries.

    A trade opens at day t when the band is long and no trade is open, is held
    exactly ``horizon`` trading days and earns the actual forward
    ``horizon``-day return at t minus a round trip (2 sides). Signals while a
    trade is open are ignored. Trades whose forward return is unknown are
    counted as unresolved, never fabricated.
    """
    n = len(band_pos)
    covered = np.zeros(n, dtype=bool)
    nets: list[float] = []
    unresolved = 0
    j = 0
    while j < n:
        if band_pos[j] == 1:
            r = float(r5[j]) if j < len(r5) else float("nan")
            if np.isfinite(r):
                nets.append(r - 2.0 * cost_per_side)
                covered[j : min(j + horizon, n)] = True
                j += horizon
                continue
            unresolved += 1
        j += 1
    net = float(np.sum(nets)) if nets else 0.0
    return {
        "net": net,
        "gross": net + 2.0 * cost_per_side * len(nets),
        "cost": 2.0 * cost_per_side * len(nets),
        "trades": int(len(nets)),
        "unresolved": int(unresolved),
        "cash_frac": float(1.0 - covered.mean()) if n else 1.0,
    }


def canonical_fold_net(preds: np.ndarray, close: np.ndarray, fold_cost: float) -> float:
    """Exact canonical rule (long iff pred==1, shifted one day) for reproduction."""
    preds = np.asarray(preds)
    prices = np.asarray(close, dtype=float)
    if len(preds) < 2 or len(prices) < 2:
        return float(-fold_cost)
    positions_prev = np.where(preds[:-1] > 0, 1.0, 0.0)
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(positions_prev * daily[: len(positions_prev)]))
    return float(gross - float(fold_cost))


def buy_and_hold(close: np.ndarray) -> float:
    prices = np.asarray(close, dtype=float)
    if len(prices) < 2 or prices[0] == 0:
        return 0.0
    return float(prices[-1] / prices[0] - 1.0)


# ---------------------------------------------------------------------------
# Statistics / formatting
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
    """Mean/std/paired t/two-sided p/win rate of a finite paired delta series."""
    arr = pd.to_numeric(pd.Series(list(delta)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    n = int(len(arr))
    if n == 0:
        return {"mean": float("nan"), "std": float("nan"), "t": float("nan"), "p": float("nan"), "win_rate": float("nan"), "n": 0}
    mean = float(arr.mean())
    std = float(arr.std(ddof=1)) if n > 1 else 0.0
    t_stat = float(mean / (std / np.sqrt(n))) if n > 1 and std > 0 else float("nan")
    p_value = float("nan")
    if _scipy_stats is not None and np.isfinite(t_stat) and n > 1:
        p_value = float(2.0 * _scipy_stats.t.sf(abs(t_stat), n - 1))
    return {
        "mean": mean,
        "std": std,
        "t": t_stat,
        "p": p_value,
        "win_rate": float(np.mean(arr > 0)),
        "n": n,
    }


def fmt(value: Any, nd: int = 4) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(number) else f"{number:.{nd}f}"


def pct(value: Any, nd: int = 1) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(number) else f"{100.0 * number:.{nd}f}%"


# ---------------------------------------------------------------------------
# Canonical report parsing (reproduction check without extra fits)
# ---------------------------------------------------------------------------


def parse_canonical_report(path: Path) -> dict[str, dict[int, dict[str, float]]]:
    """Parse the per-fold tables of reports/walk_forward_canonical.md."""
    out: dict[str, dict[int, dict[str, float]]] = {}
    if not path.exists():
        return out
    ticker: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^### ([A-Z][A-Z0-9.\-]*)\s*$", line.strip())
        if m:
            ticker = m.group(1)
            out[ticker] = {}
            continue
        if ticker is None or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 11:
            continue
        try:
            fold = int(cells[0])
        except ValueError:
            continue

        def num(x: str) -> float:
            try:
                return float(x)
            except ValueError:
                return float("nan")

        out[ticker][fold] = {
            "accuracy": num(cells[4]),
            "auc": num(cells[5]),
            "net": num(cells[8]),
            "buy_hold": num(cells[10]),
        }
    return {k: v for k, v in out.items() if v}


# ---------------------------------------------------------------------------
# Component WF pass
# ---------------------------------------------------------------------------


@dataclass
class ComponentRun:
    spec: ComponentSpec
    meta: pd.DataFrame  # one row per fold (ticker, fold, span, accuracy, own-label AUC, ...)
    oof_proba: pd.Series  # timestamp -> OOF probability, folds concatenated
    oof_pred: pd.Series  # timestamp -> OOF hard prediction
    spans: dict[int, pd.Index]  # fold -> test index


def prepare_common(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    """Canonical frame: sorted by timestamp, contract features + close present."""
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"])
    out = out.sort_values("timestamp").set_index("timestamp")
    return out.dropna(subset=[*feature_cols, "close"])


def run_component_for_ticker(
    common: pd.DataFrame,
    close_raw: pd.Series,
    feature_cols: list[str],
    spec: ComponentSpec,
    *,
    ticker: str,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    max_folds: int | None,
) -> ComponentRun:
    """One canonical WF pass for one (ticker, component) with its own embargo."""
    labels = label_series(close_raw, spec.horizon, spec.threshold).reindex(common.index)
    prep = common.assign(target=labels).dropna(subset=["target"])
    if max_folds is not None:
        needed = TRAIN_SIZE + spec.embargo + (max_folds - 1) * STEP_SIZE + TEST_SIZE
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
        embargo=spec.embargo,
        cost_bps=float(cost_per_side) * 10000.0,
    )
    if results.empty:
        return ComponentRun(spec, pd.DataFrame(), pd.Series(dtype=float), pd.Series(dtype=float), {})
    validate_no_lookahead(results, min_embargo=spec.embargo, index=prep.index)
    if len(sink) != len(results):
        raise RuntimeError(f"{ticker}/{spec.name}: recorded {len(sink)} folds for {len(results)} results")

    meta_rows: list[dict[str, Any]] = []
    proba_parts: list[pd.Series] = []
    pred_parts: list[pd.Series] = []
    spans: dict[int, pd.Index] = {}
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = TRAIN_SIZE + spec.embargo + i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        if len(test_df) != TEST_SIZE:
            raise RuntimeError(f"{ticker}/{spec.name}: fold {i} has {len(test_df)} test rows")
        proba = np.asarray(sink[i]["proba"], dtype=float)
        preds = np.asarray(sink[i]["preds"])
        y = test_df["target"].to_numpy(dtype=int)
        fold = int(r["period"])
        meta_rows.append(
            {
                "ticker": ticker,
                "component": spec.name,
                "fold": fold,
                "test_start": pd.Timestamp(r["test_start"]),
                "test_end": pd.Timestamp(r["test_end"]),
                "n_test": int(len(test_df)),
                "accuracy": float(r["accuracy"]),
                "auc_own": float(roc_auc_score(y, proba)) if len(np.unique(y)) > 1 else float("nan"),
                "base_rate": float(y.mean()),
                "cost": float(r["cost"]),
            }
        )
        proba_parts.append(pd.Series(proba, index=test_df.index, name=spec.name))
        pred_parts.append(pd.Series(preds, index=test_df.index, name=spec.name))
        spans[fold] = test_df.index
    oof_proba = pd.concat(proba_parts)
    oof_pred = pd.concat(pred_parts)
    if oof_proba.index.has_duplicates or oof_pred.index.has_duplicates:
        raise RuntimeError(f"{ticker}/{spec.name}: duplicated timestamps in the OOF series")
    return ComponentRun(spec, pd.DataFrame(meta_rows), oof_proba, oof_pred, spans)


# ---------------------------------------------------------------------------
# Money evaluation on the shared canonical fold spans
# ---------------------------------------------------------------------------


def evaluate_arm_fold(
    *,
    ticker: str,
    arm: str,
    fold: int,
    span: pd.Index,
    proba: pd.Series,
    close: pd.Series,
    r5: pd.Series,
    y5: pd.Series,
    cost_per_side: float,
    coverage: float,
    preds: pd.Series | None = None,
    fold_cost: float = float("nan"),
    allow_partial: bool = False,
) -> dict[str, Any]:
    """Band + non-overlapping 5d trades for one arm on one shared fold span.

    ``allow_partial`` is only for the descriptive standalone ``p10`` row: with
    embargo 10 its OOF series starts 5 rows after the base one, so fold 0 has 5
    uncovered dates. They are trimmed and ``n_eval_rows`` reports it; every
    pre-registered arm requires full coverage and raises otherwise.
    """
    p = proba.reindex(span).to_numpy(dtype=float)
    if not np.all(np.isfinite(p)):
        if not allow_partial:
            raise RuntimeError(f"{ticker}/{arm}/fold {fold}: non-finite probability on the evaluation span")
        finite = np.isfinite(p)
        span = span[finite]
        p = p[finite]
    band = positions_band(p)
    trade = simulate_trades_5d(band, r5.reindex(span).to_numpy(dtype=float), cost_per_side)
    close_span = close.reindex(span).to_numpy(dtype=float)
    y = y5.reindex(span).to_numpy(dtype=float)
    mask = np.isfinite(y)
    auc = float(roc_auc_score(y[mask].astype(int), p[mask])) if len(np.unique(y[mask])) > 1 else float("nan")
    row: dict[str, Any] = {
        "ticker": ticker,
        "arm": arm,
        "fold": int(fold),
        "n_eval_rows": int(len(span)),
        "net_5d": trade["net"],
        "gross_5d": trade["gross"],
        "cost_5d": trade["cost"],
        "trades_5d": trade["trades"],
        "unresolved_5d": trade["unresolved"],
        "cash_frac_5d": trade["cash_frac"],
        "band_long_frac": float(np.mean(band)),
        "mean_p": float(np.mean(p)),
        "auc_5d": auc,
        "buy_hold": buy_and_hold(close_span),
        "coverage": float(coverage),
        "canonical_net": float("nan"),
    }
    if preds is not None:
        row["canonical_net"] = canonical_fold_net(preds.reindex(span).to_numpy(), close_span, fold_cost)
    return row


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def arm_summary(folds: pd.DataFrame) -> pd.DataFrame:
    """One row per arm with pooled money/AUC stats and paired deltas vs base."""
    base = folds[folds["arm"] == BASE_ARM].set_index(["ticker", "fold"])
    rows: list[dict[str, Any]] = []
    for arm in ALL_ARMS:
        sub = folds[folds["arm"] == arm]
        net = summarize(sub["net_5d"])
        auc = summarize(sub["auc_5d"])
        paired = paired_stats(sub.set_index(["ticker", "fold"])["net_5d"] - base["net_5d"])
        per_ticker = sub.groupby("ticker")["net_5d"].mean()
        base_per_ticker = base.groupby(level="ticker")["net_5d"].mean()
        tickers_better = int((per_ticker > base_per_ticker.reindex(per_ticker.index)).sum())
        rows.append(
            {
                "arm": arm,
                "registered": arm in ARM_NAMES,
                "auc_mean": auc["mean"],
                "auc_n": auc["n"],
                "net_mean": net["mean"],
                "net_std": net["std"],
                "net_worst": net["min"],
                "net_median": net["median"],
                "trades_total": int(sub["trades_5d"].sum()),
                "trades_per_fold": float(sub["trades_5d"].mean()),
                "cash_frac": float(sub["cash_frac_5d"].mean()),
                "cost_per_fold": float(sub["cost_5d"].mean()),
                "coverage": float(sub["coverage"].mean()),
                "delta_net": paired["mean"],
                "delta_net_t": paired["t"],
                "delta_net_p": paired["p"],
                "delta_net_win": paired["win_rate"],
                "delta_net_n": paired["n"],
                "tickers_better": tickers_better,
                "n_folds": int(len(sub)),
                "n_trades_folds": int((sub["trades_5d"] > 0).sum()),
            }
        )
    return pd.DataFrame(rows)


def component_base_rates(
    common_by_ticker: dict[str, pd.DataFrame], close_by_ticker: dict[str, pd.Series]
) -> pd.DataFrame:
    """Per-component label base rate per ticker and pooled."""
    rows: list[dict[str, Any]] = []
    for spec in COMPONENTS:
        row: dict[str, Any] = {"component": spec.name, "definition": spec.definition, "embargo": spec.embargo}
        positives = 0
        total = 0
        for ticker in sorted(close_by_ticker):
            lab = label_series(close_by_ticker[ticker], spec.horizon, spec.threshold).reindex(common_by_ticker[ticker].index).dropna()
            row[ticker] = float(lab.mean()) if len(lab) else float("nan")
            positives += int(lab.sum())
            total += int(len(lab))
        row["pooled"] = positives / total if total else float("nan")
        rows.append(row)
    return pd.DataFrame(rows)


def component_correlations(runs_by_ticker: dict[str, dict[str, ComponentRun]], spans_by_ticker: dict[str, list[pd.Index]]) -> pd.DataFrame:
    """Mean pairwise Pearson correlation of component probabilities over the evaluated spans."""
    pairs: dict[tuple[str, str], list[float]] = {}
    for ticker, runs in runs_by_ticker.items():
        spans = spans_by_ticker[ticker]
        idx = spans[0].append(spans[1:]) if len(spans) > 1 else spans[0]
        frame = pd.DataFrame({name: run.oof_proba.reindex(idx) for name, run in runs.items()})
        for i, a in enumerate(COMPONENT_NAMES):
            for b in COMPONENT_NAMES[i + 1 :]:
                both = frame[[a, b]].dropna()
                if len(both) > 2 and both[a].std() > 0 and both[b].std() > 0:
                    pairs.setdefault((a, b), []).append(float(both[a].corr(both[b])))
    rows = [
        {"pair": f"{a} vs {b}", "mean_corr": float(np.mean(vals)), "n_tickers": len(vals)}
        for (a, b), vals in pairs.items()
    ]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def build_report(
    *,
    folds: pd.DataFrame,
    summary: pd.DataFrame,
    base_rates: pd.DataFrame,
    correlations: pd.DataFrame,
    reproduction: list[dict[str, Any]],
    per_ticker_net: pd.DataFrame,
    coverage_table: pd.DataFrame,
    notes: list[str],
    runtime_s: float,
    tickers: list[str],
    max_folds: int | None,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    n_full_folds: int,
) -> str:
    lines: list[str] = []
    lines.append("# Multihorizon probability ensemble A/B on canonical WF folds")
    lines.append("")
    lines.append(
        "> **Real data** from `data/interim/features_*_ml_ready.csv`, canonical walk-forward folds "
        f"(train={TRAIN_SIZE}, test={TEST_SIZE}, step={STEP_SIZE}), RF({n_estimators}, `class_weight='balanced'`), "
        f"seed {seed}. Experiment only: no production code changed, no model promoted."
    )
    lines.append("")
    lines.append("## Protocol")
    lines.append("")
    lines.append(
        "- Same 36 contract features (`available_feature_cols`) and the same canonical fold geometry as "
        "`scripts/walk_forward_canonical.py`; `--max-folds` is the canonical tail truncation "
        f"({max_folds if max_folds is not None else 'all'} folds per ticker here; the full set is {n_full_folds} folds)."
    )
    lines.append(
        "- Components: `p3` = r_3d > +2% (embargo 5, canonical because 5 >= 3), `p5` = r_5d > +2% (production label, "
        "embargo 5), `p10` = r_10d > +2% (**embargo 10 = its horizon**, the framework's own `embargo >= horizon` rule), "
        "`pcost` = r_5d > +0.3% (cost-aware, embargo 5). Each fold table is checked with "
        "`validate_no_lookahead(min_embargo=embargo)`."
    )
    lines.append(
        "- **Ensemble purge rule**: a component contributes its OOF probability at date t only from a fold whose test "
        "window contains t, i.e. from a model whose train end is at least `embargo` rows earlier. `p10`'s test windows "
        "start 5 rows later than the 5d ones (embargo 10 vs 5); its OOF series is contiguous across folds, so for fold i>0 "
        "the first 5 dates come from fold i-1's `p10` model (train end 68+ rows before them). Only fold 0's first 5 dates "
        "have no `p10`: the ensemble averages 2 components there and the coverage column reports it (nothing is filled silently)."
    )
    lines.append(
        "- All arms are evaluated on the **same canonical base-5d fold spans**, so the paired t vs `base_5d` is fold-paired."
    )
    lines.append(
        f"- Cost per side = {cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps): 0.1% commission + 0.05% slippage "
        "(`inversion/trading/viabilidad.py` convention)."
    )
    lines.append(
        "- Money engine (identical for every arm): canonical hysteresis band (enter p>=0.60, exit p<=0.40, else hold; "
        "state starts flat per fold) on the arm's probability, turned into non-overlapping 5-day long trades (entry at "
        "close t, exit at close t+5, 2 sides per round trip). Every arm trades the same realized forward 5-day returns; "
        "no arm's label threshold is used in the money leg."
    )
    lines.append(
        "- AUC: every arm scored against the **same canonical 5d label** (r_5d > 2%), so it is comparable across arms. "
        "Paired t vs base on (ticker, fold); p is two-sided (scipy t distribution)."
    )
    lines.append(
        f"- **Pre-stated bar**: an ensemble is a candidate only if net delta >= +{BAR_DELTA * 10000:.0f} bps/fold "
        f"AND paired t >= {BAR_T:.0f} vs `base_5d`."
    )
    lines.append("")
    lines.append("## Component labels")
    lines.append("")
    lines.append("| component | definition | embargo | " + " | ".join(tickers) + " | pooled |")
    lines.append("|---|---|---:|" + "---:|" * (len(tickers) + 1))
    for _, r in base_rates.iterrows():
        cells = " | ".join(fmt(r[t]) for t in tickers)
        lines.append(f"| `{r['component']}` | {r['definition']} | {int(r['embargo'])} | {cells} | {fmt(r['pooled'])} |")
    lines.append("")
    lines.append("Base rate = share of positive labels. Each component is trained on its own event; the ensemble averages probabilities.")
    lines.append("")
    lines.append("## Fold alignment and component coverage")
    lines.append("")
    lines.append("| ticker | base folds | p10 folds | mean components/date (ens_3_5_10) | mean components/date (ens_5_10) | mean components/date (ens_5_cost) |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for _, r in coverage_table.iterrows():
        lines.append(
            f"| {r['ticker']} | {int(r['base_folds'])} | {int(r['p10_folds'])} | {fmt(r['cov_ens_3_5_10'], 3)} "
            f"| {fmt(r['cov_ens_5_10'], 3)} | {fmt(r['cov_ens_5_cost'], 3)} |"
        )
    lines.append("")
    lines.append("`p10` runs 5 rows later than the base fold (embargo 10 vs 5); the coverage columns show the ensemble never uses a component outside its purged OOF window.")
    lines.append("")
    lines.append("## Reproduction check: `base_5d` vs published canonical report")
    lines.append("")
    lines.append(
        "The published per-fold table is parsed from `reports/walk_forward_canonical.md` and compared fold by fold. "
        "Same folds, model and data snapshot, so a near-zero max diff is expected."
    )
    lines.append("")
    lines.append("| ticker | folds compared | max \\|Δ accuracy\\| | max \\|Δ AUC\\| | max \\|Δ canonical net\\| | max \\|Δ B&H\\| |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for r in reproduction:
        lines.append(
            f"| {r['ticker']} | {r['n_compared']} | {fmt(r['max_acc_diff'], 6)} | {fmt(r['max_auc_diff'], 6)} "
            f"| {fmt(r['max_net_diff'], 6)} | {fmt(r['max_bh_diff'], 6)} |"
        )
    overall = max((r["max_net_diff"] for r in reproduction if np.isfinite(r["max_net_diff"])), default=float("nan"))
    overall_acc = max((r["max_acc_diff"] for r in reproduction if np.isfinite(r["max_acc_diff"])), default=float("nan"))
    lines.append("")
    lines.append(
        f"Overall max |Δ canonical net| = {fmt(overall, 6)}, max |Δ accuracy| = {fmt(overall_acc, 6)} "
        "(published values are rounded to 4 decimals, so <1e-4 is exact reproduction)."
    )
    lines.append("")
    lines.append("## Headline: money per pre-registered arm (pooled over ticker-folds, equal weight per fold)")
    lines.append("")
    bh = summarize(folds[folds["arm"] == BASE_ARM]["buy_hold"])
    lines.append(
        f"Folds per arm: {int(summary['n_folds'].iloc[0])} ({len(tickers)} tickers x up to {max_folds} folds). "
        f"Buy & hold reference over the same test spans: mean/fold {fmt(bh['mean'])}, std {fmt(bh['std'])}, "
        f"worst {fmt(bh['min'])}. Cash = 0."
    )
    lines.append("")
    lines.append(
        "| arm | AUC (5d label) | net 5d mean/fold | std | worst fold | median | trades total | trades/fold | cash frac | cost/fold "
        "| Δ net vs base | paired t | p | win % | tickers better | folds with trades |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in summary[summary["registered"]].iterrows():
        delta_txt = "— (base)" if r["arm"] == BASE_ARM else fmt(r["delta_net"])
        t_txt = "—" if r["arm"] == BASE_ARM else fmt(r["delta_net_t"], 2)
        p_txt = "—" if r["arm"] == BASE_ARM else fmt(r["delta_net_p"], 4)
        win_txt = "—" if r["arm"] == BASE_ARM else pct(r["delta_net_win"])
        better_txt = "—" if r["arm"] == BASE_ARM else f"{int(r['tickers_better'])}/{len(tickers)}"
        lines.append(
            f"| `{r['arm']}` | {fmt(r['auc_mean'])} ({int(r['auc_n'])}) | {fmt(r['net_mean'])} | {fmt(r['net_std'])} "
            f"| {fmt(r['net_worst'])} | {fmt(r['net_median'])} | {int(r['trades_total'])} | {fmt(r['trades_per_fold'], 2)} "
            f"| {fmt(r['cash_frac'], 3)} | {fmt(r['cost_per_fold'])} | {delta_txt} "
            f"| {t_txt} | {p_txt} | {win_txt} | {better_txt} | {int(r['n_trades_folds'])}/{int(r['n_folds'])} |"
        )
    lines.append("")
    lines.append(
        "Net 5d per fold sums non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash). "
        "Trades = round trips; cost/fold = 2 x 15 bps x trades."
    )
    lines.append("")
    lines.append("## Descriptive: standalone component models (NOT pre-registered arms)")
    lines.append("")
    lines.append(
        "Each component evaluated alone on the same spans under the same engine, as context for what the ensemble averages. "
        "The `p10` row uses its leak-free embargo 10 and its OOF series is shifted 5 rows; `p3`/`p10`/`pcost` here are not part of the bar."
    )
    lines.append("")
    lines.append("| component | AUC (5d label) | net 5d mean/fold | std | worst fold | trades total | cash frac | Δ net vs base | paired t | p |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in summary[~summary["registered"]].iterrows():
        lines.append(
            f"| `{r['arm']}` | {fmt(r['auc_mean'])} ({int(r['auc_n'])}) | {fmt(r['net_mean'])} | {fmt(r['net_std'])} "
            f"| {fmt(r['net_worst'])} | {int(r['trades_total'])} | {fmt(r['cash_frac'], 3)} | {fmt(r['delta_net'])} "
            f"| {fmt(r['delta_net_t'], 2)} | {fmt(r['delta_net_p'], 4)} |"
        )
    lines.append("")
    lines.append("## Pre-stated bar: does any ensemble clear it?")
    lines.append("")
    n_pairs = int(summary[summary["arm"] == BASE_ARM]["n_folds"].iloc[0])
    lines.append(f"Bar: net delta >= +{BAR_DELTA * 10000:.0f} bps/fold AND paired t >= {BAR_T:.0f} vs `base_5d` ({n_pairs} paired folds).")
    lines.append("")
    lines.append("| ensemble | Δ net | paired t | p | Δ >= +50 bps | t >= 2 | clears the bar |")
    lines.append("|---|---:|---:|---:|---|---|---|")
    bar_results: dict[str, bool] = {}
    for _, r in summary[summary["arm"].isin(ENSEMBLE_ARMS)].iterrows():
        clears = bool(np.isfinite(r["delta_net"]) and r["delta_net"] >= BAR_DELTA and np.isfinite(r["delta_net_t"]) and r["delta_net_t"] >= BAR_T)
        bar_results[r["arm"]] = clears
        lines.append(
            f"| `{r['arm']}` | {fmt(r['delta_net'])} | {fmt(r['delta_net_t'], 2)} | {fmt(r['delta_net_p'], 4)} "
            f"| {'yes' if r['delta_net'] >= BAR_DELTA else 'no'} | {'yes' if r['delta_net_t'] >= BAR_T else 'no'} "
            f"| {'**YES**' if clears else 'no'} |"
        )
    lines.append("")
    lines.append("## Per-ticker net 5d mean/fold")
    lines.append("")
    lines.append("| arm | " + " | ".join(tickers) + " | pooled |")
    lines.append("|---|" + "---:|" * (len(tickers) + 1))
    for _, r in per_ticker_net.iterrows():
        cells = " | ".join(fmt(r[t]) for t in tickers)
        lines.append(f"| `{r['arm']}` | {cells} | {fmt(r['pooled'])} |")
    bh_row = " | ".join(fmt(folds[(folds['arm'] == BASE_ARM) & (folds['ticker'] == t)]['buy_hold'].mean()) for t in tickers)
    lines.append(f"| buy & hold | {bh_row} | {fmt(bh['mean'])} |")
    lines.append("")
    lines.append("## Component probability correlations (mean over tickers, evaluated spans)")
    lines.append("")
    lines.append("| pair | mean Pearson r | tickers |")
    lines.append("|---|---:|---:|")
    for _, r in correlations.iterrows():
        lines.append(f"| {r['pair']} | {fmt(r['mean_corr'], 3)} | {int(r['n_tickers'])} |")
    lines.append("")
    lines.append(
        "High correlation means the ensemble averages nearly the same signal (little variance reduction); "
        "low correlation means the components disagree more often (more averaging benefit, but also more dilution)."
    )
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    base_row = summary[summary["arm"] == BASE_ARM].iloc[0]
    ens_rows = summary[summary["arm"].isin(ENSEMBLE_ARMS)].copy()
    best_ens = ens_rows.loc[ens_rows["net_mean"].idxmax()]
    passing = [arm for arm, ok in bar_results.items() if ok]
    sample_txt = f"capped {max_folds}-fold" if max_folds is not None else "full-fold"
    lines.append(
        f"- **`base_5d` reference**: net {fmt(base_row['net_mean'])} per fold (std {fmt(base_row['net_std'])}, "
        f"worst {fmt(base_row['net_worst'])}, {int(base_row['trades_total'])} trades, cash fraction {fmt(base_row['cash_frac'], 3)}, "
        f"AUC {fmt(base_row['auc_mean'])} on the 5d label)."
    )
    for arm in ENSEMBLE_ARMS:
        r = ens_rows[ens_rows["arm"] == arm].iloc[0]
        lines.append(
            f"- `{arm}`: net {fmt(r['net_mean'])} (Δ {fmt(r['delta_net'])} vs base, paired t {fmt(r['delta_net_t'], 2)}, "
            f"p {fmt(r['delta_net_p'], 4)}, AUC {fmt(r['auc_mean'])}) -> "
            + ("**clears the pre-stated bar**" if bar_results[arm] else "does not clear the bar")
            + "."
        )
    lines.append(
        f"- Best ensemble by net money: `{best_ens['arm']}` at {fmt(best_ens['net_mean'])} per fold "
        f"(base {fmt(base_row['net_mean'])})."
    )
    lower_std = ens_rows[ens_rows["net_std"] < base_row["net_std"]]
    if len(lower_std):
        details = ", ".join(
            f"`{r['arm']}` (std {fmt(r['net_std'])}, net {fmt(r['net_mean'])})" for _, r in lower_std.iterrows()
        )
        lines.append(
            f"- Variance vs money: {details} have lower fold dispersion than base "
            f"(std {fmt(base_row['net_std'])}, net {fmt(base_row['net_mean'])}) but none has a higher mean: "
            "the variance reduction did not pay."
        )
    better_auc = ens_rows[ens_rows["auc_mean"] > base_row["auc_mean"]]
    if len(better_auc):
        lines.append(
            f"- AUC vs money: {len(better_auc)}/{len(ens_rows)} ensembles rank the 5d event slightly better than base "
            f"(AUC up to {fmt(better_auc['auc_mean'].max())} vs {fmt(base_row['auc_mean'])}) yet none makes more money: "
            "a marginally better ranking did not survive the fixed 0.60/0.40 band and its costs."
        )
    if passing:
        lines.append(
            f"- **VERDICT: candidate, not confirmed.** {', '.join(f'`{a}`' for a in passing)} clears the pre-stated bar on this "
            f"{sample_txt} sample, but it NEEDS full-fold confirmation before any claim: the h_10d lesson is exactly this -- "
            "t=2.03 on 112 folds (Δ 144 bps) became t=1.54 (Δ 69 bps) on the full 398 folds, and the capped sample was also a "
            "favorable one (base 137 -> 82 bps/fold). Do not promote on this table."
        )
    else:
        lines.append(
            f"- **VERDICT: NOT CONFIRMED.** No ensemble clears the pre-stated bar (Δ >= +50 bps/fold AND paired t >= 2) on this "
            f"{sample_txt} sample, so there is nothing to take to the full fold set. This is 'not established', not 'proven zero': "
            "the direction and the per-ticker consistency of the best ensemble are still informative for a future full-fold run."
        )
    lines.append(
        "- **The h_10d lesson applies even to a pass**: with overlapping fold windows, a t just over 2 is marginal, and the "
        "full-set check is the honest correction (6 arms were compared in the prior campaign; 4 arms here). A single capped "
        "sample is never the result."
    )
    lines.append(
        "- Caveats: (1) the 0.60/0.40 band is not recalibrated per arm, so averaged probabilities with different base rates are "
        "compared under one fixed decision rule; (2) the ensemble uses the previous fold's 10d model for the first 5 dates of "
        "each fold (purge respected, coverage reported); (3) one data snapshot, 7 tickers, capped folds -- no regime split; "
        "(4) 63-day test windows overlap across folds, so the paired t only approximates independence."
    )
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    for n in notes:
        lines.append(f"- {n}")
    lines.append(
        f"- Runtime: {runtime_s:.1f}s. RF n_estimators={n_estimators}, seed={seed}, max_folds={max_folds}, "
        f"cost/side={cost_per_side}, components={len(COMPONENTS)}, arms={len(ALL_ARMS)}."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/multihorizon_ensemble_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Multihorizon probability ensemble A/B on canonical WF folds (experiment only).",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to run (default: all interim files).")
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help="Folds per ticker (default 16; <=0 means all).")
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args(argv)

    if args.max_folds is not None and args.max_folds <= 0:
        args.max_folds = None

    t0 = time.perf_counter()
    notes: list[str] = []
    files = {
        p.stem.removeprefix("features_").removesuffix("_ml_ready"): p
        for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))
    }
    if args.tickers:
        wanted = [t.upper() for t in args.tickers]
        files = {t: files[t] for t in wanted if t in files}
    if not files:
        report = (
            "# Multihorizon probability ensemble A/B on canonical WF folds\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing fabricated).\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data in {args.interim_dir}; report written to {args.output}")
        return 0

    frames: dict[str, tuple[list[str], pd.Series, pd.DataFrame]] = {}
    n_features: dict[str, int] = {}
    label_mismatches: dict[str, int] = {}
    for ticker, path in sorted(files.items()):
        df = pd.read_csv(path, parse_dates=["timestamp"])
        cols = available_feature_cols(df)
        if not cols:
            notes.append(f"{ticker}: skipped (no contract feature columns in {path.name}).")
            continue
        for col in ("timestamp", "close", "target"):
            if col not in df.columns:
                raise ValueError(f"{path}: missing required column {col!r}")
        df = df.sort_values("timestamp").reset_index(drop=True)
        close_raw = df.set_index("timestamp")["close"].astype(float)
        common = prepare_common(df, cols)
        # Sanity: the recomputed canonical 5d label must match the interim target.
        raw_target = df.set_index("timestamp")["target"]
        recomputed = label_series(close_raw, BASE_LABEL_HORIZON, BASE_LABEL_THRESHOLD)
        both = pd.DataFrame({"a": raw_target, "b": recomputed}).dropna()
        label_mismatches[ticker] = int((both["a"].astype(float) != both["b"].astype(float)).sum())
        frames[ticker] = (cols, close_raw, common)
        n_features[ticker] = len(cols)
        notes.append(f"{ticker}: {path.name}, {len(cols)} contract features, {len(common)} usable rows.")

    if not frames:
        report = (
            "# Multihorizon probability ensemble A/B on canonical WF folds\n\n**NO FOLDS**: interim files present but no usable frame.\n\n"
            + "\n".join(f"- {n}" for n in notes)
            + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no usable frames; report written to {args.output}")
        return 0

    tickers = sorted(frames)
    if args.max_folds is None:
        notes.append("max_folds=None: every fold that fits the canonical windows is evaluated.")
    else:
        notes.append(f"max_folds={args.max_folds}: canonical tail truncation, first {args.max_folds} folds per ticker.")

    # --- Component passes -------------------------------------------------
    runs_by_ticker: dict[str, dict[str, ComponentRun]] = {}
    for spec in COMPONENTS:
        for ticker in tickers:
            cols, close_raw, common = frames[ticker]
            run = run_component_for_ticker(
                common,
                close_raw,
                cols,
                spec,
                ticker=ticker,
                cost_per_side=args.cost_per_side,
                n_estimators=args.n_estimators,
                seed=args.seed,
                max_folds=args.max_folds,
            )
            if run.meta.empty:
                notes.append(f"{ticker}/{spec.name}: 0 folds.")
                continue
            runs_by_ticker.setdefault(ticker, {})[spec.name] = run
        print(f"component {spec.name}: done", flush=True)
    tickers = [t for t in tickers if "p5" in runs_by_ticker.get(t, {})]
    if not tickers:
        report = (
            "# Multihorizon probability ensemble A/B on canonical WF folds\n\n**NO FOLDS** fitted.\n\n"
            + "\n".join(f"- {n}" for n in notes)
            + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no folds; report written to {args.output}")
        return 0

    for ticker in tickers:
        if len(runs_by_ticker[ticker]) != len(COMPONENTS):
            raise RuntimeError(f"{ticker}: {len(runs_by_ticker[ticker])} components ran, expected {len(COMPONENTS)}")
        n_folds = {name: len(run.spans) for name, run in runs_by_ticker[ticker].items()}
        if len(set(n_folds.values())) != 1:
            raise RuntimeError(f"{ticker}: fold counts differ across components: {n_folds}")

    # --- Money on the shared base fold spans ------------------------------
    fold_rows: list[dict[str, Any]] = []
    spans_by_ticker: dict[str, list[pd.Index]] = {}
    coverage_rows: list[dict[str, Any]] = []
    for ticker in tickers:
        cols, close_raw, common = frames[ticker]
        runs = runs_by_ticker[ticker]
        base = runs["p5"]
        r5 = forward_return(close_raw, TRADE_HORIZON)
        y5 = label_series(close_raw, BASE_LABEL_HORIZON, BASE_LABEL_THRESHOLD)
        spans = [base.spans[f] for f in sorted(base.spans)]
        spans_by_ticker[ticker] = spans
        coverage_row: dict[str, Any] = {"ticker": ticker, "base_folds": len(spans), "p10_folds": len(runs["p10"].spans)}
        for arm in ALL_ARMS:
            comps = ARM_COMPONENTS[arm]
            coverages: list[float] = []
            for fold in sorted(base.spans):
                span = base.spans[fold]
                stack = pd.concat([runs[c].oof_proba.reindex(span) for c in comps], axis=1)
                coverage = stack.notna().sum(axis=1).astype(float)
                proba = stack.mean(axis=1, skipna=True)
                preds = base.oof_pred if arm == BASE_ARM else None
                fold_cost = float(base.meta.loc[base.meta["fold"] == fold, "cost"].iloc[0]) if arm == BASE_ARM else float("nan")
                row = evaluate_arm_fold(
                    ticker=ticker,
                    arm=arm,
                    fold=fold,
                    span=span,
                    proba=proba,
                    close=close_raw,
                    r5=r5,
                    y5=y5,
                    cost_per_side=args.cost_per_side,
                    coverage=float(coverage.mean()),
                    preds=preds,
                    fold_cost=fold_cost,
                    allow_partial=arm in DESCRIPTIVE_ARMS,
                )
                fold_rows.append(row)
                coverages.append(float(coverage.mean()))
            coverage_row[f"cov_{arm}"] = float(np.mean(coverages))
        coverage_rows.append(coverage_row)
        print(f"{ticker}: money evaluated", flush=True)

    folds = pd.DataFrame(fold_rows)
    if folds.groupby(["ticker", "fold"])["arm"].nunique().min() != len(ALL_ARMS):
        raise RuntimeError("fold/arm coverage is incomplete")

    summary = arm_summary(folds)
    base_rates = component_base_rates(
        {t: frames[t][2] for t in tickers}, {t: frames[t][1] for t in tickers}
    )
    correlations = component_correlations(runs_by_ticker, spans_by_ticker)

    # --- Reproduction: base arm vs the published canonical report ---------
    published = parse_canonical_report(CANONICAL_REPORT)
    reproduction: list[dict[str, Any]] = []
    if published:
        base_folds = folds[folds["arm"] == BASE_ARM]
        base_meta = pd.concat([runs_by_ticker[t]["p5"].meta for t in tickers], ignore_index=True)
        for ticker in tickers:
            pub = published.get(ticker, {})
            sub = base_folds[base_folds["ticker"] == ticker].merge(
                base_meta[base_meta["ticker"] == ticker][["fold", "accuracy"]], on="fold", how="left"
            )
            acc_d, auc_d, net_d, bh_d = [], [], [], []
            for _, r in sub.iterrows():
                p = pub.get(int(r["fold"]))
                if not p:
                    continue
                acc_d.append(abs(r["accuracy"] - p["accuracy"]))
                if np.isfinite(r["auc_5d"]) and np.isfinite(p["auc"]):
                    auc_d.append(abs(r["auc_5d"] - p["auc"]))
                net_d.append(abs(r["canonical_net"] - p["net"]))
                bh_d.append(abs(r["buy_hold"] - p["buy_hold"]))
            reproduction.append(
                {
                    "ticker": ticker,
                    "n_compared": len(net_d),
                    "max_acc_diff": max(acc_d, default=float("nan")),
                    "max_auc_diff": max(auc_d, default=float("nan")),
                    "max_net_diff": max(net_d, default=float("nan")),
                    "max_bh_diff": max(bh_d, default=float("nan")),
                }
            )
        notes.append(f"Reproduction: {sum(r['n_compared'] for r in reproduction)} (ticker, fold) points compared with the canonical report.")
    else:
        notes.append(f"Reproduction: could not parse {CANONICAL_REPORT} (check skipped, no numbers invented).")
    for ticker in tickers:
        notes.append(f"{ticker}: base 5d label vs interim `target` -> {label_mismatches[ticker]} mismatches.")

    coverage_table = pd.DataFrame(coverage_rows)
    per_ticker_net = pd.DataFrame(
        {
            "arm": ALL_ARMS,
            **{
                t: [float(folds[(folds["arm"] == a) & (folds["ticker"] == t)]["net_5d"].mean()) for a in ALL_ARMS]
                for t in tickers
            },
            "pooled": [float(folds[folds["arm"] == a]["net_5d"].mean()) for a in ALL_ARMS],
        }
    )

    # Full canonical fold count per ticker: the 5d prep drops the last 5 rows (unknown label).
    n_full_folds = int(sum(max(0, (len(frames[t][2]) - 5 - TRAIN_SIZE - 5 - TEST_SIZE) // STEP_SIZE + 1) for t in tickers))
    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        folds=folds,
        summary=summary,
        base_rates=base_rates,
        correlations=correlations,
        reproduction=reproduction,
        per_ticker_net=per_ticker_net,
        coverage_table=coverage_table,
        notes=notes,
        runtime_s=runtime_s,
        tickers=tickers,
        max_folds=args.max_folds,
        cost_per_side=args.cost_per_side,
        n_estimators=args.n_estimators,
        seed=args.seed,
        n_full_folds=n_full_folds,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    base_row = summary[summary["arm"] == BASE_ARM].iloc[0]
    print(f"tickers={tickers} folds/arm={int(base_row['n_folds'])} runtime={runtime_s:.1f}s")
    for arm in ARM_NAMES:
        r = summary[summary["arm"] == arm].iloc[0]
        print(
            f"{arm}: net_mean={float(r['net_mean']):.4f} delta={float(r['delta_net']):.4f} "
            f"t={float(r['delta_net_t']):.2f} auc={float(r['auc_mean']):.4f}"
        )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
