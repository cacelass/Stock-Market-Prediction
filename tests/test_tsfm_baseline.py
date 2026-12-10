"""Tests for TSFM-style baseline."""

import numpy as np
import pandas as pd

from inversion.models.tsfm_baseline import TSFMBaseline, tsfm_features


def test_tsfm_features_shape():
    idx = pd.date_range("2020-01-01", periods=40, freq="B")
    s = pd.Series(np.arange(40, dtype=float), index=idx)
    f = tsfm_features(s)
    assert "lag_1" in f.columns
    assert "roll_mean_7" in f.columns
    assert f.shape[0] == 40


def test_fit_predict():
    idx = pd.date_range("2020-01-01", periods=50, freq="B")
    s = pd.Series(100 + np.arange(50, dtype=float), index=idx)
    m = TSFMBaseline(season=7, blend=0.5)
    m.fit(s)
    pred = m.predict(horizon=5)
    assert pred.shape == (5,)
    assert np.all(np.isfinite(pred))


def test_predict_series_length():
    idx = pd.date_range("2020-01-01", periods=30, freq="B")
    s = pd.Series(np.sin(np.arange(30)) + 100, index=idx)
    m = TSFMBaseline(season=7)
    out = m.predict_series(s)
    assert len(out) == len(s)
    assert out.notna().all()


def test_empty_history():
    m = TSFMBaseline()
    pred = m.predict(horizon=3)
    assert pred.shape == (3,)
    assert np.all(pred == 0)
