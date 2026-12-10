"""Tests para inversion.regime.temporal_clustering (paper 1508.04900)."""

import numpy as np
import pandas as pd
import pytest

from inversion.regime.temporal_clustering import (
    TemporalMarketStateClusterer,
    rolling_correlation_vectors,
)


def _returns(n=120, assets=4, seed=0):
    rng = np.random.default_rng(seed)
    data = rng.normal(0, 0.01, size=(n, assets))
    # inject regime shift halfway
    data[n // 2 :] *= 3
    cols = [f"A{i}" for i in range(assets)]
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    return pd.DataFrame(data, index=idx, columns=cols)


def test_rolling_corr_shape():
    r = _returns(60, 3)
    v = rolling_correlation_vectors(r, window=10)
    assert v.shape[1] == 3  # 3 pairs
    assert v.iloc[:9].isna().all().all()
    assert not v.iloc[9:].isna().all().all()


def test_fit_predict():
    r = _returns(120, 4)
    cl = TemporalMarketStateClusterer(n_states=3, window=15, random_state=1)
    cl.fit(r)
    labels = cl.predict(r)
    assert labels.dropna().nunique() <= 3
    assert len(labels.dropna()) == len(r) - 14


def test_signatures():
    r = _returns(120, 4)
    cl = TemporalMarketStateClusterer(n_states=3, window=15, random_state=1)
    cl.fit(r)
    sigs = cl.state_signatures()
    assert len(sigs) == 3
    assert all(len(v) == 6 for v in sigs.values())


def test_detect_state():
    r = _returns(120, 4)
    cl = TemporalMarketStateClusterer(n_states=3, window=15, random_state=1)
    cl.fit(r)
    vec = np.zeros(6)
    st = cl.detect_state(vec)
    assert isinstance(st, int)


def test_transform_features():
    r = _returns(120, 4)
    cl = TemporalMarketStateClusterer(n_states=3, window=15, random_state=1)
    cl.fit(r)
    f = cl.transform_to_features(r)
    assert "market_state" in f.columns
    assert "state_distance" in f.columns


def test_not_fitted_raises():
    cl = TemporalMarketStateClusterer()
    with pytest.raises(RuntimeError):
        cl.predict(_returns(60, 3))
