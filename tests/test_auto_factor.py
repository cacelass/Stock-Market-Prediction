"""Tests para inversion.features.auto_factor (paper 2008.06225)."""

import numpy as np
import pandas as pd
import pytest

from inversion.features.auto_factor import AutoFactorConstructor, build_base_features


def _ohlcv(n=200, seed=0):
    rng = np.random.default_rng(seed)
    close = 100 * np.cumprod(1 + rng.normal(0, 0.01, size=n))
    df = pd.DataFrame(
        {
            "open": close * (1 + rng.normal(0, 0.001, size=n)),
            "high": close * (1 + abs(rng.normal(0, 0.005, size=n))),
            "low": close * (1 - abs(rng.normal(0, 0.005, size=n))),
            "close": close,
            "volume": rng.integers(1e5, 1e6, size=n),
        },
        index=pd.date_range("2020-01-01", periods=n, freq="B"),
    )
    return df


def test_build_base_features():
    df = _ohlcv(50)
    base = build_base_features(df)
    assert "close" in base.columns
    assert "ret1" in base.columns


def test_fit_returns_candidates():
    df = _ohlcv(200)
    afc = AutoFactorConstructor(seed=1, n_candidates=20, forward_horizon=5)
    cands = afc.fit(df)
    assert isinstance(cands, list)
    assert len(cands) > 0
    assert all(np.isfinite(c.ic) for c in cands)


def test_sorted_by_ic():
    df = _ohlcv(200)
    afc = AutoFactorConstructor(seed=1, n_candidates=20)
    afc.fit(df)
    ics = [abs(c.ic) for c in afc.factors]
    assert ics == sorted(ics, reverse=True)


def test_top_and_transform():
    df = _ohlcv(200)
    afc = AutoFactorConstructor(seed=1, n_candidates=20)
    afc.fit(df)
    top = afc.top(5)
    assert len(top) <= 5
    tf = afc.transform(df, k=5)
    assert tf.shape[1] <= 5
    assert len(tf) == len(df)


def test_fit_requires_close():
    df = pd.DataFrame({"open": [1, 2, 3]})
    afc = AutoFactorConstructor(n_candidates=5)
    with pytest.raises(ValueError):
        afc.fit(df)
