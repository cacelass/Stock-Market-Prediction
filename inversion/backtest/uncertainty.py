"""
edgebet/backtest/uncertainty.py — CALIB-004: gate por incertidumbre.

``variance_score(lp, dp)`` cuantifica la disparidad entre los dos miembros
del ensemble por partido — el GBM/LightGBM multiclass (``lp``) y el miembro
Poisson/Dixon-Coles (``dp``) — y se usa como ``u(X)`` (score de dificultad)
para el gate de incertidumbre, siguiendo a Johansson et al. 2024 (PMLR v230):
en conformal reject option el mejor estimador de dificultad es la disparidad
entre los miembros del ensemble (allí árboles de un RF; aquí Poisson vs GBM).

Sin leakage temporal
--------------------
``lp`` y ``dp`` deben ser probabilidades EX-ANTE (pre-partido): el miembro
GBM se entrena solo con temporadas anteriores y el miembro Poisson solo usa
datos anteriores al partido. Las cuotas de cierre NUNCA entran en el score;
solo se usan como etiqueta de CLV en la evaluación.

Fórmula exacta (documentada)
----------------------------
Para cada partido ``i`` con probabilidades por clase
``lp_i = (lp_h, lp_d, lp_a)`` y ``dp_i = (dp_h, dp_d, dp_a)`` (ambas suman 1):

    diff_i = lp_i - dp_i                      # vector diferencia (3 clases)
    variance_score_i = std(diff_i)            # std sobre las 3 clases

Como ``sum(diff_i) = 0`` (ambos miembros suman 1 por fila), se cumple

    std(diff_i) = sqrt( mean_k( diff_ik^2 ) ) = ||diff_i||_2 / sqrt(3),

es decir el RMS de las diferencias por clase. Equivalentemente, es 2 × la
desviación típica "por clase" del ensemble de dos miembros
(``sqrt(mean_k( (lp_k - dp_k)^2 / 4 )) = 0.5 * variance_score``), la
disparidad de Johansson.

Propiedades:

- ``variance_score = 0``  → ambos miembros coinciden (baja incertidumbre).
- ``variance_score`` alto → los miembros discrepan (partido difícil).
- Cota superior: dos distribuciones opuestas ([1,0,0] vs [0,1,0]) dan
  ``std([1,-1,0]) = sqrt(2/3) ≈ 0.816``.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike
from typing import cast

__all__ = ["variance_score", "apply_variance_gate"]

_N_CLASSES = 3


def variance_score(lp: ArrayLike, dp: ArrayLike) -> float | np.ndarray:
    """Disparidad Poisson vs GBM por partido: ``std(lp - dp)`` por fila.

    Acepta ``(n, 3)`` (devuelve ``np.ndarray`` de longitud ``n``) o ``(3,)``
    (devuelve ``float``). Las columnas son (home, draw, away) en ambos
    miembros. Ver docstring del módulo para la fórmula exacta.

    Parameters
    ----------
    lp : array-like (n, 3) o (3,) — probs del miembro GBM/LightGBM.
    dp : array-like (n, 3) o (3,) — probs del miembro Poisson/Dixon-Coles.

    Returns
    -------
    float si ``lp`` tiene forma (3,); np.ndarray (n,) si (n, 3).

    Raises
    ------
    ValueError si las formas no coinciden o las columnas no son 3.
    """
    lp = np.asarray(lp, dtype=float)
    dp = np.asarray(dp, dtype=float)
    if lp.shape != dp.shape:
        raise ValueError(
            f"variance_score: lp y dp deben tener la misma forma "
            f"(got lp={lp.shape}, dp={dp.shape})"
        )
    if lp.ndim == 1:
        if lp.shape[0] != _N_CLASSES:
            raise ValueError(
                f"variance_score: (3,) esperado para entrada 1-D "
                f"(got shape={lp.shape})"
            )
        return float(np.std(lp - dp))
    if lp.ndim == 2:
        if lp.shape[1] != _N_CLASSES:
            raise ValueError(
                f"variance_score: columnas (home, draw, away) esperadas "
                f"(got shape={lp.shape})"
            )
        return cast(np.ndarray, np.std(lp - dp, axis=1))
    raise ValueError(
        f"variance_score: entrada 1-D o 2-D esperada (got ndim={lp.ndim})"
    )


def apply_variance_gate(lp: ArrayLike, dp: ArrayLike, threshold: float) -> np.ndarray:
    """Máscara de partidos que PASAN el gate de varianza (u(X) < umbral).

    ``variance_score >= threshold`` → partido rechazado (alta incertidumbre).

    Parameters
    ----------
    lp, dp : array-like (n, 3) — probs ex-ante de los dos miembros.
    threshold : float — umbral de rechazo (umbral más bajo → más rechazo).

    Returns
    -------
    np.ndarray (n,) booleano — True = partido que se apuesta (varianza < umbral).
    """
    v = variance_score(lp, dp)
    varr = np.asarray(v, dtype=float)
    return varr < float(threshold)
