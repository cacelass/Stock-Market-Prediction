"""Tail risk con Extreme Value Theory (Peaks Over Threshold).

Ajusta una Generalized Pareto a las pérdidas que superan un umbral y estima
VaR/Expected Shortfall. Es una métrica de riesgo, no una estrategia.

Limitación: asume i.i.d. Los retornos de apuestas están correlacionados por
jornada; usar como diagnóstico, no como garantía.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import log

import numpy as np
from scipy.stats import genpareto

__all__ = ["EVTFit", "fit_evt"]


@dataclass(frozen=True)
class EVTFit:
    xi: float
    beta: float
    threshold: float
    n: int
    n_exceedances: int
    q: float
    var_q: float
    es_q: float

    def to_dict(self) -> dict:
        return {
            "xi": round(self.xi, 5), "beta": round(self.beta, 5),
            "threshold": round(self.threshold, 5), "n": self.n,
            "n_exceedances": self.n_exceedances, "q": self.q,
            "var_q": round(self.var_q, 5), "es_q": round(self.es_q, 5),
        }


def fit_evt(losses: np.ndarray, *, q: float = 0.95, threshold_q: float = 0.90) -> EVTFit | None:
    """Ajusta GPD a las pérdidas positivas y devuelve VaR/ES al nivel q."""
    x = np.asarray(losses, dtype=float)
    x = x[np.isfinite(x) & (x > 0)]
    if len(x) < 50:
        return None
    u = float(np.quantile(x, threshold_q))
    exc = x[x > u] - u
    if len(exc) < 20:
        return None
    try:
        xi, _loc, beta = genpareto.fit(exc, floc=0.0)
    except Exception:
        return None
    n, nu = len(x), len(exc)
    if abs(xi) < 1e-8:
        var = u - beta * log((n / nu) * (1.0 - q))
    else:
        var = u + (beta / xi) * (((n / nu) * (1.0 - q)) ** (-xi) - 1.0)
    if xi < 1.0:
        es = (var + beta - xi * u) / (1.0 - xi)
    else:
        es = float("inf")
    if not np.isfinite(var) or var <= 0:
        return None
    return EVTFit(xi=float(xi), beta=float(beta), threshold=u, n=n, n_exceedances=nu,
                  q=q, var_q=float(var), es_q=float(es))
