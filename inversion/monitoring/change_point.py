"""Detección de cambios de régimen en series de error (CUSUM).

Motivación (ISSUE-031): un umbral fijo de Brier detecta degradación cuando ya
ha ocurrido, pero no distingue un cambio persistente de una racha. CUSUM
detecta un cambio en la media de la serie con retardo acotado y control de
falsas alarmas.

La serie típica es el Brier rodante por partido (ventana 20-50) o el error de
calibración por jornada. La implementación es la de Page (1954) de dos colas:

    S+ = max(0, S+ + z − k)
    S− = max(0, S− − z − k)

donde ``z = (x − μ0)/σ0`` y ``k`` es la deriva permitida (en unidades σ). Se
alerta cuando ``S± > h``. Tras una alarma se recalibra μ0/σ0 con la ventana
reciente para no repetir la misma alarma en cada punto.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = ["ChangePoint", "cusum_change_points"]


@dataclass(frozen=True)
class ChangePoint:
    index: int
    direction: str       # "up" | "down"
    stat: float
    baseline: float
    sigma: float
    value: float


def cusum_change_points(
    values: np.ndarray,
    *,
    baseline_size: int = 50,
    drift: float = 0.75,
    threshold: float = 8.0,
    cooldown: int = 10,
) -> list[ChangePoint]:
    """Detecta cambios de media en ``values`` con CUSUM de dos colas.

    ``baseline_size``: puntos iniciales para estimar μ0/σ0 (o ventana de
    recalibración tras una alarma). ``drift``: deriva permitida en unidades σ.
    ``threshold``: alarma si S± supera este valor. ``cooldown``: puntos mínimos
    entre alarmas para no duplicar un cambio persistente.
    """
    x = np.asarray(values, dtype=float).ravel()
    if len(x) < max(10, baseline_size // 2):
        return []
    n0 = min(baseline_size, len(x))
    mu = float(np.nanmean(x[:n0]))
    sigma = float(np.nanstd(x[:n0], ddof=1))
    if not np.isfinite(sigma) or sigma <= 1e-12:
        # Baseline constante: usar la escala de toda la serie si existe (así
        # se detecta un escalón posterior); si también es constante, 1.0 evita
        # z ~ 1e17 y alarmas falsas por ruido de coma flotante.
        full_sigma = float(np.nanstd(x, ddof=1))
        sigma = full_sigma if np.isfinite(full_sigma) and full_sigma > 1e-12 else 1.0

    s_pos = 0.0
    s_neg = 0.0
    out: list[ChangePoint] = []
    last_alarm = -10**9

    for i, v in enumerate(x):
        if not np.isfinite(v):
            continue
        z = (v - mu) / sigma
        s_pos = max(0.0, s_pos + z - drift)
        s_neg = max(0.0, s_neg - z - drift)

        if (s_pos > threshold or s_neg > threshold) and (i - last_alarm >= cooldown):
            direction = "up" if s_pos > threshold else "down"
            out.append(ChangePoint(
                index=int(i), direction=direction,
                stat=float(max(s_pos, s_neg)),
                baseline=float(mu), sigma=float(sigma), value=float(v),
            ))
            last_alarm = i
            # Recalibrar con la ventana reciente: el régimen nuevo pasa a ser
            # la referencia; si el cambio persiste no se repite la alarma.
            lo = max(0, i - n0 + 1)
            window = x[lo:i + 1]
            mu = float(np.nanmean(window))
            sigma = float(np.nanstd(window, ddof=1)) or sigma
            s_pos = s_neg = 0.0

    return out
