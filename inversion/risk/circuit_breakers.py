"""Sistema de circuit breakers para protección del motor de apuestas.

Interrumpe la ejecución automática cuando se detectan condiciones anómalas:
API de cuotas caída, cuotas desactualizadas, desajustes de precio, apuestas
duplicadas o pérdidas anormales. Mantiene un estado global (activo /
semi-pausado / pausado / auditoría) y un historial de eventos disparados.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, Any
logger = logging.getLogger(__name__)


class BreakerState(Enum):
    ACTIVE = "active"
    SEMI_PAUSED = "semi_paused"
    PAUSED = "paused"
    AUDIT = "audit"


_STATE_RANK = {
    BreakerState.ACTIVE: 0,
    BreakerState.SEMI_PAUSED: 1,
    BreakerState.PAUSED: 2,
    BreakerState.AUDIT: 3,
}

_STATE_MULTIPLIER = {
    BreakerState.ACTIVE: 1.0,
    BreakerState.SEMI_PAUSED: 0.5,
    BreakerState.PAUSED: 0.0,
    BreakerState.AUDIT: 0.0,
}


@dataclass(frozen=True)
class CircuitBreakerEvent:
    """Evento de activación de un circuit breaker."""

    breaker_name: str
    triggered_at: datetime
    reason: str
    severity: str  # "warning", "critical", "emergency"
    action_taken: str  # "reduce_stake", "pause", "audit", ...
    details: dict[str, Any]


@dataclass(frozen=True)
class SystemState:
    """Estado global del sistema de protección."""

    state: BreakerState
    active_breakers: list[str]
    stake_multiplier: float  # 1.0, 0.5, 0.0
    last_event: CircuitBreakerEvent | None
    audit_required: bool
    events_history: list[CircuitBreakerEvent]


def _severity_for(state: BreakerState) -> str:
    if state == BreakerState.SEMI_PAUSED:
        return "warning"
    if state == BreakerState.PAUSED:
        return "critical"
    if state == BreakerState.AUDIT:
        return "emergency"
    return "warning"


class CircuitBreakerEngine:
    """Motor de circuit breakers."""

    def __init__(
        self,
        odds_staleness_hours: float = 24.0,
        price_mismatch_pct: float = 0.05,
        duplicate_window_minutes: int = 5,
        loss_window_size: int = 10,
        loss_threshold_pct: float = 0.30,
        reserve_pct: float = 0.10,
    ) -> None:
        self.odds_staleness_hours = odds_staleness_hours
        self.price_mismatch_pct = price_mismatch_pct
        self.duplicate_window_minutes = duplicate_window_minutes
        self.loss_window_size = loss_window_size
        self.loss_threshold_pct = loss_threshold_pct
        self.reserve_pct = reserve_pct

        self._state: BreakerState = BreakerState.ACTIVE
        self._active_breakers: list[str] = []
        self._stake_multiplier: float = 1.0
        self._audit_required: bool = False
        self._last_event: CircuitBreakerEvent | None = None
        self._events_history: list[CircuitBreakerEvent] = []
        self._reserve_locked: bool = True

    # ── helpers ──────────────────────────────────────────────────────────────

    def _register_event(
        self, breaker_name: str, state: BreakerState, reason: str, action: str, details: dict[str, Any]
    ) -> CircuitBreakerEvent:
        event = CircuitBreakerEvent(
            breaker_name=breaker_name,
            triggered_at=datetime.now(),
            reason=reason,
            severity=_severity_for(state),
            action_taken=action,
            details=details,
        )
        self._events_history.append(event)
        if breaker_name not in self._active_breakers:
            self._active_breakers.append(breaker_name)
        if _STATE_RANK[state] > _STATE_RANK[self._state]:
            self._state = state
            self._stake_multiplier = _STATE_MULTIPLIER[state]
        if state == BreakerState.AUDIT:
            self._audit_required = True
        self._last_event = event
        logger.warning("Circuit breaker triggered: %s - %s", breaker_name, reason)
        return event

    def _state_for(self) -> BreakerState:
        return self._state

    # ── checks ───────────────────────────────────────────────────────────────

    def check_odds_api_health(
        self, api_available: bool, last_fetch_time: Optional[datetime] = None
    ) -> CircuitBreakerEvent | None:
        """CB1: API de cuotas caída → pausar apuestas nuevas."""
        if not api_available:
            return self._register_event(
                "odds_api_health",
                BreakerState.PAUSED,
                "API de cuotas no disponible",
                "pause",
                {"api_available": api_available, "last_fetch_time": last_fetch_time},
            )
        return None

    def check_odds_staleness(
        self, odds_timestamp: datetime, current_time: Optional[datetime] = None
    ) -> CircuitBreakerEvent | None:
        """CB2: Cuotas desactualizadas (> staleness_hours) → rechazar apuesta."""
        if current_time is None:
            current_time = datetime.now()
        delta = current_time - odds_timestamp
        if delta > timedelta(hours=self.odds_staleness_hours):
            return self._register_event(
                "odds_staleness",
                BreakerState.SEMI_PAUSED,
                "Cuotas desactualizadas",
                "reduce_stake",
                {
                    "odds_timestamp": odds_timestamp,
                    "current_time": current_time,
                    "staleness_hours": delta.total_seconds() / 3600.0,
                    "threshold_hours": self.odds_staleness_hours,
                },
            )
        return None

    def check_price_mismatch(
        self, predicted_odds: float, actual_odds: float
    ) -> CircuitBreakerEvent | None:
        """CB3: Diferencia entre cuota prevista y ejecutada > price_mismatch_pct."""
        if predicted_odds == 0:
            return None
        mismatch = abs(predicted_odds - actual_odds) / abs(predicted_odds)
        if mismatch > self.price_mismatch_pct:
            return self._register_event(
                "price_mismatch",
                BreakerState.SEMI_PAUSED,
                "Desajuste de precio entre cuota prevista y ejecutada",
                "recalc_ev",
                {
                    "predicted_odds": predicted_odds,
                    "actual_odds": actual_odds,
                    "mismatch_pct": mismatch,
                    "threshold_pct": self.price_mismatch_pct,
                },
            )
        return None

    def check_duplicate_bet(
        self, bet_id: str, recent_bets: list[str]
    ) -> CircuitBreakerEvent | None:
        """CB4: Apuesta duplicada en ventana temporal → bloquear."""
        if bet_id in (recent_bets or []):
            return self._register_event(
                "duplicate_bet",
                BreakerState.PAUSED,
                "Apuesta duplicada detectada",
                "block",
                {"bet_id": bet_id, "recent_bets": list(recent_bets or [])},
            )
        return None

    def check_abnormal_losses(
        self, recent_results: list[bool], win_rate_expected: float = 0.5
    ) -> CircuitBreakerEvent | None:
        """CB5: Pérdidas anormales en ventana corta → activar revisión."""
        if not recent_results:
            return None
        window = recent_results[-self.loss_window_size :]
        wins = sum(1 for r in window if r)
        win_rate = wins / len(window)
        threshold = win_rate_expected - self.loss_threshold_pct
        if win_rate < threshold:
            return self._register_event(
                "abnormal_losses",
                BreakerState.AUDIT,
                "Pérdidas anormales en ventana corta",
                "audit",
                {
                    "win_rate": win_rate,
                    "win_rate_expected": win_rate_expected,
                    "threshold": threshold,
                    "window_size": len(window),
                },
            )
        return None

    # ── aggregate ────────────────────────────────────────────────────────────

    def evaluate_all(self, context: dict[str, Any]) -> SystemState:
        """Evalúa todos los circuit breakers y devuelve el estado del sistema."""
        # Reset current (not history) for a fresh evaluation.
        self._state = BreakerState.ACTIVE
        self._active_breakers = []
        self._stake_multiplier = 1.0
        self._audit_required = False
        self._last_event = None

        ctx = context or {}
        # CB1
        if "api_available" in ctx:
            self.check_odds_api_health(
                bool(ctx.get("api_available", True)),
                ctx.get("last_fetch_time", ctx.get("last_odds_fetch")),
            )
        # CB2
        odds_ts = ctx.get("odds_timestamp", ctx.get("odds_time", ctx.get("quote_timestamp")))
        if odds_ts is not None:
            self.check_odds_staleness(
                odds_ts, ctx.get("current_time", ctx.get("now"))
            )
        # CB3
        predicted = ctx.get("predicted_odds", ctx.get("predicted"))
        actual = ctx.get("actual_odds", ctx.get("actual"))
        if predicted is not None and actual is not None:
            self.check_price_mismatch(float(predicted), float(actual))
        # CB4
        if "bet_id" in ctx or "recent_bets" in ctx:
            bet_id = ctx.get("bet_id")
            recent_bets = ctx.get("recent_bets", ctx.get("recent_bet_ids", []))
            if bet_id is not None:
                self.check_duplicate_bet(str(bet_id), list(recent_bets or []))
        # CB5
        recent_results = ctx.get("recent_results", ctx.get("results"))
        if recent_results is not None:
            self.check_abnormal_losses(
                list(recent_results),
                float(ctx.get("win_rate_expected", 0.5)),
            )

        return self.get_state()

    def get_state(self) -> SystemState:
        """Devuelve el estado actual del sistema."""
        return SystemState(
            state=self._state,
            active_breakers=list(self._active_breakers),
            stake_multiplier=self._stake_multiplier,
            last_event=self._last_event,
            audit_required=self._audit_required,
            events_history=list(self._events_history),
        )

    def reset(self, manual: bool = False) -> SystemState:
        """Reinicia el sistema. Si manual=True, también libera la reserva."""
        self._state = BreakerState.ACTIVE
        self._active_breakers = []
        self._stake_multiplier = 1.0
        self._audit_required = False
        self._last_event = None
        if manual:
            self._reserve_locked = False
        return self.get_state()
