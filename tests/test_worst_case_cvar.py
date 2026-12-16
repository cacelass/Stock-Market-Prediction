"""Tests for inversion.risk.worst_case_cvar (arXiv 2610.09246v1 adaptation)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from inversion.risk.worst_case_cvar import (
    min_worst_case_cvar,
    worst_case_cvar,
)


def test_worst_case_cvar_hand_computed_bound():
    # mean 0.01, std 0.02, tail 0.05 -> 0.01 + 0.02 * sqrt(0.95 / 0.05)
    assert worst_case_cvar(0.01, 0.02, tail=0.05) == pytest.approx(0.01 + 0.02 * math.sqrt(19.0))
    # tail 0.25 -> sqrt(0.75 / 0.25) = sqrt(3)
    assert worst_case_cvar(0.0, 0.02, tail=0.25) == pytest.approx(0.02 * math.sqrt(3.0))
    # no dispersion: the bound collapses to the mean loss
    assert worst_case_cvar(0.03, 0.0) == pytest.approx(0.03)


def test_worst_case_cvar_monotone_in_tail_and_scale():
    small = worst_case_cvar(0.0, 0.02, tail=0.01)
    mid = worst_case_cvar(0.0, 0.02, tail=0.05)
    big = worst_case_cvar(0.0, 0.02, tail=0.5)
    assert small > mid > big
    assert worst_case_cvar(0.0, 0.04, tail=0.05) == pytest.approx(2.0 * mid)
    assert worst_case_cvar(0.01, 0.02, tail=0.05) - worst_case_cvar(0.0, 0.02, tail=0.05) == pytest.approx(0.01)


@pytest.mark.parametrize("tail", [0.0, 1.0, -0.1, 1.5])
def test_worst_case_cvar_rejects_invalid_tail(tail):
    with pytest.raises(ValueError):
        worst_case_cvar(0.0, 0.01, tail=tail)


def test_worst_case_cvar_rejects_negative_std():
    with pytest.raises(ValueError):
        worst_case_cvar(0.0, -0.01)


def _two_asset_scenarios() -> np.ndarray:
    """Columns A (mean 1 %, std 1 %) and B (mean 3 %, std 5 %), perfectly aligned."""
    return np.array(
        [
            [0.02, 0.08],
            [0.02, 0.08],
            [0.00, -0.02],
            [0.00, -0.02],
        ]
    )


def test_reward_weight_can_flip_the_allocation():
    scenarios = _two_asset_scenarios()
    low_risk = min_worst_case_cvar(scenarios, grid_step=0.5, reward=1.0, penalty=0.0)
    high_reward = min_worst_case_cvar(scenarios, grid_step=0.5, reward=10.0, penalty=0.0)
    np.testing.assert_allclose(low_risk.weights, [1.0, 0.0])
    np.testing.assert_allclose(high_reward.weights, [0.0, 1.0])
    # Hand-computed all-A corner: mean return 0.01, std 0.01.
    assert low_risk.worst_case_cvar == pytest.approx(-0.01 + 0.01 * math.sqrt(19.0))
    assert low_risk.downside_risk == pytest.approx(0.01 / math.sqrt(2.0))
    assert low_risk.expected_return == pytest.approx(0.01)
    assert low_risk.objective == pytest.approx(low_risk.worst_case_cvar - 0.01)


def test_penalty_weight_can_flip_the_allocation_back():
    scenarios = _two_asset_scenarios()
    high_reward = min_worst_case_cvar(scenarios, grid_step=0.5, reward=10.0, penalty=10.0)
    np.testing.assert_allclose(high_reward.weights, [1.0, 0.0])


def test_result_fields_are_consistent_with_the_objective():
    scenarios = _two_asset_scenarios()
    penalty, reward = 3.0, 2.0
    res = min_worst_case_cvar(scenarios, grid_step=0.25, reward=reward, penalty=penalty)
    assert res.weights.sum() == pytest.approx(1.0)
    assert np.all(res.weights >= 0.0)
    np.testing.assert_allclose(res.weights / 0.25, np.round(res.weights / 0.25))
    portfolio = scenarios @ res.weights
    mean_return = float(portfolio.mean())
    assert res.expected_return == pytest.approx(mean_return)
    assert res.worst_case_cvar == pytest.approx(-mean_return + float(portfolio.std()) * math.sqrt(19.0))
    assert res.downside_risk == pytest.approx(math.sqrt(float(np.mean(np.maximum(mean_return - portfolio, 0.0) ** 2))))
    assert res.objective == pytest.approx(res.worst_case_cvar + penalty * res.downside_risk - reward * res.expected_return)


def test_max_weight_caps_every_asset():
    res = min_worst_case_cvar(_two_asset_scenarios(), grid_step=0.5, max_weight=0.5)
    np.testing.assert_allclose(res.weights, [0.5, 0.5])


def test_single_asset_is_all_in():
    res = min_worst_case_cvar(np.array([[0.01], [-0.03], [0.02]]), grid_step=0.25)
    np.testing.assert_allclose(res.weights, [1.0])


def test_deterministic():
    first = min_worst_case_cvar(_two_asset_scenarios(), grid_step=0.1)
    second = min_worst_case_cvar(_two_asset_scenarios(), grid_step=0.1)
    np.testing.assert_array_equal(first.weights, second.weights)
    assert first.objective == second.objective


@pytest.mark.parametrize(
    "kwargs",
    [
        {"grid_step": 0.3},
        {"grid_step": 0.0},
        {"grid_step": -0.1},
        {"max_weight": 0.4},
        {"max_weight": 1.5},
        {"tail": 0.0},
        {"tail": 1.5},
    ],
)
def test_rejects_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        min_worst_case_cvar(_two_asset_scenarios(), **kwargs)


def test_rejects_non_2d_or_non_finite_scenarios():
    with pytest.raises(ValueError):
        min_worst_case_cvar(np.array([0.01, 0.02]))
    bad = _two_asset_scenarios()
    bad[0, 0] = np.nan
    with pytest.raises(ValueError):
        min_worst_case_cvar(bad)
