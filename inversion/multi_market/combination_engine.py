# DEPRECATED: Sports-specific market logic (goals, settlement, etc.)
# Adapted from edgebet. For stock market data, use inversion.risk/ and inversion.features/ instead.
"""Motor de combinaciones para el sistema multi-market.

Genera candidatos de combinación de forma controlada, evitando redundancias
y combinaciones poco informativas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

from .market_registry import MarketType, is_combinable
from .probability_engine import SelectionProbability, JointProbability


@dataclass
class CombinationCandidate:
    """Candidato de combinación."""
    selections: List[SelectionProbability]
    joint_probability: Optional[JointProbability] = None
    combined_odds: Optional[float] = None
    is_redundant: bool = False
    redundancy_reason: Optional[str] = None
    dependency_score: float = 0.0  # 0 = independent, 1 = fully dependent
    metadata: Dict[str, Any] = field(default_factory=dict)


class CombinationEngine:
    """Genera combinaciones candidatas de forma controlada."""

    def __init__(
        self,
        max_selections: int = 4,
        max_combinations_per_match: int = 10,
        max_dependency: float = 0.7,
        min_coverage: float = 0.5,
    ):
        self.max_selections = max_selections
        self.max_combinations_per_match = max_combinations_per_match
        self.max_dependency = max_dependency
        self.min_coverage = min_coverage

    def generate_candidates(
        self,
        selections: List[SelectionProbability],
        correlation_matrix: Optional[np.ndarray] = None,
    ) -> List[CombinationCandidate]:
        """Genera candidatos de combinación a partir de selecciones individuales.

        Filtra redundancias y combinaciones con dependencia excesiva.
        """
        candidates = []
        n = len(selections)

        # Single selections (not combinations, but included for completeness)
        # We focus on combinations of 2+ selections

        for r in range(2, min(self.max_selections + 1, n + 1)):
            for combo in combinations(range(n), r):
                combo_selections = [selections[i] for i in combo]

                # Check combinability
                if not all(is_combinable(
                    MarketType(s.market_type) if s.market_type in [m.value for m in MarketType] else MarketType.MATCH_RESULT
                ) for s in combo_selections):
                    continue

                candidate = CombinationCandidate(selections=combo_selections)

                # Check redundancy
                redundant, reason = self._check_redundancy(combo_selections)
                if redundant:
                    candidate.is_redundant = True
                    candidate.redundancy_reason = reason
                    continue

                # Check dependency
                if correlation_matrix is not None:
                    sub_corr = correlation_matrix[np.ix_(list(combo), list(combo))]
                    # Average absolute off-diagonal correlation
                    mask = ~np.eye(len(combo), dtype=bool)
                    if mask.sum() > 0:
                        avg_corr = np.abs(sub_corr[mask]).mean()
                        candidate.dependency_score = float(avg_corr)
                        if avg_corr > self.max_dependency:
                            candidate.is_redundant = True
                            candidate.redundancy_reason = f"dependency_too_high ({avg_corr:.3f})"
                            continue

                candidates.append(candidate)

        # Limit number of combinations
        if len(candidates) > self.max_combinations_per_match:
            # Sort by dependency score (prefer less dependent)
            candidates.sort(key=lambda c: c.dependency_score)
            candidates = candidates[:self.max_combinations_per_match]

        return candidates

    def _check_redundancy(
        self,
        selections: List[SelectionProbability],
    ) -> Tuple[bool, Optional[str]]:
        """Verifica si una combinación es redundante.

        Detecta:
        - Selecciones del mismo mercado (duplicados)
        - Selecciones contenidas unas en otras (e.g., over 0.5 y over 1.5)
        - Selecciones contradictorias
        """
        # Check for duplicate markets
        markets = [s.market_type for s in selections]
        if len(set(markets)) < len(markets):
            # Same market type repeated - check if it's the same line
            for i in range(len(selections)):
                for j in range(i + 1, len(selections)):
                    if selections[i].selection == selections[j].selection:
                        return True, f"duplicate_selection ({selections[i].selection})"

        # Check for contained selections (over 0.5 goals and over 1.5 goals)
        for i in range(len(selections)):
            for j in range(i + 1, len(selections)):
                si = selections[i].selection.lower()
                sj = selections[j].selection.lower()
                if "over" in si and "over" in sj:
                    # Extract lines
                    try:
                        line_i = float(si.split("over_")[1].replace("_", "."))
                        line_j = float(sj.split("over_")[1].replace("_", "."))
                        if line_i < line_j:
                            # Lower line contains higher line
                            return True, f"contained_selection (over_{line_i} contains over_{line_j})"
                    except (ValueError, IndexError):
                        pass

        return False, None

    def filter_by_quality(
        self,
        candidates: List[CombinationCandidate],
        min_model_quality: float = 0.3,
    ) -> List[CombinationCandidate]:
        """Filtra candidatos por calidad mínima del modelo."""
        filtered = []
        for c in candidates:
            if all(s.model_quality >= min_model_quality for s in c.selections):
                filtered.append(c)
        return filtered
