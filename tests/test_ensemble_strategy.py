"""Tests for ensemble trading strategy."""

import numpy as np
import pandas as pd

from inversion.trading.ensemble_strategy import (
    EnsembleTrader,
    mean_reversion_signal,
    ml_signal,
    momentum_signal,
)


def _prices(n=60, seed=2):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=idx)


def test_momentum_signal_values():
    p = _prices()
    s = momentum_signal(p)
    assert set(s.dropna().unique()).issubset({-1, 0, 1})


def test_mean_reversion_signal_values():
    p = _prices()
    s = mean_reversion_signal(p)
    assert set(s.dropna().unique()).issubset({-1, 0, 1})


def test_ml_signal():
    idx = pd.date_range("2020-01-01", periods=5, freq="B")
    proba = pd.Series([0.8, 0.5, 0.2, 0.7, 0.3], index=idx)
    s = ml_signal(proba)
    assert list(s) == [1, 0, -1, 1, -1]


def test_ensemble_act():
    p = _prices()
    tr = EnsembleTrader()
    tr.add_strategy("mom", momentum_signal, 1.0)
    tr.add_strategy("mr", mean_reversion_signal, 1.0)
    tr.fit(p)
    act = tr.act(p)
    assert len(act) == len(p)
    assert set(act.unique()).issubset({-1, 0, 1})


def test_ensemble_with_ml():
    p = _prices()
    idx = p.index
    rng = np.random.default_rng(0)
    proba = pd.Series(rng.random(len(p)), index=idx)
    tr = EnsembleTrader()
    tr.add_strategy("mom", momentum_signal, 1.0)
    tr.add_strategy("ml", ml_signal, 1.0)
    act = tr.act(p, proba=proba)
    assert len(act) == len(p)


def test_batch_act():
    p1 = _prices(40, 1)
    p2 = _prices(40, 2)
    tr = EnsembleTrader()
    tr.add_strategy("mom", momentum_signal, 1.0)
    out = tr.batch_act({"A": p1, "B": p2})
    assert set(out.keys()) == {"A", "B"}
    assert len(out["A"]) == len(p1)
