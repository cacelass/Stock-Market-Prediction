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
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp
from scipy.stats import genpareto
from typing import Any, cast
__all__ = ["EVTFit", "fit_evt", "empirical_var_es", "scale_var_es_horizon",
           "empirical_evar", "empirical_evar_from_returns", "empirical_expectile"]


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

    def to_dict(self) -> dict[str, Any]:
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


def empirical_var_es(losses: np.ndarray, *, q: float = 0.95) -> dict[str, Any] | None:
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
) -> dict[str, Any]:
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


def _finite_sample(values: np.ndarray) -> np.ndarray:
    x = np.asarray(values, dtype=float)
    return cast(np.ndarray, x[np.isfinite(x)])


def empirical_evar(losses: np.ndarray, confidence: float = 0.95) -> float:
    """EVaR entrópico empírico de ``losses`` (paper 1708.05713v1; diagnóstico).

    Definición dual/Chernoff, con ``alpha = confidence`` y pérdida ``X``::

        EVaR_alpha(X) = inf_{t>0} (log E[exp(t X)] - log(1-alpha)) / t

    ``E`` es la media muestral (``logsumexp(t*X) - log(n)``). El mínimo es
    determinista: rejilla logarítmica fija en ``t`` (tras reescalar ``X`` por
    su desviación típica, por homogeneidad positiva) refinada con Brent acotado
    en el intervalo entre vecinos del mejor punto de la rejilla. Como todo
    ``t`` evaluado es una cota de Chernoff, el valor devuelto es una
    aproximación por exceso del ínfimo.

    Convención de signo (la misma que el resto del módulo): ``losses`` son
    pérdidas, positivas = pérdida. Valores negativos (ganancias si se pasa
    ``-returns``) NO se descartan —a diferencia de ``empirical_var_es``, que
    filtra ``>= 0``— porque la mgf empírica requiere la distribución completa;
    para comparar con VaR/ES hay que calcularlos sobre la misma muestra sin
    filtrar. Usar ``empirical_evar_from_returns`` si se tienen retornos.

    Propiedades (sobre la medida empírica): EVaR >= CVaR >= VaR al mismo nivel,
    creciente en ``confidence``, homogéneo y trasladable (``EVaR(X+c) =
    EVaR(X)+c``). Es una cota superior coherente, no un sustituto: ES sigue
    siendo la métrica primaria y EVaR un diagnóstico complementario (en
    colas pesadas la mgf empírica lo hace muy conservador y sensible al máximo).

    Raises:
        ValueError: si ``confidence`` no está en (0, 1) o no hay observaciones
            finitas. Con una sola observación (o muestra constante) devuelve
            ese valor: EVaR de una degenerada es la propia constante.
    """
    if not np.isfinite(confidence) or not 0.0 < confidence < 1.0:
        raise ValueError("confidence debe estar en (0, 1)")
    x = _finite_sample(losses)
    if len(x) == 0:
        raise ValueError("sin observaciones finitas")
    if len(x) == 1 or float(np.ptp(x)) == 0.0:
        return float(x[0])
    scale = float(np.std(x))
    y = x / scale
    log_one_minus = log(1.0 - confidence)

    def objective(u: float) -> float:
        return float((logsumexp(u * y) - log(len(y)) - log_one_minus) / u)

    grid = np.logspace(-4.0, 4.0, 801)
    values = np.array([objective(float(u)) for u in grid])
    i = int(np.argmin(values))
    best = float(values[i])
    if 0 < i < len(grid) - 1:
        res = minimize_scalar(
            objective,
            bounds=(float(grid[i - 1]), float(grid[i + 1])),
            method="bounded",
            options={"xatol": 1e-10},
        )
        if np.isfinite(res.fun) and float(res.fun) < best:
            best = float(res.fun)
    return float(scale * best)


def empirical_evar_from_returns(returns: np.ndarray, confidence: float = 0.95) -> float:
    """EVaR entrópico de ``returns`` vía ``losses = -returns``.

    Retorno positivo = pérdida negativa (ganancia). Misma definición y
    garantías que ``empirical_evar``; atajo para no negar la serie a mano.
    """
    return empirical_evar(-np.asarray(returns, dtype=float), confidence)


def empirical_expectile(losses: np.ndarray, tau: float = 0.95) -> float:
    """Expectile empírico de ``losses`` (paper 2507.13391v1; diagnóstico).

    Ojo: ese paper llama «EVaR» a su VaR basado en expectiles; aquí se nombra
    ``empirical_expectile`` para no confundirlo con el EVaR entrópico de
    1708.05713v1. El expectile ``e_tau`` es la localización por mínimos
    cuadrados asimétricos: resuelve ::

        tau * E[(X - e)+] = (1 - tau) * E[(e - X)+]

    con ``X = losses`` (positiva = pérdida, misma convención que
    ``empirical_evar``). Para ``tau = 0.5`` es la media; para ``tau > 0.5``
    queda por encima de la media y tiende al máximo cuando ``tau -> 1``, por
    lo que es sensible a la cola sin ser un cuantil. Se resuelve por bisección
    determinista sobre [min, max] (la condición de primer orden es decreciente
    en ``e``). Diagnóstico complementario: ES sigue siendo la métrica primaria
    y no se garantiza orden frente a ES para un ``tau`` dado.

    Raises:
        ValueError: si ``tau`` no está en (0, 1) o no hay observaciones finitas.
    """
    if not np.isfinite(tau) or not 0.0 < tau < 1.0:
        raise ValueError("tau debe estar en (0, 1)")
    x = _finite_sample(losses)
    if len(x) == 0:
        raise ValueError("sin observaciones finitas")
    if len(x) == 1 or float(np.ptp(x)) == 0.0:
        return float(x[0])
    lo, hi = float(x.min()), float(x.max())
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        foc = tau * float(np.mean(np.maximum(x - mid, 0.0))) \
            - (1.0 - tau) * float(np.mean(np.maximum(mid - x, 0.0)))
        if foc > 0.0:
            lo = mid
        else:
            hi = mid
        if hi - lo <= 1e-12 * (1.0 + abs(mid)):
            break
    return float(0.5 * (lo + hi))
