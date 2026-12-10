"""Tests for EXAONE Finance attention-free TSFM surrogate."""

import numpy as np
import pandas as pd

from inversion.models.exaone_finance import EXAONEFinance


def _df(n=120, seed=5):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    a = 100 + np.cumsum(rng.normal(0, 1, n))
    b = 50 + np.cumsum(rng.normal(0, 0.5, n))
    return pd.DataFrame({"A": a, "B": b}, index=idx)


def test_fit_predict():
    df = _df()
    m = EXAONEFinance(seq_len=15, hidden=(16, 8), random_state=0)
    m.fit(df, target_col="A")
    pred = m.predict(df)
    assert np.isfinite(pred)


def test_predict_series_length():
    df = _df()
    m = EXAONEFinance(seq_len=15, hidden=(16, 8), random_state=0)
    m.fit(df, target_col="A")
    s = m.predict_series(df)
    assert len(s) == len(df)
    assert s.notna().sum() > 0


def test_mask_augmentation_runs():
    df = _df(80)
    m = EXAONEFinance(seq_len=10, hidden=(8,), mask_prob=1.0, random_state=1)
    m.fit(df, target_col="B")
    pred = m.predict(df)
    assert np.isfinite(pred)


def test_default_target():
    df = _df()
    m = EXAONEFinance(seq_len=15, hidden=(8,), random_state=2)
    m.fit(df)
    pred = m.predict(df)
    assert np.isfinite(pred)
