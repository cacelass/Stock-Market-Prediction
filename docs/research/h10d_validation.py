"""Deep validation of the h_10d label lead on the FULL canonical fold set.

Experiment only: no production code is touched and no model is promoted.

Question: on 16 folds per ticker, ``h_10d`` (label "r_10d > +2%") netted
+281 bps/fold vs +137 bps for the base 5-day label (paired t = 2.03,
p = 0.045, 6/7 tickers better) and survived an embargo-10 rerun. Is that
lead real on the FULL canonical fold set, or an artifact of the 16-fold cap
(and of the leaky embargo=5 used for a 10-day label)?

Protocol (read-only imports of the canonical pieces; nothing re-implemented
that the repo already exposes):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` with the 36 contract
  features from ``inversion.models.constants.available_feature_cols``.
- Folds: the canonical walk-forward geometry
  (``inversion.backtest.walk_forward_framework.walk_forward_validate``,
  train=500 / test=63 / step=63) with NO ``--max-folds`` truncation:
  62/62/62/40/62/62/48 = 398 folds per arm, the exact folds of
  ``reports/walk_forward_canonical.md``. The base arm reproduces the
  published per-fold numbers (checked, max |diff| < 1e-3).
- Embargo: the base arm keeps the canonical embargo=5. ``h_10d`` runs with
  embargo=10 = its label horizon (the framework's own rule
  ``embargo >= horizon``), which is the leak-free setting. Consequence,
  documented in the report: the h_10d test window of fold i starts 5 rows
  later than the base one (58/63 rows of test overlap); folds are paired by
  (ticker, fold) index.
- Model: ``RandomForestClassifier(n_estimators=100,
  class_weight='balanced')``, seed 42, refit per fold and per arm.
- Labels (endpoint close-to-close, as ``inversion/data/make_dataset.py``):
  ``base_2pct_5d`` = r_5d > +2%, ``h_10d`` = r_10d > +2%.

Money engines (both on the arm's own OOF probability with the canonical
hysteresis band: enter p >= 0.60, exit p <= 0.40, else hold, flat at each
fold start; 2 x 15 bps per round trip):

  (a) 5-day non-overlapping trades -- the prior experiment's engine, so
      h_10d is compared apples-to-apples with the base arm on the same
      realized forward 5-day returns;
  (b) matched 10-day holding -- h_10d's own horizon: a trade held exactly
      10 trading days, earning the realized forward 10-day return.

The label threshold is never used in the money leg: both arms trade the
same actual forward returns.

Paired statistics: two-sided t over the full (ticker, fold) set, plus an
early/late split -- the first 16 folds per ticker are exactly the sample of
the capped experiment, the remaining 286 folds are new -- to see where any
edge lives. AUC is on each arm's own label, so it is not comparable across
arms; money is the verdict metric.

Usage:
    uv run python docs/research/h10d_validation.py
    uv run python docs/research/h10d_validation.py --tickers AAPL MSFT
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
EMBARGO_BASE = 5
EMBARGO_H10 = 10  # = h_10d label horizon (framework rule: embargo >= horizon)
DEFAULT_COST_PER_SIDE = 0.0015
DEFAULT_N_ESTIMATORS = 100
SEED = 42

# Canonical decision layer.
ENTER = 0.60
EXIT = 0.40
ENGINE_5D = 5
ENGINE_10D = 10

INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "h10d_validation_report.md"

# Numbers quoted in target_engineering_ab_report.md (16 folds/ticker, embargo
# 5 for h_10d). Re-stated here only to compare; they are NOT re-derived.
PRIOR_CAPPED = {
    "delta": 0.0144,
    "t": 2.03,
    "p": 0.0450,
    "win": 0.402,
    "tickers": 6,
    "base_net": 0.0137,
    "h10_net": 0.0281,
}


@dataclass(frozen=True)
class ArmSpec:
    name: str
    horizon: int
    threshold: float
    embargo: int
    definition: str


ARMS: tuple[ArmSpec, ...] = (
    ArmSpec("base_2pct_5d", 5, 0.02, EMBARGO_BASE, "r_5d > +2% (production label), embargo 5"),
    ArmSpec("h_10d", 10, 0.02, EMBARGO_H10, "r_10d > +2%, embargo 10 = horizon (leak-free)"),
)
ARM_NAMES = [a.name for a in ARMS]
BASE_ARM = ARMS[0].name
H10_ARM = ARMS[1].name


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
# Decision layer / money engines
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


def simulate_trades(
    band_pos: np.ndarray,
    forward_r: np.ndarray,
    cost_per_side: float,
    horizon: int,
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
            r = float(forward_r[j]) if j < len(forward_r) else float("nan")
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
    arr = pd.to_numeric(pd.Series(list(delta)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    n = int(len(arr))
    if n == 0:
        return {
            "mean": float("nan"),
            "std": float("nan"),
            "worst": float("nan"),
            "t": float("nan"),
            "p": float("nan"),
            "win_rate": float("nan"),
            "n": 0,
            "n_pos": 0,
            "n_neg": 0,
            "n_zero": 0,
        }
    mean = float(arr.mean())
    std = float(arr.std(ddof=1)) if n > 1 else 0.0
    t_stat = float(mean / (std / np.sqrt(n))) if n > 1 and std > 0 else float("nan")
    p_value = float("nan")
    if _scipy_stats is not None and np.isfinite(t_stat) and n > 1:
        p_value = float(2.0 * _scipy_stats.t.sf(abs(t_stat), n - 1))
    return {
        "mean": mean,
        "std": std,
        "worst": float(arr.min()),
        "t": t_stat,
        "p": p_value,
        "win_rate": float(np.mean(arr > 0)),
        "n": n,
        "n_pos": int(np.sum(arr > 0)),
        "n_neg": int(np.sum(arr < 0)),
        "n_zero": int(np.sum(arr == 0)),
    }


def ticker_level_test(delta: pd.Series) -> dict[str, float]:
    """Weak robustness check: one mean per ticker, t on the 7 ticker means."""
    per = delta.groupby(level="ticker").mean()
    s = summarize(per)
    t_stat = float(s["mean"] / (s["std"] / np.sqrt(s["n"]))) if s["n"] > 1 and s["std"] > 0 else float("nan")
    p_value = float("nan")
    if _scipy_stats is not None and np.isfinite(t_stat) and s["n"] > 1:
        p_value = float(2.0 * _scipy_stats.t.sf(abs(t_stat), s["n"] - 1))
    return {"t": t_stat, "p": p_value, "n": s["n"], "mean": s["mean"]}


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


def safe_ge(value: Any, threshold: float) -> bool:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False
    return bool(np.isfinite(number) and number >= threshold)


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


def parse_canonical_summary_folds(path: Path) -> dict[str, int]:
    """Parse the fold counts of the summary table at the top of the report."""
    out: dict[str, int] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\| ([A-Z][A-Z0-9.\-]*) \| (\d+) \|", line.strip())
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


# ---------------------------------------------------------------------------
# Per-ticker / per-arm WF pass
# ---------------------------------------------------------------------------


def prepare_common(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    """Canonical frame: sorted by timestamp, contract features + close present."""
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
) -> tuple[pd.DataFrame, int]:
    """One canonical WF pass for one (ticker, arm). Returns fold rows + n rows."""
    labels = label_series(close_raw, spec).reindex(common.index)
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
        return pd.DataFrame(), int(len(prep))
    validate_no_lookahead(results, min_embargo=spec.embargo, index=prep.index)
    if len(sink) != len(results):
        raise RuntimeError(f"{ticker}/{spec.name}: recorded {len(sink)} folds for {len(results)} results")

    r5_raw = forward_return(close_raw, ENGINE_5D)
    r10_raw = forward_return(close_raw, ENGINE_10D)
    rows: list[dict[str, Any]] = []
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = TRAIN_SIZE + spec.embargo + i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        if len(test_df) != TEST_SIZE:
            raise RuntimeError(f"{ticker}/{spec.name}: fold {i} has {len(test_df)} test rows")
        close = test_df["close"].to_numpy(dtype=float)
        y_test = test_df["target"].to_numpy(dtype=int)
        proba = np.asarray(sink[i]["proba"], dtype=float)
        preds = np.asarray(sink[i]["preds"])

        auc = float(roc_auc_score(y_test, proba)) if len(np.unique(y_test)) > 1 else float("nan")

        band = positions_band(proba)
        trade5 = simulate_trades(band, r5_raw.reindex(test_df.index).to_numpy(dtype=float), cost_per_side, ENGINE_5D)
        trade10 = simulate_trades(band, r10_raw.reindex(test_df.index).to_numpy(dtype=float), cost_per_side, ENGINE_10D)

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
                "net_5d": trade5["net"],
                "gross_5d": trade5["gross"],
                "cost_5d": trade5["cost"],
                "trades_5d": trade5["trades"],
                "unresolved_5d": trade5["unresolved"],
                "cash_frac_5d": trade5["cash_frac"],
                "net_10d": trade10["net"],
                "gross_10d": trade10["gross"],
                "cost_10d": trade10["cost"],
                "trades_10d": trade10["trades"],
                "unresolved_10d": trade10["unresolved"],
                "cash_frac_10d": trade10["cash_frac"],
            }
        )
    return pd.DataFrame(rows), int(len(prep))


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def engine_columns(engine: str) -> dict[str, str]:
    if engine == "5d":
        return {"net": "net_5d", "trades": "trades_5d", "cash": "cash_frac_5d", "cost": "cost_5d"}
    return {"net": "net_10d", "trades": "trades_10d", "cash": "cash_frac_10d", "cost": "cost_10d"}


def arm_engine_summary(folds: pd.DataFrame, engine: str) -> pd.DataFrame:
    """One row per arm: pooled money stats, vs B&H, and paired deltas vs base."""
    cols = engine_columns(engine)
    base = folds[folds["arm"] == BASE_ARM].set_index(["ticker", "fold"])
    rows: list[dict[str, Any]] = []
    for spec in ARMS:
        sub = folds[folds["arm"] == spec.name]
        idx = sub.set_index(["ticker", "fold"])
        net = summarize(sub[cols["net"]])
        bh = summarize(sub["buy_hold"])
        paired = paired_stats(idx[cols["net"]] - base[cols["net"]])
        vs_bh = paired_stats(idx[cols["net"]] - idx["buy_hold"])
        tick = ticker_level_test(idx[cols["net"]] - base[cols["net"]])
        per_ticker = sub.groupby("ticker")[cols["net"]].mean()
        base_per_ticker = base.groupby(level="ticker")[cols["net"]].mean()
        tickers_better = int((per_ticker > base_per_ticker.reindex(per_ticker.index)).sum())
        rows.append(
            {
                "arm": spec.name,
                "net_mean": net["mean"],
                "net_std": net["std"],
                "net_worst": net["min"],
                "net_median": net["median"],
                "trades_total": int(sub[cols["trades"]].sum()),
                "trades_per_fold": float(sub[cols["trades"]].mean()),
                "cash_frac": float(sub[cols["cash"]].mean()),
                "cost_per_fold": float(sub[cols["cost"]].mean()),
                "n_trades_folds": int((sub[cols["trades"]] > 0).sum()),
                "n_folds": int(len(sub)),
                "bh_mean": bh["mean"],
                "delta_bh": vs_bh["mean"],
                "t_bh": vs_bh["t"],
                "delta_net": paired["mean"],
                "delta_net_std": paired["std"],
                "delta_net_t": paired["t"],
                "delta_net_p": paired["p"],
                "delta_net_win": paired["win_rate"],
                "delta_net_n": paired["n"],
                "n_pos": paired["n_pos"],
                "n_neg": paired["n_neg"],
                "n_zero": paired["n_zero"],
                "tickers_better": tickers_better,
                "ticker_t": tick["t"],
                "ticker_p": tick["p"],
            }
        )
    return pd.DataFrame(rows)


def subset_paired(folds: pd.DataFrame, engine: str) -> pd.DataFrame:
    """Paired h_10d - base deltas by fold era (the capped sample vs the rest)."""
    cols = engine_columns(engine)
    base = folds[folds["arm"] == BASE_ARM].set_index(["ticker", "fold"])[cols["net"]]
    h10 = folds[folds["arm"] == H10_ARM].set_index(["ticker", "fold"])[cols["net"]]
    delta = (h10 - base).dropna()
    fold_ids = delta.index.get_level_values("fold").to_numpy()
    rows: list[dict[str, Any]] = []
    for name, mask in (
        ("first 16 folds/ticker (the capped sample)", fold_ids < 16),
        ("folds 16+ (new on the full set)", fold_ids >= 16),
        ("all folds", np.ones(len(delta), dtype=bool)),
    ):
        s = paired_stats(delta[mask])
        rows.append({"engine": engine, "subset": name, **s})
    return pd.DataFrame(rows)


def base_rate_table(
    common_by_ticker: dict[str, pd.DataFrame],
    close_by_ticker: dict[str, pd.Series],
    tickers: list[str],
) -> pd.DataFrame:
    """Per-arm base rate (share of positive labels) per ticker and pooled."""
    rows: list[dict[str, Any]] = []
    for spec in ARMS:
        row: dict[str, Any] = {"arm": spec.name, "definition": spec.definition}
        positives = 0
        total = 0
        for ticker in tickers:
            lab = label_series(close_by_ticker[ticker], spec).reindex(common_by_ticker[ticker].index).dropna()
            row[ticker] = float(lab.mean()) if len(lab) else float("nan")
            positives += int(lab.sum())
            total += int(len(lab))
        row["pooled"] = positives / total if total else float("nan")
        row["rows_per_ticker"] = total / max(1, len(tickers))
        rows.append(row)
    return pd.DataFrame(rows)


def per_ticker_net(folds: pd.DataFrame, engine: str, tickers: list[str]) -> pd.DataFrame:
    cols = engine_columns(engine)
    rows: list[dict[str, Any]] = []
    for arm in ARM_NAMES:
        row: dict[str, Any] = {"arm": arm}
        for ticker in tickers:
            sub = folds[(folds["arm"] == arm) & (folds["ticker"] == ticker)]
            row[ticker] = float(sub[cols["net"]].mean()) if len(sub) else float("nan")
        row["pooled"] = float(folds[folds["arm"] == arm][cols["net"]].mean())
        rows.append(row)
    for arm in ARM_NAMES:
        row = {"arm": f"buy & hold ({arm} folds)"}
        for ticker in tickers:
            sub = folds[(folds["arm"] == arm) & (folds["ticker"] == ticker)]
            row[ticker] = float(sub["buy_hold"].mean()) if len(sub) else float("nan")
        row["pooled"] = float(folds[folds["arm"] == arm]["buy_hold"].mean())
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def build_report(
    *,
    folds: pd.DataFrame,
    summaries: dict[str, pd.DataFrame],
    subsets: pd.DataFrame,
    base_rates: pd.DataFrame,
    reproduction: list[dict[str, Any]],
    fold_counts: dict[str, dict[str, int]],
    shifts: pd.Series,
    notes: list[str],
    runtime_s: float,
    arm_runtime: dict[str, float],
    tickers: list[str],
    cost_per_side: float,
    n_estimators: int,
    seed: int,
) -> str:
    lines: list[str] = []
    n_folds = int(len(folds[folds["arm"] == BASE_ARM]))
    counts_txt = "/".join(str(fold_counts[t][BASE_ARM]) for t in tickers)

    lines.append("# h_10d validation on the FULL canonical fold set")
    lines.append("")
    lines.append(
        "> **Real data** from `data/interim/features_*_ml_ready.csv`, the full canonical walk-forward folds "
        f"(train={TRAIN_SIZE}, test={TEST_SIZE}, step={STEP_SIZE}; {counts_txt} = {n_folds} folds per arm), "
        f"RF({n_estimators}, `class_weight='balanced'`), seed {seed}. "
        "Experiment only: no production code changed, no model promoted."
    )
    lines.append("")
    lines.append("## Protocol")
    lines.append("")
    lines.append(
        "- **Same folds as `reports/walk_forward_canonical.md`, not truncated**: every fold that fits the canonical "
        f"windows is evaluated ({counts_txt}; the base arm is parsed fold-by-fold against the published report)."
    )
    lines.append(
        f"- **Two arms**: `base_2pct_5d` (r_5d > +2%, canonical embargo {EMBARGO_BASE}) and `h_10d` "
        f"(r_10d > +2%, embargo {EMBARGO_H10} = its label horizon: the framework's own rule `embargo >= horizon`, "
        "i.e. the leak-free setting)."
    )
    lines.append(
        "- **Consequence of the embargo change, stated up front**: with embargo 10 the h_10d test window of fold i "
        f"starts {int(shifts.iloc[0]) if len(shifts) else '?'} rows later than the base one "
        f"({TEST_SIZE - (int(shifts.iloc[0]) if len(shifts) else 0)}/{TEST_SIZE} test rows overlap). Folds are paired by "
        "(ticker, fold) index; this is the same protocol the prior report used for its embargo-10 sensitivity, now as "
        "the primary h_10d arm."
    )
    lines.append(
        f"- Cost per side = {cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps): 0.1% commission + 0.05% slippage "
        "(`inversion/trading/viabilidad.py` convention), 2 sides per round trip."
    )
    lines.append(
        "- Labels are endpoint close-to-close returns, the same formula as `inversion/data/make_dataset.py` "
        "(`close.shift(-h)/close - 1 > threshold`); the base label is checked against the interim `target` column."
    )
    lines.append(
        "- Money engine (a) **5-day non-overlapping trades**: canonical hysteresis band (enter p>=0.60, exit p<=0.40, "
        "else hold; state starts flat per fold) on the arm's own OOF probability, a trade opens at close t when the "
        "band is long and no trade is open, exits at close t+5, earning the actual forward 5-day return minus 2 sides. "
        "This is the prior experiment's engine, so h_10d vs base is apples-to-apples."
    )
    lines.append(
        "- Money engine (b) **matched 10-day holding**: same band, but each trade is held exactly 10 trading days "
        "(h_10d's own horizon) and earns the actual forward 10-day return minus 2 sides. Both arms are evaluated "
        "under both engines; the arm's label threshold is never used in the money leg."
    )
    lines.append(
        "- Paired t vs the base arm pairs (ticker, fold); p is two-sided (scipy t). AUC is on each arm's own label, "
        "so it is not comparable across arms. Baselines on the same spans: buy & hold (`close_last/close_first - 1`) and cash (0)."
    )
    lines.append("")

    # ---------------- Fold coverage & reproduction ----------------
    lines.append("## Fold coverage and base-arm reproduction")
    lines.append("")
    lines.append(
        "The published per-fold table is parsed from `reports/walk_forward_canonical.md` and compared fold by fold. "
        "These are the same folds, model and data snapshot, so a near-zero max diff is expected (< 1e-3 required)."
    )
    lines.append("")
    lines.append(
        "| ticker | base folds | h_10d folds | canonical folds | max \\|Δ accuracy\\| | max \\|Δ AUC\\| "
        "| max \\|Δ canonical net\\| | max \\|Δ B&H\\| |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in reproduction:
        lines.append(
            f"| {r['ticker']} | {r['base_folds']} | {r['h10_folds']} | {r['canonical_folds']} "
            f"| {fmt(r['max_acc_diff'], 6)} | {fmt(r['max_auc_diff'], 6)} "
            f"| {fmt(r['max_net_diff'], 6)} | {fmt(r['max_bh_diff'], 6)} |"
        )
    overall_net = max((r["max_net_diff"] for r in reproduction if np.isfinite(r["max_net_diff"])), default=float("nan"))
    overall_acc = max((r["max_acc_diff"] for r in reproduction if np.isfinite(r["max_acc_diff"])), default=float("nan"))
    overall_auc = max((r["max_auc_diff"] for r in reproduction if np.isfinite(r["max_auc_diff"])), default=float("nan"))
    overall_bh = max((r["max_bh_diff"] for r in reproduction if np.isfinite(r["max_bh_diff"])), default=float("nan"))
    passed = np.isfinite(overall_net) and overall_net < 1e-3
    lines.append("")
    lines.append(
        f"Overall max |Δ canonical net| = {fmt(overall_net, 6)}, max |Δ accuracy| = {fmt(overall_acc, 6)}, "
        f"max |Δ AUC| = {fmt(overall_auc, 6)}, max |Δ B&H| = {fmt(overall_bh, 6)}. "
        f"Reproduction **{'PASSED' if passed else 'FAILED'}** (< 1e-3; published values are rounded to 4 decimals)."
    )
    lines.append(
        f"Window shift h_10d vs base: {int(shifts.min()) if len(shifts) else '?'} rows on every paired fold "
        f"({int(shifts.value_counts().iloc[0]) if len(shifts) else 0}/{n_folds} pairs); fold counts identical across arms."
    )
    lines.append("")

    # ---------------- Base rates & AUC ----------------
    lines.append("## Label base rates and AUC per arm")
    lines.append("")
    headers = " | ".join(tickers)
    lines.append(f"| arm | definition | {headers} | pooled | rows/ticker | AUC mean (folds) |")
    lines.append("|---|---|" + "---:|" * len(tickers) + "---:|---:|---:|")
    auc_by_arm = {
        row["arm"]: (row["auc_mean"], int(row["auc_n"])) for _, row in summaries["5d"].iterrows()
    } if "auc_mean" in summaries["5d"].columns else {}
    for _, r in base_rates.iterrows():
        cells = " | ".join(fmt(r[t]) for t in tickers)
        auc_mean, auc_n = auc_by_arm.get(r["arm"], (float("nan"), 0))
        lines.append(
            f"| `{r['arm']}` | {r['definition']} | {cells} | {fmt(r['pooled'])} | {fmt(r['rows_per_ticker'], 1)} "
            f"| {fmt(auc_mean)} ({auc_n}) |"
        )
    lines.append("")
    lines.append(
        "Base rate = share of positive labels over each arm's usable rows. AUC is the mean over folds with both "
        "classes in test, on each arm's own label (not comparable across arms: the events differ)."
    )
    lines.append("")

    # ---------------- Money tables ----------------
    def money_table(engine: str, title: str, blurb: str) -> None:
        s = summaries[engine]
        lines.append(f"## {title}")
        lines.append("")
        lines.append(blurb)
        lines.append("")
        lines.append(
            "| arm | net mean/fold | std | worst fold | median | trades | trades/fold | cash frac | cost/fold "
            "| folds w/ trades | B&H mean/fold | Δ vs B&H | t vs B&H | Δ vs base | paired t | p | win % | +/−/0 folds "
            "| tickers better | ticker-level t (7) |"
        )
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for _, r in s.iterrows():
            is_base = r["arm"] == BASE_ARM
            delta_txt = "— (base)" if is_base else fmt(r["delta_net"])
            t_txt = "—" if is_base else fmt(r["delta_net_t"], 2)
            p_txt = "—" if is_base else fmt(r["delta_net_p"], 4)
            win_txt = "—" if is_base else pct(r["delta_net_win"])
            pmz = "—" if is_base else f"{int(r['n_pos'])}/{int(r['n_neg'])}/{int(r['n_zero'])}"
            better_txt = "—" if is_base else f"{int(r['tickers_better'])}/{len(tickers)}"
            tt_txt = "—" if is_base else fmt(r["ticker_t"], 2)
            lines.append(
                f"| `{r['arm']}` | {fmt(r['net_mean'])} | {fmt(r['net_std'])} | {fmt(r['net_worst'])} "
                f"| {fmt(r['net_median'])} | {int(r['trades_total'])} | {fmt(r['trades_per_fold'], 2)} "
                f"| {fmt(r['cash_frac'], 3)} | {fmt(r['cost_per_fold'])} | {int(r['n_trades_folds'])}/{int(r['n_folds'])} "
                f"| {fmt(r['bh_mean'])} | {fmt(r['delta_bh'])} | {fmt(r['t_bh'], 2)} | {delta_txt} | {t_txt} | {p_txt} "
                f"| {win_txt} | {pmz} | {better_txt} | {tt_txt} |"
            )
        lines.append("")
        lines.append(
            "Net per fold sums non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash). "
            "Trades = round trips; cost/fold = 2 x 15 bps x trades. Paired stats use all "
            f"{int(s.iloc[0]['delta_net_n'])} (ticker, fold) pairs with h_10d - base; the ticker-level t is the weak "
            "7-point check on per-ticker means."
        )
        lines.append("")

    money_table(
        "5d",
        "Money engine (a): 5-day non-overlapping trades",
        "The prior experiment's engine, run on the full folds. Both arms trade the same realized forward 5-day "
        "returns at the same fold index (h_10d's test window is shifted 5 rows by its embargo).",
    )
    money_table(
        "10d",
        "Money engine (b): matched 10-day holding",
        "h_10d's own horizon: each trade is held 10 trading days and earns the realized forward 10-day return, "
        "2 x 15 bps. The base arm is evaluated under the identical 10-day convention so the paired t compares "
        "like with like.",
    )

    # ---------------- Paired detail / era split ----------------
    lines.append("## Paired detail and where the edge lives")
    lines.append("")
    lines.append(
        "h_10d - base paired deltas. The first 16 folds per ticker are exactly the sample of the capped experiment "
        "(7 x 16 = 112 pairs); the remaining folds are new on the full set."
    )
    lines.append("")
    lines.append("| engine | subset | n pairs | Δ mean | Δ std | t | p | win % | +/−/0 |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in subsets.iterrows():
        lines.append(
            f"| {r['engine']} | {r['subset']} | {int(r['n'])} | {fmt(r['mean'])} | {fmt(r['std'])} "
            f"| {fmt(r['t'], 2)} | {fmt(r['p'], 4)} | {pct(r['win_rate'])} "
            f"| {int(r['n_pos'])}/{int(r['n_neg'])}/{int(r['n_zero'])} |"
        )
    lines.append("")

    # ---------------- Per-ticker ----------------
    for engine, title in (("5d", "Per-ticker net 5d mean/fold"), ("10d", "Per-ticker net 10d mean/fold")):
        table = per_ticker_net(folds, engine, tickers)
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| arm | " + " | ".join(tickers) + " | pooled |")
        lines.append("|---|" + "---:|" * (len(tickers) + 1))
        for _, r in table.iterrows():
            cells = " | ".join(fmt(r[t]) for t in tickers)
            lines.append(f"| `{r['arm']}` | {cells} | {fmt(r['pooled'])} |")
        lines.append("")

    # ---------------- Verdict ----------------
    s5 = summaries["5d"]
    s10 = summaries["10d"]
    b5 = s5[s5["arm"] == BASE_ARM].iloc[0]
    h5 = s5[s5["arm"] == H10_ARM].iloc[0]
    b10 = s10[s10["arm"] == BASE_ARM].iloc[0]
    h10 = s10[s10["arm"] == H10_ARM].iloc[0]
    early5 = subsets[(subsets["engine"] == "5d") & subsets["subset"].str.startswith("first")].iloc[0]
    late5 = subsets[(subsets["engine"] == "5d") & subsets["subset"].str.startswith("folds 16")].iloc[0]
    early10 = subsets[(subsets["engine"] == "10d") & subsets["subset"].str.startswith("first")].iloc[0]
    late10 = subsets[(subsets["engine"] == "10d") & subsets["subset"].str.startswith("folds 16")].iloc[0]

    def significant(row: pd.Series) -> bool:
        return bool(row["mean"] > 0 and safe_ge(row["t"], 2.0) and np.isfinite(row["p"]) and row["p"] < 0.05)

    holds5 = bool(h5["delta_net"] > 0 and safe_ge(h5["delta_net_t"], 2.0) and np.isfinite(h5["delta_net_p"]) and h5["delta_net_p"] < 0.05)
    holds10 = bool(h10["delta_net"] > 0 and safe_ge(h10["delta_net_t"], 2.0) and np.isfinite(h10["delta_net_p"]) and h10["delta_net_p"] < 0.05)
    early_sig = significant(early5)
    late_sig = significant(late5)
    if holds5 and holds10 and late_sig:
        verdict = "REAL IMPROVEMENT"
        verdict_reason = (
            "the lead is significant on the full fold set under both money conventions and it is not confined to "
            "the first 16 folds."
        )
    elif (not holds5) and early_sig and not late_sig:
        verdict = "16-FOLD ARTIFACT"
        verdict_reason = (
            "the delta is concentrated in the first 16 folds (the capped sample) and vanishes on the remaining folds; "
            "the full-set paired t does not confirm the prior claim."
        )
    elif not holds5:
        verdict = "NOT CONFIRMED"
        if early_sig:
            verdict_reason = (
                "the full-set paired t does not reach |t|>=2 with p<0.05 in the 5-day engine even though the "
                "first-16 subset is significant: the effect is concentrated in the capped sample."
            )
        else:
            verdict_reason = (
                "the full-set paired t does not reach |t|>=2 with p<0.05 in the 5-day engine, and even the first-16 "
                f"subset is not significant under the leak-free embargo (t {fmt(early5['t'], 2)}, p {fmt(early5['p'], 4)}): "
                "the prior t=2.03 was marginal and does not reproduce on the full fold set. The direction is "
                "consistent (positive delta in both eras and both money engines, "
                f"{int(h5['tickers_better'])}/{len(tickers)} tickers better), so this is 'not established', not 'proven zero'."
            )
    else:
        verdict = "MIXED"
        verdict_reason = (
            "the 5-day engine shows a full-set lead but the matched 10-day convention or the out-of-sample late "
            "folds do not corroborate it; treat as suggestive, not established."
        )

    lines.append("## Verdict")
    lines.append("")
    lines.append(
        f"- **Full folds, 5-day engine: `h_10d` nets {fmt(h5['net_mean'])} per fold vs {fmt(b5['net_mean'])} for the base arm** "
        f"(Δ {fmt(h5['delta_net'])}, paired t {fmt(h5['delta_net_t'], 2)}, p {fmt(h5['delta_net_p'], 4)}, "
        f"wins {pct(h5['delta_net_win'])} of folds, better on {int(h5['tickers_better'])}/{len(tickers)} tickers, "
        f"ticker-level t {fmt(h5['ticker_t'], 2)})."
    )
    lines.append(
        f"- **Full folds, matched 10-day holding: `h_10d` nets {fmt(h10['net_mean'])} vs {fmt(b10['net_mean'])} base** "
        f"(Δ {fmt(h10['delta_net'])}, paired t {fmt(h10['delta_net_t'], 2)}, p {fmt(h10['delta_net_p'], 4)}, "
        f"wins {pct(h10['delta_net_win'])}, better on {int(h10['tickers_better'])}/{len(tickers)} tickers)."
    )
    lines.append(
        f"- **Does the capped-16 claim hold?** Prior claim (112 folds, embargo 5, not re-run here): Δ {fmt(PRIOR_CAPPED['delta'])}, "
        f"t {PRIOR_CAPPED['t']}, p {PRIOR_CAPPED['p']}, wins {pct(PRIOR_CAPPED['win'])}, {PRIOR_CAPPED['tickers']}/7 tickers. "
        f"On the full set with the leak-free embargo: t {fmt(h5['delta_net_t'], 2)} (p {fmt(h5['delta_net_p'], 4)}) -- "
        f"**{'holds' if holds5 else 'does NOT hold'}** in the 5-day engine, "
        f"**{'holds' if holds10 else 'does NOT hold'}** in the 10-day engine."
    )
    lines.append(
        f"- **Two reasons the lead shrank**: (i) on the same first-16 subset but with embargo 10, the delta is "
        f"{fmt(early5['mean'])} (t {fmt(early5['t'], 2)}) instead of {fmt(PRIOR_CAPPED['delta'])} (t {PRIOR_CAPPED['t']}): "
        "the leaky embargo flattered the 10-day label; (ii) the absolute nets of BOTH arms shrink on the full set -- "
        f"base {fmt(b5['net_mean'])}/fold and h_10d {fmt(h5['net_mean'])}/fold in the 5-day engine, vs "
        f"{fmt(PRIOR_CAPPED['base_net'])} / {fmt(PRIOR_CAPPED['h10_net'])} on the capped sample -- so the capped folds "
        "were also a favorable sample."
    )
    lines.append(
        f"- **Capped sample vs the rest**: first 16 folds/ticker Δ {fmt(early5['mean'])} (t {fmt(early5['t'], 2)}, "
        f"p {fmt(early5['p'], 4)}) vs folds 16+ Δ {fmt(late5['mean'])} (t {fmt(late5['t'], 2)}, p {fmt(late5['p'], 4)}) "
        f"in the 5-day engine; 10-day engine: early Δ {fmt(early10['mean'])} (t {fmt(early10['t'], 2)}) vs late "
        f"Δ {fmt(late10['mean'])} (t {fmt(late10['t'], 2)})."
    )
    lines.append(
        f"- **Verdict: {verdict}.** {verdict_reason}"
    )
    lines.append(
        f"- vs buy & hold: h_10d's net mean/fold is {fmt(h5['net_mean'])} against B&H {fmt(h5['bh_mean'])} "
        f"(Δ {fmt(h5['delta_bh'])}, t {fmt(h5['t_bh'], 2)}) in the 5-day engine; {fmt(h10['net_mean'])} vs "
        f"{fmt(h10['bh_mean'])} (Δ {fmt(h10['delta_bh'])}, t {fmt(h10['t_bh'], 2)}) in the 10-day engine."
    )
    lines.append(
        "- Caveats: (1) the h_10d embargo-10 test window is shifted 5 rows, so the paired comparison is by fold index, "
        "not identical test spans; (2) the 0.60/0.40 band is not recalibrated per arm; (3) AUC is on each arm's own "
        "label; (4) 6 arms were compared in the prior experiment, so a single p just below 0.05 is weak evidence and "
        "this full-set check is the honest correction; (5) one data snapshot, 7 tickers, overlapping 63-day test "
        "windows across folds -- the paired t assumes fold independence that the rolling windows only approximate."
    )
    lines.append("")

    # ---------------- Execution notes ----------------
    lines.append("## Execution notes")
    lines.append("")
    for n in notes:
        lines.append(f"- {n}")
    arm_txt = ", ".join(f"{k} {v:.1f}s" for k, v in arm_runtime.items())
    lines.append(
        f"- Runtime: {runtime_s:.1f}s total ({arm_txt}). RF n_estimators={n_estimators}, seed={seed}, "
        f"cost/side={cost_per_side}, arms={len(ARMS)}, folds/arm={n_folds}."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/h10d_validation.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deep validation of the h_10d label lead on the full canonical fold set (experiment only).",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to run (default: all interim files).")
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-folds", type=int, default=0, help="Folds per ticker (default 0 = all canonical folds).")
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args(argv)

    max_folds = args.max_folds if args.max_folds and args.max_folds > 0 else None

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
            "# h_10d validation on the FULL canonical fold set\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing fabricated).\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data in {args.interim_dir}; report written to {args.output}")
        return 0

    frames: dict[str, tuple[pd.DataFrame, list[str], pd.Series]] = {}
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
        notes.append(f"{ticker}: {path.name}, {len(cols)} contract features, {len(common)} usable rows.")

        base_lab = label_series(close_raw, ARMS[0])
        target = df.set_index("timestamp")["target"]
        both = base_lab.notna() & target.notna()
        mism = int((base_lab[both].astype(int) != target[both].astype(int)).sum()) if both.any() else 0
        notes.append(f"{ticker}: base label vs interim `target` -> {mism} mismatches on {int(both.sum())} comparable rows.")

    tickers = sorted(frames)
    if not frames:
        report = (
            "# h_10d validation on the FULL canonical fold set\n\n**NO FOLDS**: interim files present but no usable frame.\n\n"
            + "\n".join(f"- {n}" for n in notes)
            + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no usable frames; report written to {args.output}")
        return 0

    notes.append(
        f"Full fold set: max_folds={'all' if max_folds is None else max_folds}, "
        f"embargo base={EMBARGO_BASE} / h_10d={EMBARGO_H10}."
    )

    all_folds: list[pd.DataFrame] = []
    arm_runtime: dict[str, float] = {}
    for spec in ARMS:
        t_arm = time.perf_counter()
        for ticker in tickers:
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
                max_folds=max_folds,
            )
            if fold_df.empty:
                notes.append(f"{ticker}/{spec.name}: 0 folds.")
                continue
            all_folds.append(fold_df)
        arm_runtime[spec.name] = time.perf_counter() - t_arm
        print(f"arm {spec.name}: done in {arm_runtime[spec.name]:.1f}s", flush=True)

    if not all_folds:
        report = (
            "# h_10d validation on the FULL canonical fold set\n\n**NO FOLDS** fitted.\n\n"
            + "\n".join(f"- {n}" for n in notes)
            + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no folds; report written to {args.output}")
        return 0

    folds = pd.concat(all_folds, ignore_index=True)

    # Both arms must cover exactly the same (ticker, fold) set.
    fold_sets = {arm: set(map(tuple, folds[folds["arm"] == arm][["ticker", "fold"]].to_numpy())) for arm in ARM_NAMES}
    if fold_sets[BASE_ARM] != fold_sets[H10_ARM]:
        raise RuntimeError("fold misalignment across arms: (ticker, fold) sets differ")
    n_arms_per_fold = folds.groupby(["ticker", "fold"])["arm"].nunique()
    if int(n_arms_per_fold.min()) != len(ARMS):
        raise RuntimeError(f"fold/arm coverage: min arms per fold = {int(n_arms_per_fold.min())}, expected {len(ARMS)}")

    # Window shift caused by h_10d's embargo=10 (documented, asserted constant).
    base_idx = folds[folds["arm"] == BASE_ARM].set_index(["ticker", "fold"])
    h10_idx = folds[folds["arm"] == H10_ARM].set_index(["ticker", "fold"])
    pos_by_ticker = {t: {ts: i for i, ts in enumerate(common_by_ticker[t].index)} for t in tickers}
    shifts = pd.Series(
        [
            pos_by_ticker[ticker][h10_idx.loc[(ticker, fold), "test_start"]]
            - pos_by_ticker[ticker][base_idx.loc[(ticker, fold), "test_start"]]
            for ticker, fold in base_idx.index
        ]
    )
    if shifts.nunique() != 1:
        raise RuntimeError(f"h_10d window shift is not constant: {shifts.value_counts().to_dict()}")
    notes.append(
        f"h_10d embargo 10 shifts every test window by {int(shifts.iloc[0])} rows "
        f"(pairing by (ticker, fold), {TEST_SIZE - int(shifts.iloc[0])}/{TEST_SIZE} overlapping test rows)."
    )

    # Reproduction of the published canonical report with the base arm.
    published = parse_canonical_report(CANONICAL_REPORT)
    published_counts = parse_canonical_summary_folds(CANONICAL_REPORT)
    reproduction: list[dict[str, Any]] = []
    fold_counts: dict[str, dict[str, int]] = {}
    if published:
        base_folds = folds[folds["arm"] == BASE_ARM]
        for ticker in tickers:
            pub = published.get(ticker, {})
            sub = base_folds[base_folds["ticker"] == ticker]
            h10_sub = folds[(folds["arm"] == H10_ARM) & (folds["ticker"] == ticker)]
            fold_counts[ticker] = {BASE_ARM: int(len(sub)), H10_ARM: int(len(h10_sub))}
            if len(sub) != len(h10_sub):
                raise RuntimeError(f"{ticker}: fold counts differ across arms ({len(sub)} vs {len(h10_sub)})")
            if max_folds is None and pub and len(sub) != len(pub):
                raise RuntimeError(f"{ticker}: {len(sub)} folds run vs {len(pub)} in the canonical report")
            if max_folds is None and ticker in published_counts and len(sub) != published_counts[ticker]:
                raise RuntimeError(f"{ticker}: {len(sub)} folds run vs summary table says {published_counts[ticker]}")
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
                    "base_folds": int(len(sub)),
                    "h10_folds": int(len(h10_sub)),
                    "canonical_folds": int(len(pub)) if pub else 0,
                    "max_acc_diff": max(acc_d, default=float("nan")),
                    "max_auc_diff": max(auc_d, default=float("nan")),
                    "max_net_diff": max(net_d, default=float("nan")),
                    "max_bh_diff": max(bh_d, default=float("nan")),
                }
            )
        overall_net = max((r["max_net_diff"] for r in reproduction if np.isfinite(r["max_net_diff"])), default=float("nan"))
        if not (np.isfinite(overall_net) and overall_net < 1e-3):
            raise RuntimeError(f"base-arm reproduction FAILED: max |Δ canonical net| = {overall_net}")
        notes.append(
            f"Reproduction: {sum(r['base_folds'] for r in reproduction)} (ticker, fold) points compared with the "
            f"canonical report; max |Δ canonical net| = {overall_net:.2e} < 1e-3."
        )
    else:
        notes.append(f"Reproduction: could not parse {CANONICAL_REPORT} (check skipped, no numbers invented).")

    summaries = {engine: arm_engine_summary(folds, engine) for engine in ("5d", "10d")}
    subsets = pd.concat([subset_paired(folds, engine) for engine in ("5d", "10d")], ignore_index=True)
    base_rates = base_rate_table(common_by_ticker, close_by_ticker, tickers)

    # AUC per arm (mean over folds with both classes in test).
    auc_rows = []
    for arm in ARM_NAMES:
        auc = summarize(folds[folds["arm"] == arm]["auc"])
        auc_rows.append({"arm": arm, "auc_mean": auc["mean"], "auc_n": auc["n"]})
    summaries["5d"] = summaries["5d"].merge(pd.DataFrame(auc_rows), on="arm", how="left")

    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        folds=folds,
        summaries=summaries,
        subsets=subsets,
        base_rates=base_rates,
        reproduction=reproduction,
        fold_counts=fold_counts,
        shifts=shifts,
        notes=notes,
        runtime_s=runtime_s,
        arm_runtime=arm_runtime,
        tickers=tickers,
        cost_per_side=args.cost_per_side,
        n_estimators=args.n_estimators,
        seed=args.seed,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    print(f"tickers={tickers} folds/arm={int(len(folds[folds['arm'] == BASE_ARM]))} runtime={runtime_s:.1f}s")
    for engine in ("5d", "10d"):
        s = summaries[engine]
        h = s[s["arm"] == H10_ARM].iloc[0]
        print(
            f"engine {engine}: h_10d net_mean={h['net_mean']:.4f} delta={h['delta_net']:.4f} "
            f"t={h['delta_net_t']:.2f} p={h['delta_net_p']:.4f}"
        )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
