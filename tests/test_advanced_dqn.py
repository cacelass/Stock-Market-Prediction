"""Tests para inversion.rl.advanced_dqn (paper 2106.16088)."""

import numpy as np
import pytest

from inversion.rl.advanced_dqn import DDQNAgent, DuelingDQNAgent, compare_variants


def _prices(n=60, seed=1):
    rng = np.random.default_rng(seed)
    p = 100.0
    out = [p]
    for _ in range(n - 1):
        p *= 1 + rng.normal(0, 0.01)
        out.append(p)
    return np.array(out)


def test_ddqn_act():
    a = DDQNAgent(state_dim=6, seed=0)
    assert a.act(np.zeros(6), greedy=True) in (0, 1, 2)


def test_ddqn_train():
    from inversion.rl.drl_trading import TradingEnv

    env = TradingEnv(prices=_prices(), window=5)
    a = DDQNAgent(state_dim=6, seed=0, epsilon=0.0)
    rets = a.train(env, episodes=2, max_steps=40)
    assert len(rets) == 2
    assert all(np.isfinite(rets))


def test_dueling_q_shape():
    a = DuelingDQNAgent(state_dim=6, seed=0)
    q = a.q_values(np.zeros(6))
    assert q.shape == (3,)


def test_dueling_train():
    from inversion.rl.drl_trading import TradingEnv

    env = TradingEnv(prices=_prices(), window=5)
    a = DuelingDQNAgent(state_dim=6, seed=0, epsilon=0.0)
    rets = a.train(env, episodes=2, max_steps=40)
    assert len(rets) == 2


def test_compare_variants():
    res = compare_variants(_prices(), episodes=2)
    assert set(res.keys()) == {"dqn", "ddqn", "dueling"}
    assert all(len(v) == 2 for v in res.values())
