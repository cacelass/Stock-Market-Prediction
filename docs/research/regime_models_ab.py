"""Regime-specific models A/B on the canonical walk-forward folds.

Experiment only (no production code touched). Question:
``inversion/models/regime_models.py`` trains one RF per bull/bear/neutral regime on a
single 80/20 split and has never been A/B'd in the walk-forward campaign. Does splitting
the model by market regime beat one global model out of sample, on identical folds?

Arms (same folds, same train/test rows, same RF hyperparameters):
1. ``global``             canonical RF on every train row (baseline, reproduced).
2. ``regime_models``      one RF per vol regime (low/mid/high), trained only on the TRAIN
                          rows of that regime. A regime with < ``MIN_REGIME_TRAIN`` rows
                          (or a single class) falls back to the global model; the fallback
                          is counted per fold and declared in the report.
3. ``regime_models_soft`` probability = inverse-distance mix of the three regime models
                          around the row's rolling vol (distance to each regime's TRAIN
                          median vol). Simple variant; no extra fits.
4. ``global_regime_feat`` global RF with the regime one-hot appended as extra features
                          (does giving the RF the regime directly help?).

Regime (causal): 20-day rolling std of daily close returns; row t uses closes up to t.
low/mid/high = terciles of that vol over the fold's TRAIN window only (the convention of
``threshold_regime_ab.py``). Test rows are labelled with the train quantiles; a NaN vol
(the first 19 rows of a ticker) is labelled mid.

Why this regime and not another existing function: ``inversion/regime/`` only contains
``temporal_clustering.py`` (a correlation-state KMeans, not a volatility thresholder);
``inversion/features/regime_detection.detect_regimes`` labels 4629/4638 AAPL rows
'neutral' (9 'bear', 0 'bull') on this data, so it cannot split a train window into
usable subsets; ``MarketRegime`` is a GMM that persists models to disk. The
pre-registered vol-tercile phase is the simplest causal regime that actually
partitions the data. ``train_regime_models`` itself cannot be reused inside the WF:
it does its own 80/20 split and writes ``models/regime_<TICKER>.pkl`` (a side effect
outside this experiment's owned files), so only its idea is A/B'd here. Its RF
config (max_depth=5, min_samples_leaf=50) is also not used: all arms share the
canonical RF so the comparison isolates the regime split, not the hyperparameters.

Protocol identical to ``scripts/walk_forward_canonical.py`` (read-only reuse): rolling
train=500 / test=63 / step=63, embargo=5 (>= 5-day label horizon), RF(100,
class_weight='balanced') refit per fold, seed 42, features = ``available_feature_cols``
on ``data/interim/features_*_ml_ready.csv``. Fold boundaries are produced by the
framework itself (``walk_forward_validate`` with a dummy model) and checked with
``validate_no_lookahead``, so every arm sees exactly the canonical folds. The global
arm's canonical long(pred)/cash rule is compared fold by fold against
``reports/walk_forward_canonical.md`` (parsed at runtime).

Trading / accounting: the shared decision layer is the canonical 0.60/0.40 hysteresis
band (enter p>=0.60, exit p<=0.40, else hold, flat at fold start). A decision at close t
earns the t -> t+1 close-to-close return; each position change costs 15 bps per side
(|Δpos| x cost). Net/fold = gross - cost. The band is applied identically to every arm.

Pre-stated bar for a regime arm to count as materially better: pooled paired
Δ net vs global >= +0.005/fold, paired t >= 2, and better mean net on >= 4/7 tickers.

Usage:
    uv run python docs/research/regime_models_ab.py
    uv run python docs/research/regime_models_ab.py --all-folds
    uv run python docs/research/regime_models_ab.py --max-folds 8 --tickers AAPL MSFT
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
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.backtest.walk_forward_framework import validate_no_lookahead, walk_forward_validate  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402

# Canonical walk-forward protocol (scripts/walk_forward_canonical.py).
TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
EMBARGO = 5
HORIZON = 5
DEFAULT_COST_PER_SIDE = 0.0015
DEFAULT_N_ESTIMATORS = 100
SEED = 42

# Regime definition.
VOL_WINDOW = 20
MIN_REGIME_TRAIN = 100
REGIME_NAMES = ("low", "mid", "high")
STATUS_FIT, STATUS_FEW_ROWS, STATUS_SINGLE_CLASS = 0, 1, 2

# Canonical decision layer.
ENTER = 0.60
EXIT_ = 0.40

ARMS: tuple[tuple[str, str], ...] = (
    ("global", "canonical RF on every train row (baseline)"),
    ("regime_models", "one RF per vol regime, trained on that regime's TRAIN rows only (fallback: global)"),
    ("regime_models_soft", "inverse-distance mix of the three regime models around the row's rolling vol"),
    ("global_regime_feat", "global RF + regime one-hot as extra features"),
)
ARM_METRICS = ("auc", "accuracy", "net", "gross", "cost", "trades", "turnover", "cash_frac", "exposure")

DEFAULT_MAX_FOLDS = 16
INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "regime_models_ab_report.md"


# ---------------------------------------------------------------------------
# Data / regime helpers
# ---------------------------------------------------------------------------


def prepare_frame(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    """Same preparation as the canonical runner: sort by timestamp, drop unusable rows."""
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"])
    out = out.sort_values("timestamp").set_index("timestamp")
    return out.dropna(subset=[*feature_cols, "target", "close"])


def rolling_vol(close: np.ndarray, window: int = VOL_WINDOW) -> np.ndarray:
    """Causal rolling std of daily returns: row t uses closes up to and including t."""
    ret = pd.Series(np.asarray(close, dtype=float)).pct_change()
    return ret.rolling(window, min_periods=window).std(ddof=1).to_numpy(dtype=float)


def regime_labels(vol: np.ndarray, q_lo: float, q_hi: float) -> np.ndarray:
    """Map vol to 0/1/2 (low/mid/high) with TRAIN-window cut points; NaN -> mid."""
    values = np.asarray(vol, dtype=float)
    labels = np.full(len(values), 1, dtype=int)
    if np.isfinite(q_lo) and np.isfinite(q_hi) and q_hi > q_lo:
        labels[values <= q_lo] = 0
        labels[(values > q_lo) & (values <= q_hi)] = 2
    return labels


def regime_cut_points(train_vol: np.ndarray) -> tuple[float, float]:
    """Terciles of the TRAIN window's finite vol values (NaN, NaN if too few)."""
    finite = np.asarray(train_vol, dtype=float)
    finite = finite[np.isfinite(finite)]
    if len(finite) < 20:
        return float("nan"), float("nan")
    q_lo, q_hi = np.quantile(finite, [1.0 / 3.0, 2.0 / 3.0])
    return float(q_lo), float(q_hi)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


def fit_rf(X: np.ndarray, y: np.ndarray, n_estimators: int, seed: int) -> RandomForestClassifier:
    model = RandomForestClassifier(
        n_estimators=int(n_estimators),
        random_state=int(seed),
        n_jobs=-1,
        class_weight="balanced",
    )
    return model.fit(X, y)


def pos_proba(model: Any, X: np.ndarray) -> np.ndarray:
    """P(class=1); constant when the model saw a single class."""
    classes = list(getattr(model, "classes_", [0, 1]))
    if len(classes) == 1:
        return np.full(len(X), 1.0 if classes[0] == 1 else 0.0)
    proba = np.asarray(model.predict_proba(X))
    col = classes.index(1) if 1 in classes else proba.shape[1] - 1
    return proba[:, col]


def soft_mix(regime_proba: np.ndarray, centers: np.ndarray, vol: np.ndarray, p_global: np.ndarray) -> np.ndarray:
    """Inverse-distance mix of the regime models; global where no center/vol is finite."""
    out = np.array(p_global, dtype=float, copy=True)
    if not np.isfinite(centers).any():
        return out
    dist = np.abs(np.asarray(vol, dtype=float)[:, None] - np.asarray(centers, dtype=float)[None, :])
    inv = np.where(np.isfinite(dist), 1.0 / (dist + 1e-9), 0.0)
    w_sum = inv.sum(axis=1)
    ok = w_sum > 0
    weights = inv[ok] / w_sum[ok, None]
    out[ok] = np.sum(weights * regime_proba[ok], axis=1)
    return out


# ---------------------------------------------------------------------------
# Decision layer / accounting (same conventions as threshold_regime_ab.py)
# ---------------------------------------------------------------------------


def positions_band(p: np.ndarray, enter: float = ENTER, exit_: float = EXIT_) -> np.ndarray:
    """Stateful hysteresis: enter at p>=enter, exit at p<=exit_, else hold (flat at start)."""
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
    """Net/gross/cost/trades/turnover/cash/exposure of one fold's positions."""
    pos = np.asarray(pos, dtype=float)
    prices = np.asarray(close, dtype=float)
    held = pos[:-1]
    if len(held) == 0 or len(prices) < 2:
        return {"gross": 0.0, "net": 0.0, "cost": 0.0, "trades": 0, "turnover": 0.0, "cash_frac": 1.0, "exposure": 0.0}
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(held * daily[: len(held)]))
    changes = held - np.concatenate([[0.0], held[:-1]])
    turnover = float(np.sum(np.abs(changes)))
    trades = int(np.sum(np.abs(changes) > 1e-12))
    cost = turnover * float(cost_per_side)
    return {
        "gross": gross,
        "net": gross - cost,
        "cost": cost,
        "trades": trades,
        "turnover": turnover,
        "cash_frac": float(np.mean(held == 0)),
        "exposure": float(np.mean(held)),
    }


def canonical_fold_net(preds: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Exact replication of the canonical long(pred)/cash rule (reproduction check)."""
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
# Per-ticker A/B on the canonical folds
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
    min_regime_train: int,
) -> pd.DataFrame:
    """Run all arms on the same folds; one row per fold with per-arm metrics + coverage."""
    prep = prepare_frame(df, feature_cols)
    if max_folds is not None:
        # Truncating the tail yields exactly the first max_folds canonical folds.
        needed = TRAIN_SIZE + EMBARGO + (max_folds - 1) * STEP_SIZE + TEST_SIZE
        prep = prep.iloc[:needed]

    # Fold boundaries come from the framework itself (dummy model: no training cost).
    folds = walk_forward_validate(
        prep,
        feature_cols,
        "target",
        lambda: DummyClassifier(strategy="prior"),
        train_size=TRAIN_SIZE,
        test_size=TEST_SIZE,
        step_size=STEP_SIZE,
        embargo=EMBARGO,
        cost_bps=float(cost_per_side) * 10000.0,
    )
    if folds.empty:
        return pd.DataFrame()
    validate_no_lookahead(folds, min_embargo=EMBARGO, index=prep.index)

    close_all = prep["close"].to_numpy(dtype=float)
    vol_all = rolling_vol(close_all)
    X_all = prep[feature_cols].to_numpy(dtype=float)
    y_all = prep["target"].to_numpy(dtype=int)

    rows: list[dict[str, Any]] = []
    for row in folds.itertuples():
        period = int(row.period)
        tr0 = period * STEP_SIZE
        tr1 = tr0 + TRAIN_SIZE
        te0 = tr1 + EMBARGO
        te1 = te0 + TEST_SIZE
        Xtr, ytr = X_all[tr0:tr1], y_all[tr0:tr1]
        Xte, yte = X_all[te0:te1], y_all[te0:te1]
        close_te = close_all[te0:te1]
        vol_tr, vol_te = vol_all[tr0:tr1], vol_all[te0:te1]

        q_lo, q_hi = regime_cut_points(vol_tr)
        lab_tr = regime_labels(vol_tr, q_lo, q_hi)
        lab_te = regime_labels(vol_te, q_lo, q_hi)

        p: dict[str, np.ndarray] = {}
        global_model = fit_rf(Xtr, ytr, n_estimators, seed)
        p["global"] = pos_proba(global_model, Xte)

        regime_proba = np.zeros((len(Xte), len(REGIME_NAMES)), dtype=float)
        centers = np.full(len(REGIME_NAMES), np.nan, dtype=float)
        status = np.zeros(len(REGIME_NAMES), dtype=int)
        n_regime_train = np.zeros(len(REGIME_NAMES), dtype=int)
        for r in range(len(REGIME_NAMES)):
            mask = lab_tr == r
            n_r = int(mask.sum())
            n_regime_train[r] = n_r
            if n_r < min_regime_train:
                status[r] = STATUS_FEW_ROWS
            elif len(np.unique(ytr[mask])) < 2:
                status[r] = STATUS_SINGLE_CLASS
            if status[r] == STATUS_FIT:
                model = fit_rf(Xtr[mask], ytr[mask], n_estimators, seed)
                centers[r] = float(np.median(vol_tr[mask]))
            else:
                model = global_model
            regime_proba[:, r] = pos_proba(model, Xte)

        p["regime_models"] = regime_proba[np.arange(len(Xte)), lab_te]
        p["regime_models_soft"] = soft_mix(regime_proba, centers, vol_te, p["global"])

        onehot_tr = np.eye(len(REGIME_NAMES))[lab_tr]
        onehot_te = np.eye(len(REGIME_NAMES))[lab_te]
        model_oh = fit_rf(np.hstack([Xtr, onehot_tr]), ytr, n_estimators, seed)
        p["global_regime_feat"] = pos_proba(model_oh, np.hstack([Xte, onehot_te]))

        preds = np.asarray(global_model.predict(Xte))
        canon = canonical_fold_net(preds, close_te, cost_per_side)

        record: dict[str, Any] = {
            "ticker": ticker,
            "fold": period,
            "test_start": pd.Timestamp(row.test_start),
            "test_end": pd.Timestamp(row.test_end),
            "n_train": int(len(ytr)),
            "n_test": int(len(yte)),
            "buy_hold": buy_and_hold(close_te),
            "q_lo": q_lo,
            "q_hi": q_hi,
            "global_canonical_net": canon["net"],
            "global_canonical_gross": canon["gross"],
            "global_canonical_cost": canon["cost"],
            "global_canonical_trades": canon["trades"],
        }
        for r, name in enumerate(REGIME_NAMES):
            record[f"train_{name}"] = int(np.sum(lab_tr == r))
            record[f"test_{name}"] = int(np.sum(lab_te == r))
            record[f"status_{name}"] = int(status[r])
        for arm, _ in ARMS:
            pv = np.asarray(p[arm], dtype=float)
            record[f"{arm}_accuracy"] = float(np.mean((pv > 0.5).astype(int) == yte))
            if len(np.unique(yte)) > 1:
                record[f"{arm}_auc"] = float(roc_auc_score(yte, pv))
            else:
                record[f"{arm}_auc"] = float("nan")
            ev = evaluate_positions(positions_band(pv), close_te, cost_per_side)
            for metric in ("net", "gross", "cost", "trades", "turnover", "cash_frac", "exposure"):
                record[f"{arm}_{metric}"] = ev[metric]
        rows.append(record)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Stats / report helpers
# ---------------------------------------------------------------------------


def stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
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


def pct(x: float, nd: int = 1) -> str:
    return "—" if not np.isfinite(x) else f"{100.0 * x:.{nd}f}%"


def paired_delta(candidate: pd.Series, baseline: pd.Series) -> dict[str, float]:
    """Paired delta over the same folds (NaN pairs dropped), with t and win rate."""
    delta = (candidate.astype(float) - baseline.astype(float)).replace([np.inf, -np.inf], np.nan).dropna()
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


def _num(cell: str) -> float:
    return float("nan") if cell in ("—", "-", "") else float(cell)


def parse_canonical_folds(path: Path) -> dict[tuple[str, int], dict[str, float]]:
    """Parse the per-fold tables of reports/walk_forward_canonical.md."""
    out: dict[tuple[str, int], dict[str, float]] = {}
    if not path.exists():
        return out
    ticker: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^### ([A-Z][A-Z0-9.\-]*)\s*$", line)
        if match:
            ticker = match.group(1)
            continue
        if ticker is None or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 12 or not cells[0].isdigit():
            continue
        try:
            out[(ticker, int(cells[0]))] = {
                "test_start": cells[1],
                "test_end": cells[2],
                "n_test": float(cells[3]),
                "accuracy": _num(cells[4]),
                "auc": _num(cells[5]),
                "changes": float(cells[6]),
                "cost": _num(cells[7]),
                "net": _num(cells[8]),
                "gross": _num(cells[9]),
                "buy_hold": _num(cells[10]),
            }
        except ValueError:
            continue
    return out


def parse_canonical_summary(path: Path) -> dict[str, dict[str, float]]:
    """Parse the per-ticker summary table of the canonical report."""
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
                "accuracy": float(cells[2]),
                "auc": float(cells[5]),
                "net": float(cells[8]),
                "buy_hold": float(cells[11]),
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
    canon_folds: dict[tuple[str, int], dict[str, float]],
    canon_summary: dict[str, dict[str, float]],
    notes: list[str],
    runtime_s: float,
    args: argparse.Namespace,
    max_folds: int | None,
    tickers_run: list[str],
    n_features: dict[str, int],
    n_rows: dict[str, int],
) -> str:
    lines: list[str] = []
    lines.append("# Regime-specific models A/B on canonical walk-forward folds")
    lines.append("")
    lines.append(
        "> **Real data** from `data/interim/features_*_ml_ready.csv`, canonical walk-forward folds "
        "(train=500, test=63, step=63, embargo=5), RF(100, `class_weight='balanced'`), 15 bps/side, "
        "0.60/0.40 decision band. Experiment only: no production code was changed."
    )
    lines.append("")
    lines.append("## Question")
    lines.append("")
    lines.append(
        "`inversion/models/regime_models.py` proposes one model per market regime but was only ever "
        "trained on a single 80/20 split. Does the regime split beat one global model out of sample, "
        "on identical walk-forward folds?"
    )
    lines.append("")
    lines.append("## Arms (pre-registered)")
    lines.append("")
    lines.append("| arm | definition |")
    lines.append("|---|---|")
    for arm, desc in ARMS:
        lines.append(f"| `{arm}` | {desc} |")
    lines.append("")
    lines.append("## Regime definition (causal) and protocol")
    lines.append("")
    lines.append(
        f"- Regime = tercile of the {VOL_WINDOW}-day rolling std of daily close returns: low/mid/high. "
        "The cut points are the terciles of the vol values in the fold's **TRAIN window only**; test rows "
        "are labelled with those train cut points. Row t's vol uses closes up to t (no look-ahead); a NaN "
        "vol (first 19 rows) is labelled mid."
    )
    lines.append(
        f"- Regime model: RF(100, balanced) trained only on the TRAIN rows of that regime. If a regime has "
        f"< {MIN_REGIME_TRAIN} train rows, or a single class, the global model is used for it (fallback, "
        "counted per fold). The soft arm mixes the three regime probabilities by inverse distance between "
        "the row's vol and each regime's TRAIN median vol; the one-hot arm appends the 3 regime indicators "
        "to the global RF's features."
    )
    lines.append(
        "- Folds are generated by `walk_forward_validate` itself (dummy model) and checked with "
        "`validate_no_lookahead`; all arms share the exact canonical train/test rows. Embargo 5 >= the 5-day "
        "label horizon."
    )
    lines.append(
        f"- Shared decision layer: band enter p>={ENTER:.2f}, exit p<={EXIT_:.2f}, else hold, flat at fold "
        f"start. A decision at close t earns the t->t+1 return; each position change costs "
        f"{args.cost_per_side:.4f} ({args.cost_per_side * 10000:.0f} bps) x |Δposition|. Net/fold = gross - cost."
    )
    lines.append(
        "- Accuracy = hard class at p>0.5; AUC = ROC of the arm's probability on the test target (NaN on "
        "single-class test folds, dropped in means/paired tests, never imputed)."
    )
    lines.append("")

    # -- Reproduction check -------------------------------------------------
    lines.append("## Reproduction check (global arm vs `reports/walk_forward_canonical.md`)")
    lines.append("")
    compared: list[dict[str, Any]] = []
    for row in per_fold.itertuples():
        ref = canon_folds.get((row.ticker, int(row.fold)))
        if ref is None:
            continue
        auc_diff = (
            float("nan") if (not np.isfinite(ref["auc"]) and not np.isfinite(row.global_auc))
            else (float(row.global_auc) - ref["auc"] if np.isfinite(ref["auc"]) and np.isfinite(row.global_auc) else float("inf"))
        )
        compared.append(
            {
                "ticker": row.ticker,
                "fold": int(row.fold),
                "date_ok": str(pd.Timestamp(row.test_start).date()) == ref["test_start"],
                "n_test_ok": int(row.n_test) == int(ref["n_test"]),
                "net": float(row.global_canonical_net) - ref["net"],
                "gross": float(row.global_canonical_gross) - ref["gross"],
                "cost": float(row.global_canonical_cost) - ref["cost"],
                "accuracy": float(row.global_accuracy) - ref["accuracy"],
                "auc": auc_diff,
                "trades": int(row.global_canonical_trades) - int(ref["changes"]),
            }
        )
    if compared:
        cmp_df = pd.DataFrame(compared)
        tol = 5.1e-5  # the canonical report rounds to 4 decimals
        max_net = float(np.nanmax(np.abs(cmp_df["net"])))
        max_acc = float(np.nanmax(np.abs(cmp_df["accuracy"])))
        auc_vals = cmp_df["auc"].to_numpy(dtype=float)
        max_auc = float(np.nanmax(np.abs(auc_vals))) if np.isfinite(auc_vals).any() else float("nan")
        n_auc_inf = int(np.sum(~np.isfinite(auc_vals)))
        n_date_bad = int((~cmp_df["date_ok"]).sum())
        n_test_bad = int((~cmp_df["n_test_ok"]).sum())
        n_trades_bad = int((cmp_df["trades"] != 0).sum())
        ok = (
            max_net <= tol
            and max_acc <= tol
            and (not np.isfinite(max_auc) or max_auc <= tol)
            and n_auc_inf == 0
            and n_date_bad == 0
            and n_test_bad == 0
            and n_trades_bad == 0
        )
        lines.append(
            f"Per-fold comparison against the published per-fold table, parsed at runtime: "
            f"**{len(cmp_df)} folds compared**"
            + (f" (first {max_folds} per ticker: partial run)" if max_folds is not None else " (all folds)")
            + "."
        )
        lines.append("")
        lines.append("| quantity | max abs diff | mismatching folds |")
        lines.append("|---|---:|---:|")
        lines.append(f"| canonical net / fold | {fmt(max_net, 6)} | {int(np.sum(np.abs(cmp_df['net']) > tol))} |")
        lines.append(f"| canonical gross / fold | {fmt(float(np.nanmax(np.abs(cmp_df['gross']))), 6)} | {int(np.sum(np.abs(cmp_df['gross']) > tol))} |")
        lines.append(f"| canonical cost / fold | {fmt(float(np.nanmax(np.abs(cmp_df['cost']))), 6)} | {int(np.sum(np.abs(cmp_df['cost']) > tol))} |")
        lines.append(f"| accuracy | {fmt(max_acc, 6)} | {int(np.sum(np.abs(cmp_df['accuracy']) > tol))} |")
        lines.append(f"| AUC | {fmt(max_auc, 6)} | {n_auc_inf} |")
        lines.append(f"| position changes | 0 (exact) | {n_trades_bad} |")
        lines.append(f"| test_start date / n_test | 0 (exact) | {n_date_bad + n_test_bad} |")
        lines.append("")
        lines.append(
            "**Reproduced**: the global arm is the same folds, model and accounting as the canonical report "
            "(all diffs within the 4-decimal rounding of the published table)."
            if ok else
            "**NOT reproduced**: at least one fold differs beyond rounding; the A/B numbers below are suspect."
        )
        if max_folds is not None:
            lines.append("")
            lines.append(
                "The run is partial (`--max-folds`), so the per-ticker means of the published summary are not "
                "directly comparable; the per-fold check above is the exact reproduction evidence."
            )
        elif canon_summary:
            lines.append("")
            lines.append("Per-ticker means (full run) vs the published summary:")
            lines.append("")
            lines.append("| ticker | folds | net mean (run) | published | diff | accuracy (run) | published | AUC (run) | published |")
            lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
            for ticker in tickers_run:
                sub = per_fold[per_fold["ticker"] == ticker]
                ref = canon_summary.get(ticker)
                if ref is None:
                    continue
                lines.append(
                    f"| {ticker} | {len(sub)} | {fmt(sub['global_canonical_net'].mean())} | {fmt(ref['net'])} "
                    f"| {fmt(float(sub['global_canonical_net'].mean()) - ref['net'])} | {fmt(sub['global_accuracy'].mean())} "
                    f"| {fmt(ref['accuracy'])} | {fmt(sub['global_auc'].mean())} | {fmt(ref['auc'])} |"
                )
    else:
        lines.append("_Canonical report not found or not parseable; no reproduction evidence._")
    lines.append("")

    # -- Headline -----------------------------------------------------------
    lines.append("## Headline: pooled over folds (equal weight per fold)")
    lines.append("")
    bh = stats(per_fold["buy_hold"])
    lines.append(
        f"Folds pooled: {len(per_fold)} ({per_fold['ticker'].nunique()} tickers) | B&H mean/std/worst: "
        f"{fmt(bh['mean'])} / {fmt(bh['std'])} / {fmt(bh['min'])}"
    )
    lines.append("")
    lines.append("| arm | AUC mean | accuracy | net mean | net std | worst fold | trades/fold | cash frac | Δ net vs global (t, win%) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    deltas: dict[str, dict[str, float]] = {}
    for arm, _ in ARMS:
        auc = stats(per_fold[f"{arm}_auc"])
        acc = stats(per_fold[f"{arm}_accuracy"])
        net = stats(per_fold[f"{arm}_net"])
        if arm == "global":
            delta_txt = "— (baseline)"
        else:
            deltas[arm] = paired_delta(per_fold[f"{arm}_net"], per_fold["global_net"])
            d = deltas[arm]
            delta_txt = f"{fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, {pct(d['win_rate'])})"
        lines.append(
            f"| `{arm}` | {fmt(auc['mean'])} | {fmt(acc['mean'])} | {fmt(net['mean'])} | {fmt(net['std'])} "
            f"| {fmt(net['min'])} | {fmt(float(per_fold[f'{arm}_trades'].mean()), 2)} "
            f"| {fmt(float(per_fold[f'{arm}_cash_frac'].mean()), 3)} | {delta_txt} |"
        )
    lines.append("")

    # -- Per ticker ---------------------------------------------------------
    lines.append("## Per-ticker net mean/fold (band decision layer)")
    lines.append("")
    lines.append("| ticker | folds | global | regime_models | regime_models_soft | global_regime_feat | Δ regime (t) | Δ soft (t) | Δ one-hot (t) |")
    lines.append("|---|---:|---:|---:|---:|---:|---|---|---|")
    ticker_better: dict[str, int] = {arm: 0 for arm, _ in ARMS if arm != "global"}
    for ticker in tickers_run:
        sub = per_fold[per_fold["ticker"] == ticker]
        means = {arm: float(stats(sub[f"{arm}_net"])["mean"]) for arm, _ in ARMS}
        cells = []
        for arm, _ in ARMS:
            if arm == "global":
                continue
            d = paired_delta(sub[f"{arm}_net"], sub["global_net"])
            if np.isfinite(means[arm]) and np.isfinite(means["global"]) and means[arm] > means["global"]:
                ticker_better[arm] += 1
            cells.append(f"{fmt(d['mean_delta'])} ({fmt(d['t_stat'], 1)})")
        lines.append(
            f"| {ticker} | {len(sub)} | {fmt(means['global'])} | {fmt(means['regime_models'])} "
            f"| {fmt(means['regime_models_soft'])} | {fmt(means['global_regime_feat'])} | "
            + " | ".join(cells) + " |"
        )
    lines.append("")

    # -- Regime coverage ----------------------------------------------------
    lines.append("## Regime coverage and fallbacks")
    lines.append("")
    lines.append(
        f"Regime = TRAIN-window vol tercile. Fallback = regime model not trained for that fold "
        f"(< {MIN_REGIME_TRAIN} rows or a single class) and the global model used instead."
    )
    lines.append("")
    lines.append("| ticker | folds | train low/mid/high (mean rows) | test low/mid/high (mean rows) | fallback folds low/mid/high | q_lo / q_hi (mean) |")
    lines.append("|---|---:|---|---|---|---|")
    for ticker in tickers_run:
        sub = per_fold[per_fold["ticker"] == ticker]
        tr = " / ".join(fmt(sub[f"train_{r}"].mean(), 0) for r in REGIME_NAMES)
        te = " / ".join(fmt(sub[f"test_{r}"].mean(), 0) for r in REGIME_NAMES)
        fb = " / ".join(f"{int((sub[f'status_{r}'] > 0).sum())}" for r in REGIME_NAMES)
        lines.append(
            f"| {ticker} | {len(sub)} | {tr} | {te} | {fb} | {fmt(sub['q_lo'].mean())} / {fmt(sub['q_hi'].mean())} |"
        )
    lines.append("")
    total_train = {r: int(per_fold[f"train_{r}"].sum()) for r in REGIME_NAMES}
    total_test = {r: int(per_fold[f"test_{r}"].sum()) for r in REGIME_NAMES}
    grand_train = sum(total_train.values()) or 1
    grand_test = sum(total_test.values()) or 1
    lines.append(
        "Pooled train rows: " + ", ".join(f"{r} {total_train[r]} ({pct(total_train[r] / grand_train)})" for r in REGIME_NAMES)
        + f" | pooled test rows: " + ", ".join(f"{r} {total_test[r]} ({pct(total_test[r] / grand_test)})" for r in REGIME_NAMES)
    )
    few = {r: int((per_fold[f"status_{r}"] == STATUS_FEW_ROWS).sum()) for r in REGIME_NAMES}
    one = {r: int((per_fold[f"status_{r}"] == STATUS_SINGLE_CLASS).sum()) for r in REGIME_NAMES}
    lines.append(
        "Fallback causes (fold-regimes): too few rows "
        + ", ".join(f"{r} {few[r]}" for r in REGIME_NAMES)
        + "; single class "
        + ", ".join(f"{r} {one[r]}" for r in REGIME_NAMES)
        + f". Folds with at least one fallback: {int(per_fold[['status_low', 'status_mid', 'status_high']].gt(0).any(axis=1).sum())}/{len(per_fold)}."
    )
    lines.append("")

    # -- Verdict ------------------------------------------------------------
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        "Pre-stated materiality bar for a regime arm: pooled paired Δ net vs `global` >= +0.005/fold, "
        f"paired t >= 2, and better mean net on >= 4/{len(tickers_run)} tickers."
    )
    lines.append("")
    verdicts: dict[str, bool] = {}
    for arm, _ in ARMS:
        if arm == "global":
            continue
        d = deltas[arm]
        passes = bool(np.isfinite(d["mean_delta"]) and d["mean_delta"] >= 0.005 and d["t_stat"] >= 2 and ticker_better[arm] >= 4)
        verdicts[arm] = passes
        lines.append(
            f"- `{arm}`: Δ net {fmt(d['mean_delta'])}/fold (t={fmt(d['t_stat'], 2)}, win {pct(d['win_rate'])}), "
            f"beats global on {ticker_better[arm]}/{len(tickers_run)} tickers -> "
            + ("**PASSES the bar.**" if passes else "fails the bar.")
        )
    lines.append("")
    best_arm = max((a for a in verdicts), key=lambda a: deltas[a]["mean_delta"], default="global")
    best_d = deltas[best_arm]
    if any(verdicts.values()):
        lines.append(
            f"- Honest read: the pre-stated bar is met by `{', '.join(a for a, ok in verdicts.items() if ok)}`. "
            "Still check the per-ticker table: a pooled pass carried by 1-2 tickers is not a regime effect."
        )
    elif best_d["mean_delta"] <= 0:
        lines.append(
            f"- Honest read: **no regime arm is better than one global model.** The best is `{best_arm}` at "
            f"Δ {fmt(best_d['mean_delta'])}/fold (t={fmt(best_d['t_stat'], 2)}). Splitting the train window into "
            "regime specialists did not buy back what the smaller per-model sample costs. There is no evidence "
            "for adopting regime-specific models in this campaign."
        )
    elif best_d["mean_delta"] < 0.005:
        lines.append(
            f"- Honest read: the best regime arm (`{best_arm}`) is only +{fmt(best_d['mean_delta'])}/fold "
            f"(t={fmt(best_d['t_stat'], 2)}), an order of magnitude below the +0.005 bar and within noise. "
            "No evidence for adopting regime-specific models."
        )
    else:
        lines.append(
            f"- Honest read: `{best_arm}` has a positive pooled Δ of {fmt(best_d['mean_delta'])}/fold "
            f"(t={fmt(best_d['t_stat'], 2)}, beats global on {ticker_better[best_arm]}/{len(tickers_run)} tickers) "
            "but does not clear the full bar. Treat it as a lead to re-test, not an adoption."
        )
    auc_deltas = {arm: stats(per_fold[f"{arm}_auc"])["mean"] - stats(per_fold["global_auc"])["mean"] for arm in verdicts}
    acc_deltas = {arm: stats(per_fold[f"{arm}_accuracy"])["mean"] - stats(per_fold["global_accuracy"])["mean"] for arm in verdicts}
    lines.append(
        "- Ranking quality (pooled AUC Δ vs global): "
        + ", ".join(f"`{a}` {fmt(v, 4)}" for a, v in auc_deltas.items())
        + "; accuracy Δ: " + ", ".join(f"`{a}` {fmt(v, 4)}" for a, v in acc_deltas.items())
        + ". A regime split that helped should raise AUC (better ranking), not only the band's net."
    )
    lines.append("")

    # -- Notes --------------------------------------------------------------
    lines.append("## Execution notes")
    lines.append("")
    for note in notes:
        lines.append(f"- {note}")
    lines.append(
        f"- Runtime: {runtime_s:.1f}s. n_estimators={args.n_estimators}, seed={args.seed}, "
        f"max_folds={max_folds}, cost/side={args.cost_per_side:.4f}, min_regime_train={args.min_regime_train}."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/regime_models_ab.py")
    lines.append("uv run python docs/research/regime_models_ab.py --all-folds")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Regime-specific models A/B on canonical walk-forward folds.")
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to run (default: every interim file).")
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help=f"Folds per ticker (default {DEFAULT_MAX_FOLDS}).")
    parser.add_argument("--all-folds", action="store_true", help="Run every fold that fits (overrides --max-folds).")
    parser.add_argument("--min-regime-train", type=int, default=MIN_REGIME_TRAIN, help="Minimum TRAIN rows to fit a regime model.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    max_folds = None if args.all_folds else int(args.max_folds)
    if max_folds is not None and max_folds < 1:
        raise SystemExit(f"--max-folds must be >= 1, got {max_folds}")

    t0 = time.perf_counter()
    notes: list[str] = []
    files = {
        p.stem.removeprefix("features_").removesuffix("_ml_ready"): p
        for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))
    }
    if args.tickers:
        wanted = [t.upper() for t in args.tickers]
        files = {t: files[t] for t in wanted if t in files}
        missing = [t for t in wanted if t not in files]
        if missing:
            notes.append(f"Tickers without interim data (skipped): {', '.join(missing)}.")

    if not files:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Regime-specific models A/B on canonical walk-forward folds\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing was fabricated).\n",
            encoding="utf-8",
        )
        print(f"no interim data in {args.interim_dir}; report written to {args.output}")
        return 0

    all_rows: list[pd.DataFrame] = []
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
        n_features[ticker] = len(cols)
        n_rows[ticker] = int(len(prepare_frame(df, cols)))
        fold_df = run_ticker(
            df,
            cols,
            ticker=ticker,
            cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators,
            seed=args.seed,
            max_folds=max_folds,
            min_regime_train=args.min_regime_train,
        )
        if fold_df.empty:
            notes.append(f"{ticker}: 0 folds.")
            continue
        all_rows.append(fold_df)
        notes.append(
            f"{ticker}: {path.name}, {n_features[ticker]} features, {n_rows[ticker]} usable rows, "
            f"{len(fold_df)} folds."
        )

    if not all_rows:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Regime-specific models A/B on canonical walk-forward folds\n\n**NO FOLDS**\n\n"
            + "\n".join(f"- {n}" for n in notes) + "\n",
            encoding="utf-8",
        )
        print(f"no folds; report written to {args.output}")
        return 0

    per_fold = pd.concat(all_rows, ignore_index=True).sort_values(["ticker", "fold"]).reset_index(drop=True)
    tickers_run = sorted(per_fold["ticker"].unique())
    runtime_s = time.perf_counter() - t0

    report = build_report(
        per_fold=per_fold,
        canon_folds=parse_canonical_folds(CANONICAL_REPORT),
        canon_summary=parse_canonical_summary(CANONICAL_REPORT),
        notes=notes,
        runtime_s=runtime_s,
        args=args,
        max_folds=max_folds,
        tickers_run=tickers_run,
        n_features=n_features,
        n_rows=n_rows,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"tickers={tickers_run} folds={len(per_fold)} max_folds={max_folds} runtime={runtime_s:.1f}s")
    print(f"{'arm':22s} {'AUC':>7s} {'acc':>7s} {'net':>9s} {'std':>9s} {'worst':>9s} {'trades':>7s} {'cash':>7s}")
    for arm, _ in ARMS:
        auc = stats(per_fold[f"{arm}_auc"])
        acc = stats(per_fold[f"{arm}_accuracy"])
        net = stats(per_fold[f"{arm}_net"])
        print(
            f"{arm:22s} {fmt(auc['mean'], 4):>7s} {fmt(acc['mean'], 4):>7s} {fmt(net['mean']):>9s} "
            f"{fmt(net['std']):>9s} {fmt(net['min']):>9s} {fmt(float(per_fold[f'{arm}_trades'].mean()), 2):>7s} "
            f"{fmt(float(per_fold[f'{arm}_cash_frac'].mean()), 3):>7s}"
        )
    for arm, _ in ARMS:
        if arm == "global":
            continue
        d = paired_delta(per_fold[f"{arm}_net"], per_fold["global_net"])
        print(f"delta {arm:16s} vs global: {fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, win={pct(d['win_rate'])}, n={d['n']})")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
