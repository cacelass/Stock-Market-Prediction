"""fin_guided_portfolio.py — Financially guided portfolio optimization (paper 2605.28853).

End-to-end portfolio weight optimization using differentiable surrogates of
financial metrics (Sharpe, Omega, CVaR, risk parity) via scipy SLSQP.
No deep learning dependency.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def _portfolio_returns(weights: np.ndarray, R: np.ndarray) -> np.ndarray:
    return R @ weights


def sharpe_ratio(weights, R, rf=0.0):
    pr = _portfolio_returns(weights, R)
    excess = pr - rf
    sd = pr.std(ddof=1)
    if sd == 0:
        return 0.0
    return float(excess.mean() / sd * np.sqrt(252))


def omega_ratio(weights, R, threshold: float = 0.0):
    pr = _portfolio_returns(weights, R)
    gains = np.sum(np.maximum(pr - threshold, 0))
    losses = np.sum(np.maximum(threshold - pr, 0))
    if losses == 0:
        return float("inf")
    return float(gains / losses)


def cvar(weights, R, alpha: float = 0.05):
    pr = _portfolio_returns(weights, R)
    q = np.quantile(pr, alpha)
    tail = pr[pr <= q]
    if len(tail) == 0:
        return 0.0
    return float(-tail.mean())


def risk_parity_penalty(weights, R):
    # variance contribution dispersion
    cov = np.cov(R, rowvar=False)
    port_var = weights @ cov @ weights
    if port_var <= 0:
        return 0.0
    mrc = cov @ weights
    rc = weights * mrc
    target = port_var / len(weights)
    return float(np.sum((rc - target) ** 2))


def optimize_portfolio(
    returns: pd.DataFrame,
    objective: str = "sharpe",
    constraints: Optional[list] = None,
    bounds: Optional[list] = None,
    max_iter: int = 500,
    transaction_cost: float = 0.0,
    prev_weights: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Optimize portfolio weights. returns: DataFrame (T x N) of asset returns."""
    R = returns.values.astype(float)
    n = R.shape[1]
    if bounds is None:
        bounds = [(0.0, 1.0)] * n
    if constraints is None:
        constraints = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]

    def neg_obj(w):
        w = np.clip(w, 0, None)
        s = w.sum()
        if s > 0:
            w = w / s
        if objective == "sharpe":
            base = -sharpe_ratio(w, R)
        elif objective == "omega":
            base = -omega_ratio(w, R)
        elif objective == "min_cvar":
            base = cvar(w, R)
        elif objective == "risk_parity":
            base = risk_parity_penalty(w, R)
        else:
            base = -sharpe_ratio(w, R)
        # transaction cost penalty
        if transaction_cost > 0 and prev_weights is not None:
            base += transaction_cost * np.sum(np.abs(w - prev_weights))
        return base

    x0 = np.ones(n) / n
    res = minimize(neg_obj, x0, method="SLSQP", bounds=bounds, constraints=constraints, options={"maxiter": max_iter})
    w = np.clip(res.x, 0, None)
    s = w.sum()
    if s > 0:
        w = w / s
    return w


def portfolio_metrics(weights: np.ndarray, returns: pd.DataFrame) -> dict:
    R = returns.values.astype(float)
    pr = _portfolio_returns(weights, R)
    return {
        "sharpe": sharpe_ratio(weights, R),
        "omega": omega_ratio(weights, R),
        "cvar": cvar(weights, R),
        "risk_parity_penalty": risk_parity_penalty(weights, R),
        "mean_return": float(pr.mean()),
        "volatility": float(pr.std(ddof=1)),
    }


__all__ = ["optimize_portfolio", "portfolio_metrics", "sharpe_ratio", "omega_ratio", "cvar", "risk_parity_penalty"]
