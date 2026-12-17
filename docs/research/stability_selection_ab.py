"""Stability-path feature selection A/B on canonical walk-forward folds (idea #4).

EXPERIMENT ONLY: this script writes only its own markdown report
(``docs/research/stability_selection_ab_report.md``); no production code is
touched and nothing is wired into training defaults.

Question (``docs/research/ideas_profitability.md`` idea #4, source
arXiv:2610.13644): does keeping only the features that are repeatedly selected
across walk-forward folds -- the stability path -- cut selection noise without
adding a new feature family, and does it improve out-of-sample AUC/accuracy/net
on the *same* folds?

Protocol (identical to ``scripts/walk_forward_canonical.py``, imported
read-only where possible): rolling train=500 / test=63 / step=63, embargo=5 >=
target horizon 5, ``RandomForestClassifier(n_estimators=100,
class_weight='balanced')`` retrained per fold, 36-column feature contract from
``available_feature_cols`` on ``data/interim/features_*_ml_ready.csv``, 15 bps
per side on every position change inside the test fold. By default only the
first 20 folds per ticker are run (``--max-folds 20``; 0 = all) because the
stability path needs a *history* of past folds per ticker anyway and the full
run is ~7 x 60 folds.

Per-fold feature ranking (the "selector"):
  impurity importance (``RandomForestClassifier.feature_importances_``) by
  default -- it comes free from the fold model and keeps the runtime sane at
  7 tickers x 20 folds x 36 features. ``--importance permutation
  --n-repeats 1`` is supported for honesty (permutation ROC-AUC importance on
  the *test* fold, which is only ever used by later folds, so no look-ahead);
  single-class test folds fall back to impurity. Either way a fold's ranking is
  "top-K features", K = half the contract (18 of 36) unless ``--top-k``.

Causality (strict no-lookahead): for fold k the selection frequencies use ONLY
rankings of folds 0..k-1. The current fold's ranking is appended after the arm
is evaluated. Folds with fewer than ``--min-history`` (default 3) past folds
fall back to all 36 features (identical metrics to baseline by construction).
If the stable set comes out empty it also falls back to all features (counted
in the report).

Arms (same folds, same RF hyper-parameters, only the feature subset differs):
  1. ``baseline``        all 36 features (the canonical model).
  2. ``stable_set``      keep features selected in >= 60 % of past folds.
  3. ``unstable_dropped`` drop features selected in < 20 % of past folds
                         (complement view: everything with >= 20 % stays).

Metrics per fold: AUC, accuracy, canonical strategy net return (long if the
previous prediction is 1, cash otherwise, 15 bps per position change), cost,
position changes, plus buy & hold for context.

Verdict rule (I18-style adoption gate, pre-registered here and identical to
``docs/research/uniqueness_weights_ab.py``): a treatment arm is
``adopt-candidate`` only if ALL of pooled-fold mean dAUC >= +0.005, pooled
mean dacc >= 0, ticker-mean-of-means dAUC >= +0.005, dAUC > 0 in >= 4 tickers,
worst pooled-fold dAUC >= -0.02, with >= 3 paired AUC folds. Otherwise
``no-lift``; ``not-testable`` = < 3 paired AUC folds. Idea #4's own expected
bar (mean dAUC >= +0.003, worst fold >= -0.02, feature count -30 % or more,
net/fold >= baseline) is reported as a secondary re-read, not part of the
I18 verdict.

Usage:
    uv run python docs/research/stability_selection_ab.py
    uv run python docs/research/stability_selection_ab.py --tickers AAPL MSFT --max-folds 8
    uv run python docs/research/stability_selection_ab.py --importance permutation --n-repeats 1
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import accuracy_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from inversion.backtest.walk_forward_framework import validate_no_lookahead  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402
from walk_forward_canonical import enforce_embargo, strategy_return_net  # noqa: E402

DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "stability_selection_ab_report.md"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_STEP_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 20
DEFAULT_SEED = 42
DEFAULT_STABLE_THRESHOLD = 0.60
DEFAULT_UNSTABLE_THRESHOLD = 0.20
DEFAULT_MIN_HISTORY = 3
DEFAULT_IMPORTANCE = "impurity"
DEFAULT_N_REPEATS = 1

ARM_BASELINE = "baseline"
ARM_STABLE = "stable_set"
ARM_UNSTABLE = "unstable_dropped"
TREATMENT_ARMS = (ARM_STABLE, ARM_UNSTABLE)
ALL_ARMS = (ARM_BASELINE, *TREATMENT_ARMS)

ARM_LABELS = {
    ARM_BASELINE: "all 36 features (canonical model)",
    ARM_STABLE: "features selected in >= 60% of past folds",
    ARM_UNSTABLE: "drop features selected in < 20% of past folds",
}

METRICS = ["auc", "accuracy", "net", "cost", "changes"]

# I18-style adopt gate (identical thresholds to uniqueness_weights_ab.py).
ADOPT_MIN_DELTA_AUC = 0.005
ADOPT_MIN_POSITIVE_TICKERS = 4
ADOPT_MAX_WORST_FOLD_DROP = 0.02
MIN_PAIRED_FOLDS = 3

# Idea #4's own expected bar (secondary re-read, not the I18 verdict).
IDEA_MIN_DELTA_AUC = 0.003
IDEA_MIN_FEATURE_REDUCTION = 0.30

# Noise / low-value candidates from docs/research/feature_value_audit.md
# ("Noise / low-value candidates (common features)", negative permutation
# importance on average). Kept as declared; features absent from the 36-column
# contract are ignored when overlapping.
AUDIT_NOISE_FEATURES = [
    "volatility_21",
    "volatility",
    "lag_1",
    "volume",
    "lag_20",
    "vwap",
    "momentum_63",
    "quarter",
    "high",
    "log_volume",
    "day_of_week",
]

FOLD_COLUMNS = [
    "ticker",
    "period",
    "test_start",
    "test_end",
    "buy_hold",
    "n_features_total",
    "top_k",
    "history_folds",
    "fallback_stable",
    "fallback_unstable",
    "n_stable",
    "n_unstable",
    *[f"{arm}_{m}" for arm in ALL_ARMS for m in METRICS],
    *[f"{arm}_active" for arm in TREATMENT_ARMS],
]


# ---------------------------------------------------------------------------
# Frame preparation / fold geometry (mirrors scripts/walk_forward_canonical.py)
# ---------------------------------------------------------------------------


def prepare_frame(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    """Sort by timestamp, index it, and drop rows NaN in features/target/close."""
    out = df.copy()
    if "timestamp" in out.columns:
        out["timestamp"] = pd.to_datetime(out["timestamp"])
        out = out.sort_values("timestamp").set_index("timestamp")
    else:
        out.index = pd.to_datetime(out.index)
        out = out.sort_index()
    return out.dropna(subset=[*feature_cols, "target", "close"])


def fold_starts(
    n_rows: int,
    *,
    train_size: int,
    test_size: int,
    embargo: int,
    step: int,
    max_folds: int | None,
) -> list[int]:
    """Start offsets of the canonical rolling folds (same loop as the framework)."""
    starts: list[int] = []
    start = 0
    while start + train_size + embargo + test_size <= n_rows:
        starts.append(start)
        start += step
    return starts[:max_folds] if max_folds is not None else starts


def positive_proba(model: RandomForestClassifier, X: pd.DataFrame) -> np.ndarray:
    """P(y=1) with the same class handling as the canonical recording wrapper."""
    classes = list(getattr(model, "classes_", [0, 1]))
    if len(classes) == 1:
        return np.full(len(X), 1.0 if classes[0] == 1 else 0.0)
    proba = np.asarray(model.predict_proba(X))
    col = classes.index(1) if 1 in classes else proba.shape[1] - 1
    return proba[:, col]


def evaluate_model(
    model: RandomForestClassifier,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
    close: np.ndarray,
    cost_per_side: float,
) -> dict[str, float]:
    """AUC/accuracy/canonical net/cost/position changes for one fitted fold model."""
    preds = np.asarray(model.predict(X_test))
    proba = positive_proba(model, X_test)
    auc = float(roc_auc_score(y_test, proba)) if len(np.unique(y_test)) > 1 else float("nan")
    positions = np.where(preds > 0, 1.0, 0.0)
    changes = int(np.sum(positions[1:] != positions[:-1])) if len(positions) > 1 else 0
    cost = changes * float(cost_per_side)
    net = strategy_return_net(preds, close, cost)
    return {
        "auc": auc,
        "accuracy": float(accuracy_score(y_test, preds)),
        "net": float(net),
        "cost": float(cost),
        "changes": float(changes),
    }


def buy_and_hold(close: np.ndarray) -> float:
    prices = np.asarray(close, dtype=float)
    if len(prices) < 2 or prices[0] == 0:
        return 0.0
    return float(prices[-1] / prices[0] - 1.0)


def rank_features(
    model: RandomForestClassifier,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
    feature_cols: list[str],
    *,
    importance: str,
    n_repeats: int,
    seed: int,
) -> tuple[list[str], np.ndarray, str]:
    """Rank features by importance (descending); ties broken by feature name.

    Returns ``(ranking, values, method_used)``. Permutation ROC-AUC importance
    is computed on the test fold; it is only consumed by *later* folds, which
    is why it has no look-ahead. A single-class test fold (AUC undefined) falls
    back to impurity importance.
    """
    if importance == "permutation" and len(np.unique(y_test)) > 1:
        result = permutation_importance(
            model,
            X_test,
            y_test,
            n_repeats=int(n_repeats),
            random_state=int(seed),
            scoring="roc_auc",
        )
        values = np.asarray(result.importances_mean, dtype=float)
        method = "permutation"
    else:
        values = np.asarray(getattr(model, "feature_importances_", np.zeros(len(feature_cols))), dtype=float)
        method = "impurity" if importance == "impurity" else "impurity (single-class test fold)"
    order = sorted(range(len(feature_cols)), key=lambda i: (-values[i], feature_cols[i]))
    return [feature_cols[i] for i in order], values, method


# ---------------------------------------------------------------------------
# Per-ticker run: one shared fold pass, causal selection, arm refits
# ---------------------------------------------------------------------------


def run_ticker(
    frame: pd.DataFrame,
    feature_cols: list[str],
    *,
    ticker: str,
    args: argparse.Namespace,
    embargo: int,
    max_folds: int | None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Run every canonical fold of one ticker; return (folds, selection freq, info)."""
    starts = fold_starts(
        len(frame),
        train_size=args.train_size,
        test_size=args.test_size,
        embargo=embargo,
        step=args.step_size,
        max_folds=max_folds,
    )
    top_k = int(args.top_k) if args.top_k else max(1, len(feature_cols) // 2)
    top_k = min(top_k, len(feature_cols))
    counts = np.zeros(len(feature_cols), dtype=float)
    rankings: list[list[str]] = []
    rows: list[dict[str, Any]] = []
    method_counts: dict[str, int] = {}
    fallback_stable = 0
    fallback_unstable = 0
    empty_stable = 0

    for period, start in enumerate(starts):
        train = frame.iloc[start : start + args.train_size]
        test_start = start + args.train_size + embargo
        test = frame.iloc[test_start : test_start + args.test_size]
        y_train = train["target"].to_numpy()
        y_test = test["target"].to_numpy()
        X_train = train[feature_cols]
        X_test = test[feature_cols]
        close = test["close"].to_numpy(dtype=float)

        model = RandomForestClassifier(
            n_estimators=int(args.n_estimators),
            random_state=int(args.seed),
            n_jobs=-1,
            class_weight="balanced",
        )
        model.fit(X_train, y_train)
        ranking, _values, method = rank_features(
            model,
            X_test,
            y_test,
            feature_cols,
            importance=args.importance,
            n_repeats=args.n_repeats,
            seed=args.seed,
        )
        method_counts[method] = method_counts.get(method, 0) + 1

        history = len(rankings)
        freq = counts / history if history else np.zeros(len(feature_cols))
        if history >= args.min_history:
            stable = [f for i, f in enumerate(feature_cols) if freq[i] >= args.stable_threshold]
            keep_unstable = [f for i, f in enumerate(feature_cols) if freq[i] >= args.unstable_threshold]
            fb_stable = not stable
            if fb_stable:
                empty_stable += 1
                stable = list(feature_cols)
            fb_unstable = len(keep_unstable) == len(feature_cols)
        else:
            stable = list(feature_cols)
            keep_unstable = list(feature_cols)
            fb_stable = True
            fb_unstable = True
        fallback_stable += int(fb_stable)
        fallback_unstable += int(fb_unstable)

        row: dict[str, Any] = {
            "ticker": ticker,
            "period": period,
            "test_start": test.index[0],
            "test_end": test.index[-1],
            "buy_hold": buy_and_hold(close),
            "n_features_total": len(feature_cols),
            "top_k": top_k,
            "history_folds": history,
            "fallback_stable": bool(fb_stable),
            "fallback_unstable": bool(fb_unstable),
            "n_stable": len(stable),
            "n_unstable": len(keep_unstable),
        }
        arms = {ARM_BASELINE: list(feature_cols), ARM_STABLE: stable, ARM_UNSTABLE: keep_unstable}
        cache: dict[frozenset[str], dict[str, float]] = {}
        for arm, feats in arms.items():
            key = frozenset(feats)
            if key not in cache:
                if len(feats) == len(feature_cols):
                    cache[key] = evaluate_model(model, X_test, y_test, close, args.cost_per_side)
                else:
                    sub_model = RandomForestClassifier(
                        n_estimators=int(args.n_estimators),
                        random_state=int(args.seed),
                        n_jobs=-1,
                        class_weight="balanced",
                    )
                    sub_model.fit(train[feats], y_train)
                    cache[key] = evaluate_model(sub_model, X_test[feats], y_test, close, args.cost_per_side)
            for m in METRICS:
                row[f"{arm}_{m}"] = cache[key][m]
        row[f"{ARM_STABLE}_active"] = frozenset(stable) != frozenset(feature_cols)
        row[f"{ARM_UNSTABLE}_active"] = frozenset(keep_unstable) != frozenset(feature_cols)
        rows.append(row)

        # Only after evaluating fold k may its ranking influence later folds.
        rankings.append(ranking)
        for f in ranking[:top_k]:
            counts[feature_cols.index(f)] += 1

    folds = pd.DataFrame(rows, columns=FOLD_COLUMNS)
    if starts:
        # Same leakage gate the canonical script runs, on this local fold loop.
        geometry = pd.DataFrame(
            {
                "period": range(len(starts)),
                "train_start": [frame.index[s] for s in starts],
                "train_end": [frame.index[s + args.train_size - 1] for s in starts],
                "test_start": [frame.index[s + args.train_size + embargo] for s in starts],
                "test_end": [frame.index[s + args.train_size + embargo + args.test_size - 1] for s in starts],
            }
        )
        validate_no_lookahead(geometry, min_embargo=embargo, index=frame.index)
    freq = pd.DataFrame(
        {
            "ticker": ticker,
            "feature": feature_cols,
            "selection_freq": (counts / len(rankings)) if rankings else np.zeros(len(feature_cols)),
            "top_k_folds": counts.astype(int),
        }
    )
    info = {
        "ticker": ticker,
        "n_rows": int(len(frame)),
        "n_folds": int(len(folds)),
        "n_features": len(feature_cols),
        "top_k": top_k,
        "fallback_stable": fallback_stable,
        "fallback_unstable": fallback_unstable,
        "empty_stable": empty_stable,
        "importance_methods": dict(method_counts),
    }
    return folds, freq, info


# ---------------------------------------------------------------------------
# Paired summaries / I18-style gate
# ---------------------------------------------------------------------------


def paired_frame(folds: pd.DataFrame, arm: str) -> pd.DataFrame:
    """Treatment - baseline on identical folds (only folds where the arm is active)."""
    if folds.empty:
        return pd.DataFrame()
    out = folds[["ticker", "period", "test_start", "test_end"]].copy()
    for m in METRICS:
        out[f"base_{m}"] = folds[f"{ARM_BASELINE}_{m}"]
        out[f"treat_{m}"] = folds[f"{arm}_{m}"]
        out[f"delta_{m}"] = out[f"treat_{m}"] - out[f"base_{m}"]
    out["active"] = folds[f"{arm}_active"].astype(bool)
    return out[out["active"]].reset_index(drop=True)


def _stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "min": float(arr.min()),
        "n": int(len(arr)),
    }


def summarize_deltas(deltas: pd.DataFrame) -> list[dict[str, Any]]:
    """One row per ticker plus one pooled row, with paired deltas per metric."""
    rows: list[dict[str, Any]] = []
    if deltas.empty:
        return rows

    def fill(prefix: dict[str, Any], sub: pd.DataFrame) -> dict[str, Any]:
        row = dict(prefix)
        row["n_folds"] = int(len(sub))
        for m in METRICS:
            col = f"delta_{m}"
            vals = pd.to_numeric(sub[col], errors="coerce").to_numpy(dtype=float)
            finite = np.isfinite(vals)
            s = _stats(vals[finite])
            row[f"delta_{m}_n"] = s["n"]
            row[f"delta_{m}_mean"] = s["mean"]
            row[f"delta_{m}_std"] = s["std"]
            row[f"delta_{m}_min"] = s["min"]
            row[f"base_{m}_mean"] = _stats(sub.loc[finite, f"base_{m}"])["mean"]
            row[f"treat_{m}_mean"] = _stats(sub.loc[finite, f"treat_{m}"])["mean"]
            if s["n"] > 1 and np.isfinite(s["std"]) and s["std"] > 0:
                t = s["mean"] / (s["std"] / math.sqrt(s["n"]))
                row[f"delta_{m}_p"] = float(math.erfc(abs(t) / math.sqrt(2.0)))
            else:
                row[f"delta_{m}_p"] = float("nan")
        return row

    for ticker, sub in sorted(deltas.groupby("ticker", sort=True), key=lambda kv: str(kv[0])):
        rows.append(fill({"ticker": str(ticker), "scope": "ticker"}, sub))
    pooled = fill({"ticker": "POOLED", "scope": "pooled_folds"}, deltas)
    ticker_rows = [r for r in rows if r["scope"] == "ticker"]
    for m in METRICS:
        key = f"delta_{m}_mean"
        vals = [r[key] for r in ticker_rows if np.isfinite(r.get(key, np.nan))]
        pooled[f"delta_{m}_ticker_mean_of_means"] = float(np.mean(vals)) if vals else float("nan")
    rows.append(pooled)
    return rows


def gate_checks(summary: list[dict[str, Any]]) -> tuple[str, list[tuple[str, bool, str]]]:
    """I18-style adopt gate; returns (verdict, [(check, passed, detail), ...])."""
    pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
    ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
    n_auc = int(pooled.get("delta_auc_n", 0) or 0)
    d_auc = pooled.get("delta_auc_mean", float("nan"))
    d_acc = pooled.get("delta_accuracy_mean", float("nan"))
    d_auc_ticker_mean = pooled.get("delta_auc_ticker_mean_of_means", float("nan"))
    worst_d_auc = pooled.get("delta_auc_min", float("nan"))
    positive_tickers = sum(
        1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0
    )
    checks: list[tuple[str, bool, str]] = [
        (
            f"paired AUC folds >= {MIN_PAIRED_FOLDS}",
            bool(n_auc >= MIN_PAIRED_FOLDS),
            f"n_paired_auc={n_auc}, n_active_folds={pooled.get('n_folds', 0)}",
        ),
        (
            f"pooled mean delta AUC >= +{ADOPT_MIN_DELTA_AUC:.3f}",
            bool(np.isfinite(d_auc) and d_auc >= ADOPT_MIN_DELTA_AUC),
            f"pooled dAUC={_fmt(d_auc, signed=True)}",
        ),
        (
            "pooled mean delta accuracy >= 0",
            bool(np.isfinite(d_acc) and d_acc >= 0),
            f"pooled dacc={_fmt(d_acc, signed=True)}",
        ),
        (
            f"ticker-mean-of-means delta AUC >= +{ADOPT_MIN_DELTA_AUC:.3f}",
            bool(np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= ADOPT_MIN_DELTA_AUC),
            f"ticker-mean dAUC={_fmt(d_auc_ticker_mean, signed=True)}",
        ),
        (
            f"delta AUC mean > 0 in >= {ADOPT_MIN_POSITIVE_TICKERS} tickers",
            bool(positive_tickers >= ADOPT_MIN_POSITIVE_TICKERS),
            f"{positive_tickers}/{len(ticker_rows)} tickers > 0",
        ),
        (
            f"worst pooled-fold delta AUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}",
            bool(np.isfinite(worst_d_auc) and worst_d_auc >= -ADOPT_MAX_WORST_FOLD_DROP),
            f"worst dAUC={_fmt(worst_d_auc, signed=True)}",
        ),
    ]
    if n_auc < MIN_PAIRED_FOLDS:
        return "not-testable", checks
    return ("adopt-candidate" if all(ok for _, ok, _ in checks) else "no-lift"), checks


def idea_bar(summary: list[dict[str, Any]], reduction: float) -> list[tuple[str, bool, str]]:
    """Idea #4's own expected bar as a secondary re-read (not the I18 verdict)."""
    pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
    d_auc = pooled.get("delta_auc_mean", float("nan"))
    worst = pooled.get("delta_auc_min", float("nan"))
    d_net = pooled.get("delta_net_mean", float("nan"))
    return [
        (
            f"mean dAUC >= +{IDEA_MIN_DELTA_AUC:.3f}",
            bool(np.isfinite(d_auc) and d_auc >= IDEA_MIN_DELTA_AUC),
            f"dAUC={_fmt(d_auc, signed=True)}",
        ),
        (
            "worst-fold dAUC >= -0.02",
            bool(np.isfinite(worst) and worst >= -ADOPT_MAX_WORST_FOLD_DROP),
            f"worst={_fmt(worst, signed=True)}",
        ),
        (
            f"feature count reduction >= {IDEA_MIN_FEATURE_REDUCTION:.0%}",
            bool(np.isfinite(reduction) and reduction >= IDEA_MIN_FEATURE_REDUCTION),
            f"reduction={_fmt(reduction * 100, 1)}%",
        ),
        (
            "net/fold >= baseline",
            bool(np.isfinite(d_net) and d_net >= 0),
            f"dnet={_fmt(d_net, signed=True)}",
        ),
    ]


# ---------------------------------------------------------------------------
# Baseline consistency against the published canonical report
# ---------------------------------------------------------------------------


def parse_canonical_summary(path: Path) -> dict[str, dict[str, float]]:
    """Parse the per-ticker summary table of reports/walk_forward_canonical.md."""
    if not path.exists():
        return {}
    out: dict[str, dict[str, float]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 8 or not parts[1] or not re.fullmatch(r"[A-Z0-9.\-]+", parts[1]):
            continue
        try:
            out[parts[1]] = {"n_folds": float(parts[2]), "accuracy_mean": float(parts[3]), "auc_mean": float(parts[6])}
        except ValueError:
            continue
    return out


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def _fmt(value: Any, nd: int = 4, signed: bool = False) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(number):
        return "—"
    return f"{number:+.{nd}f}" if signed else f"{number:.{nd}f}"


def _fmt_date(value: Any) -> str:
    try:
        ts = pd.Timestamp(value)
    except Exception:
        return "—"
    return "—" if pd.isna(ts) else str(ts.date())


def _fmt_p(value: Any) -> str:
    try:
        p = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(p):
        return "—"
    return f"{p:.3g}"


def _fmt_list(features: list[str], limit: int = 40) -> str:
    if not features:
        return "_none_"
    shown = features[:limit]
    text = ", ".join(f"`{f}`" for f in shown)
    if len(features) > limit:
        text += f", … (+{len(features) - limit})"
    return text


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def render_report(
    *,
    elapsed_s: float,
    args: argparse.Namespace,
    max_folds: int | None,
    embargo: int,
    ticker_info: list[dict[str, Any]],
    folds_all: pd.DataFrame,
    freq_all: pd.DataFrame,
    summaries: dict[str, list[dict[str, Any]]],
    verdicts: dict[str, tuple[str, list[tuple[str, bool, str]]]],
    idea_checks: dict[str, list[tuple[str, bool, str]]],
    reductions: dict[str, float],
    consistency: dict[str, dict[str, float]],
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Stability-path feature selection A/B - walk-forward experiment (idea #4, no production wiring)")
    lines.append("")
    lines.append(
        "> **Experiment only.** Three RF fits per fold (baseline all-features, stable-set, "
        "unstable-dropped) are compared on identical canonical walk-forward folds "
        "(train=500, test=63, step=63, embargo=5, 15 bps/side). Nothing here changes production code; "
        "an `adopt-candidate` verdict only means the pre-registered gate below was passed."
    )
    lines.append("")

    # ---- Pre-registration ----
    lines.append("## Pre-registration (fixed before looking at results)")
    lines.append("")
    lines.append(
        f"- Per-fold selector: top-K = {args.top_k or 'half the contract'} features by "
        f"`{' '.join([args.importance])}` importance"
        + (f" on the test fold, n_repeats={args.n_repeats}" if args.importance == "permutation" else " (free from the fold RF)")
        + "."
    )
    lines.append(
        f"- Causal selection: fold k uses ONLY rankings of folds < k; folds with < {args.min_history} "
        "past folds fall back to all features; an empty stable set also falls back to all features."
    )
    lines.append(
        f"- Stable-set arm: keep features selected in >= {args.stable_threshold:.0%} of past folds. "
        f"Unstable-dropped arm: drop features selected in < {args.unstable_threshold:.0%} of past folds."
    )
    lines.append(
        f"- **adopt-candidate** (I18-style): pooled mean dAUC >= +{ADOPT_MIN_DELTA_AUC:.3f} AND pooled mean "
        f"dacc >= 0 AND ticker-mean-of-means dAUC >= +{ADOPT_MIN_DELTA_AUC:.3f} AND dAUC > 0 in >= "
        f"{ADOPT_MIN_POSITIVE_TICKERS} tickers AND worst pooled-fold dAUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}; "
        f"`not-testable` = < {MIN_PAIRED_FOLDS} paired AUC folds."
    )
    lines.append(
        f"- Secondary re-read (idea #4's own bar, not the verdict): mean dAUC >= +{IDEA_MIN_DELTA_AUC:.3f}, "
        f"worst fold >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}, feature count -{IDEA_MIN_FEATURE_REDUCTION:.0%} or more, "
        "net/fold >= baseline."
    )
    lines.append("")

    # ---- Headline ----
    lines.append("## Headline verdicts (treatment vs baseline, same folds)")
    lines.append("")
    lines.append(
        "| arm | verdict | active folds | AUC pairs | base AUC | treat AUC | dAUC mean±std | "
        "worst dAUC | dacc | dnet/fold | tickers dAUC>0 | mean features | reduction |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in TREATMENT_ARMS:
        verdict, _ = verdicts[arm]
        pooled = next((r for r in summaries.get(arm, []) if r.get("scope") == "pooled_folds"), {})
        ticker_rows = [r for r in summaries.get(arm, []) if r.get("scope") == "ticker"]
        pos = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
        lines.append(
            f"| `{arm}` ({ARM_LABELS[arm]}) | **{verdict}** | {pooled.get('n_folds', 0)} "
            f"| {pooled.get('delta_auc_n', 0)} | {_fmt(pooled.get('base_auc_mean'))} "
            f"| {_fmt(pooled.get('treat_auc_mean'))} "
            f"| {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} "
            f"| {_fmt(pooled.get('delta_auc_min'), signed=True)} "
            f"| {_fmt(pooled.get('delta_accuracy_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_net_mean'), signed=True)} | {pos}/{len(ticker_rows)} "
            f"| {_fmt(36 * (1 - reductions[arm]), 1)} | {_fmt(reductions[arm] * 100, 1)}% |"
        )
    lines.append("")
    for arm in TREATMENT_ARMS:
        verdict, checks = verdicts[arm]
        failed = "; ".join(f"{name} [{detail}]" for name, ok, detail in checks if not ok)
        lines.append(
            f"- **`{arm}`**: {verdict}"
            + (f" - failed: {failed}." if failed else " - all adopt-candidate criteria met.")
        )
    lines.append("")
    lines.append("Secondary re-read against idea #4's own expected bar:")
    lines.append("")
    for arm in TREATMENT_ARMS:
        checks = idea_checks.get(arm, [])
        passed = sum(1 for _, ok, _ in checks if ok)
        detail = "; ".join(f"{name} [{'pass' if ok else 'fail'}: {d}]" for name, ok, d in checks)
        lines.append(f"- `{arm}`: {passed}/{len(checks)} idea-bar checks pass - {detail}.")
    lines.append("")

    # ---- Methodology ----
    lines.append("## Methodology")
    lines.append("")
    if ticker_info:
        lines.append(
            "- Rows per ticker after warmup drop: "
            + ", ".join(f"`{t['ticker']}` {t['n_rows']} ({t['n_folds']} folds run)" for t in ticker_info)
            + f"; {ticker_info[0]['n_features']} features in the contract."
        )
    lines.append(
        f"- Data: `data/interim/features_<TICKER>_ml_ready.csv` (read-only). Train={args.train_size}, "
        f"test={args.test_size}, step={args.step_size}, embargo={embargo} (= target horizon {TARGET_HORIZON}; "
        f"`enforce_embargo` imported from the canonical script), cost={args.cost_per_side * 10000:.0f} bps/side, "
        f"folds/ticker={max_folds if max_folds is not None else 'all that fit'}."
    )
    lines.append(
        "- Fold geometry mirrors `walk_forward_framework.walk_forward_validate` exactly (train "
        "`[start, start+train)`, test `[start+train+embargo, +test)`, `start += step`); the baseline arm "
        "reproduces the canonical model. Prepared rows: timestamp sorted/indexed, NaN in the 36-column "
        "contract / `target` / `close` dropped (same as `_prepare_frame`)."
    )
    lines.append(
        f"- RF per fold/arm: `RandomForestClassifier(n_estimators={args.n_estimators}, "
        f"random_state={args.seed}, n_jobs=-1, class_weight='balanced')`; the only difference between arms "
        "is the feature subset. Same folds and rows for every arm."
    )
    lines.append(
        "- Metrics per fold: AUC, accuracy, canonical strategy net return (`strategy_return_net` imported "
        "from the canonical script; long if previous prediction=1 else cash, 15 bps per position change), "
        "cost, position changes. Deltas are paired (treatment - baseline) on the same fold and computed "
        "only on folds where the arm is active (selection applied, i.e. not a fallback). AUC is dropped "
        "pairwise on single-class test folds."
    )
    lines.append(
        "- **Causality**: the selection frequency used at fold k is computed from the rankings of folds "
        "0..k-1 only; fold k's own ranking is appended after its arms are evaluated. No feature set ever "
        "sees its own fold's importance, let alone its test labels."
    )
    lines.append(
        "- Importance choice: impurity importance is the default because it is free from the already-fitted "
        "fold RF and keeps the run at 7 tickers x folds x 36 features tractable; it is computed on train data "
        "only. Permutation ROC-AUC importance on the test fold (`--importance permutation --n-repeats 1`) is "
        "available and arguably more honest about generalization, at the price of being noisier per fold and "
        "one extra scoring pass per feature."
    )
    lines.append("")

    # ---- Feature stability per ticker ----
    lines.append("## Feature stability per ticker (full-run view)")
    lines.append("")
    lines.append(
        f"Selection frequency = fraction of the ticker's folds where the feature ranked in the top-K of the "
        f"fold RF. **Stable** = >= {args.stable_threshold:.0%}, **unstable** = < {args.unstable_threshold:.0%} "
        "(these are the thresholds the causal arms use on past folds)."
    )
    lines.append("")
    lines.append("| ticker | folds | top-K | stable (>=60%) | unstable (<20%) | in between | stable list | unstable list |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for info in ticker_info:
        sub = freq_all[freq_all["ticker"] == info["ticker"]]
        if sub.empty:
            continue
        stable = sub.loc[sub["selection_freq"] >= args.stable_threshold, "feature"].tolist()
        unstable = sub.loc[sub["selection_freq"] < args.unstable_threshold, "feature"].tolist()
        middle = [f for f in sub["feature"] if f not in stable and f not in unstable]
        lines.append(
            f"| {info['ticker']} | {info['n_folds']} | {info['top_k']} | {len(stable)} | {len(unstable)} "
            f"| {len(middle)} | {_fmt_list(stable, 20)} | {_fmt_list(unstable, 20)} |"
        )
    lines.append("")
    lines.append(
        "Fallbacks per ticker (causal arms): "
        + "; ".join(
            f"`{t['ticker']}` stable {t['fallback_stable']}/{t['n_folds']} folds (empty stable set {t['empty_stable']}), "
            f"unstable-dropped {t['fallback_unstable']}/{t['n_folds']}"
            for t in ticker_info
        )
        + "."
    )
    lines.append("")

    # ---- Cross-ticker stability ranking ----
    lines.append("## Cross-ticker stability ranking")
    lines.append("")
    if not freq_all.empty:
        pivot = freq_all.pivot(index="feature", columns="ticker", values="selection_freq")
        mean_freq = pivot.mean(axis=1).sort_values(ascending=False)
        noise_present = [f for f in AUDIT_NOISE_FEATURES if f in mean_freq.index]
        lines.append("### Most stable features (mean selection frequency across tickers)")
        lines.append("")
        lines.append("| rank | feature | mean freq | min ticker | max ticker | in feature_value_audit noise list |")
        lines.append("|---|---|---|---|---|---|")
        for rank, (feature, value) in enumerate(mean_freq.head(15).items(), start=1):
            lines.append(
                f"| {rank} | `{feature}` | {_fmt(value, 3)} | {_fmt(pivot.loc[feature].min(), 3)} "
                f"| {_fmt(pivot.loc[feature].max(), 3)} | {'yes' if feature in noise_present else 'no'} |"
            )
        lines.append("")
        lines.append("### Least stable features")
        lines.append("")
        lines.append("| rank | feature | mean freq | min ticker | max ticker | in feature_value_audit noise list |")
        lines.append("|---|---|---|---|---|---|")
        n_total = len(mean_freq)
        for rank, (feature, value) in enumerate(mean_freq.tail(15)[::-1].items(), start=1):
            lines.append(
                f"| {n_total - rank + 1} | `{feature}` | {_fmt(value, 3)} | {_fmt(pivot.loc[feature].min(), 3)} "
                f"| {_fmt(pivot.loc[feature].max(), 3)} | {'yes' if feature in noise_present else 'no'} |"
            )
        lines.append("")

        # ---- Overlap with the audit noise list ----
        lines.append("## Overlap with `feature_value_audit.md` noise list")
        lines.append("")
        lines.append(
            "Noise list from the audit (negative mean permutation importance on its time-split test): "
            + ", ".join(f"`{f}`" for f in AUDIT_NOISE_FEATURES)
            + ". Features not present in the 36-column contract are ignored."
        )
        lines.append("")
        lines.append("| ticker | noise features in contract | of those unstable (<20%) | of those stable (>=60%) | mean freq noise | mean freq non-noise |")
        lines.append("|---|---|---|---|---|---|")
        for ticker in pivot.columns:
            col = pivot[ticker]
            noise = [f for f in noise_present if f in col.index]
            unstable = [f for f in noise if col[f] < args.unstable_threshold]
            stable = [f for f in noise if col[f] >= args.stable_threshold]
            non_noise = [f for f in col.index if f not in noise]
            lines.append(
                f"| {ticker} | {len(noise)} | {len(unstable)}: {_fmt_list(unstable, 12)} | {len(stable)}: {_fmt_list(stable, 12)} "
                f"| {_fmt(col[noise].mean() if noise else float('nan'), 3)} | {_fmt(col[non_noise].mean(), 3)} |"
            )
        lines.append("")
    else:
        lines.append("_No folds._")
        lines.append("")

    # ---- Per-ticker paired deltas ----
    lines.append("## Per-ticker paired deltas (active folds only)")
    lines.append("")
    for arm in TREATMENT_ARMS:
        summary = summaries.get(arm)
        if not summary:
            continue
        lines.append(f"### `{arm}` - verdict: **{verdicts.get(arm, ('-', []))[0]}**")
        lines.append("")
        lines.append(
            "| ticker | active folds | AUC pairs | base AUC | treat AUC | dAUC mean±std | worst dAUC | "
            "p (normal approx) | base acc | dacc | dnet/fold mean±std | worst dnet | dpos.changes |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in summary:
            label = r["ticker"] if r.get("scope") == "ticker" else "**POOLED (folds)**"
            lines.append(
                f"| {label} | {r.get('n_folds', 0)} | {r.get('delta_auc_n', 0)} "
                f"| {_fmt(r.get('base_auc_mean'))} | {_fmt(r.get('treat_auc_mean'))} "
                f"| {_fmt(r.get('delta_auc_mean'), signed=True)}±{_fmt(r.get('delta_auc_std'))} "
                f"| {_fmt(r.get('delta_auc_min'), signed=True)} | {_fmt_p(r.get('delta_auc_p'))} "
                f"| {_fmt(r.get('base_accuracy_mean'))} | {_fmt(r.get('delta_accuracy_mean'), signed=True)} "
                f"| {_fmt(r.get('delta_net_mean'), signed=True)}±{_fmt(r.get('delta_net_std'))} "
                f"| {_fmt(r.get('delta_net_min'), signed=True)} "
                f"| {_fmt(r.get('delta_changes_mean'), signed=True)} |"
            )
        lines.append("")

    # ---- Feature-count trajectory ----
    lines.append("## Feature-count trajectory (active folds)")
    lines.append("")
    lines.append("| arm | active folds | mean features kept | mean reduction vs 36 | min kept | max kept |")
    lines.append("|---|---|---|---|---|---|")
    for arm in TREATMENT_ARMS:
        sub = folds_all[folds_all[f"{arm}_active"]] if not folds_all.empty else pd.DataFrame()
        col = "n_stable" if arm == ARM_STABLE else "n_unstable"
        if sub.empty:
            lines.append(f"| `{arm}` | 0 | — | — | — | — |")
            continue
        kept = sub[col].astype(float)
        lines.append(
            f"| `{arm}` | {len(sub)} | {_fmt(kept.mean(), 1)} | {_fmt((1 - kept.mean() / 36) * 100, 1)}% "
            f"| {int(kept.min())} | {int(kept.max())} |"
        )
    lines.append("")

    # ---- Baseline consistency ----
    lines.append("## Baseline consistency with `reports/walk_forward_canonical.md`")
    lines.append("")
    if consistency:
        lines.append("| ticker | folds (here / report) | accuracy mean (here / report / |diff|) | AUC mean (here / report / |diff|) |")
        lines.append("|---|---|---|---|")
        for ticker, c in consistency.items():
            lines.append(
                f"| {ticker} | {int(c['n_folds_here'])} / {int(c['n_folds_report'])} "
                f"| {_fmt(c['accuracy_here'])} / {_fmt(c['accuracy_report'])} / {_fmt(abs(c['accuracy_here'] - c['accuracy_report']))} "
                f"| {_fmt(c['auc_here'])} / {_fmt(c['auc_report'])} / {_fmt(abs(c['auc_here'] - c['auc_report']))} |"
            )
        lines.append("")
        lines.append(
            "Small differences are expected only from report rounding (4 decimals); a large difference "
            "would mean the folds/rows here differ from the canonical run."
        )
    else:
        lines.append("_Full-fold run not requested (or canonical report not parseable): consistency check skipped._")
    lines.append("")

    # ---- Honest reading ----
    lines.append("## Honest reading")
    lines.append("")
    for arm in TREATMENT_ARMS:
        if arm not in verdicts:
            continue
        verdict, _ = verdicts[arm]
        pooled = next((r for r in summaries.get(arm, []) if r.get("scope") == "pooled_folds"), {})
        lines.append(
            f"- `{arm}` vs baseline: **{verdict}**. dAUC {_fmt(pooled.get('delta_auc_mean'), signed=True)} "
            f"(worst fold {_fmt(pooled.get('delta_auc_min'), signed=True)}, p~{_fmt_p(pooled.get('delta_auc_p'))}), "
            f"dacc {_fmt(pooled.get('delta_accuracy_mean'), signed=True)}, dnet/fold "
            f"{_fmt(pooled.get('delta_net_mean'), signed=True)}, mean features kept "
            f"{_fmt(36 * (1 - reductions[arm]), 1)}."
        )
    lines.append(
        "- Selection frequencies are correlated across folds (overlapping train windows), so the "
        "independence that classical stability selection assumes is optimistic here; the causal "
        "past-folds-only rule is what keeps the A/B honest, not the theory."
    )
    lines.append(
        "- Early folds carry little history (min-history fallback), and a small stable set can destabilise the "
        "RF: the per-ticker table shows where the arm actually changed the model."
    )
    lines.append(
        "- A weak AUC signal (canonical AUC is ~0.55-0.60) means any single-arm dAUC below ~0.005 is "
        "indistinguishable from RF bootstrap noise; the gate was fixed in advance for exactly this reason."
    )
    lines.append("")

    # ---- Execution notes ----
    if notes:
        lines.append("## Execution notes")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
    lines.append(f"Wall time: {elapsed_s:.1f} s. n_estimators={args.n_estimators}, seed={args.seed}, max_folds={max_folds}.")
    lines.append("")

    # ---- Appendix A: full frequency matrix ----
    lines.append("## Appendix A - selection frequency per feature and ticker (full run)")
    lines.append("")
    if not freq_all.empty:
        pivot = freq_all.pivot(index="feature", columns="ticker", values="selection_freq")
        pivot = pivot.loc[freq_all["feature"].drop_duplicates().tolist()]
        pivot["mean"] = pivot.mean(axis=1)
        pivot = pivot.sort_values("mean", ascending=False)
        tickers = [c for c in pivot.columns if c != "mean"]
        lines.append("| feature | " + " | ".join(tickers) + " | mean | in audit noise list |")
        lines.append("|---|" + "---|" * (len(tickers) + 2))
        for feature, r in pivot.iterrows():
            cells = " | ".join(_fmt(r[t], 3) for t in tickers)
            lines.append(
                f"| `{feature}` | {cells} | {_fmt(r['mean'], 3)} | {'yes' if feature in AUDIT_NOISE_FEATURES else 'no'} |"
            )
        lines.append("")
    else:
        lines.append("_No folds._")
        lines.append("")

    # ---- Appendix B: fold-level deltas ----
    lines.append("## Appendix B - fold-level paired deltas")
    lines.append("")
    if not folds_all.empty:
        lines.append(
            "| ticker | fold | history | n stable | n unstable | stable dAUC | unstable dAUC | stable dacc | unstable dacc | stable dnet | unstable dnet |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for _, r in folds_all.iterrows():
            d_stable_auc = r[f"{ARM_STABLE}_auc"] - r[f"{ARM_BASELINE}_auc"]
            d_unstable_auc = r[f"{ARM_UNSTABLE}_auc"] - r[f"{ARM_BASELINE}_auc"]
            lines.append(
                f"| {r['ticker']} | {int(r['period'])} | {int(r['history_folds'])} | {int(r['n_stable'])} "
                f"| {int(r['n_unstable'])} | {_fmt(d_stable_auc, signed=True)} | {_fmt(d_unstable_auc, signed=True)} "
                f"| {_fmt(r[f'{ARM_STABLE}_accuracy'] - r[f'{ARM_BASELINE}_accuracy'], signed=True)} "
                f"| {_fmt(r[f'{ARM_UNSTABLE}_accuracy'] - r[f'{ARM_BASELINE}_accuracy'], signed=True)} "
                f"| {_fmt(r[f'{ARM_STABLE}_net'] - r[f'{ARM_BASELINE}_net'], signed=True)} "
                f"| {_fmt(r[f'{ARM_UNSTABLE}_net'] - r[f'{ARM_BASELINE}_net'], signed=True)} |"
            )
        lines.append("")
    else:
        lines.append("_No folds._")
        lines.append("")

    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/stability_selection_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stability_selection_ab",
        description="Stability-path feature selection A/B on canonical WF folds (idea #4). Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to evaluate (default: all interim).")
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--embargo", type=int, default=DEFAULT_EMBARGO)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--train-size", type=int, default=DEFAULT_TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=DEFAULT_TEST_SIZE)
    parser.add_argument("--step-size", type=int, default=DEFAULT_STEP_SIZE)
    parser.add_argument(
        "--max-folds",
        type=int,
        default=DEFAULT_MAX_FOLDS,
        help=f"Folds per ticker (default {DEFAULT_MAX_FOLDS}; 0 = all that fit).",
    )
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--top-k", type=int, default=0, help="Features selected per fold ranking (default 0 = half the contract).")
    parser.add_argument("--stable-threshold", type=float, default=DEFAULT_STABLE_THRESHOLD)
    parser.add_argument("--unstable-threshold", type=float, default=DEFAULT_UNSTABLE_THRESHOLD)
    parser.add_argument("--min-history", type=int, default=DEFAULT_MIN_HISTORY)
    parser.add_argument("--importance", choices=["impurity", "permutation"], default=DEFAULT_IMPORTANCE)
    parser.add_argument("--n-repeats", type=int, default=DEFAULT_N_REPEATS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    started = time.time()
    embargo = enforce_embargo(args.embargo, TARGET_HORIZON)
    max_folds: int | None = int(args.max_folds) if args.max_folds and int(args.max_folds) > 0 else None
    if not (0 < args.stable_threshold <= 1) or not (0 <= args.unstable_threshold < args.stable_threshold):
        raise SystemExit("need 0 <= unstable_threshold < stable_threshold <= 1")
    if args.min_history < 1:
        raise SystemExit("--min-history must be >= 1")
    notes: list[str] = []

    files = {
        p.stem.removeprefix("features_").removesuffix("_ml_ready"): p
        for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))
    }
    if args.tickers:
        wanted = [t.upper() for t in args.tickers]
        missing = [t for t in wanted if t not in files]
        if missing:
            notes.append(f"Tickers without interim data (skipped): {', '.join(missing)}.")
        files = {t: files[t] for t in wanted if t in files}

    if not files:
        report = (
            "# Stability-path feature selection A/B (idea #4)\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing was fabricated).\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data in {args.interim_dir}; report written to {args.output}")
        return 0

    fold_parts: list[pd.DataFrame] = []
    freq_parts: list[pd.DataFrame] = []
    ticker_info: list[dict[str, Any]] = []
    for ticker in sorted(files):
        raw = pd.read_csv(files[ticker], parse_dates=["timestamp"])
        feature_cols = available_feature_cols(raw)
        if not feature_cols:
            notes.append(f"{ticker}: skipped (no known feature columns).")
            continue
        for col in ("timestamp", "close", "target"):
            if col not in raw.columns:
                raise SystemExit(f"{files[ticker]}: missing required column {col!r}")
        frame = prepare_frame(raw, feature_cols)
        folds, freq, info = run_ticker(
            frame,
            feature_cols,
            ticker=ticker,
            args=args,
            embargo=embargo,
            max_folds=max_folds,
        )
        if folds.empty:
            notes.append(f"{ticker}: 0 folds (not enough rows for train={args.train_size} + embargo={embargo} + test={args.test_size}).")
            continue
        fold_parts.append(folds)
        freq_parts.append(freq)
        ticker_info.append(info)
        notes.append(f"{ticker}: {info['n_folds']} folds, {info['n_features']} features, top-K={info['top_k']}, importance={info['importance_methods']}.")

    if not fold_parts:
        report = (
            "# Stability-path feature selection A/B (idea #4)\n\n"
            "**NO FOLDS**: interim files present but no fold fitted.\n\n"
            + "\n".join(f"- {n}" for n in notes)
            + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no folds; report written to {args.output}")
        return 0

    folds_all = pd.concat(fold_parts, ignore_index=True)
    freq_all = pd.concat(freq_parts, ignore_index=True)

    summaries: dict[str, list[dict[str, Any]]] = {}
    verdicts: dict[str, tuple[str, list[tuple[str, bool, str]]]] = {}
    idea_checks: dict[str, list[tuple[str, bool, str]]] = {}
    reductions: dict[str, float] = {}
    for arm in TREATMENT_ARMS:
        deltas = paired_frame(folds_all, arm)
        summaries[arm] = summarize_deltas(deltas)
        verdicts[arm] = gate_checks(summaries[arm])
        col = "n_stable" if arm == ARM_STABLE else "n_unstable"
        active = folds_all[folds_all[f"{arm}_active"]]
        reduction = 1 - float(active[col].mean()) / 36.0 if not active.empty else float("nan")
        reductions[arm] = reduction
        idea_checks[arm] = idea_bar(summaries[arm], reduction)

    consistency: dict[str, dict[str, float]] = {}
    published = parse_canonical_summary(CANONICAL_REPORT)
    if max_folds is not None:
        notes.append("Fold subset requested (--max-folds): baseline consistency check vs the canonical report skipped.")
    elif published:
        agg = folds_all.groupby("ticker", sort=True).agg(
            n_folds=("auc", "size"),
            accuracy_here=(f"{ARM_BASELINE}_accuracy", "mean"),
            auc_here=(f"{ARM_BASELINE}_auc", "mean"),
        )
        for ticker, row in agg.iterrows():
            if ticker in published:
                consistency[ticker] = {
                    "n_folds_here": float(row["n_folds"]),
                    "n_folds_report": published[ticker]["n_folds"],
                    "accuracy_here": float(row["accuracy_here"]),
                    "accuracy_report": published[ticker]["accuracy_mean"],
                    "auc_here": float(row["auc_here"]),
                    "auc_report": published[ticker]["auc_mean"],
                }
    else:
        notes.append(f"Canonical report not parseable at {CANONICAL_REPORT}; consistency check skipped.")

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        max_folds=max_folds,
        embargo=embargo,
        ticker_info=ticker_info,
        folds_all=folds_all,
        freq_all=freq_all,
        summaries=summaries,
        verdicts=verdicts,
        idea_checks=idea_checks,
        reductions=reductions,
        consistency=consistency,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"stability_selection_ab elapsed={elapsed:.1f}s embargo={embargo} cost_per_side={args.cost_per_side} max_folds={max_folds}")
    print(f"tickers={len(ticker_info)} folds={len(folds_all)}")
    for arm in TREATMENT_ARMS:
        verdict, checks = verdicts[arm]
        failed = "; ".join(f"{name} [{detail}]" for name, ok, detail in checks if not ok)
        pooled = next((r for r in summaries.get(arm, []) if r.get("scope") == "pooled_folds"), {})
        print(
            f"{arm}: verdict={verdict} dAUC={_fmt(pooled.get('delta_auc_mean'), signed=True)} "
            f"worst_dAUC={_fmt(pooled.get('delta_auc_min'), signed=True)} "
            f"dACC={_fmt(pooled.get('delta_accuracy_mean'), signed=True)} "
            f"dNet={_fmt(pooled.get('delta_net_mean'), signed=True)} "
            f"reduction={_fmt(reductions[arm] * 100, 1)}% auc_pairs={pooled.get('delta_auc_n', 0)}"
            + (f" failed=[{failed}]" if failed else "")
        )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
