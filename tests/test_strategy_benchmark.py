"""Tests para inversion.evaluation.strategy_benchmark (paper 2208.07168)."""

import numpy as np
import pandas as pd
import pytest

from inversion.evaluation.strategy_benchmark import (
    phase_metrics,
    summarize_by_phase,
    trading_returns,
    volatility_phases,
)


def _data(n=120, seed=0):
    rng = np.random.default_rng(seed)
    prices = 100 * np.cumprod(1 + rng.normal(0, 0.01, size=n))
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    prices = pd.Series(prices, index=idx)
    returns = prices.pct_change().fillna(0)
    y = (returns.shift(-1) > 0).astype(int)
    preds = {
        "m1": pd.Series(rng.random(n), index=idx),
        "m2": pd.Series(rng.random(n), index=idx),
    }
    return prices, returns, y, preds


def test_volatility_phases():
    prices, returns, y, preds = _data()
    ph = volatility_phases(returns)
    assert set(ph.dropna().unique()).issubset({"high", "low"})
    assert len(ph) == len(returns)


def test_phase_metrics():
    prices, returns, y, preds = _data()
    ph = volatility_phases(returns)
    df = phase_metrics(y, preds, ph)
    assert "strategy" in df.columns
    assert "phase" in df.columns
    assert "accuracy" in df.columns
    assert len(df) == 3 * 2  # 2 strategies * 3 phases? high/low/all = 3 each -> 6
    assert len(df) == 6


def test_trading_returns():
    prices, returns, y, preds = _data()
    sig = pd.Series(np.where(preds["m1"] >= 0.5, 1, -1), index=prices.index)
    tr = trading_returns(prices, sig)
    assert len(tr) == len(prices)
    assert np.all(np.isfinite(tr))


def test_summarize_by_phase():
    prices, returns, y, preds = _data()
    ph = volatility_phases(returns)
    sig1 = pd.Series(np.where(preds["m1"] >= 0.5, 1, -1), index=prices.index)
    r1 = trading_returns(prices, sig1)
    df = summarize_by_phase({"m1": r1}, ph)
    assert "sharpe" in df.columns
    assert len(df) > 0
