"""Kelly robusto frente a incertidumbre en la probabilidad estimada.

Optimiza el crecimiento esperado considerando un conjunto de probabilidades
plausibles alrededor de la estimación del modelo:

    max_f  min_{p in P}  E_p[log(1 + f*R)]

con P = [p_lo, p_hi] y R = odds - 1 si gana, -1 si pierde.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

__all__ = [
    "RobustKellyResult",
    "robust_kelly_fraction",
    "max_regret_kelly_fraction",
    "robust_kelly_stake",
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
