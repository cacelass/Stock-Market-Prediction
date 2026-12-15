"""Temporal-CV calibration for ``train_calibrated_rf``.

Regression tests for the flaw documented in
``docs/research/calibration_nested_ab_report.md``: the production
calibrator used sklearn's non-temporal ``cv=5`` (future leaks into
past on time-series data) and ignored its validation block entirely.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import TimeSeriesSplit

from inversion.models.train_model import train_calibrated_rf

_SMALL_PARAMS = {"n_estimators": 20, "max_depth": 4, "min_samples_leaf": 2}


def _ordered_xy(n: int, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    """Chronologically ordered synthetic data (index increases with time)."""
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, 5))
    y = (X[:, 0] + X[:, 1] > 0).astype(int)
    return X, y


def _fit(n_train: int = 200, n_val: int = 50, seed: int = 42):
    X, y = _ordered_xy(n_train + n_val, seed=seed)
    return train_calibrated_rf(
        X[:n_train], y[:n_train], X[n_train:], y[n_train:],
        params=_SMALL_PARAMS,
    ), n_train, n_val


def test_calibrated_rf_uses_temporal_folds():
    model, n_train, n_val = _fit()

    assert isinstance(model, CalibratedClassifierCV)
    # Temporal splitter, not the old shuffled/stratified cv=5.
    assert isinstance(model.cv, TimeSeriesSplit)
    assert model.cv.n_splits == 5

    n_total = n_train + n_val
    splits = list(model.cv.split(np.zeros(n_total)))
    assert len(splits) == 5
    for train_idx, test_idx in splits:
        # No future in training: every train index precedes every test index.
        assert train_idx.max() < test_idx.min()

    # The validation block is wired in, not ignored: it forms the final
    # chronological segment(s) of the combined train+validation series.
    last_train, last_test = splits[-1]
    assert last_test.max() == n_total - 1
    assert last_test.min() >= n_train
    assert last_train.max() >= n_train


def test_calibrated_rf_probabilities_are_valid_and_deterministic():
    model, _, _ = _fit(n_train=120, n_val=40)
    X_new, _ = _ordered_xy(30, seed=7)

    proba = model.predict_proba(X_new)
    assert proba.shape == (30, 2)
    assert (proba >= 0.0).all() and (proba <= 1.0).all()
    np.testing.assert_allclose(proba.sum(axis=1), 1.0, atol=1e-6)
    assert list(model.classes_) == [0, 1]

    model_again, _, _ = _fit(n_train=120, n_val=40)
    np.testing.assert_allclose(model_again.predict_proba(X_new), proba)


def test_calibrated_rf_accepts_dataframe_blocks():
    # train_ticker hands over scaled arrays, but DataFrame blocks (with
    # feature names) must survive the train+validation concatenation.
    X, y = _ordered_xy(150)
    df = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])
    target = pd.Series(y)
    model = train_calibrated_rf(
        df.iloc[:110], target.iloc[:110], df.iloc[110:], target.iloc[110:],
        params=_SMALL_PARAMS,
    )
    assert isinstance(model.cv, TimeSeriesSplit)
    proba = model.predict_proba(df.iloc[:5])
    assert proba.shape == (5, 2)


def test_calibrated_rf_reduces_splits_for_small_data():
    # 10 combined rows cannot sustain 5 temporal folds (>=2 rows per
    # segment), so n_splits drops to 4 instead of producing degenerate folds.
    X = np.arange(30, dtype=float).reshape(10, 3)
    y = np.array([0, 1] * 5)
    model = train_calibrated_rf(
        X[:8], y[:8], X[8:], y[8:],
        params={"n_estimators": 10, "min_samples_leaf": 1},
    )
    assert isinstance(model.cv, TimeSeriesSplit)
    assert model.cv.n_splits == 4
    proba = model.predict_proba(X)
    np.testing.assert_allclose(proba.sum(axis=1), 1.0, atol=1e-6)


def test_calibrated_rf_tiny_data_fallback_does_not_crash():
    # Below 6 combined rows even TimeSeriesSplit(2) (which needs >=2 rows
    # per segment) is not viable; the documented fallback is cv=2.
    X_train = np.array([[0.0], [1.0], [2.0], [3.0]])
    y_train = np.array([0, 1, 0, 1])
    X_val = np.array([[4.0]])
    y_val = np.array([0])

    model = train_calibrated_rf(
        X_train, y_train, X_val, y_val,
        params={"n_estimators": 10, "min_samples_leaf": 1},
    )
    assert model.cv == 2
    proba = model.predict_proba(X_train)
    assert proba.shape == (4, 2)
    assert (proba >= 0.0).all() and (proba <= 1.0).all()
    np.testing.assert_allclose(proba.sum(axis=1), 1.0, atol=1e-6)
