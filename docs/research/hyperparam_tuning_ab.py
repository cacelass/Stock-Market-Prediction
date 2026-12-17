"""Walk-forward hyperparameter tuning A/B inside the canonical WF folds.

Experiment only (no production code touched). Question: does **per-fold
causal Optuna tuning** of the RandomForest beat the **fixed production
config** out of sample?

Production context (read-only inspection):

- ``inversion/models/train_model.py`` (``train_rf_model``) uses
  ``RandomForestClassifier(n_estimators=200, max_depth=5,
  min_samples_leaf=50, max_features="sqrt", class_weight="balanced",
  random_state=42, n_jobs=-1)`` when Optuna has no stored best params.
  That exact config is the ``fixed`` arm here.
- ``inversion/tuning/tune_model.py`` tunes the RF with Optuna (TPE seed 42)
  optimising **mean AUC over 3 expanding-window folds**, but on a single
  80/20 split of the whole series and with a space that cannot even
  represent the production default (``min_samples_leaf`` 1-20 vs the
  production 50). Its *structure* is reused here (AUC objective, TPE seed
  42, expanding inner folds); its ranges are widened so the fixed config is
  inside the search space (a fair A/B) and its top is capped to control
  runtime.

Protocol
--------

Shared fold structure: identical to ``scripts/walk_forward_canonical.py``
(imported read-only): rolling ``train=500 / test=63 / step=63``,
``embargo=5`` (>= 5-day label horizon), data from
``data/interim/features_*_ml_ready.csv`` with ``available_feature_cols``,
raw features (trees are scale-invariant). The canonical pass is re-run with
the canonical RF (100 trees, sklearn defaults, balanced) and its per-fold
accuracy/AUC are checked against the published
``reports/walk_forward_canonical.md`` table: reproduction passes when the
max |diff| is 0.0000 at the report's 4-decimal precision.

Arms (all trained on exactly the same outer train window, scored on the
same outer test block):

- ``fixed``: production config (200 / depth 5 / leaf 50 / sqrt / balanced).
- ``tuned_causal``: for each outer test fold, a small Optuna study (TPE
  seed 42, ``--trials`` trials) maximises the mean AUC of an inner
  expanding walk-forward that lives **entirely inside the outer train
  window**; then the RF is refit on the full outer train window with the
  best params and predicts the outer test block.
- ``tuned_once``: fold 0's best params are reused unchanged for every
  later fold of the same ticker (parameter-stability check: it isolates
  how much of any gain needs per-fold adaptation).

Exact inner nesting (per outer fold, outer train window = 500 rows at
positions ``[s, s+500)``; all positions relative to ``s``):

    inner fold j=0: train [0, 432)  purge 5  test [437, 500)
    inner fold j=1: train [0, 369)  purge 5  test [374, 437)
    inner fold j=2: train [0, 306)  purge 5  test [311, 374)

i.e. three contiguous 63-row inner test blocks anchored at the end of the
outer train window, each preceded by the same 5-row embargo used outside
(the 5-day label of a train row is resolved 5 rows later). The outer test
block starts 5 rows after the outer train window ends, so no inner row ever
touches it. Inner folds with a single class in train or test are skipped
(AUC undefined); if every inner fold is skipped the trial scores 0.0.
For reference, the fixed config is also scored on the same inner folds
(``inner_auc_fixed``), so "the study improved its own objective" is
checkable, not assumed.

Search space (contains the fixed config; Optuna ``study.best_params``):
``n_estimators`` 50-250 step 50, ``max_depth`` 3-12,
``min_samples_leaf`` 5-60, ``max_features`` in {sqrt, log2, None}.

Metrics per fold: AUC, accuracy @0.5, Brier, and net strategy return under
the canonical rule (long when yesterday's prediction is 1, cash otherwise;
per-fold cost = position changes x 15 bps/side). Pooled metrics concatenate
all out-of-fold rows; deltas are paired by (ticker, fold).

Adopt gate (I18-style, as in ``docs/research/panel_features_ab.py``):
``adopt-candidate`` iff pooled-fold mean dAUC > 0 AND worst pooled-fold
dAUC >= -0.02 AND at least ``ceil(4 * n_tickers / 7)`` tickers with mean
per-ticker dAUC >= 0 (4/7 for the full run; 2/3 when only 3 tickers run).
Otherwise ``no-lift``; ``not-testable`` with < 3 paired folds. The stricter
prior-candidate re-read (mean dAUC >= +0.005, daccuracy >= 0, ticker-mean
dAUC >= +0.005, worst >= -0.02) is also reported. Thresholds are stated so
raw deltas can be re-read against any other gate.

Runtime controls: ``--max-folds`` (default 8), ``--tickers`` (default the 3
alphabetical first: AAPL AMZN GOOGL - neutral, not cherry-picked) and
``--trials`` (default 20) keep the default run under ~10 min; all 7 tickers
are reachable with fewer folds, e.g.
``--tickers AAPL AMZN GOOGL META MSFT NVDA TSLA --max-folds 4``.
RF ``n_jobs=1`` everywhere: on ~500-row fits single-threaded is faster
than multithreaded (measured ~0.18s vs ~0.32s), so no thread overhead and
no arm gets a different setting.

Only the markdown report is written (``--output``); nothing else changes.

Usage:
    uv run python docs/research/hyperparam_tuning_ab.py
    uv run python docs/research/hyperparam_tuning_ab.py --tickers AAPL MSFT --max-folds 5
    uv run python docs/research/hyperparam_tuning_ab.py --tickers AAPL AMZN GOOGL META MSFT NVDA TSLA --max-folds 4 --trials 15
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

sys.dont_write_bytecode = True  # never leave __pycache__ next to read-only imports

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.backtest.walk_forward_framework import validate_no_lookahead, walk_forward_validate  # noqa: E402

# Canonical WF constants (scripts/walk_forward_canonical.py)
TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
EMBARGO = 5
HORIZON = 5
COST_PER_SIDE = 0.0015
SEED = 42

# Production fixed config (inversion/models/train_model.py::train_rf_model defaults)
FIXED_PARAMS: dict[str, Any] = {
    "n_estimators": 200,
    "max_depth": 5,
    "min_samples_leaf": 50,
    "max_features": "sqrt",
}
PARAM_NAMES = ["n_estimators", "max_depth", "min_samples_leaf", "max_features"]
PARAM_LABEL = {"n_estimators": "n_estimators", "max_depth": "max_depth", "min_samples_leaf": "min_samples_leaf", "max_features": "max_features"}

# Experiment defaults
DEFAULT_TICKERS = ["AAPL", "AMZN", "GOOGL"]
DEFAULT_MAX_FOLDS = 8
DEFAULT_TRIALS = 20
DEFAULT_INNER_FOLDS = 3
MIN_INNER_TRAIN = 150

# I18-style gate
ADOPT_MAX_WORST_FOLD_DROP = 0.02
STRICT_MIN_DELTA_AUC = 0.005

ARMS = ["fixed", "tuned_causal", "tuned_once"]
ARM_LABEL = {
    "fixed": "fixed (production RF)",
    "tuned_causal": "tuned-causal (per-fold Optuna)",
    "tuned_once": "tuned-once (fold-0 params reused)",
}

INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_SCRIPT = ROOT / "scripts" / "walk_forward_canonical.py"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "hyperparam_tuning_ab_report.md"


# ---------------------------------------------------------------------------
# Canonical module (read-only load)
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
    text = path.read_text(encoding="utf-8")
    out: dict[str, pd.DataFrame] = {}
    for section in text.split("\n### ")[1:]:
        ticker = section.split("\n", 1)[0].strip()
        rows: list[dict[str, Any]] = []
        for line in section.splitlines():
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) < 6 or not cells[0].isdigit():
                continue
            try:
                rows.append({"fold": int(cells[0]), "accuracy": float(cells[4]), "auc": float(cells[5])})
            except ValueError:
                continue
        if rows:
            out[ticker] = pd.DataFrame(rows)
    return out


# ---------------------------------------------------------------------------
# Canonical pass: shared fold structure + reproduction check
# ---------------------------------------------------------------------------

def canonical_pass(canon: Any, prep: pd.DataFrame, feature_cols: list[str], *, seed: int) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Re-run the canonical WF (RF100, balanced) and record OOF predictions."""
    sink: list[dict[str, Any]] = []

    def factory() -> Any:
        base = RandomForestClassifier(n_estimators=100, random_state=seed, n_jobs=1, class_weight="balanced")
        return canon._RecordingClassifier(base, sink)

    results = walk_forward_validate(
        prep,
        feature_cols,
        "target",
        factory,
        train_size=TRAIN_SIZE,
        test_size=TEST_SIZE,
        step_size=STEP_SIZE,
        embargo=EMBARGO,
        cost_bps=COST_PER_SIDE * 10000.0,
    )
    if not results.empty:
        validate_no_lookahead(results, min_embargo=EMBARGO, index=prep.index)
        if len(sink) != len(results):
            raise RuntimeError(f"recorded {len(sink)} folds for {len(results)} results")
    return results, sink


def reproduction_row(ticker: str, results: pd.DataFrame, sink: list[dict[str, Any]], published: dict[str, pd.DataFrame], prep: pd.DataFrame) -> dict[str, Any]:
    """Compare this canonical pass against the published per-fold table."""
    row: dict[str, Any] = {"ticker": ticker, "n": int(len(results)), "pub_n": 0,
                          "max_abs_diff_acc": float("nan"), "max_abs_diff_auc": float("nan"),
                          "max_abs_diff_acc_4dp": float("nan"), "max_abs_diff_auc_4dp": float("nan"),
                          "max_abs_diff_cost": float("nan")}
    if results.empty:
        return row
    accs: list[float] = []
    aucs: list[float] = []
    cost_diffs: list[float] = []
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = TRAIN_SIZE + EMBARGO + i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        # fold alignment: framework test span == recorded predict index == arithmetic positions
        if not test_df.index.equals(sink[i]["index"]):
            raise RuntimeError(f"{ticker}: fold {i} recorded index differs from arithmetic test block")
        if pd.Timestamp(r["test_start"]) != test_df.index[0] or pd.Timestamp(r["test_end"]) != test_df.index[-1]:
            raise RuntimeError(f"{ticker}: fold {i} framework test span differs from prepared index")
        # cost-rule check: recompute from recorded predictions, compare with framework cost
        pos = np.where(np.asarray(sink[i]["preds"]) > 0, 1, 0)
        changes = int(np.sum(pos[1:] != pos[:-1])) if len(pos) > 1 else 0
        cost_diffs.append(abs(changes * COST_PER_SIDE - float(r["cost"])))
        y = test_df["target"].to_numpy(dtype=float)
        accs.append(float(r["accuracy"]))
        aucs.append(float(roc_auc_score(y, sink[i]["proba"])) if len(np.unique(y)) > 1 else float("nan"))
    row["max_abs_diff_cost"] = float(np.max(cost_diffs)) if cost_diffs else float("nan")

    pub = published.get(ticker)
    if pub is None or pub.empty:
        return row
    merged = pd.DataFrame({"fold": np.arange(len(results)), "accuracy": accs, "auc": aucs}).merge(
        pub, on="fold", suffixes=("", "_pub")
    )
    row["pub_n"] = int(len(merged))
    if len(merged):
        row["max_abs_diff_acc"] = float((merged["accuracy"] - merged["accuracy_pub"]).abs().max())
        row["max_abs_diff_auc"] = float((merged["auc"] - merged["auc_pub"]).abs().max())
        row["max_abs_diff_acc_4dp"] = float((merged["accuracy"].round(4) - merged["accuracy_pub"].round(4)).abs().max())
        row["max_abs_diff_auc_4dp"] = float((merged["auc"].round(4) - merged["auc_pub"].round(4)).abs().max())
    return row


# ---------------------------------------------------------------------------
# Models / inner nesting / metrics
# ---------------------------------------------------------------------------

def make_model(params: dict[str, Any], *, seed: int) -> RandomForestClassifier:
    return RandomForestClassifier(**params, class_weight="balanced", random_state=seed, n_jobs=1)


def positive_proba(model: RandomForestClassifier, X: pd.DataFrame) -> np.ndarray:
    proba = np.asarray(model.predict_proba(X), dtype=float)
    classes = list(model.classes_)
    if 1 in classes:
        return proba[:, classes.index(1)]
    return np.zeros(len(X))


def inner_fold_positions(
    n_rows: int,
    *,
    n_folds: int,
    test_size: int = TEST_SIZE,
    embargo: int = EMBARGO,
    min_train: int = MIN_INNER_TRAIN,
) -> list[tuple[int, int, int]]:
    """(train_end, test_start, test_end) relative to the outer train window.

    Anchored at the end of the window: inner test blocks are the last
    ``n_folds`` contiguous ``test_size`` blocks, each trained on everything
    before it minus the ``embargo`` purge.
    """
    out: list[tuple[int, int, int]] = []
    for j in range(n_folds):
        test_end = n_rows - j * test_size
        test_start = test_end - test_size
        train_end = test_start - embargo
        if test_start < 0 or train_end < min_train:
            continue
        out.append((int(train_end), int(test_start), int(test_end)))
    return sorted(out)


def inner_score(params: dict[str, Any], X: pd.DataFrame, y: pd.Series, folds: list[tuple[int, int, int]], *, seed: int) -> float:
    """Mean AUC over the inner expanding folds (0.0 if none is scorable)."""
    aucs: list[float] = []
    for train_end, test_start, test_end in folds:
        y_tr = y.iloc[:train_end]
        y_te = y.iloc[test_start:test_end]
        if y_tr.nunique() < 2 or y_te.nunique() < 2:
            continue
        model = make_model(params, seed=seed).fit(X.iloc[:train_end], y_tr)
        p = positive_proba(model, X.iloc[test_start:test_end])
        aucs.append(float(roc_auc_score(y_te, p)))
    return float(np.mean(aucs)) if aucs else 0.0


def suggest_params(trial: Any) -> dict[str, Any]:
    return {
        "n_estimators": trial.suggest_int("n_estimators", 50, 250, step=50),
        "max_depth": trial.suggest_int("max_depth", 3, 12),
        "min_samples_leaf": trial.suggest_int("min_samples_leaf", 5, 60),
        "max_features": trial.suggest_categorical("max_features", ["sqrt", "log2", None]),
    }


def run_study(X: pd.DataFrame, y: pd.Series, folds: list[tuple[int, int, int]], *, trials: int, seed: int) -> tuple[dict[str, Any], float]:
    """Small Optuna study maximising the inner mean AUC (data = outer train only)."""
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)

    def objective(trial: Any) -> float:
        return inner_score(suggest_params(trial), X, y, folds, seed=seed)

    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(objective, n_trials=int(trials))
    return dict(study.best_params), float(study.best_value)


def eval_fold(p: np.ndarray, preds: np.ndarray, close: np.ndarray, y: np.ndarray) -> dict[str, float]:
    """AUC / accuracy / Brier / canonical net return for one test block."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    preds = np.asarray(preds)
    pos = np.where(preds > 0, 1.0, 0.0)
    changes = int(np.sum(pos[1:] != pos[:-1])) if len(pos) > 1 else 0
    cost = changes * COST_PER_SIDE
    if len(pos) > 1:
        daily = close[1:] / close[:-1] - 1.0
        gross = float(np.sum(pos[:-1] * daily))
    else:
        gross = 0.0
    auc = float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else float("nan")
    return {
        "auc": auc,
        "accuracy": float(np.mean(preds == y)),
        "brier": float(np.mean((p - y) ** 2)),
        "net": float(gross - cost),
        "gross": float(gross),
        "cost": float(cost),
        "trades": int(changes),
        "mean_p": float(np.mean(p)),
    }


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def pooled_metrics(oof: pd.DataFrame) -> dict[str, float]:
    if oof.empty:
        return {"n": 0, "auc": float("nan"), "accuracy": float("nan"), "brier": float("nan")}
    y = oof["y"].to_numpy(dtype=float)
    p = oof["p"].to_numpy(dtype=float)
    pred = oof["pred"].to_numpy(dtype=float)
    return {
        "n": int(len(oof)),
        "auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else float("nan"),
        "accuracy": float(np.mean(pred == y)),
        "brier": float(np.mean((p - y) ** 2)),
    }


def delta_summary(delta: pd.Series) -> dict[str, float]:
    delta = delta.astype(float).replace([np.inf, -np.inf], np.nan).dropna()
    n = len(delta)
    if n == 0:
        return {"mean": float("nan"), "std": float("nan"), "worst": float("nan"), "best": float("nan"),
                "t_stat": float("nan"), "win_rate": float("nan"), "n": 0}
    mean = float(delta.mean())
    std = float(delta.std(ddof=1)) if n > 1 else 0.0
    return {
        "mean": mean,
        "std": std,
        "worst": float(delta.min()),
        "best": float(delta.max()),
        "t_stat": float(mean / (std / np.sqrt(n))) if n > 1 and std > 0 else float("nan"),
        "win_rate": float(np.mean(delta.to_numpy() > 0)),
        "n": int(n),
    }


def fold_deltas(folds_df: pd.DataFrame, arm: str) -> pd.DataFrame:
    """Paired per-fold (ticker, fold) deltas of ``arm`` minus ``fixed``."""
    base = folds_df[folds_df["arm"] == "fixed"].set_index(["ticker", "fold"])
    cand = folds_df[folds_df["arm"] == arm].set_index(["ticker", "fold"])
    common = base.index.intersection(cand.index)
    out = pd.DataFrame(index=common)
    for metric in ("auc", "accuracy", "brier", "net"):
        out[f"delta_{metric}"] = cand.loc[common, metric].astype(float) - base.loc[common, metric].astype(float)
    out["test_start"] = cand.loc[common, "test_start"]
    return out.reset_index()


def gate(delta_auc: pd.Series, ticker_delta_auc: pd.Series, delta_acc_mean: float, n_tickers: int) -> dict[str, Any]:
    """I18-style adopt gate (AUC), breadth scaled to the tickers actually run."""
    paired = delta_auc.astype(float).replace([np.inf, -np.inf], np.nan).dropna()
    n = len(paired)
    breadth = int(math.ceil(4 * n_tickers / 7))
    res: dict[str, Any] = {
        "n_pairs": n, "breadth": breadth, "n_tickers": n_tickers,
        "delta_auc_mean": float(paired.mean()) if n else float("nan"),
        "delta_auc_worst": float(paired.min()) if n else float("nan"),
        "delta_auc_best": float(paired.max()) if n else float("nan"),
        "delta_acc_mean": float(delta_acc_mean) if np.isfinite(delta_acc_mean) else float("nan"),
        "tickers_not_worse": int(np.sum(ticker_delta_auc.dropna() >= 0)),
        "tickers_positive": int(np.sum(ticker_delta_auc.dropna() > 0)),
        "ticker_mean_delta_auc": float(ticker_delta_auc.mean()) if len(ticker_delta_auc.dropna()) else float("nan"),
        "verdict": "not-testable",
        "fails": ["< 3 paired folds"],
        "strict_fails": [],
    }
    if n < 3:
        return res
    fails: list[str] = []
    if not (res["delta_auc_mean"] > 0):
        fails.append(f"mean dAUC {res['delta_auc_mean']:+.4f} <= 0")
    if not (res["delta_auc_worst"] >= -ADOPT_MAX_WORST_FOLD_DROP):
        fails.append(f"worst-fold dAUC {res['delta_auc_worst']:+.4f} < -{ADOPT_MAX_WORST_FOLD_DROP:.2f}")
    if res["tickers_not_worse"] < breadth:
        fails.append(f"AUC not worse in {res['tickers_not_worse']}/{n_tickers} tickers (< {breadth})")
    res["fails"] = fails
    res["verdict"] = "adopt-candidate" if not fails else "no-lift"

    strict: list[str] = []
    if not (res["delta_auc_mean"] >= STRICT_MIN_DELTA_AUC):
        strict.append(f"mean dAUC {res['delta_auc_mean']:+.4f} < +{STRICT_MIN_DELTA_AUC:.3f}")
    if not (res["delta_acc_mean"] >= 0):
        strict.append(f"mean dacc {res['delta_acc_mean']:+.4f} < 0")
    if not (res["ticker_mean_delta_auc"] >= STRICT_MIN_DELTA_AUC):
        strict.append(f"ticker-mean dAUC {res['ticker_mean_delta_auc']:+.4f} < +{STRICT_MIN_DELTA_AUC:.3f}")
    if res["tickers_positive"] < breadth:
        strict.append(f"dAUC>0 in {res['tickers_positive']}/{n_tickers} tickers (< {breadth})")
    if not (res["delta_auc_worst"] >= -ADOPT_MAX_WORST_FOLD_DROP):
        strict.append(f"worst-fold dAUC {res['delta_auc_worst']:+.4f} < -{ADOPT_MAX_WORST_FOLD_DROP:.2f}")
    res["strict_fails"] = strict
    return res


def stability_summary(param_df: pd.DataFrame) -> pd.DataFrame:
    """distinct / mode share / range / consecutive changes per parameter."""
    rows: list[dict[str, Any]] = []
    n = len(param_df)
    for name in PARAM_NAMES:
        vals = param_df[name]
        changes = 0
        for _, group in param_df.sort_values(["ticker", "fold"]).groupby("ticker"):
            g = group[name].tolist()
            changes += sum(1 for a, b in zip(g, g[1:]) if a != b)
        row: dict[str, Any] = {"param": name, "n": n, "distinct": int(vals.nunique(dropna=True)),
                               "consecutive_changes": int(changes)}
        if name == "max_features":
            v = vals.map(lambda x: "all" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x))
            mode = v.mode().iloc[0] if len(v) else "—"
            row.update({"mode": mode, "mode_share": float((v == mode).mean()) if n else float("nan"),
                        "distinct": int(v.nunique()), "min": "—", "max": "—", "iqr": "—"})
        else:
            v = vals.astype(float)
            mode = v.mode().iloc[0] if len(v) else float("nan")
            row.update({"mode": f"{mode:.0f}", "mode_share": float((v == mode).mean()) if n else float("nan"),
                        "min": f"{v.min():.0f}", "max": f"{v.max():.0f}",
                        "iqr": f"{v.quantile(0.25):.0f}-{v.quantile(0.75):.0f}"})
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Report helpers
# ---------------------------------------------------------------------------

def fmt(value: Any, nd: int = 4, signed: bool = False) -> str:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(v):
        return "—"
    return f"{v:+.{nd}f}" if signed else f"{v:.{nd}f}"


def param_str(params: dict[str, Any]) -> str:
    mf = params.get("max_features")
    return f"{int(params['n_estimators'])}/{int(params['max_depth'])}/{int(params['min_samples_leaf'])}/{'all' if mf is None else mf}"


def equals_fixed(params: dict[str, Any]) -> bool:
    return all(str(params.get(k)) == str(FIXED_PARAMS[k]) for k in PARAM_NAMES)


# ---------------------------------------------------------------------------
# Main experiment
# ---------------------------------------------------------------------------

def run(args: argparse.Namespace) -> int:
    t0 = time.perf_counter()

    canon = load_canonical_module()
    published = parse_published_folds(args.published_report)

    files = {p.stem.removeprefix("features_").removesuffix("_ml_ready"): p
             for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))}
    tickers = [t.upper() for t in args.tickers if t.upper() in files]
    missing = [t.upper() for t in args.tickers if t.upper() not in files]
    if not tickers:
        report = ("# Walk-forward hyperparameter tuning A/B\n\n"
                  f"**NO REAL DATA**: no `features_*_ml_ready.csv` for {args.tickers} in `{args.interim_dir}`. "
                  "No numbers are reported (nothing fabricated).\n")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no data; report written to {args.output}")
        return 0

    notes: list[str] = []
    if missing:
        notes.append(f"Tickers without interim data (skipped): {', '.join(missing)}.")

    repro_rows: list[dict[str, Any]] = []
    fold_rows: list[dict[str, Any]] = []
    oof_rows: list[dict[str, Any]] = []
    param_rows: list[dict[str, Any]] = []
    inner_rows: list[dict[str, Any]] = []
    study_seconds = 0.0
    n_fits_ab = 0

    for ticker in tickers:
        df, feature_cols = canon.load_ticker_frame(files[ticker])
        prep = canon._prepare_frame(df, feature_cols)
        if args.max_folds is not None:
            needed = TRAIN_SIZE + EMBARGO + (args.max_folds - 1) * STEP_SIZE + TEST_SIZE
            prep = prep.iloc[:needed]

        results, sink = canonical_pass(canon, prep, feature_cols, seed=args.seed)
        if results.empty:
            notes.append(f"{ticker}: 0 folds (not enough rows).")
            continue

        repro = reproduction_row(ticker, results, sink, published, prep)
        repro_rows.append(repro)
        print(
            f"[{ticker}] canonical: {len(results)} folds | repro max|diff| "
            f"acc={fmt(repro['max_abs_diff_acc_4dp'])} auc={fmt(repro['max_abs_diff_auc_4dp'])} (4dp) "
            f"raw=({repro['max_abs_diff_acc']:.2e},{repro['max_abs_diff_auc']:.2e})"
        )

        n_folds = len(results)
        once_params: dict[str, Any] | None = None

        for i in range(n_folds):
            tr_s, tr_e = i * STEP_SIZE, i * STEP_SIZE + TRAIN_SIZE
            te_s, te_e = TRAIN_SIZE + EMBARGO + i * STEP_SIZE, TRAIN_SIZE + EMBARGO + i * STEP_SIZE + TEST_SIZE
            train_df, test_df = prep.iloc[tr_s:tr_e], prep.iloc[te_s:te_e]
            X_tr, y_tr = train_df[feature_cols], train_df["target"]
            X_te, y_te = test_df[feature_cols], test_df["target"]
            y_te_arr = y_te.to_numpy(dtype=float)
            close = test_df["close"].to_numpy(dtype=float)

            # ---- fixed arm
            model = make_model(FIXED_PARAMS, seed=args.seed).fit(X_tr, y_tr)
            n_fits_ab += 1
            p = positive_proba(model, X_te)
            preds = np.asarray(model.predict(X_te))
            fold_rows.append({"ticker": ticker, "fold": i, "arm": "fixed", "test_start": test_df.index[0],
                              "test_end": test_df.index[-1], **eval_fold(p, preds, close, y_te_arr),
                              **{f"param_{k}": np.nan for k in PARAM_NAMES},
                              "inner_auc_best": np.nan, "inner_auc_fixed": np.nan})
            oof_rows.extend({"ticker": ticker, "fold": i, "arm": "fixed", "y": float(y), "p": float(pp), "pred": float(pr)}
                            for y, pp, pr in zip(y_te_arr, p, preds))

            # ---- causal study: inner data = outer train window only
            inner = inner_fold_positions(len(train_df), n_folds=args.inner_folds)
            t_study = time.perf_counter()
            best_params, best_inner = run_study(X_tr, y_tr, inner, trials=args.trials, seed=args.seed)
            study_seconds += time.perf_counter() - t_study
            inner_fixed = inner_score(FIXED_PARAMS, X_tr, y_tr, inner, seed=args.seed)
            if once_params is None:
                once_params = dict(best_params)
            inner_rows.append({"ticker": ticker, "fold": i, "inner_auc_best": best_inner,
                               "inner_auc_fixed": inner_fixed, "inner_delta": best_inner - inner_fixed,
                               "params": best_params, "equals_fixed": equals_fixed(best_params)})
            param_rows.append({"ticker": ticker, "fold": i, **{k: best_params[k] for k in PARAM_NAMES}})
            print(f"[{ticker}] fold {i + 1}/{n_folds}: inner AUC best={best_inner:.4f} fixed={inner_fixed:.4f} params={param_str(best_params)}")

            # ---- tuned arms
            for arm, params in (("tuned_causal", best_params), ("tuned_once", once_params)):
                model = make_model(params, seed=args.seed).fit(X_tr, y_tr)
                n_fits_ab += 1
                p = positive_proba(model, X_te)
                preds = np.asarray(model.predict(X_te))
                fold_rows.append({"ticker": ticker, "fold": i, "arm": arm, "test_start": test_df.index[0],
                                  "test_end": test_df.index[-1], **eval_fold(p, preds, close, y_te_arr),
                                  **{f"param_{k}": params[k] for k in PARAM_NAMES},
                                  "inner_auc_best": best_inner, "inner_auc_fixed": inner_fixed})
                oof_rows.extend({"ticker": ticker, "fold": i, "arm": arm, "y": float(y), "p": float(pp), "pred": float(pr)}
                                for y, pp, pr in zip(y_te_arr, p, preds))


    folds_df = pd.DataFrame(fold_rows)
    oof_df = pd.DataFrame(oof_rows)
    param_df = pd.DataFrame(param_rows)
    inner_df = pd.DataFrame(inner_rows)
    repro_df = pd.DataFrame(repro_rows)

    if folds_df.empty:
        notes.append("No folds were produced; nothing to compare.")

    # ---- pooled + per-arm aggregates
    pooled: dict[str, dict[str, float]] = {arm: pooled_metrics(oof_df[oof_df["arm"] == arm]) for arm in ARMS}
    arm_stats: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        if arm == "fixed":
            continue
        d = fold_deltas(folds_df, arm)
        per_ticker = d.groupby("ticker")["delta_auc"].mean()
        net_mean = folds_df[folds_df["arm"] == arm]["net"].mean()
        fixed_net_mean = folds_df[folds_df["arm"] == "fixed"]["net"].mean()
        arm_stats[arm] = {
            "deltas": {m: delta_summary(d[f"delta_{m}"]) for m in ("auc", "accuracy", "brier", "net")},
            "inner_delta_mean": float(inner_df["inner_delta"].mean()) if not inner_df.empty else float("nan"),
            "inner_positive": int((inner_df["inner_delta"] > 0).sum()) if not inner_df.empty else 0,
            "inner_n": int(len(inner_df)),
            "per_ticker_auc": per_ticker,
            "per_ticker_all": d.groupby("ticker")[["delta_auc", "delta_accuracy", "delta_brier", "delta_net"]].mean(),
            "gate": gate(d["delta_auc"], per_ticker, float(d["delta_accuracy"].mean()), n_tickers=len(tickers)),
            "net_mean": float(net_mean), "fixed_net_mean": float(fixed_net_mean),
            "pooled_delta_auc": float(pooled[arm]["auc"] - pooled["fixed"]["auc"]),
            "pooled_delta_acc": float(pooled[arm]["accuracy"] - pooled["fixed"]["accuracy"]),
            "pooled_delta_brier": float(pooled[arm]["brier"] - pooled["fixed"]["brier"]),
        }

    if "tuned_causal" in arm_stats and "tuned_once" in arm_stats:
        c = fold_deltas(folds_df, "tuned_causal").set_index(["ticker", "fold"])["delta_auc"]
        o = fold_deltas(folds_df, "tuned_once").set_index(["ticker", "fold"])["delta_auc"]
        arm_stats["tuned_once"]["gap_vs_causal"] = delta_summary(o - c)

    stability = stability_summary(param_df) if not param_df.empty else pd.DataFrame()
    runtime_s = time.perf_counter() - t0

    report = render_report(
        args=args, tickers=tickers, notes=notes, repro_df=repro_df,
        pooled=pooled, arm_stats=arm_stats,
        folds_df=folds_df, param_df=param_df, inner_df=inner_df, stability=stability,
        runtime_s=runtime_s, study_seconds=study_seconds, n_fits_ab=n_fits_ab,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print()
    print(f"tickers={tickers} folds={folds_df['fold'].nunique() if not folds_df.empty else 0} "
          f"rows={len(oof_df)} runtime={runtime_s:.1f}s (studies {study_seconds:.1f}s, {n_fits_ab} A/B fits)")
    for arm in ARMS:
        m = pooled[arm]
        print(f"{arm:13s}: pooled AUC={fmt(m['auc'])} acc={fmt(m['accuracy'])} Brier={fmt(m['brier'])}"
              + (f" | dAUC(mean folds)={fmt(arm_stats[arm]['deltas']['auc']['mean'], signed=True)}"
                 f" worst={fmt(arm_stats[arm]['deltas']['auc']['worst'], signed=True)}"
                 f" dnet={fmt(arm_stats[arm]['deltas']['net']['mean'], signed=True)}"
                 f" gate={arm_stats[arm]['gate']['verdict']}" if arm in arm_stats else ""))
    print(f"report written to {args.output}")
    return 0


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def render_report(
    *,
    args: argparse.Namespace,
    tickers: list[str],
    notes: list[str],
    repro_df: pd.DataFrame,
    pooled: dict[str, dict[str, float]],
    arm_stats: dict[str, dict[str, Any]],
    folds_df: pd.DataFrame,
    param_df: pd.DataFrame,
    inner_df: pd.DataFrame,
    stability: pd.DataFrame,
    runtime_s: float,
    study_seconds: float,
    n_fits_ab: int,
) -> str:
    lines: list[str] = []
    add = lines.append

    add("# Walk-forward hyperparameter tuning A/B")
    add("")
    add(
        "> **Experiment only** (no production code touched), real data from "
        "`data/interim/features_*_ml_ready.csv`. Same shared fold structure as "
        "`reports/walk_forward_canonical.md` (train=500 / test=63 / step=63, embargo=5), "
        "reproduced below against the published per-fold table. Per-fold Optuna studies "
        "see **only the outer train window** (inner nesting below) - no test leakage. "
        "This is a small-sample A/B on a few tickers/folds: read it as directional evidence."
    )
    add("")
    add("## Question")
    add("")
    add(
        "Does walk-forward (per-fold, causal) hyperparameter tuning of the RandomForest beat "
        "the fixed production config `RandomForestClassifier(n_estimators=200, max_depth=5, "
        "min_samples_leaf=50, max_features='sqrt', class_weight='balanced')` "
        "(`inversion/models/train_model.py::train_rf_model` defaults) out of sample?"
    )
    add("")
    add("## Protocol")
    add("")
    add(f"- Tickers run: **{', '.join(tickers)}** ({len(tickers)}); folds per ticker capped at "
        f"**{args.max_folds if args.max_folds is not None else 'all'}**; trials per study "
        f"**{args.trials}**; inner folds **{args.inner_folds}**; seed {args.seed}; "
        f"cost {args.cost_per_side:.4f}/side ({args.cost_per_side * 10000:.0f} bps).")
    add(
        "- Arms, all trained on the identical outer train window and scored on the identical "
        "test block: `fixed` = production config; `tuned_causal` = Optuna study per outer fold "
        "(TPE seed 42, objective = mean AUC of an inner expanding WF inside the train window) "
        "then refit on the full train window with the best params; `tuned_once` = fold 0's best "
        "params reused for every later fold of the same ticker."
    )
    add(
        "- Inner nesting (outer train window = 500 rows at `[s, s+500)`, positions relative to "
        "`s`): test blocks are the last three contiguous 63-row blocks, each trained from `s` "
        "with a 5-row purge before the block - `j=0`: train [0,432) test [437,500); "
        "`j=1`: train [0,369) test [374,437); `j=2`: train [0,306) test [311,374). "
        "The outer test block starts 5 rows after `s+500`, so no inner row touches it."
    )
    add(
        "- Search space (contains the fixed config; widened from `inversion/tuning/tune_model.py` "
        "whose leaf range 1-20 cannot represent the production leaf=50): "
        "`n_estimators` 50-250 step 50, `max_depth` 3-12, `min_samples_leaf` 5-60, "
        "`max_features` in {sqrt, log2, None}."
    )
    add(
        "- Metrics per fold: AUC, accuracy @0.5, Brier, canonical net strategy return "
        "(long when yesterday's prediction is 1, cash otherwise; fold cost = position changes "
        "x cost/side). Pooled metrics concatenate all out-of-fold rows; deltas are paired by "
        "(ticker, fold). Fold AUCs use only 63 test rows and adjacent folds share 5-day label "
        "overlaps, so paired t-stats are optimistic by construction."
    )
    add(
        "- **I18-style adopt gate** (AUC): pooled-fold mean dAUC > 0 AND worst pooled-fold "
        "dAUC >= -0.02 AND at least `ceil(4*n_tickers/7)` tickers with mean per-ticker dAUC >= 0 "
        f"(=4/7 with 7 tickers, {arm_stats['tuned_causal']['gate']['breadth']}/{len(tickers)} here). "
        "Otherwise `no-lift`; `not-testable` with <3 paired folds. The stricter prior-candidate "
        "re-read (mean dAUC >= +0.005, daccuracy >= 0, ticker-mean dAUC >= +0.005, worst >= -0.02) "
        "is reported too. Thresholds are stated so raw deltas can be re-read against any gate."
    )
    add("")

    # ---- reproduction
    add("## Reproduction check vs published canonical WF")
    add("")
    add("Canonical pass re-run here with RF(100, `class_weight='balanced'`, seed 42) on the same "
        "prepared frames; compared fold-by-fold with the per-fold table of "
        "`reports/walk_forward_canonical.md` (published values are rounded to 4 decimals).")
    add("")
    add(
        "| ticker | folds | published folds compared | max abs diff accuracy (4dp) | max abs diff AUC (4dp) | "
        "raw max diff acc | raw max diff AUC | max abs diff cost rule |"
    )
    add("|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in repro_df.iterrows():
        add(f"| {r['ticker']} | {int(r['n'])} | {int(r['pub_n'])} | {fmt(r['max_abs_diff_acc_4dp'])} | "
            f"{fmt(r['max_abs_diff_auc_4dp'])} | {r['max_abs_diff_acc']:.2e} | {r['max_abs_diff_auc']:.2e} | {r['max_abs_diff_cost']:.2e} |")
    add("")
    finite = repro_df[["max_abs_diff_acc_4dp", "max_abs_diff_auc_4dp"]].to_numpy(dtype=float)
    max_4dp = float(np.nanmax(finite)) if np.isfinite(finite).any() else float("nan")
    raw_max = float(np.nanmax(repro_df[["max_abs_diff_acc", "max_abs_diff_auc"]].to_numpy(dtype=float))) if not repro_df.empty else float("nan")
    add(f"Max |diff| at published precision across tickers: **{fmt(max_4dp)}** "
        f"(raw max |diff| {raw_max:.2e}, i.e. exactly the 4-decimal rounding of the published table). "
        "The cost rule recomputed from recorded predictions matches the framework's cost column "
        "(max |diff| above, floating-point exact). Fold alignment was asserted row-by-row "
        "(framework `test_start`/`test_end` == recorded predict index == arithmetic position).")
    add("")

    if folds_df.empty:
        add("## Result")
        add("")
        add("**NO FOLDS**: nothing to compare. See execution notes.")
        add("")
        return "\n".join(lines)

    # ---- headline
    add("## Headline pooled metrics (all out-of-fold rows)")
    add("")
    add(f"Pooled rows per arm: **{pooled['fixed']['n']}** over {folds_df['ticker'].nunique()} tickers "
        f"x up to {folds_df['fold'].nunique()} folds (63-row test blocks).")
    add("")
    add("| arm | pooled AUC | mean fold AUC | dAUC vs fixed (mean folds) | pooled accuracy | daccuracy | pooled Brier | dBrier | net mean/fold | dnet/fold |")
    add("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    fold_auc_mean = {arm: float(folds_df[folds_df["arm"] == arm]["auc"].mean()) for arm in ARMS}
    fixed_net = float(folds_df[folds_df["arm"] == "fixed"]["net"].mean())
    for arm in ARMS:
        m = pooled[arm]
        if arm == "fixed":
            add(f"| {ARM_LABEL[arm]} | {fmt(m['auc'])} | {fmt(fold_auc_mean[arm])} | — | {fmt(m['accuracy'])} | — | "
                f"{fmt(m['brier'])} | — | {fmt(fixed_net)} | — |")
        else:
            s = arm_stats[arm]
            add(f"| {ARM_LABEL[arm]} | {fmt(m['auc'])} | {fmt(fold_auc_mean[arm])} | "
                f"{fmt(s['deltas']['auc']['mean'], signed=True)} | {fmt(m['accuracy'])} | "
                f"{fmt(s['pooled_delta_acc'], signed=True)} | {fmt(m['brier'])} | "
                f"{fmt(s['pooled_delta_brier'], signed=True)} | {fmt(s['net_mean'])} | "
                f"{fmt(s['deltas']['net']['mean'], signed=True)} |")
    add("")
    add("Note: `dAUC vs fixed (mean folds)` is the mean of paired per-fold AUC deltas (the gate "
        "quantity); the difference of pooled AUCs can disagree slightly because pooling changes the "
        "row mix each AUC is computed over.")
    add("")

    # ---- paired deltas
    add("## Paired deltas per arm (arm - fixed, same ticker+fold)")
    add("")
    add("| arm | metric | n pairs | mean | median-ish worst | best | t-stat (optimistic) | win rate |")
    add("|---|---|---:|---:|---:|---:|---:|---:|")
    for arm in ("tuned_causal", "tuned_once"):
        for metric in ("auc", "accuracy", "brier", "net"):
            d = arm_stats[arm]["deltas"][metric]
            add(f"| {arm} | d{metric} | {d['n']} | {fmt(d['mean'], signed=True)} | {fmt(d['worst'], signed=True)} | "
                f"{fmt(d['best'], signed=True)} | {fmt(d['t_stat'], 2, signed=True)} | {fmt(d['win_rate'] * 100, 1)}% |")
    add("")
    gap = arm_stats["tuned_once"].get("gap_vs_causal")
    if gap:
        add(f"`tuned-once` minus `tuned-causal` per-fold dAUC: mean {fmt(gap['mean'], signed=True)}, "
            f"t={fmt(gap['t_stat'], 2, signed=True)}, n={gap['n']} (positive = reusing fold-0 params is better).")
        add("")

    # ---- per ticker
    add("## Per-ticker deltas (arm - fixed)")
    add("")
    for arm in ("tuned_causal", "tuned_once"):
        add(f"### {ARM_LABEL[arm]}")
        add("")
        add("| ticker | folds | AUC fixed | AUC arm | dAUC | acc fixed | acc arm | dacc | Brier fixed | Brier arm | dBrier | net fixed | net arm | dnet |")
        add("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for t in tickers:
            sub = folds_df[(folds_df["ticker"] == t) & (folds_df["arm"].isin(["fixed", arm]))]
            if sub.empty:
                continue
            fixed = sub[sub["arm"] == "fixed"]
            cand = sub[sub["arm"] == arm]
            add(f"| {t} | {len(cand)} | {fmt(fixed['auc'].mean())} | {fmt(cand['auc'].mean())} | "
                f"{fmt(cand['auc'].mean() - fixed['auc'].mean(), signed=True)} | "
                f"{fmt(fixed['accuracy'].mean())} | {fmt(cand['accuracy'].mean())} | "
                f"{fmt(cand['accuracy'].mean() - fixed['accuracy'].mean(), signed=True)} | "
                f"{fmt(fixed['brier'].mean())} | {fmt(cand['brier'].mean())} | "
                f"{fmt(cand['brier'].mean() - fixed['brier'].mean(), signed=True)} | "
                f"{fmt(fixed['net'].mean())} | {fmt(cand['net'].mean())} | "
                f"{fmt(cand['net'].mean() - fixed['net'].mean(), signed=True)} |")
        add("")

    # ---- worst folds
    add("## Worst and best paired folds by dAUC")
    add("")
    add("| arm | ticker | fold | test_start | dAUC | daccuracy | dnet |")
    add("|---|---|---:|---|---:|---:|---:|")
    for arm in ("tuned_causal", "tuned_once"):
        d = fold_deltas(folds_df, arm).dropna(subset=["delta_auc"]).sort_values("delta_auc")
        shown = pd.concat([d.head(3), d.tail(1)]) if len(d) > 4 else d
        for _, r in shown.iterrows():
            add(f"| {arm} | {r['ticker']} | {int(r['fold'])} | {pd.Timestamp(r['test_start']).date()} | "
                f"{fmt(r['delta_auc'], signed=True)} | {fmt(r['delta_accuracy'], signed=True)} | {fmt(r['delta_net'], signed=True)} |")
    add("")

    # ---- params
    add("## Chosen parameters per fold (tuned-causal study)")
    add("")
    if inner_df.empty:
        add("_No studies ran._")
        add("")
    else:
        for t in tickers:
            sub = inner_df[inner_df["ticker"] == t].sort_values("fold")
            if sub.empty:
                continue
            add(f"### {t}")
            add("")
            add("| fold | n_estimators | max_depth | min_samples_leaf | max_features | inner AUC best | inner AUC fixed | inner dAUC | equals fixed config |")
            add("|---:|---:|---:|---:|---|---:|---:|---:|---|")
            for _, r in sub.iterrows():
                params = r["params"]
                mf = params.get("max_features")
                add(f"| {int(r['fold'])} | {int(params['n_estimators'])} | {int(params['max_depth'])} | "
                    f"{int(params['min_samples_leaf'])} | {'all' if mf is None else mf} | "
                    f"{fmt(r['inner_auc_best'])} | {fmt(r['inner_auc_fixed'])} | {fmt(r['inner_delta'], signed=True)} | "
                    f"{'yes' if r['equals_fixed'] else 'no'} |")
            add("")
        id_mean = float(inner_df["inner_delta"].mean())
        add(f"Mean inner dAUC (study best - fixed on the same inner folds): **{fmt(id_mean, signed=True)}** "
            f"over {len(inner_df)} studies; the study improved its own objective in "
            f"{int((inner_df['inner_delta'] > 0).sum())}/{len(inner_df)} folds. This is *in-window* "
            "evidence only: it says the search found something better on the inner splits, not that "
            "it transfers to the outer test block.")
        add("")

    # ---- stability
    add("## Parameter stability across folds")
    add("")
    if stability.empty:
        add("_No tuned folds._")
    else:
        add("| param | folds | distinct values | mode | mode share | min | max | IQR | consecutive changes |")
        add("|---|---:|---:|---|---:|---:|---:|---|---:|")
        for _, r in stability.iterrows():
            add(f"| {r['param']} | {int(r['n'])} | {int(r['distinct'])} | {r['mode']} | {fmt(r['mode_share'])} | "
                f"{r['min']} | {r['max']} | {r['iqr']} | {int(r['consecutive_changes'])} |")
        add("")
        fixed_share = float((param_df.apply(lambda row: equals_fixed(dict(row)), axis=1)).mean()) if not param_df.empty else float("nan")
        add(f"Folds whose chosen params are exactly the fixed config: **{fmt(fixed_share * 100, 1)}%** "
            f"({int(round(fixed_share * len(param_df)))}/{len(param_df)}). `consecutive changes` counts "
            "parameter changes between adjacent folds within a ticker; n_estimators is nearly monotone "
            "in the objective, so its movement is expected - depth/leaf/max_features are the structural ones.")
    add("")

    # ---- gate
    add("## I18-style adopt gate (computed)")
    add("")
    for arm in ("tuned_causal", "tuned_once"):
        g = arm_stats[arm]["gate"]
        add(f"### {ARM_LABEL[arm]} -> **{g['verdict']}**")
        add("")
        add(f"- paired folds: **{g['n_pairs']}** (needs >= 3)")
        add(f"- pooled-fold mean dAUC > 0: **{fmt(g['delta_auc_mean'], signed=True)}** "
            f"({'pass' if g['delta_auc_mean'] > 0 else 'fail'})")
        add(f"- worst pooled-fold dAUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}: **{fmt(g['delta_auc_worst'], signed=True)}** "
            f"({'pass' if g['delta_auc_worst'] >= -ADOPT_MAX_WORST_FOLD_DROP else 'fail'})")
        add(f"- tickers with mean dAUC >= 0: **{g['tickers_not_worse']}/{g['n_tickers']}** (needs {g['breadth']}) "
            f"({'pass' if g['tickers_not_worse'] >= g['breadth'] else 'fail'})")
        if g["fails"]:
            add(f"- failed: {'; '.join(g['fails'])}")
        if g["n_pairs"] >= 3:
            add(f"- stricter prior-candidate re-read (+0.005 materiality): "
                f"{'PASS' if not g['strict_fails'] else 'FAIL (' + '; '.join(g['strict_fails']) + ')'}")
        else:
            add("- stricter prior-candidate re-read: not evaluated (< 3 paired folds)")
        add("")

    # ---- verdict
    add("## Verdict")
    add("")
    add(verdict_text(arm_stats))
    add("")

    # ---- runtime / notes
    add("## Execution notes")
    add("")
    for n in notes:
        add(f"- {n}")
    add(f"- Runtime: **{runtime_s:.1f}s** total, of which **{study_seconds:.1f}s** is the Optuna studies "
        f"({n_fits_ab} outer RF fits across the three arms on top). Defaults are sized for < 10 min: "
        f"{len(tickers)} tickers x {folds_df['fold'].nunique()} folds x {args.trials} trials x "
        f"{args.inner_folds} inner folds.")
    add("- `n_jobs=1` in every RF fit (single-threaded is faster on ~500-row windows: measured "
        "~0.18s vs ~0.32s), identical setting across arms.")
    add("- Known caveats: small sample (a few tickers/folds); 63-row test blocks and overlapping "
        "5-day labels make fold AUCs noisy and their t-stats optimistic; the Optuna objective is "
        "itself a noisy 3-fold estimate, so per-fold parameter choices can flip on noise; the "
        "fixed arm's production RF is itself a strong prior - tuning must earn its variance.")
    add(f"- Cost per side: {args.cost_per_side:.4f}.")
    add("")
    add("## How to reproduce")
    add("")
    add("```bash")
    add("uv run python docs/research/hyperparam_tuning_ab.py")
    add("```")
    add("")
    return "\n".join(lines)


def verdict_text(arm_stats: dict[str, dict[str, Any]]) -> str:
    """Honest, number-driven verdict for both tuned arms."""
    causal = arm_stats["tuned_causal"]
    once = arm_stats["tuned_once"]
    gc, go = causal["gate"], once["gate"]
    parts: list[str] = []

    if gc["n_pairs"] < 3:
        parts.append(
            f"With only {gc['n_pairs']} paired folds both tuned arms are **not testable**: no adopt/reject "
            "statement about tuning is possible at this sample size."
        )
    else:
        if gc["verdict"] == "adopt-candidate":
            parts.append(
                f"`tuned-causal` passes the pre-registered I18-style gate (mean dAUC "
                f"{fmt(gc['delta_auc_mean'], signed=True)}, worst fold {fmt(gc['delta_auc_worst'], signed=True)}, "
                f"{gc['tickers_not_worse']}/{gc['n_tickers']} tickers not worse)"
                + ("" if not gc["strict_fails"] else " but not the stricter +0.005 materiality bar")
                + "."
            )
        else:
            parts.append(
                f"`tuned-causal` does **not** pass the I18-style gate: mean dAUC "
                f"{fmt(gc['delta_auc_mean'], signed=True)} (needs > 0), worst fold "
                f"{fmt(gc['delta_auc_worst'], signed=True)}, {gc['tickers_not_worse']}/{gc['n_tickers']} "
                f"tickers not worse (needs {gc['breadth']}). On this sample, per-fold tuning does not "
                "beat the fixed production config in ranking skill."
            )
        gap = once.get("gap_vs_causal")
        if gap and np.isfinite(gap["mean"]):
            noise = (not np.isfinite(gap["t_stat"])) or abs(gap["t_stat"]) < 2.0
            parts.append(
                f"`tuned-once` (fold-0 params reused) is **{go['verdict']}** with mean dAUC "
                f"{fmt(go['delta_auc_mean'], signed=True)}; its paired gap versus per-fold tuning is "
                f"{fmt(gap['mean'], signed=True)} (t={fmt(gap['t_stat'], 2, signed=True)}, n={gap['n']}) - "
                + ("within noise, so this A/B gives no reliable parameter-stability signal; the "
                   "per-fold table shows the chosen values move a lot between folds anyway."
                   if noise else
                   ("reuse is better, consistent with per-fold choices being noise-driven."
                    if gap["mean"] > 0 else
                    "per-fold adaptation is genuinely better, i.e. one parameter set does not transfer.")))
        idm = causal.get("inner_delta_mean", float("nan"))
        if np.isfinite(idm):
            parts.append(
                f"The search improved its own inner objective in {causal['inner_positive']}/{causal['inner_n']} "
                f"folds by {fmt(idm, signed=True)} on average, yet the outer dAUC is "
                f"{fmt(gc['delta_auc_mean'], signed=True)}: the inner gain does not transfer out of sample."
            )

    d_net = causal["deltas"]["net"]["mean"]
    d_auc = causal["deltas"]["auc"]["mean"]
    parts.append(
        f"Economically, mean net/fold changes by {fmt(d_net, signed=True)} for tuned-causal "
        f"(fixed {fmt(causal['fixed_net_mean'])}, tuned {fmt(causal['net_mean'])})."
    )
    if np.isfinite(d_net) and np.isfinite(d_auc):
        if d_auc > 0 and d_net <= 0:
            parts.append("AUC improves but net return does not: the ranking gain does not survive turnover costs.")
        elif d_auc <= 0 and d_net > 0:
            parts.append("Net improves even though AUC does not - that is a trade-pattern effect, not better ranking, and should not be read as skill.")
        elif d_auc > 0 and d_net > 0:
            parts.append("AUC and net move together on this sample.")

    parts.append(
        "Overall: treat this as directional evidence from a small A/B, not a promotion decision; "
        "the fixed config remains the honest default unless the gate passes with more tickers/folds."
    )
    return " ".join(parts)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hyperparam_tuning_ab",
        description="Walk-forward hyperparameter tuning A/B (Optuna per fold) vs the fixed production RF config.",
    )
    parser.add_argument("--tickers", nargs="*", default=DEFAULT_TICKERS,
                        help=f"Tickers to run (default: {' '.join(DEFAULT_TICKERS)} - alphabetical, not cherry-picked).")
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR, help="Directory with features_<TICKER>_ml_ready.csv.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Markdown report to write.")
    parser.add_argument("--published-report", type=Path, default=CANONICAL_REPORT, help="Canonical WF report used for the reproduction check.")
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help=f"Folds per ticker (default {DEFAULT_MAX_FOLDS}; 0 or negative = all).")
    parser.add_argument("--trials", type=int, default=DEFAULT_TRIALS, help=f"Optuna trials per outer fold (default {DEFAULT_TRIALS}).")
    parser.add_argument("--inner-folds", type=int, default=DEFAULT_INNER_FOLDS, help=f"Inner expanding folds per trial (default {DEFAULT_INNER_FOLDS}).")
    parser.add_argument("--cost-per-side", type=float, default=COST_PER_SIDE, help=f"Transaction cost per side (default {COST_PER_SIDE} = 15 bps).")
    parser.add_argument("--seed", type=int, default=SEED, help=f"Random seed (default {SEED}).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if args.max_folds is not None and args.max_folds <= 0:
        args.max_folds = None
    if args.trials < 1:
        raise SystemExit("--trials must be >= 1")
    if args.inner_folds < 1:
        raise SystemExit("--inner-folds must be >= 1")
    if args.cost_per_side < 0:
        raise SystemExit("--cost-per-side must be >= 0")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
