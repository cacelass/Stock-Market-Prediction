"""Descubrimiento de mercados disponibles para un evento.

Identifica qué mercados están disponibles para una competición/evento
y qué cuotas reales se pueden obtener.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .market_registry import MarketType, MarketDefinition, get_market


@dataclass
class DiscoveredMarket:
    """Mercado descubierto para un evento."""
    market_type: MarketType
    market_def: MarketDefinition
    available: bool = False
    has_odds: bool = False
    has_historical: bool = False
    coverage: float = 0.0  # data coverage 0-1
    notes: str = ""


class MarketDiscovery:
    """Descubre mercados disponibles para competiciones y eventos."""

    def __init__(self):
        self._competition_markets: Dict[str, List[MarketType]] = {}

    def discover_for_competition(
        self,
        competition: str,
        available_data: Optional[Dict[str, Any]] = None,
    ) -> List[DiscoveredMarket]:
        """Descubre mercados disponibles para una competición.

        Args:
            competition: Nombre de la competición (e.g. "laliga")
            available_data: Dict con info sobre datos disponibles
        """
        from .market_registry import list_markets

        discovered = []
        for market_def in list_markets():
            dm = DiscoveredMarket(
                market_type=market_def.market_type,
                market_def=market_def,
            )

            # Check data availability
            if available_data:
                data_key = f"{market_def.category.value}_data"
                if data_key in available_data:
                    dm.available = True
                    dm.coverage = available_data.get(f"{market_def.category.value}_coverage", 0.0)
                    dm.has_odds = available_data.get(f"{market_def.category.value}_has_odds", False)
                    dm.has_historical = available_data.get(f"{market_def.category.value}_has_historical", False)

            # Check minimum coverage
            if dm.coverage < market_def.min_data_coverage:
                dm.available = False
                dm.notes = f"coverage {dm.coverage:.2f} < {market_def.min_data_coverage}"

            discovered.append(dm)

        return discovered

    def get_available_markets(
        self,
        competition: str,
        available_data: Optional[Dict[str, Any]] = None,
    ) -> List[MarketType]:
        """Retorna solo los mercados disponibles."""
        discovered = self.discover_for_competition(competition, available_data)
        return [d.market_type for d in discovered if d.available]

    def register_competition_markets(
        self,
        competition: str,
        markets: List[MarketType],
    ) -> None:
        """Registra mercados disponibles para una competición."""
        self._competition_markets[competition] = markets
