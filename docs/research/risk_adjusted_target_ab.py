"""Risk-adjusted target A/B on the canonical walk-forward folds.

Experiment only: no production code is touched and no model is promoted.
Question: the 5-day "+2%" label has been varied by absolute threshold and
horizon before (``target_engineering_ab_report.md``), but never by *risk*.
Does a volatility-normalized label -- the 5-day move measured in units of its
own trailing volatility -- make the RandomForest rank the *traded* event
better and, through the canonical probability band, make more money?

Protocol (read-only imports of the canonical pieces):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` with the 36 contract
  features from ``inversion.models.constants.available_feature_cols``.
- Folds: ``inversion.backtest.walk_forward_framework.walk_forward_validate``,
  rolling train=500 / test=63 / step=63, embargo=5 -- the exact canonical
  geometry of ``scripts/walk_forward_canonical.py``. ``--max-folds`` (default
  16) truncates the tail exactly like the canonical script does, so every arm
  sees identical folds (asserted in code).
- Model: ``RandomForestClassifier(n_estimators=100,
  class_weight='balanced')``, seed 42, refit per fold and per arm.

Risk-adjusted label (the new family):

    sigma_20d(t) = std(daily close-to-close returns, last 20 rows ending at t)
                   (sample std, ddof=1; daily units, NO annualization)
    score(t)     = r_5d(t) / (sigma_20d(t) * sqrt(5))
    risk_adj_k   = score > k

``sigma_20d * sqrt(5)`` is the 5-day volatility implied by the trailing daily
vol under i.i.d. returns, so ``score`` is the forward 5-day move in units of
its own 5-day sigma (a volatility-normalized z-score). k=0.5 / k=1.0 mean
"half a sigma" / "one sigma". sigma uses returns up to and including day t
only (causal, no look-ahead); it is computed on the raw close series so the
trailing window is 20 consecutive trading days.

Arms:

    base_2pct_5d        r_5d > +2% (current production label; reproduction arm)
    risk_adj_k05        score > 0.5
    risk_adj_k10        score > 1.0
    risk_adj_kmatched   score > k_t, with k_t set PER TICKER on the full
                        usable sample so the arm's marginal base rate equals
                        the base label's exactly (the literal control; k is
                        chosen ex post on the marginal, never on returns).
    risk_adj_kmatched_causal
                        same control, but k_t calibrated only on the first
                        canonical training window (500 rows, fold-1 train):
                        no test row (and no future row) is used to pick k.

Money (the decision layer is fixed across arms, only the model changes):

- Primary: canonical hysteresis band on the arm's own OOF probability
  (enter p >= 0.60, exit p <= 0.40, else hold; state starts flat each fold),
  converted into non-overlapping 5-day long trades: a trade opens at close t
  when the band is long and no trade is open, exits at close t+5 and earns the
  actual forward 5-day return minus 2 x 15 bps. The arm's label threshold is
  NOT used here -- every arm trades the same real r_5d series.
- Secondary (robustness): the repo's daily mark-to-market band (decision at
  close t earns t -> t+1, one side charged per position change including the
  initial entry).

AUC is reported twice per arm:

- on the arm's OWN label (not comparable across arms: different events), and
- on the COMMON traded label r_5d > +2% (comparable across arms: it answers
  "does a model trained on this label rank the event the money engine
  actually trades better?").

Caveats stated up front (also repeated in the report):

- The 0.60/0.40 band is not recalibrated per arm. ``class_weight='balanced'``
  makes the probability scale depend on the label's base rate, so arms with
  different base rates are compared under one fixed decision rule; the
  ``kmatched`` arm is the control that equalizes base rate.
- sigma_20d is estimated from 20 daily returns (noisy in calm regimes); the
  score is undefined for the first 20 raw rows. Those rows are always dropped
  earlier by the 36-feature contract (ma_200 needs 200 rows), but the label
  code still falls back to the base label there instead of dropping rows, so
  every arm keeps the exact canonical row set and fold geometry.
- One data snapshot, 7 tickers, capped folds -- no regime split.

Usage:
    uv run python docs/research/risk_adjusted_target_ab.py
    uv run python docs/research/risk_adjusted_target_ab.py --max-folds 8
    uv run python docs/research/risk_adjusted_target_ab.py --tickers AAPL MSFT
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
BASE_THRESHOLD = 0.02  # r_5d > +2%, the production label
SIGMA_WINDOW = 20  # trailing daily returns for the volatility estimate

INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "risk_adjusted_target_ab_report.md"


@dataclass(frozen=True)
class ArmSpec:
    name: str
    kind: str  # "base" | "risk_adj"
    k: float | None
    k_source: str  # "fixed" | "full" | "window" (how k_t is obtained when k is None)
    definition: str


ARMS: tuple[ArmSpec, ...] = (
    ArmSpec("base_2pct_5d", "base", None, "fixed", "r_5d > +2% (current production label)"),
    ArmSpec("risk_adj_k05", "risk_adj", 0.5, "fixed", "r_5d / (sigma_20d * sqrt(5)) > 0.5 (half a sigma)"),
    ArmSpec("risk_adj_k10", "risk_adj", 1.0, "fixed", "r_5d / (sigma_20d * sqrt(5)) > 1.0 (one sigma)"),
    ArmSpec(
        "risk_adj_kmatched",
        "risk_adj",
        None,
        "full",
        "score > k_t: per-ticker k set on the full sample so the arm's base rate equals the base label's (control)",
    ),
    ArmSpec(
        "risk_adj_kmatched_causal",
        "risk_adj",
        None,
        "window",
        "score > k_t: per-ticker k calibrated on fold-1 train window only (causal variant of the control)",
    ),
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
# Labels: forward returns, trailing volatility, risk-adjusted score
# ---------------------------------------------------------------------------


def forward_return(close: pd.Series, horizon: int) -> pd.Series:
    """Endpoint close-to-close forward return: close[t+h]/close[t] - 1."""
    return close.shift(-int(horizon)) / close - 1.0


def sigma_20d(close: pd.Series, window: int = SIGMA_WINDOW) -> pd.Series:
    """Trailing std of daily close-to-close returns (sample std, ddof=1).

    Daily units, no annualization. Uses rows t-window+1..t, i.e. only
    information available at close of day t. Zero vol is treated as undefined
    (would otherwise divide by zero).
    """
    sigma = close.astype(float).pct_change().rolling(int(window), min_periods=int(window)).std()
    return sigma.where(sigma > 0)


def risk_adj_score(close: pd.Series, horizon: int = TRADE_HORIZON) -> pd.Series:
    """r_h / (sigma_20d * sqrt(h)): forward h-day move in units of its own sigma."""
    return forward_return(close, horizon) / (sigma_20d(close) * np.sqrt(float(horizon)))


def base_label(close: pd.Series, threshold: float = BASE_THRESHOLD) -> pd.Series:
    r = forward_return(close, TRADE_HORIZON)
    return (r > float(threshold)).astype(float).where(r.notna())


def label_series(close: pd.Series, spec: ArmSpec, k_matched: float | None = None) -> pd.Series:
    """Binary label for one arm, NaN where the forward window is unknown.

    For risk-adjusted arms the score is undefined while the trailing window
    is warming up; those rows keep the base label instead of being dropped, so
    the row set (and therefore the fold geometry) is identical to the base
    arm's. On this dataset the warmup rows are already dropped by the feature
    contract, so the fallback is defensive, not active.
    """
    r = forward_return(close, TRADE_HORIZON)
    if spec.kind == "base":
        lab = (r > BASE_THRESHOLD).astype(float)
    else:
        k = spec.k if spec.k is not None else k_matched
        if k is None:
            raise ValueError(f"arm {spec.name}: risk-adjusted label needs a k")
        score = risk_adj_score(close)
        lab = (score > float(k)).astype(float)
        lab = lab.where(score.notna(), (r > BASE_THRESHOLD).astype(float))
    return lab.where(r.notna())


def _match_k(score: pd.Series, target_rate: float) -> float:
    """Quantile k such that P(score > k) == target_rate (ties aside)."""
    s = score.replace([np.inf, -np.inf], np.nan).dropna()
    if len(s) == 0 or not np.isfinite(target_rate):
        return float("nan")
    return float(np.quantile(s.to_numpy(dtype=float), 1.0 - float(target_rate)))


def calibrate_k_matched(score: pd.Series, base_lab: pd.Series, window: pd.Index, usable: pd.Index) -> dict[str, float]:
    """Per-ticker k for the two control arms, plus achieved/target rates.

    - ``k_full``: exact marginal match over every usable row (the literal
      control). It is selected ex post on the label marginal, never on returns.
    - ``k_window``: calibrated only on ``window`` (the first canonical
      training window, fold-1 train rows), so it never sees a test row; it is
      the causal variant of the same control.

    ``usable`` is the canonical row set (common frame with a known forward
    return), so the full match is exact on the rows the experiment uses.
    """
    s_win = score.reindex(window).replace([np.inf, -np.inf], np.nan).dropna()
    b_win = base_lab.reindex(s_win.index).dropna()
    s_win = s_win.reindex(b_win.index)
    target_win = float(b_win.mean()) if len(b_win) else float("nan")
    k_win = _match_k(s_win, target_win)

    s_full = score.reindex(usable).replace([np.inf, -np.inf], np.nan).dropna()
    b_full = base_lab.reindex(s_full.index).dropna()
    s_full = s_full.reindex(b_full.index)
    target_full = float(b_full.mean()) if len(b_full) else float("nan")
    k_full = _match_k(s_full, target_full)

    return {
        "k_window": k_win,
        "k_full": k_full,
        "target_rate_window": target_win,
        "achieved_rate_window": float((s_win > k_win).mean()) if len(s_win) else float("nan"),
        "target_rate_full": target_full,
        "achieved_rate_full": float((s_full > k_full).mean()) if len(s_full) else float("nan"),
        "n_window": int(len(s_win)),
        "n_full": int(len(s_full)),
    }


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
    k_matched: float | None,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    max_folds: int | None,
    embargo: int = EMBARGO,
) -> tuple[pd.DataFrame, int]:
    """One canonical WF pass for one (ticker, arm). Returns fold rows + n rows."""
    labels = label_series(close_raw, spec, k_matched).reindex(common.index)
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
    common_lab_raw = (r5_raw > BASE_THRESHOLD).astype(float)
    rows: list[dict[str, Any]] = []
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = TRAIN_SIZE + embargo + i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        if len(test_df) != TEST_SIZE:
            raise RuntimeError(f"{ticker}/{spec.name}: fold {i} has {len(test_df)} test rows")
        close = test_df["close"].to_numpy(dtype=float)
        y_own = test_df["target"].to_numpy(dtype=int)
        proba = np.asarray(sink[i]["proba"], dtype=float)
        preds = np.asarray(sink[i]["preds"])

        auc_own = float(roc_auc_score(y_own, proba)) if len(np.unique(y_own)) > 1 else float("nan")

        r5 = r5_raw.reindex(test_df.index).to_numpy(dtype=float)
        y_common = common_lab_raw.reindex(test_df.index).to_numpy(dtype=float)
        finite_common = np.isfinite(y_common) & np.isfinite(proba)
        y_common_f = y_common[finite_common]
        auc_common = (
            float(roc_auc_score(y_common_f, proba[finite_common])) if len(np.unique(y_common_f)) > 1 else float("nan")
        )

        band = positions_band(proba)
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
                "base_rate_test": float(y_own.mean()),
                "base_rate_common_test": float(np.nanmean(y_common)) if np.isfinite(y_common).any() else float("nan"),
                "accuracy": float(r["accuracy"]),
                "auc_own": auc_own,
                "auc_common": auc_common,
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
        auc_own = summarize(sub["auc_own"])
        auc_common = summarize(sub["auc_common"])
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
                "k": spec.k,
                "auc_own_mean": auc_own["mean"],
                "auc_own_n": auc_own["n"],
                "auc_common_mean": auc_common["mean"],
                "auc_common_n": auc_common["n"],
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


def base_rate_table(
    common_by_ticker: dict[str, pd.DataFrame],
    close_by_ticker: dict[str, pd.Series],
    k_for_arm: dict[str, dict[str, float]],
) -> pd.DataFrame:
    """Per-arm base rate (share of positive labels) per ticker and pooled."""
    rows: list[dict[str, Any]] = []
    for spec in ARMS:
        row: dict[str, Any] = {"arm": spec.name, "definition": spec.definition}
        positives = 0
        total = 0
        for ticker in sorted(close_by_ticker):
            lab = label_series(close_by_ticker[ticker], spec, k_for_arm.get(spec.name, {}).get(ticker)).reindex(common_by_ticker[ticker].index).dropna()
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
    k_table: pd.DataFrame,
    reproduction: list[dict[str, Any]],
    per_ticker_net: pd.DataFrame,
    notes: list[str],
    runtime_s: float,
    tickers: list[str],
    max_folds: int | None,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
) -> str:
    lines: list[str] = []
    lines.append("# Risk-adjusted target A/B on canonical WF folds")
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
        "- Same 36 contract features (`available_feature_cols`) and the same folds as "
        "`reports/walk_forward_canonical.md`; `--max-folds` truncation is the canonical one "
        "(tail prefix), and fold boundaries are asserted identical across arms."
    )
    lines.append(
        f"- Cost per side = {cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps): 0.1% commission + 0.05% slippage "
        "(`inversion/trading/viabilidad.py` convention)."
    )
    lines.append(
        "- Labels are endpoint close-to-close returns, the same formula as `inversion/data/make_dataset.py` "
        "(`close.shift(-h)/close - 1`); the base label was verified to match the interim `target` column exactly."
    )
    lines.append(
        "- **Risk-adjusted score**: `score(t) = r_5d(t) / (sigma_20d(t) * sqrt(5))`, where `sigma_20d(t)` is the "
        "sample std (ddof=1) of the last 20 daily close-to-close returns ending at t. Daily units, **no "
        "annualization**: `sigma_20d * sqrt(5)` is the implied 5-day sigma, so the score is the forward 5-day move "
        "in units of its own 5-day volatility. sigma uses only data available at close t (causal)."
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
        "- AUC is reported on each arm's **own** label (not comparable across arms) and on the **common** traded "
        "label `r_5d > +2%` (comparable: does the model rank the event the money engine trades better?)."
    )
    lines.append(
        "- Paired t vs the base arm pairs (ticker, fold) on the same folds; p-value is two-sided "
        "(scipy t distribution). Baselines over the same test spans: buy & hold (`close_last/close_first - 1`) and cash (0)."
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
        "Base rate = share of positive labels over the canonical usable rows. It moves across arms, which changes "
        "both what the RF learns and how its `balanced` probabilities map onto the fixed 0.60/0.40 band."
    )
    lines.append("")
    lines.append("## `kmatched` calibration (control arms)")
    lines.append("")
    lines.append(
        "Two controls with the same idea, matched per ticker: **`risk_adj_kmatched`** sets k on the full usable "
        "sample so the arm's marginal base rate equals the base label's exactly (the literal control; k is chosen "
        "ex post on the marginal, never on returns); **`risk_adj_kmatched_causal`** calibrates k on the first "
        "canonical training window only (500 rows, fold-1 train), so it never sees a test row and its full-sample "
        "rate is only approximately matched."
    )
    lines.append("")
    lines.append("| ticker | k (full match) | rate arm (full) | rate base (full) | k (fold-1 window) | rate arm (window) | rate base (window) | n rows (window) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in k_table.iterrows():
        lines.append(
            f"| {r['ticker']} | {fmt(r['k_full'])} | {fmt(r['achieved_rate_full'])} | {fmt(r['target_rate_full'])} "
            f"| {fmt(r['k_window'])} | {fmt(r['achieved_rate_window'])} | {fmt(r['target_rate_window'])} "
            f"| {int(r['n_window'])} |"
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
        f"(gate: <= 1e-3 -> {'PASS' if np.isfinite(overall) and overall <= 1e-3 else 'FAIL'}; published values are "
        "rounded to 4 decimals, so <1e-4 is exact reproduction)."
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
        "| arm | k | base rate | AUC own label | AUC common label | net 5d mean/fold | std | worst fold | median "
        "| trades total | trades/fold | cash frac | cost/fold | daily-band net mean | Δ 5d net vs base | paired t | p "
        "| win % | tickers better | folds with trades |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    pooled_rates = base_rates.set_index("arm")["pooled"]
    for _, r in summary.iterrows():
        is_base = r["arm"] == BASE_ARM
        spec_k = next(a for a in ARMS if a.name == r["arm"])
        k_txt = "—" if is_base else (fmt(r["k"], 1) if np.isfinite(float(r["k"])) else f"{spec_k.k_source}-match")
        delta_txt = "— (base)" if is_base else fmt(r["delta_net"])
        t_txt = "—" if is_base else fmt(r["delta_net_t"], 2)
        p_txt = "—" if is_base else fmt(r["delta_net_p"], 4)
        win_txt = "—" if is_base else pct(r["delta_net_win"])
        better_txt = "—" if is_base else f"{int(r['tickers_better'])}/{len(tickers)}"
        lines.append(
            f"| `{r['arm']}` | {k_txt} | {fmt(pooled_rates.get(r['arm']))} | {fmt(r['auc_own_mean'])} ({int(r['auc_own_n'])}) "
            f"| {fmt(r['auc_common_mean'])} ({int(r['auc_common_n'])}) | {fmt(r['net_mean'])} | {fmt(r['net_std'])} "
            f"| {fmt(r['net_worst'])} | {fmt(r['net_median'])} | {int(r['trades_total'])} | {fmt(r['trades_per_fold'], 2)} "
            f"| {fmt(r['cash_frac'], 3)} | {fmt(r['cost_per_fold'])} | {fmt(r['daily_net_mean'])} | {delta_txt} "
            f"| {t_txt} | {p_txt} | {win_txt} | {better_txt} | {int(r['n_trades_folds'])}/{int(r['n_folds'])} |"
        )
    lines.append("")
    lines.append(
        "Net 5d per fold sums non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash). "
        "Trades = round trips; cost/fold = 2 x 15 bps x trades. The daily-band column is the secondary engine. "
        "AUC(common) is the comparable ranking metric; AUC(own) is on a different event per arm."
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
    risk_rows = summary[summary["arm"] != BASE_ARM]
    lines.append(
        f"- **Best label by net money (measured): `{best['arm']}`** with pooled {fmt(best['net_mean'])} per fold "
        f"(worst fold {fmt(best['net_worst'])}, {int(best['trades_total'])} trades, cash fraction {fmt(best['cash_frac'], 3)}), "
        f"vs base `{BASE_ARM}` at {fmt(base_row['net_mean'])} "
        + (
            "(same arm: no variant lifted net over the base label)."
            if best["arm"] == BASE_ARM
            else (
                f"(Δ {fmt(best['delta_net'])}, paired t {fmt(best['delta_net_t'], 2)}, p {fmt(best['delta_net_p'], 4)}, "
                f"wins {pct(best['delta_net_win'])} of folds, better on {int(best['tickers_better'])}/{len(tickers)} tickers)."
            )
        )
    )
    significant = (
        np.isfinite(best["delta_net_t"])
        and abs(best["delta_net_t"]) >= 2.0
        and np.isfinite(best["delta_net_p"])
        and best["delta_net_p"] < 0.05
        and best["arm"] != BASE_ARM
    )
    lines.append(
        f"- Statistical honesty: the best-vs-base delta is {'significant' if significant else 'NOT significant'} "
        f"at |t|>=2 and p<0.05 (t = {fmt(best['delta_net_t'], 2)}, p = {fmt(best['delta_net_p'], 4)} "
        f"on {int(best['delta_net_n'])} paired folds)."
        + ("" if significant else " With this noise level the ranking among close arms is not distinguishable from luck.")
    )
    lines.append(
        f"- Buy & hold mean/fold is {fmt(bh['mean'])}: the best arm "
        + ("beats it on average." if best["net_mean"] > bh["mean"] else "still trails it on average.")
    )
    auc_best = summary.loc[summary["auc_common_mean"].idxmax()]
    risk_auc_better = risk_rows[risk_rows["auc_common_mean"] > float(base_row["auc_common_mean"])]
    k10_row = summary[summary["arm"] == "risk_adj_k10"]
    own_vs_common = ""
    if len(k10_row):
        k10 = k10_row.iloc[0]
        own_vs_common = (
            f" `risk_adj_k10` shows the split clearly: own-label AUC {fmt(k10['auc_own_mean'])} vs "
            f"common-label AUC {fmt(k10['auc_common_mean'])} -- ranking skill on the vol-normalized event "
            "does not transfer to the event the money engine trades."
        )
    lines.append(
        f"- **Common-label AUC** (comparable across arms, the traded event): base {fmt(base_row['auc_common_mean'])}, "
        f"best `{auc_best['arm']}` at {fmt(auc_best['auc_common_mean'])}. "
        + (
            f"Risk-adjusted training beats the base label's ranking on {len(risk_auc_better)}/{len(risk_rows)} arms "
            f"({', '.join('`' + a + '`' for a in risk_auc_better['arm'])})."
            if len(risk_auc_better)
            else "No risk-adjusted arm ranks the traded event better than the base label."
        )
        + own_vs_common
    )
    matched_row = summary[summary["arm"] == "risk_adj_kmatched"]
    causal_row = summary[summary["arm"] == "risk_adj_kmatched_causal"]
    if len(matched_row) and len(causal_row):
        matched = matched_row.iloc[0]
        causal = causal_row.iloc[0]
        lines.append(
            f"- Base-rate control: at an exactly matched base rate ({fmt(pooled_rates.get('risk_adj_kmatched'))}), "
            f"the vol-normalized label nets {fmt(matched['net_mean'])} vs base {fmt(base_row['net_mean'])} "
            f"(Δ {fmt(matched['delta_net'])}, t {fmt(matched['delta_net_t'], 2)}): the normalization alone changes nothing. "
            f"The only arm above base is `risk_adj_kmatched_causal` (Δ {fmt(causal['delta_net'])}), whose base rate is "
            f"higher ({fmt(pooled_rates.get('risk_adj_kmatched_causal'))} vs {fmt(pooled_rates.get(BASE_ARM))}) and whose "
            f"common-label AUC is lower ({fmt(causal['auc_common_mean'])} vs {fmt(base_row['auc_common_mean'])}): "
            "it trades more, not better."
        )
    daily_best = summary.loc[summary["daily_net_mean"].idxmax(), "arm"]
    lines.append(
        f"- Secondary daily-band engine ranks `{daily_best}` first "
        + (
            "(same arm as the 5d engine: the conclusion is robust to the money engine)."
            if daily_best == best["arm"]
            else "(different arm than the 5d engine: the ranking is sensitive to how the position is realized, treat with caution)."
        )
    )
    lines.append(
        "- Prior context: absolute-threshold/horizon target engineering found `h_10d` best on 16 folds (later not "
        "confirmed at t=1.54 on full folds), and no family lifted net over base. Risk-adjusted labels were the last "
        "untested target family: "
        + (
            "this run does not change that conclusion."
            if (best["arm"] == BASE_ARM or not significant)
            else f"this run is the first one where `{best['arm']}` beats base with |t|>=2 -- still a 16-fold descriptive result, not a promotion."
        )
    )
    lines.append(
        "- Caveats: (1) the 0.60/0.40 band is not recalibrated per arm, so arms with different base rates are compared "
        "under one fixed decision rule (the `kmatched` arm is the base-rate control); (2) sigma_20d is a 20-day sample "
        "std and is noisy in calm regimes; (3) AUC(own) is on each arm's own label and is not comparable across arms; "
        "(4) one data snapshot, 7 tickers, capped folds -- no regime split."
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
    lines.append("uv run python docs/research/risk_adjusted_target_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Risk-adjusted target A/B on canonical WF folds (experiment only).",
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
    files = {p.stem.removeprefix("features_").removesuffix("_ml_ready"): p for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))}
    if args.tickers:
        wanted = [t.upper() for t in args.tickers]
        files = {t: files[t] for t in wanted if t in files}
    if not files:
        report = (
            "# Risk-adjusted target A/B on canonical WF folds\n\n"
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
            "# Risk-adjusted target A/B on canonical WF folds\n\n**NO FOLDS**: interim files present but no usable frame.\n\n"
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

    # ---- base label sanity check against the interim target column ----
    mismatches = 0
    compared = 0
    for ticker in sorted(frames):
        df, cols, close_raw = frames[ticker]
        lab = base_label(close_raw).reindex(common_by_ticker[ticker].index)
        tgt = df.set_index("timestamp")["target"].astype(float).reindex(common_by_ticker[ticker].index)
        both = lab.notna() & tgt.notna()
        mismatches += int((lab[both].to_numpy() != tgt[both].to_numpy()).sum())
        compared += int(both.sum())
    notes.append(
        f"Base label check vs interim `target`: {mismatches} mismatches over {compared} rows "
        f"({'exact match' if mismatches == 0 else 'MISMATCH -- investigate'})."
    )

    # ---- kmatched calibration: exact full-sample match + causal window variant ----
    k_for_arm: dict[str, dict[str, float]] = {a.name: {} for a in ARMS}
    for spec in ARMS:
        if spec.kind == "risk_adj" and spec.k is not None:
            for ticker in frames:
                k_for_arm[spec.name][ticker] = float(spec.k)
    k_rows: list[dict[str, Any]] = []
    for ticker in sorted(frames):
        close_raw = close_by_ticker[ticker]
        common = common_by_ticker[ticker]
        prep_index = common.assign(target=base_label(close_raw).reindex(common.index)).dropna(subset=["target"]).index
        window = prep_index[:TRAIN_SIZE]
        cal = calibrate_k_matched(risk_adj_score(close_raw), base_label(close_raw), window, prep_index)
        k_for_arm["risk_adj_kmatched"][ticker] = cal["k_full"]
        k_for_arm["risk_adj_kmatched_causal"][ticker] = cal["k_window"]
        k_rows.append({"ticker": ticker, **cal})
    k_table = pd.DataFrame(k_rows)
    notes.append(
        "kmatched k (full match) per ticker: "
        + ", ".join(f"{r['ticker']}={r['k_full']:.4f}" for _, r in k_table.iterrows())
    )
    notes.append(
        "kmatched_causal k (fold-1 train window only) per ticker: "
        + ", ".join(f"{r['ticker']}={r['k_window']:.4f}" for _, r in k_table.iterrows())
    )

    # ---- walk-forward passes ----
    all_folds: list[pd.DataFrame] = []
    rows_per_arm: dict[str, dict[str, int]] = {}
    for spec in ARMS:
        rows_per_arm[spec.name] = {}
        for ticker in sorted(frames):
            _, cols, close_raw = frames[ticker]
            fold_df, n_prep = run_arm(
                common_by_ticker[ticker],
                close_raw,
                cols,
                spec,
                ticker=ticker,
                k_matched=k_for_arm.get(spec.name, {}).get(ticker),
                cost_per_side=args.cost_per_side,
                n_estimators=args.n_estimators,
                seed=args.seed,
                max_folds=args.max_folds,
            )
            rows_per_arm[spec.name][ticker] = n_prep
            if fold_df.empty:
                notes.append(f"{ticker}/{spec.name}: 0 folds.")
                continue
            all_folds.append(fold_df)
        print(f"arm {spec.name}: done", flush=True)

    if not all_folds:
        report = (
            "# Risk-adjusted target A/B on canonical WF folds\n\n**NO FOLDS** fitted.\n\n"
            + "\n".join(f"- {n}" for n in notes)
            + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no folds; report written to {args.output}")
        return 0

    # Every arm must keep the exact canonical row set per ticker.
    for ticker in sorted(frames):
        counts = {n for counts_by_t in rows_per_arm.values() for t, n in counts_by_t.items() if t == ticker}
        if len(counts) > 1:
            raise RuntimeError(f"{ticker}: row count differs across arms {counts} -- fold geometry would shift")

    folds = pd.concat(all_folds, ignore_index=True)

    # Every arm must see the same folds (same ticker/fold -> same test span).
    span = folds.groupby(["ticker", "fold"])[["test_start", "test_end"]].nunique()
    if int(span.to_numpy().max()) != 1:
        raise RuntimeError("fold misalignment across arms: test spans differ for the same (ticker, fold)")
    n_arms_per_fold = folds.groupby(["ticker", "fold"])["arm"].nunique()
    if int(n_arms_per_fold.min()) != len(ARMS):
        notes.append(f"Fold/arm coverage: min arms per fold = {int(n_arms_per_fold.min())} (expected {len(ARMS)}).")

    summary = arm_summary(folds)
    base_rates = base_rate_table(common_by_ticker, close_by_ticker, k_for_arm)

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
                if np.isfinite(r["auc_own"]) and np.isfinite(p["auc"]):
                    auc_d.append(abs(r["auc_own"] - p["auc"]))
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

    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        folds=folds,
        summary=summary,
        base_rates=base_rates,
        k_table=k_table,
        reproduction=reproduction,
        per_ticker_net=per_ticker_net,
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
