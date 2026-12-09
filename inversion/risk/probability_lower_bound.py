"""Cota inferior de probabilidad para staking.

El modelo está sobreconfiado en la cola de selección: dice 36 % y acierta 30 %
(`docs/combinadas_2026.md`). Apostar con `p_model` sobreestima el edge. Este
módulo calcula una **cota inferior** conservadora:

  p_lower = max(0, p_model - overconfidence_bin - z * se_bin)

donde `overconfidence_bin` y `se_bin` salen de una tabla ajustada con datos
OOS (probabilidad predicha vs frecuencia observada por bin). Sin tabla, se
puede usar una cota binomial (Wilson/Jeffreys) sobre el número de aciertos.

No sustituye a la calibración: es una capa de decisión para el staking.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

__all__ = [
    "CalibrationBin",
    "fit_calibration_table",
    "overconfidence_for",
    "wilson_lower_bound",
    "jeffreys_lower_bound",
    "lower_bound_probability",
]


@dataclass(frozen=True)
class CalibrationBin:
    lo: float
    hi: float
    n: int
    mean_p: float
    win_rate: float
    se: float

    @property
    def overconfidence(self) -> float:
        return self.mean_p - self.win_rate


def fit_calibration_table(
    probs: list[float] | tuple[float, ...],
    won: list[bool] | tuple[bool, ...],
    *,
    n_bins: int = 10,
) -> list[CalibrationBin]:
    """Ajusta una tabla de sobreconfianza por bin de probabilidad.

    `probs` y `won` deben venir de datos OOS (nunca del entrenamiento).
    """
    if len(probs) != len(won):
        raise ValueError("probs y won deben tener la misma longitud")
    if not probs:
        return []
    n_bins = max(1, int(n_bins))
    edges = [i / n_bins for i in range(n_bins + 1)]
    bins: list[CalibrationBin] = []
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        idx = [j for j, p in enumerate(probs) if (lo <= p < hi) or (i == n_bins - 1 and p == hi)]
        if not idx:
            continue
        n = len(idx)
        mean_p = sum(probs[j] for j in idx) / n
        win = sum(1.0 for j in idx if won[j]) / n
        # Error estándar de una proporción; suelo para no dividir por cero.
        se = sqrt(max(win * (1.0 - win), 1e-9) / n)
        bins.append(CalibrationBin(lo=lo, hi=hi, n=n, mean_p=mean_p, win_rate=win, se=se))
    return bins


def overconfidence_for(p: float, table: list[CalibrationBin]) -> tuple[float, float]:
    """Devuelve (sobreconfianza, se) del bin que contiene `p`.

    Si no hay tabla o el bin está vacío, devuelve (0, 0): no se inventa un
    ajuste sin evidencia.
    """
    for b in table:
        if b.lo <= p < b.hi or (b.hi == 1.0 and p == 1.0):
            return max(0.0, b.overconfidence), b.se
    return 0.0, 0.0


def wilson_lower_bound(p: float, n: int, z: float = 1.64) -> float:
    """Cota inferior de Wilson para una proporción con n observaciones."""
    if n <= 0:
        return 0.0
    p = min(max(p, 0.0), 1.0)
    denom = 1.0 + z * z / n
    centre = p + z * z / (2.0 * n)
    margin = z * sqrt(max(p * (1.0 - p) / n + z * z / (4.0 * n * n), 0.0))
    return max(0.0, (centre - margin) / denom)


def jeffreys_lower_bound(k: int, n: int, z: float = 1.64) -> float:
    """Cota inferior de Jeffreys para k aciertos de n (aproximación normal).

    Evita depender de scipy en el camino de producción. Con n pequeño es más
    conservadora que Wilson.
    """
    if n <= 0:
        return 0.0
    k = min(max(int(k), 0), int(n))
    p = (k + 0.5) / (n + 1.0)
    se = sqrt(p * (1.0 - p) / (n + 1.0))
    return max(0.0, p - z * se)


def lower_bound_probability(
    p_model: float,
    *,
    table: list[CalibrationBin] | None = None,
    z: float = 1.64,
    n_effective: int | None = None,
) -> float:
    """Cota inferior combinando tabla de calibración y Wilson.

    - Si hay tabla: resta la sobreconfianza del bin y `z * se`.
    - Si hay `n_effective`: aplica Wilson con ese n (suelo adicional).
    - Si no hay nada: devuelve `p_model` (no se inventa incertidumbre).
    """
    p = min(max(float(p_model), 0.0), 1.0)
    if table:
        over, se = overconfidence_for(p, table)
        p = max(0.0, p - over - z * se)
    if n_effective is not None and n_effective > 0:
        p = min(p, wilson_lower_bound(p, n_effective, z=z))
    return max(0.0, min(1.0, p))
