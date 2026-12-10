"""Tests for walk-forward validation framework."""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from inversion.backtest.walk_forward_framework import summarize, walk_forward_validate


def _df(n=400, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    x1 = rng.normal(size=n)
    x2 = rng.normal(size=n)
    y = (x1 + 0.5 * x2 > 0).astype(int)
    return pd.DataFrame({"x1": x1, "x2": x2, "y": y}, index=idx)


def test_walk_forward_runs():
    df = _df()
    def factory():
        return RandomForestClassifier(n_estimators=20, random_state=0)
    res = walk_forward_validate(df, ["x1", "x2"], "y", factory, train_size=100, test_size=30, step_size=30, embargo=5)
    assert isinstance(res, pd.DataFrame)
    assert len(res) > 0
    assert "accuracy" in res.columns
    assert "cost" in res.columns


def test_no_overlap_embargo():
    df = _df()
    def factory():
        return RandomForestClassifier(n_estimators=10, random_state=0)
    res = walk_forward_validate(df, ["x1", "x2"], "y", factory, train_size=100, test_size=30, step_size=30, embargo=5)
    # train_end + embargo <= test_start
    for _, r in res.iterrows():
        assert (pd.Timestamp(r["test_start"]) - pd.Timestamp(r["train_end"])).days >= 5


def test_summarize():
    df = _df()
    def factory():
        return RandomForestClassifier(n_estimators=10, random_state=0)
    res = walk_forward_validate(df, ["x1", "x2"], "y", factory, train_size=100, test_size=30, step_size=30)
    s = summarize(res)
    assert "n_periods" in s
    assert s["n_periods"] == len(res)


def test_empty_result():
    df = _df(50)
    def factory():
        return RandomForestClassifier(n_estimators=5, random_state=0)
    res = walk_forward_validate(df, ["x1", "x2"], "y", factory, train_size=100, test_size=30, step_size=30)
    assert res.empty or len(res) == 0
    s = summarize(res)
    assert s["n_periods"] == 0
