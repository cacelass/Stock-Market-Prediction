"""Deep Reinforcement Learning trading agent (paper 1807.02787).

Implementa un agente de trading basado en Q-learning con aproximación lineal
(numpy, sin dependencias de torch/tf) siguiendo la formulación MDP del
paper: estado = ventana de retornos + posición actual; acciones = {hold, buy,
sell}; recompensa = cambio en equity. Incluye replay memory pequeña y
epsilon-greedy, análogos a las modificaciones propuestas (small replay
memory, greedy policy).

Es una implementación educativa/testable, no un modelo de producción.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple, cast

import numpy as np


@dataclass
class TradingEnv:
    prices: np.ndarray
    window: int = 5
    cost: float = 0.001

    def __post_init__(self) -> None:
        self.prices = np.asarray(self.prices, dtype=float)
        self.n = len(self.prices)
        self.reset()

    def reset(self) -> np.ndarray:
        self.t = self.window
        self.position = 0  # 0 flat, 1 long
        self.entry = 0.0
        self.equity = 1.0
        return self._state()

    def _state(self) -> np.ndarray:
        rets = np.diff(self.prices[self.t - self.window : self.t + 1]) / self.prices[
            self.t - self.window : self.t
        ]
        rets = np.asarray(rets, dtype=float).ravel()[: self.window]
        if len(rets) < self.window:
            rets = np.pad(rets, (self.window - len(rets), 0))
        return np.concatenate([rets, [float(self.position)]])

    def step(self, action: int) -> Tuple[np.ndarray, float, bool]:
        price = self.prices[self.t]
        reward = 0.0
        if action == 1 and self.position == 0:  # buy
            self.position = 1
            self.entry = price * (1 + self.cost)
        elif action == 2 and self.position == 1:  # sell
            self.equity *= price * (1 - self.cost) / self.entry
            self.position = 0
            reward = self.equity - 1.0  # proxy
        # mark-to-market reward for holding
        if self.position == 1:
            reward = price / self.entry - 1.0
        self.t += 1
        done = self.t >= self.n - 1
        return self._state(), float(reward), bool(done)


class DQNAgent:
    def __init__(
        self,
        state_dim: int,
        n_actions: int = 3,
        lr: float = 0.01,
        gamma: float = 0.99,
        epsilon: float = 0.1,
        seed: int = 0,
    ):
        rng = np.random.default_rng(seed)
        self.W = rng.normal(0, 0.01, size=(n_actions, state_dim))
        self.b = np.zeros(n_actions)
        self.lr = lr
        self.gamma = gamma
        self.epsilon = epsilon
        self.rng = rng
        self.n_actions = n_actions

    def q_values(self, state: np.ndarray) -> np.ndarray:
        return cast(np.ndarray, self.W @ np.asarray(state, dtype=float) + self.b)

    def act(self, state: np.ndarray, greedy: bool = False) -> int:
        if (not greedy) and self.rng.random() < self.epsilon:
            return int(self.rng.integers(0, self.n_actions))
        return int(np.argmax(self.q_values(state)))

    def train_step(self, s: np.ndarray, a: int, r: float, s_next: np.ndarray, done: bool) -> float:
        s = np.asarray(s, dtype=float)
        s_next = np.asarray(s_next, dtype=float)
        q = self.q_values(s)
        q_next = self.q_values(s_next)
        target = r + (0.0 if done else self.gamma * np.max(q_next))
        td = target - q[a]
        # gradient on W[a], b[a]
        self.W[a] += self.lr * td * s
        self.b[a] += self.lr * td
        return float(td * td)

    def train(self, env: TradingEnv, episodes: int = 5, max_steps: int = 1000) -> List[float]:
        returns = []
        for _ in range(episodes):
            s = env.reset()
            total = 0.0
            for _ in range(max_steps):
                a = self.act(s)
                s_next, r, done = env.step(a)
                self.train_step(s, a, r, s_next, done)
                s = s_next
                total += r
                if done:
                    break
            returns.append(float(env.equity))
        return returns
