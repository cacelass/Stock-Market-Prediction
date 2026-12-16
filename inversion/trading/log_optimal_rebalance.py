"""log_optimal_rebalance.py - opt-in log-optimal portfolio with rebalance costs.

Derived from arXiv:2301.02754v1 (Hsieh & Wong, "On Frequency-Based Optimal
Portfolio with Transaction Costs"; paper note:
``docs/knowledge/papers/2301.02754v1.md``).

The paper proves the frequency-dependent log-optimal portfolio problem with
proportional transaction costs is a concave program, gives a dominance
theorem, warns that costs can drive the wealth to bankruptcy, and runs the
optimiser online on a sliding window. This module adapts that in numpy only:

- ``dominant_asset``: the dominance check.
- ``log_optimal_weights``: maximise expected log growth on the long-only
  simplex, optionally minus a linear turnover penalty, by pairwise coordinate
  ascent with golden-section line search.
- ``rebalance_frequency_path``: sliding-window online trading that
  re-optimises only every ``every`` rows and charges ``cost_rate x |dw|``.

**Opt-in**: nothing in this project imports it (same spirit as
``inversion/trading/topk_strategy.py``).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

__all__ = [
    "FrequencyRebalanceResult",
    "dominant_asset",
    "growth_rate",
    "log_optimal_weights",
    "rebalance_frequency_path",
    "turnover",
    "turnover_cost",
]


def _as_returns(returns: np.ndarray) -> np.ndarray:
    """Validate a (rows x assets) simple-return matrix."""
    arr = np.asarray(returns, dtype=float)
    if arr.ndim != 2:
        raise ValueError(f"returns must be 2-D (rows x assets), got {arr.ndim}-D")
    if arr.shape[0] < 1 or arr.shape[1] < 1:
        raise ValueError("returns needs at least one row and one asset")
    if not np.all(np.isfinite(arr)):
        raise ValueError("returns must be finite")
    if np.any(arr <= -1.0):
        raise ValueError("returns must be > -1 (a 100 % loss makes log growth undefined)")
    return arr


def _as_weights(weights: np.ndarray, n_assets: int, name: str = "weights") -> np.ndarray:
    """Validate long-only weights that sum to 1."""
    arr = np.asarray(weights, dtype=float)
    if arr.shape != (n_assets,):
        raise ValueError(f"{name} must have shape ({n_assets},), got {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} must be finite")
    if np.any(arr < 0.0):
        raise ValueError(f"{name} must be >= 0")
    if not math.isclose(float(arr.sum()), 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise ValueError(f"{name} must sum to 1, got {float(arr.sum())}")
    return arr


def growth_rate(weights: np.ndarray, returns: np.ndarray) -> float:
    """Expected log growth ``mean(log(1 + returns @ weights))``."""
    r = _as_returns(returns)
    w = _as_weights(weights, r.shape[1])
    return float(np.mean(np.log1p(r @ w)))


def turnover(prev_weights: np.ndarray, new_weights: np.ndarray) -> float:
    """Traded notional ``sum |new - prev|`` (1.0 = one full portfolio side)."""
    prev = np.asarray(prev_weights, dtype=float)
    new = np.asarray(new_weights, dtype=float)
    if prev.shape != new.shape:
        raise ValueError(f"weights must have the same shape, got {prev.shape} and {new.shape}")
    return float(np.abs(new - prev).sum())


def turnover_cost(prev_weights: np.ndarray, new_weights: np.ndarray, cost_rate: float) -> float:
    """Proportional transaction cost ``cost_rate x turnover``."""
    if cost_rate < 0.0:
        raise ValueError(f"cost_rate must be >= 0, got {cost_rate}")
    return float(cost_rate * turnover(prev_weights, new_weights))


def dominant_asset(returns: np.ndarray) -> int | None:
    """Index of an asset that dominates every other, else ``None``.

    Asset ``j`` dominates when ``r[t, j] >= r[t, k]`` for every row and every
    other asset ``k``, with a strict inequality somewhere. The paper's
    dominance theorem says that with no costs the log-optimal portfolio is
    100 % in a dominating asset.
    """
    r = _as_returns(returns)
    for j in range(r.shape[1]):
        others = np.delete(r, j, axis=1)
        if others.shape[1] == 0:
            continue
        column = r[:, [j]]
        if bool(np.all(column >= others)) and bool(np.any(column > others)):
            return j
    return None


def _maximize_line(
    f: Callable[[float], float],
    lo: float,
    hi: float,
    current: float,
    tol: float,
    max_iter: int,
) -> float:
    """Maximise a concave 1-D function on [lo, hi] by golden-section search.

    Ties keep ``current`` so a flat objective does not drift the weights.
    """
    if hi <= lo:
        return lo
    invphi = (math.sqrt(5.0) - 1.0) / 2.0
    a, b = float(lo), float(hi)
    c = b - invphi * (b - a)
    d = a + invphi * (b - a)
    fc, fd = f(c), f(d)
    for _ in range(max_iter):
        if b - a <= tol:
            break
        if fc < fd:
            a, c, fc = c, d, fd
            d = a + invphi * (b - a)
            fd = f(d)
        else:
            b, d, fd = d, c, fc
            c = b - invphi * (b - a)
            fc = f(c)
    mid = 0.5 * (a + b)
    candidates = [
        (float(current), f(current)),
        (float(lo), f(lo)),
        (float(hi), f(hi)),
        (mid, f(mid)),
    ]
    best_x, best_v = candidates[0]
    for x, v in candidates[1:]:
        if v > best_v + 1e-15:
            best_x, best_v = x, v
    return best_x


def log_optimal_weights(
    returns: np.ndarray,
    prev_weights: np.ndarray | None = None,
    cost_rate: float = 0.0,
    tol: float = 1e-10,
    max_iter: int = 100,
) -> np.ndarray:
    """Maximise ``growth_rate(w) - cost_rate * turnover(prev, w)`` on the simplex.

    The objective is concave (log is concave, the turnover penalty is
    concave), so pairwise coordinate ascent with an exact line search
    converges to the global optimum up to ``tol``.

    Args:
        returns: (rows x assets) simple returns.
        prev_weights: anchor for the turnover penalty; ``None`` means the
            uniform portfolio (and the search warm-starts there too).
        cost_rate: cost per unit of traded notional (15 bps = 0.0015).
        tol: convergence tolerance on the weights.
        max_iter: maximum coordinate-ascent sweeps.

    Returns:
        Long-only weights summing to 1.

    Raises:
        ValueError: on invalid returns, weights or ``cost_rate``.
    """
    r = _as_returns(returns)
    n_assets = r.shape[1]
    if cost_rate < 0.0:
        raise ValueError(f"cost_rate must be >= 0, got {cost_rate}")
    if prev_weights is None:
        prev = np.full(n_assets, 1.0 / n_assets)
        w = prev.copy()
    else:
        prev = _as_weights(prev_weights, n_assets, name="prev_weights")
        w = prev.copy()

    def objective(x: np.ndarray) -> float:
        return float(np.mean(np.log1p(r @ x))) - cost_rate * float(np.abs(x - prev).sum())

    for _ in range(max_iter):
        max_delta = 0.0
        for i in range(n_assets):
            for j in range(i + 1, n_assets):
                total = w[i] + w[j]

                def line(x: float, i: int = i, j: int = j, total: float = total) -> float:
                    candidate = w.copy()
                    candidate[i] = x
                    candidate[j] = total - x
                    return objective(candidate)

                x_new = _maximize_line(line, 0.0, total, current=w[i], tol=tol, max_iter=200)
                max_delta = max(max_delta, abs(x_new - w[i]))
                w[i] = x_new
                w[j] = total - x_new
        if max_delta < tol:
            break
    return w


@dataclass(frozen=True)
class FrequencyRebalanceResult:
    """Output of :func:`rebalance_frequency_path`.

    Attributes:
        equity: wealth path, length ``T + 1``, starting at 1.0.
        weights: (T x n) weights held during each row.
        turnover: (T,) traded notional charged at the start of each row.
        cost: (T,) cost fraction charged, ``cost_rate * turnover``.
        n_rebalances: number of rows where the optimiser was re-run.
        total_cost: sum of ``cost``.
    """

    equity: np.ndarray
    weights: np.ndarray
    turnover: np.ndarray
    cost: np.ndarray
    n_rebalances: int
    total_cost: float


def rebalance_frequency_path(
    returns: np.ndarray,
    window: int = 60,
    every: int = 5,
    cost_rate: float = 0.0,
    initial_weights: np.ndarray | None = None,
) -> FrequencyRebalanceResult:
    """Sliding-window log-optimal trading, re-optimising every ``every`` rows.

    At row ``t`` the weights in force earn ``returns[t]``. A rebalance happens
    only when ``t >= window`` and ``(t - window) % every == 0``: the optimiser
    then sees ``returns[t-window:t]`` only (no lookahead) and is anchored at
    the drifted weights, so the turnover penalty is cost-aware. Costs are
    charged before the row's return::

        equity[t+1] = equity[t] * (1 - cost_rate * turnover[t])
                      * (1 + weights[t] @ returns[t])

    Weights drift with the market between rebalances. As the paper notes,
    costs can bankrupt the portfolio; here a cost fraction >= 1 raises
    instead of silently compounding negative equity.

    Args:
        returns: (T x assets) simple returns.
        window: rows of past data the optimiser sees (>= 1).
        every: rows between rebalances (>= 1).
        cost_rate: cost per unit of traded notional (>= 0).
        initial_weights: weights held before the first rebalance; uniform if
            ``None``.

    Returns:
        The :class:`FrequencyRebalanceResult`.

    Raises:
        ValueError: on invalid returns/weights, ``window < 1``, ``every < 1``,
            negative ``cost_rate``, or a rebalance cost >= 100 % of wealth.
    """
    r = _as_returns(returns)
    n_rows, n_assets = r.shape
    if window < 1:
        raise ValueError(f"window must be >= 1, got {window}")
    if every < 1:
        raise ValueError(f"every must be >= 1, got {every}")
    if cost_rate < 0.0:
        raise ValueError(f"cost_rate must be >= 0, got {cost_rate}")
    if initial_weights is None:
        w = np.full(n_assets, 1.0 / n_assets)
    else:
        w = _as_weights(initial_weights, n_assets, name="initial_weights").copy()

    equity = np.empty(n_rows + 1)
    equity[0] = 1.0
    weights_hist = np.empty((n_rows, n_assets))
    turnover_hist = np.zeros(n_rows)
    cost_hist = np.zeros(n_rows)
    n_rebalances = 0
    for t in range(n_rows):
        if t >= window and (t - window) % every == 0:
            target = log_optimal_weights(r[t - window : t], prev_weights=w, cost_rate=cost_rate)
            turnover_hist[t] = turnover(w, target)
            cost_hist[t] = cost_rate * turnover_hist[t]
            if cost_hist[t] >= 1.0:
                raise ValueError(f"cost {cost_hist[t]} at row {t} would bankrupt the portfolio")
            w = target
            n_rebalances += 1
        weights_hist[t] = w
        equity[t + 1] = equity[t] * (1.0 - cost_hist[t]) * (1.0 + float(w @ r[t]))
        if t + 1 < n_rows:
            grown = w * (1.0 + r[t])
            w = grown / grown.sum()
    return FrequencyRebalanceResult(
        equity=equity,
        weights=weights_hist,
        turnover=turnover_hist,
        cost=cost_hist,
        n_rebalances=n_rebalances,
        total_cost=float(cost_hist.sum()),
    )
