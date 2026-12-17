"""Cobertura de inversion/risk/risk_of_ruin.py (Monte Carlo de ruina)."""

import numpy as np
import pandas as pd
import pytest

from inversion.risk.risk_of_ruin import (
    correlated_bankroll_report,
    drawdown_risk_report,
    is_acceptable_risk,
    kelly_fraction_for_target_risk,
    simulate_bankroll_fixed_stake,
    simulate_bankroll_trajectories,
    simulate_correlated_bankroll,
)

TRAJ_KEYS = {
    "trajectories", "final_bankrolls", "max_drawdowns", "prob_ruin",
    "prob_drawdown_30pct", "prob_drawdown_50pct", "median_final",
    "mean_final", "percentile_5", "percentile_95", "sharpe_ratio",
}


# ── simulate_bankroll_trajectories ─────────────────────────────────────────

def test_trajectories_invalid_params_return_ruin():
    res = simulate_bankroll_trajectories(
        avg_odds=1.0, n_positions=5, n_simulations=7
    )
    assert set(res) == TRAJ_KEYS
    assert res["prob_ruin"] == 1.0
    assert res["prob_drawdown_30pct"] == 1.0
    assert res["prob_drawdown_50pct"] == 1.0
    assert res["trajectories"].shape == (7, 5)
    assert np.all(res["trajectories"][:, 0] == 1000.0)
    assert res["median_final"] == 0.0
    assert res["sharpe_ratio"] == 0.0


@pytest.mark.parametrize("kwargs", [
    {"win_rate": 0.0},
    {"initial_bankroll": 0.0},
    {"initial_bankroll": -10.0},
])
def test_trajectories_other_invalid_params(kwargs):
    res = simulate_bankroll_trajectories(n_positions=3, n_simulations=4, **kwargs)
    assert res["prob_ruin"] == 1.0


def test_trajectories_no_edge_keeps_bankroll_flat():
    # win_rate 0.4 con odds 2.0 → Kelly crudo negativo → stake 0 → bankroll plano
    res = simulate_bankroll_trajectories(
        win_rate=0.4, avg_odds=2.0, n_positions=20, n_simulations=50, seed=1
    )
    assert np.all(res["trajectories"] == 1000.0)
    assert res["prob_ruin"] == 0.0
    assert res["prob_drawdown_30pct"] == 0.0
    assert res["median_final"] == 1000.0
    assert res["mean_final"] == 1000.0
    assert res["sharpe_ratio"] == 0.0


def test_trajectories_shapes_and_consistency():
    res = simulate_bankroll_trajectories(
        win_rate=0.55, avg_odds=2.0, n_positions=60,
        n_simulations=200, seed=42,
    )
    traj = res["trajectories"]
    assert traj.shape == (200, 60)
    assert np.allclose(res["final_bankrolls"], traj[:, -1])
    assert np.all(res["max_drawdowns"] >= 0.0)
    assert np.all(res["max_drawdowns"] <= 1.0)
    assert 0.0 <= res["prob_ruin"] <= 1.0
    assert res["prob_drawdown_50pct"] <= res["prob_drawdown_30pct"] <= 1.0
    assert res["percentile_5"] <= res["median_final"] <= res["percentile_95"]


def test_trajectories_deterministic_with_seed():
    a = simulate_bankroll_trajectories(n_positions=30, n_simulations=50, seed=7)
    b = simulate_bankroll_trajectories(n_positions=30, n_simulations=50, seed=7)
    assert np.array_equal(a["trajectories"], b["trajectories"])


# ── simulate_bankroll_fixed_stake ─────────────────────────────────────────

KEYS_FIXED = {
    "prob_ruin", "prob_drawdown_30pct", "prob_drawdown_50pct",
    "median_final", "mean_final", "percentile_5", "percentile_95",
}


@pytest.mark.parametrize("kwargs", [
    {"initial_bankroll": 0.0},
    {"avg_odds": 1.0},
    {"win_rate": 0.0},
    {"win_rate": 1.0},
    {"stake_pct": 0.0},
])
def test_fixed_stake_invalid_params(kwargs):
    res = simulate_bankroll_fixed_stake(n_positions=5, n_simulations=5, **kwargs)
    assert set(res) == KEYS_FIXED
    assert res["prob_ruin"] == 1.0
    assert res["median_final"] == 0.0


def test_fixed_stake_positive_edge_grows_bankroll():
    res = simulate_bankroll_fixed_stake(
        win_rate=0.6, avg_odds=2.0, stake_pct=0.01,
        n_positions=100, n_simulations=300, seed=42,
    )
    assert set(res) == KEYS_FIXED
    assert res["median_final"] > 1000.0
    assert res["percentile_5"] <= res["median_final"] <= res["percentile_95"]


def test_fixed_stake_losing_edge_shrinks_bankroll():
    res = simulate_bankroll_fixed_stake(
        win_rate=0.4, avg_odds=2.0, stake_pct=0.01,
        n_positions=100, n_simulations=100, seed=42,
    )
    assert res["median_final"] < 1000.0


# ── simulate_correlated_bankroll ─────────────────────────────────────────

def _bets(n=5, **extra):
    data = {"p_win": [0.55] * n, "odds": [2.0] * n}
    data.update(extra)
    return pd.DataFrame(data)


def test_correlated_requires_dataframe():
    with pytest.raises(ValueError, match="bets no puede estar vacío"):
        simulate_correlated_bankroll(None)
    with pytest.raises(ValueError, match="bets no puede estar vacío"):
        simulate_correlated_bankroll(pd.DataFrame())


def test_correlated_requires_columns():
    with pytest.raises(ValueError, match="p_win"):
        simulate_correlated_bankroll(pd.DataFrame({"odds": [2.0]}))


@pytest.mark.parametrize("kwargs", [
    {"correlation": -0.1},
    {"correlation": 1.0},
    {"n_simulations": 0},
    {"initial_bankroll": 0.0},
    {"stake_pct": 0.0},
    {"max_exposure_pct": 0.0},
    {"liquidity_fraction": 0.0},
    {"kill_switch_drawdown": 0.0},
])
def test_correlated_invalid_params(kwargs):
    with pytest.raises(ValueError):
        simulate_correlated_bankroll(_bets(), **kwargs)


def test_correlated_invalid_p_win():
    with pytest.raises(ValueError, match="p_win"):
        simulate_correlated_bankroll(pd.DataFrame({"p_win": [1.5], "odds": [2.0]}))


def test_correlated_invalid_odds():
    with pytest.raises(ValueError, match="odds"):
        simulate_correlated_bankroll(pd.DataFrame({"p_win": [0.5], "odds": [1.0]}))


def test_correlated_happy_path_with_groups():
    bets = _bets(4, group=["g1", "g1", "g2", "g2"])
    res = simulate_correlated_bankroll(bets, n_simulations=200, seed=42)
    assert res["trajectories"].shape == (200, 4)
    assert res["n_groups"] == 2
    assert res["correlation"] == 0.0
    assert res["seed"] == 42
    assert 0.0 <= res["prob_ruin"] <= 1.0
    assert 0.0 <= res["halted_prob"] <= 1.0
    assert res["prob_drawdown_50pct"] <= res["prob_drawdown_30pct"] <= res["prob_drawdown_15pct"]
    assert res["exposure"]["max_group_exposure_pct"] <= 0.15 + 1e-9


def test_correlated_without_group_each_bet_is_group():
    res = simulate_correlated_bankroll(_bets(4), n_simulations=100, seed=1)
    assert res["n_groups"] == 4


def test_correlated_liquidity_caps_bets():
    bets = _bets(3, liquidity=[1e-6, 1e-6, 1e-6])
    res = simulate_correlated_bankroll(
        bets, n_simulations=100, stake_pct=0.01, liquidity_fraction=0.5, seed=1
    )
    assert res["exposure"]["liquidity_capped_bets"] > 0


def test_correlated_exposure_cap_limits_groups():
    bets = _bets(3, group=["g"] * 3)
    res = simulate_correlated_bankroll(
        bets, n_simulations=100, stake_pct=0.05, max_exposure_pct=0.01, seed=1
    )
    assert res["exposure"]["max_group_exposure_pct"] <= 0.01 + 1e-9


def test_correlated_kill_switch_halts():
    bets = pd.DataFrame({"p_win": [0.01] * 30, "odds": [2.0] * 30})
    res = simulate_correlated_bankroll(
        bets, n_simulations=500, stake_pct=0.2,
        kill_switch_drawdown=0.05, seed=1,
    )
    assert res["halted_prob"] > 0.0


def test_correlated_deterministic_with_seed():
    a = simulate_correlated_bankroll(_bets(4), n_simulations=100, seed=9)
    b = simulate_correlated_bankroll(_bets(4), n_simulations=100, seed=9)
    assert np.array_equal(a["trajectories"], b["trajectories"])


# ── reportes y helpers de decisión ───────────────────────────────────────

def test_correlated_report_contains_metrics():
    res = simulate_correlated_bankroll(_bets(3), n_simulations=50, seed=1)
    report = correlated_bankroll_report(res)
    assert "REPORTE DE BANKROLL CORRELADO" in report
    assert "Simulaciones:" in report
    assert "Probabilidad de ruina" in report
    assert "Exposición" in report


def test_drawdown_report_contains_metrics():
    res = simulate_bankroll_trajectories(n_positions=20, n_simulations=50, seed=1)
    report = drawdown_risk_report(res)
    assert "REPORTE DE RIESGO DE RUINA" in report
    assert "Sharpe ratio" in report


def test_is_acceptable_risk_thresholds():
    ok = {"prob_ruin": 0.0, "prob_drawdown_30pct": 0.05}
    assert is_acceptable_risk(ok) is True
    bad_ruin = {"prob_ruin": 0.01, "prob_drawdown_30pct": 0.0}
    assert is_acceptable_risk(bad_ruin) is False
    bad_dd = {"prob_ruin": 0.0, "prob_drawdown_30pct": 0.5}
    assert is_acceptable_risk(bad_dd) is False
    assert is_acceptable_risk(bad_dd, max_drawdown_30pct=0.6) is True


def test_kelly_fraction_for_target_risk():
    lenient = kelly_fraction_for_target_risk(
        target_max_drawdown_30pct=1.0, n_simulations=50
    )
    strict = kelly_fraction_for_target_risk(
        target_max_drawdown_30pct=0.0, n_simulations=50
    )
    assert 0.0 <= strict <= lenient <= 1.0
    assert lenient > 0.99  # cualquier mid cumple el objetivo → sube al máximo
