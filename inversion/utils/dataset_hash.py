"""Hashing SHA256 de datasets parquet para verificación de integridad (Gate 11)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd


def hash_dataset(path: str | Path) -> str:
    """Computa SHA256 de un dataset parquet leyendo en chunks."""
    path = Path(path)
    sha = hashlib.sha256()
    BUFFER_SIZE = 8 * 1024 * 1024  # 8 MB
    with open(path, "rb") as f:
        while chunk := f.read(BUFFER_SIZE):
            sha.update(chunk)
    return sha.hexdigest()


def hash_dataframe(df: pd.DataFrame) -> str:
    """HASH SHA256 de un DataFrame en memoria."""
    sha = hashlib.sha256()
    sha.update(df.to_csv(index=False).encode("utf-8"))
    return sha.hexdigest()


def verify_dataset_hash(path: str | Path, expected_hash: str) -> bool:
    """Verifica que el hash del dataset coincida con el esperado."""
    actual = hash_dataset(path)
    return actual == expected_hash
