"""Kelly robusto frente a incertidumbre en la probabilidad estimada.

Optimiza el crecimiento esperado considerando un conjunto de probabilidades
plausibles alrededor de la estimación del modelo:

    max_f  min_{p in P}  E_p[log(1 + f*R)]

con P = [p_lo, p_hi] y R = odds - 1 si gana, -1 si pierde.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

__all__ = ["RobustKellyResult", "robust_kelly_fraction", "robust_kelly_stake"]


@dataclass(frozen=True)
class RobustKellyResult:
    robust_fraction: float
    standard_kelly: float
    worst_case_growth: float
    best_case_growth: float
    p_lo: float
    p_hi: float
    n_iterations: int


def robust_kelly_fraction(
    p: float,
    odds: float,
    p_uncertainty: float = 0.05,
    n_iterations: int = 100,
) -> RobustKellyResult:
    p_lo = max(0.01, p - p_uncertainty)
    p_hi = min(0.99, p + p_uncertainty)

    b = odds - 1.0 if odds is not None else 0.0

    def growth(f: float) -> float:
        # Worst case: p = p_lo (lowest win prob → highest loss prob)
        win_prob = p_lo
        loss_prob = 1.0 - p_lo
        win_term = 1.0 + f * b
        loss_term = 1.0 - f
        if win_term <= 0 or loss_term <= 0:
            return float("-inf")
        try:
            return win_prob * math.log(win_term) + loss_prob * math.log(loss_term)
        except ValueError:
            return float("-inf")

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
    if b > 0:
        standard = (p * b - (1.0 - p)) / b
    else:
        standard = 0.0
    standard = min(1.0, max(0.0, standard))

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
