# DEPRECATED: Sports-specific market logic (goals, settlement, etc.)
# Adapted from edgebet. For stock market data, use inversion.risk/ and inversion.features/ instead.
"""Motor de probabilidad conjunta para el sistema multi-market.

Estima P(selección) y P(combinación) usando distribuciones conjuntas
o simulación Monte Carlo, nunca asumiendo independencia sin validación.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


@dataclass
class SelectionProbability:
    """Probabilidad de una selección individual."""
    market_type: str
    selection: str           # e.g. "over_2.5_goals"
    probability: float      # P(selección)
    uncertainty: float = 0.0  # std or CI width
    model_quality: float = 1.0  # 0-1, reliability of the model
    n_samples: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class JointProbability:
    """Probabilidad conjunta de una combinación."""
    selections: List[SelectionProbability]
    joint_probability: float
    method: str             # "independence", "monte_carlo", "copula", "empirical"
    independence_assumed: bool = False
    correlation_matrix: Optional[np.ndarray] = None
    n_scenarios: int = 0
    uncertainty: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class ProbabilityEngine:
    """Motor de probabilidad para mercados individuales y combinados."""

    def __init__(self, seed: int = 42):
        self.rng = np.random.default_rng(seed)
        self.seed = seed

    def estimate_single(
        self,
        market_type: str,
        selection: str,
        features: Dict[str, Any],
        model: Any = None,
    ) -> SelectionProbability:
        """Estima la probabilidad de una selección individual.

        Si hay un modelo disponible, lo usa. Si no, retorna una probabilidad
        por defecto (0.5) con baja calidad.
        """
        if model is not None and hasattr(model, "predict_proba"):
            try:
                prob = float(model.predict_proba([features])[0][1])
                return SelectionProbability(
                    market_type=market_type,
                    selection=selection,
                    probability=prob,
                    model_quality=0.8,
                    n_samples=1,
                )
            except Exception:
                pass

        # Fallback: no model available
        return SelectionProbability(
            market_type=market_type,
            selection=selection,
            probability=0.5,
            model_quality=0.1,
            n_samples=0,
            metadata={"warning": "no_model_available"},
        )

    def estimate_joint_independence(
        self,
        selections: List[SelectionProbability],
    ) -> JointProbability:
        """Estima probabilidad conjunta asumiendo independencia.

        SOLO usar cuando la independencia esté justificada y validada.
        """
        probs = [s.probability for s in selections]
        joint = float(np.prod(probs))
        return JointProbability(
            selections=selections,
            joint_probability=joint,
            method="independence",
            independence_assumed=True,
            uncertainty=0.0,
            metadata={"warning": "independence_assumed_not_validated"},
        )

    def estimate_joint_monte_carlo(
        self,
        selections: List[SelectionProbability],
        correlation_matrix: Optional[np.ndarray] = None,
        n_scenarios: int = 10000,
    ) -> JointProbability:
        """Estima probabilidad conjunta mediante simulación Monte Carlo.

        Genera escenarios conjuntos respetando la correlación entre selecciones.
        """
        n = len(selections)
        probs = np.array([s.probability for s in selections])

        if correlation_matrix is None:
            # Use identity (independence) but flag it
            correlation_matrix = np.eye(n)
            independence = True
        else:
            independence = False

        # Generate correlated normal samples
        try:
            L = np.linalg.cholesky(correlation_matrix)
        except np.linalg.LinAlgError:
            # Fallback to identity if not positive definite
            L = np.eye(n)
            independence = True

        z = self.rng.standard_normal((n_scenarios, n))
        correlated = z @ L.T

        # Convert to uniform via CDF, then to binary outcomes
        from scipy.stats import norm
        uniform = norm.cdf(correlated)
        # Threshold by marginal probabilities
        thresholds = probs
        outcomes = (uniform < thresholds[None, :]).astype(int)

        # Joint probability = fraction of scenarios where ALL are 1
        all_success = outcomes.all(axis=1)
        joint_prob = float(all_success.mean())

        # Uncertainty via bootstrap
        boot_probs = []
        for _ in range(100):
            idx = self.rng.choice(n_scenarios, size=n_scenarios, replace=True)
            boot_probs.append(outcomes[idx].all(axis=1).mean())
        uncertainty = float(np.std(boot_probs))

        return JointProbability(
            selections=selections,
            joint_probability=joint_prob,
            method="monte_carlo",
            independence_assumed=independence,
            correlation_matrix=correlation_matrix,
            n_scenarios=n_scenarios,
            uncertainty=uncertainty,
        )

    def estimate_joint_empirical(
        self,
        selections: List[SelectionProbability],
        historical_outcomes: np.ndarray,
    ) -> JointProbability:
        """Estima probabilidad conjunta a partir de datos históricos.

        historical_outcomes: array (n_matches, n_selections) de 0/1.
        """
        n = len(selections)
        if historical_outcomes.shape[1] != n:
            raise ValueError("Dimension mismatch")

        all_success = historical_outcomes.all(axis=1)
        joint_prob = float(all_success.mean())
        n_matches = len(historical_outcomes)

        # Wilson CI
        from scipy.stats import binom
        ci_low = binom.ppf(0.025, n_matches, joint_prob) / n_matches if n_matches > 0 else 0
        ci_high = binom.ppf(0.975, n_matches, joint_prob) / n_matches if n_matches > 0 else 1

        return JointProbability(
            selections=selections,
            joint_probability=joint_prob,
            method="empirical",
            independence_assumed=False,
            n_scenarios=n_matches,
            uncertainty=float((ci_high - ci_low) / 2),
            metadata={"n_matches": n_matches, "ci_95": [float(ci_low), float(ci_high)]},
        )
