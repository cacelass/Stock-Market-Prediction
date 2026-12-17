"""
audit_metrics.py — Métricas de auditoría para modelos.

Adaptado de edgebet para uso en trading/inversión.
"""
from __future__ import annotations

import numpy as np


def _block_indices(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    """Índices para bootstrap por bloques."""
    if n <= block:
        return np.arange(n)
    n_blocks = n // block
    blocks = rng.permutation(n_blocks)
    start = blocks * block
    return np.concatenate([np.arange(s, min(s + block, n)) for s in start])


def bootstrap_delta_ic(
    p_model: np.ndarray,
    p_market: np.ndarray,
    y_true: np.ndarray,
    n_boot: int = 1000,
    seed: int = 42,
    pct: float = 2.5,
    block: int = 10,
) -> tuple[float, float]:
    """IC bootstrap del ΔBrier, en convención `modelo − mercado`.

    NEGATIVO = modelo gana.
    """
    p_model = np.asarray(p_model, dtype=float)
    p_market = np.asarray(p_market, dtype=float)
    y_true = np.asarray(y_true, dtype=float)

    se_model = (p_model - y_true) ** 2
    se_market = (p_market - y_true) ** 2
    n = len(se_model)
    if n < 2:
        return (float("nan"), float("nan"))

    rng = np.random.default_rng(seed)
    deltas = np.empty(n_boot)
    for b in range(n_boot):
        idx = _block_indices(n, block, rng)
        deltas[b] = se_model[idx].mean() - se_market[idx].mean()
    return (float(np.percentile(deltas, pct)), float(np.percentile(deltas, 100 - pct)))
