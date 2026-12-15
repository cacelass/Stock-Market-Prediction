# DEPRECATED: Market registry with sports-specific market types.
# Replace with stock market instrument types.
"""Registro de mercados para el sistema multi-market de EdgeBet.

Define todos los mercados soportados, sus identificadores, categorías,
tipos de resultado y métodos de liquidación.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class MarketCategory(str, Enum):
    RESULT = "result"
    GOALS = "goals"
    CORNERS = "corners"
    CARDS = "cards"
    PLAYER = "player"
    HANDICAP = "handicap"


class SettlementType(str, Enum):
    BINARY = "binary"          # win/lose
    PUSH = "push"              # push possible (draw on handicap line)
    THREE_WAY = "three_way"    # home/draw/away
    OVER_UNDER = "over_under"  # over/under a line
    EXACT = "exact"            # exact value


class MarketType(str, Enum):
    # Result markets
    MATCH_RESULT = "match_result"          # 1X2
    DOUBLE_CHANCE = "double_chance"       # 1X, 12, X2
    DRAW_NO_BET = "draw_no_bet"           # DNB
    ASIAN_HANDICAP = "asian_handicap"     # AH

    # Goals markets
    TOTAL_GOALS_OU = "total_goals_ou"     # Over/Under X.5 goals
    TEAM_GOALS_OU = "team_goals_ou"       # Team total goals
    BTTS = "btts"                         # Both teams to score
    TEAM_TO_SCORE = "team_to_score"       # Team scores at least 1

    # Corners markets
    TOTAL_CORNERS_OU = "total_corners_ou"
    TEAM_CORNERS_OU = "team_corners_ou"
    CORNERS_HANDICAP = "corners_handicap"
    CORNERS_DIFFERENCE = "corners_difference"

    # Cards markets
    TOTAL_CARDS_OU = "total_cards_ou"
    TEAM_CARDS_OU = "team_cards_ou"
    CARDS_HANDICAP = "cards_handicap"

    # Player markets
    PLAYER_SHOTS = "player_shots"
    PLAYER_SHOTS_ON_TARGET = "player_shots_on_target"
    PLAYER_CARDS = "player_cards"
    PLAYER_FOULS = "player_fouls"


@dataclass
class MarketDefinition:
    """Definición formal de un mercado."""
    market_type: MarketType
    category: MarketCategory
    name: str
    description: str
    settlement_type: SettlementType
    requires_model: bool = True
    requires_odds: bool = True
    min_data_coverage: float = 0.5  # minimum data coverage to be usable
    is_combinable: bool = True     # can be part of a combination
    max_combinations: int = 5      # max times this market can appear in a combo


# Registry of all supported markets
MARKET_REGISTRY: Dict[MarketType, MarketDefinition] = {
    MarketType.MATCH_RESULT: MarketDefinition(
        market_type=MarketType.MATCH_RESULT,
        category=MarketCategory.RESULT,
        name="Resultado del partido",
        description="1X2: Victoria local, empate o victoria visitante",
        settlement_type=SettlementType.THREE_WAY,
        is_combinable=True,
        max_combinations=1,
    ),
    MarketType.DOUBLE_CHANCE: MarketDefinition(
        market_type=MarketType.DOUBLE_CHANCE,
        category=MarketCategory.RESULT,
        name="Doble oportunidad",
        description="1X, 12 o X2",
        settlement_type=SettlementType.BINARY,
        is_combinable=True,
    ),
    MarketType.TOTAL_GOALS_OU: MarketDefinition(
        market_type=MarketType.TOTAL_GOALS_OU,
        category=MarketCategory.GOALS,
        name="Total de goles Over/Under",
        description="Más/menos de X.5 goles en el partido",
        settlement_type=SettlementType.OVER_UNDER,
        is_combinable=True,
    ),
    MarketType.BTTS: MarketDefinition(
        market_type=MarketType.BTTS,
        category=MarketCategory.GOALS,
        name="Ambos equipos marcan",
        description="Ambos equipos anotan al menos un gol",
        settlement_type=SettlementType.BINARY,
        is_combinable=True,
    ),
    MarketType.TEAM_TO_SCORE: MarketDefinition(
        market_type=MarketType.TEAM_TO_SCORE,
        category=MarketCategory.GOALS,
        name="Equipo marca",
        description="Un equipo específico anota al menos un gol",
        settlement_type=SettlementType.BINARY,
        is_combinable=True,
    ),
    MarketType.TOTAL_CORNERS_OU: MarketDefinition(
        market_type=MarketType.TOTAL_CORNERS_OU,
        category=MarketCategory.CORNERS,
        name="Total de córners Over/Under",
        description="Más/menos de X.5 córners en el partido",
        settlement_type=SettlementType.OVER_UNDER,
        is_combinable=True,
        min_data_coverage=0.3,
    ),
    MarketType.TOTAL_CARDS_OU: MarketDefinition(
        market_type=MarketType.TOTAL_CARDS_OU,
        category=MarketCategory.CARDS,
        name="Total de tarjetas Over/Under",
        description="Más/menos de X.5 tarjetas en el partido",
        settlement_type=SettlementType.OVER_UNDER,
        is_combinable=True,
        min_data_coverage=0.3,
    ),
}


def get_market(market_type: MarketType) -> MarketDefinition:
    """Obtiene la definición de un mercado."""
    if market_type not in MARKET_REGISTRY:
        raise ValueError(f"Mercado no registrado: {market_type}")
    return MARKET_REGISTRY[market_type]


def list_markets(category: Optional[MarketCategory] = None) -> List[MarketDefinition]:
    """Lista mercados, opcionalmente filtrados por categoría."""
    markets = list(MARKET_REGISTRY.values())
    if category:
        markets = [m for m in markets if m.category == category]
    return markets


def is_combinable(market_type: MarketType) -> bool:
    """Verifica si un mercado puede ser parte de una combinación."""
    return MARKET_REGISTRY[market_type].is_combinable


def get_combinable_markets() -> List[MarketType]:
    """Retorna todos los mercados combinables."""
    return [mt for mt, md in MARKET_REGISTRY.items() if md.is_combinable]
