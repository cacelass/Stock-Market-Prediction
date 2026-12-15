"""Tests para reward sensible al riesgo y destilación a árbol (arXiv:1906.02312v2)."""

import numpy as np
import pytest

from inversion.rl.advanced_dqn import (
    DuelingDQNAgent,
    downside_deviation,
    downside_penalized_reward,
)
from inversion.rl.distillation import (
    collect_policy_actions,
    distill_policy,
    fit_policy_tree,
    tree_to_text,
)


def _agent(**kwargs):
    kwargs.setdefault("seed", 0)
    return DuelingDQNAgent(state_dim=4, **kwargs)


# --- reward sensible al riesgo -------------------------------------------


def test_risk_default_off_is_identity():
    agent = _agent()
    assert agent.risk_lambda == 0.0
    for r in (-0.5, 0.0, 0.3, 2.0):
        assert agent.risk_adjusted_reward(r) == float(r)
        assert downside_penalized_reward(r) == float(r)
        assert downside_penalized_reward(r, risk_lambda=0.0, target=0.7) == float(r)


def test_risk_penalizes_only_downside():
    agent = _agent(risk_lambda=2.0, risk_target=0.0)
    assert agent.risk_adjusted_reward(-0.5) == pytest.approx(-1.5)
    assert agent.risk_adjusted_reward(0.0) == pytest.approx(0.0)
    assert agent.risk_adjusted_reward(0.5) == pytest.approx(0.5)
    # con objetivo distinto de cero penaliza por debajo del objetivo
    assert downside_penalized_reward(0.1, risk_lambda=1.0, target=0.3) == pytest.approx(-0.1)
    assert downside_penalized_reward(0.4, risk_lambda=1.0, target=0.3) == pytest.approx(0.4)


def test_risk_adjusted_reward_is_monotonic():
    rewards = np.linspace(-1.0, 1.0, 9)
    adjusted = [downside_penalized_reward(float(r), risk_lambda=3.0) for r in rewards]
    assert all(b > a for a, b in zip(adjusted, adjusted[1:]))
    # mayor lambda => recompensa ajustada menor o igual en el downside,
    # e idéntica por encima del objetivo
    mild = downside_penalized_reward(-0.4, risk_lambda=0.5)
    strong = downside_penalized_reward(-0.4, risk_lambda=2.0)
    assert strong < mild < -0.4
    assert downside_penalized_reward(0.4, risk_lambda=0.5) == downside_penalized_reward(0.4, risk_lambda=2.0)


def test_risk_per_step_override():
    agent = _agent(risk_lambda=1.0, risk_target=0.1)
    assert agent.risk_adjusted_reward(-0.4) == pytest.approx(-0.9)
    assert agent.risk_adjusted_reward(-0.4, coefficient=0.0) == pytest.approx(-0.4)
    assert agent.risk_adjusted_reward(-0.4, coefficient=3.0) == pytest.approx(-1.9)


def test_train_step_default_bit_identical():
    s, s_next = np.array([0.1, -0.2, 0.3, 0.0]), np.array([0.0, 0.1, 0.2, -0.1])
    for done in (False, True):
        plain = _agent()
        explicit_zero = _agent(risk_lambda=0.0)
        loss_plain = plain.train_step(s, 2, -0.35, s_next, done)
        loss_zero = explicit_zero.train_step(s, 2, -0.35, s_next, done)
        assert loss_plain == loss_zero
        assert np.array_equal(plain.AdvW, explicit_zero.AdvW)
        assert np.array_equal(plain.AdvB, explicit_zero.AdvB)
        assert np.array_equal(plain.Vw, explicit_zero.Vw)
        assert np.array_equal(plain.Vb, explicit_zero.Vb)


def test_train_step_risk_adjusts_target():
    s = np.zeros(4)
    plain = _agent()
    risky = _agent(risk_lambda=2.0)
    # con estado cero q == 0: td es exactamente el target (done=True)
    assert plain.train_step(s, 0, -0.5, s, True) == pytest.approx(0.25)
    assert risky.train_step(s, 0, -0.5, s, True) == pytest.approx(2.25)
    # con done=False la penalización también se aplica al reward
    plain2 = _agent()
    risky2 = _agent(risk_lambda=2.0)
    plain2.train_step(s, 0, -0.5, s, False)
    risky2.train_step(s, 0, -0.5, s, False, risk_lambda=2.0)
    assert not np.array_equal(plain2.AdvB, risky2.AdvB)


def test_downside_deviation_values():
    assert downside_deviation([0.1, -0.2, 0.0, -0.4]) == pytest.approx(np.sqrt(0.05))
    assert downside_deviation([0.1, 0.2, 0.3]) == 0.0
    assert downside_deviation([0.1, 0.2], target=0.15) == pytest.approx(np.sqrt(0.00125))


def test_risk_invalid_params_raise():
    with pytest.raises(ValueError):
        _agent(risk_lambda=-1.0)
    with pytest.raises(ValueError):
        _agent(risk_lambda=np.inf)
    with pytest.raises(ValueError):
        _agent(risk_target=np.nan)
    with pytest.raises(ValueError):
        downside_penalized_reward(0.0, risk_lambda=-0.1)
    with pytest.raises(ValueError):
        downside_penalized_reward(np.inf)
    with pytest.raises(ValueError):
        downside_deviation([])
    with pytest.raises(ValueError):
        downside_deviation([0.1, np.nan])
    agent = _agent()
    with pytest.raises(ValueError):
        agent.risk_adjusted_reward(0.0, coefficient=-1.0)
    before = agent.AdvW.copy()
    with pytest.raises(ValueError):
        agent.train_step(np.zeros(4), 0, 0.0, np.zeros(4), False, risk_lambda=-1.0)
    assert np.array_equal(agent.AdvW, before)  # validación antes de mutar


# --- destilación de política a árbol -------------------------------------


def _synthetic_rule(n=200, seed=0):
    rng = np.random.default_rng(seed)
    states = rng.normal(size=(n, 3))
    actions = (states[:, 0] > 0).astype(int)
    return states, actions


def test_distillation_fits_synthetic_rule():
    states, actions = _synthetic_rule()
    tree = fit_policy_tree(states, actions, max_depth=1)
    assert tree.tree_.max_depth <= 1
    assert tree.score(states, actions) == pytest.approx(1.0)
    assert list(tree.predict(np.array([[2.0, 0.0, 0.0], [-2.0, 0.0, 0.0]]))) == [1, 0]


def test_distillation_predicts_majority_action():
    states = np.zeros((20, 2))
    actions = np.full(20, 2)
    tree = fit_policy_tree(states, actions)
    assert list(tree.predict(np.array([[999.0, -999.0], [1.0, 2.0]]))) == [2, 2]


def test_distill_policy_from_agent_and_callable():
    states, actions = _synthetic_rule()
    tree = distill_policy(lambda s: int(s[0] > 0), states, max_depth=1)
    assert tree.score(states, actions) == pytest.approx(1.0)

    agent = _agent()
    agent.Vw[:] = 0.0
    agent.AdvW[:] = 0.0
    agent.AdvB[:] = [-10.0, 10.0, -10.0]  # la acción 1 domina siempre
    # el agente es de dimensión 4; se añade una columna nula a los estados
    agent_states = np.column_stack([states, np.zeros(len(states))])
    collected = collect_policy_actions(agent, agent_states)
    assert np.array_equal(collected, np.ones(len(states), dtype=int))
    distilled = distill_policy(agent, agent_states)
    assert set(distilled.predict(agent_states)) == {1}


def test_collect_policy_actions_from_q_values_only():
    class QOnly:
        def q_values(self, state):
            return np.array([0.0, float(state[0]), -1.0])

    states = np.array([[1.0, 0.0], [-1.0, 0.0], [0.0, 0.0]])
    assert list(collect_policy_actions(QOnly(), states)) == [1, 0, 0]


def test_tree_to_text_mentions_features():
    states, actions = _synthetic_rule()
    tree = fit_policy_tree(states, actions, max_depth=1)
    text = tree_to_text(tree, feature_names=["ret0", "ret1", "pos"])
    assert "ret0" in text


def test_distillation_invalid_params_raise():
    states, actions = _synthetic_rule(n=10)
    with pytest.raises(ValueError):
        fit_policy_tree(np.empty((0, 3)), np.empty((0,), dtype=int))
    with pytest.raises(ValueError):
        fit_policy_tree(states, actions[:-1])  # longitudes distintas
    with pytest.raises(ValueError):
        fit_policy_tree(states.ravel(), actions)  # estados 1D
    with pytest.raises(ValueError):
        bad = states.copy()
        bad[0, 0] = np.nan
        fit_policy_tree(bad, actions)
    with pytest.raises(ValueError):
        fit_policy_tree(states, -actions - 1)  # acciones negativas
    with pytest.raises(ValueError):
        fit_policy_tree(states, actions, max_depth=0)
    with pytest.raises(ValueError):
        fit_policy_tree(states, actions, max_depth=1.5)
    with pytest.raises(ValueError):
        fit_policy_tree(states, actions, min_samples_split=1)
    with pytest.raises(TypeError):
        collect_policy_actions(42, states)
    with pytest.raises(ValueError):
        tree_to_text(fit_policy_tree(states, actions), feature_names=["only_one"])
