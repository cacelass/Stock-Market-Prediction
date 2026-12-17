"""Paired-fold label-uniqueness sample-weight A/B (EXPERIMENT ONLY, idea #5).

Tests, on identical canonical walk-forward folds, whether correcting the
effective sample size of overlapping 5-day labels with López de Prado
sample weights changes the Random Forest's out-of-sample behaviour. This is
idea #5 in ``docs/research/ideas_profitability.md`` (``Delta AUC +0.003..
+0.01; lower fold variance; net/fold >= baseline``, kill rule: "class_weight
interaction; small effect").

Why the weights exist: the target is ``close[i+H]/close[i] - 1 > 2%`` with
``H = TARGET_HORIZON_DAYS = 5`` (``inversion/data/make_dataset.py``), so
consecutive rows share four fifths of their future window. In a training
block of 500 consecutive rows every interior row is covered by six labels
(span ``[i, i+H]``, AFML's ``t1 = t0 + horizon``), so the 500 rows carry
roughly 500/6 independent label windows, not 500. Uniform weights treat the
overlapping labels as independent evidence; the ``embargo=5`` purge in
``inversion/features/purged_cv.py`` / ``walk_forward_framework`` protects
train-vs-test leakage but says nothing about overlap *inside* train.

Sample weights (implemented from scratch here, no external dependency):

    c_t     = number of training labels whose price span covers row t
              (span of label i = rows [i, min(i+H, n-1)])
    u_i     = (1/|span_i|) * sum_{t in span_i} 1 / c_t        (average uniqueness)
    w_i     = u_i / mean(u)                                   (normalised to mean 1)
    ESS     = (sum_i w_i)**2 / sum_i w_i**2                   (Kish effective n)

Optional recency arm multiplies by ``0.5 ** ((n-1-i)/half_life)`` (default
half-life 250 rows = one trading year) before the mean-1 normalisation.

Arms (same folds, same features, same RF hyper-parameters, only the fit
weights / class_weight differ):

1. ``baseline``: ``class_weight="balanced"``, uniform weights - exactly the
   canonical model (``scripts/walk_forward_canonical.py``).
2. ``raw``: ``class_weight=None``, uniform weights - the 2x2 control that
   isolates ``class_weight`` from the uniqueness weights.
3. ``weights_only``: ``class_weight=None`` + uniqueness weights - the
   "if incompatible" fallback named in the task.
4. ``balanced_weights``: ``class_weight="balanced"`` + uniqueness weights.
5. ``weights_recency``: ``class_weight=None`` + uniqueness x recency decay.

class_weight x sample_weight interplay: sklearn does NOT reject the
combination. ``RandomForestClassifier`` first turns ``class_weight=
'balanced'`` into ``compute_sample_weight('balanced', y)`` (a per-class
multiplier from the class frequencies, computed from ``y`` alone) and then
multiplies it element-wise with the user ``sample_weight`` before drawing
bootstrap samples. In other words the two are multiplicative, not
incompatible: ``balanced_weights`` keeps the balanced class prior and
re-weights within it. ``weights_only`` vs ``raw`` is the clean weight
contrast; ``baseline`` vs ``raw`` is the clean class-weight contrast; and
``balanced_weights`` vs ``baseline`` is the canonical "add weights" arm.

Walk-forward: the canonical geometry (rolling train=500, test=63, step=63,
embargo=5 >= horizon, 15 bps/side) is reproduced in a local loop that
mirrors ``walk_forward_framework.walk_forward_validate`` exactly (the
framework cannot pass ``sample_weight``), with the canonical helpers
(``enforce_embargo``, ``strategy_return_net``, ``validate_no_lookahead``)
imported read-only. The baseline arm is checked against the published
per-ticker means of ``reports/walk_forward_canonical.md`` when that file
exists, so "same folds/rows" is verified, not assumed.

Metrics per fold: AUC, accuracy, Brier, strategy net return (canonical
long/cash definition, 15 bps per position change), position changes, cost.
Deltas are paired (treatment - baseline) on (ticker, period).

Verdict rule (I18-style adoption gate, pre-registered here and identical to
the one used in ``docs/research/stationary_ablation_ab.py``): a treatment arm
is ``adopt-candidate`` only if ALL of pooled-fold mean dAUC >= +0.005,
pooled mean daccuracy >= 0, ticker-mean-of-means dAUC >= +0.005, dAUC > 0
in >= 4 tickers, worst pooled-fold dAUC >= -0.02. Otherwise ``no-lift``;
``not-testable`` = < 3 paired AUC folds. Thresholds are stated so the raw
deltas can be re-read against any other gate.

This script writes only its markdown report
(``docs/research/uniqueness_weights_ab_report.md``). No production code is
touched, nothing is wired into training defaults.

Usage:
    uv run python docs/research/uniqueness_weights_ab.py
    uv run python docs/research/uniqueness_weights_ab.py --tickers AAPL MSFT --max-folds 8
    uv run python docs/research/uniqueness_weights_ab.py --arms baseline weights_only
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
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "uniqueness_weights_ab_report.md"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"

TARGET_HORIZON = 5  # TARGET_HORIZON_DAYS in inversion/data/make_dataset.py
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_STEP_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_HALF_LIFE = 250  # rows (~1 trading year) for the optional recency decay
DEFAULT_SEED = 42

ARM_BASELINE = "baseline"
ARM_RAW = "raw"
ARM_WEIGHTS_ONLY = "weights_only"
ARM_BALANCED_WEIGHTS = "balanced_weights"
ARM_WEIGHTS_RECENCY = "weights_recency"
ALL_ARMS = (ARM_BASELINE, ARM_RAW, ARM_WEIGHTS_ONLY, ARM_BALANCED_WEIGHTS, ARM_WEIGHTS_RECENCY)
TREATMENT_ARMS = (ARM_RAW, ARM_WEIGHTS_ONLY, ARM_BALANCED_WEIGHTS, ARM_WEIGHTS_RECENCY)

ARM_CONFIG = {
    ARM_BASELINE: {"class_weight": "balanced", "weights": "uniform"},
    ARM_RAW: {"class_weight": None, "weights": "uniform"},
    ARM_WEIGHTS_ONLY: {"class_weight": None, "weights": "uniqueness"},
    ARM_BALANCED_WEIGHTS: {"class_weight": "balanced", "weights": "uniqueness"},
    ARM_WEIGHTS_RECENCY: {"class_weight": None, "weights": "uniqueness_recency"},
}

ARM_LABELS = {
    ARM_BASELINE: "canonical: class_weight=balanced, uniform weights",
    ARM_RAW: "control: no class_weight, uniform weights",
    ARM_WEIGHTS_ONLY: "uniqueness weights, no class_weight",
    ARM_BALANCED_WEIGHTS: "uniqueness weights + class_weight=balanced",
    ARM_WEIGHTS_RECENCY: "uniqueness x recency decay (half-life 250), no class_weight",
}

# Factorial contrasts: label -> (treatment arm, reference arm).
CONTRASTS = {
    "weights under balanced (canonical add-weights arm)": (ARM_BALANCED_WEIGHTS, ARM_BASELINE),
    "weights without class_weight (clean weight effect)": (ARM_WEIGHTS_ONLY, ARM_RAW),
    "class_weight without weights (clean class-weight effect)": (ARM_BASELINE, ARM_RAW),
    "class_weight given uniqueness weights": (ARM_BALANCED_WEIGHTS, ARM_WEIGHTS_ONLY),
    "recency+weights vs canonical": (ARM_WEIGHTS_RECENCY, ARM_BASELINE),
}

METRICS = ["auc", "accuracy", "brier", "strategy_return_net", "position_changes", "cost"]

# I18-style adopt gate (see module docstring).
ADOPT_MIN_DELTA_AUC = 0.005
ADOPT_MIN_POSITIVE_TICKERS = 4
ADOPT_MAX_WORST_FOLD_DROP = 0.02
MIN_PAIRED_FOLDS = 3

FOLD_COLUMNS = [
    "ticker",
    "period",
    "train_start",
    "train_end",
    "test_start",
    "test_end",
    "n_train",
    "n_test",
    "pos_rate_train",
    "pos_rate_test",
    "mean_concurrency",
    "ess",
    "ess_ratio",
    "w_min",
    "w_max",
    "w_frac_near_one",
    *METRICS,
]


# ---------------------------------------------------------------------------
# Frame preparation (mirrors scripts/walk_forward_canonical._prepare_frame)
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


# ---------------------------------------------------------------------------
# Uniqueness / concurrency math (from scratch)
# ---------------------------------------------------------------------------


def label_concurrency(n_rows: int, horizon: int = TARGET_HORIZON, span_len: int | None = None) -> np.ndarray:
    """c_t = number of labels whose price span covers row t (training set only).

    Label at row i is ``close[i+horizon]/close[i] - 1 > threshold``, so its
    information span is the inclusive range ``[i, i+horizon]`` (``horizon+1``
    rows; AFML convention ``t1 = t0 + horizon``). Spans are clipped to the
    train block: rows after the block belong to the embargo/test region and
    are not part of the training evidence. ``span_len`` overrides the span
    length for the sensitivity check (``span_len=horizon`` reproduces the
    coarser "5-day window" reading).
    """
    if n_rows <= 0:
        return np.zeros(0)
    span = int(span_len) if span_len is not None else int(horizon) + 1
    span = max(1, min(span, n_rows))
    diff = np.zeros(n_rows + 1)
    starts = np.arange(n_rows)
    ends = np.minimum(starts + span, n_rows)
    np.add.at(diff, starts, 1.0)
    np.add.at(diff, ends, -1.0)
    return np.cumsum(diff)[:n_rows]


def average_uniqueness(
    n_rows: int, horizon: int = TARGET_HORIZON, span_len: int | None = None
) -> tuple[np.ndarray, np.ndarray]:
    """Return (concurrency, average uniqueness) for ``n_rows`` training labels.

    ``u_i = mean(1 / c_t for t in span_i)`` - a label whose window is shared
    with five others contributes one sixth of a label, not a whole one.
    """
    concurrency = label_concurrency(n_rows, horizon=horizon, span_len=span_len)
    inv = np.divide(1.0, concurrency, out=np.zeros_like(concurrency), where=concurrency > 0)
    cum = np.concatenate([[0.0], np.cumsum(inv)])
    idx = np.arange(n_rows)
    span = int(span_len) if span_len is not None else int(horizon) + 1
    span = max(1, min(span, n_rows))
    end = np.minimum(idx + span, n_rows)
    uniqueness = (cum[end] - cum[idx]) / (end - idx)
    return concurrency, uniqueness


def effective_sample_size(weights: np.ndarray) -> float:
    """Kish effective sample size: (sum w)^2 / sum w^2."""
    w = np.asarray(weights, dtype=float)
    denom = float(np.sum(w**2))
    return float(np.sum(w) ** 2 / denom) if denom > 0 else 0.0


def recency_decay(n_rows: int, half_life: int = DEFAULT_HALF_LIFE) -> np.ndarray:
    """Exponential decay by row age: newest row = 1, half-life in rows."""
    ages = (n_rows - 1) - np.arange(n_rows, dtype=float)
    return 0.5 ** (ages / float(max(half_life, 1)))


def build_weights(
    kind: str,
    n_rows: int,
    *,
    horizon: int = TARGET_HORIZON,
    half_life: int = DEFAULT_HALF_LIFE,
) -> tuple[np.ndarray | None, dict[str, float]]:
    """Weights for one arm/fold plus diagnostics (ESS, concurrency, shape).

    Returns ``(None, diag)`` for uniform arms (sklearn default) so the call
    is byte-identical to the canonical ``fit(X, y)``.
    """
    if kind == "uniform":
        return None, {
            "mean_concurrency": float("nan"),
            "ess": float(n_rows),
            "ess_ratio": 1.0,
            "w_min": 1.0,
            "w_max": 1.0,
            "w_frac_near_one": 1.0,
        }
    concurrency, uniqueness = average_uniqueness(n_rows, horizon=horizon)
    w = uniqueness.copy()
    if kind == "uniqueness_recency":
        w = w * recency_decay(n_rows, half_life=half_life)
    elif kind != "uniqueness":
        raise ValueError(f"unknown weight kind {kind!r}")
    w = w / float(np.mean(w))
    ess = effective_sample_size(w)
    return w, {
        "mean_concurrency": float(np.mean(concurrency)) if n_rows else float("nan"),
        "ess": ess,
        "ess_ratio": ess / n_rows if n_rows else float("nan"),
        "w_min": float(np.min(w)),
        "w_max": float(np.max(w)),
        "w_frac_near_one": float(np.mean(np.abs(w - 1.0) <= 0.10)),
    }


# ---------------------------------------------------------------------------
# Walk-forward runner (canonical geometry, sample-weight capable)
# ---------------------------------------------------------------------------


def fold_starts(n_rows: int, *, train_size: int, test_size: int, embargo: int, step: int, max_folds: int | None) -> list[int]:
    starts: list[int] = []
    start = 0
    while start + train_size + embargo + test_size <= n_rows:
        starts.append(start)
        start += step
    return starts[:max_folds] if max_folds is not None else starts


def run_arm(
    frame: pd.DataFrame,
    feature_cols: list[str],
    arm: str,
    *,
    ticker: str,
    train_size: int,
    test_size: int,
    embargo: int,
    step: int,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    half_life: int,
    max_folds: int | None,
) -> pd.DataFrame:
    """Fit one arm on every canonical fold of one ticker; return fold metrics."""
    cfg = ARM_CONFIG[arm]
    starts = fold_starts(len(frame), train_size=train_size, test_size=test_size, embargo=embargo, step=step, max_folds=max_folds)
    rows: list[dict[str, Any]] = []
    for period, start in enumerate(starts):
        train = frame.iloc[start : start + train_size]
        test_start = start + train_size + embargo
        test = frame.iloc[test_start : test_start + test_size]
        y_train = train["target"].to_numpy()
        y_test = test["target"].to_numpy()
        weights, diag = build_weights(cfg["weights"], len(train), horizon=TARGET_HORIZON, half_life=half_life)

        model = RandomForestClassifier(
            n_estimators=int(n_estimators),
            random_state=int(seed),
            n_jobs=-1,
            class_weight=cfg["class_weight"],
        )
        model.fit(train[feature_cols], y_train, sample_weight=weights)
        preds = np.asarray(model.predict(test[feature_cols]))
        proba = _positive_proba(model, test[feature_cols])
        auc = float(roc_auc_score(y_test, proba)) if len(np.unique(y_test)) > 1 else float("nan")
        positions = np.where(preds > 0, 1.0, 0.0)
        changes = int(np.sum(positions[1:] != positions[:-1])) if len(positions) > 1 else 0
        cost = changes * float(cost_per_side)
        net = strategy_return_net(preds, test["close"].to_numpy(), cost)
        rows.append(
            {
                "ticker": ticker,
                "period": period,
                "train_start": train.index[0],
                "train_end": train.index[-1],
                "test_start": test.index[0],
                "test_end": test.index[-1],
                "n_train": int(len(train)),
                "n_test": int(len(test)),
                "pos_rate_train": float(np.mean(y_train)),
                "pos_rate_test": float(np.mean(y_test)),
                "mean_concurrency": diag["mean_concurrency"],
                "ess": diag["ess"],
                "ess_ratio": diag["ess_ratio"],
                "w_min": diag["w_min"],
                "w_max": diag["w_max"],
                "w_frac_near_one": diag["w_frac_near_one"],
                "auc": auc,
                "accuracy": float(accuracy_score(y_test, preds)),
                "brier": float(np.mean((proba - y_test) ** 2)),
                "strategy_return_net": float(net),
                "position_changes": float(changes),
                "cost": float(cost),
            }
        )
    out = pd.DataFrame(rows, columns=FOLD_COLUMNS)
    if not out.empty:
        validate_no_lookahead(out, min_embargo=embargo, index=frame.index)
    return out


def _positive_proba(model: RandomForestClassifier, X: pd.DataFrame) -> np.ndarray:
    classes = list(getattr(model, "classes_", [0, 1]))
    proba = np.asarray(model.predict_proba(X))
    if len(classes) == 1:
        return np.full(len(X), 1.0 if classes[0] == 1 else 0.0)
    col = classes.index(1) if 1 in classes else proba.shape[1] - 1
    return proba[:, col]


# ---------------------------------------------------------------------------
# Paired statistics
# ---------------------------------------------------------------------------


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


def paired_deltas(treatment: pd.DataFrame, baseline: pd.DataFrame) -> pd.DataFrame:
    """Per-fold treatment - baseline on identical folds (merge on fold keys)."""
    keys = ["ticker", "period", "test_start", "test_end"]
    merged = baseline.merge(treatment, on=keys, suffixes=("_base", "_treat"), how="inner")
    out = merged[keys].copy()
    for m in METRICS:
        out[f"delta_{m}"] = pd.to_numeric(merged[f"{m}_treat"], errors="coerce") - pd.to_numeric(
            merged[f"{m}_base"], errors="coerce"
        )
        out[f"base_{m}"] = pd.to_numeric(merged[f"{m}_base"], errors="coerce")
        out[f"treat_{m}"] = pd.to_numeric(merged[f"{m}_treat"], errors="coerce")
    return out


def summarize_deltas(deltas: pd.DataFrame) -> list[dict[str, Any]]:
    """One row per ticker plus one pooled row; base/treat means on the same pairs."""
    rows: list[dict[str, Any]] = []
    if deltas.empty:
        return rows

    def fill(prefix: dict[str, Any], sub: pd.DataFrame) -> dict[str, Any]:
        row = dict(prefix)
        row["n_folds"] = int(len(sub))
        for m in METRICS:
            col = f"delta_{m}"
            if col not in sub:
                continue
            finite = np.isfinite(pd.to_numeric(sub[col], errors="coerce").to_numpy(dtype=float))
            s = _stats(sub.loc[finite, col])
            row[f"delta_{m}_mean"] = s["mean"]
            row[f"delta_{m}_std"] = s["std"]
            row[f"delta_{m}_min"] = s["min"]
            row[f"delta_{m}_n"] = s["n"]
            row[f"base_{m}_mean"] = _stats(sub.loc[finite, f"base_{m}"])["mean"]
            row[f"treat_{m}_mean"] = _stats(sub.loc[finite, f"treat_{m}"])["mean"]
            if s["n"] > 1 and np.isfinite(s["std"]) and s["std"] > 0:
                t = s["mean"] / (s["std"] / math.sqrt(s["n"]))
                # two-sided p under a normal approximation (no scipy dependency)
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
        pooled[f"delta_{m}_ticker_mean_of_means"] = (
            float(np.nanmean([r[key] for r in ticker_rows if key in r])) if ticker_rows else float("nan")
        )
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
            f"n_paired_auc={n_auc}, n_paired_rows={pooled.get('n_folds', 0)}",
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


# ---------------------------------------------------------------------------
# Baseline consistency check against the published canonical report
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


def _fmt(value: Any, signed: bool = False) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(number):
        return "—"
    return f"{number:+.4f}" if signed else f"{number:.4f}"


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


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def render_report(
    *,
    elapsed_s: float,
    args: argparse.Namespace,
    ticker_info: list[dict[str, Any]],
    summaries: dict[str, list[dict[str, Any]]],
    verdicts: dict[str, tuple[str, list[tuple[str, bool, str]]]],
    contrast_summaries: dict[str, list[dict[str, Any]]],
    contrast_verdicts: dict[str, tuple[str, list[tuple[str, bool, str]]]],
    paired_by_contrast: dict[str, pd.DataFrame],
    ess_table: pd.DataFrame,
    consistency: dict[str, dict[str, float]],
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Label-uniqueness sample weights A/B - walk-forward experiment (idea #5, no production wiring)")
    lines.append("")
    lines.append(
        "> **Experiment only.** Five RF fits differing only in `class_weight` / `sample_weight` are compared on "
        "identical canonical walk-forward folds (train=500, test=63, step=63, embargo=5, 15 bps/side). Nothing "
        "here changes production code; an `adopt-candidate` verdict only means the pre-registered gate below "
        "was passed."
    )
    lines.append("")

    # ---- Headline: treatment arms vs baseline ----
    lines.append("## Headline verdicts (treatment vs canonical baseline)")
    lines.append("")
    lines.append(
        "| arm | verdict | paired folds (AUC) | base AUC | treat AUC | dAUC mean±std | worst dAUC | dacc | dBrier | dnet/fold | dpos.changes | tickers dAUC>0 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in TREATMENT_ARMS:
        if arm not in verdicts:
            continue
        verdict, _ = verdicts[arm]
        pooled = next((r for r in summaries.get(arm, []) if r.get("scope") == "pooled_folds"), {})
        ticker_rows = [r for r in summaries.get(arm, []) if r.get("scope") == "ticker"]
        pos = sum(
            1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0
        )
        lines.append(
            f"| `{arm}` ({ARM_LABELS[arm]}) | **{verdict}** | {pooled.get('delta_auc_n', 0)} "
            f"| {_fmt(pooled.get('base_auc_mean'))} | {_fmt(pooled.get('treat_auc_mean'))} "
            f"| {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} "
            f"| {_fmt(pooled.get('delta_auc_min'), signed=True)} "
            f"| {_fmt(pooled.get('delta_accuracy_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_brier_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_position_changes_mean'), signed=True)} | {pos}/{len(ticker_rows)} |"
        )
    lines.append("")
    for arm in TREATMENT_ARMS:
        if arm not in verdicts:
            continue
        verdict, checks = verdicts[arm]
        failed = "; ".join(f"{name} [{detail}]" for name, ok, detail in checks if not ok)
        lines.append(
            f"- **`{arm}`**: {verdict}"
            + (f" - failed: {failed}." if failed else " - all adopt-candidate criteria met.")
        )
    lines.append("")
    lines.append(
        "Note on attribution: `weights_only` vs `baseline` changes *both* the weights and `class_weight`; "
        "the clean weight contrasts are in the factorial table below (`weights without class_weight` = "
        "`weights_only` vs `raw`, `weights under balanced` = `balanced_weights` vs `baseline`)."
    )
    lines.append("")

    # ---- Factorial contrasts ----
    lines.append("## Factorial contrasts (2x2 class_weight x sample_weight + recency)")
    lines.append("")
    lines.append(
        "| contrast | reference -> treatment | verdict | dAUC mean±std | worst dAUC | p (normal approx) | dacc | dBrier | dnet/fold |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for label, summary in contrast_summaries.items():
        if not summary:
            continue
        pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
        verdict = contrast_verdicts.get(label, ("not-testable", []))[0]
        ref, treat = CONTRASTS[label]
        lines.append(
            f"| {label} | `{ref}` -> `{treat}` | **{verdict}** "
            f"| {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} "
            f"| {_fmt(pooled.get('delta_auc_min'), signed=True)} | {_fmt_p(pooled.get('delta_auc_p'))} "
            f"| {_fmt(pooled.get('delta_accuracy_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_brier_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} |"
        )
    lines.append("")

    # ---- Methodology ----
    lines.append("## Methodology")
    lines.append("")
    if ticker_info:
        lines.append(
            "- Rows per ticker after warmup drop (date span): "
            + ", ".join(
                f"`{t['ticker']}` {t['n_rows']} ({_fmt_date(t['date_min'])} to {_fmt_date(t['date_max'])})"
                for t in ticker_info
            )
            + f"; {ticker_info[0]['n_features']} features."
        )
    lines.append(
        f"- Data: `data/interim/features_<TICKER>_ml_ready.csv` (read-only), all 7 tickers. "
        f"Train={args.train_size}, test={args.test_size}, step={args.step_size}, embargo={args.embargo} "
        f"(= target horizon {TARGET_HORIZON}; `enforce_embargo` imported from the canonical script), "
        f"cost={args.cost_per_side * 10000:.0f} bps/side, folds/arm/ticker="
        f"{'all that fit' if not args.max_folds else args.max_folds}. Elapsed wall time: {elapsed_s:.1f}s."
    )
    lines.append(
        "- Folds: a local loop that mirrors `walk_forward_framework.walk_forward_validate` exactly "
        "(train `[start, start+train)`, test `[start+train+embargo, +test)`, `start += step`), because the "
        "framework cannot pass `sample_weight`. `validate_no_lookahead(min_embargo=embargo, index=frame.index)` "
        "runs on every ticker/arm fold table. Prepared rows: timestamp sorted/indexed, NaN in the 36-column "
        "contract / `target` / `close` dropped - identical to `_prepare_frame`."
    )
    lines.append(
        "- RF per fold: `RandomForestClassifier(n_estimators="
        f"{args.n_estimators}, random_state={args.seed}, n_jobs=-1)`; `class_weight` and `sample_weight` "
        "per arm (table below). Same folds, same features, same rows for every arm."
    )
    lines.append(
        "- Metrics per fold: AUC, accuracy, Brier, strategy net return (long if previous prediction=1 else "
        "cash; canonical `strategy_return_net`, 15 bps per position change), position changes, cost. "
        "Deltas = treatment - reference on the same fold; AUC is dropped pairwise on single-class test folds."
    )
    lines.append(
        f"- **adopt-candidate** (I18-style, pre-registered in the docstring): pooled mean dAUC >= "
        f"+{ADOPT_MIN_DELTA_AUC:.3f} AND pooled mean dacc >= 0 AND ticker-mean-of-means dAUC >= "
        f"+{ADOPT_MIN_DELTA_AUC:.3f} AND dAUC > 0 in >= {ADOPT_MIN_POSITIVE_TICKERS} tickers AND worst "
        f"pooled-fold dAUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}. Otherwise `no-lift`; `not-testable` = "
        f"< {MIN_PAIRED_FOLDS} paired AUC folds."
    )
    lines.append("")
    lines.append("### Arms")
    lines.append("")
    lines.append("| arm | class_weight | sample_weight |")
    lines.append("|---|---|---|")
    for arm in ALL_ARMS:
        cfg = ARM_CONFIG[arm]
        lines.append(
            f"| `{arm}` | {cfg['class_weight'] if cfg['class_weight'] else 'None'} | {cfg['weights']} |"
        )
    lines.append("")
    lines.append(
        "Interplay: sklearn's RF converts `class_weight='balanced'` into `compute_sample_weight("
        "'balanced', y)` (from `y` alone) and multiplies it element-wise with the user `sample_weight`. "
        "The two are multiplicative, not mutually exclusive, so both the combined arm and the two clean "
        "contrasts are reported."
    )
    lines.append("")

    # ---- Sample-weight definition ----
    lines.append("## Sample-weight definition (implemented from scratch)")
    lines.append("")
    lines.append(
        "```\n"
        f"H        = {TARGET_HORIZON}  # TARGET_HORIZON_DAYS (target = close[i+H]/close[i]-1 > 2%)\n"
        "span_i   = [i, min(i+H, n-1)]        # inclusive price window of label i (H+1 rows, AFML t1=t0+H)\n"
        "c_t      = #{i : t in span_i}       # concurrency of training labels at row t\n"
        "u_i      = mean_{t in span_i}(1/c_t) # average uniqueness\n"
        "w_i      = u_i / mean(u)            # normalised to mean 1 (mean-1 makes ESS readable)\n"
        "ESS      = (sum w)^2 / sum w^2      # Kish effective sample size\n"
        "recency  = 0.5 ** ((n-1-i)/half_life)  # optional arm, half_life=250 rows\n"
        "```"
    )
    lines.append(
        "Spans are clipped to the training block: labels never borrow evidence from the embargo/test "
        "region. On a contiguous 500-row block the concurrency is constant (H+1) in the interior, so "
        "uniqueness is constant there and the mean-1 normalisation undoes it; only the H boundary labels "
        "differ. That is the honest a-priori expectation for ESS, measured below."
    )
    lines.append("")

    # ---- ESS ----
    lines.append("## Effective sample size (Kish) before/after")
    lines.append("")
    lines.append(
        "| ticker | folds | mean concurrency (span 6) | mean concurrency (span 5) | ESS uniform | "
        "ESS uniqueness | ESS ratio | ESS recency | ESS recency ratio | w min | w max | frac |w-1|<=0.1 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for _, r in ess_table.iterrows():
        lines.append(
            f"| {r['ticker']} | {int(r['folds'])} | {_fmt(r['mean_concurrency_span6'])} "
            f"| {_fmt(r['mean_concurrency_span5'])} | {_fmt(r['ess_uniform'])} "
            f"| {_fmt(r['ess_uniqueness'])} | {_fmt(r['ess_uniqueness_ratio'])} "
            f"| {_fmt(r['ess_recency'])} | {_fmt(r['ess_recency_ratio'])} "
            f"| {_fmt(r['w_min'])} | {_fmt(r['w_max'])} | {_fmt(r['w_frac_near_one'])} |"
        )
    lines.append("")
    lines.append(
        "`ESS ratio` = ESS / n_train (uniform weights have ratio 1 by definition). Span 6 = exact target "
        "span `[i, i+5]`; span 5 = the coarser '5-day window' reading (`[i, i+4]`), shown as a sensitivity check "
        "- the constant interior concurrency differs (6 vs 5) but the normalised weights, and therefore the ESS "
        "ratio, are almost identical."
    )
    lines.append("")

    # ---- Gate sub-checks ----
    lines.append("## Adoption-gate sub-checks (per treatment arm vs baseline)")
    lines.append("")
    for arm in TREATMENT_ARMS:
        if arm not in verdicts:
            continue
        verdict, checks = verdicts[arm]
        lines.append(f"### `{arm}` - **{verdict}**")
        lines.append("")
        lines.append("| check | passed | detail |")
        lines.append("|---|---|---|")
        for name, ok, detail in checks:
            lines.append(f"| {name} | {'yes' if ok else '**no**'} | {detail} |")
        lines.append("")

    # ---- Per-ticker paired deltas ----
    lines.append("## Per-ticker paired deltas")
    lines.append("")
    for arm in TREATMENT_ARMS:
        summary = summaries.get(arm)
        if not summary:
            continue
        lines.append(f"### `{arm}` - verdict: **{verdicts.get(arm, ('-', []))[0]}**")
        lines.append("")
        lines.append(
            "| ticker | folds | AUC pairs | base AUC | treat AUC | dAUC mean±std | worst dAUC | "
            "base acc | dacc | base Brier | dBrier | dnet/fold mean±std | worst dnet | dpos.changes |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in summary:
            label = r["ticker"] if r.get("scope") == "ticker" else "**POOLED (folds)**"
            lines.append(
                f"| {label} | {r.get('n_folds', 0)} | {r.get('delta_auc_n', 0)} "
                f"| {_fmt(r.get('base_auc_mean'))} | {_fmt(r.get('treat_auc_mean'))} "
                f"| {_fmt(r.get('delta_auc_mean'), signed=True)}±{_fmt(r.get('delta_auc_std'))} "
                f"| {_fmt(r.get('delta_auc_min'), signed=True)} "
                f"| {_fmt(r.get('base_accuracy_mean'))} | {_fmt(r.get('delta_accuracy_mean'), signed=True)} "
                f"| {_fmt(r.get('base_brier_mean'))} | {_fmt(r.get('delta_brier_mean'), signed=True)} "
                f"| {_fmt(r.get('delta_strategy_return_net_mean'), signed=True)}±{_fmt(r.get('delta_strategy_return_net_std'))} "
                f"| {_fmt(r.get('delta_strategy_return_net_min'), signed=True)} "
                f"| {_fmt(r.get('delta_position_changes_mean'), signed=True)} |"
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
        lines.append("_Canonical report not found/parseable, or only a fold subset was run; consistency check skipped._")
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
            f"dacc {_fmt(pooled.get('delta_accuracy_mean'), signed=True)}, dBrier "
            f"{_fmt(pooled.get('delta_brier_mean'), signed=True)}, dnet/fold "
            f"{_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)}."
        )
    if not ess_table.empty:
        u_ratio = float(ess_table["ess_uniqueness_ratio"].mean())
        r_ratio = float(ess_table["ess_recency_ratio"].mean())
        near = float(ess_table["w_frac_near_one"].mean())
        lines.append(
            f"- ESS: uniqueness weights keep {u_ratio:.1%} of the nominal sample size on average "
            f"(recency arm: {r_ratio:.1%}); {near:.1%} of the normalised uniqueness weights lie within "
            "±10% of 1. On contiguous training blocks the overlap is constant in the interior, so the "
            "correction mostly re-weights the few boundary labels - the effective-n problem this idea "
            "targets is real, but the standard average-uniqueness weights barely shrink ESS because the "
            "constant 1/H part cancels under the mean-1 normalisation."
        )
    n_folds_total = max(
        (next((r.get("n_folds", 0) for r in s if r.get("scope") == "pooled_folds"), 0) for s in summaries.values()),
        default=0,
    )
    lines.append(
        f"- Multiple arms, {n_folds_total} paired folds and a weak signal: any single-arm AUC gain below ~0.005 is "
        "indistinguishable from RF bootstrap noise (the gate was fixed in advance for exactly this reason). "
        "The class-weight contrast is reported so a weights effect is not confused with the balanced-prior "
        "effect."
    )
    lines.append("")

    # ---- Execution notes ----
    if notes:
        lines.append("## Execution notes")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")

    # ---- Appendix ----
    lines.append("## Fold-level paired deltas (appendix)")
    lines.append("")
    for label, deltas in paired_by_contrast.items():
        if deltas is None or deltas.empty:
            lines.append(f"### {label}\n\n_No paired folds._\n")
            continue
        lines.append(f"### {label}")
        lines.append("")
        lines.append("| ticker | period | test_start | base AUC | treat AUC | dAUC | dacc | dBrier | dnet | dpos.changes |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for _, r in deltas.sort_values(["ticker", "period"]).iterrows():
            lines.append(
                f"| {r['ticker']} | {int(r['period'])} | {_fmt_date(r['test_start'])} "
                f"| {_fmt(r.get('base_auc'))} | {_fmt(r.get('treat_auc'))} "
                f"| {_fmt(r.get('delta_auc'), signed=True)} | {_fmt(r.get('delta_accuracy'), signed=True)} "
                f"| {_fmt(r.get('delta_brier'), signed=True)} "
                f"| {_fmt(r.get('delta_strategy_return_net'), signed=True)} "
                f"| {_fmt(r.get('delta_position_changes'), signed=True)} |"
            )
        lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/uniqueness_weights_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="uniqueness_weights_ab",
        description="Paired walk-forward A/B of label-uniqueness sample weights (idea #5). Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to evaluate (default: all interim).")
    parser.add_argument("--arms", nargs="*", default=list(ALL_ARMS), choices=list(ALL_ARMS), help="Arms to fit.")
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--embargo", type=int, default=DEFAULT_EMBARGO)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--train-size", type=int, default=DEFAULT_TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=DEFAULT_TEST_SIZE)
    parser.add_argument("--step-size", type=int, default=DEFAULT_STEP_SIZE)
    parser.add_argument("--max-folds", type=int, default=0, help="Folds per ticker/arm (default 0 = all).")
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--half-life", type=int, default=DEFAULT_HALF_LIFE, help="Recency half-life in rows.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    started = time.time()
    embargo = enforce_embargo(args.embargo, TARGET_HORIZON)
    max_folds: int | None = int(args.max_folds) if args.max_folds and int(args.max_folds) > 0 else None
    arms = tuple(dict.fromkeys(args.arms))
    if ARM_BASELINE not in arms:
        arms = (ARM_BASELINE, *arms)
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

    folds_by_arm: dict[str, list[pd.DataFrame]] = {arm: [] for arm in arms}
    ticker_info: list[dict[str, Any]] = []

    for ticker in sorted(files):
        raw = pd.read_csv(files[ticker], parse_dates=["timestamp"])
        feature_cols = available_feature_cols(raw)
        if not feature_cols:
            raise SystemExit(f"{files[ticker]}: available_feature_cols() returned no columns")
        frame = prepare_frame(raw, feature_cols)
        starts = fold_starts(
            len(frame),
            train_size=args.train_size,
            test_size=args.test_size,
            embargo=embargo,
            step=args.step_size,
            max_folds=max_folds,
        )
        ticker_info.append(
            {
                "ticker": ticker,
                "n_rows": int(len(frame)),
                "date_min": frame.index.min(),
                "date_max": frame.index.max(),
                "n_folds": int(len(starts)),
                "n_features": len(feature_cols),
            }
        )
        for arm in arms:
            folds = run_arm(
                frame,
                feature_cols,
                arm,
                ticker=ticker,
                train_size=args.train_size,
                test_size=args.test_size,
                embargo=embargo,
                step=args.step_size,
                cost_per_side=args.cost_per_side,
                n_estimators=args.n_estimators,
                seed=args.seed,
                half_life=args.half_life,
                max_folds=max_folds,
            )
            folds_by_arm[arm].append(folds)
            notes.append(f"{ticker}/{arm}: {len(folds)} folds.")

    folds_all = {arm: (pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=FOLD_COLUMNS)) for arm, parts in folds_by_arm.items()}
    baseline = folds_all.get(ARM_BASELINE, pd.DataFrame(columns=FOLD_COLUMNS))

    # ---- Arm-vs-baseline summaries ----
    summaries: dict[str, list[dict[str, Any]]] = {}
    verdicts: dict[str, tuple[str, list[tuple[str, bool, str]]]] = {}
    for arm in arms:
        if arm == ARM_BASELINE:
            continue
        deltas = paired_deltas(folds_all[arm], baseline)
        summaries[arm] = summarize_deltas(deltas)
        verdicts[arm] = gate_checks(summaries[arm])

    # ---- Factorial contrasts ----
    contrast_summaries: dict[str, list[dict[str, Any]]] = {}
    contrast_verdicts: dict[str, tuple[str, list[tuple[str, bool, str]]]] = {}
    paired_by_contrast: dict[str, pd.DataFrame] = {}
    for label, (treat, ref) in CONTRASTS.items():
        if treat not in folds_all or ref not in folds_all:
            continue
        deltas = paired_deltas(folds_all[treat], folds_all[ref])
        paired_by_contrast[label] = deltas
        contrast_summaries[label] = summarize_deltas(deltas)
        contrast_verdicts[label] = gate_checks(contrast_summaries[label])

    # ---- ESS table (weights are fold-level, identical across arms) ----
    ess_rows: list[dict[str, Any]] = []
    if not baseline.empty:
        for ticker, sub in baseline.groupby("ticker", sort=True):
            train = sub[sub["n_train"] > 0]
            n = int(train["n_train"].iloc[0]) if len(train) else 0
            if n <= 0:
                continue
            c6 = label_concurrency(n, horizon=TARGET_HORIZON)
            c5 = label_concurrency(n, horizon=TARGET_HORIZON, span_len=TARGET_HORIZON)
            _, u = average_uniqueness(n, horizon=TARGET_HORIZON)
            w_u = u / u.mean()
            w_r = (u * recency_decay(n, args.half_life)) / np.mean(u * recency_decay(n, args.half_life))
            ess_rows.append(
                {
                    "ticker": ticker,
                    "folds": int(len(sub)),
                    "mean_concurrency_span6": float(np.mean(c6)),
                    "mean_concurrency_span5": float(np.mean(c5)),
                    "ess_uniform": float(n),
                    "ess_uniqueness": effective_sample_size(w_u),
                    "ess_uniqueness_ratio": effective_sample_size(w_u) / n,
                    "ess_recency": effective_sample_size(w_r),
                    "ess_recency_ratio": effective_sample_size(w_r) / n,
                    "w_min": float(np.min(w_u)),
                    "w_max": float(np.max(w_u)),
                    "w_frac_near_one": float(np.mean(np.abs(w_u - 1.0) <= 0.10)),
                }
            )
    ess_table = pd.DataFrame(ess_rows)
    if not ess_table.empty:
        ess_table.loc[len(ess_table)] = {
            "ticker": "POOLED",
            "folds": int(ess_table["folds"].sum()),
            "mean_concurrency_span6": float(ess_table["mean_concurrency_span6"].mean()),
            "mean_concurrency_span5": float(ess_table["mean_concurrency_span5"].mean()),
            "ess_uniform": float(ess_table["ess_uniform"].mean()),
            "ess_uniqueness": float(ess_table["ess_uniqueness"].mean()),
            "ess_uniqueness_ratio": float(ess_table["ess_uniqueness_ratio"].mean()),
            "ess_recency": float(ess_table["ess_recency"].mean()),
            "ess_recency_ratio": float(ess_table["ess_recency_ratio"].mean()),
            "w_min": float(ess_table["w_min"].min()),
            "w_max": float(ess_table["w_max"].max()),
            "w_frac_near_one": float(ess_table["w_frac_near_one"].mean()),
        }

    # ---- Consistency against the published canonical report ----
    consistency: dict[str, dict[str, float]] = {}
    published = parse_canonical_summary(CANONICAL_REPORT)
    if max_folds is not None:
        notes.append("Fold subset requested (--max-folds): baseline consistency check vs the canonical report skipped.")
    elif not baseline.empty and published:
        agg = baseline.groupby("ticker", sort=True).agg(
            n_folds=("auc", "size"),
            accuracy_here=("accuracy", "mean"),
            auc_here=("auc", "mean"),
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
    elif not published:
        notes.append(f"Canonical report not parseable at {CANONICAL_REPORT}; baseline consistency check skipped.")

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        ticker_info=ticker_info,
        summaries=summaries,
        verdicts=verdicts,
        contrast_summaries=contrast_summaries,
        contrast_verdicts=contrast_verdicts,
        paired_by_contrast=paired_by_contrast,
        ess_table=ess_table,
        consistency=consistency,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"uniqueness_weights_ab elapsed={elapsed:.1f}s embargo={embargo} cost_per_side={args.cost_per_side}")
    for arm in arms:
        if arm == ARM_BASELINE:
            continue
        verdict, checks = verdicts[arm]
        failed = "; ".join(f"{name} [{detail}]" for name, ok, detail in checks if not ok)
        pooled = next((r for r in summaries.get(arm, []) if r.get("scope") == "pooled_folds"), {})
        print(
            f"{arm}: verdict={verdict} dAUC={_fmt(pooled.get('delta_auc_mean'), signed=True)} "
            f"worst_dAUC={_fmt(pooled.get('delta_auc_min'), signed=True)} "
            f"dACC={_fmt(pooled.get('delta_accuracy_mean'), signed=True)} "
            f"dBrier={_fmt(pooled.get('delta_brier_mean'), signed=True)} "
            f"dNet={_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
            f"auc_pairs={pooled.get('delta_auc_n', 0)}" + (f" failed=[{failed}]" if failed else "")
        )
    if not ess_table.empty:
        pooled_ess = ess_table.iloc[-1]
        print(
            f"ESS uniqueness ratio={pooled_ess['ess_uniqueness_ratio']:.3f} "
            f"recency ratio={pooled_ess['ess_recency_ratio']:.3f} "
            f"mean concurrency span6={pooled_ess['mean_concurrency_span6']:.2f}"
        )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
