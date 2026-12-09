"""Umbrales de drift adaptativos: suelo práctico + ruido muestral.

Un umbral fijo ignora que una ventana de 50 partidos tiene mucho más ruido
que una de 2.000. La regla que se aplica aquí es la de un test de una cola
sobre la media de la ventana:

    Δ_umbral(n) = max(Δ_práctico, z · σ / √n)

- ``Δ_práctico`` es el suelo que fija la política (p.ej. 2 puntos de Brier en
  el monitor, o el umbral por liga de ``drift.py``). No se baja aunque n sea
  enorme: una diferencia de 1e-6 puede ser "significativa" y no importar.
- ``z · σ / √n`` es el ruido de muestreo de la media. Con n pequeño el umbral
  se ensancha y evita falsos positivos; con n grande manda el suelo práctico.

``σ`` es la desviación típica **por partido** de la métrica (Brier o
log-loss), no la de las medias por ventana.

Elección de ``z``: la validación histórica (8 ligas, 19 temporadas,
``experiments/adaptive_drift_exp.py``) muestra que ``z=2`` (95 %) elimina
todos los falsos positivos pero baja el recall al 30 % y **pierde el drift
real de Premier 2026** (n=100). Con ``z=1`` (un error estándar) el recall es
100 %, los falsos positivos bajan del 47 % al 23 % y Premier 2026 sigue
alertando. Por eso el default operativo es ``z=1``; ``z`` es configurable.
"""

from __future__ import annotations

import math

import numpy as np

DEFAULT_Z = 1.0


def adaptive_delta(
    base_delta: float,
    sigma: float | None,
    n: int | None,
    *,
    z: float = DEFAULT_Z,
) -> float:
    """Devuelve ``max(base_delta, z·sigma/√n)``.

    Sin ``sigma`` o sin ``n`` válidos cae al umbral fijo (comportamiento
    histórico). ``base_delta`` debe ser positivo.
    """
    base = float(base_delta)
    if sigma is None or n is None:
        return base
    try:
        sigma_f = float(sigma)
        n_f = int(n)
    except (TypeError, ValueError):
        return base
    if not math.isfinite(sigma_f) or sigma_f <= 0 or n_f <= 0:
        return base
    return float(max(base, z * sigma_f / math.sqrt(n_f)))


def n_required(
    base_delta: float,
    sigma: float,
    *,
    z: float = DEFAULT_Z,
) -> int:
    """Muestra mínima para que el término estadístico no supere el suelo."""
    base = float(base_delta)
    sigma_f = float(sigma)
    if base <= 0 or sigma_f <= 0:
        return 0
    return int(math.ceil((z * sigma_f / base) ** 2))


def brier_std(probs: np.ndarray, y: np.ndarray) -> float:
    """Desviación típica del Brier **por partido** (multiclase)."""
    p = np.asarray(probs, dtype=float)
    yy = np.asarray(y, dtype=int).ravel()
    if p.ndim != 2 or len(p) != len(yy) or len(p) < 2:
        return float("nan")
    onehot = np.eye(p.shape[1])[yy]
    per_match = np.sum((onehot - p) ** 2, axis=1)
    return float(np.std(per_match, ddof=1))


def brier_std_binary(probs_home: np.ndarray, y_home: np.ndarray) -> float:
    """Desviación típica del Brier binario por partido (home vs no-home)."""
    p = np.asarray(probs_home, dtype=float).ravel()
    yy = np.asarray(y_home, dtype=float).ravel()
    if len(p) != len(yy) or len(p) < 2:
        return float("nan")
    return float(np.std((p - yy) ** 2, ddof=1))


def logloss_std(probs: np.ndarray, y: np.ndarray, eps: float = 1e-15) -> float:
    """Desviación típica del log-loss **por partido** (multiclase, índice)."""
    p = np.asarray(probs, dtype=float)
    yy = np.asarray(y, dtype=int).ravel()
    if p.ndim != 2 or len(p) != len(yy) or len(p) < 2:
        return float("nan")
    chosen = np.clip(p[np.arange(len(yy)), yy], eps, 1.0)
    return float(np.std(-np.log(chosen), ddof=1))


__all__ = [
    "DEFAULT_Z",
    "adaptive_delta",
    "n_required",
    "brier_std",
    "brier_std_binary",
    "logloss_std",
]
