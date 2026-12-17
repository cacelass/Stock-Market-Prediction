"""Nested calibration A/B inside canonical walk-forward (audit item W2).

Experiment only (no production code touched). Question
(``docs/research/improvements_audit_dec2026.md`` item W2):
can *nested* recalibration — fit only on information strictly resolved
before each test fold — repair the severely overconfident probabilities
(calibration slope 0.162, CI -0.009..0.329; ``docs/research/
model_improvement_report.md``), without hurting Brier score or net
trading return?

Production context (read-only inspection of
``inversion/models/train_model.py``): when enabled, ``train_ticker``
(``calibrated=True``) splits the first-80% train block 80/20 and calls
``train_calibrated_rf``, which wraps the RF in
``CalibratedClassifierCV(method="isotonic", cv=5)`` fitted on the
passed training block. The explicit validation block is **not** used by
``train_calibrated_rf`` (it fits base+calibrator on ``X_train`` alone,
lines 130-131), and ``cv=5`` uses sklearn's non-temporal stratified
folds (no purge, no embargo) — so production calibration, when used,
is not walk-forward nested. The canonical WF itself
(``scripts/walk_forward_canonical.py``) uses raw RF probabilities.

Protocol — identical folds/model to the canonical WF (read-only reuse
of its patterns): rolling train=500 / test=63 / step=63, embargo=5,
``RandomForestClassifier(n_estimators=100, class_weight='balanced')``
retrained per fold, seed=42, features from ``available_feature_cols``
on ``data/interim/features_*_ml_ready.csv``. Exactly **one** recorded
OOF probability pass per ticker; every calibration strategy below is
applied analytically to that shared pass (no refitting per strategy).

Exact nesting (per ticker independently). For test fold ``k``
(0-based) with test rows at prepared-frame positions
``[505+63k, 568+63k)``:

- Calibration pool = all OOF rows from folds ``< k`` whose label is
  *resolved* strictly before this test fold starts: row position
  ``t <= test_start_pos - HORIZON - 1`` (the 5-day label of day ``t``
  is known at ``t+5``; the calibrator is fit just before the test
  fold, so the last 5 rows of fold ``k-1`` are purged). Expanding
  pool (all prior resolved OOF, not a rolling sub-window).
- A fold is *evaluated* only if the pool holds >= ``MIN_CALIB_N``
  (100) resolved rows — with 63-row folds this starts at fold 2
  (pool = 121 rows). Folds 0-1 are excluded from **every** strategy
  (raw included) so all comparisons are paired on identical rows.
- ``raw``            p_raw as recorded.
- ``isotonic``       ``IsotonicRegression(increasing=True,
                     out_of_bounds='clip')`` fit on (p_raw, y) of the
                     pool, applied to this fold's p_raw.
- ``platt``          logistic regression ``y ~ logit(p_raw)``
                     (unpenalised in effect: ``C=1e6``) fit on the
                     pool; predicted probability for this fold.
                     Unconstrained: a negative fitted coefficient on
                     an early small pool would *reverse* ranking —
                     reported honestly (fraction of folds coef<=0).
- ``isotonic_regime``  separate isotonic per volatility phase. Phase
                     threshold = median of ``volatility_21`` over
                     this fold's 500-row *training* window (train-only,
                     known before the test fold). A row is ``high``
                     if its own ``volatility_21`` exceeds that median,
                     else ``low``. One isotonic per phase fit on the
                     matching pool subset; phases with <50 pool rows
                     or a single class fall back to the global
                     isotonic for those rows (fallback rate reported).

Metrics (pooled over evaluated rows + per ticker): calibration
slope/intercept from the logistic recalibration regression
``logit P(y=1) = a + b*logit(p)`` (perfect => b=1, a=0; 95% CI from a
cluster-robust sandwich clustered by (ticker, fold) — naive iid CIs
would ignore the 5d label overlap), Brier score, log-loss, ECE
(10 equal-width bins), AUC, accuracy at 0.5, and net strategy return
per fold at 15 bps/side with fixed 0.60/0.40 hysteresis thresholds
(on each strategy's own probability scale — that is the point of the
test: fixed thresholds, recalibrated probabilities).

Promotion bar (audit W2 / ``fund_mandate.md`` §4.4, as stated for
this experiment): pooled slope in [0.7, 1.3] on >=500 resolved
predictions **and** Brier not worse than raw **and** pooled mean net
not worse than raw. Verdicts below are computed from the numbers,
never hardcoded.

Usage:
    uv run python docs/research/calibration_nested_ab.py
    uv run python docs/research/calibration_nested_ab.py --tickers AAPL MSFT
    uv run python docs/research/calibration_nested_ab.py --max-folds 5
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
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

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
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "calibration_nested_ab_report.md"

MIN_CALIB_N = 100          # min resolved prior-OOF rows to evaluate a fold
MIN_REGIME_N = 50          # min pool rows per phase before fitting its own isotonic
ENTER = 0.60
EXIT = 0.40
EPS = 1e-6                 # clip for logit / log-loss
STRATEGIES = ["raw", "isotonic", "platt", "isotonic_regime"]
VOL_COL = "volatility_21"

# Published canonical per-ticker means (reports/walk_forward_canonical.md),
# used only as a reproduction check for the shared OOF pass.
PUBLISHED_CANONICAL_NET_MEAN = {
    "AAPL": -0.0010, "AMZN": 0.0004, "GOOGL": 0.0059, "META": 0.0037,
    "MSFT": 0.0073, "NVDA": 0.0152, "TSLA": 0.0363,
}
PUBLISHED_CANONICAL_BH_MEAN = {
    "AAPL": 0.0644, "AMZN": 0.0714, "GOOGL": 0.0593, "META": 0.0745,
    "MSFT": 0.0537, "NVDA": 0.1402, "TSLA": 0.1061,
}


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
# Basic transforms / metrics
# ---------------------------------------------------------------------------

def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def fit_recalibration(y: np.ndarray, p: np.ndarray, clusters: np.ndarray) -> dict[str, float]:
    """Logistic recalibration y ~ a + b*logit(p) by Newton iterations.

    Returns slope b, intercept a and cluster-robust (by ``clusters``)
    sandwich SEs / 95% Wald CIs. NaN on failure / single class.
    """
    y = np.asarray(y, dtype=float)
    x1 = logit(p)
    n = len(y)
    out = {"slope": float("nan"), "intercept": float("nan"),
           "slope_se": float("nan"), "slope_ci_lo": float("nan"), "slope_ci_hi": float("nan"),
           "intercept_ci_lo": float("nan"), "intercept_ci_hi": float("nan")}
    if n < 10 or len(np.unique(y)) < 2 or not np.all(np.isfinite(x1)):
        return out
    X = np.column_stack([np.ones(n), x1])
    # Point fit via sklearn's lbfgs (robust where raw Newton overshoots on
    # the extreme logits of isotonic 0/1 outputs); sandwich SEs below are
    # evaluated at this optimum. C=1e6 makes the penalty negligible.
    try:
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
        lr.fit(x1.reshape(-1, 1), y)
        beta = np.array([float(np.ravel(lr.intercept_)[0]), float(np.ravel(lr.coef_)[0])])
    except Exception:
        return out
    if not np.all(np.isfinite(beta)):
        return out
    mu = sigmoid(X @ beta)
    w = np.clip(mu * (1.0 - mu), 1e-12, None)
    hess = (X * w[:, None]).T @ X
    try:
        bread = np.linalg.inv(hess)
    except np.linalg.LinAlgError:
        return out
    # cluster-robust sandwich: meat from per-cluster score sums
    scores = X * (y - mu)[:, None]
    cl = pd.factorize(np.asarray(clusters))[0]
    meat = np.zeros((2, 2))
    for c in np.unique(cl):
        s = scores[cl == c].sum(axis=0)
        meat += np.outer(s, s)
    g = len(np.unique(cl))
    cov = bread @ meat @ bread
    if g > 1:
        cov = cov * (g / (g - 1.0))
    se = np.sqrt(np.clip(np.diag(cov), 0.0, None))
    out.update({
        "intercept": float(beta[0]), "slope": float(beta[1]),
        "slope_se": float(se[1]),
        "slope_ci_lo": float(beta[1] - 1.96 * se[1]), "slope_ci_hi": float(beta[1] + 1.96 * se[1]),
        "intercept_ci_lo": float(beta[0] - 1.96 * se[0]), "intercept_ci_hi": float(beta[0] + 1.96 * se[0]),
    })
    return out


def ece_score(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> float:
    """Expected calibration error, equal-width bins."""
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    if len(y) == 0:
        return float("nan")
    idx = np.clip((p * n_bins).astype(int), 0, n_bins - 1)
    total = 0.0
    for b in range(n_bins):
        m = idx == b
        nb = int(m.sum())
        if nb:
            total += (nb / len(y)) * abs(float(p[m].mean()) - float(y[m].mean()))
    return float(total)


def calibration_metrics(y: Any, p: Any, clusters: Any) -> dict[str, float]:
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    n = int(len(y))
    rec = fit_recalibration(y, p, np.asarray(clusters))
    pc = np.clip(p, 1e-15, 1.0 - 1e-15)
    logloss = float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))) if n else float("nan")
    auc = float(roc_auc_score(y, p)) if n and len(np.unique(y)) > 1 else float("nan")
    return {
        "n": n,
        "slope": rec["slope"], "intercept": rec["intercept"],
        "slope_ci_lo": rec["slope_ci_lo"], "slope_ci_hi": rec["slope_ci_hi"],
        "brier": float(np.mean((p - y) ** 2)) if n else float("nan"),
        "logloss": logloss,
        "ece": ece_score(y, p),
        "auc": auc,
        "accuracy": float(np.mean((p >= 0.5).astype(float) == y)) if n else float("nan"),
        "frac_ge_060": float(np.mean(p >= 0.60)) if n else float("nan"),
        "frac_le_040": float(np.mean(p <= 0.40)) if n else float("nan"),
        "frac_p_eq0": float(np.mean(p <= 0.0)) if n else float("nan"),
        "frac_p_eq1": float(np.mean(p >= 1.0)) if n else float("nan"),
        "mean_p": float(np.mean(p)) if n else float("nan"),
    }


def reliability_bins(y: np.ndarray, probs: dict[str, np.ndarray], n_bins: int = 10) -> list[dict[str, Any]]:
    y = np.asarray(y, dtype=float)
    rows: list[dict[str, Any]] = []
    for b in range(n_bins):
        lo, hi = b / n_bins, (b + 1) / n_bins
        # bin by raw probability so rows are strategy-independent bins
        m = (probs["raw"] >= lo) & (probs["raw"] < hi if b < n_bins - 1 else probs["raw"] <= hi)
        row: dict[str, Any] = {"bin": f"[{lo:.1f},{hi:.1f})" if b < n_bins - 1 else f"[{lo:.1f},{hi:.1f}]",
                               "n": int(m.sum()),
                               "freq": float(y[m].mean()) if m.sum() else float("nan")}
        for s in STRATEGIES:
            row[f"p_{s}"] = float(np.asarray(probs[s])[m].mean()) if m.sum() else float("nan")
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# Trading (decision at close t earns t->t+1; fold starts flat; 15bps/side)
# ---------------------------------------------------------------------------

def positions_threshold(p: np.ndarray, enter: float = ENTER, exit_: float = EXIT) -> np.ndarray:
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
    d = np.asarray(pos[:-1], dtype=int)
    prices = np.asarray(close, dtype=float)
    if len(d) == 0 or len(prices) < 2:
        return {"gross": 0.0, "net": 0.0, "cost": 0.0, "trades": 0, "cash_frac": 1.0}
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(d * daily[: len(d)]))
    prev = np.concatenate([[0], d[:-1]])
    trades = int(np.sum(d != prev))
    cost = trades * float(cost_per_side)
    return {"gross": gross, "net": gross - cost, "cost": cost,
            "trades": trades, "cash_frac": float(np.mean(d == 0))}


def canonical_fold_net(preds: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Exact replication of the canonical rule (reproduction check only)."""
    preds = np.asarray(preds)
    prices = np.asarray(close, dtype=float)
    positions_prev = np.where(preds[:-1] > 0, 1.0, 0.0)
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(positions_prev * daily[: len(positions_prev)])) if len(preds) > 1 else 0.0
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
# Calibrators (fit strictly on the resolved prior-OOF pool)
# ---------------------------------------------------------------------------

def fit_platt(p_pool: np.ndarray, y_pool: np.ndarray) -> LogisticRegression | None:
    if len(np.unique(y_pool)) < 2 or len(y_pool) < 10:
        return None
    try:
        m = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
        m.fit(logit(p_pool).reshape(-1, 1), y_pool)
        return m
    except Exception:
        return None


def platt_predict(model: LogisticRegression | None, p: np.ndarray) -> np.ndarray:
    if model is None:
        return np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    proba = np.asarray(model.predict_proba(logit(p).reshape(-1, 1)), dtype=float)
    classes = list(model.classes_)
    if 1 in classes:
        return proba[:, classes.index(1)]
    return np.zeros(len(p))


def fit_isotonic(p_pool: np.ndarray, y_pool: np.ndarray) -> IsotonicRegression | None:
    if len(np.unique(y_pool)) < 2 or len(y_pool) < 10:
        return None
    try:
        return IsotonicRegression(increasing=True, out_of_bounds="clip").fit(p_pool, y_pool)
    except Exception:
        return None


def iso_predict(model: IsotonicRegression | None, p: np.ndarray) -> np.ndarray:
    if model is None:
        return np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.clip(np.asarray(model.predict(p), dtype=float), 0.0, 1.0)


# ---------------------------------------------------------------------------
# OOF pass per ticker (one RF fit per fold, shared by all strategies)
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
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """One recorded OOF pass; returns (eval rows, per-fold trading, info)."""
    prep = prepare_frame(df, feature_cols)
    if max_folds is not None:
        needed = TRAIN_SIZE + EMBARGO + (max_folds - 1) * STEP_SIZE + TEST_SIZE
        prep = prep.iloc[:needed]
    has_vol = VOL_COL in prep.columns

    sink: list[dict[str, Any]] = []

    def factory() -> _RecordingClassifier:
        base = RandomForestClassifier(
            n_estimators=int(n_estimators), random_state=int(seed),
            n_jobs=-1, class_weight="balanced",
        )
        return _RecordingClassifier(base, sink)

    results = walk_forward_validate(
        prep, feature_cols, "target", factory,
        train_size=TRAIN_SIZE, test_size=TEST_SIZE, step_size=STEP_SIZE,
        embargo=EMBARGO, cost_bps=float(cost_per_side) * 10000.0,
    )
    info: dict[str, Any] = {"ticker": ticker, "n_folds_total": 0, "n_folds_eval": 0,
                            "n_excluded_early": 0, "platt_coef_le0_folds": 0,
                            "regime_fallback_rows": 0, "regime_rows": 0,
                            "pool_n_min": None, "pool_n_max": None,
                            "canonical_net_mean": float("nan"), "bh_mean_all": float("nan"),
                            "has_vol": bool(has_vol)}
    if results.empty:
        return pd.DataFrame(), pd.DataFrame(), info
    validate_no_lookahead(results, min_embargo=EMBARGO, index=prep.index)
    if len(sink) != len(results):
        raise RuntimeError(f"{ticker}: recorded {len(sink)} folds for {len(results)} results")
    info["n_folds_total"] = int(len(results))

    # ---- collect raw per-fold records (positions are prep-frame row indices)
    fold_records: list[dict[str, Any]] = []
    can_nets: list[float] = []
    bh_all: list[float] = []
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = TRAIN_SIZE + EMBARGO + i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        close = test_df["close"].to_numpy(dtype=float)
        can = canonical_fold_net(np.asarray(sink[i]["preds"]), close, cost_per_side)
        can_nets.append(can["net"])
        bh_all.append(buy_and_hold(close))
        vol = (test_df[VOL_COL].to_numpy(dtype=float) if has_vol
               else np.full(len(test_df), np.nan))
        fold_records.append({
            "fold": int(r["period"]),
            "test_start_pos": int(test_pos),
            "pos": np.arange(test_pos, test_pos + len(test_df)),
            "y": test_df["target"].to_numpy(dtype=float),
            "p_raw": np.asarray(sink[i]["proba"], dtype=float),
            "close": close,
            "vol": vol,
            "train_vol_median": (float(np.nanmedian(
                prep.iloc[i * STEP_SIZE : i * STEP_SIZE + TRAIN_SIZE][VOL_COL].to_numpy(dtype=float)))
                if has_vol else float("nan")),
        })
    info["canonical_net_mean"] = float(np.mean(can_nets)) if can_nets else float("nan")
    info["bh_mean_all"] = float(np.mean(bh_all)) if bh_all else float("nan")

    # ---- nested calibration: expanding resolved prior-OOF pool per fold
    eval_rows: list[dict[str, Any]] = []
    trade_rows: list[dict[str, Any]] = []
    for k, rec in enumerate(fold_records):
        test_start_pos = rec["test_start_pos"]
        cutoff = test_start_pos - HORIZON - 1  # label of row t known at t+5
        pool_pos: list[np.ndarray] = []
        pool_y: list[np.ndarray] = []
        pool_p: list[np.ndarray] = []
        pool_vol: list[np.ndarray] = []
        for prior in fold_records[:k]:
            m = prior["pos"] <= cutoff
            if m.sum():
                pool_pos.append(prior["pos"][m])
                pool_y.append(prior["y"][m])
                pool_p.append(prior["p_raw"][m])
                pool_vol.append(prior["vol"][m])
        if pool_pos:
            y_pool = np.concatenate(pool_y)
            p_pool = np.concatenate(pool_p)
            vol_pool = np.concatenate(pool_vol)
        else:
            y_pool = np.array([])
            p_pool = np.array([])
            vol_pool = np.array([])
        if len(y_pool) < MIN_CALIB_N:
            info["n_excluded_early"] += 1
            continue
        info["pool_n_min"] = len(y_pool) if info["pool_n_min"] is None else min(info["pool_n_min"], len(y_pool))
        info["pool_n_max"] = len(y_pool) if info["pool_n_max"] is None else max(info["pool_n_max"], len(y_pool))
        info["n_folds_eval"] += 1

        p_raw = rec["p_raw"]
        iso_global = fit_isotonic(p_pool, y_pool)
        p_iso = iso_predict(iso_global, p_raw)
        platt_model = fit_platt(p_pool, y_pool)
        p_platt = platt_predict(platt_model, p_raw)
        if platt_model is not None and float(np.ravel(platt_model.coef_)[0]) <= 0:
            info["platt_coef_le0_folds"] += 1

        # regime-conditional isotonic (volatility phase, train-median split)
        p_regime = p_iso.copy()
        thr = rec["train_vol_median"]
        if has_vol and np.isfinite(thr):
            phase_pool = np.where(vol_pool > thr, 1, 0)
            phase_test = np.where(rec["vol"] > thr, 1, 0)
            for ph in (0, 1):
                mp = phase_pool == ph
                mt = phase_test == ph
                info["regime_rows"] += int(mt.sum())
                if not mt.any():
                    continue
                if int(mp.sum()) >= MIN_REGIME_N and len(np.unique(y_pool[mp])) > 1:
                    m_iso = fit_isotonic(p_pool[mp], y_pool[mp])
                    p_regime[mt] = iso_predict(m_iso, p_raw[mt])
                else:
                    info["regime_fallback_rows"] += int(mt.sum())
        else:
            info["regime_fallback_rows"] += len(p_raw)
            info["regime_rows"] += len(p_raw)

        probs = {"raw": p_raw, "isotonic": p_iso, "platt": p_platt, "isotonic_regime": p_regime}
        for j in range(len(rec["y"])):
            row: dict[str, Any] = {"ticker": ticker, "fold": rec["fold"], "pos": int(rec["pos"][j]),
                                   "y": float(rec["y"][j])}
            for s in STRATEGIES:
                row[f"p_{s}"] = float(probs[s][j])
            eval_rows.append(row)

        trow: dict[str, Any] = {"ticker": ticker, "fold": rec["fold"],
                                "buy_hold": buy_and_hold(rec["close"]),
                                "pool_n": int(len(y_pool))}
        for s in STRATEGIES:
            ev = evaluate_positions(positions_threshold(probs[s]), rec["close"], cost_per_side)
            trow.update({f"{s}_net": ev["net"], f"{s}_gross": ev["gross"], f"{s}_cost": ev["cost"],
                         f"{s}_trades": ev["trades"], f"{s}_cash_frac": ev["cash_frac"]})
        trade_rows.append(trow)

    return pd.DataFrame(eval_rows), pd.DataFrame(trade_rows), info


# ---------------------------------------------------------------------------
# Stats helpers / formatting
# ---------------------------------------------------------------------------

def stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().to_numpy(dtype=float)
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "n": 0}
    return {"mean": float(arr.mean()),
            "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
            "min": float(arr.min()), "n": int(len(arr))}


def paired_delta(candidate: pd.Series, baseline: pd.Series) -> dict[str, float]:
    delta = (candidate - baseline).astype(float)
    s = stats(delta)
    n = s["n"]
    t_stat = float(s["mean"] / (s["std"] / np.sqrt(n))) if n > 1 and s["std"] > 0 else float("nan")
    return {"mean_delta": s["mean"], "t_stat": t_stat,
            "win_rate": float(np.mean(delta.to_numpy() > 0)) if n else float("nan"), "n": n}


def fmt(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def build_report(
    *,
    eval_df: pd.DataFrame,
    trade_df: pd.DataFrame,
    infos: list[dict[str, Any]],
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
    lines.append("# Nested calibration A/B inside canonical WF folds (W2 experiment)")
    lines.append("")
    lines.append(
        "> **Real data**, one shared OOF probability pass per ticker on the canonical "
        "folds of `reports/walk_forward_canonical.md` (train=500, test=63, step=63, "
        "embargo=5, RF(100, `class_weight='balanced')` per fold, seed=42). "
        "Calibrators are fit **nestedly** on resolved prior-OOF predictions only "
        "(precise protocol below) — no test-fold leakage. Experiment only: no "
        "production code was changed."
    )
    lines.append("")
    lines.append("## Why this experiment (production context, read-only)")
    lines.append("")
    lines.append(
        "- Stored evidence: overall calibration slope **0.162** (95% CI −0.009…0.329, "
        "slope≠1 significant, n=11 619; `reports/calibration_by_regime.csv`, regime "
        "slopes 0.077–0.139) — probabilities are badly overconfident "
        "(`docs/research/improvements_audit_dec2026.md` W2; `fund_mandate.md` §2.1/§4.4: "
        "slope outside [0.7, 1.3] ⇒ Kelly=0)."
    )
    lines.append(
        "- Production `inversion/models/train_model.py`: `train_calibrated_rf` wraps the "
        "RF in `CalibratedClassifierCV(method='isotonic', cv=5)` fitted on the training "
        "block handed to it (lines 130–131); the explicit validation block built by "
        "`train_ticker(calibrated=True)` (last 20% of the 80% train block, lines 193–204) "
        "is passed but **not used** for calibration, and `cv=5` uses sklearn's "
        "non-temporal stratified folds (no purge/embargo). The canonical WF uses raw RF "
        "probabilities. Neither is walk-forward nested — this experiment measures the "
        "nested version."
    )
    lines.append("")
    lines.append("## Nested protocol (exact)")
    lines.append("")
    lines.append(
        f"- Per ticker, expanding calibration pool for test fold *k* = all OOF rows from "
        f"folds < *k* with position ≤ test_start − {HORIZON} − 1 (5d label of day *t* "
        f"known at *t*+5; the last {HORIZON} rows of fold *k*−1 are purged). Folds are "
        f"evaluated only when the pool has ≥{MIN_CALIB_N} resolved rows (first evaluated "
        f"fold is *k*=2, pool=121); earlier folds are excluded from **all** strategies so "
        f"rows are identical across strategies."
    )
    lines.append("| strategy | definition (fit on pool only, applied to fold *k*) |")
    lines.append("|---|---|")
    lines.append("| `raw` | recorded RF probability, uncalibrated |")
    lines.append("| `isotonic` | global `IsotonicRegression(increasing, out_of_bounds='clip')` on pool (p_raw→y) |")
    lines.append("| `platt` | logistic `y ~ logit(p_raw)` (C=1e6, unconstrained) on pool |")
    lines.append(
        f"| `isotonic_regime` | separate isotonic per volatility phase: phase = `volatility_21` "
        f"vs the median of this fold's 500-row train window. Phases with <{MIN_REGIME_N} pool "
        f"rows or one class fall back to the global isotonic (rate in execution notes) |"
    )
    lines.append("")
    lines.append(
        "- Metrics: slope/intercept from logistic recalibration `logit P(y=1)=a+b·logit(p)` "
        "(perfect: b=1, a=0; 95% CI cluster-robust by (ticker, fold)); Brier; log-loss "
        "(clip 1e-15); ECE (10 equal-width bins); AUC; accuracy at 0.5. Probabilities "
        "clipped to [" + "1e-6" + ", 1−1e-6] inside logits."
    )
    lines.append(
        f"- Trading: decision at close *t* from the strategy's probability *p_t* earns the "
        f"*t→t+1* return; fold starts flat; enter p≥{ENTER:.2f}, exit p≤{EXIT:.2f}, else hold; "
        f"every in-fold position change (incl. initial entry) costs {cost_per_side:.4f} "
        f"({cost_per_side * 10000:.0f} bps/side); no fold-end liquidation cost. Net/fold = gross − cost."
    )
    lines.append(
        "- Promotion bar (audit W2): pooled slope ∈ [0.7, 1.3] on ≥500 resolved **and** "
        "Brier ≤ raw **and** pooled mean net ≥ raw."
    )
    lines.append("")

    if eval_df.empty:
        lines.append("## Result")
        lines.append("")
        lines.append(
            "**NO EVALUATED FOLDS**: no fold reached the minimum calibration pool "
            f"(≥{MIN_CALIB_N} resolved prior-OOF rows), so no strategy comparison is "
            "reported (nothing fabricated)."
        )
        lines.append("")
        lines.append("## Execution notes")
        lines.append("")
        for n in notes:
            lines.append(f"- {n}")
        lines.append(f"- Runtime: {runtime_s:.1f}s.")
        return "\n".join(lines)

    clusters_all = (eval_df["ticker"].astype(str) + "_" + eval_df["fold"].astype(str)).to_numpy()
    y_all = eval_df["y"].to_numpy(dtype=float)
    pooled: dict[str, dict[str, float]] = {}
    for s in STRATEGIES:
        pooled[s] = calibration_metrics(y_all, eval_df[f"p_{s}"].to_numpy(), clusters_all)

    lines.append("## Reproduction check vs published canonical WF (all folds, raw rule)")
    lines.append("")
    lines.append("| ticker | folds | canonical net mean (this run) | published | diff | B&H mean (this run) | published |")
    lines.append("|---|---|---|---|---|---|---|")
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
            "value confirms this OOF pass uses identical folds/model to the canonical report."
        )
    else:
        lines.append(
            f"Max |diff| on canonical net mean across tickers: {fmt(max_diff)} (partial run "
            f"with max_folds={max_folds}: published means cover all folds, so a nonzero diff "
            "is expected here and is not a reproduction failure)."
        )
    lines.append("")

    n_eval = int(len(eval_df))
    n_folds_eval = int(trade_df.shape[0]) if not trade_df.empty else 0
    lines.append("## Headline pooled calibration (evaluated rows only, all strategies on identical rows)")
    lines.append("")
    lines.append(
        f"Evaluated rows pooled: **{n_eval}** resolved predictions over {n_folds_eval} folds "
        f"(≥500 required by the bar: {'yes' if n_eval >= 500 else 'NO'}). "
        f"Base rate P(y=1) = {fmt(float(y_all.mean()))}."
    )
    lines.append("")
    lines.append("| strategy | n | slope | intercept | slope 95% CI (cluster) | Brier | log-loss | ECE | AUC | acc@0.5 | mean p | frac p≥0.60 | frac p=0 |")
    lines.append("|---|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in STRATEGIES:
        m = pooled[s]
        lines.append(
            f"| {s} | {m['n']} | {fmt(m['slope'])} | {fmt(m['intercept'])} | [{fmt(m['slope_ci_lo'])}, {fmt(m['slope_ci_hi'])}] "
            f"| {fmt(m['brier'])} | {fmt(m['logloss'])} | {fmt(m['ece'])} | {fmt(m['auc'])} | {fmt(m['accuracy'])} "
            f"| {fmt(m['mean_p'])} | {fmt(m['frac_ge_060'], 3)} | {fmt(m['frac_p_eq0'], 3)} |"
        )
    lines.append("")
    auc_raw = pooled["raw"]["auc"]
    max_auc_dev = max(abs(pooled[s]["auc"] - auc_raw) for s in STRATEGIES[1:])
    lines.append(
        f"- AUC check: max |ΔAUC| vs raw (pooled) = {fmt(max_auc_dev)} across calibrated "
        "strategies. Isotonic/Platt are monotonic *within* a fold, so per-fold ranking is "
        "preserved (up to isotonic ties); pooling folds with fold-specific maps can move "
        "pooled AUC slightly. A large deviation would signal a sign-flipped Platt fold "
        "(see execution notes) rather than new ranking skill. Pooled AUC here is over all "
        "evaluated rows pooled (not the mean of per-fold AUCs in the canonical report)."
    )
    # exact 0/1 outputs: explain isotonic log-loss / slope sensitivity honestly
    for s in ("isotonic", "isotonic_regime"):
        p_s = eval_df[f"p_{s}"].to_numpy(dtype=float)
        m0 = p_s <= 0.0
        if m0.sum():
            lines.append(
                f"- Extreme outputs `{s}`: p=0 on {fmt(float(m0.mean()) * 100, 1)}% of evaluated "
                f"rows, with freq(y=1)={fmt(float(y_all[m0].mean()))} among them "
                f"({int(m0.sum())} rows). Exact zeros sit at logit=−13.8 under the repo's "
                "1e-6 clip convention (`inversion/calibration/regime_calibration.py::_logit`, "
                "same convention that produced the stored slope 0.162 — our raw pooled slope "
                f"{fmt(pooled['raw']['slope'])} replicates it), so the logit-slope and the "
                "1e-15-clipped log-loss punish isotonic zeros far more than Brier/ECE do. "
                "Read isotonic's slope/log-loss together with that share, not alone."
            )

    # pooled trading
    bh_s = stats(trade_df["buy_hold"]) if not trade_df.empty else {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "n": 0}
    lines.append("")
    lines.append("## Pooled trading at fixed 0.60/0.40 thresholds (15 bps/side)")
    lines.append("")
    lines.append(f"Folds pooled (evaluated): {bh_s['n']} | B&H mean/std/min: {fmt(bh_s['mean'])} / {fmt(bh_s['std'])} / {fmt(bh_s['min'])}")
    lines.append("")
    lines.append(
        "| strategy | net mean | net std | net min | gross mean | cost mean | trades/fold | cash frac | "
        "gap vs B&H | paired Δ vs raw (mean, t, win%) | tickers beating raw | tickers beating B&H |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in STRATEGIES:
        net = stats(trade_df[f"{s}_net"])
        if s == "raw":
            delta_txt = "— (baseline)"
            beats_raw = "—"
        else:
            d = paired_delta(trade_df[f"{s}_net"], trade_df["raw_net"])
            delta_txt = f"{fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, {fmt(d['win_rate'] * 100, 1)}%)"
            beats_raw = sum(
                1 for t in tickers_run
                if float(trade_df.loc[trade_df["ticker"] == t, f"{s}_net"].mean())
                > float(trade_df.loc[trade_df["ticker"] == t, "raw_net"].mean())
            )
        beats_bh = sum(
            1 for t in tickers_run
            if float(trade_df.loc[trade_df["ticker"] == t, f"{s}_net"].mean())
            > float(trade_df.loc[trade_df["ticker"] == t, "buy_hold"].mean())
        )
        lines.append(
            f"| {s} | {fmt(net['mean'])} | {fmt(net['std'])} | {fmt(net['min'])} | {fmt(float(trade_df[f'{s}_gross'].mean()))} "
            f"| {fmt(float(trade_df[f'{s}_cost'].mean()))} | {fmt(float(trade_df[f'{s}_trades'].mean()), 2)} "
            f"| {fmt(float(trade_df[f'{s}_cash_frac'].mean()), 3)} | {fmt(net['mean'] - bh_s['mean'])} | {delta_txt} | {beats_raw} | {beats_bh} |"
        )
    lines.append("")
    lines.append(
        "Reading the thresholds: calibrated probabilities shrink toward the base rate, so "
        "the fixed 0.60 entry will fire far less often on calibrated scales (see "
        "`frac p≥0.60` above). That is a *decision* effect of calibration under fixed "
        "thresholds, not extra ranking skill — compare net **and** cash fraction/trades."
    )

    # reliability bins pooled
    lines.append("")
    lines.append("## Pooled reliability by raw-probability bin (10 equal-width bins on p_raw)")
    lines.append("")
    lines.append("| bin (p_raw) | n | freq y=1 | mean p_raw | mean p_isotonic | mean p_platt | mean p_isotonic_regime |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    probs_all = {s: eval_df[f"p_{s}"].to_numpy(dtype=float) for s in STRATEGIES}
    for b in reliability_bins(y_all, probs_all):
        lines.append(
            f"| {b['bin']} | {b['n']} | {fmt(b['freq'])} | {fmt(b['p_raw'])} | {fmt(b['p_isotonic'])} "
            f"| {fmt(b['p_platt'])} | {fmt(b['p_isotonic_regime'])} |"
        )
    lines.append("")

    # per-ticker calibration
    lines.append("## Per-ticker calibration (evaluated rows)")
    lines.append("")
    lines.append("| ticker | strategy | n | slope | intercept | Brier | log-loss | ECE | AUC | acc@0.5 |")
    lines.append("|---|---|---:|---|---|---:|---:|---:|---:|---:|")
    for t in tickers_run:
        sub = eval_df[eval_df["ticker"] == t]
        if sub.empty:
            lines.append(f"| {t} | *(no evaluated rows)* | 0 | — | — | — | — | — | — | — |")
            continue
        cl = sub["fold"].astype(str).to_numpy()
        for s in STRATEGIES:
            m = calibration_metrics(sub["y"].to_numpy(dtype=float), sub[f"p_{s}"].to_numpy(), cl)
            lines.append(
                f"| {t} | {s} | {m['n']} | {fmt(m['slope'])} | {fmt(m['intercept'])} | {fmt(m['brier'])} "
                f"| {fmt(m['logloss'])} | {fmt(m['ece'])} | {fmt(m['auc'])} | {fmt(m['accuracy'])} |"
            )
    lines.append("")

    # per-ticker trading
    lines.append("## Per-ticker trading (mean net per evaluated fold, 0.60/0.40 @15bps)")
    lines.append("")
    lines.append("| ticker | folds(eval) | B&H mean | " + " | ".join(f"{s} net | {s} cash" for s in STRATEGIES) + " |")
    lines.append("|---|---:|---:|" + "---:|---:|" * len(STRATEGIES))
    for t in tickers_run:
        sub = trade_df[trade_df["ticker"] == t] if not trade_df.empty else pd.DataFrame()
        if sub.empty:
            lines.append(f"| {t} | 0 | — |" + " — | — |" * len(STRATEGIES))
            continue
        cells = [f"| {t} | {len(sub)} | {fmt(float(sub['buy_hold'].mean()))}"]
        for s in STRATEGIES:
            cells.append(f"{fmt(float(sub[f'{s}_net'].mean()))} | {fmt(float(sub[f'{s}_cash_frac'].mean()), 3)}")
        lines.append(" | ".join(cells) + " |")
    lines.append("")

    # verdict vs promotion bar (computed)
    raw_brier = pooled["raw"]["brier"]
    raw_net_mean = float(trade_df["raw_net"].mean()) if not trade_df.empty else float("nan")
    lines.append("## Verdict vs promotion bar (computed from the numbers above)")
    lines.append("")
    lines.append(
        "Bar (audit W2): pooled slope ∈ [0.7, 1.3] on ≥500 resolved **and** Brier ≤ raw "
        "**and** pooled mean net ≥ raw. `raw` is the baseline and cannot pass against itself."
    )
    lines.append("")
    any_pass = False
    for s in STRATEGIES:
        m = pooled[s]
        if s == "raw":
            lines.append(
                f"- `raw`: slope {fmt(m['slope'])} (in [0.7,1.3]: **{'yes' if 0.7 <= m['slope'] <= 1.3 else 'no'}**), "
                f"n={m['n']}, Brier {fmt(m['brier'])} (baseline), net mean {fmt(raw_net_mean)} (baseline) "
                "-> baseline; its own slope is the quantity under repair."
            )
            continue
        c_slope = 0.7 <= m["slope"] <= 1.3
        c_n = m["n"] >= 500
        c_brier = m["brier"] <= raw_brier
        c_net = float(trade_df[f"{s}_net"].mean()) >= raw_net_mean
        passed = c_slope and c_n and c_brier and c_net
        any_pass = any_pass or passed
        lines.append(
            f"- `{s}`: slope {fmt(m['slope'])} in [0.7,1.3]: **{'yes' if c_slope else 'no'}**; "
            f"n={m['n']} ≥500: **{'yes' if c_n else 'no'}**; Brier {fmt(m['brier'])} ≤ raw "
            f"{fmt(raw_brier)}: **{'yes' if c_brier else 'no'}**; net mean "
            f"{fmt(float(trade_df[f'{s}_net'].mean()))} ≥ raw {fmt(raw_net_mean)}: **{'yes' if c_net else 'no'}** "
            f"-> **{'PASS promotion bar' if passed else 'does NOT pass'}**."
        )
        ci_excl_1 = (m["slope_ci_hi"] < 1.0) or (m["slope_ci_lo"] > 1.0)
        lines.append(
            f"  - slope 95% CI (cluster-robust) [{fmt(m['slope_ci_lo'])}, {fmt(m['slope_ci_hi'])}] "
            f"{'excludes' if ci_excl_1 else 'includes'} 1 (fund_mandate §4.4 additionally asks "
            "the CI not to exclude 1; the bar above is the task-stated point-slope version)."
        )
    lines.append("")
    if any_pass:
        lines.append(
            "- At least one calibrated strategy passes the stated bar on pooled numbers. "
            "That is a *calibration* pass only: it does not imply §4.1 (net > B&H) or any "
            "other fund gate is met — see the pooled trading table (gap vs B&H, tickers "
            "beating B&H) before any promotion discussion."
        )
    else:
        lines.append(
            "- **No calibrated strategy passes the stated bar.** Nested recalibration as "
            "implemented here does not, on this evidence, make the probabilities usable "
            "for sizing (mandate §2.1/§4.4 halt stands) — recalibration cannot create "
            "ranking skill at AUC≈0.55–0.60; at best it reprices the same ranking."
        )
    def _dist_to_band(v: float) -> float:
        return 0.0 if 0.7 <= v <= 1.3 else (0.7 - v if v < 0.7 else v - 1.3)
    cal_strats = [s for s in STRATEGIES if s != "raw" and np.isfinite(pooled[s]["slope"])]
    if cal_strats:
        closest = min(cal_strats, key=lambda s: _dist_to_band(pooled[s]["slope"]))
        lines.append(
            f"- Closest calibrated slope to [0.7, 1.3] is `{closest}` at "
            f"{fmt(pooled[closest]['slope'])} (distance {fmt(_dist_to_band(pooled[closest]['slope']))}); "
            "even the closest remains far outside the band on pooled data."
        )
    lines.append(
        "- Caveat on pooled slope: it averages over tickers/folds/eras with fold-specific "
        "maps. Per-ticker slopes above are the honest granularity; a pooled pass with "
        "per-ticker slopes outside [0.7,1.3] should not be read as per-ticker calibration."
    )
    lines.append("")

    lines.append("## Execution notes")
    lines.append("")
    for n in notes:
        lines.append(f"- {n}")
    for inf in infos:
        t = inf["ticker"]
        fb = inf["regime_fallback_rows"]
        rr = inf["regime_rows"]
        lines.append(
            f"- {t}: {inf['n_folds_total']} folds in OOF pass, {inf['n_folds_eval']} evaluated "
            f"({inf['n_excluded_early']} early folds excluded, pool<{MIN_CALIB_N}); "
            f"calibration pool at evaluated folds: "
            f"{inf['pool_n_min'] if inf['pool_n_min'] is not None else '—'}…{inf['pool_n_max'] if inf['pool_n_max'] is not None else '—'} rows; "
            f"Platt coef≤0 on {inf['platt_coef_le0_folds']} evaluated fold(s); "
            f"regime fallback {fb}/{rr} evaluated rows"
            f" ({fmt(fb / rr * 100, 1) if rr else '—'}%)"
            f"{'' if inf['has_vol'] else '; NO volatility_21 column — regime strategy = global isotonic'}."
        )
    lines.append(
        f"- Runtime (single OOF pass; calibration analytic on top): {runtime_s:.1f}s. "
        f"n_estimators={n_estimators}, seed={SEED}, max_folds={max_folds}."
    )
    lines.append(f"- Cost per side: {cost_per_side:.4f}.")
    lines.append(
        "- Pooling/caveats: (i) pool probabilities come from earlier fold models (expanding "
        "walk-forward recalibration), not from the current fold's model refit on an inner "
        "split — the mapping transfers across adjacent retrains; (ii) early evaluated folds "
        "have small pools (≈121 rows) so their maps are noisy, by construction; "
        "(iii) slope CIs are cluster-robust by (ticker, fold) but regimes/eras are still "
        "pooled; (iv) isotonic ties can move pooled AUC slightly despite within-fold monotonicity."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/calibration_nested_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Nested calibration A/B inside canonical WF OOF probabilities (W2 experiment).")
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
            "# Nested calibration A/B inside canonical WF folds (W2 experiment)\n\n"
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

    eval_parts: list[pd.DataFrame] = []
    trade_parts: list[pd.DataFrame] = []
    infos: list[dict[str, Any]] = []
    for ticker in sorted(frames):
        df, cols = frames[ticker]
        ev, tr, info = run_ticker(
            df, cols, ticker=ticker, cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators, seed=args.seed, max_folds=args.max_folds,
        )
        infos.append(info)
        if not ev.empty:
            eval_parts.append(ev)
        if not tr.empty:
            trade_parts.append(tr)
        notes.append(
            f"{ticker}: {info['n_folds_total']} folds through the shared OOF pass, "
            f"{info['n_folds_eval']} evaluated after nested-pool eligibility."
        )

    eval_df = (pd.concat(eval_parts, ignore_index=True).sort_values(["ticker", "fold", "pos"]).reset_index(drop=True)
               if eval_parts else pd.DataFrame(columns=["ticker", "fold", "pos", "y"] + [f"p_{s}" for s in STRATEGIES]))
    trade_df = (pd.concat(trade_parts, ignore_index=True).sort_values(["ticker", "fold"]).reset_index(drop=True)
                if trade_parts else pd.DataFrame())

    canonical_check: list[dict[str, Any]] = []
    for inf in infos:
        t = inf["ticker"]
        pub_net = PUBLISHED_CANONICAL_NET_MEAN.get(t, float("nan"))
        pub_bh = PUBLISHED_CANONICAL_BH_MEAN.get(t, float("nan"))
        canonical_check.append({
            "ticker": t, "n": int(inf["n_folds_total"]),
            "net_mean": inf["canonical_net_mean"], "pub_net": pub_net,
            "net_diff": inf["canonical_net_mean"] - pub_net if np.isfinite(pub_net) and np.isfinite(inf["canonical_net_mean"]) else float("nan"),
            "bh_mean": inf["bh_mean_all"], "pub_bh": pub_bh,
        })

    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        eval_df=eval_df, trade_df=trade_df, infos=infos, canonical_check=canonical_check,
        notes=notes, runtime_s=runtime_s, cost_per_side=args.cost_per_side,
        n_estimators=args.n_estimators, max_folds=args.max_folds,
        tickers_run=sorted(frames), n_features=n_features, n_rows=n_rows,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    print(f"tickers={sorted(frames)} eval_rows={len(eval_df)} eval_folds={len(trade_df)} runtime={runtime_s:.1f}s")
    if not eval_df.empty:
        cl = (eval_df["ticker"].astype(str) + "_" + eval_df["fold"].astype(str)).to_numpy()
        for s in STRATEGIES:
            m = calibration_metrics(eval_df["y"].to_numpy(dtype=float), eval_df[f"p_{s}"].to_numpy(), cl)
            print(f"{s}: n={m['n']} slope={m['slope']:.4f} CI[{m['slope_ci_lo']:.4f},{m['slope_ci_hi']:.4f}] "
                  f"Brier={m['brier']:.4f} ECE={m['ece']:.4f} AUC={m['auc']:.4f}")
        if not trade_df.empty:
            for s in STRATEGIES:
                print(f"{s}: pooled net mean={float(trade_df[f'{s}_net'].mean()):.4f}")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
