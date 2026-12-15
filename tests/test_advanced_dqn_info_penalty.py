"""Tests para la penalización informacional de DuelingDQNAgent.

Adaptación de Leibfried et al. (arXiv:1708.01867v5): penalización
``lambda * KL(softmax(q_next/T) || uniforme)`` restada al bootstrap del
TD target. Con ``lambda=0`` (default) el target es exactamente el histórico
``r + gamma * max(q_next)``.
"""

import numpy as np
import pytest

from inversion.rl.advanced_dqn import DuelingDQNAgent

# AdvB fijo: q(s) = [2,0,0] - mean = [4/3, -2/3, -2/3] para cualquier estado.
ADV_B = np.array([2.0, 0.0, 0.0])
Q_NEXT = ADV_B - ADV_B.mean()
S = np.zeros(2)


def _kl_to_uniform(q, temperature=1.0):
    q = np.asarray(q, dtype=float)
    z = (q - q.max()) / temperature
    p = np.exp(z)
    p /= p.sum()
    return float(np.sum(p * np.log(p * q.size)))


def _controlled_agent(**kwargs):
    kwargs.setdefault("gamma", 1.0)
    kwargs.setdefault("lr", 0.1)
    agent = DuelingDQNAgent(state_dim=2, seed=0, **kwargs)
    agent.Vw[:] = 0.0
    agent.Vb[:] = 0.0
    agent.AdvW[:] = 0.0
    agent.AdvB[:] = ADV_B
    return agent


def _assert_same_dueling_weights(a, b):
    for name in ("Vw", "Vb", "AdvW", "AdvB"):
        assert np.allclose(getattr(a, name), getattr(b, name)), name


def test_default_info_penalty_off_preserves_historical_target():
    agent = _controlled_agent()
    assert agent.info_penalty == 0.0
    assert agent.information_penalty(Q_NEXT) == 0.0
    # target = 0.5 + 1.0 * max(q_next) = 0.5 + 4/3; td = target - q[0] = 0.5
    loss = agent.train_step(S, 0, 0.5, S, done=False)
    assert loss == pytest.approx(0.25)


def test_explicit_zero_info_penalty_matches_default():
    default = _controlled_agent()
    explicit = _controlled_agent(info_penalty=0.0)
    loss_default = default.train_step(S, 0, 0.5, S, done=False)
    loss_explicit = explicit.train_step(S, 0, 0.5, S, done=False)
    assert loss_explicit == pytest.approx(loss_default)
    _assert_same_dueling_weights(default, explicit)


def test_information_penalty_matches_documented_kl_formula():
    agent = _controlled_agent(info_penalty=2.0, info_penalty_temperature=1.0)
    expected = 2.0 * _kl_to_uniform([2.0, 0.0, 0.0])
    assert agent.information_penalty(np.array([2.0, 0.0, 0.0])) == pytest.approx(expected)
    # Invariante a desplazamientos: softmax(q) no cambia al sumar una constante.
    assert agent.information_penalty(Q_NEXT) == pytest.approx(expected)


def test_information_penalty_zero_for_uniform_and_shrinks_with_temperature():
    sharp = _controlled_agent(info_penalty=1.0, info_penalty_temperature=1.0)
    flat = _controlled_agent(info_penalty=1.0, info_penalty_temperature=10.0)
    q_peaked = np.array([2.0, 0.0, 0.0])
    assert sharp.information_penalty(np.array([1.0, 1.0, 1.0])) == pytest.approx(0.0)
    assert 0.0 < flat.information_penalty(q_peaked) < sharp.information_penalty(q_peaked)
    assert sharp.information_penalty(q_peaked) <= np.log(3.0)


def test_penalty_lowers_td_target_and_update():
    default = _controlled_agent()
    penalized = _controlled_agent(info_penalty=1.0)
    kl = _kl_to_uniform(Q_NEXT)
    loss_default = default.train_step(S, 0, 0.5, S, done=False)
    loss_penalized = penalized.train_step(S, 0, 0.5, S, done=False)

    # target penalizado = 0.5 + (4/3 - kl); td = 0.5 - kl
    assert loss_default == pytest.approx(0.25)
    assert loss_penalized == pytest.approx((0.5 - kl) ** 2)
    assert penalized.AdvB[0] == pytest.approx(2.0 + 0.1 * (0.5 - kl))
    assert penalized.AdvB[0] < default.AdvB[0] == pytest.approx(2.05)


def test_penalty_not_applied_when_done():
    default = _controlled_agent()
    penalized = _controlled_agent(info_penalty=1.0)
    loss_default = default.train_step(S, 0, 0.5, S, done=True)
    loss_penalized = penalized.train_step(S, 0, 0.5, S, done=True)
    # Sin bootstrap: target = r; td = 0.5 - 4/3 en ambos casos.
    assert loss_penalized == pytest.approx(loss_default)
    assert loss_default == pytest.approx((0.5 - 4.0 / 3.0) ** 2)
    _assert_same_dueling_weights(default, penalized)


def test_train_step_override_supports_scheduling_without_mutating_default():
    via_override = _controlled_agent()
    loss_override = via_override.train_step(S, 0, 0.5, S, done=False, info_penalty=1.0)
    via_constructor = _controlled_agent(info_penalty=1.0)
    loss_constructor = via_constructor.train_step(S, 0, 0.5, S, done=False)
    assert loss_override == pytest.approx(loss_constructor)
    _assert_same_dueling_weights(via_override, via_constructor)
    assert via_override.info_penalty == 0.0

    switched_off = _controlled_agent(info_penalty=1.0)
    loss_off = switched_off.train_step(S, 0, 0.5, S, done=False, info_penalty=0.0)
    plain = _controlled_agent()
    assert loss_off == pytest.approx(plain.train_step(S, 0, 0.5, S, done=False))
    assert switched_off.info_penalty == 1.0


def test_invalid_penalty_parameters_rejected():
    with pytest.raises(ValueError):
        _controlled_agent(info_penalty=-0.1)
    with pytest.raises(ValueError):
        _controlled_agent(info_penalty_temperature=0.0)
    agent = _controlled_agent()
    with pytest.raises(ValueError):
        agent.train_step(S, 0, 0.5, S, done=False, info_penalty=-1.0)
    with pytest.raises(ValueError):
        agent.information_penalty(Q_NEXT, coefficient=-1.0)
