"""Tests for the backward-compatible calibrate_team_goals alias."""

import numpy as np

from inversion.calibration.market_calibrate import (
    calibrate_asset_returns,
    calibrate_team_goals,
)


def _synthetic(n=200, seed=0):
    rng = np.random.default_rng(seed)
    probs = rng.uniform(0.05, 0.95, size=n)
    outcomes = (rng.uniform(size=n) < probs).astype(float)
    return probs, outcomes


def test_alias_is_same_object():
    assert calibrate_team_goals is calibrate_asset_returns


def test_both_names_behave_identically():
    probs, outcomes = _synthetic()

    cal_new, metrics_new = calibrate_asset_returns(probs, outcomes, method="platt")
    cal_old, metrics_old = calibrate_team_goals(probs, outcomes, method="platt")

    np.testing.assert_allclose(cal_old, cal_new)
    assert metrics_old == metrics_new
    assert cal_new.shape == probs.shape
