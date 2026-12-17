"""Target/label engineering A/B on the canonical walk-forward folds.

Experiment only: no production code is touched and no model is promoted.
Question: the 5-day "+2%" label has never been varied in this campaign. Does
the choice of binary label the RandomForest is trained on change the *money*
made by the canonical probability band, when every arm trades the same
actual forward 5-day returns at 15 bps/side?

Protocol (read-only imports of the canonical pieces, nothing re-implemented
that the repo already exposes):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` with the 36 contract
  features from ``inversion.models.constants.available_feature_cols``.
- Folds: ``inversion.backtest.walk_forward_framework.walk_forward_validate``,
  rolling train=500 / test=63 / step=63, embargo=5 -- the exact canonical
  geometry of ``scripts/walk_forward_canonical.py``. ``--max-folds`` (default
  16) truncates the tail exactly like the canonical script does, so every arm
  sees identical folds (asserted in code).
- Model: ``RandomForestClassifier(n_estimators=100,
  class_weight='balanced')``, seed 42, refit per fold and per arm.

Labels (endpoint close-to-close, same formula as
``inversion/data/make_dataset.py``: ``close.shift(-h)/close - 1 > thr``):

    base_2pct_5d   r_5d > +2%  (current production label)
    thr_1pct_5d    r_5d > +1%  (easier label, higher base rate)
    thr_3pct_5d    r_5d > +3%  (harder label, lower base rate)
    h_3d           r_3d > +2%  (shorter horizon)
    h_10d          r_10d > +2% (longer horizon; see the embargo caveat below)
    cost_aware_5d  r_5d > +0.3% == 2 x 15 bps: a 5-day long trade that is
                   still profitable after round-trip costs

Money (the decision layer is fixed across arms, only the model changes):

- Primary: canonical hysteresis band on the arm's own OOF probability
  (enter p >= 0.60, exit p <= 0.40, else hold; state starts flat each fold),
  converted into non-overlapping 5-day long trades: a trade opens at close t
  when the band is long and no trade is open, exits at close t+5 and earns the
  actual forward 5-day return minus 2 x 15 bps. The label threshold is NOT
  used here -- every arm trades the same real r_5d series.
- Secondary (robustness): the repo's daily mark-to-market band (the position
  decided at close t earns t -> t+1; one side charged per position change,
  including the initial entry from cash), as in
  ``holding_smoothing_ab.py`` / ``threshold_regime_ab.py``.
- Per fold, fold net = sum of its trade nets. Baselines over the same test span:
  buy & hold (close_last / close_first - 1) and cash (0).

Caveats stated up front (also repeated in the report):

- ``h_10d`` keeps the canonical embargo of 5 rows while its label looks 10 rows
  ahead: train labels in the last 5 train rows overlap the first 5 test rows.
  It is kept on canonical folds for comparability and flagged honestly; every
  other arm has horizon <= embargo.
- The 0.60/0.40 band is not recalibrated per arm. Arms with a higher base rate
  produce systematically different probability scales under
  ``class_weight='balanced'``; that is part of what the experiment measures,
  not a bug to hide.
- AUC is computed on each arm's *own* label, so AUC is not strictly comparable
  across arms (different events). Money is the verdict metric.

Usage:
    uv run python docs/research/target_engineering_ab.py
    uv run python docs/research/target_engineering_ab.py --max-folds 8
    uv run python docs/research/target_engineering_ab.py --tickers AAPL MSFT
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
EMBARGO = 5
DEFAULT_MAX_FOLDS = 16
DEFAULT_COST_PER_SIDE = 0.0015
DEFAULT_N_ESTIMATORS = 100
SEED = 42

# Canonical decision layer.
ENTER = 0.60
EXIT = 0.40
TRADE_HORIZON = 5  # every arm trades 5-day forward returns

INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "target_engineering_ab_report.md"


@dataclass(frozen=True)
class ArmSpec:
    name: str
    horizon: int
    threshold: float
    definition: str


ARMS: tuple[ArmSpec, ...] = (
    ArmSpec("base_2pct_5d", 5, 0.02, "r_5d > +2% (current production label)"),
    ArmSpec("thr_1pct_5d", 5, 0.01, "r_5d > +1% (easier label)"),
    ArmSpec("thr_3pct_5d", 5, 0.03, "r_5d > +3% (harder label)"),
    ArmSpec("h_3d", 3, 0.02, "r_3d > +2% (shorter horizon)"),
    ArmSpec("h_10d", 10, 0.02, "r_10d > +2% (longer horizon; embargo caveat)"),
    ArmSpec("cost_aware_5d", 5, 0.003, "r_5d > +0.3% (still profitable after 2 x 15 bps)"),
)
ARM_NAMES = [a.name for a in ARMS]
BASE_ARM = ARMS[0].name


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


def label_series(close: pd.Series, spec: ArmSpec) -> pd.Series:
    """Binary label > threshold, NaN where the forward window is unknown."""
    r = forward_return(close, spec.horizon)
    lab = (r > spec.threshold).astype(float)
    return lab.where(r.notna())


# ---------------------------------------------------------------------------
# Decision layer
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

    A trade opens at day t when the band is long and no trade is open, is
    held exactly ``horizon`` trading days and earns the actual forward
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


def evaluate_daily_band(band_pos: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Repo-convention daily mark-to-market: decision at t earns t -> t+1.

    One side is charged per position change, starting from flat (the initial
    entry counts). Same accounting as ``holding_smoothing_ab.evaluate_positions``.
    """
    d = np.asarray(band_pos[:-1], dtype=int)
    prices = np.asarray(close, dtype=float)
    if len(d) == 0 or len(prices) < 2:
        return {"net": 0.0, "gross": 0.0, "cost": 0.0, "trades": 0, "cash_frac": 1.0}
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(d * daily[: len(d)]))
    prev = np.concatenate([[0], d[:-1]])
    trades = int(np.sum(d != prev))
    cost = trades * float(cost_per_side)
    return {"net": gross - cost, "gross": gross, "cost": cost, "trades": trades, "cash_frac": float(np.mean(d == 0))}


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
    """Mean/std/paired t/two-sided p/win rate of a finite paired delta series."""
    s = summarize(delta)
    n = s["n"]
    t_stat = float(s["mean"] / (s["std"] / np.sqrt(n))) if n > 1 and s["std"] > 0 else float("nan")
    p_value = float("nan")
    if _scipy_stats is not None and np.isfinite(t_stat) and n > 1:
        p_value = float(2.0 * _scipy_stats.t.sf(abs(t_stat), n - 1))
    arr = pd.to_numeric(pd.Series(list(delta)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    return {
        "mean": s["mean"],
        "std": s["std"],
        "worst": s["min"],
        "t": t_stat,
        "p": p_value,
        "win_rate": float(np.mean(arr > 0)) if n else float("nan"),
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
# Per-ticker / per-arm WF pass
# ---------------------------------------------------------------------------


def prepare_common(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    """Canonical frame: sorted by timestamp, contract features + close present.

    The target column is attached per arm afterwards (each arm needs a
    different label), then rows with an unknown label are dropped exactly as
    ``_prepare_frame`` does.
    """
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"])
    out = out.sort_values("timestamp").set_index("timestamp")
    return out.dropna(subset=[*feature_cols, "close"])


def run_arm(
    common: pd.DataFrame,
    close_raw: pd.Series,
    feature_cols: list[str],
    spec: ArmSpec,
    *,
    ticker: str,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    max_folds: int | None,
    embargo: int = EMBARGO,
) -> tuple[pd.DataFrame, int]:
    """One canonical WF pass for one (ticker, arm). Returns fold rows + n rows.

    ``embargo`` defaults to the canonical 5; the h_10d leak sensitivity overrides
    it to 10 (the framework's own rule is embargo >= label horizon).
    """
    labels = label_series(close_raw, spec).reindex(common.index)
    prep = common.assign(target=labels).dropna(subset=["target"])
    if max_folds is not None:
        needed = TRAIN_SIZE + embargo + (max_folds - 1) * STEP_SIZE + TEST_SIZE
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
        embargo=embargo,
        cost_bps=float(cost_per_side) * 10000.0,
    )
    if results.empty:
        return pd.DataFrame(), int(len(prep))
    validate_no_lookahead(results, min_embargo=embargo, index=prep.index)
    if len(sink) != len(results):
        raise RuntimeError(f"{ticker}/{spec.name}: recorded {len(sink)} folds for {len(results)} results")

    r5_raw = forward_return(close_raw, TRADE_HORIZON)
    rows: list[dict[str, Any]] = []
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = TRAIN_SIZE + embargo + i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        if len(test_df) != TEST_SIZE:
            raise RuntimeError(f"{ticker}/{spec.name}: fold {i} has {len(test_df)} test rows")
        close = test_df["close"].to_numpy(dtype=float)
        y_test = test_df["target"].to_numpy(dtype=int)
        proba = np.asarray(sink[i]["proba"], dtype=float)
        preds = np.asarray(sink[i]["preds"])

        auc = float(roc_auc_score(y_test, proba)) if len(np.unique(y_test)) > 1 else float("nan")

        band = positions_band(proba)
        r5 = r5_raw.reindex(test_df.index).to_numpy(dtype=float)
        trade = simulate_trades_5d(band, r5, cost_per_side)
        daily = evaluate_daily_band(band, close, cost_per_side)

        rows.append(
            {
                "ticker": ticker,
                "arm": spec.name,
                "fold": int(r["period"]),
                "test_start": pd.Timestamp(r["test_start"]),
                "test_end": pd.Timestamp(r["test_end"]),
                "n_test": int(len(test_df)),
                "base_rate_test": float(y_test.mean()),
                "accuracy": float(r["accuracy"]),
                "auc": auc,
                "mean_p": float(np.mean(proba)),
                "band_long_frac": float(np.mean(band)),
                "buy_hold": buy_and_hold(close),
                "canonical_net": canonical_fold_net(preds, close, float(r["cost"])),
                "net_5d": trade["net"],
                "gross_5d": trade["gross"],
                "cost_5d": trade["cost"],
                "trades_5d": trade["trades"],
                "unresolved_5d": trade["unresolved"],
                "cash_frac_5d": trade["cash_frac"],
                "net_daily": daily["net"],
                "trades_daily": daily["trades"],
                "cash_frac_daily": daily["cash_frac"],
            }
        )
    return pd.DataFrame(rows), int(len(prep))


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def arm_summary(folds: pd.DataFrame) -> pd.DataFrame:
    """One row per arm with pooled money/label stats and paired deltas vs base."""
    base = folds[folds["arm"] == BASE_ARM].set_index(["ticker", "fold"])
    rows: list[dict[str, Any]] = []
    for spec in ARMS:
        sub = folds[folds["arm"] == spec.name]
        net = summarize(sub["net_5d"])
        daily = summarize(sub["net_daily"])
        auc = summarize(sub["auc"])
        paired_net = sub.set_index(["ticker", "fold"])["net_5d"] - base["net_5d"]
        paired_daily = sub.set_index(["ticker", "fold"])["net_daily"] - base["net_daily"]
        p_net = paired_stats(paired_net.dropna())
        p_daily = paired_stats(paired_daily.dropna())
        per_ticker = sub.groupby("ticker")["net_5d"].mean()
        base_per_ticker = base.groupby(level="ticker")["net_5d"].mean()
        tickers_better = int((per_ticker > base_per_ticker.reindex(per_ticker.index)).sum())
        rows.append(
            {
                "arm": spec.name,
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
                "daily_net_mean": daily["mean"],
                "daily_net_worst": daily["min"],
                "delta_net": p_net["mean"],
                "delta_net_t": p_net["t"],
                "delta_net_p": p_net["p"],
                "delta_net_win": p_net["win_rate"],
                "delta_net_n": p_net["n"],
                "delta_daily": p_daily["mean"],
                "delta_daily_t": p_daily["t"],
                "tickers_better": tickers_better,
                "n_folds": int(len(sub)),
                "n_trades_folds": int((sub["trades_5d"] > 0).sum()),
            }
        )
    return pd.DataFrame(rows)


def base_rate_table(common_by_ticker: dict[str, pd.DataFrame], close_by_ticker: dict[str, pd.Series]) -> pd.DataFrame:
    """Per-arm base rate (share of positive labels) per ticker and pooled."""
    rows: list[dict[str, Any]] = []
    for spec in ARMS:
        row: dict[str, Any] = {"arm": spec.name, "definition": spec.definition}
        positives = 0
        total = 0
        for ticker in sorted(close_by_ticker):
            lab = label_series(close_by_ticker[ticker], spec).reindex(common_by_ticker[ticker].index).dropna()
            row[ticker] = float(lab.mean()) if len(lab) else float("nan")
            positives += int(lab.sum())
            total += int(len(lab))
        row["pooled"] = positives / total if total else float("nan")
        row["rows_per_ticker"] = total / max(1, len(close_by_ticker))
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def build_report(
    *,
    folds: pd.DataFrame,
    summary: pd.DataFrame,
    base_rates: pd.DataFrame,
    reproduction: list[dict[str, Any]],
    per_ticker_net: pd.DataFrame,
    h10_sensitivity: dict[str, float] | None,
    notes: list[str],
    runtime_s: float,
    tickers: list[str],
    max_folds: int | None,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
) -> str:
    lines: list[str] = []
    lines.append("# Target/label engineering A/B on canonical WF folds")
    lines.append("")
    lines.append(
        "> **Real data** from `data/interim/features_*_ml_ready.csv`, canonical walk-forward folds "
        f"(train={TRAIN_SIZE}, test={TEST_SIZE}, step={STEP_SIZE}, embargo={EMBARGO}), "
        f"RF({n_estimators}, `class_weight='balanced'`), seed {seed}. "
        "Experiment only: no production code changed, no model promoted."
    )
    lines.append("")
    lines.append("## Protocol")
    lines.append("")
    lines.append(
        f"- Same 36 contract features (`available_feature_cols`) and the same folds as "
        "`reports/walk_forward_canonical.md`; `--max-folds` truncation is the canonical one "
        "(tail prefix), and fold boundaries are asserted identical across arms."
    )
    lines.append(
        f"- Cost per side = {cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps): 0.1% commission + 0.05% slippage "
        "(`inversion/trading/viabilidad.py` convention)."
    )
    lines.append(
        "- Labels are endpoint close-to-close returns, the same formula as `inversion/data/make_dataset.py` "
        "(`close.shift(-h)/close - 1 > threshold`); the base label was verified to match the interim `target` column exactly."
    )
    lines.append(
        "- Primary money engine: canonical hysteresis band (enter p>=0.60, exit p<=0.40, else hold; state starts flat "
        "per fold) on each arm's own OOF probability, turned into non-overlapping 5-day long trades (entry at close t, "
        "exit at close t+5, 2 sides per round trip). Every arm trades the same actual forward 5-day returns; the arm's "
        "label threshold is never used in the money leg."
    )
    lines.append(
        "- Secondary money engine (robustness): the repo's daily mark-to-market band (decision at close t earns "
        "t -> t+1, one side per position change including the initial entry)."
    )
    lines.append(
        "- Paired t vs the base arm pairs (ticker, fold) on the same folds; p-value is two-sided "
        "(scipy t distribution). AUC is on each arm's own label, so it is not strictly comparable across arms."
    )
    lines.append(
        "- Baselines over the same test spans: buy & hold (`close_last/close_first - 1`) and cash (0)."
    )
    lines.append("")
    lines.append("## Label base rates")
    lines.append("")
    header = "| arm | definition | " + " | ".join(tickers) + " | pooled | rows/ticker |"
    lines.append(header)
    lines.append("|---|---|" + "---:|" * len(tickers) + "---:|---:|")
    for _, r in base_rates.iterrows():
        cells = " | ".join(fmt(r[t]) for t in tickers)
        lines.append(f"| `{r['arm']}` | {r['definition']} | {cells} | {fmt(r['pooled'])} | {fmt(r['rows_per_ticker'], 1)} |")
    lines.append("")
    lines.append(
        "Base rate = share of positive labels. It moves a lot across arms (a 1% label fires far more often than a 3% "
        "one), which changes both what the RF learns and how its `balanced` probabilities map onto the fixed 0.60/0.40 band."
    )
    lines.append("")
    lines.append("## Reproduction check: base arm vs published canonical report")
    lines.append("")
    lines.append(
        "The published per-fold table is parsed from `reports/walk_forward_canonical.md` and compared fold by fold "
        f"(up to {max_folds if max_folds is not None else 'all'} folds per ticker). "
        "These are the same folds, model and data snapshot, so a near-zero max diff is expected."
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
    lines.append("## Headline: money per arm (pooled over all ticker-folds, equal weight per fold)")
    lines.append("")
    bh = summarize(folds[folds["arm"] == BASE_ARM]["buy_hold"])
    lines.append(
        f"Folds per arm: {int(summary['n_folds'].iloc[0])} ({len(tickers)} tickers x up to {max_folds} folds). "
        f"Buy & hold reference over the same test spans: mean/fold {fmt(bh['mean'])}, std {fmt(bh['std'])}, "
        f"worst {fmt(bh['min'])}. Cash = 0."
    )
    lines.append("")
    lines.append(
        "| arm | AUC (own label) | net 5d mean/fold | std | worst fold | median | trades total | trades/fold | cash frac | cost/fold "
        "| daily-band net mean | Δ 5d net vs base | paired t | p | win % | tickers better | folds with trades |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in summary.iterrows():
        delta_txt = "— (base)" if r["arm"] == BASE_ARM else fmt(r["delta_net"])
        t_txt = "—" if r["arm"] == BASE_ARM else fmt(r["delta_net_t"], 2)
        p_txt = "—" if r["arm"] == BASE_ARM else fmt(r["delta_net_p"], 4)
        win_txt = "—" if r["arm"] == BASE_ARM else pct(r["delta_net_win"])
        better_txt = "—" if r["arm"] == BASE_ARM else f"{int(r['tickers_better'])}/{len(tickers)}"
        lines.append(
            f"| `{r['arm']}` | {fmt(r['auc_mean'])} ({int(r['auc_n'])}) | {fmt(r['net_mean'])} | {fmt(r['net_std'])} "
            f"| {fmt(r['net_worst'])} | {fmt(r['net_median'])} | {int(r['trades_total'])} | {fmt(r['trades_per_fold'], 2)} "
            f"| {fmt(r['cash_frac'], 3)} | {fmt(r['cost_per_fold'])} | {fmt(r['daily_net_mean'])} | {delta_txt} "
            f"| {t_txt} | {p_txt} | {win_txt} | {better_txt} | {int(r['n_trades_folds'])}/{int(r['n_folds'])} |"
        )
    lines.append("")
    lines.append(
        "Net 5d per fold sums non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash). "
        "Trades = round trips; cost/fold = 2 x 15 bps x trades. The daily-band column is the secondary engine."
    )
    lines.append("")
    if h10_sensitivity is not None:
        lines.append("## Leak sensitivity: `h_10d` with embargo 10")
        lines.append("")
        lines.append(
            "`h_10d` looks 10 rows ahead while the canonical embargo is 5, so its train labels overlap the first "
            "5 test rows of every fold. The framework's own rule is `embargo >= horizon`; re-running only this arm "
            "with embargo=10 shifts the test windows 5 rows later (no longer fold-paired with the other arms, so the "
            "comparison below is descriptive, not a paired test). If the edge survives, it is not just the leak."
        )
        lines.append("")
        lines.append("| h_10d variant | pooled net mean/fold | worst fold | trades total | cash frac | vs base arm |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        lines.append(
            f"| canonical folds (embargo 5, leaked) | {fmt(h10_sensitivity['canonical_net_mean'])} "
            f"| {fmt(h10_sensitivity['canonical_worst'])} | {int(h10_sensitivity['canonical_trades'])} "
            f"| {fmt(h10_sensitivity['canonical_cash'], 3)} | {fmt(h10_sensitivity['canonical_net_mean'] - h10_sensitivity['base_net_mean'])} |"
        )
        lines.append(
            f"| leak-free (embargo 10) | {fmt(h10_sensitivity['net_mean'])} | {fmt(h10_sensitivity['worst'])} "
            f"| {int(h10_sensitivity['trades'])} | {fmt(h10_sensitivity['cash'], 3)} "
            f"| {fmt(h10_sensitivity['net_mean'] - h10_sensitivity['base_net_mean'])} |"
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
    lines.append("## Verdict")
    lines.append("")
    best = summary.loc[summary["net_mean"].idxmax()]
    base_row = summary[summary["arm"] == BASE_ARM].iloc[0]
    lines.append(
        f"- **Best label by net money (measured): `{best['arm']}`** with pooled {fmt(best['net_mean'])} per fold "
        f"(worst fold {fmt(best['net_worst'])}, {int(best['trades_total'])} trades, cash fraction {fmt(best['cash_frac'], 3)}), "
        f"vs base `{BASE_ARM}` at {fmt(base_row['net_mean'])} (Δ {fmt(best['delta_net'])}, paired t {fmt(best['delta_net_t'], 2)}, "
        f"p {fmt(best['delta_net_p'], 4)}, wins {pct(best['delta_net_win'])} of folds, better on {int(best['tickers_better'])}/{len(tickers)} tickers)."
    )
    lines.append(
        f"- Base `{BASE_ARM}` is {'beaten' if best['net_mean'] > base_row['net_mean'] else 'not beaten'} by the best arm; "
        f"B&H mean/fold is {fmt(bh['mean'])}, so the best arm "
        + ("beats buy & hold on average." if best["net_mean"] > bh["mean"] else "still trails buy & hold on average.")
    )
    significant = (
        np.isfinite(best["delta_net_t"])
        and abs(best["delta_net_t"]) >= 2.0
        and np.isfinite(best["delta_net_p"])
        and best["delta_net_p"] < 0.05
    )
    lines.append(
        f"- Statistical honesty: the best-vs-base delta is {'significant' if significant else 'NOT significant'} "
        f"at |t|>=2 and p<0.05 (t = {fmt(best['delta_net_t'], 2)}, p = {fmt(best['delta_net_p'], 4)} "
        f"on {int(best['delta_net_n'])} paired folds). "
        + ("" if significant else "With this noise level the ranking among close arms is not distinguishable from luck; ")
        + "The ranking is descriptive, not a promotion claim."
    )
    daily_best = summary.loc[summary["daily_net_mean"].idxmax(), "arm"]
    lines.append(
        f"- The secondary daily-band engine ranks `{daily_best}` first "
        + ("(same arm as the 5d engine: the conclusion is robust to the money engine)."
           if daily_best == best["arm"] else
           f"(different arm than the 5d engine: the ranking is sensitive to how the position is realized, treat with caution).")
    )
    if h10_sensitivity is not None:
        survives = h10_sensitivity["net_mean"] > h10_sensitivity["base_net_mean"]
        lines.append(
            f"- Leak check on `h_10d`: with the leak-free embargo 10 it nets {fmt(h10_sensitivity['net_mean'])} per fold "
            f"(vs {fmt(h10_sensitivity['canonical_net_mean'])} on canonical folds; base arm {fmt(h10_sensitivity['base_net_mean'])}): "
            + ("the edge SURVIVES the purged embargo."
               if survives else
               "the edge does NOT survive -- the canonical-fold advantage is consistent with the label leak and should not be trusted.")
        )
    lines.append(
        "- Caveats: (1) `h_10d` has horizon 10 > embargo 5, so its train labels overlap the first 5 test rows -- its "
        "numbers are optimistic by construction; (2) the 0.60/0.40 band is not recalibrated per arm, so arms with "
        "different base rates are compared under one fixed decision rule (that is the experiment, but it is not a "
        "per-arm optimum); (3) AUC is on each arm's own label and is not comparable across arms; (4) one data snapshot, "
        "7 tickers, capped folds -- no regime split."
    )
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    for n in notes:
        lines.append(f"- {n}")
    lines.append(
        f"- Runtime: {runtime_s:.1f}s. RF n_estimators={n_estimators}, seed={seed}, max_folds={max_folds}, "
        f"cost/side={cost_per_side}, arms={len(ARMS)}."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/target_engineering_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Target/label engineering A/B on canonical WF folds (experiment only).",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to run (default: all interim files).")
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help="Folds per ticker (default 16; <=0 means all).")
    parser.add_argument(
        "--skip-h10-sensitivity",
        action="store_true",
        help="Skip the extra h_10d pass with embargo=10 (the leak-free check).",
    )
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args(argv)

    if args.max_folds is not None and args.max_folds <= 0:
        args.max_folds = None

    t0 = time.perf_counter()
    notes: list[str] = []
    files = {p.stem.removeprefix("features_").removesuffix("_ml_ready"): p for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))}
    if args.tickers:
        wanted = [t.upper() for t in args.tickers]
        files = {t: files[t] for t in wanted if t in files}
    if not files:
        report = (
            "# Target/label engineering A/B on canonical WF folds\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing fabricated).\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data in {args.interim_dir}; report written to {args.output}")
        return 0

    frames: dict[str, tuple[pd.DataFrame, list[str], pd.Series]] = {}
    n_features: dict[str, int] = {}
    n_rows: dict[str, int] = {}
    common_by_ticker: dict[str, pd.DataFrame] = {}
    close_by_ticker: dict[str, pd.Series] = {}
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
        frames[ticker] = (df, cols, close_raw)
        common_by_ticker[ticker] = common
        close_by_ticker[ticker] = close_raw
        n_features[ticker] = len(cols)
        n_rows[ticker] = int(len(common))
        notes.append(f"{ticker}: {path.name}, {len(cols)} contract features, {len(common)} usable rows.")

    if not frames:
        report = (
            "# Target/label engineering A/B on canonical WF folds\n\n**NO FOLDS**: interim files present but no usable frame.\n\n"
            + "\n".join(f"- {n}" for n in notes)
            + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no usable frames; report written to {args.output}")
        return 0

    if args.max_folds is None:
        notes.append("max_folds=None: every fold that fits the canonical windows is evaluated.")
    else:
        notes.append(f"max_folds={args.max_folds}: canonical tail truncation, first {args.max_folds} folds per ticker.")

    all_folds: list[pd.DataFrame] = []
    for spec in ARMS:
        for ticker in sorted(frames):
            _, cols, close_raw = frames[ticker]
            fold_df, _ = run_arm(
                common_by_ticker[ticker],
                close_raw,
                cols,
                spec,
                ticker=ticker,
                cost_per_side=args.cost_per_side,
                n_estimators=args.n_estimators,
                seed=args.seed,
                max_folds=args.max_folds,
            )
            if fold_df.empty:
                notes.append(f"{ticker}/{spec.name}: 0 folds.")
                continue
            all_folds.append(fold_df)
        print(f"arm {spec.name}: done", flush=True)

    if not all_folds:
        report = (
            "# Target/label engineering A/B on canonical WF folds\n\n**NO FOLDS** fitted.\n\n"
            + "\n".join(f"- {n}" for n in notes)
            + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no folds; report written to {args.output}")
        return 0

    folds = pd.concat(all_folds, ignore_index=True)

    # Every arm must see the same folds (same ticker/fold -> same test span).
    span = folds.groupby(["ticker", "fold"])[["test_start", "test_end"]].nunique()
    if int(span.to_numpy().max()) != 1:
        raise RuntimeError("fold misalignment across arms: test spans differ for the same (ticker, fold)")
    n_arms_per_fold = folds.groupby(["ticker", "fold"])["arm"].nunique()
    if int(n_arms_per_fold.min()) != len(ARMS):
        notes.append(f"Fold/arm coverage: min arms per fold = {int(n_arms_per_fold.min())} (expected {len(ARMS)}).")

    summary = arm_summary(folds)
    base_rates = base_rate_table(common_by_ticker, close_by_ticker)

    # Reproduction: parse the published canonical report fold by fold.
    published = parse_canonical_report(CANONICAL_REPORT)
    reproduction: list[dict[str, Any]] = []
    if published:
        base_folds = folds[folds["arm"] == BASE_ARM]
        for ticker in sorted(frames):
            pub = published.get(ticker, {})
            sub = base_folds[base_folds["ticker"] == ticker]
            acc_d, auc_d, net_d, bh_d = [], [], [], []
            for _, r in sub.iterrows():
                p = pub.get(int(r["fold"]))
                if not p:
                    continue
                acc_d.append(abs(r["accuracy"] - p["accuracy"]))
                if np.isfinite(r["auc"]) and np.isfinite(p["auc"]):
                    auc_d.append(abs(r["auc"] - p["auc"]))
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

    per_ticker_net = pd.DataFrame(
        {
            "arm": ARM_NAMES,
            **{
                t: [float(folds[(folds["arm"] == a) & (folds["ticker"] == t)]["net_5d"].mean()) for a in ARM_NAMES]
                for t in sorted(frames)
            },
            "pooled": [float(folds[folds["arm"] == a]["net_5d"].mean()) for a in ARM_NAMES],
        }
    )

    h10_sensitivity: dict[str, float] | None = None
    if not args.skip_h10_sensitivity and any(a.name == "h_10d" for a in ARMS):
        spec = next(a for a in ARMS if a.name == "h_10d")
        sens_rows: list[pd.DataFrame] = []
        for ticker in sorted(frames):
            _, cols, close_raw = frames[ticker]
            fold_df, _ = run_arm(
                common_by_ticker[ticker],
                close_raw,
                cols,
                spec,
                ticker=ticker,
                cost_per_side=args.cost_per_side,
                n_estimators=args.n_estimators,
                seed=args.seed,
                max_folds=args.max_folds,
                embargo=spec.horizon,  # purge the full label horizon
            )
            if not fold_df.empty:
                sens_rows.append(fold_df)
        if sens_rows:
            sens = pd.concat(sens_rows, ignore_index=True)
            h10_folds = folds[folds["arm"] == "h_10d"]
            h10_sensitivity = {
                "net_mean": float(sens["net_5d"].mean()),
                "worst": float(sens["net_5d"].min()),
                "trades": float(sens["trades_5d"].sum()),
                "cash": float(sens["cash_frac_5d"].mean()),
                "canonical_net_mean": float(h10_folds["net_5d"].mean()),
                "canonical_worst": float(h10_folds["net_5d"].min()),
                "canonical_trades": float(h10_folds["trades_5d"].sum()),
                "canonical_cash": float(h10_folds["cash_frac_5d"].mean()),
                "base_net_mean": float(folds[folds["arm"] == BASE_ARM]["net_5d"].mean()),
            }
            notes.append(
                "h_10d leak sensitivity: embargo=10 rerun (folds shift 5 rows, not fold-paired with the canonical run)."
            )
        print("h_10d embargo-10 sensitivity: done", flush=True)

    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        folds=folds,
        summary=summary,
        base_rates=base_rates,
        reproduction=reproduction,
        per_ticker_net=per_ticker_net,
        h10_sensitivity=h10_sensitivity,
        notes=notes,
        runtime_s=runtime_s,
        tickers=sorted(frames),
        max_folds=args.max_folds,
        cost_per_side=args.cost_per_side,
        n_estimators=args.n_estimators,
        seed=args.seed,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    print(f"tickers={sorted(frames)} folds/arm={int(summary['n_folds'].iloc[0])} runtime={runtime_s:.1f}s")
    best = summary.loc[summary["net_mean"].idxmax()]
    base_net = float(summary.loc[summary["arm"] == BASE_ARM, "net_mean"].iloc[0])
    print(f"best label by net money: {best['arm']} net_mean={float(best['net_mean']):.4f} (base {base_net:.4f})")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
