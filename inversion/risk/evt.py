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

__all__ = ["EVTFit", "fit_evt", "empirical_var_es", "scale_var_es_horizon"]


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


def empirical_var_es(losses: np.ndarray, *, q: float = 0.95) -> dict | None:
    """VaR/ES históricos (no paramétricos) como baseline robusto.

    Complementa al ajuste EVT: útil para comparar medidas de riesgo estándar
    (VaR vs ES) y como fallback cuando hay pocas excedencias para POT/GPD.
    ``losses`` son pérdidas positivas; valores no finitos/<=0 se ignoran.
    """
    x = np.asarray(losses, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 20:
        return None
    # Interpretamos pérdidas como cola derecha; si vienen como retornos (negativos),
    # el llamador debe pasar -returns. Aquí asumimos pérdidas >=0.
    losses_pos = x[x >= 0]
    if len(losses_pos) < 20:
        return None
    var = float(np.quantile(losses_pos, q))
    tail = losses_pos[losses_pos >= var]
    es = float(np.mean(tail)) if len(tail) else float(var)
    return {"q": float(q), "n": int(len(losses_pos)), "var_q": var, "es_q": es}


def scale_var_es_horizon(
    var_1d: float,
    es_1d: float | None = None,
    horizon_days: int = 5,
    *,
    method: str = "sqrt",
) -> dict:
    """Escala VaR/ES de 1 periodo a ``horizon_days`` (paper 1408.2462v1).

    Métodos:
    - ``sqrt``: regla raíz-del-tiempo (baseline iid/gaussiano). Apropiado como
      primera aproximación; subestima riesgo cuando hay colas pesadas o
      dependencia serial.
    - ``linear``: escalado lineal ``h * VaR`` (cota conservadora/aditiva para
      dependencia extrema o clustering de pérdidas). Útil como límite superior.

    La comparación sqrt vs linear expone el rango de incertidumbre de escalado
    señalado por Spadafora et al. para colas leptocúrticas.
    """
    if horizon_days < 1:
        raise ValueError("horizon_days debe ser >= 1")
    if not np.isfinite(var_1d) or var_1d < 0:
        raise ValueError("var_1d debe ser finito y >= 0")
    if method == "sqrt":
        factor = float(np.sqrt(horizon_days))
    elif method == "linear":
        factor = float(horizon_days)
    else:
        raise ValueError(f"method desconocido: {method!r} (usa 'sqrt' o 'linear')")

    out = {
        "horizon_days": int(horizon_days),
        "method": method,
        "scale_factor": factor,
        "var_h": float(var_1d * factor),
    }
    if es_1d is not None:
        if not np.isfinite(es_1d) or es_1d < 0:
            raise ValueError("es_1d debe ser finito y >= 0")
        out["es_h"] = float(es_1d * factor)
    return out
