"""walk_forward_framework.py — Rigorous walk-forward validation (paper 2512.12924).

Implements information-set-disciplined walk-forward validation with:
  - rolling train/test windows
  - embargo between train and test (purge)
  - transaction costs on position changes
  - per-period metrics and aggregate
"""

from __future__ import annotations

from typing import Callable, Optional

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score


def _positions_from_preds(preds: np.ndarray) -> np.ndarray:
    return np.where(preds > 0, 1, np.where(preds < 0, -1, 0))


def walk_forward_validate(
    df: pd.DataFrame,
    feature_cols: list,
    target_col: str,
    model_factory: Callable,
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


def summarize(results: pd.DataFrame) -> dict:
    if results.empty:
        return {"n_periods": 0, "mean_accuracy": 0.0, "total_cost": 0.0}
    return {
        "n_periods": int(len(results)),
        "mean_accuracy": float(results["accuracy"].mean()),
        "total_cost": float(results["cost"].sum()),
        "mean_cost": float(results["cost"].mean()),
    }


__all__ = ["walk_forward_validate", "summarize"]
