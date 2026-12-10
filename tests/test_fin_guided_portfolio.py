"""Tests for financially guided portfolio optimization."""

import numpy as np
import pandas as pd

from inversion.optimization.fin_guided_portfolio import (
    cvar,
    optimize_portfolio,
    portfolio_metrics,
    risk_parity_penalty,
    sharpe_ratio,
)


def _returns(n=252, seed=4):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    a = rng.normal(0.001, 0.02, n)
    b = rng.normal(0.0005, 0.01, n)
    c = rng.normal(0.0008, 0.015, n)
    return pd.DataFrame({"A": a, "B": b, "C": c}, index=idx)


def test_optimize_sharpe_sums_to_one():
    R = _returns()
    w = optimize_portfolio(R, objective="sharpe")
    assert w.shape == (3,)
    assert np.isclose(w.sum(), 1.0)
    assert (w >= -1e-9).all()


def test_optimize_omega():
    R = _returns()
    w = optimize_portfolio(R, objective="omega")
    assert np.isclose(w.sum(), 1.0)


def test_optimize_min_cvar():
    R = _returns()
    w = optimize_portfolio(R, objective="min_cvar")
    assert np.isclose(w.sum(), 1.0)


def test_risk_parity():
    R = _returns()
    w = optimize_portfolio(R, objective="risk_parity")
    assert np.isclose(w.sum(), 1.0)


def test_portfolio_metrics():
    R = _returns()
    w = optimize_portfolio(R, objective="sharpe")
    m = portfolio_metrics(w, R)
    assert "sharpe" in m
    assert "cvar" in m


def test_transaction_cost():
    R = _returns()
    w0 = np.array([0.5, 0.3, 0.2])
    w = optimize_portfolio(R, objective="sharpe", transaction_cost=0.01, prev_weights=w0)
    assert np.isclose(w.sum(), 1.0)
