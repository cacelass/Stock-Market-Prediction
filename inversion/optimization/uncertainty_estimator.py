"""Incertidumbre estadística de la función objetivo (OPT-001)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def standard_error(values: Sequence[float]) -> float:
    """Error estándar de la media (0 si hay <2 valores)."""
    arr = np.asarray(list(values), dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 2:
        return 0.0
    return float(np.std(arr, ddof=1) / np.sqrt(len(arr)))


def bootstrap_mean_ci(
    values: Sequence[float],
    *,
    n_boot: int = 2000,
    alpha: float = 0.05,
    seed: int = 42,
) -> tuple[float, float] | None:
    """IC bootstrap de la media. ``None`` si hay <2 valores."""
    arr = np.asarray(list(values), dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 2:
        return None
    rng = np.random.default_rng(seed)
    means = np.array([
        float(rng.choice(arr, size=len(arr), replace=True).mean())
        for _ in range(n_boot)
    ])
    lo, hi = np.percentile(means, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)


def minimum_detectable_effect(
    std: float,
    n: int,
    *,
    z: float = 1.96,
) -> float:
    """Mejora mínima detectable con n observaciones y desviación ``std``."""
    if n <= 0 or std <= 0:
        return 0.0
    return float(z * std / np.sqrt(n))


def is_significant_improvement(
    delta: float,
    *,
    std: float,
    n: int,
    z: float = 1.96,
) -> bool:
    """¿La mejora ``delta`` supera el ruido de estimación?"""
    return abs(float(delta)) > minimum_detectable_effect(std, n, z=z)
