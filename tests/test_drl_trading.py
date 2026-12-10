"""Tests para inversion.rl.drl_trading (paper 1807.02787)."""

import numpy as np
import pytest

from inversion.rl.drl_trading import DQNAgent, TradingEnv


def _prices(n=80, seed=1):
    rng = np.random.default_rng(seed)
    p = 100.0
    out = [p]
    for _ in range(n - 1):
        p *= 1 + rng.normal(0, 0.01)
        out.append(p)
    return np.array(out)


def test_env_reset_state_dim():
    env = TradingEnv(prices=_prices(), window=5)
    s = env.reset()
    assert s.shape == (6,)


def test_agent_act():
    agent = DQNAgent(state_dim=6, seed=0)
    s = np.zeros(6)
    a = agent.act(s, greedy=True)
    assert a in (0, 1, 2)


def test_train_runs():
    env = TradingEnv(prices=_prices(), window=5)
    agent = DQNAgent(state_dim=6, seed=0, epsilon=0.0)
    rets = agent.train(env, episodes=2, max_steps=50)
    assert len(rets) == 2
    assert all(np.isfinite(rets))


def test_train_step_updates():
    agent = DQNAgent(state_dim=6, seed=0)
    W0 = agent.W.copy()
    s = np.ones(6)
    agent.train_step(s, 1, 0.5, np.ones(6) * 0.5, False)
    assert not np.allclose(agent.W, W0)


def test_q_values_shape():
    agent = DQNAgent(state_dim=6, n_actions=3)
    q = agent.q_values(np.zeros(6))
    assert q.shape == (3,)
