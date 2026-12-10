"""Tests para inversion.models.lstm_predictor (paper 2004.01497)."""

import numpy as np
import pytest

from inversion.models.lstm_predictor import LSTMPredictor


def _data(n=60, t=5, d=2, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, t, d))
    y = X[:, -1, 0] * 0.5 + rng.normal(0, 0.1, size=n)
    return X, y


def test_predict_shape():
    X, y = _data()
    m = LSTMPredictor(input_dim=2, hidden_dim=4, seed=1)
    preds = m.predict(X)
    assert preds.shape == (len(X),)


def test_fit_runs():
    X, y = _data(n=40)
    m = LSTMPredictor(input_dim=2, hidden_dim=4, seed=1)
    losses = m.fit(X, y, epochs=3, lr=0.01)
    assert len(losses) == 3
    assert all(np.isfinite(losses))


def test_single_sequence():
    m = LSTMPredictor(input_dim=2, hidden_dim=4, seed=1)
    X = np.random.default_rng(0).normal(size=(5, 2))
    p = m.predict(X)
    assert np.isscalar(p) or p.shape == (1,)


def test_forward_finite():
    m = LSTMPredictor(input_dim=2, hidden_dim=4, seed=1)
    X = np.random.default_rng(0).normal(size=(5, 2))
    assert np.isfinite(m.forward_sequence(X))
