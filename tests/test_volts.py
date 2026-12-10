"""Tests for VolTS volatility clustering + Granger causality."""

import numpy as np
import pandas as pd

from inversion.trading.volts import (
    cluster_volatility,
    granger_causality,
    granger_matrix,
    mean_volatility,
    rolling_volatility,
    significant_predictors,
    trend_signal,
)


def _prices(n=200, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    a = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    b = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.05, n)))
    return pd.DataFrame({"A": a, "B": b, "C": c}, index=idx)


def test_rolling_volatility_length():
    p = _prices()["A"]
    v = rolling_volatility(p, window=20)
    assert len(v) == len(p)
    assert v.iloc[:19].isna().all()


def test_mean_volatility_series():
    df = _prices()
    mv = mean_volatility(df)
    assert set(mv.index) == set(df.columns)
    assert (mv > 0).all()


def test_cluster_volatility_labels():
    df = _prices()
    cl = cluster_volatility(df, n_clusters=2)
    assert len(cl) == df.shape[1]
    assert set(cl.unique()).issubset({0, 1})


def test_granger_causality_returns_tuple():
    rng = np.random.default_rng(1)
    n = 300
    x = pd.Series(rng.normal(size=n))
    y = pd.Series(np.roll(x.values, 1) + rng.normal(scale=0.1, size=n))  # y lags x
    F, p = granger_causality(x, y, max_lag=3)
    assert isinstance(F, float)
    assert 0.0 <= p <= 1.0


def test_granger_matrix_shape():
    df = _prices()
    gm = granger_matrix({c: df[c] for c in df.columns}, max_lag=3)
    assert gm.shape == (3, 3)


def test_significant_predictors_dict():
    df = _prices()
    gm = granger_matrix({c: df[c] for c in df.columns}, max_lag=3)
    sp = significant_predictors(gm)
    assert set(sp.keys()) == set(df.columns)


def test_trend_signal_values():
    idx = pd.date_range("2020-01-01", periods=5, freq="B")
    pred = pd.Series([100, 101, 100, 99, 100], index=idx, dtype=float)
    target = pd.Series([50, 51, 50, 49, 50], index=idx, dtype=float)
    sig = trend_signal(pred, target)
    assert set(sig.unique()).issubset({-1, 0, 1})
    assert len(sig) == 5
