"""Cobertura de inversion/risk/governor.py (RISK-014)."""

import json

import numpy as np
import pytest

import inversion.risk.governor as gov
from inversion.risk.governor import (
    GovernorDecision,
    RiskGovernor,
    apply_governor_to_signals,
    bootstrap_ruin,
)


# ── bootstrap_ruin ─────────────────────────────────────────────────────────

def test_bootstrap_ruin_empty_returns_one():
    assert bootstrap_ruin(np.array([])) == 1.0


def test_bootstrap_ruin_positive_returns_never_ruin():
    # retornos +50% por apuesta → bankroll explota, nunca cae bajo 0.5
    assert bootstrap_ruin(np.full(30, 0.5), n_sims=50, horizon=20) == 0.0


def test_bootstrap_ruin_total_loss_is_certain():
    assert bootstrap_ruin(np.full(30, -1.0), n_sims=50, horizon=20) == 1.0


def test_bootstrap_ruin_ruin_level_semantics():
    flat = np.zeros(30)  # bankroll constante 1.0
    assert bootstrap_ruin(flat, n_sims=50, horizon=20, ruin_level=0.5) == 0.0
    assert bootstrap_ruin(flat, n_sims=50, horizon=20, ruin_level=2.0) == 1.0


def test_bootstrap_ruin_deterministic_with_seed():
    r = np.linspace(-1.0, 1.0, 40)
    a = bootstrap_ruin(r, n_sims=100, horizon=30, seed=3)
    b = bootstrap_ruin(r, n_sims=100, horizon=30, seed=3)
    assert a == b
    assert 0.0 <= a <= 1.0


# ── estado del gobernador ─────────────────────────────────────────────────

def test_governor_initial_sector_state(tmp_path):
    g = RiskGovernor(state_path=tmp_path / "state.json")
    assert g.state("laliga") == {
        "pause": 0, "half": 0, "last_event": None, "manual_reset_at": None,
    }


def test_governor_corrupt_state_file_falls_back(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{not json", encoding="utf-8")
    g = RiskGovernor(state_path=path)
    assert g.state("laliga")["pause"] == 0


def test_governor_persists_state_between_instances(tmp_path):
    path = tmp_path / "state.json"
    g = RiskGovernor(state_path=path)
    g.evaluate(
        "laliga",
        recent_results=[False] * 10,
        expected_win_rate=0.5,
        returns=[],
        brier_series=[],
    )
    assert json.loads(path.read_text(encoding="utf-8"))["sectors"]["laliga"]["pause"] == gov.CB_COOLDOWN
    g2 = RiskGovernor(state_path=path)
    assert g2.state("laliga")["pause"] == gov.CB_COOLDOWN


def test_governor_reset_sector_and_all(tmp_path):
    path = tmp_path / "state.json"
    g = RiskGovernor(state_path=path)
    g.evaluate("a", recent_results=[False] * 10, expected_win_rate=0.5,
               returns=[], brier_series=[])
    g.evaluate("b", recent_results=[False] * 10, expected_win_rate=0.5,
               returns=[], brier_series=[])
    g.reset("a")
    assert g.state("a")["pause"] == 0
    assert g.state("a")["manual_reset_at"] is True
    assert g.state("b")["pause"] == gov.CB_COOLDOWN
    g.reset(None, manual=False)
    assert g.state("a")["pause"] == 0
    assert g.state("b")["pause"] == 0


# ── evaluate ─────────────────────────────────────────────────────────────

def test_governor_no_triggers_multiplier_one(tmp_path):
    g = RiskGovernor(state_path=tmp_path / "state.json")
    dec = g.evaluate(
        "laliga",
        recent_results=[True] * 10,
        expected_win_rate=0.5,
        returns=[0.1] * 10,
        brier_series=[0.2] * 10,
    )
    assert isinstance(dec, GovernorDecision)
    assert dec.stake_multiplier == 1.0
    assert dec.reasons == ()
    assert dec.sector == "laliga"


def test_governor_circuit_breaker_audit_pauses(tmp_path):
    g = RiskGovernor(state_path=tmp_path / "state.json")
    dec = g.evaluate(
        "laliga",
        recent_results=[False] * 10,
        expected_win_rate=0.5,
        returns=[], brier_series=[],
    )
    assert dec.stake_multiplier == 0.0
    assert "circuit_breaker:audit" in dec.reasons
    assert dec.state["pause"] == gov.CB_COOLDOWN
    assert dec.state["last_event"] == "circuit_breaker"


def test_governor_active_pause_discounts_once(tmp_path):
    g = RiskGovernor(state_path=tmp_path / "state.json")
    g.evaluate("laliga", recent_results=[False] * 10, expected_win_rate=0.5,
               returns=[], brier_series=[])
    dec = g.evaluate("laliga", recent_results=[], expected_win_rate=0.5,
                     returns=[], brier_series=[])
    assert dec.stake_multiplier == 0.0
    assert dec.reasons == ("circuit_breaker:pause",)
    assert dec.state["pause"] == gov.CB_COOLDOWN - 1


def test_governor_pause_not_discounted_without_update(tmp_path):
    g = RiskGovernor(state_path=tmp_path / "state.json")
    g.evaluate("laliga", recent_results=[False] * 10, expected_win_rate=0.5,
               returns=[], brier_series=[])
    dec = g.evaluate("laliga", recent_results=[], expected_win_rate=0.5,
                     returns=[], brier_series=[], update=False)
    assert dec.stake_multiplier == 0.0
    assert dec.state["pause"] == gov.CB_COOLDOWN


def test_governor_risk_of_ruin_halves_stake(tmp_path):
    g = RiskGovernor(state_path=tmp_path / "state.json")
    dec = g.evaluate(
        "laliga",
        recent_results=[],
        expected_win_rate=0.5,
        returns=[-1.0] * gov.RUIN_WINDOW,
        brier_series=[],
    )
    assert dec.stake_multiplier == 0.5
    assert dec.reasons == ("risk_of_ruin:1.000",)
    assert dec.state["half"] == gov.RUIN_COOLDOWN
    assert dec.state["last_event"] == "risk_of_ruin"


def test_governor_active_half_discounts_once(tmp_path):
    g = RiskGovernor(state_path=tmp_path / "state.json")
    g.evaluate("laliga", recent_results=[], expected_win_rate=0.5,
               returns=[-1.0] * gov.RUIN_WINDOW, brier_series=[])
    dec = g.evaluate("laliga", recent_results=[], expected_win_rate=0.5,
                     returns=[], brier_series=[])
    assert dec.stake_multiplier == 0.5
    assert dec.reasons == ("risk:half",)
    assert dec.state["half"] == gov.RUIN_COOLDOWN - 1


def test_governor_change_point_halves_stake(tmp_path):
    g = RiskGovernor(state_path=tmp_path / "state.json")
    brier = [0.2] * gov.CP_BASELINE + [0.9] * 10
    dec = g.evaluate(
        "laliga",
        recent_results=[],
        expected_win_rate=0.5,
        returns=[],
        brier_series=brier,
    )
    assert dec.stake_multiplier == 0.5
    assert "change_point:up" in dec.reasons
    assert dec.state["half"] == gov.CP_COOLDOWN
    assert dec.state["last_event"] == "change_point"


# ── apply_governor_to_signals ────────────────────────────────────────────

def test_apply_governor_is_noop_without_flag(monkeypatch):
    monkeypatch.delenv("EDGEBET_RISK_GOVERNOR", raising=False)
    signals = [{"sector": "laliga", "stake": 10.0}]
    out = apply_governor_to_signals(signals)
    assert out is signals
    assert "_governor_multiplier" not in signals[0]


def test_apply_governor_with_flag_scales_stake(monkeypatch, tmp_path):
    monkeypatch.setenv("EDGEBET_RISK_GOVERNOR", "1")
    monkeypatch.setattr(
        gov, "_load_sector_history", lambda sector: {"won": [], "p": [], "ret": [], "brier": []}
    )
    signals = [{"sector": "laliga", "stake": 10.0}]
    out = apply_governor_to_signals(signals, state_path=tmp_path / "state.json")
    assert out[0]["stake"] == 10.0
    assert out[0]["_governor_multiplier"] == 1.0
    assert "_governor_reason" not in out[0]


def test_apply_governor_pauses_on_bad_history(monkeypatch, tmp_path):
    monkeypatch.setenv("EDGEBET_RISK_GOVERNOR", "1")
    monkeypatch.setattr(
        gov, "_load_sector_history",
        lambda sector: {"won": [False] * 10, "p": [0.5] * 10,
                        "ret": [0.0] * 10, "brier": [0.0] * 10},
    )
    signals = [{"sector": "laliga", "stake": 10.0}]
    out = apply_governor_to_signals(signals, state_path=tmp_path / "state.json")
    assert out[0]["stake"] == 0.0
    assert out[0]["_governor_multiplier"] == 0.0
    assert "circuit_breaker:audit" in out[0]["_governor_reason"]


def test_apply_governor_defaults_sector(monkeypatch, tmp_path):
    monkeypatch.setenv("EDGEBET_RISK_GOVERNOR", "1")
    seen = []
    monkeypatch.setattr(
        gov, "_load_sector_history",
        lambda sector: seen.append(sector) or {"won": [], "p": [], "ret": [], "brier": []},
    )
    apply_governor_to_signals([{"stake": 1.0}], state_path=tmp_path / "state.json")
    assert seen == ["laliga"]


def test_load_sector_history_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(gov, "HISTORY_DIR", tmp_path)
    assert gov._load_sector_history("nope") == {"won": [], "p": [], "ret": [], "brier": []}


def test_load_sector_history_reads_csv(tmp_path, monkeypatch):
    import pandas as pd
    monkeypatch.setattr(gov, "HISTORY_DIR", tmp_path)
    pd.DataFrame({
        "date": ["2026-01-01", "2026-01-02"],
        "ev": [0.1, -0.2],
        "odds": [2.0, 1.5],
        "won": [1, 0],
    }).to_csv(tmp_path / "laliga.csv", index=False)
    hist = gov._load_sector_history("laliga")
    assert hist["won"] == [True, False]
    assert hist["p"][0] == pytest.approx((0.1 + 1.0) / 2.0)
    assert hist["ret"] == [pytest.approx(1.0), pytest.approx(-1.0)]
    assert hist["brier"][1] == pytest.approx(((-0.2 + 1.0) / 1.5 - 0) ** 2)
