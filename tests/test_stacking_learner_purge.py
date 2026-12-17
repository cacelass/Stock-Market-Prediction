"""test_stacking_learner_purge.py — el walk-forward del stacking purga el hueco.

stacking_learner tenía su propia copia de `_walk_forward_folds` sin purga y
predecía en `X[train_end:test_end]` justo después de entrenar en
`X[:train_end]`: las últimas filas de train compartían ventana de etiqueta
([i, i+5]) con las primeras de validación. Ahora usa la implementación
compartida de tune_model y valida desde `train_end + WF_PURGE`. Estos tests
fijan la propiedad sobre el slicing real (clasificador espía) y el
contraejemplo sin purga.
"""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression

from inversion.data.make_dataset import TARGET_HORIZON_DAYS
from inversion.ensemble.stacking_learner import train_stacking_ensemble
from inversion.tuning.tune_model import WF_MIN_TEST, WF_PURGE, _walk_forward_folds

N_ROWS = 1000


class _SpyClassifier:
    """Clasificador mínimo que registra qué filas ve en fit y en predict."""

    def __init__(self, log: list) -> None:
        self.log = log

    def get_params(self, deep: bool = False) -> dict:
        # `train_stacking_ensemble` clona con __class__(**get_params()): la lista
        # compartida hace que todos los clones escriban en el mismo registro.
        return {"log": self.log}

    def fit(self, X: np.ndarray, y: np.ndarray) -> _SpyClassifier:
        self.log.append(("fit", [int(v) for v in X[:, 0]]))
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        rows = [int(v) for v in X[:, 0]]
        self.log.append(("predict", rows))
        p = 0.1 + 0.8 * (np.asarray(rows) % 2)  # varía por fila, siempre en [0, 1]
        return np.column_stack([1 - p, p])


def _spy_log() -> list:
    """Ejecuta el stacking con un espía y devuelve su registro fit/predict."""
    log: list = []
    X = np.arange(N_ROWS, dtype=float).reshape(-1, 1)
    y = (np.arange(N_ROWS) % 2).astype(int)
    X_test = np.arange(N_ROWS, N_ROWS + 50, dtype=float).reshape(-1, 1)
    y_test = (np.arange(50) % 2).astype(int)
    train_stacking_ensemble(X, y, X_test, y_test, base_models={"spy": _SpyClassifier(log)})
    return log


def test_folds_dejan_hueco_de_purga():
    """Cada fold deja >= 5 filas entre train y validación y validación útil."""
    folds = _walk_forward_folds(N_ROWS)
    assert folds
    assert WF_PURGE >= 5
    for train_end, test_end in folds:
        assert test_end - (train_end + WF_PURGE) >= WF_MIN_TEST


def test_validacion_empieza_tras_la_purga():
    """El slicing real del stacking entrena en [:train_end] y predice tras la purga."""
    log = _spy_log()
    folds = _walk_forward_folds(N_ROWS)
    fits = [rows for kind, rows in log if kind == "fit"][: len(folds)]
    predicts = [rows for kind, rows in log if kind == "predict"][: len(folds)]
    assert [len(rows) for rows in fits] == [train_end for train_end, _ in folds]
    for (train_end, test_end), rows in zip(folds, predicts, strict=True):
        assert rows == list(range(train_end + WF_PURGE, test_end))


def test_ninguna_etiqueta_de_train_mira_en_validacion():
    """Propiedad matemática: ventana [i, i+5] de train ∩ validación = ∅."""
    for train_end, test_end in _walk_forward_folds(N_ROWS):
        val_rows = set(range(train_end + WF_PURGE, test_end))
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


def test_stacking_smoke_sigue_funcionando():
    """Con datos sintéticos pequeños el stacking entrena, predice y no rellena el hueco."""
    rng = np.random.default_rng(42)
    X = rng.normal(size=(300, 5))
    y = (np.arange(300) % 2).astype(int)
    X_train, y_train = X[:200], y[:200]
    X_test, y_test = X[200:], y[200:]

    # Bases baratas: el camino de stacking (clonado, OOS, meta-learner) es lo que
    # se prueba aquí; los modelos por defecto ya los cubre tests/test_ensemble.py.
    base_models = {f"lr_{k}": LogisticRegression(max_iter=1000) for k in range(3)}
    r = train_stacking_ensemble(X_train, y_train, X_test, y_test, base_models=base_models)

    assert r["meta_model"] is not None
    assert r["oos_train_proba"].shape == (len(y_train), 3)
    assert np.isfinite(r["ensemble_auc"])
    assert np.isfinite(r["ensemble_accuracy"])
    # El hueco de purga no lleva predicciones falsas: queda en NaN y el
    # meta-learner lo descarta.
    for train_end, _ in _walk_forward_folds(len(y_train)):
        assert np.isnan(r["oos_train_proba"][train_end : train_end + WF_PURGE]).all()
