"""Deep RL variants: Double DQN and Dueling Double DQN (paper 2106.16088).

Extiende el DQN básico con las dos mejoras canónicas:
- Double DQN (DDQN): la acción se selecciona con la red online y se evalúa
  con la red objetivo, reduciendo el sobreestimado de Q.
- Dueling: separa Q(s,a) = V(s) + (A(s,a) - mean_a A(s,a)).
- Penalización informacional opcional en Dueling (arXiv:1708.01867v5):
  resta ``lambda * KL(softmax(q_next/T) || uniforme)`` al bootstrap,
  frenando el sobreestimado de Q; con ``lambda=0`` se recupera el DQN plano.
- Reward sensible al riesgo opcional en Dueling (arXiv:1906.02312v2,
  adaptado y recortado: solo este componente, sin simulador LOB):
  ``reward - lambda * max(objetivo - reward, 0)`` penaliza el downside;
  con ``lambda=0`` (defecto) la recompensa queda intacta.

Implementación numpy autocontenida.
"""

from __future__ import annotations

import math

from typing import List, Any, cast
import numpy as np

from inversion.rl.drl_trading import DQNAgent, TradingEnv


def downside_deviation(returns: np.ndarray | list[float] | tuple[float, ...], target: float = 0.0) -> float:
    """Desviación por downside: ``sqrt(mean(min(r - target, 0)**2))``.

    Solo cuentan los retornos por debajo de ``target``. Devuelve 0.0 si
    ningún retorno queda por debajo del objetivo.
    """
    if not math.isfinite(target):
        raise ValueError("target debe ser finito")
    try:
        arr = np.asarray(returns, dtype=float).ravel()
    except (TypeError, ValueError) as exc:
        raise ValueError("returns debe ser numérico") from exc
    if arr.size == 0:
        raise ValueError("returns no puede estar vacío")
    if not np.all(np.isfinite(arr)):
        raise ValueError("returns debe ser finito")
    shortfall = np.minimum(arr - float(target), 0.0)
    return float(np.sqrt(np.mean(shortfall**2)))


def downside_penalized_reward(reward: float, risk_lambda: float = 0.0, target: float = 0.0) -> float:
    """``reward - risk_lambda * max(target - reward, 0)``.

    Transformación monótona creciente en ``reward`` (pendiente
    ``1 + risk_lambda`` bajo el objetivo y 1 sobre él): conserva el orden
    de las recompensas pero castiga proporcionalmente el downside.
    Con ``risk_lambda=0`` devuelve ``reward`` tal cual (identidad exacta).
    """
    if not math.isfinite(risk_lambda) or risk_lambda < 0:
        raise ValueError("risk_lambda debe ser finito y >= 0")
    if not math.isfinite(target):
        raise ValueError("target debe ser finito")
    try:
        value = np.asarray(reward, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("reward debe ser un escalar numérico") from exc
    if value.ndim != 0 or not math.isfinite(float(value)):
        raise ValueError("reward debe ser un escalar finito")
    r = float(value)
    if risk_lambda == 0.0:
        return r
    return r - float(risk_lambda) * max(float(target) - r, 0.0)


class DDQNAgent(DQNAgent):
    """Double DQN: mantiene una red objetivo (target) actualizada periódicamente."""

    def __init__(self, *args: Any, target_update: int = 10, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.target_W = self.W.copy()
        self.target_b = self.b.copy()
        self.target_update = target_update
        self._steps = 0

    def target_q(self, state: np.ndarray) -> np.ndarray:
        return cast(np.ndarray, self.target_W @ np.asarray(state, dtype=float) + self.target_b)

    def train_step(self, s: np.ndarray, a: int, r: float, s_next: np.ndarray, done: bool) -> float:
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

    Reward sensible al riesgo opcional (Vyetrenko & Xu, arXiv:1906.02312v2,
    adaptado solo en este componente): el reward que entra en ``train_step``
    se transforma con :func:`downside_penalized_reward` usando ``risk_lambda``
    (0.0 por defecto: identidad exacta, comportamiento histórico bit a bit)
    y ``risk_target`` (0.0 por defecto) como objetivo bajo el cual se
    penaliza el downside. El parámetro keyword-only ``risk_lambda`` de
    :meth:`train_step` permite programarlo por paso sin mutar el agente.
    """

    def __init__(
        self,
        state_dim: int,
        n_actions: int = 3,
        hidden: int = 0,
        info_penalty: float = 0.0,
        info_penalty_temperature: float = 1.0,
        risk_lambda: float = 0.0,
        risk_target: float = 0.0,
        **kwargs: Any,
    ) -> None:
        if info_penalty < 0:
            raise ValueError("info_penalty (lambda) debe ser >= 0")
        if info_penalty_temperature <= 0:
            raise ValueError("info_penalty_temperature debe ser > 0")
        if not math.isfinite(risk_lambda) or risk_lambda < 0:
            raise ValueError("risk_lambda debe ser finito y >= 0")
        if not math.isfinite(risk_target):
            raise ValueError("risk_target debe ser finito")
        super().__init__(state_dim=state_dim, n_actions=n_actions, **kwargs)
        self.info_penalty = float(info_penalty)
        self.info_penalty_temperature = float(info_penalty_temperature)
        self.risk_lambda = float(risk_lambda)
        self.risk_target = float(risk_target)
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
        return cast(np.ndarray, v + (adv - adv.mean()))

    def information_penalty(self, q_next: np.ndarray, *, coefficient: float | None = None) -> float:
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

    def risk_adjusted_reward(self, reward: float, *, coefficient: float | None = None) -> float:
        """``reward`` penalizado por su downside bajo ``risk_target``.

        ``coefficient=None`` usa el ``risk_lambda`` del constructor; con
        coeficiente 0 devuelve ``reward`` sin tocar (identidad exacta).
        """
        coeff = self.risk_lambda if coefficient is None else float(coefficient)
        return downside_penalized_reward(reward, risk_lambda=coeff, target=self.risk_target)

    def train_step(
        self,
        s: np.ndarray,
        a: int,
        r: float,
        s_next: np.ndarray,
        done: bool,
        *,
        info_penalty: float | None = None,
        risk_lambda: float | None = None,
    ) -> float:
        s = np.asarray(s, dtype=float)
        s_next = np.asarray(s_next, dtype=float)
        # validación antes de cualquier mutación; con lambda=0 es identidad
        r_adj = self.risk_adjusted_reward(r, coefficient=risk_lambda)
        q = self.q_values(s)
        q_next = self.q_values(s_next)
        if done:
            target = r_adj
        else:
            penalty = self.information_penalty(q_next, coefficient=info_penalty)
            target = r_adj + self.gamma * (np.max(q_next) - penalty)
        td = target - q[a]
        # update advantage row and value
        self.AdvW[a] += self.lr * td * s
        self.AdvB[a] += self.lr * td
        self.Vw += self.lr * td * s.reshape(1, -1) * 0.5
        self.Vb += self.lr * td * 0.5
        return float(td * td)


def compare_variants(prices: np.ndarray, episodes: int = 3) -> dict[str, Any]:
    """Entrena DQN/DDQN/Dueling sobre la misma serie y devuelve equity final."""
    from inversion.rl.drl_trading import TradingEnv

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
