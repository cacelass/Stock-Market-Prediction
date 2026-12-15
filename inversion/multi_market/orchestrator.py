# DEPRECATED: Sports-specific market logic (goals, settlement, etc.)
# Adapted from edgebet. For stock market data, use inversion.risk/ and inversion.features/ instead.
"""Orquestador del sistema multi-market.

Coordina el flujo completo: descubrimiento → modelos → combinaciones →
valor → riesgo → informe.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .market_registry import MarketType
from .market_discovery import MarketDiscovery
from .probability_engine import ProbabilityEngine, SelectionProbability, JointProbability
from .combination_engine import CombinationEngine, CombinationCandidate
from .value_engine import ValueAssessment, calculate_value, calculate_combined_value
from .settlement_engine import SettlementResult


@dataclass
class MultiMarketReport:
    """Informe unificado del sistema multi-market."""
    matches_evaluated: int = 0
    markets_evaluated: int = 0
    simple_bets: List[Dict[str, Any]] = field(default_factory=list)
    combination_candidates: List[Dict[str, Any]] = field(default_factory=list)
    validated_opportunities: List[Dict[str, Any]] = field(default_factory=list)
    rejected: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class MultiMarketOrchestrator:
    """Orquesta el flujo multi-market completo."""

    def __init__(
        self,
        seed: int = 42,
        max_selections: int = 4,
        max_combinations: int = 10,
    ):
        self.discovery = MarketDiscovery()
        self.prob_engine = ProbabilityEngine(seed=seed)
        self.combo_engine = CombinationEngine(
            max_selections=max_selections,
            max_combinations_per_match=max_combinations,
        )
        self.seed = seed

    def evaluate_match(
        self,
        match_id: str,
        features: Dict[str, Any],
        available_markets: List[MarketType],
        odds: Dict[str, float],
        models: Optional[Dict[str, Any]] = None,
    ) -> MultiMarketReport:
        """Evalúa un partido completo con todos los mercados disponibles."""
        report = MultiMarketReport()
        report.matches_evaluated = 1
        report.markets_evaluated = len(available_markets)
        models = models or {}

        # Step 1: Estimate individual probabilities using specialized models
        selections = []
        goals_model = models.get("goals")
        corners_model = models.get("corners")
        cards_model = models.get("cards")

        for mt in available_markets:
            market_key = mt.value if hasattr(mt, 'value') else str(mt)
            if market_key not in odds:
                continue

            # Use specialized models when available
            prob = 0.5
            quality = 0.1
            if market_key in ("total_goals_ou", "btts", "team_goals_ou", "team_to_score") and goals_model:
                if market_key == "total_goals_ou":
                    # Default to over 2.5
                    prob = goals_model.get_probability(goals_model.from_lambdas(
                        features.get("lambda_home", 1.5), features.get("lambda_away", 1.2)
                    ), "over_2.5")
                elif market_key == "btts":
                    gp = goals_model.from_lambdas(
                        features.get("lambda_home", 1.5), features.get("lambda_away", 1.2)
                    )
                    prob = gp.btts_yes
                quality = 0.7
            elif market_key in ("total_corners_ou",) and corners_model:
                cp = corners_model.from_lambdas(features.get("lambda_corners", 9.5))
                prob = cp.over_8_5
                quality = 0.6
            elif market_key in ("total_cards_ou",) and cards_model:
                cardp = cards_model.from_lambdas(features.get("lambda_cards", 4.0))
                prob = cardp.over_3_5
                quality = 0.5

            sp = SelectionProbability(
                market_type=market_key,
                selection=market_key,
                probability=prob,
                model_quality=quality,
            )
            selections.append(sp)

        # Step 2: Evaluate simple bets
        for sp in selections:
            if sp.market_type in odds:
                va = calculate_value(
                    probability=sp.probability,
                    odds=odds[sp.market_type],
                    uncertainty=sp.uncertainty,
                    model_quality=sp.model_quality,
                )
                bet_info = {
                    "match_id": match_id,
                    "market": sp.market_type,
                    "selection": sp.selection,
                    "probability": sp.probability,
                    "odds": odds[sp.market_type],
                    "ev": va.ev,
                    "edge": va.edge,
                    "is_value": va.is_value,
                    "rejection_reason": va.rejection_reason,
                }
                if va.is_value:
                    report.validated_opportunities.append(bet_info)
                else:
                    report.simple_bets.append(bet_info)
                    report.rejected.append(bet_info)

        # Step 3: Generate combination candidates
        candidates = self.combo_engine.generate_candidates(selections)
        candidates = self.combo_engine.filter_by_quality(candidates)

        # Step 4: Evaluate combinations
        for cand in candidates:
            # For now, use independence as placeholder (to be replaced
            # with proper joint probability estimation)
            jp = self.prob_engine.estimate_joint_independence(cand.selections)

            # Get combined odds (if available)
            combined_odds = cand.combined_odds
            if combined_odds is None:
                # Cannot evaluate without real combined odds
                cand.metadata["status"] = "NO_EXECUTABLE_NO_ODDS"
                report.combination_candidates.append({
                    "match_id": match_id,
                    "selections": [s.selection for s in cand.selections],
                    "joint_probability": jp.joint_probability,
                    "status": "NO_EXECUTABLE_NO_ODDS",
                })
                continue

            va = calculate_combined_value(
                joint_probability=jp.joint_probability,
                combined_odds=combined_odds,
                uncertainty=jp.uncertainty,
                model_quality=min(s.model_quality for s in cand.selections),
                n_selections=len(cand.selections),
            )

            combo_info = {
                "match_id": match_id,
                "selections": [s.selection for s in cand.selections],
                "joint_probability": jp.joint_probability,
                "combined_odds": combined_odds,
                "ev": va.ev,
                "is_value": va.is_value,
                "status": "VALUE" if va.is_value else "NO_VALUE",
            }
            report.combination_candidates.append(combo_info)
            if va.is_value:
                report.validated_opportunities.append(combo_info)

        return report
