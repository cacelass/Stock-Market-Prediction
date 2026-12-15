"""Deep RL variants: Double DQN and Dueling Double DQN (paper 2106.16088).

Extiende el DQN básico con las dos mejoras canónicas:
- Double DQN (DDQN): la acción se selecciona con la red online y se evalúa
  con la red objetivo, reduciendo el sobreestimado de Q.
- Dueling: separa Q(s,a) = V(s) + (A(s,a) - mean_a A(s,a)).
- Penalización informacional opcional en Dueling (arXiv:1708.01867v5):
  resta ``lambda * KL(softmax(q_next/T) || uniforme)`` al bootstrap,
  frenando el sobreestimado de Q; con ``lambda=0`` se recupera el DQN plano.

Implementación numpy autocontenida.
"""

from __future__ import annotations

from typing import List

import numpy as np

from inversion.rl.drl_trading import DQNAgent, TradingEnv


class DDQNAgent(DQNAgent):
    """Double DQN: mantiene una red objetivo (target) actualizada periódicamente."""

    def __init__(self, *args, target_update: int = 10, **kwargs):
        super().__init__(*args, **kwargs)
        self.target_W = self.W.copy()
        self.target_b = self.b.copy()
        self.target_update = target_update
        self._steps = 0

    def target_q(self, state: np.ndarray) -> np.ndarray:
        return self.target_W @ np.asarray(state, dtype=float) + self.target_b

    def train_step(self, s, a, r, s_next, done: bool) -> float:
        s = np.asarray(s, dtype=float)
        s_next = np.asarray(s_next, dtype=float)
        q = self.q_values(s)
        # DDQN: seleccionar acción con online, evaluar con target
        a_next = int(np.argmax(self.q_values(s_next)))
        q_next_target = self.target_q(s_next)[a_next]
        target = r + (0.0 if done else self.gamma * q_next_target)
        td = target - q[a]
        self.W[a] += self.lr * td * s
        self.b[a] += self.lr * td
        self._steps += 1
        if self._steps % self.target_update == 0:
            self.target_W = self.W.copy()
            self.target_b = self.b.copy()
        return float(td * td)


class DuelingDQNAgent(DQNAgent):
    """Dueling DQN: Q = V(s) + A(s,a) - mean(A).

    Penalización informacional opcional (Leibfried et al., arXiv:1708.01867v5),
    validada en el paper bajo arquitectura dueling. Si ``done`` es falso::

        target = r + gamma * (max(q_next) - penalty)
        penalty = info_penalty * KL(softmax(q_next / T) || uniforme)

    donde ``info_penalty`` es el multiplicador de Lagrange (``lambda``,
    0.0 por defecto: sin penalización, comportamiento histórico exacto y
    el DQN plano como caso especial) y ``T`` es ``info_penalty_temperature``
    (1.0 por defecto; mayor ``T`` aplana la softmax y reduce la penalización).
    La KL está en ``[0, log(n_actions)]``: vale 0 si ``q_next`` es uniforme
    y crece cuando una acción concentra la masa vía softmax. Con
    ``done=True`` no hay bootstrap ni penalización. El parámetro keyword-only
    ``info_penalty`` de :meth:`train_step` permite programar ``lambda`` por
    paso (scheduling) sin mutar el agente; ``None`` usa el del constructor.
    """

    def __init__(
        self,
        state_dim: int,
        n_actions: int = 3,
        hidden: int = 0,
        info_penalty: float = 0.0,
        info_penalty_temperature: float = 1.0,
        **kwargs,
    ):
        if info_penalty < 0:
            raise ValueError("info_penalty (lambda) debe ser >= 0")
        if info_penalty_temperature <= 0:
            raise ValueError("info_penalty_temperature debe ser > 0")
        super().__init__(state_dim=state_dim, n_actions=n_actions, **kwargs)
        self.info_penalty = float(info_penalty)
        self.info_penalty_temperature = float(info_penalty_temperature)
        # value stream weights
        rng = np.random.default_rng(kwargs.get("seed", 0) + 1)
        self.Vw = rng.normal(0, 0.01, size=(1, state_dim))
        self.Vb = np.zeros(1)
        self.AdvW = rng.normal(0, 0.01, size=(n_actions, state_dim))
        self.AdvB = np.zeros(n_actions)

    def q_values(self, state: np.ndarray) -> np.ndarray:
        s = np.asarray(state, dtype=float)
        v = float((self.Vw @ s + self.Vb).ravel()[0])
        adv = self.AdvW @ s + self.AdvB
        return v + (adv - adv.mean())

    def information_penalty(self, q_next, *, coefficient: float | None = None) -> float:
        """``lambda * KL(softmax(q_next/T) || uniforme)``; 0 si ``lambda=0``."""
        coeff = self.info_penalty if coefficient is None else float(coefficient)
        if coeff < 0:
            raise ValueError("info_penalty (lambda) debe ser >= 0")
        if coeff == 0.0:
            return 0.0
        q = np.asarray(q_next, dtype=float).ravel()
        if q.size <= 1:
            return 0.0
        logits = (q - q.max()) / self.info_penalty_temperature
        p = np.exp(logits)
        p = p / p.sum()
        log_p = logits - np.log(np.exp(logits).sum())
        kl = float(np.sum(p * (log_p + np.log(q.size))))
        return float(coeff * max(kl, 0.0))

    def train_step(self, s, a, r, s_next, done: bool, *, info_penalty: float | None = None) -> float:
        s = np.asarray(s, dtype=float)
        s_next = np.asarray(s_next, dtype=float)
        q = self.q_values(s)
        q_next = self.q_values(s_next)
        if done:
            target = r
        else:
            penalty = self.information_penalty(q_next, coefficient=info_penalty)
            target = r + self.gamma * (np.max(q_next) - penalty)
        td = target - q[a]
        # update advantage row and value
        self.AdvW[a] += self.lr * td * s
        self.AdvB[a] += self.lr * td
        self.Vw += self.lr * td * s.reshape(1, -1) * 0.5
        self.Vb += self.lr * td * 0.5
        return float(td * td)


def compare_variants(prices, episodes: int = 3) -> dict:
    """Entrena DQN/DDQN/Dueling sobre la misma serie y devuelve equity final."""
    from inversion.rl.drl_trading import TradingEnv

    env = TradingEnv(prices=prices, window=5)
    sd = 6
    results = {}
    for name, agent in [
        ("dqn", DQNAgent(state_dim=sd, seed=0, epsilon=0.1)),
        ("ddqn", DDQNAgent(state_dim=sd, seed=0, epsilon=0.1)),
        ("dueling", DuelingDQNAgent(state_dim=sd, seed=0, epsilon=0.1)),
    ]:
        env2 = TradingEnv(prices=prices, window=5)
        rets = agent.train(env2, episodes=episodes, max_steps=100)
        results[name] = rets
    return results
