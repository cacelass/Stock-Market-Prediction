"""Motor de valor (EV) para apuestas simples y combinadas.

Calcula EV, edge, probabilidad implícita y métricas de riesgo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np


@dataclass
class ValueAssessment:
    """Evaluación de valor de una apuesta."""
    probability: float          # P(ganar)
    odds: float                 # Cuota real
    implied_probability: float  # 1/odds
    edge: float                 # p - implied_prob
    ev: float                   # p * odds - 1
    ev_per_unit: float          # EV por unidad apostada
    uncertainty: float = 0.0
    model_quality: float = 1.0
    is_value: bool = False
    rejection_reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


def calculate_value(
    probability: float,
    odds: float,
    uncertainty: float = 0.0,
    model_quality: float = 1.0,
    min_edge: float = 0.02,
    min_ev: float = 0.01,
    max_uncertainty: float = 0.10,
) -> ValueAssessment:
    """Calcula el valor de una apuesta.

    Args:
        probability: Probabilidad estimada de ganar
        odds: Cuota real ofrecida
        uncertainty: Incertidumbre de la probabilidad
        model_quality: Calidad del modelo (0-1)
        min_edge: Edge mínimo para considerar valor
        min_ev: EV mínimo para considerar valor
        max_uncertainty: Incertidumbre máxima aceptable
    """
    if odds <= 1.0:
        return ValueAssessment(
            probability=probability, odds=odds,
            implied_probability=1.0, edge=0.0, ev=-1.0,
            ev_per_unit=-1.0, is_value=False,
            rejection_reason="invalid_odds",
        )

    implied = 1.0 / odds
    edge = probability - implied
    ev = probability * odds - 1.0

    # Determine if value
    is_value = True
    reason = None

    if edge < min_edge:
        is_value = False
        reason = f"edge_too_low ({edge:.4f} < {min_edge})"
    elif ev < min_ev:
        is_value = False
        reason = f"ev_too_low ({ev:.4f} < {min_ev})"
    elif uncertainty > max_uncertainty:
        is_value = False
        reason = f"uncertainty_too_high ({uncertainty:.4f} > {max_uncertainty})"
    elif model_quality < 0.3:
        is_value = False
        reason = f"model_quality_too_low ({model_quality:.2f})"

    return ValueAssessment(
        probability=probability,
        odds=odds,
        implied_probability=implied,
        edge=edge,
        ev=ev,
        ev_per_unit=ev,
        uncertainty=uncertainty,
        model_quality=model_quality,
        is_value=is_value,
        rejection_reason=reason,
    )


def calculate_combined_value(
    joint_probability: float,
    combined_odds: float,
    uncertainty: float = 0.0,
    model_quality: float = 1.0,
    n_selections: int = 1,
    min_edge: float = 0.03,
    min_ev: float = 0.02,
) -> ValueAssessment:
    """Calcula el valor de una apuesta combinada.

    Para combinadas, los umbrales son más estrictos porque la incertidumbre
    se acumula con cada selección.
    """
    # Adjust thresholds for combinations
    adjusted_min_edge = min_edge * (1 + 0.1 * (n_selections - 1))
    adjusted_min_ev = min_ev * (1 + 0.1 * (n_selections - 1))
    adjusted_max_uncertainty = 0.10 / n_selections

    return calculate_value(
        probability=joint_probability,
        odds=combined_odds,
        uncertainty=uncertainty,
        model_quality=model_quality,
        min_edge=adjusted_min_edge,
        min_ev=adjusted_min_ev,
        max_uncertainty=adjusted_max_uncertainty,
    )
