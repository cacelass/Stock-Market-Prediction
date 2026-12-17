"""test_volatility_purge.py — la evaluación walk-forward de volatilidad purga el hueco.

`_walk_forward_folds` (tune_model) documenta que la validación de cada fold
empieza en `train_end + WF_PURGE`, pero `_walk_forward_scores` cortaba en
`X[train_end:test_end]`: las últimas filas de train compartían ventana de
etiqueta con las primeras de validación. Estos tests fijan la propiedad sobre
el slicing real (regresor espía) y el contraejemplo sin purga.
"""

from __future__ import annotations

import numpy as np
import pytest

from inversion.data.make_dataset import TARGET_HORIZON_DAYS
from inversion.models import volatility
from inversion.tuning.tune_model import WF_MIN_TEST, WF_PURGE, _walk_forward_folds

N_ROWS = 1000


class _SpyRegressor:
    """Regresor mínimo que registra qué filas ve en fit y en predict."""

    def __init__(self) -> None:
        self.fit_rows: list[int] = []
        self.predict_rows: list[list[int]] = []

    def fit(self, X: np.ndarray, y: np.ndarray) -> _SpyRegressor:
        self.fit_rows.append(len(X))
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        self.predict_rows.append([int(v) for v in X[:, 0]])
        return X[:, 0].copy()


@pytest.fixture()
def spy_scores(monkeypatch):
    """Ejecuta _walk_forward_scores sobre X = índices de fila y devuelve el espía."""
    spy = _SpyRegressor()
    monkeypatch.setattr(volatility, "_rf_regressor", lambda random_state: spy)
    X = np.arange(N_ROWS, dtype=float).reshape(-1, 1)
    y = np.arange(N_ROWS, dtype=float)
    volatility._walk_forward_scores(X, y, random_state=42)
    return spy


def test_folds_dejan_hueco_de_purga():
    """Cada fold deja >= 5 filas entre train y validación y validación útil."""
    folds = _walk_forward_folds(N_ROWS)
    assert folds
    assert WF_PURGE >= 5
    for train_end, test_end in folds:
        assert train_end + WF_PURGE - train_end >= 5
        assert test_end - (train_end + WF_PURGE) >= WF_MIN_TEST


def test_validacion_empieza_tras_la_purga(spy_scores):
    """El slicing real de _walk_forward_scores predice desde train_end + WF_PURGE."""
    folds = _walk_forward_folds(N_ROWS)
    assert spy_scores.fit_rows == [train_end for train_end, _ in folds]
    for (train_end, test_end), rows in zip(folds, spy_scores.predict_rows, strict=True):
        assert rows == list(range(train_end + WF_PURGE, test_end))


def test_ninguna_etiqueta_de_train_mira_en_validacion(spy_scores):
    """Propiedad matemática: ventana [i, i+5] de train ∩ validación = ∅."""
    folds = _walk_forward_folds(N_ROWS)
    for (train_end, _), rows in zip(folds, spy_scores.predict_rows, strict=True):
        val_rows = set(rows)
        leaked = [i for i in range(train_end) if val_rows & set(range(i, i + TARGET_HORIZON_DAYS + 1))]
        assert leaked == []


def test_sin_purga_la_misma_data_filtra():
    """Contraejemplo: con el corte antiguo X[train_end:test_end] sí hay solape."""
    folds = _walk_forward_folds(N_ROWS)
    assert folds
    leaked: list[int] = []
    for train_end, test_end in folds:
        val_rows = set(range(train_end, test_end))
        leaked.extend(i for i in range(train_end) if val_rows & set(range(i, i + TARGET_HORIZON_DAYS + 1)))
    assert leaked
    # caso concreto: la última fila de train del primer fold
    train_end = folds[0][0]
    assert train_end - 1 in leaked
    assert set(range(train_end - 1, train_end - 1 + TARGET_HORIZON_DAYS + 1)) & set(range(train_end, folds[0][1]))
