# DEPRECATED: Sports-specific market logic (goals, settlement, etc.)
# Adapted from edgebet. For stock market data, use inversion.risk/ and inversion.features/ instead.
"""Modelo de goles para el sistema multi-market.

Aprovecha la matriz de marcadores existente (bivariate Poisson / Dixon-Coles)
para calcular probabilidades de:
- Over/Under de goles totales
- BTTS
- Goles por equipo
- Hándicaps de goles
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

import numpy as np


@dataclass
class GoalsProbabilities:
    """Probabilidades de goles derivadas de la matriz de marcadores."""
    # Total goals
    over_0_5: float = 0.0
    over_1_5: float = 0.0
    over_2_5: float = 0.0
    over_3_5: float = 0.0
    over_4_5: float = 0.0
    under_0_5: float = 0.0
    under_1_5: float = 0.0
    under_2_5: float = 0.0
    under_3_5: float = 0.0
    under_4_5: float = 0.0
    # BTTS
    btts_yes: float = 0.0
    btts_no: float = 0.0
    # Team goals
    home_over_0_5: float = 0.0
    home_over_1_5: float = 0.0
    away_over_0_5: float = 0.0
    away_over_1_5: float = 0.0
    # Expected goals
    expected_home: float = 0.0
    expected_away: float = 0.0
    expected_total: float = 0.0


class GoalsModel:
    """Modelo de goles basado en matriz de marcadores."""

    def __init__(self, max_goals: int = 8):
        self.max_goals = max_goals

    def from_score_matrix(self, score_matrix: np.ndarray) -> GoalsProbabilities:
        """Calcula probabilidades a partir de una matriz de marcadores (home x away)."""
        gp = GoalsProbabilities()
        if score_matrix is None or score_matrix.size == 0:
            return gp

        # Normalize
        sm = score_matrix / score_matrix.sum()

        # Expected goals
        home_goals = np.arange(sm.shape[0])
        away_goals = np.arange(sm.shape[1])
        gp.expected_home = float(np.sum(sm * home_goals[:, None]))
        gp.expected_away = float(np.sum(sm * away_goals[None, :]))
        gp.expected_total = gp.expected_home + gp.expected_away

        # Total goals distribution
        total_goals = np.zeros(sm.shape[0] + sm.shape[1] - 1)
        for i in range(sm.shape[0]):
            for j in range(sm.shape[1]):
                total_goals[i + j] += sm[i, j]

        # Over/Under
        for line in [0.5, 1.5, 2.5, 3.5, 4.5]:
            idx = int(np.ceil(line))
            over_prob = float(total_goals[idx:].sum()) if idx < len(total_goals) else 0.0
            under_prob = float(total_goals[:idx].sum()) if idx <= len(total_goals) else 1.0
            attr_over = f"over_{str(line).replace('.', '_')}"
            attr_under = f"under_{str(line).replace('.', '_')}"
            setattr(gp, attr_over, over_prob)
            setattr(gp, attr_under, under_prob)

        # BTTS
        gp.btts_yes = float(1.0 - sm[0, :].sum() - sm[:, 0].sum() + sm[0, 0])
        gp.btts_no = 1.0 - gp.btts_yes

        # Team goals
        home_dist = sm.sum(axis=1)
        away_dist = sm.sum(axis=0)
        gp.home_over_0_5 = float(home_dist[1:].sum())
        gp.home_over_1_5 = float(home_dist[2:].sum()) if len(home_dist) > 2 else 0.0
        gp.away_over_0_5 = float(away_dist[1:].sum())
        gp.away_over_1_5 = float(away_dist[2:].sum()) if len(away_dist) > 2 else 0.0

        return gp

    def from_lambdas(
        self,
        lambda_home: float,
        lambda_away: float,
        rho: float = 0.0,
    ) -> GoalsProbabilities:
        """Calcula probabilidades a partir de lambdas de Poisson."""
        from scipy.stats import poisson

        # Build score matrix
        max_g = self.max_goals
        sm = np.zeros((max_g + 1, max_g + 1))
        for i in range(max_g + 1):
            for j in range(max_g + 1):
                sm[i, j] = poisson.pmf(i, lambda_home) * poisson.pmf(j, lambda_away)

        # Apply Dixon-Coles rho correction for low scores
        if rho != 0:
            # Dixon-Coles adjustment for (0,0), (1,0), (0,1), (1,1)
            for i, j in [(0, 0), (1, 0), (0, 1), (1, 1)]:
                if i < sm.shape[0] and j < sm.shape[1]:
                    if i == 0 and j == 0:
                        sm[i, j] *= 1 - lambda_home * lambda_away * rho
                    elif i == 1 and j == 0:
                        sm[i, j] *= 1 + lambda_away * rho
                    elif i == 0 and j == 1:
                        sm[i, j] *= 1 + lambda_home * rho
                    elif i == 1 and j == 1:
                        sm[i, j] *= 1 - rho

        sm = sm / sm.sum()
        return self.from_score_matrix(sm)

    def get_probability(self, gp: GoalsProbabilities, selection: str) -> float:
        """Obtiene la probabilidad de una selección específica."""
        selection = selection.lower().replace(" ", "_")
        mapping = {
            "over_0.5": gp.over_0_5,
            "over_0_5": gp.over_0_5,
            "over_1.5": gp.over_1_5,
            "over_1_5": gp.over_1_5,
            "over_2.5": gp.over_2_5,
            "over_2_5": gp.over_2_5,
            "over_3.5": gp.over_3_5,
            "over_3_5": gp.over_3_5,
            "over_4.5": gp.over_4_5,
            "over_4_5": gp.over_4_5,
            "under_0.5": gp.under_0_5,
            "under_0_5": gp.under_0_5,
            "under_1.5": gp.under_1_5,
            "under_1_5": gp.under_1_5,
            "under_2.5": gp.under_2_5,
            "under_2_5": gp.under_2_5,
            "under_3.5": gp.under_3_5,
            "under_3_5": gp.under_3_5,
            "under_4.5": gp.under_4_5,
            "under_4_5": gp.under_4_5,
            "btts_yes": gp.btts_yes,
            "btts_no": gp.btts_no,
            "home_over_0.5": gp.home_over_0_5,
            "home_over_1.5": gp.home_over_1_5,
            "away_over_0.5": gp.away_over_0_5,
            "away_over_1.5": gp.away_over_1_5,
        }
        return mapping.get(selection, 0.5)
