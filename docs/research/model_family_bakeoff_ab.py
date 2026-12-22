"""Model-family bake-off A/B on the canonical walk-forward folds.

Experiment only: this script trains candidate model families on exactly the
same folds as ``scripts/walk_forward_canonical.py`` and writes a markdown
report. No production code, config or model file is touched.

Question
--------
On the frozen 36-column feature contract, does any model **family** beat the
canonical RandomForest (``RF100``, ``class_weight="balanced"``) out of sample
on AUC and/or on net strategy return, robustly across tickers? In this campaign
only RF-based variants have been A/B'd so far; the family bake-off has never
been run.

Protocol (all enforced in code)
-------------------------------
- Folds: rolling ``train=500 / test=63 / step=63``, ``embargo=5`` (>= the
  5-day label horizon), first ``--max-folds 16`` folds per ticker, data from
  ``data/interim/features_*_ml_ready.csv`` selected with
  ``available_feature_cols`` (36 columns for all 7 tickers). Data prep is the
  canonical module's ``_prepare_frame`` (drop NaN in features/target/close),
  imported read-only via importlib.
- Every arm is fit on the same train block and scored on the same test block.
  Raw features for tree/boosting arms; the logistic arm wraps
  ``StandardScaler`` in a pipeline so the scaler is fit on the train block only
  (no leakage).
- Base-RF reproduction: the ``rf`` arm (RF100, balanced, seed 42) must match
  the published per-fold accuracy/AUC in ``reports/walk_forward_canonical.md``
  with ``max|diff| <= 1e-3`` (the report is 4-decimal rounded). The script
  fails otherwise.
- Strategy: probability band with hysteresis, decided at close ``t`` and
  applied to the ``t -> t+1`` return (one-day shift, fold starts flat):
  enter long at ``p >= 0.60``, exit at ``p <= 0.40``, hold in between. Cost is
  15 bps per side on every position change (including the first entry from
  flat), the repo convention (0.1% commission + 0.05% slippage).

Arms (binary target, 36 contract features)
------------------------------------------
1. ``rf``            RandomForestClassifier(100, balanced) - base.
2. ``extra_trees``   ExtraTreesClassifier(100, balanced).
3. ``hist_gb``       HistGradientBoostingClassifier(100 iters, lr 0.1,
                     leaves 15, min_leaf 20, balanced, no early stopping).
4. ``lightgbm``      LGBMClassifier(100 trees, lr 0.05, 15 leaves,
                     min_child 20, subsample/colsample 0.8, balanced). If the
                     import fails the arm is declared and skipped.
5. ``logistic``      StandardScaler + LogisticRegression(balanced) - linear
                     reference.
6. ``rf_multiseed``  mean of 5 RFs (seeds 42..46) - seed-bagging reference,
                     not a new family.

Metrics: pooled (all out-of-fold rows) and per ticker/fold AUC, accuracy
(argmax at 0.5, ties to class 0, same as sklearn ``predict``), Brier,
band-strategy net; per-fold mean/std/worst net; paired deltas vs ``rf`` by
(ticker, fold) with a naive paired t (overlapping windows make it optimistic,
and no multiple-comparison correction is applied).

I18-style AUC gate per arm: mean paired dAUC > 0 AND worst-fold dAUC >= -0.02
AND at least ``ceil(4 * n_tickers / 7)`` tickers with mean per-ticker
dAUC >= 0 (4/7 with all 7 tickers). An AUC-gate pass is labelled "AUC-only"
unless net also clears its own bar (mean dNet > 0, >= 4/7 tickers positive,
t_net >= 2).

Usage:
    uv run python docs/research/model_family_bakeoff_ab.py
    uv run python docs/research/model_family_bakeoff_ab.py --tickers AAPL MSFT --max-folds 8
"""

from __future__ import annotations

import os

# HGB is the only arm that uses OpenMP; on 500-row fits extra threads only add
# overhead (measured ~9 s/fold multithreaded vs ~0.05 s single-threaded). Set
# before numpy/sklearn are imported so it applies to the whole run.
os.environ["OMP_NUM_THREADS"] = "1"
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import argparse
import importlib.util
import math
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

sys.dont_write_bytecode = True  # never leave __pycache__ next to read-only imports

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.backtest.walk_forward_framework import validate_no_lookahead  # noqa: E402

# Canonical WF constants (scripts/walk_forward_canonical.py)
TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
EMBARGO = 5
HORIZON = 5
COST_PER_SIDE = 0.0015
SEED = 42

# Probability band (calibration_nested_ab.py convention: hysteresis, shift 1 day)
ENTER = 0.60
EXIT = 0.40

# I18-style gate
MAX_WORST_FOLD_DROP = 0.02
MIN_NET_T = 2.0

DEFAULT_MAX_FOLDS = 16
DEFAULT_TICKERS = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]
ARMS = ["rf", "extra_trees", "hist_gb", "lightgbm", "logistic", "rf_multiseed"]
ARM_LABEL = {
    "rf": "rf (RF100 balanced, base)",
    "extra_trees": "extra_trees (ET100 balanced)",
    "hist_gb": "hist_gb (HGB 100 iters, balanced)",
    "lightgbm": "lightgbm (LGBM 100 trees, balanced)",
    "logistic": "logistic (scaler + LR balanced)",
    "rf_multiseed": "rf_multiseed (5 RFs, seeds 42..46)",
}
MULTISEED_OFFSETS = range(5)

INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_SCRIPT = ROOT / "scripts" / "walk_forward_canonical.py"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "model_family_bakeoff_ab_report.md"


# ---------------------------------------------------------------------------
# Canonical module (read-only load) and published report
# ---------------------------------------------------------------------------


def load_canonical_module() -> Any:
    """Load ``scripts/walk_forward_canonical.py`` without importing it as a package."""
    if not CANONICAL_SCRIPT.exists():
        raise FileNotFoundError(f"canonical WF script not found: {CANONICAL_SCRIPT}")
    spec = importlib.util.spec_from_file_location("walk_forward_canonical", CANONICAL_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {CANONICAL_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def parse_published_folds(path: Path) -> dict[str, pd.DataFrame]:
    """Per-fold accuracy/AUC from the published canonical report (section per ticker)."""
    if not path.exists():
        return {}
    out: dict[str, pd.DataFrame] = {}
    for section in path.read_text(encoding="utf-8").split("\n### ")[1:]:
        ticker = section.split("\n", 1)[0].strip()
        rows: list[dict[str, Any]] = []
        for line in section.splitlines():
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) < 6 or not cells[0].isdigit():
                continue
            try:
                acc = float(cells[4])
                auc = float(cells[5])
            except ValueError:  # "-" / "—" for undefined AUC
                continue
            rows.append({"fold": int(cells[0]), "accuracy_pub": acc, "auc_pub": auc})
        if rows:
            out[ticker] = pd.DataFrame(rows)
    return out


# ---------------------------------------------------------------------------
# Fold structure
# ---------------------------------------------------------------------------


def fold_windows(n_rows: int, max_folds: int) -> list[tuple[int, int, int, int]]:
    """(train_start, train_end, test_start, test_end) positions for the first folds."""
    out: list[tuple[int, int, int, int]] = []
    for i in range(int(max_folds)):
        train_start = i * STEP_SIZE
        train_end = train_start + TRAIN_SIZE
        test_start = train_end + EMBARGO
        test_end = test_start + TEST_SIZE
        if test_end > n_rows:
            break
        out.append((train_start, train_end, test_start, test_end))
    return out


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class MultiSeedRF:
    """Average positive-class probability over several RFs (seed bagging)."""

    def __init__(self, seeds: list[int], n_estimators: int = 100, class_weight: str = "balanced") -> None:
        self.seeds = list(seeds)
        self.n_estimators = int(n_estimators)
        self.class_weight = class_weight

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "MultiSeedRF":
        self.models_ = [
            RandomForestClassifier(
                n_estimators=self.n_estimators,
                random_state=int(seed),
                n_jobs=1,
                class_weight=self.class_weight,
            ).fit(X, y)
            for seed in self.seeds
        ]
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        p = np.mean([positive_proba(m, X) for m in self.models_], axis=0)
        return np.column_stack([1.0 - p, p])


def lightgbm_available() -> bool:
    try:
        import lightgbm  # noqa: F401
    except Exception:
        return False
    return True


def build_arm(arm: str, seed: int) -> Any:
    """Fresh unfitted estimator for ``arm`` (None when the dependency is missing)."""
    if arm == "rf":
        return RandomForestClassifier(n_estimators=100, random_state=seed, n_jobs=1, class_weight="balanced")
    if arm == "extra_trees":
        return ExtraTreesClassifier(n_estimators=100, random_state=seed, n_jobs=1, class_weight="balanced")
    if arm == "hist_gb":
        return HistGradientBoostingClassifier(
            max_iter=100,
            learning_rate=0.1,
            max_leaf_nodes=15,
            min_samples_leaf=20,
            early_stopping=False,
            class_weight="balanced",
            random_state=seed,
        )
    if arm == "lightgbm":
        if not lightgbm_available():
            return None
        from lightgbm import LGBMClassifier

        return LGBMClassifier(
            n_estimators=100,
            learning_rate=0.05,
            num_leaves=15,
            min_child_samples=20,
            subsample=0.8,
            colsample_bytree=0.8,
            class_weight="balanced",
            random_state=seed,
            n_jobs=1,
            verbosity=-1,
        )
    if arm == "logistic":
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                ("lr", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=seed)),
            ]
        )
    if arm == "rf_multiseed":
        return MultiSeedRF(seeds=[seed + k for k in MULTISEED_OFFSETS])
    raise ValueError(f"unknown arm: {arm!r}")


def positive_proba(model: Any, X: pd.DataFrame) -> np.ndarray:
    """Positive-class probability (zeros when the model saw a single class)."""
    classes = list(getattr(model, "classes_", [0, 1]))
    if len(classes) == 1:
        return np.full(len(X), 1.0 if classes[0] == 1 else 0.0)
    proba = np.asarray(model.predict_proba(X), dtype=float)
    col = classes.index(1) if 1 in classes else proba.shape[1] - 1
    return proba[:, col]


# ---------------------------------------------------------------------------
# Strategy and per-fold metrics
# ---------------------------------------------------------------------------


def band_positions(p: np.ndarray, enter: float = ENTER, exit_: float = EXIT) -> np.ndarray:
    """Hysteresis band: enter >= enter, exit <= exit_, hold in between; starts flat."""
    pos = np.zeros(len(p), dtype=int)
    state = 0
    for t, pt in enumerate(np.asarray(p, dtype=float)):
        if state == 0 and pt >= enter:
            state = 1
        elif state == 1 and pt <= exit_:
            state = 0
        pos[t] = state
    return pos


def evaluate_positions(pos: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Decision at close t earns t->t+1; cost on every change, entry from flat included."""
    d = np.asarray(pos[:-1], dtype=int)
    prices = np.asarray(close, dtype=float)
    if len(d) == 0 or len(prices) < 2:
        return {"gross": 0.0, "net": 0.0, "cost": 0.0, "trades": 0}
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(d * daily[: len(d)]))
    prev = np.concatenate([[0], d[:-1]])
    trades = int(np.sum(d != prev))
    cost = trades * float(cost_per_side)
    return {"gross": gross, "net": gross - cost, "cost": cost, "trades": trades}


def fold_metrics(p: np.ndarray, y: np.ndarray, close: np.ndarray) -> dict[str, float]:
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    auc = float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else float("nan")
    pos = band_positions(p)
    trading = evaluate_positions(pos, close, COST_PER_SIDE)
    return {
        "auc": auc,
        # argmax convention (ties at 0.50 go to class 0), identical to sklearn predict
        "accuracy": float(np.mean((p > 0.5).astype(int) == y)),
        "brier": float(np.mean((p - y) ** 2)),
        "net": trading["net"],
        "gross": trading["gross"],
        "cost": trading["cost"],
        "trades": trading["trades"],
    }


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def run_ticker(
    canon: Any,
    ticker: str,
    path: Path,
    arms: list[str],
    *,
    max_folds: int,
    seed: int,
) -> tuple[pd.DataFrame, dict[str, dict[str, list[np.ndarray]]]]:
    """Run every arm on the same folds of one ticker; return fold rows + pooled arrays."""
    df, feature_cols = canon.load_ticker_frame(path)
    prep = canon._prepare_frame(df, feature_cols)
    windows = fold_windows(len(prep), max_folds)
    if not windows:
        return pd.DataFrame(), {}

    fold_rows = pd.DataFrame(
        {
            "period": np.arange(len(windows)),
            "train_start": [prep.index[tr_s] for tr_s, _, _, _ in windows],
            "train_end": [prep.index[tr_e - 1] for _, tr_e, _, _ in windows],
            "test_start": [prep.index[te_s] for _, _, te_s, _ in windows],
            "test_end": [prep.index[te_e - 1] for _, _, _, te_e in windows],
        }
    )
    validate_no_lookahead(fold_rows, min_embargo=EMBARGO, index=prep.index)

    rows: list[dict[str, Any]] = []
    pooled: dict[str, dict[str, list[np.ndarray]]] = {a: {"y": [], "p": []} for a in arms}
    for fold, (tr_s, tr_e, te_s, te_e) in enumerate(windows):
        train = prep.iloc[tr_s:tr_e]
        test = prep.iloc[te_s:te_e]
        Xtr, ytr = train[feature_cols], train["target"]
        Xte, yte = test[feature_cols], test["target"].to_numpy()
        close = test["close"].to_numpy(dtype=float)
        for arm in arms:
            model = build_arm(arm, seed)
            if model is None:
                continue
            t0 = time.perf_counter()
            model.fit(Xtr, ytr)
            p = positive_proba(model, Xte)
            fit_seconds = time.perf_counter() - t0
            metrics = fold_metrics(p, yte, close)
            rows.append(
                {
                    "ticker": ticker,
                    "fold": fold,
                    "arm": arm,
                    "n_train": len(train),
                    "n_test": len(test),
                    "test_start": test.index[0],
                    "test_end": test.index[-1],
                    "fit_seconds": fit_seconds,
                    **metrics,
                }
            )
            pooled[arm]["y"].append(np.asarray(yte, dtype=float))
            pooled[arm]["p"].append(p)
    out = pd.DataFrame(rows)
    pooled_arrays = {
        arm: {"y": np.concatenate(v["y"]), "p": np.concatenate(v["p"])} for arm, v in pooled.items() if v["y"]
    }
    return out, pooled_arrays


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------


def t_test(deltas: np.ndarray) -> tuple[float, float, float, float]:
    """(n, mean, t, two-sided p) of a paired delta series; NaNs dropped."""
    d = np.asarray(deltas, dtype=float)
    d = d[np.isfinite(d)]
    n = len(d)
    if n == 0:
        return 0, float("nan"), float("nan"), float("nan")
    mean = float(d.mean())
    if n < 2:
        return n, mean, float("nan"), float("nan")
    std = float(d.std(ddof=1))
    if std == 0:
        t = 0.0 if mean == 0 else math.copysign(math.inf, mean)
        return n, mean, t, 0.0 if mean != 0 else 1.0
    t = mean / (std / math.sqrt(n))
    try:
        from scipy import stats

        p = float(2.0 * stats.t.sf(abs(t), df=n - 1))
    except Exception:  # normal approximation fallback
        p = float(math.erfc(abs(t) / math.sqrt(2.0)))
    return n, mean, float(t), p


def paired_deltas(rows: pd.DataFrame, arm: str, metric: str) -> pd.DataFrame:
    """Inner-join arm and rf rows by (ticker, fold) and return the delta column."""
    base = rows[rows["arm"] == "rf"][["ticker", "fold", metric]].rename(columns={metric: "base"})
    cand = rows[rows["arm"] == arm][["ticker", "fold", metric]].rename(columns={metric: "cand"})
    merged = base.merge(cand, on=["ticker", "fold"], how="inner")
    merged["delta"] = merged["cand"] - merged["base"]
    return merged


def tickers_positive(deltas: pd.DataFrame) -> tuple[int, int]:
    """(tickers with finite mean delta >= 0, tickers with a finite mean)."""
    means = deltas.groupby("ticker")["delta"].mean()
    means = means[np.isfinite(means)]
    return int((means >= 0).sum()), int(len(means))


def arm_summary(rows: pd.DataFrame, pooled: dict[str, dict[str, np.ndarray]], arm: str, n_tickers: int) -> dict[str, Any]:
    a = rows[rows["arm"] == arm]
    out: dict[str, Any] = {
        "arm": arm,
        "n_folds": int(len(a)),
        "n_tickers": int(a["ticker"].nunique()),
        "pooled_auc": float("nan"),
        "pooled_accuracy": float("nan"),
        "pooled_brier": float("nan"),
        "net_mean": float(a["net"].mean()) if len(a) else float("nan"),
        "net_std": float(a["net"].std(ddof=1)) if len(a) > 1 else float("nan"),
        "net_worst": float(a["net"].min()) if len(a) else float("nan"),
        "runtime_s": float(a["fit_seconds"].sum()) if len(a) else 0.0,
    }
    if arm in pooled and len(pooled[arm]["y"]):
        y, p = pooled[arm]["y"], pooled[arm]["p"]
        out["pooled_auc"] = float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else float("nan")
        out["pooled_accuracy"] = float(np.mean((p > 0.5).astype(int) == y))
        out["pooled_brier"] = float(np.mean((p - y) ** 2))

    need = math.ceil(4 * n_tickers / 7) if n_tickers else 0
    for metric, prefix in (("auc", "auc"), ("net", "net")):
        deltas = paired_deltas(rows, arm, metric)
        n, mean, t, pvalue = t_test(deltas["delta"].to_numpy())
        pos, n_tick = tickers_positive(deltas)
        out.update(
            {
                f"{prefix}_d_n": n,
                f"{prefix}_d_mean": mean,
                f"{prefix}_d_t": t,
                f"{prefix}_d_p": pvalue,
                f"{prefix}_d_worst": float(np.nanmin(deltas["delta"].to_numpy())) if n else float("nan"),
                f"{prefix}_tickers_pos": pos,
                f"{prefix}_tickers_n": n_tick,
            }
        )
    out["need_tickers"] = need
    out["auc_gate"] = bool(
        out["auc_d_mean"] > 0
        and out["auc_d_worst"] >= -MAX_WORST_FOLD_DROP
        and out["auc_tickers_pos"] >= need
    )
    out["net_positive"] = bool(
        out["net_d_mean"] > 0 and out["net_tickers_pos"] >= need and out["net_d_t"] >= MIN_NET_T
    )
    if arm == "rf":
        out["verdict"] = "reference"
    elif out["auc_gate"] and out["net_positive"]:
        out["verdict"] = "beats RF on AUC **and** net"
    elif out["auc_gate"]:
        out["verdict"] = "**AUC-only** improvement"
    else:
        out["verdict"] = "no robust improvement"
    return out


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def fmt(value: Any, digits: int = 3) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(number) else f"{number:.{digits}f}"


def fmt_signed(value: Any, digits: int = 4) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(number) else f"{number:+.{digits}f}"


def render_report(
    *,
    summaries: dict[str, dict[str, Any]],
    rows: pd.DataFrame,
    reproduction: pd.DataFrame,
    reproduce_ok: bool,
    lightgbm_ok: bool,
    tickers: list[str],
    max_folds: int,
    n_features: int,
    total_runtime: float,
) -> str:
    lines: list[str] = []
    lines.append("# Model-family bake-off on the canonical walk-forward folds")
    lines.append("")
    lines.append(
        "> **Experimento** (`docs/research/model_family_bakeoff_ab.py`): mismas ventanas walk-forward "
        "que `scripts/walk_forward_canonical.py`, seis familias de modelo sobre el contrato congelado "
        f"de {n_features} features. Sin cambios en código de producción. Números reales de "
        "`data/interim/features_*_ml_ready.csv`."
    )
    lines.append("")
    lines.append("## Protocolo")
    lines.append("")
    lines.append(
        f"- **Folds canónicos**: rolling train={TRAIN_SIZE}, test={TEST_SIZE}, step={STEP_SIZE}, "
        f"embargo={EMBARGO} (>= horizonte {HORIZON}), primeras {max_folds} ventanas por ticker "
        f"({len(tickers)} tickers). `validate_no_lookahead(min_embargo={EMBARGO})` sobre cada tabla de folds."
    )
    lines.append(
        "- **Mismas filas para todos los brazos**: cada modelo se entrena en el mismo bloque de train y "
        "se evalúa en el mismo bloque de test. Árboles/boosting con features crudas; el brazo logístico "
        "mete `StandardScaler` dentro del fold (fit solo en train)."
    )
    lines.append(
        "- **Target binario** (`target`, 5 días). AUC por fold = NaN si el test es de una sola clase "
        "(se descarta del pareado, no se inventa)."
    )
    lines.append(
        f"- **Estrategia de banda** 0.60/0.40 con histéresis: entra long si p >= {ENTER:.2f}, sale a cash "
        f"si p <= {EXIT:.2f}, mantiene en medio; decide al cierre t y cobra el retorno t→t+1 (shift 1 día, "
        f"empieza plano). Coste 15 bps/lado en cada cambio de posición (incluida la entrada desde plano)."
    )
    lines.append(
        "- **Métricas**: AUC, accuracy (argmax a 0.5, empate → clase 0, igual que `predict`) y Brier pooled "
        "(todas las filas OOS concatenadas) y por ticker/fold; net de la banda por fold (media, std, peor fold). "
        "Deltas pareados vs `rf` por (ticker, fold) con t de Student pareada (ventanas solapadas → optimista; "
        "sin corrección por comparaciones múltiples)."
    )
    lines.append(
        f"- **Gate AUC (I18)**: media dAUC > 0 **y** peor fold dAUC >= -{MAX_WORST_FOLD_DROP:.2f} **y** "
        f">= {math.ceil(4 * len(tickers) / 7)}/{len(tickers)} tickers con media dAUC >= 0. Un brazo que solo pasa "
        f"el gate AUC se etiqueta **AUC-only**; para declarar mejora en net hace falta además media dNet > 0, "
        f">= {math.ceil(4 * len(tickers) / 7)}/{len(tickers)} tickers positivos y t_net >= {MIN_NET_T:.0f}."
    )
    lines.append("")
    lines.append("### Brazos")
    lines.append("")
    lines.append("| brazo | modelo |")
    lines.append("|---|---|")
    arm_desc = {
        "rf": "`RandomForestClassifier(100, class_weight='balanced', seed 42)` — base canónica",
        "extra_trees": "`ExtraTreesClassifier(100, class_weight='balanced', seed 42)`",
        "hist_gb": "`HistGradientBoostingClassifier(max_iter=100, lr=0.1, leaves=15, min_leaf=20, balanced, sin early stopping)`",
        "lightgbm": "`LGBMClassifier(100, lr=0.05, leaves=15, min_child=20, subsample/colsample=0.8, balanced)`",
        "logistic": "`StandardScaler` + `LogisticRegression(class_weight='balanced', max_iter=1000)`",
        "rf_multiseed": "media de 5 `RandomForestClassifier(100, balanced)` con seeds 42..46 (bagging de semilla, no familia nueva)",
    }
    for arm in ARMS:
        label = arm if arm != "lightgbm" or lightgbm_ok else f"{arm} (SKIPPED: import falló)"
        lines.append(f"| `{label}` | {arm_desc[arm]} |")
    lines.append("")
    lines.append("## Reproducción del RF base")
    lines.append("")
    lines.append(
        "El brazo `rf` debe coincidir con la tabla publicada de `reports/walk_forward_canonical.md` "
        "(precisión 4 decimales) con `max|diff| <= 1e-3`."
    )
    lines.append("")
    lines.append("| ticker | folds comparados | max \\|Δaccuracy\\| | max \\|ΔAUC\\| | folds publicados | ¿reproduce? |")
    lines.append("|---|---|---|---|---|---|")
    for _, r in reproduction.iterrows():
        ok = bool(r["pass"]) if pd.notna(r["pass"]) else False
        lines.append(
            f"| {r['ticker']} | {int(r['n_compared'])} | {fmt(r['max_abs_diff_acc'], 5)} | "
            f"{fmt(r['max_abs_diff_auc'], 5)} | {int(r['published_n'])} | {'sí' if ok else 'no'} |"
        )
    lines.append("")
    lines.append(f"**Reproducción global: {'PASS' if reproduce_ok else 'FAIL'}** (umbral 1e-3).")
    lines.append("")
    lines.append("## Headline (por brazo)")
    lines.append("")
    lines.append(
        "| brazo | folds | AUC pooled | accuracy pooled | Brier pooled | net/fold | net std | peor fold net | runtime (s) |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        s = summaries[arm]
        if s["n_folds"] == 0:
            lines.append(f"| `{arm}` | 0 | — | — | — | — | — | — | 0.0 |")
            continue
        lines.append(
            f"| `{arm}` | {s['n_folds']} | {fmt(s['pooled_auc'], 4)} | {fmt(s['pooled_accuracy'], 4)} | "
            f"{fmt(s['pooled_brier'], 4)} | {fmt_signed(s['net_mean'])} | {fmt(s['net_std'], 4)} | "
            f"{fmt_signed(s['net_worst'])} | {s['runtime_s']:.1f} |"
        )
    lines.append("")
    lines.append("## Deltas pareados vs `rf` (por fold)")
    lines.append("")
    lines.append(
        "| brazo | n pares | ΔAUC medio | t | p | peor fold ΔAUC | tickers ΔAUC≥0 | gate AUC | Δnet medio | t net | p net | peor fold Δnet | tickers Δnet≥0 | ¿net robusto? |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        if arm == "rf":
            continue
        s = summaries[arm]
        if s["n_folds"] == 0:
            lines.append(f"| `{arm}` | 0 | — | — | — | — | — | no | — | — | — | — | — | no |")
            continue
        lines.append(
            f"| `{arm}` | {s['auc_d_n']} | {fmt_signed(s['auc_d_mean'])} | {fmt_signed(s['auc_d_t'], 3)} | "
            f"{fmt(s['auc_d_p'], 4)} | {fmt_signed(s['auc_d_worst'])} | "
            f"{s['auc_tickers_pos']}/{s['auc_tickers_n']} | {'sí' if s['auc_gate'] else 'no'} | "
            f"{fmt_signed(s['net_d_mean'])} | {fmt_signed(s['net_d_t'], 3)} | {fmt(s['net_d_p'], 4)} | "
            f"{fmt_signed(s['net_d_worst'])} | {s['net_tickers_pos']}/{s['net_tickers_n']} | "
            f"{'sí' if s['net_positive'] else 'no'} |"
        )
    lines.append("")
    lines.append("## Por ticker")
    lines.append("")
    for metric, title, digits, signed in (
        ("auc", "AUC media por fold", 4, False),
        ("net", "net medio por fold (banda 0.60/0.40, 15 bps)", 4, True),
    ):
        lines.append(f"### {title}")
        lines.append("")
        header = "| brazo | " + " | ".join(tickers) + " |"
        lines.append(header)
        lines.append("|---" * (len(tickers) + 1) + "|")
        for arm in ARMS:
            a = rows[rows["arm"] == arm]
            if a.empty:
                cells = ["—"] * len(tickers)
            else:
                means = a.groupby("ticker")[metric].mean()
                cells = [
                    (fmt_signed(means.get(t, float("nan")), digits) if signed else fmt(means.get(t, float("nan")), digits))
                    for t in tickers
                ]
            lines.append(f"| `{arm}` | " + " | ".join(cells) + " |")
        lines.append("")
    lines.append("## Veredictos")
    lines.append("")
    for arm in ARMS:
        s = summaries[arm]
        if arm == "rf":
            continue
        if s["n_folds"] == 0:
            lines.append(f"- `{arm}`: **skipped** (dependencia no disponible en el entorno).")
            continue
        lines.append(
            f"- `{arm}`: **{s['verdict']}** — ΔAUC medio {fmt_signed(s['auc_d_mean'])} "
            f"(t {fmt_signed(s['auc_d_t'], 2)}, peor fold {fmt_signed(s['auc_d_worst'])}), "
            f"Δnet medio {fmt_signed(s['net_d_mean'])} (t {fmt_signed(s['net_d_t'], 2)})."
        )
    lines.append("")
    gate_arms = [a for a in ARMS if a != "rf" and summaries[a]["n_folds"] and summaries[a]["auc_gate"]]
    both_arms = [a for a in gate_arms if summaries[a]["net_positive"]]
    if both_arms:
        verdict = (
            f"{', '.join('`' + a + '`' for a in both_arms)} pasa(n) el gate AUC **y** el listón de net. "
            "Antes de convertir esto en una decisión de producción hay que repetirlo con más folds, "
            "corrección por comparaciones múltiples y un test de net con bloque/embargo (el t pareado por fold es optimista)."
        )
    elif gate_arms:
        verdict = (
            f"Solo {', '.join('`' + a + '`' for a in gate_arms)} pasa el gate de AUC, y **ninguno** supera el "
            "listón de net robusto: son mejoras **solo de AUC** (ranking), no económicas. No hay evidencia "
            "de que ninguna familia bata al RF en net de forma robusta."
        )
    else:
        verdict = (
            "**Ningún brazo pasa el gate de AUC ni el listón de net**: ninguna familia bate al RF de forma "
            "robusta en esta muestra."
        )
    lines.append(f"**Veredicto honesto**: {verdict}")
    lines.append("")
    lines.append("## Runtime y notas")
    lines.append("")
    lines.append(f"- Runtime total del script: **{total_runtime:.1f} s** ({len(tickers)} tickers × ≤{max_folds} folds × {len(ARMS)} brazos).")
    lines.append("- RF/ET con `n_jobs=1` (en ~500 filas el overhead multihilo no compensa); LightGBM `n_jobs=1`.")
    lines.append(
        "- Caveats: ventanas solapadas → los folds no son independientes y el t pareado es optimista; "
        "5 comparaciones contra el mismo RF sin corrección múltiple; una sola semilla por brazo "
        "(salvo `rf_multiseed`); el net depende de la regla de banda 0.60/0.40 y del coste fijo de 15 bps."
    )
    if not lightgbm_ok:
        lines.append("- `lightgbm`: import no disponible en este entorno; brazo declarado y saltado (no hay números inventados).")
    lines.append("")
    lines.append("## Cómo reproducir")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/model_family_bakeoff_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="model_family_bakeoff_ab",
        description="Model-family bake-off on the canonical walk-forward folds (experiment only).",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help=f"Tickers to evaluate (default: all with interim data, normally {' '.join(DEFAULT_TICKERS)}).")
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR, help="Directory with features_<TICKER>_ml_ready.csv files.")
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help=f"Folds per ticker (default {DEFAULT_MAX_FOLDS}).")
    parser.add_argument("--seed", type=int, default=SEED, help=f"Base random seed (default {SEED}).")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Markdown report to write.")
    parser.add_argument("--canonical-report", type=Path, default=CANONICAL_REPORT, help="Published canonical WF report used for the RF reproduction check.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if args.max_folds < 1:
        raise SystemExit(f"--max-folds must be >= 1, got {args.max_folds!r}")
    t_start = time.perf_counter()

    canon = load_canonical_module()
    files = canon.discover_ticker_files(args.interim_dir, args.tickers)
    if not files:
        raise SystemExit(f"no features_*_ml_ready.csv found in {args.interim_dir}")
    tickers = sorted(files)
    published = parse_published_folds(args.canonical_report)
    lgbm_ok = lightgbm_available()

    all_rows: list[pd.DataFrame] = []
    pooled_all: dict[str, dict[str, list[np.ndarray]]] = {a: {"y": [], "p": []} for a in ARMS}
    reproduction_rows: list[dict[str, Any]] = []
    n_features = 0
    for ticker in tickers:
        rows, pooled = run_ticker(canon, ticker, files[ticker], ARMS, max_folds=args.max_folds, seed=args.seed)
        if rows.empty:
            continue
        all_rows.append(rows)
        for arm, arrays in pooled.items():
            pooled_all[arm]["y"].extend([arrays["y"]])
            pooled_all[arm]["p"].extend([arrays["p"]])

        # RF reproduction against the published canonical table
        rf = rows[rows["arm"] == "rf"][["fold", "accuracy", "auc"]]
        pub = published.get(ticker)
        rep: dict[str, Any] = {
            "ticker": ticker,
            "n_compared": 0,
            "max_abs_diff_acc": float("nan"),
            "max_abs_diff_auc": float("nan"),
            "published_n": int(len(pub)) if pub is not None else 0,
            "pass": False,
        }
        if pub is not None and not pub.empty and not rf.empty:
            merged = rf.merge(pub, on="fold", how="inner")
            for col in ("accuracy", "auc"):
                merged[f"diff_{col}"] = (merged[col] - merged[f"{col}_pub"]).abs()
            merged = merged[np.isfinite(merged["diff_accuracy"]) & np.isfinite(merged["diff_auc"])]
            rep["n_compared"] = int(len(merged))
            if len(merged):
                rep["max_abs_diff_acc"] = float(merged["diff_accuracy"].max())
                rep["max_abs_diff_auc"] = float(merged["diff_auc"].max())
                rep["pass"] = bool(max(rep["max_abs_diff_acc"], rep["max_abs_diff_auc"]) <= 1e-3)
        reproduction_rows.append(rep)
        print(
            f"{ticker}: folds={rows['fold'].nunique()} arms={rows['arm'].nunique()} "
            f"reproduce={'yes' if rep['pass'] else 'no'} "
            f"max|dacc|={fmt(rep['max_abs_diff_acc'], 5)} max|dauc|={fmt(rep['max_abs_diff_auc'], 5)}"
        )

    rows_all = pd.concat(all_rows, ignore_index=True) if all_rows else pd.DataFrame()
    if rows_all.empty:
        raise SystemExit("no folds produced")
    reproduction = pd.DataFrame(reproduction_rows)
    reproduce_ok = bool(reproduction["pass"].all()) if len(reproduction) else False

    # number of contract features actually used (same for every ticker)
    df0, cols0 = canon.load_ticker_frame(files[tickers[0]])
    n_features = len(cols0)

    pooled = {
        arm: {k: np.concatenate(v) for k, v in arrays.items()}
        for arm, arrays in pooled_all.items()
        if arrays["y"]
    }
    summaries = {arm: arm_summary(rows_all, pooled, arm, len(tickers)) for arm in ARMS}

    total_runtime = time.perf_counter() - t_start
    report = render_report(
        summaries=summaries,
        rows=rows_all,
        reproduction=reproduction,
        reproduce_ok=reproduce_ok,
        lightgbm_ok=lgbm_ok,
        tickers=tickers,
        max_folds=args.max_folds,
        n_features=n_features,
        total_runtime=total_runtime,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    for arm in ARMS:
        s = summaries[arm]
        if s["n_folds"]:
            print(
                f"{arm}: folds={s['n_folds']} AUC_pooled={fmt(s['pooled_auc'], 4)} net/fold={fmt_signed(s['net_mean'])} "
                f"dAUC={fmt_signed(s['auc_d_mean'])} (t={fmt_signed(s['auc_d_t'], 2)}) "
                f"dNet={fmt_signed(s['net_d_mean'])} (t={fmt_signed(s['net_d_t'], 2)}) gate={'PASS' if s['auc_gate'] else 'fail'}"
            )
        else:
            print(f"{arm}: skipped")
    print(f"reproduction={'PASS' if reproduce_ok else 'FAIL'} runtime={total_runtime:.1f}s report={args.output}")
    if not reproduce_ok:
        print("ERROR: base RF did not reproduce the canonical report within 1e-3", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
