"""test_stacking_learner_no_folds.py — sin folds OOS no se entrena el meta con test.

`train_stacking_ensemble` tenía un fallback cuando `_walk_forward_folds` no
producía ningún fold: entrenaba las bases en todo train y ajustaba el
meta-learner con `meta.fit(predicciones_sobre_X_test, y_test)` — etiquetas de
test dentro del entrenamiento (el leak que se corrige aquí). Ahora ese
escenario lanza ValueError: sin predicciones out-of-sample no hay
meta-training honesto.

El espía sobre LogisticRegression captura las etiquetas de cada fit del
meta-learner. En el escenario sin folds, y_test se construye con valores que
no existen en y_train: si alguna etiqueta de test llegara al fit, se vería.
"""

from __future__ import annotations

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression as _RealLR

import inversion.ensemble.stacking_learner as stacking
from inversion.tuning.tune_model import WF_PURGE, _walk_forward_folds


class _MetaSpy:
    """Sustituto de LogisticRegression: registra las etiquetas de cada fit."""

    fits: list[list[int]] = []

    def __init__(self, *args, **kwargs) -> None:
        pass

    def fit(self, X: np.ndarray, y: np.ndarray) -> _MetaSpy:
        type(self).fits.append([int(v) for v in np.asarray(y).ravel()])
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        n = len(X)
        return np.column_stack([np.full(n, 0.5), np.full(n, 0.5)])


def test_sin_folds_lanza_valueerror_y_no_ajusta_meta_con_test(monkeypatch):
    """n_train=100 no produce folds: debe fallar claro y sin fit del meta.

    Bajo la implementación vieja este test fallaba: no había excepción y el
    espía capturaba las etiquetas de y_test (2/3, ausentes de y_train).
    """
    _MetaSpy.fits = []
    monkeypatch.setattr(stacking, "LogisticRegression", _MetaSpy)

    X_train = np.arange(100, dtype=float).reshape(-1, 1)
    y_train = (np.arange(100) % 2).astype(int)
    X_test = np.arange(100, 120, dtype=float).reshape(-1, 1)
    y_test = 2 + (np.arange(20) % 2)  # valores que jamás aparecen en train

    assert _walk_forward_folds(len(y_train)) == []  # fixture válido: sin folds
    assert not set(y_test) & set(y_train)  # una fila de test sería detectable

    with pytest.raises(ValueError, match="OOS"):
        stacking.train_stacking_ensemble(X_train, y_train, X_test, y_test)

    # Ningún fit del meta-learner: y_test no entra en el entrenamiento.
    assert _MetaSpy.fits == []
    # Si algún día se volviera a ajustar un meta en este escenario, sus
    # etiquetas tendrían que salir solo de train.
    assert all(set(labels) <= set(y_train) for labels in _MetaSpy.fits)


def test_camino_normal_solo_ve_etiquetas_de_train(monkeypatch):
    """Con folds, el meta-learner se ajusta una vez y solo con filas de train."""
    _MetaSpy.fits = []
    monkeypatch.setattr(stacking, "LogisticRegression", _MetaSpy)

    rng = np.random.default_rng(42)
    X = rng.normal(size=(300, 5))
    y = (np.arange(300) % 2).astype(int)
    X_train, y_train = X[:200], y[:200]
    X_test, y_test = X[200:], y[200:]

    base_models = {f"lr_{k}": _RealLR(max_iter=1000) for k in range(3)}
    r = stacking.train_stacking_ensemble(X_train, y_train, X_test, y_test, base_models=base_models)

    assert r["meta_model"] is not None
    assert np.isfinite(r["ensemble_auc"])
    assert np.isfinite(r["ensemble_accuracy"])
    assert r["oos_train_proba"].shape == (len(y_train), 3)

    # Un único fit del meta, con exactamente las filas OOS válidas de train.
    covered = {i for train_end, test_end in _walk_forward_folds(len(y_train)) for i in range(train_end + WF_PURGE, test_end)}
    assert len(_MetaSpy.fits) == 1
    captured = _MetaSpy.fits[0]
    assert len(captured) == len(covered)
    assert set(captured) <= set(y_train)
