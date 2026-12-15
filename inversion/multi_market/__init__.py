# DEPRECATED: Multi-market module contains sports-specific logic.
# Use inversion.risk/ for Kelly/portfolio and inversion.features/ for features.
"""Multi-market and combination betting engine for EdgeBet."""

from .market_registry import (
    MarketType, MarketCategory, MarketDefinition,
    MARKET_REGISTRY, get_market, list_markets,
    is_combinable, get_combinable_markets,
)
from .market_discovery import MarketDiscovery, DiscoveredMarket
from .probability_engine import (
    ProbabilityEngine, SelectionProbability, JointProbability,
)
from .combination_engine import CombinationEngine, CombinationCandidate
from .value_engine import ValueAssessment, calculate_value, calculate_combined_value
from .settlement_engine import (
    SettlementResult, settle_binary, settle_over_under,
    settle_combined, settle_handicap,
)
from .goals_model import GoalsModel, GoalsProbabilities
from .corners_model import CornersModel, CornersProbabilities
from .cards_model import CardsModel, CardsProbabilities
from .orchestrator import MultiMarketOrchestrator, MultiMarketReport

__all__ = [
    "MarketType", "MarketCategory", "MarketDefinition",
    "MARKET_REGISTRY", "get_market", "list_markets",
    "is_combinable", "get_combinable_markets",
    "MarketDiscovery", "DiscoveredMarket",
    "ProbabilityEngine", "SelectionProbability", "JointProbability",
    "CombinationEngine", "CombinationCandidate",
    "ValueAssessment", "calculate_value", "calculate_combined_value",
    "SettlementResult", "settle_binary", "settle_over_under",
    "settle_combined", "settle_handicap",
    "GoalsModel", "GoalsProbabilities",
    "MultiMarketOrchestrator", "MultiMarketReport",
]
