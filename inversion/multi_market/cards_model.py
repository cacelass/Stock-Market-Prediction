"""Modelo de tarjetas para el sistema multi-market.

Construye probabilidades de:
- Over/Under de tarjetas totales
- Tarjetas por equipo
- Hándicap de tarjetas
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy.stats import poisson, nbinom


@dataclass
class CardsProbabilities:
    """Probabilidades de tarjetas."""
    expected_total: float = 0.0
    expected_home: float = 0.0
    expected_away: float = 0.0
    over_2_5: float = 0.0
    over_3_5: float = 0.0
    over_4_5: float = 0.0
    over_5_5: float = 0.0
    under_2_5: float = 0.0
    under_3_5: float = 0.0
    under_4_5: float = 0.0
    under_5_5: float = 0.0
    home_over_1_5: float = 0.0
    away_over_1_5: float = 0.0


class CardsModel:
    """Modelo de tarjetas basado en distribución de Poisson."""

    def __init__(self, max_cards: int = 12):
        self.max_cards = max_cards

    def from_lambdas(
        self,
        lambda_total: float,
        lambda_home: Optional[float] = None,
        lambda_away: Optional[float] = None,
        alpha: float = 0.02,
    ) -> CardsProbabilities:
        """Calcula probabilidades a partir de lambdas de Poisson."""
        cp = CardsProbabilities()
        cp.expected_total = lambda_total
        cp.expected_home = lambda_home or lambda_total / 2
        cp.expected_away = lambda_away or lambda_total / 2

        if alpha > 0:
            r = 1.0 / alpha
            p_nb = r / (r + lambda_total)
            probs = np.array([nbinom.pmf(k, r, p_nb) for k in range(self.max_cards + 1)])
        else:
            probs = np.array([poisson.pmf(k, lambda_total) for k in range(self.max_cards + 1)])
        probs = probs / probs.sum()

        for line in [2.5, 3.5, 4.5, 5.5]:
            idx = int(np.ceil(line))
            over = float(probs[idx:].sum()) if idx < len(probs) else 0.0
            under = float(probs[:idx].sum())
            key_over = f"over_{str(line).replace('.', '_')}"
            key_under = f"under_{str(line).replace('.', '_')}"
            setattr(cp, key_over, over)
            setattr(cp, key_under, under)

        if lambda_home:
            if alpha > 0:
                r = 1.0 / alpha
                p_nb = r / (r + lambda_home)
                home_probs = np.array([nbinom.pmf(k, r, p_nb) for k in range(self.max_cards + 1)])
            else:
                home_probs = np.array([poisson.pmf(k, lambda_home) for k in range(self.max_cards + 1)])
            home_probs = home_probs / home_probs.sum()
            cp.home_over_1_5 = float(home_probs[2:].sum())
        if lambda_away:
            if alpha > 0:
                r = 1.0 / alpha
                p_nb = r / (r + lambda_away)
                away_probs = np.array([nbinom.pmf(k, r, p_nb) for k in range(self.max_cards + 1)])
            else:
                away_probs = np.array([poisson.pmf(k, lambda_away) for k in range(self.max_cards + 1)])
            away_probs = away_probs / away_probs.sum()
            cp.away_over_1_5 = float(away_probs[2:].sum())

        return cp

    def get_probability(self, cp: CardsProbabilities, selection: str) -> float:
        """Obtiene la probabilidad de una selección específica."""
        selection = selection.lower().replace(" ", "_")
        mapping = {
            "over_2.5": cp.over_2_5, "over_2_5": cp.over_2_5,
            "over_3.5": cp.over_3_5, "over_3_5": cp.over_3_5,
            "over_4.5": cp.over_4_5, "over_4_5": cp.over_4_5,
            "over_5.5": cp.over_5_5, "over_5_5": cp.over_5_5,
            "under_2.5": cp.under_2_5, "under_2_5": cp.under_2_5,
            "under_3.5": cp.under_3_5, "under_3_5": cp.under_3_5,
            "under_4.5": cp.under_4_5, "under_4_5": cp.under_4_5,
            "under_5.5": cp.under_5_5, "under_5_5": cp.under_5_5,
            "home_over_1.5": cp.home_over_1_5, "home_over_1_5": cp.home_over_1_5,
            "away_over_1.5": cp.away_over_1_5, "away_over_1_5": cp.away_over_1_5,
        }
        return mapping.get(selection, 0.5)
