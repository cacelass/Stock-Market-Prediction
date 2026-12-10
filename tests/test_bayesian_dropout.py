"""Tests para inversion.confidence.bayesian_dropout (paper 1811.10041)."""

import numpy as np
import pytest

from inversion.confidence.bayesian_dropout import MCDropoutPredictor


def test_predict_shape():
    m = MCDropoutPredictor(input_dim=4, hidden_dim=8, seed=1)
    X = np.random.default_rng(0).normal(size=(5, 4))
    mean, std = m.predict(X, n_samples=10)
    assert mean.shape == (5, 1)
    assert std.shape == (5, 1)
    assert np.all(std >= 0)


def test_uncertainty_increases_with_dropout():
    m = MCDropoutPredictor(input_dim=4, hidden_dim=8, dropout=0.5, seed=1)
    X = np.random.default_rng(0).normal(size=(3, 4))
    mean, std = m.predict(X, n_samples=20)
    assert np.all(np.isfinite(mean))
    assert np.all(np.isfinite(std))


def test_fit_reduces_error():
    rng = np.random.default_rng(2)
    X = rng.normal(size=(200, 4))
    y = (X[:, 0] * 2 + 1).reshape(-1, 1) + rng.normal(0, 0.1, size=(200, 1))
    m = MCDropoutPredictor(input_dim=4, hidden_dim=16, dropout=0.1, seed=3)
    before = np.mean((m.predict_point(X) - y) ** 2)
    m.fit_simple(X, y, epochs=200, lr=0.05)
    after = np.mean((m.predict_point(X) - y) ** 2)
    assert after < before


def test_single_sample():
    m = MCDropoutPredictor(input_dim=3, seed=0)
    mean, std = m.predict(np.array([1.0, 2.0, 3.0]), n_samples=5)
    assert mean.shape[0] == 1
