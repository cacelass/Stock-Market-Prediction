"""Modelo de córners para el sistema multi-market.

Audita el modelo existente y proporciona probabilidades de:
- Over/Under de córners totales
- Córners por equipo
- Hándicap de córners
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy.stats import poisson, nbinom


@dataclass
class CornersProbabilities:
    """Probabilidades de córners."""
    expected_total: float = 0.0
    expected_home: float = 0.0
    expected_away: float = 0.0
    over_7_5: float = 0.0
    over_8_5: float = 0.0
    over_9_5: float = 0.0
    over_10_5: float = 0.0
    under_7_5: float = 0.0
    under_8_5: float = 0.0
    under_9_5: float = 0.0
    under_10_5: float = 0.0
    home_over_3_5: float = 0.0
    away_over_3_5: float = 0.0


class CornersModel:
    """Modelo de córners basado en distribución de Poisson/Negative Binomial."""

    def __init__(self, max_corners: int = 20):
        self.max_corners = max_corners

    def from_lambdas(
        self,
        lambda_total: float,
        lambda_home: Optional[float] = None,
        lambda_away: Optional[float] = None,
        alpha: float = 0.02,
    ) -> CornersProbabilities:
        """Calcula probabilidades a partir de lambdas de Poisson."""
        cp = CornersProbabilities()
        cp.expected_total = lambda_total
        cp.expected_home = lambda_home or lambda_total / 2
        cp.expected_away = lambda_away or lambda_total / 2

        # Total corners distribution
        if alpha > 0:
            r = 1.0 / alpha
            p_nb = r / (r + lambda_total)
            probs = np.array([nbinom.pmf(k, r, p_nb) for k in range(self.max_corners + 1)])
        else:
            probs = np.array([poisson.pmf(k, lambda_total) for k in range(self.max_corners + 1)])
        probs = probs / probs.sum()

        for line in [7.5, 8.5, 9.5, 10.5]:
            idx = int(np.ceil(line))
            over = float(probs[idx:].sum()) if idx < len(probs) else 0.0
            under = float(probs[:idx].sum())
            key_over = f"over_{str(line).replace('.', '_')}"
            key_under = f"under_{str(line).replace('.', '_')}"
            setattr(cp, key_over, over)
            setattr(cp, key_under, under)

        # Team corners
        if lambda_home:
            if alpha > 0:
                r = 1.0 / alpha
                p_nb = r / (r + lambda_home)
                home_probs = np.array([nbinom.pmf(k, r, p_nb) for k in range(self.max_corners + 1)])
            else:
                home_probs = np.array([poisson.pmf(k, lambda_home) for k in range(self.max_corners + 1)])
            home_probs = home_probs / home_probs.sum()
            cp.home_over_3_5 = float(home_probs[4:].sum())
        if lambda_away:
            if alpha > 0:
                r = 1.0 / alpha
                p_nb = r / (r + lambda_away)
                away_probs = np.array([nbinom.pmf(k, r, p_nb) for k in range(self.max_corners + 1)])
            else:
                away_probs = np.array([poisson.pmf(k, lambda_away) for k in range(self.max_corners + 1)])
            away_probs = away_probs / away_probs.sum()
            cp.away_over_3_5 = float(away_probs[4:].sum())

        return cp

    def get_probability(self, cp: CornersProbabilities, selection: str) -> float:
        """Obtiene la probabilidad de una selección específica."""
        selection = selection.lower().replace(" ", "_")
        mapping = {
            "over_7.5": cp.over_7_5, "over_7_5": cp.over_7_5,
            "over_8.5": cp.over_8_5, "over_8_5": cp.over_8_5,
            "over_9.5": cp.over_9_5, "over_9_5": cp.over_9_5,
            "over_10.5": cp.over_10_5, "over_10_5": cp.over_10_5,
            "under_7.5": cp.under_7_5, "under_7_5": cp.under_7_5,
            "under_8.5": cp.under_8_5, "under_8_5": cp.under_8_5,
            "under_9.5": cp.under_9_5, "under_9_5": cp.under_9_5,
            "under_10.5": cp.under_10_5, "under_10_5": cp.under_10_5,
            "home_over_3.5": cp.home_over_3_5, "home_over_3_5": cp.home_over_3_5,
            "away_over_3.5": cp.away_over_3_5, "away_over_3_5": cp.away_over_3_5,
        }
        return mapping.get(selection, 0.5)
