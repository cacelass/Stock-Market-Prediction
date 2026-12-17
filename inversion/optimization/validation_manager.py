"""Validación temporal walk-forward y protección contra fugas (OPT-001)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence, Any
import numpy as np


@dataclass(frozen=True)
class TemporalSplit:
    train_idx: np.ndarray
    test_idx: np.ndarray
    train_end: str
    test_start: str

    @property
    def n_train(self) -> int:
        return int(len(self.train_idx))

    @property
    def n_test(self) -> int:
        return int(len(self.test_idx))


def walk_forward_splits(
    dates: Sequence[Any],
    *,
    n_splits: int = 5,
    embargo: int = 0,
) -> list[TemporalSplit]:
    """Splits expansivos por fecha: train = pasado, test = bloque siguiente.

    ``embargo`` descarta las últimas ``embargo`` observaciones del train para
    evitar que una ventana solape el inicio del test (por ejemplo, partidos de
    la misma jornada).
    """
    if n_splits < 1:
        raise ValueError("n_splits debe ser >= 1")
    d = np.asarray([str(x) for x in dates])
    n = len(d)
    if n < n_splits + 1:
        raise ValueError(f"n={n} demasiado pequeño para {n_splits} splits")
    # Orden temporal estable por fecha (no por índice original).
    order = np.argsort(d, kind="stable")
    d_sorted = d[order]
    # Bloques de test de tamaño ~n/(n_splits+1), dejando el primero para train.
    block = max(1, n // (n_splits + 1))
    splits: list[TemporalSplit] = []
    for k in range(1, n_splits + 1):
        test_start = k * block
        test_end = n if k == n_splits else min(n, (k + 1) * block)
        if test_start >= n:
            break
        train_end = max(0, test_start - max(0, int(embargo)))
        train_idx = order[:train_end]
        test_idx = order[test_start:test_end]
        splits.append(TemporalSplit(
            train_idx=train_idx,
            test_idx=test_idx,
            train_end=str(d_sorted[train_end - 1]) if train_end else "",
            test_start=str(d_sorted[test_start]),
        ))
    return splits


def assert_no_leakage(split: TemporalSplit, dates: Sequence[Any]) -> None:
    """Comprueba que ninguna fecha de train es >= la primera de test."""
    d = np.asarray([str(x) for x in dates])
    if not len(split.train_idx) or not len(split.test_idx):
        return
    max_train = max(d[i] for i in split.train_idx)
    min_test = min(d[i] for i in split.test_idx)
    if max_train >= min_test:
        raise AssertionError(
            f"fuga temporal: train max {max_train} >= test min {min_test}"
        )
