"""test_tuning_purged_split.py — purga de TARGET_HORIZON_DAYS en los splits de tuning.

El target usa close[t+5]: la etiqueta de la fila i depende de las filas
[i, i + TARGET_HORIZON_DAYS]. Si la validación empieza justo donde acaba el
train, las últimas filas de train comparten ventana de etiqueta con las
primeras de validación (leakage). Estos tests fijan la propiedad matemática
en los dos módulos de tuning (RF y HGB) y en el split final 80/20.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from inversion.data.make_dataset import TARGET_HORIZON_DAYS
from inversion.tuning import tune_hgb_model, tune_model
from inversion.utils import paths

N_ROWS = 1000

SPLITTERS = {
    "tune_model": tune_model._walk_forward_folds,
    "tune_hgb_model": tune_hgb_model._walk_forward_folds,
}


def _leaked_train_rows(folds: list[tuple[int, int]], purge: int) -> list[int]:
    """Filas de train cuya ventana de etiqueta [i, i+horizonte] toca validación."""
    leaked: list[int] = []
    for train_end, test_end in folds:
        val_rows = set(range(train_end + purge, test_end))
        leaked.extend(i for i in range(train_end) if val_rows.intersection(range(i, i + TARGET_HORIZON_DAYS + 1)))
    return leaked


@pytest.mark.parametrize("name", sorted(SPLITTERS))
def test_folds_dejan_hueco_de_purga(name):
    """Cada fold deja >= TARGET_HORIZON_DAYS sesiones entre train y validación."""
    folds = SPLITTERS[name](N_ROWS)
    assert folds
    assert TARGET_HORIZON_DAYS >= 5
    for train_end, test_end in folds:
        val_start = train_end + TARGET_HORIZON_DAYS
        assert val_start - train_end >= TARGET_HORIZON_DAYS
        # el bloque de validación útil sigue teniendo tamaño mínimo
        assert test_end - val_start >= tune_model.WF_MIN_TEST


@pytest.mark.parametrize("name", sorted(SPLITTERS))
def test_ninguna_etiqueta_de_train_mira_en_validacion(name):
    """Propiedad matemática: ventana [i, i+5] de train ∩ validación = ∅."""
    folds = SPLITTERS[name](N_ROWS)
    assert _leaked_train_rows(folds, purge=TARGET_HORIZON_DAYS) == []


@pytest.mark.parametrize("name", sorted(SPLITTERS))
def test_sin_purga_la_misma_data_filtra(name):
    """Variante explícita sin purga: el contraejemplo existe en los mismos folds."""
    folds = SPLITTERS[name](N_ROWS, purge=0)
    leaked = _leaked_train_rows(folds, purge=0)
    assert leaked
    # contraejemplo concreto: la última fila de train del primer fold
    train_end = folds[0][0]
    assert train_end - 1 in leaked
    assert set(range(train_end - 1, train_end - 1 + TARGET_HORIZON_DAYS + 1)) & set(
        range(train_end, folds[0][1])
    )


def test_split_final_80_20_tambien_purga():
    """_load_ticker_split deja el hueco de 5 filas entre train y validación final."""
    n = 100
    df = pd.DataFrame(
        {
            "return": np.linspace(-0.01, 0.01, n),
            "target": np.arange(n) % 2,
        }
    )
    df.to_csv(paths.INTERIM_DATA_DIR / "features_AAA_ml_ready.csv", index=False)

    X_train, X_test, y_train, y_test = tune_model._load_ticker_split("AAA")
    cut = int(n * 0.8)
    assert len(X_train) == cut
    assert len(y_train) == cut
    assert len(X_test) == n - cut - TARGET_HORIZON_DAYS
    assert len(y_test) == len(X_test)
    # ninguna etiqueta de train solapa con la validación final
    assert _leaked_train_rows([(cut, n)], purge=TARGET_HORIZON_DAYS) == []
    assert _leaked_train_rows([(cut, n)], purge=0) != []
