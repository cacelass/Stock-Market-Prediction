"""Kelly robusto frente a incertidumbre en la probabilidad estimada.

Optimiza el crecimiento esperado considerando un conjunto de probabilidades
plausibles alrededor de la estimación del modelo:

    max_f  min_{p in P}  E_p[log(1 + f*R)]

con P = [p_lo, p_hi] y R = odds - 1 si gana, -1 si pierde.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

__all__ = [
    "RobustKellyResult",
    "robust_kelly_fraction",
    "max_regret_kelly_fraction",
    "robust_kelly_stake",
    "WassersteinKellyResult",
    "wasserstein_kelly_fraction",
    "wasserstein_kelly_result",
    "wasserstein_kelly_from_win_loss",
    "robust_wasserstein_kelly_fraction",
    "wasserstein_robust_kelly_fraction",
]


@dataclass(frozen=True)
class RobustKellyResult:
    robust_fraction: float
    standard_kelly: float
    worst_case_growth: float
    best_case_growth: float
    p_lo: float
    p_hi: float
    n_iterations: int


def _log_growth(p: float, f: float, b: float) -> float:
    win_term = 1.0 + f * b
    loss_term = 1.0 - f
    if win_term <= 0 or loss_term <= 0:
        return float("-inf")
    try:
        return p * math.log(win_term) + (1.0 - p) * math.log(loss_term)
    except ValueError:
        return float("-inf")


def _best_fraction_for_p(p: float, b: float) -> float:
    if b <= 0:
        return 0.0
    f = (p * b - (1.0 - p)) / b
    return min(1.0, max(0.0, f))


def robust_kelly_fraction(
    p: float,
    odds: float,
    p_uncertainty: float = 0.05,
    n_iterations: int = 100,
    *,
    criterion: str = "absolute",
) -> RobustKellyResult:
    """Kelly robusto.

    criterion:
      - "absolute": maximiza crecimiento del peor caso (min_p growth) [default].
      - "relative_regret": minimiza el máximo arrepentimiento frente al Kelly óptimo
        de cada p plausible (adaptación de optimización robusta relativa / max-regret).
    """
    p_lo = max(0.01, p - p_uncertainty)
    p_hi = min(0.99, p + p_uncertainty)
    b = odds - 1.0 if odds is not None else 0.0

    if criterion == "relative_regret":
        return max_regret_kelly_fraction(p, odds, p_uncertainty=p_uncertainty, n_iterations=n_iterations)

    def growth(f: float) -> float:
        return _log_growth(p_lo, f, b)

    # Búsqueda ternaria sobre f en [0, 1].
    lo = 0.0
    hi = 1.0
    for _ in range(n_iterations):
        m1 = lo + (hi - lo) / 3.0
        m2 = hi - (hi - lo) / 3.0
        g1 = growth(m1)
        g2 = growth(m2)
        if g1 < g2:
            lo = m1
        else:
            hi = m2
    f_star = (lo + hi) / 2.0
    if not (0.0 <= f_star <= 1.0):
        f_star = min(1.0, max(0.0, f_star))
    # Si no hay edge, f*=0
    if growth(f_star) <= growth(0.0):
        f_star = 0.0
    # clamp
    f_star = min(1.0, max(0.0, f_star))

    # standard kelly (full)
    standard = _best_fraction_for_p(p, b)

    win_term_star = 1.0 + f_star * b
    loss_term_star = 1.0 - f_star

    if win_term_star > 0 and loss_term_star > 0:
        worst = p_lo * math.log(win_term_star) + (1.0 - p_lo) * math.log(loss_term_star)
        best = p_hi * math.log(win_term_star) + (1.0 - p_hi) * math.log(loss_term_star)
    else:
        worst = float("-inf")
        best = float("-inf")

    return RobustKellyResult(
        robust_fraction=float(f_star),
        standard_kelly=float(standard),
        worst_case_growth=float(worst),
        best_case_growth=float(best),
        p_lo=float(p_lo),
        p_hi=float(p_hi),
        n_iterations=int(n_iterations),
    )


def max_regret_kelly_fraction(
    p: float,
    odds: float,
    p_uncertainty: float = 0.05,
    n_iterations: int = 100,
) -> RobustKellyResult:
    """Minimiza el máximo arrepentimiento relativo sobre p en [p_lo, p_hi].

    Para cada p plausible, el arrepentimiento es growth(p, f*(p)) - growth(p, f),
    donde f*(p) es el Kelly óptimo para ese p. La solución equilibra el coste de
    ser conservador cuando p es alto con el coste de ser agresivo cuando p es bajo.
    """
    p_lo = max(0.01, p - p_uncertainty)
    p_hi = min(0.99, p + p_uncertainty)
    b = odds - 1.0 if odds is not None else 0.0

    # Precompute best growth for endpoints (monotone in this 1D setting) and a grid.
    grid = [p_lo + (p_hi - p_lo) * i / 20 for i in range(21)]
    best = {pp: _log_growth(pp, _best_fraction_for_p(pp, b), b) for pp in grid}

    def max_regret(f: float) -> float:
        return max(best[pp] - _log_growth(pp, f, b) for pp in grid)

    # Ternary search on convex-ish regret curve.
    lo = 0.0
    hi = 1.0
    for _ in range(n_iterations):
        m1 = lo + (hi - lo) / 3.0
        m2 = hi - (hi - lo) / 3.0
        if max_regret(m1) > max_regret(m2):
            lo = m1
        else:
            hi = m2
    f_star = min(1.0, max(0.0, (lo + hi) / 2.0))
    if max_regret(f_star) >= max_regret(0.0) - 1e-12 and _best_fraction_for_p(p_lo, b) <= 0.0:
        f_star = 0.0

    standard = _best_fraction_for_p(p, b)
    worst = _log_growth(p_lo, f_star, b)
    best_case = _log_growth(p_hi, f_star, b)
    return RobustKellyResult(
        robust_fraction=float(f_star),
        standard_kelly=float(standard),
        worst_case_growth=float(worst),
        best_case_growth=float(best_case),
        p_lo=float(p_lo),
        p_hi=float(p_hi),
        n_iterations=int(n_iterations),
    )


def robust_kelly_stake(
    p: float,
    odds: float,
    bankroll: float,
    p_uncertainty: float = 0.05,
    kelly_fraction: float = 0.15,
    max_stake_pct: float = 0.03,
) -> float:
    res = robust_kelly_fraction(p, odds, p_uncertainty=p_uncertainty)
    stake = res.robust_fraction * kelly_fraction * bankroll
    cap = bankroll * max_stake_pct
    if stake > cap:
        stake = cap
    if stake < 0:
        stake = 0.0
    return float(stake)


# ---------------------------------------------------------------------------
# PAPER-0229 (arXiv:2302.13979v1) — Wasserstein-DRO robust Kelly comparator
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class WassersteinKellyResult:
    """Resultado del comparador Wasserstein-Kelly (ver ``wasserstein_kelly_result``)."""

    robust_fraction: float
    """Fracción Kelly sobre los retornos robustificados (media desplazada)."""
    classic_fraction: float
    """Fracción Kelly clásica sobre la muestra empírica, misma rejilla (epsilon=0)."""
    robust_log_growth: float
    """mean(log(1 + f·r_robust)) en ``robust_fraction`` (0 si f=0 o sin datos)."""
    empirical_mean: float
    """Media empírica de la muestra de entrada (0 si está vacía)."""
    robust_mean: float
    """``empirical_mean - epsilon * dispersion``."""
    dispersion: float
    """Desviación típica poblacional (ddof=0) de la muestra (0 si constante/vacía)."""
    epsilon: float
    """Radio de ambigüedad adimensional usado (en unidades de ``dispersion``)."""
    fmax: float
    """Cota superior de la rejilla de búsqueda de la fracción."""
    n_samples: int
    """Número de retornos finitos usados."""


def _validate_wasserstein_params(epsilon: float, fmax: float, n_grid: int) -> tuple[float, float, int]:
    epsilon = float(epsilon)
    fmax = float(fmax)
    n_grid = int(n_grid)
    if not math.isfinite(epsilon) or epsilon < 0.0:
        raise ValueError(f"epsilon debe ser finito y >= 0, recibido: {epsilon}")
    if not math.isfinite(fmax) or fmax <= 0.0:
        raise ValueError(f"fmax debe ser finito y > 0, recibido: {fmax}")
    if n_grid < 2:
        raise ValueError(f"n_grid debe ser >= 2, recibido: {n_grid}")
    return epsilon, fmax, n_grid


def _grid_best_fraction(
    values: np.ndarray,
    weights: np.ndarray,
    fmax: float,
    n_grid: int,
) -> tuple[float, float]:
    """``argmax_f sum(w * log(1 + f·values))`` en [0, fmax] por rejilla uniforme.

    Devuelve ``(0.0, 0.0)`` si ninguna f > 0 mejora el crecimiento nulo y
    descarta las f con ``1 + f·values <= 0`` (crecimiento -inf). En empates
    gana la f más pequeña (primera en la rejilla).
    """
    best_f = 0.0
    best_g = 0.0
    for f in np.linspace(0.0, fmax, n_grid)[1:]:
        wealth = 1.0 + f * values
        if np.any(wealth <= 0.0):
            continue
        growth = float(np.dot(weights, np.log(wealth)))
        if growth > best_g:
            best_f = float(f)
            best_g = growth
    return best_f, best_g


def wasserstein_kelly_result(
    returns: np.ndarray,
    epsilon: float = 0.5,
    fmax: float = 1.0,
    n_grid: int = 1001,
) -> WassersteinKellyResult:
    """Kelly robusto estilo Wasserstein-DRO sobre una muestra de retornos.

    Adaptación simplificada de Li (2023), *Wasserstein-Kelly Portfolios*
    (arXiv:2302.13979v1, PAPER-0229): en lugar del programa convexo DRO del
    paper, se toma una aproximación de traslación —la peor distribución
    plausible desplaza todos los retornos hacia abajo en
    ``epsilon * sigma`` (sigma = desviación típica empírica, es decir, un
    desplazamiento del orden del radio de la bola de Wasserstein)— y se
    calcula el Kelly log-óptimo sobre esa muestra robustificada por rejilla
    en ``[0, fmax]``. ``epsilon=0`` recupera exactamente el Kelly clásico
    empírico en la misma rejilla; a mayor ``epsilon``, menor o igual fracción.

    Es un comparador conservador de sizing, no un predictor: hay que
    validarlo out-of-sample (drawdown/crecimiento) frente al Kelly clásico
    antes de cualquier uso — conservative sizing comparator to validate
    OOS (drawdown/growth) before any use.

    Args:
        returns: Retornos netos por unidad apostada (p. ej. ``-1`` pérdida,
            ``+b`` ganancia). No finitos se descartan; vacío -> fracción 0.
        epsilon: Penalización de ambigüedad en unidades de sigma (>= 0).
        fmax: Fracción máxima buscada (> 0).
        n_grid: Puntos de la rejilla uniforme en ``[0, fmax]`` (>= 2).

    Returns:
        ``WassersteinKellyResult`` con la fracción robusta, la clásica
        (epsilon=0, misma rejilla) y los momentos usados.
    """
    epsilon, fmax, n_grid = _validate_wasserstein_params(epsilon, fmax, n_grid)
    samples = np.asarray(returns, dtype=float).ravel()
    samples = samples[np.isfinite(samples)]

    if samples.size == 0:
        return WassersteinKellyResult(
            robust_fraction=0.0,
            classic_fraction=0.0,
            robust_log_growth=0.0,
            empirical_mean=0.0,
            robust_mean=0.0,
            dispersion=0.0,
            epsilon=epsilon,
            fmax=fmax,
            n_samples=0,
        )

    empirical_mean = float(np.mean(samples))
    dispersion = float(np.std(samples))  # ddof=0: constante -> 0, sin penalización
    robust_mean = empirical_mean - epsilon * dispersion
    weights = np.full(samples.shape, 1.0 / samples.size)

    classic_fraction, _ = _grid_best_fraction(samples, weights, fmax, n_grid)
    robust_fraction, robust_log_growth = _grid_best_fraction(
        samples - epsilon * dispersion, weights, fmax, n_grid
    )

    return WassersteinKellyResult(
        robust_fraction=float(robust_fraction),
        classic_fraction=float(classic_fraction),
        robust_log_growth=float(robust_log_growth),
        empirical_mean=empirical_mean,
        robust_mean=float(robust_mean),
        dispersion=dispersion,
        epsilon=epsilon,
        fmax=fmax,
        n_samples=int(samples.size),
    )


def wasserstein_kelly_fraction(
    returns: np.ndarray,
    epsilon: float = 0.5,
    fmax: float = 1.0,
    n_grid: int = 1001,
) -> float:
    """Fracción Kelly robusta estilo Wasserstein (ver ``wasserstein_kelly_result``).

    Atajos: muestra vacía o sin edge (p. ej. todo pérdidas) -> ``0.0``;
    ``epsilon=0`` -> Kelly clásico empírico en la misma rejilla.
    """
    return wasserstein_kelly_result(
        returns, epsilon=epsilon, fmax=fmax, n_grid=n_grid
    ).robust_fraction


def wasserstein_kelly_from_win_loss(
    p_win: float,
    win_return: float,
    loss_return: float = -1.0,
    epsilon: float = 0.5,
    fmax: float = 1.0,
    n_grid: int = 1001,
) -> float:
    """Variante de dos resultados (win/loss) de ``wasserstein_kelly_fraction``.

    Misma penalización por traslación: la dispersión es la de la distribución
    de dos puntos, ``sqrt(p·(1-p)) * |win_return - loss_return|``, y el
    crecimiento es ``p·log(1+f·w') + (1-p)·log(1+f·l')`` sobre los valores
    robustificados ``w'``/``l'``. Con ``epsilon=0`` es el Kelly clásico de
    dos resultados. Sin edge -> ``0.0``.
    """
    epsilon, fmax, n_grid = _validate_wasserstein_params(epsilon, fmax, n_grid)
    p_win = float(p_win)
    win_return = float(win_return)
    loss_return = float(loss_return)
    if not (0.0 <= p_win <= 1.0):
        raise ValueError(f"p_win debe estar en [0, 1], recibido: {p_win}")
    if not (math.isfinite(win_return) and math.isfinite(loss_return)):
        raise ValueError("win_return y loss_return deben ser finitos")

    dispersion = math.sqrt(p_win * (1.0 - p_win)) * abs(win_return - loss_return)
    values = np.array(
        [win_return - epsilon * dispersion, loss_return - epsilon * dispersion]
    )
    weights = np.array([p_win, 1.0 - p_win])
    fraction, _ = _grid_best_fraction(values, weights, fmax, n_grid)
    return float(fraction)


# Alias con el orden de palabras habitual en el resto del módulo.
robust_wasserstein_kelly_fraction = wasserstein_kelly_fraction
wasserstein_robust_kelly_fraction = wasserstein_kelly_fraction
