# DEPRECATED: Sports-specific market logic (goals, settlement, etc.)
# Adapted from edgebet. For stock market data, use inversion.risk/ and inversion.features/ instead.
# DEPRECATED: Sports-specific market logic (goals, settlement, etc.)
# Adapted from edgebet. For stock market data, use inversion.risk/ and inversion.features/ instead.
"""Motor de liquidación para apuestas simples y combinadas.

Calcula el resultado (ganancia/pérdida) de una apuesta basándose
en el resultado real del partido.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import numpy as np


@dataclass
class SettlementResult:
    """Resultado de liquidación de una apuesta."""
    won: bool
    pushed: bool = False
    payout: float = 0.0       # Multiplicador de la cuota (0, 1, o odds)
    profit: float = 0.0       # Ganancia neta (payout - 1)
    details: str = ""


def settle_binary(
    selection_won: bool,
    odds: float,
    stake: float = 1.0,
) -> SettlementResult:
    """Liquida una apuesta binaria (win/lose)."""
    if selection_won:
        return SettlementResult(won=True, payout=odds, profit=stake * (odds - 1))
    return SettlementResult(won=False, payout=0.0, profit=-stake)


def settle_over_under(
    actual_value: float,
    line: float,
    bet_over: bool,
    odds: float,
    stake: float = 1.0,
) -> SettlementResult:
    """Liquida una apuesta Over/Under."""
    if actual_value == line:
        # Push
        return SettlementResult(won=False, pushed=True, payout=1.0, profit=0.0,
                                details=f"push at {line}")
    won = (actual_value > line) if bet_over else (actual_value < line)
    if won:
        return SettlementResult(won=True, payout=odds, profit=stake * (odds - 1))
    return SettlementResult(won=False, payout=0.0, profit=-stake)


def settle_combined(
    selection_results: List[bool],
    combined_odds: float,
    stake: float = 1.0,
) -> SettlementResult:
    """Liquida una apuesta combinada.

    Todas las selecciones deben ganar para que la combinada gane.
    """
    all_won = all(selection_results)
    if all_won:
        return SettlementResult(won=True, payout=combined_odds,
                                profit=stake * (combined_odds - 1))
    return SettlementResult(won=False, payout=0.0, profit=-stake)


def settle_handicap(
    home_goals: int,
    away_goals: int,
    handicap: float,  # positive = home favored
    bet_home: bool,
    odds: float,
    stake: float = 1.0,
) -> SettlementResult:
    """Liquida una apuesta con hándicap asiático."""
    adjusted = (home_goals - away_goals) + (handicap if bet_home else -handicap)
    if adjusted == 0:
        return SettlementResult(won=False, pushed=True, payout=1.0, profit=0.0)
    won = adjusted > 0
    if won:
        return SettlementResult(won=True, payout=odds, profit=stake * (odds - 1))
    return SettlementResult(won=False, payout=0.0, profit=-stake)
