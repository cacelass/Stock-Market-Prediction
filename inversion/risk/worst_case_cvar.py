"""worst_case_cvar.py - opt-in worst-case CVaR sizing with a reward-penalty.

Derived from arXiv:2610.09246v1 (Cai, Mao & Song, "Conditional value-at-risk
under reward-penalty mechanism with applications to robust portfolio
management"; paper note: ``docs/knowledge/papers/2610.09246v1.md``).

The paper derives closed-form worst-case CVaR for mean-covariance distribution
sets and uses it to build robust portfolio allocations that balance portfolio
loss against its associated downside risk. This module adapts those two
primitives in numpy only:

- ``worst_case_cvar``: distribution-free upper bound of CVaR for a loss with
  mean ``mu`` and standard deviation ``sigma``,
  ``mu + sigma * sqrt((1 - tail) / tail)``.
- ``min_worst_case_cvar``: exhaustive search over the long-only simplex of the
  reward-penalty objective
  ``worst_case_cvar(loss) + penalty * downside(loss) - reward * mean_return``.

It is not the paper's general closed form (that assumes specific
mean-covariance sets and a portfolio-loss formulation) and it is **opt-in**:
nothing in this project imports it. Research helper in the same spirit as
``inversion/trading/topk_strategy.py``.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

__all__ = [
    "WorstCaseAllocation",
    "min_worst_case_cvar",
    "worst_case_cvar",
]


def worst_case_cvar(mean_loss: float, std_loss: float, tail: float = 0.05) -> float:
    """Worst-case CVaR of a loss over every distribution with this mean/std.

    For a loss ``L`` with ``E[L] = mean_loss`` and ``Std[L] = std_loss``,
    ``sup CVaR_tail(L) = mean_loss + std_loss * sqrt((1 - tail) / tail)``,
    the standard tight mean-variance worst-case bound.

    Args:
        mean_loss: expected loss (positive = loss).
        std_loss: standard deviation of the loss, must be >= 0.
        tail: tail probability in (0, 1); ``0.05`` = 95 % CVaR.

    Returns:
        The worst-case CVaR bound.

    Raises:
        ValueError: on ``tail`` outside (0, 1) or negative ``std_loss``.
    """
    if not 0.0 < tail < 1.0:
        raise ValueError(f"tail must be in (0, 1), got {tail}")
    if std_loss < 0.0:
        raise ValueError(f"std_loss must be >= 0, got {std_loss}")
    return float(mean_loss + std_loss * math.sqrt((1.0 - tail) / tail))


@dataclass(frozen=True)
class WorstCaseAllocation:
    """One allocation returned by :func:`min_worst_case_cvar`.

    Attributes:
        weights: long-only weights over the assets, sum 1.
        objective: ``worst_case_cvar + penalty * downside_risk
            - reward * expected_return`` (minimised).
        worst_case_cvar: worst-case CVaR of the portfolio loss.
        downside_risk: root mean square of the loss excess over its mean
            (loss-side semi-deviation).
        expected_return: mean portfolio return over the scenarios.
        tail: tail probability used.
    """

    weights: np.ndarray
    objective: float
    worst_case_cvar: float
    downside_risk: float
    expected_return: float
    tail: float


def _simplex_grid(n_assets: int, steps: int, max_steps: int) -> Iterator[tuple[int, ...]]:
    """Long-only weight compositions in ``steps`` units, lexicographic order."""
    if n_assets == 1:
        if steps <= max_steps:
            yield (steps,)
        return
    for first in range(min(steps, max_steps) + 1):
        for rest in _simplex_grid(n_assets - 1, steps - first, max_steps):
            yield (first,) + rest


def _as_scenarios(scenario_returns: np.ndarray) -> np.ndarray:
    """Validate a (scenarios x assets) simple-return matrix."""
    arr = np.asarray(scenario_returns, dtype=float)
    if arr.ndim != 2:
        raise ValueError(f"scenario_returns must be 2-D (scenarios x assets), got {arr.ndim}-D")
    if arr.shape[0] < 1 or arr.shape[1] < 1:
        raise ValueError("scenario_returns needs at least one scenario and one asset")
    if not np.all(np.isfinite(arr)):
        raise ValueError("scenario_returns must be finite")
    return arr


def min_worst_case_cvar(
    scenario_returns: np.ndarray,
    tail: float = 0.05,
    reward: float = 1.0,
    penalty: float = 1.0,
    grid_step: float = 0.05,
    max_weight: float = 1.0,
) -> WorstCaseAllocation:
    """Minimise the reward-penalty worst-case CVaR over the long-only simplex.

    For each weight vector ``w`` on the simplex grid:

    ``loss = -(scenario_returns @ w)``, and the objective is
    ``worst_case_cvar(mean(loss), std(loss), tail)
    + penalty * downside(loss) - reward * mean(scenario_returns @ w)``.

    The search is exhaustive over all compositions of ``1 / grid_step`` with
    every weight <= ``max_weight``. Ties keep the first candidate in
    lexicographic order, so the result is deterministic.

    Args:
        scenario_returns: (scenarios x assets) simple returns per scenario.
        tail: tail probability passed to :func:`worst_case_cvar`.
        reward: weight of the expected-return reward term (>= 0 to reward).
        penalty: weight of the loss-downside penalty term.
        grid_step: weight increment; must divide 1 exactly (e.g. 0.05).
        max_weight: per-asset cap in [1/n_assets, 1].

    Returns:
        The best :class:`WorstCaseAllocation` found on the grid.

    Raises:
        ValueError: on invalid scenarios, ``grid_step`` that does not divide
            1, or ``max_weight`` outside [1/n_assets, 1].
    """
    returns = _as_scenarios(scenario_returns)
    n_assets = returns.shape[1]
    if not 0.0 < grid_step <= 1.0:
        raise ValueError(f"grid_step must be in (0, 1], got {grid_step}")
    steps = int(round(1.0 / grid_step))
    if steps < 1 or not math.isclose(steps * grid_step, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise ValueError(f"grid_step must divide 1 exactly, got {grid_step}")
    if not (1.0 / n_assets - 1e-12) <= max_weight <= 1.0:
        raise ValueError(f"max_weight must be in [1/{n_assets}, 1], got {max_weight}")
    # Validate the tail even if the grid were empty.
    worst_case_cvar(0.0, 0.0, tail=tail)
    max_steps = int(math.floor(max_weight / grid_step + 1e-9))

    best: WorstCaseAllocation | None = None
    for counts in _simplex_grid(n_assets, steps, max_steps):
        weights = np.asarray(counts, dtype=float) / steps
        portfolio = returns @ weights
        mean_return = float(np.mean(portfolio))
        std_return = float(np.std(portfolio))
        wc_cvar = worst_case_cvar(-mean_return, std_return, tail=tail)
        downside = float(np.sqrt(np.mean(np.maximum(mean_return - portfolio, 0.0) ** 2)))
        objective = wc_cvar + penalty * downside - reward * mean_return
        if best is None or objective < best.objective - 1e-15:
            best = WorstCaseAllocation(
                weights=weights,
                objective=objective,
                worst_case_cvar=wc_cvar,
                downside_risk=downside,
                expected_return=mean_return,
                tail=tail,
            )
    assert best is not None  # the grid always contains at least one candidate
    return best
