"""
ev_calculator.py — Cálculo de expected value para sizing de posiciones.

Adaptado de edgebet para uso en trading/inversión.
"""
from __future__ import annotations

KELLY_EV_FRACTION: float = 0.10
MAX_STAKE_PCT: float = 0.03
MIN_STAKE_PCT: float = 0.005


def kelly_pct_conservative(
    p_model: float,
    p_implied: float,
    odds: float,
    fraction: float = KELLY_EV_FRACTION,
    max_pct: float = MAX_STAKE_PCT,
    confidence: str = "MEDIA",
    league: str = "",
) -> float:
    """
    Porcentaje conservador del bankroll según Kelly.
    
    Usa p_conservadora = max(p_modelo, p_mercado) para ser conservador.
    """
    if odds <= 1.0:
        return 0.0
    b = odds - 1.0
    p_conservadora = max(p_model, p_implied)
    f_full = (p_conservadora * b - (1.0 - p_conservadora)) / b
    if f_full <= 0:
        return 0.0
    conf_mult = {"ALTA": 1.0, "MEDIA": 0.85, "BAJA": 0.50}
    adjusted = f_full * fraction * conf_mult.get(confidence, 0.85)
    return float(max(adjusted, MIN_STAKE_PCT)) if adjusted > 0 else 0.0
