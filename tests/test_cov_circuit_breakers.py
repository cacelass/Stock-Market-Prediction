"""Cobertura de inversion/risk/circuit_breakers.py."""

from datetime import datetime, timedelta

import pytest

from inversion.risk.circuit_breakers import (
    BreakerState,
    CircuitBreakerEngine,
    CircuitBreakerEvent,
    SystemState,
    _severity_for,
)


NOW = datetime(2026, 1, 15, 12, 0, 0)


# ── helpers de estado ──────────────────────────────────────────────────────

def test_severity_for_each_state():
    assert _severity_for(BreakerState.ACTIVE) == "warning"
    assert _severity_for(BreakerState.SEMI_PAUSED) == "warning"
    assert _severity_for(BreakerState.PAUSED) == "critical"
    assert _severity_for(BreakerState.AUDIT) == "emergency"


def test_engine_starts_active():
    eng = CircuitBreakerEngine()
    state = eng.get_state()
    assert isinstance(state, SystemState)
    assert state.state == BreakerState.ACTIVE
    assert state.stake_multiplier == 1.0
    assert state.active_breakers == []
    assert state.last_event is None
    assert state.audit_required is False
    assert state.events_history == []


# ── CB1: odds api health ──────────────────────────────────────────────────

def test_odds_api_healthy_returns_none():
    assert CircuitBreakerEngine().check_odds_api_health(True, NOW) is None


def test_odds_api_down_pauses_system():
    eng = CircuitBreakerEngine()
    event = eng.check_odds_api_health(False, NOW)
    assert isinstance(event, CircuitBreakerEvent)
    assert event.breaker_name == "odds_api_health"
    assert event.severity == "critical"
    assert event.action_taken == "pause"
    assert event.details == {"api_available": False, "last_fetch_time": NOW}
    state = eng.get_state()
    assert state.state == BreakerState.PAUSED
    assert state.stake_multiplier == 0.0
    assert "odds_api_health" in state.active_breakers
    assert state.last_event is event


# ── CB2: staleness ────────────────────────────────────────────────────────

def test_fresh_odds_no_event():
    eng = CircuitBreakerEngine()
    assert eng.check_odds_staleness(NOW - timedelta(hours=1), current_time=NOW) is None


def test_stale_odds_semi_pauses():
    eng = CircuitBreakerEngine(odds_staleness_hours=2.0)
    event = eng.check_odds_staleness(NOW - timedelta(hours=3), current_time=NOW)
    assert event is not None
    assert event.breaker_name == "odds_staleness"
    assert event.action_taken == "reduce_stake"
    assert event.details["staleness_hours"] == pytest.approx(3.0)
    assert event.details["threshold_hours"] == 2.0
    state = eng.get_state()
    assert state.state == BreakerState.SEMI_PAUSED
    assert state.stake_multiplier == 0.5


def test_staleness_uses_now_when_no_current_time():
    eng = CircuitBreakerEngine(odds_staleness_hours=1.0)
    old = datetime.now() - timedelta(hours=5)
    assert eng.check_odds_staleness(old) is not None


# ── CB3: price mismatch ──────────────────────────────────────────────────

def test_price_mismatch_zero_predicted_returns_none():
    assert CircuitBreakerEngine().check_price_mismatch(0.0, 2.0) is None


def test_price_mismatch_within_threshold_returns_none():
    # |2.0 - 2.05| / 2.0 = 2.5% < 5%
    assert CircuitBreakerEngine().check_price_mismatch(2.0, 2.05) is None


def test_price_mismatch_triggers_recalc():
    eng = CircuitBreakerEngine(price_mismatch_pct=0.05)
    event = eng.check_price_mismatch(2.0, 2.5)
    assert event is not None
    assert event.breaker_name == "price_mismatch"
    assert event.action_taken == "recalc_ev"
    assert event.details["mismatch_pct"] == pytest.approx(0.25)
    assert eng.get_state().state == BreakerState.SEMI_PAUSED


# ── CB4: duplicate bet ───────────────────────────────────────────────────

def test_duplicate_bet_blocks():
    eng = CircuitBreakerEngine()
    event = eng.check_duplicate_bet("b1", ["b0", "b1"])
    assert event is not None
    assert event.breaker_name == "duplicate_bet"
    assert event.action_taken == "block"
    assert eng.get_state().state == BreakerState.PAUSED


def test_duplicate_bet_new_bet_passes():
    assert CircuitBreakerEngine().check_duplicate_bet("b2", ["b0", "b1"]) is None


def test_duplicate_bet_handles_none_recent_list():
    assert CircuitBreakerEngine().check_duplicate_bet("b1", None) is None


# ── CB5: abnormal losses ─────────────────────────────────────────────────

def test_abnormal_losses_empty_returns_none():
    assert CircuitBreakerEngine().check_abnormal_losses([]) is None


def test_abnormal_losses_good_results_returns_none():
    eng = CircuitBreakerEngine()
    assert eng.check_abnormal_losses([True, False, True, True, False] * 4) is None


def test_abnormal_losses_trigger_audit():
    eng = CircuitBreakerEngine(loss_window_size=10, loss_threshold_pct=0.30)
    # win_rate = 0/10 = 0 < 0.5 - 0.30 = 0.20
    event = eng.check_abnormal_losses([False] * 10, win_rate_expected=0.5)
    assert event is not None
    assert event.breaker_name == "abnormal_losses"
    assert event.action_taken == "audit"
    assert event.severity == "emergency"
    assert event.details["win_rate"] == 0.0
    assert event.details["window_size"] == 10
    state = eng.get_state()
    assert state.state == BreakerState.AUDIT
    assert state.audit_required is True
    assert state.stake_multiplier == 0.0


def test_abnormal_losses_uses_only_last_window():
    eng = CircuitBreakerEngine(loss_window_size=5, loss_threshold_pct=0.30)
    # últimos 5: 4 wins de 5 → win_rate 0.8, no dispara aunque haya pérdidas antes
    results = [False] * 20 + [True, True, True, True, False]
    assert eng.check_abnormal_losses(results) is None


# ── ranking de estados y agregación ──────────────────────────────────────

def test_state_only_escalates_not_downgrades():
    eng = CircuitBreakerEngine()
    eng.check_abnormal_losses([False] * 10)  # AUDIT
    eng.check_odds_api_health(False)          # PAUSED (menor)
    state = eng.get_state()
    assert state.state == BreakerState.AUDIT
    assert state.stake_multiplier == 0.0
    assert state.active_breakers == ["abnormal_losses", "odds_api_health"]


def test_active_breakers_not_duplicated():
    eng = CircuitBreakerEngine()
    eng.check_odds_api_health(False)
    eng.check_odds_api_health(False)
    assert eng.get_state().active_breakers.count("odds_api_health") == 1
    assert len(eng.get_state().events_history) == 2


def test_evaluate_all_empty_context_keeps_active():
    eng = CircuitBreakerEngine()
    state = eng.evaluate_all({})
    assert state.state == BreakerState.ACTIVE
    assert state.stake_multiplier == 1.0


def test_evaluate_all_none_context():
    state = CircuitBreakerEngine().evaluate_all(None)
    assert state.state == BreakerState.ACTIVE


def test_evaluate_all_with_full_context():
    eng = CircuitBreakerEngine()
    state = eng.evaluate_all({
        "api_available": False,
        "last_fetch_time": NOW,
        "odds_timestamp": NOW - timedelta(hours=48),
        "current_time": NOW,
        "predicted_odds": 2.0,
        "actual_odds": 3.0,
        "bet_id": "b1",
        "recent_bets": ["b1"],
        "recent_results": [False] * 10,
        "win_rate_expected": 0.5,
    })
    assert state.state == BreakerState.AUDIT  # el más severo
    assert set(state.active_breakers) == {
        "odds_api_health", "odds_staleness", "price_mismatch",
        "duplicate_bet", "abnormal_losses",
    }
    assert len(state.events_history) == 5
    assert state.audit_required is True


def test_evaluate_all_aliases_for_context_keys():
    eng = CircuitBreakerEngine()
    state = eng.evaluate_all({
        "last_odds_fetch": NOW,
        "api_available": False,
        "odds_time": NOW - timedelta(hours=48),
        "now": NOW,
        "predicted": 2.0,
        "actual": 3.0,
        "recent_bet_ids": ["b1"],
        "bet_id": "b1",
        "results": [False] * 10,
    })
    assert set(state.active_breakers) == {
        "odds_api_health", "odds_staleness", "price_mismatch",
        "duplicate_bet", "abnormal_losses",
    }


def test_evaluate_all_resets_previous_evaluation_but_keeps_history():
    eng = CircuitBreakerEngine()
    eng.check_odds_api_health(False)
    state = eng.evaluate_all({})
    assert state.state == BreakerState.ACTIVE
    assert state.active_breakers == []
    assert len(state.events_history) == 1  # histórico preservado


def test_get_state_returns_copies():
    eng = CircuitBreakerEngine()
    eng.check_odds_api_health(False)
    state = eng.get_state()
    state.active_breakers.append("mutado")
    state.events_history.clear()
    fresh = eng.get_state()
    assert fresh.active_breakers == ["odds_api_health"]
    assert len(fresh.events_history) == 1


# ── reset ────────────────────────────────────────────────────────────────

def test_reset_clears_state():
    eng = CircuitBreakerEngine()
    eng.check_abnormal_losses([False] * 10)
    state = eng.reset()
    assert state.state == BreakerState.ACTIVE
    assert state.stake_multiplier == 1.0
    assert state.audit_required is False
    assert state.active_breakers == []


def test_reset_manual_releases_reserve():
    eng = CircuitBreakerEngine()
    assert eng._reserve_locked is True
    eng.reset(manual=True)
    assert eng._reserve_locked is False
    eng2 = CircuitBreakerEngine()
    eng2.reset(manual=False)
    assert eng2._reserve_locked is True
