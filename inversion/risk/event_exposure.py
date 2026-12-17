"""Event exposure tracking por partido (RISK-007).

Cada partido debe tener un event_exposure que sume el stake total apostado
sobre todos sus outcomes. Si event_exposure > umbral, aplicar scaling.

Este módulo calcula y valida la exposición por evento.
"""

from __future__ import annotations

import logging
from typing import Optional, Any
logger = logging.getLogger(__name__)

# Umbral máximo de exposición por evento (2% del bankroll)
EVENT_MAX_EXPOSURE_PCT: float = 0.02  # 2%


def calculate_event_exposure(
    signals: list[dict[str, Any]],
    bankroll: float,
    max_exposure_pct: float = EVENT_MAX_EXPOSURE_PCT,
) -> dict[str, Any]:
    """Calcula la exposición total por partido para una lista de señales.

    Args:
        signals: Lista de señales con 'partido' y 'stake'
        bankroll: Bankroll actual
        max_exposure_pct: Umbral máximo de exposición por partido (default 2%)

    Returns:
        Dict con:
          - event_exposures: {partido: total_stake}
          - blocked_signals: Lista de señales bloqueadas por exceso de exposición
          - valid_signals: Lista de señales válidas
    """
    # Calcular exposición por partido
    event_exposures: dict[str, float] = {}
    for s in signals:
        partido = s.get("partido", "?")
        stake = s.get("stake", 0.0)
        event_exposures[partido] = event_exposures.get(partido, 0.0) + stake

    # Validar exposición por partido
    max_exposure = bankroll * max_exposure_pct
    blocked_signals = []
    valid_signals = []

    for s in signals:
        partido = s.get("partido", "?")
        total_exposure = event_exposures[partido]

        # Añadir event_exposure a la señal
        s["event_exposure"] = total_exposure
        s["event_exposure_pct"] = total_exposure / bankroll if bankroll > 0 else 0.0

        # Verificar si excede el umbral
        if total_exposure > max_exposure:
            s["viable"] = False
            s["_blocked_reason"] = "event_exposure_exceeded"
            s["_note_risk"] = (
                f"⚠️ Exposición partido {partido}: {total_exposure:.2f}€ "
                f"({s['event_exposure_pct']:.1%} > {max_exposure_pct:.0%})"
            )
            blocked_signals.append(s)
        else:
            s["_blocked_reason"] = s.get("_blocked_reason")  # Mantener razón existente
            valid_signals.append(s)

    return {
        "event_exposures": event_exposures,
        "blocked_signals": blocked_signals,
        "valid_signals": valid_signals,
    }


def apply_event_exposure_scaling(
    signals: list[dict[str, Any]],
    bankroll: float,
    max_exposure_pct: float = EVENT_MAX_EXPOSURE_PCT,
) -> list[dict[str, Any]]:
    """Escala stakes para mantener event_exposure dentro del umbral.

    Args:
        signals: Lista de señales
        bankroll: Bankroll actual
        max_exposure_pct: Umbral máximo de exposición por partido

    Returns:
        Lista de señales con stakes escalados si es necesario.
    """
    # Calcular exposición por partido
    event_exposures: dict[str, float] = {}
    for s in signals:
        partido = s.get("partido", "?")
        stake = s.get("stake", 0.0)
        event_exposures[partido] = event_exposures.get(partido, 0.0) + stake

    # Escalar stakes si excede el umbral
    max_exposure = bankroll * max_exposure_pct
    for s in signals:
        partido = s.get("partido", "?")
        total_exposure = event_exposures[partido]

        if total_exposure > max_exposure:
            # Calcular factor de escala
            scale_factor = max_exposure / total_exposure
            original_stake = s.get("stake", 0.0)
            s["stake"] = round(original_stake * scale_factor, 2)
            s["_note_risk"] = (
                f"⚖️ Stake escalado ×{scale_factor:.2f} para mantener "
                f"event_exposure ≤ {max_exposure_pct:.0%}"
            )

    return signals


# ── Prueba unitaria inline ──
if __name__ == "__main__":
    # Test 1: Señales dentro del umbral
    signals = [
        {"partido": "Barcelona vs Real Madrid", "stake": 10.0, "mercado": "Local"},
        {"partido": "Barcelona vs Real Madrid", "stake": 5.0, "mercado": "Empate"},
    ]
    result = calculate_event_exposure(signals, bankroll=1000.0)
    assert result["event_exposures"]["Barcelona vs Real Madrid"] == 15.0
    assert len(result["blocked_signals"]) == 0
    assert len(result["valid_signals"]) == 2
    print("✅ Test 1 passed: señales dentro del umbral")

    # Test 2: Señales que exceden el umbral
    signals = [
        {"partido": "Barcelona vs Real Madrid", "stake": 30.0, "mercado": "Local"},
        {"partido": "Barcelona vs Real Madrid", "stake": 10.0, "mercado": "Empate"},
    ]
    result = calculate_event_exposure(signals, bankroll=1000.0, max_exposure_pct=0.02)
    # 40€ > 2% de 1000€ = 20€ → bloqueado
    assert result["event_exposures"]["Barcelona vs Real Madrid"] == 40.0
    assert len(result["blocked_signals"]) == 2
    assert len(result["valid_signals"]) == 0
    print("✅ Test 2 passed: señales que exceden el umbral bloqueadas")

    # Test 3: Escalado de stakes
    signals = [
        {"partido": "Barcelona vs Real Madrid", "stake": 30.0, "mercado": "Local"},
    ]
    scaled = apply_event_exposure_scaling(signals, bankroll=1000.0, max_exposure_pct=0.02)
    # 30€ > 20€ → escala a 20€
    assert scaled[0]["stake"] == 20.0
    print("✅ Test 3 passed: escalado de stakes correcto")

    print("\n✅ all inline tests passed")
