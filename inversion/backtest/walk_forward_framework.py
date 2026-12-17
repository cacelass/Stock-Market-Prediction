"""walk_forward_framework.py — Rigorous walk-forward validation (paper 2512.12924).

Implements information-set-disciplined walk-forward validation with:
  - rolling train/test windows
  - embargo between train and test (purge)
  - transaction costs on position changes
  - per-period metrics and aggregate
"""

from __future__ import annotations

from typing import Callable, Optional, Any
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score


def _positions_from_preds(preds: np.ndarray) -> np.ndarray:
    return np.where(preds > 0, 1, np.where(preds < 0, -1, 0))


def walk_forward_validate(
    df: pd.DataFrame,
    feature_cols: list[Any],
    target_col: str,
    model_factory: Callable[..., Any],
    train_size: int = 200,
    test_size: int = 40,
    step_size: int = 40,
    embargo: int = 5,
    cost_bps: float = 10.0,
) -> pd.DataFrame:
    """Run walk-forward validation; return per-period results."""
    results = []
    n = len(df)
    start = 0
    period = 0
    while start + train_size + embargo + test_size <= n:
        train_end = start + train_size
        test_start = train_end + embargo
        test_end = test_start + test_size
        train_df = df.iloc[start:train_end]
        test_df = df.iloc[test_start:test_end]

        model = model_factory()
        Xtr = train_df[feature_cols]
        ytr = train_df[target_col]
        model.fit(Xtr, ytr)

        Xte = test_df[feature_cols]
        yte = test_df[target_col]
        preds = model.predict(Xte)

        # transaction costs: changes in position
        positions = _positions_from_preds(np.asarray(preds))
        changes = np.sum(positions[1:] != positions[:-1]) if len(positions) > 1 else 0
        cost = changes * (cost_bps / 10000.0)

        try:
            acc = accuracy_score(yte, preds)
        except Exception:
            acc = float(np.mean(preds == yte))

        results.append({
            "period": period,
            "train_start": train_df.index[0],
            "train_end": train_df.index[-1],
            "test_start": test_df.index[0],
            "test_end": test_df.index[-1],
            "n_train": len(train_df),
            "n_test": len(test_df),
            "accuracy": float(acc),
            "position_changes": int(changes),
            "cost": float(cost),
        })
        period += 1
        start += step_size

    return pd.DataFrame(results)


def summarize(results: pd.DataFrame) -> dict[str, Any]:
    if results.empty:
        return {"n_periods": 0, "mean_accuracy": 0.0, "total_cost": 0.0}
    return {
        "n_periods": int(len(results)),
        "mean_accuracy": float(results["accuracy"].mean()),
        "total_cost": float(results["cost"].sum()),
        "mean_cost": float(results["cost"].mean()),
    }


def validate_no_lookahead(
    results: pd.DataFrame,
    *,
    min_embargo: int = 0,
    index: pd.Index | None = None,
) -> dict[str, Any]:
    """Valida que los splits walk-forward no tengan solapamiento/look-ahead.

    Inspirado en la advertencia de look-ahead/survivorship bias de
    Daniel et al. (0810.1922v1): una evaluación honesta exige que la
    información de test sea posterior al final de train (más un embargo).

    Comprueba por periodo:
    - train_end < test_start
    - si se pasa ``index`` (índice temporal ordenado del dataset), el gap de
      filas entre train_end y test_start es >= min_embargo
    - no hay solapamiento temporal entre train y test

    Devuelve un resumen; lanza ``ValueError`` ante cualquier violación.
    """
    if results.empty:
        return {"ok": True, "n_periods": 0, "violations": []}

    required = {"train_start", "train_end", "test_start", "test_end"}
    missing = required - set(results.columns)
    if missing:
        raise ValueError(f"faltan columnas para validar look-ahead: {sorted(missing)}")

    violations: list[dict[str, Any]] = []
    for _, row in results.iterrows():
        tr_s = pd.Timestamp(row["train_start"])
        tr_e = pd.Timestamp(row["train_end"])
        te_s = pd.Timestamp(row["test_start"])
        te_e = pd.Timestamp(row["test_end"])
        period = int(row["period"]) if "period" in row and pd.notna(row["period"]) else None

        if not (tr_s <= tr_e):
            violations.append({"period": period, "kind": "train_order", "detail": f"{tr_s} > {tr_e}"})
        if not (te_s <= te_e):
            violations.append({"period": period, "kind": "test_order", "detail": f"{te_s} > {te_e}"})
        if te_s <= tr_e:
            violations.append(
                {
                    "period": period,
                    "kind": "overlap",
                    "detail": f"test_start {te_s} <= train_end {tr_e}",
                }
            )

        if index is not None and min_embargo > 0:
            idx = pd.Index(index)
            try:
                pos_train_end = int(idx.get_loc(tr_e))
                pos_test_start = int(idx.get_loc(te_s))
            except KeyError as exc:
                violations.append({"period": period, "kind": "index_missing", "detail": str(exc)})
                continue
            gap = pos_test_start - pos_train_end - 1
            if gap < min_embargo:
                violations.append(
                    {
                        "period": period,
                        "kind": "embargo",
                        "detail": f"gap_rows={gap} < min_embargo={min_embargo}",
                    }
                )

    if violations:
        raise ValueError(f"look-ahead/leakage detectado en splits: {violations[:3]}")

    return {"ok": True, "n_periods": int(len(results)), "violations": []}


def evaluate_feature_adoption(
    baseline_scores: np.ndarray,
    candidate_scores: np.ndarray,
    *,
    min_mean_delta: float = 0.0,
    max_worst_fold_drop: float = 0.0,
    min_periods: int = 3,
    rationale: str | None = None,
) -> dict[str, Any]:
    """Gate for adopting a new feature, disciplined by paired OOS folds.

    Adapted from Huang & Fan (arXiv 2603.14288v2): the self-evolving LLM
    factor engine does not transfer to this project, but its anti-snooping
    discipline does — no feature enters train/walk-forward usage on
    in-sample importance alone. The candidate (with the feature) must beat
    the baseline (without it) out-of-sample on the *same* walk-forward
    folds, must not collapse on its worst fold, and must carry an explicit
    economic rationale.

    This is a gate only: the caller runs walk-forward validation (e.g.
    ``walk_forward_validate``) for baseline and candidate and passes the
    per-period scores here. It trains nothing and changes no training code.

    Paired comparison: ``baseline_scores[i]`` and ``candidate_scores[i]``
    must come from the same fold. Pairs where either score is non-finite
    (NaN/inf) are dropped before computing deltas; mismatched lengths raise
    ``ValueError``.

    Adoption requires all of:
    - ``n_periods`` (finite pairs) >= ``min_periods``
    - mean delta > 0 and >= ``min_mean_delta``
    - worst-fold delta >= ``-max_worst_fold_drop``
    - ``rationale`` is a non-empty string (missing rationale caps the
      verdict at reject, with the reason recorded)

    Returns a dict with ``verdict`` (``"adopt"``/``"reject"``), ``adopt``
    (bool), ``deltas``/``per_period_deltas``, ``mean_delta``,
    ``median_delta``, ``worst_fold_delta``, ``n_periods``,
    ``n_dropped_nonfinite``, the stripped ``rationale`` (or ``None``), and
    ``reasons`` (empty on adopt; every failed gate on reject).
    """
    if min_periods < 1:
        raise ValueError(f"min_periods must be >= 1, got {min_periods!r}")
    if max_worst_fold_drop < 0 or not np.isfinite(max_worst_fold_drop):
        raise ValueError(f"max_worst_fold_drop must be a finite number >= 0, got {max_worst_fold_drop!r}")
    if not np.isfinite(min_mean_delta):
        raise ValueError(f"min_mean_delta must be finite, got {min_mean_delta!r}")

    baseline = np.asarray(baseline_scores, dtype=float)
    candidate = np.asarray(candidate_scores, dtype=float)
    if baseline.ndim != 1 or candidate.ndim != 1:
        raise ValueError("baseline_scores and candidate_scores must be 1-D per-period scores")
    if len(baseline) != len(candidate):
        raise ValueError(f"baseline_scores and candidate_scores must have the same length (paired per-period scores), got {len(baseline)} != {len(candidate)}")

    finite = np.isfinite(baseline) & np.isfinite(candidate)
    deltas_arr = candidate[finite] - baseline[finite]
    n_periods = int(len(deltas_arr))
    n_dropped = int(len(baseline) - n_periods)
    deltas = [float(d) for d in deltas_arr]

    mean_delta = float(np.mean(deltas_arr)) if n_periods else None
    median_delta = float(np.median(deltas_arr)) if n_periods else None
    worst_fold_delta = float(np.min(deltas_arr)) if n_periods else None

    clean_rationale = rationale.strip() if isinstance(rationale, str) and rationale.strip() else None

    reasons: list[str] = []
    if n_periods < min_periods:
        reasons.append(f"insufficient paired periods: n_periods={n_periods} < min_periods={min_periods}")
    if n_periods:
        assert mean_delta is not None and worst_fold_delta is not None
        if mean_delta <= 0:
            reasons.append(f"no positive mean out-of-sample delta: mean_delta={mean_delta}")
        elif mean_delta < min_mean_delta:
            reasons.append(f"mean delta {mean_delta} below min_mean_delta={min_mean_delta}")
        if worst_fold_delta < -max_worst_fold_drop:
            reasons.append(f"worst fold delta {worst_fold_delta} drops more than max_worst_fold_drop={max_worst_fold_drop}")
    if clean_rationale is None:
        reasons.append("missing economic rationale: adoption requires a non-empty rationale")

    adopt = not reasons
    return {
        "verdict": "adopt" if adopt else "reject",
        "adopt": adopt,
        "deltas": deltas,
        "per_period_deltas": deltas,
        "mean_delta": mean_delta,
        "median_delta": median_delta,
        "worst_fold_delta": worst_fold_delta,
        "worst_delta": worst_fold_delta,
        "n_periods": n_periods,
        "n_dropped_nonfinite": n_dropped,
        "rationale": clean_rationale,
        "reasons": reasons,
    }


__all__ = [
    "walk_forward_validate",
    "summarize",
    "validate_no_lookahead",
    "evaluate_feature_adoption",
]
