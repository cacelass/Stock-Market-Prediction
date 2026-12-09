"""Tests de comparación de pronósticos y selección de modelos.

Implementa tres herramientas de la literatura de validación (prioridad 3 del
corpus de papers):

- **Diebold-Mariano (1995)**: ¿dos pronósticos tienen la misma precisión?
  Test pareado sobre la pérdida por observación, con varianza de largo plazo
  Newey-West (o bootstrap por bloques).
- **Reality Check (White, 2000)**: al buscar el mejor entre muchos modelos,
  ¿alguna diferencia supera lo que produciría el azar?
- **Model Confidence Set (Hansen, Lunde & Nason, 2011)**: conjunto de modelos
  que contiene al mejor con confianza; no obliga a elegir uno solo.

Todas usan pérdidas por observación (Brier, log-loss, etc.) y bootstrap por
bloques para respetar la dependencia temporal (jornadas/temporadas).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = [
    "DMResult",
    "RCResult",
    "MCSResult",
    "diebold_mariano",
    "reality_check",
    "model_confidence_set",
    "block_indices",
]


@dataclass(frozen=True)
class DMResult:
    stat: float
    p_value: float
    mean_diff: float
    n: int
    method: str


@dataclass(frozen=True)
class RCResult:
    stat: float
    p_value: float
    best_model: int
    mean_diffs: np.ndarray
    n: int
    n_boot: int


@dataclass(frozen=True)
class MCSResult:
    included: tuple[int, ...]
    eliminated: tuple[int, ...]
    p_values: dict[int, float]
    n: int
    alpha: float
    n_boot: int


def block_indices(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    """Índices de circular block bootstrap, longitud n."""
    if n <= 0:
        return np.empty(0, dtype=int)
    if block <= 1 or n < block * 5:
        return rng.integers(0, n, size=n)
    n_blocks = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=n_blocks)
    idx = (starts[:, None] + np.arange(block)[None, :]).ravel() % n
    return idx[:n]


def _long_run_var(d: np.ndarray, lag: int) -> float:
    d = np.asarray(d, dtype=float)
    n = len(d)
    if n < 2:
        return float("nan")
    dc = d - d.mean()
    gamma0 = float(np.dot(dc, dc) / n)
    omega = gamma0
    for k in range(1, max(0, lag) + 1):
        gamma = float(np.dot(dc[k:], dc[:-k]) / n)
        omega += 2.0 * (1.0 - k / (lag + 1.0)) * gamma
    return max(omega, 1e-18)


def diebold_mariano(
    loss_a: np.ndarray,
    loss_b: np.ndarray,
    *,
    h: int = 1,
    block: int = 0,
    n_boot: int = 2000,
    seed: int = 42,
) -> DMResult:
    """Test de Diebold-Mariano pareado.

    ``loss_a`` y ``loss_b`` son pérdidas por observación. ``h`` es el horizonte
    de predicción (lag Newey-West = h−1). Si ``block>0`` se usa bootstrap por
    bloques para el p-valor (dos colas); si no, el p-valor analítico normal.
    """
    a = np.asarray(loss_a, dtype=float).ravel()
    b = np.asarray(loss_b, dtype=float).ravel()
    if len(a) != len(b) or len(a) < 10:
        raise ValueError("loss_a y loss_b deben tener la misma longitud (>=10)")
    d = a - b
    n = len(d)
    mean_d = float(d.mean())

    if block > 0:
        rng = np.random.default_rng(seed)
        stats = np.empty(n_boot)
        d_centered = d - d.mean()  # center under H0
        for i in range(n_boot):
            idx = block_indices(n, block, rng)
            stats[i] = d_centered[idx].mean()
        p = float(2.0 * min(np.mean(stats <= 0.0), np.mean(stats >= 0.0)))
        p = min(1.0, p)
        return DMResult(stat=float(mean_d / (d.std(ddof=1) / np.sqrt(n) + 1e-18)),
                        p_value=p, mean_diff=mean_d, n=n, method=f"block[{block}]")

    omega = _long_run_var(d, lag=max(0, h - 1))
    stat = mean_d / np.sqrt(omega / n)
    from scipy import stats as _st

    p = float(2.0 * (1.0 - _st.norm.cdf(abs(stat))))
    return DMResult(stat=float(stat), p_value=p, mean_diff=mean_d, n=n,
                    method=f"newey_west[{max(0, h - 1)}]")


def reality_check(
    losses: np.ndarray,
    benchmark: np.ndarray,
    *,
    block: int = 10,
    n_boot: int = 2000,
    seed: int = 42,
) -> RCResult:
    """Reality Check de White: ¿algún modelo bate al benchmark?

    ``losses`` es (n, m) y ``benchmark`` (n,). La hipótesis nula es que ningún
    modelo tiene pérdida esperada menor que el benchmark. Se usa el estadístico
    ``max_i sqrt(n)·mean(d_i)`` con ``d_i = loss_i − benchmark`` y bootstrap
    centrado por bloques.
    """
    L = np.asarray(losses, dtype=float)
    b = np.asarray(benchmark, dtype=float).ravel()
    if L.ndim != 2 or len(b) != L.shape[0]:
        raise ValueError("losses debe ser (n,m) y benchmark (n,)")
    n, m = L.shape
    if n < 20 or m < 1:
        raise ValueError("se necesitan n>=20 y m>=1")
    # d positivo = el modelo tiene MENOS pérdida que el benchmark (mejor).
    d = b[:, None] - L
    means = d.mean(axis=0)
    stat = float(np.sqrt(n) * np.max(means))

    rng = np.random.default_rng(seed)
    centered = d - means[None, :]
    boot = np.empty(n_boot)
    for i in range(n_boot):
        idx = block_indices(n, block, rng)
        boot[i] = np.sqrt(n) * np.max(centered[idx].mean(axis=0))
    p = float(np.mean(boot >= stat))
    return RCResult(stat=stat, p_value=p, best_model=int(np.argmax(means)),
                    mean_diffs=means, n=n, n_boot=n_boot)


def model_confidence_set(
    losses: np.ndarray,
    *,
    block: int = 10,
    alpha: float = 0.10,
    n_boot: int = 2000,
    seed: int = 42,
) -> MCSResult:
    """Model Confidence Set (Hansen, Lunde & Nason, 2011).

    ``losses`` es (n, m): menor es mejor. Devuelve el conjunto de modelos que
    contiene al mejor con confianza ``1−alpha``, el orden de eliminación y el
    p-valor de cada eliminado. Usa el estadístico de rango ``max|t_i|`` con
    bootstrap por bloques.
    """
    L = np.asarray(losses, dtype=float)
    if L.ndim != 2 or L.shape[1] < 2 or L.shape[0] < 20:
        raise ValueError("losses debe ser (n>=20, m>=2)")
    n, m = L.shape
    rng = np.random.default_rng(seed)
    # Mismos remuestreos para todas las iteraciones: comparabilidad y coste.
    boot_idx = [block_indices(n, block, rng) for _ in range(n_boot)]

    remaining = list(range(m))
    eliminated: list[int] = []
    p_values: dict[int, float] = {}

    while len(remaining) > 1:
        Lr = L[:, remaining]
        # pérdida relativa de cada modelo frente a la media del conjunto
        d = Lr - Lr.mean(axis=1, keepdims=True)
        means = d.mean(axis=0)
        se = d.std(axis=0, ddof=1) / np.sqrt(n)
        t = means / (se + 1e-18)
        stat = float(np.max(np.abs(t)))

        # Bajo H0, las pérdidas relativas tienen media 0: se remuestrea el
        # diferencial centrado, no el original (si no, el p-valor es ~1).
        d0 = d - means[None, :]
        boot_stats = np.empty(n_boot)
        for b_i, idx in enumerate(boot_idx):
            db = d0[idx]
            mb = db.mean(axis=0)
            sb = db.std(axis=0, ddof=1) / np.sqrt(n)
            boot_stats[b_i] = float(np.max(np.abs(mb / (sb + 1e-18))))
        p = float(np.mean(boot_stats >= stat))

        if p > alpha:
            break
        # eliminar el peor: mayor pérdida relativa (t más positivo)
        worst_pos = int(np.argmax(means))
        worst = remaining.pop(worst_pos)
        eliminated.append(worst)
        p_values[worst] = round(p, 4)

    included = tuple(remaining)
    for i in included:
        p_values[i] = 1.0
    return MCSResult(included=included, eliminated=tuple(eliminated),
                     p_values=p_values, n=n, alpha=alpha, n_boot=n_boot)
