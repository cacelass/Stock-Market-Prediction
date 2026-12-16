"""Tests for inversion.trading.log_optimal_rebalance (arXiv 2301.02754v1 adaptation)."""

from __future__ import annotations

import numpy as np
import pytest

from inversion.trading.log_optimal_rebalance import (
    dominant_asset,
    growth_rate,
    log_optimal_weights,
    rebalance_frequency_path,
    turnover,
    turnover_cost,
)


def test_growth_rate_hand_computed():
    returns = np.array([[0.10, 0.0], [-0.10, 0.0]])
    # Portfolio returns are +0.05 / -0.05; mean log growth = log(1.05 * 0.95) / 2.
    assert growth_rate(np.array([0.5, 0.5]), returns) == pytest.approx(0.5 * (np.log(1.05) + np.log(0.95)))
    # All cash: growth is exactly zero.
    assert growth_rate(np.array([0.0, 1.0]), returns) == pytest.approx(0.0)


def test_turnover_and_cost_hand_computed():
    assert turnover(np.array([1.0, 0.0]), np.array([0.4, 0.6])) == pytest.approx(1.2)
    assert turnover(np.array([0.5, 0.5]), np.array([0.5, 0.5])) == 0.0
    assert turnover_cost(np.array([1.0, 0.0]), np.array([0.4, 0.6]), 0.001) == pytest.approx(0.0012)
    with pytest.raises(ValueError):
        turnover(np.array([1.0, 0.0]), np.array([1.0]))
    with pytest.raises(ValueError):
        turnover_cost(np.array([1.0, 0.0]), np.array([0.4, 0.6]), -0.001)


def test_dominant_asset():
    returns = np.array([[0.02, 0.01], [0.03, 0.03], [-0.01, -0.02]])
    assert dominant_asset(returns) == 0
    # Only ties: no strict dominance.
    assert dominant_asset(np.array([[0.01, 0.01], [0.02, 0.02]])) is None
    # Single asset: nothing to dominate.
    assert dominant_asset(np.array([[0.01], [0.02]])) is None
    # Crossed ordering: no dominance.
    assert dominant_asset(np.array([[0.0, 0.02], [0.01, -0.01]])) is None


def test_log_optimal_recovers_kelly_fraction():
    # Risky asset wins +100 % with p=0.6 and loses -50 % with p=0.4; cash is 0.
    # In loss units the stake is 0.5*w, b=2 and f*=(p(b+1)-1)/b=0.4,
    # so w* = 0.4 / 0.5 = 0.8.
    returns = np.array([[1.0, 0.0]] * 6 + [[-0.5, 0.0]] * 4)
    weights = log_optimal_weights(returns)
    np.testing.assert_allclose(weights, [0.8, 0.2], atol=1e-5)


def test_dominant_asset_gets_all_weight():
    returns = np.array([[0.02, 0.01], [0.03, 0.02], [-0.01, -0.02]])
    weights = log_optimal_weights(returns)
    np.testing.assert_allclose(weights, [1.0, 0.0], atol=1e-9)


def test_cost_penalty_shrinks_turnover():
    returns = np.array([[0.01, 0.0], [0.01, 0.0], [0.01, 0.0]])
    prev = np.array([0.0, 1.0])
    free = log_optimal_weights(returns, prev_weights=prev, cost_rate=0.0)
    cheap = log_optimal_weights(returns, prev_weights=prev, cost_rate=0.001)
    costly = log_optimal_weights(returns, prev_weights=prev, cost_rate=0.5)
    np.testing.assert_allclose(free, [1.0, 0.0], atol=1e-9)
    np.testing.assert_allclose(cheap, [1.0, 0.0], atol=1e-6)
    np.testing.assert_allclose(costly, prev, atol=1e-9)
    assert turnover(prev, free) >= turnover(prev, cheap) >= turnover(prev, costly)


def test_flat_objective_keeps_current_weights():
    np.testing.assert_allclose(log_optimal_weights(np.zeros((5, 3))), [1.0 / 3.0] * 3, atol=1e-12)


def test_single_asset_is_all_in():
    np.testing.assert_allclose(log_optimal_weights(np.array([[0.01], [-0.02]])), [1.0])


def test_log_optimal_is_deterministic():
    rng = np.random.default_rng(2)
    returns = rng.normal(0.0, 0.02, size=(50, 4))
    np.testing.assert_array_equal(log_optimal_weights(returns), log_optimal_weights(returns))


def test_log_optimal_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        log_optimal_weights(np.array([0.01, 0.02]))  # 1-D
    with pytest.raises(ValueError):
        log_optimal_weights(np.array([[0.01], [-1.0]]))  # 100 % loss
    with pytest.raises(ValueError):
        log_optimal_weights(np.zeros((3, 2)), prev_weights=np.array([0.5, 0.4]))
    with pytest.raises(ValueError):
        log_optimal_weights(np.zeros((3, 2)), prev_weights=np.array([1.2, -0.2]))
    with pytest.raises(ValueError):
        log_optimal_weights(np.zeros((3, 2)), cost_rate=-0.1)


def test_rebalance_path_hand_computed_with_cost():
    # Returns: row 0 asset 0 gains 2 %, row 1 is flat.
    # t=0: no rebalance (window=1), w=[.5,.5] -> equity 1.01 and
    #      drifted w = [0.51, 0.5] / 1.01.
    # t=1: rebalance to [1, 0] (window sees only row 0 and the 0.5 % cost
    #      beats the log gain); turnover = 1 / 1.01, cost = 0.005 / 1.01 and
    #      equity = 1.01 - 0.005 = 1.005 exactly.
    returns = np.array([[0.02, 0.0], [0.0, 0.0]])
    res = rebalance_frequency_path(
        returns,
        window=1,
        every=1,
        cost_rate=0.005,
        initial_weights=np.array([0.5, 0.5]),
    )
    assert res.n_rebalances == 1
    assert res.turnover[0] == 0.0
    assert res.turnover[1] == pytest.approx(1.0 / 1.01)
    assert res.total_cost == pytest.approx(0.005 / 1.01)
    assert res.equity[-1] == pytest.approx(1.005, abs=1e-12)


def test_rebalance_path_compounds_exactly_without_cost():
    # Asset 0 earns 1 % every row, asset 1 is cash, starting all-in asset 0:
    # the weights never need to change and equity is exactly 1.01 ** T.
    returns = np.column_stack([np.full(6, 0.01), np.zeros(6)])
    res = rebalance_frequency_path(
        returns,
        window=1,
        every=1,
        cost_rate=0.0,
        initial_weights=np.array([1.0, 0.0]),
    )
    np.testing.assert_allclose(res.equity, 1.01 ** np.arange(7), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(res.weights, np.tile([1.0, 0.0], (6, 1)))
    assert res.n_rebalances == 5  # t = 1..5


def test_rebalance_schedule_and_window_discipline():
    res = rebalance_frequency_path(np.zeros((9, 2)), window=4, every=3, initial_weights=np.array([0.5, 0.5]))
    assert res.n_rebalances == 2  # t = 4 and 7
    # Flat objective: the optimiser keeps the drifted weights, which do not
    # move on zero returns.
    np.testing.assert_allclose(res.weights, np.tile([0.5, 0.5], (9, 1)))


def test_no_lookahead_future_returns_do_not_change_the_past():
    rng = np.random.default_rng(0)
    returns = rng.normal(0.001, 0.01, size=(20, 3))
    perturbed = returns.copy()
    perturbed[12:] += 0.5
    base = rebalance_frequency_path(returns, window=5, every=3, cost_rate=0.001)
    changed = rebalance_frequency_path(perturbed, window=5, every=3, cost_rate=0.001)
    # weights[t] and equity[t+1] use rows <= t: row 12 is the first changed one.
    np.testing.assert_allclose(base.weights[:13], changed.weights[:13])
    np.testing.assert_allclose(base.equity[:13], changed.equity[:13])


def test_more_frequent_rebalancing_trades_more():
    t = np.arange(60)
    returns = np.column_stack([np.sin(t / 3.0) * 0.02, np.cos(t / 3.0) * 0.02])
    daily = rebalance_frequency_path(returns, window=10, every=1, cost_rate=0.001)
    weekly = rebalance_frequency_path(returns, window=10, every=5, cost_rate=0.001)
    assert daily.n_rebalances > weekly.n_rebalances
    assert daily.turnover.sum() > weekly.turnover.sum()
    assert daily.total_cost > weekly.total_cost


def test_equity_accounting_invariant():
    rng = np.random.default_rng(1)
    returns = rng.normal(0.0005, 0.01, size=(25, 3))
    res = rebalance_frequency_path(returns, window=6, every=4, cost_rate=0.002)
    for t in range(len(returns)):
        step = res.equity[t] * (1.0 - res.cost[t]) * (1.0 + float(res.weights[t] @ returns[t]))
        assert res.equity[t + 1] == pytest.approx(step, abs=1e-12)
    assert res.total_cost == pytest.approx(res.cost.sum())
    np.testing.assert_allclose(res.cost, 0.002 * res.turnover)


def test_rebalance_path_rejects_invalid_arguments():
    returns = np.zeros((5, 2))
    for kwargs in ({"window": 0}, {"every": 0}, {"cost_rate": -0.001}):
        with pytest.raises(ValueError):
            rebalance_frequency_path(returns, **kwargs)
    with pytest.raises(ValueError):
        rebalance_frequency_path(returns, initial_weights=np.array([0.7, 0.7]))
