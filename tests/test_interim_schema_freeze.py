"""W5 (improvements_audit_dec2026.md): freeze de UN schema interim para los 7 tickers.

Antes de la regeneración W5 (2026-12-15, vía
``inversion.data.build_interim_features`` desde ``data/processed/*_ml_ready.csv``):
AAPL/AMZN/META/MSFT/NVDA/TSLA 47 columnas, GOOGL 106 (bloque macro + ``eb_*``/
microstructure solo en GOOGL). Después: los 7 con idéntica lista de columnas
(94 en el momento del freeze; el test no fija el número, fija la igualdad) y
macro ausente en los 7 (opcional declarado sin fuente local, ver FEAT-PIPE-001).
Filas distintas META/TSLA por inicio posterior: esperado, no es drift de schema.

Si faltan ficheros interim (CI sin datos) se salta, no se falla.
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from inversion.data.build_interim_features import COMMON_FEATURE_COLS
from inversion.models.constants import available_feature_cols

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INTERIM_DIR = PROJECT_ROOT / "data" / "interim"
TICKERS = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]


def _interim_path(ticker: str) -> Path:
    return INTERIM_DIR / f"features_{ticker}_ml_ready.csv"


def _header(path: Path) -> list[str]:
    with path.open(newline="", encoding="utf-8") as fh:
        return next(csv.reader(fh))


@pytest.fixture(scope="module")
def schemas() -> dict[str, list[str]]:
    missing = [t for t in TICKERS if not _interim_path(t).is_file()]
    if missing:
        pytest.skip(f"Sin interim regenerado para {missing}; ejecuta build_interim_features")
    return {t: _header(_interim_path(t)) for t in TICKERS}


def test_column_sets_identical_across_tickers(schemas: dict[str, list[str]]) -> None:
    reference = schemas[TICKERS[0]]
    for ticker, cols in schemas.items():
        assert cols == reference, (
            f"{ticker} difiere de {TICKERS[0]}: "
            f"solo-en-{ticker}={sorted(set(cols) - set(reference))} "
            f"solo-en-{TICKERS[0]}={sorted(set(reference) - set(cols))}"
        )


def test_common_feature_contract_present(schemas: dict[str, list[str]]) -> None:
    for ticker, cols in schemas.items():
        missing = [c for c in COMMON_FEATURE_COLS if c not in cols]
        assert not missing, f"{ticker} sin contrato común: {missing}"
        assert "timestamp" in cols and "target" in cols


def test_available_feature_cols_identical(schemas: dict[str, list[str]]) -> None:
    contracts = {
        ticker: available_feature_cols(pd.DataFrame(columns=cols)) for ticker, cols in schemas.items()
    }
    expected = contracts[TICKERS[0]]
    for ticker, cols in contracts.items():
        assert cols == expected, f"{ticker}: {cols} != {TICKERS[0]}: {expected}"


def test_no_infs_in_common_feature_columns() -> None:
    missing = [t for t in TICKERS if not _interim_path(t).is_file()]
    if missing:
        pytest.skip(f"Sin interim regenerado para {missing}; ejecuta build_interim_features")
    for ticker in TICKERS:
        df = pd.read_csv(_interim_path(ticker), usecols=COMMON_FEATURE_COLS + ["target"])
        numeric = df[COMMON_FEATURE_COLS]
        assert not np.isinf(numeric.to_numpy(dtype=float, na_value=np.nan)).any(), (
            f"{ticker} con infs en columnas de feature"
        )
        assert set(df["target"].dropna().unique()) <= {0, 1}
