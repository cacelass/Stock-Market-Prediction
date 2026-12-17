"""Cuantificación de incertidumbre y confianza (CONFIDENCE-001).

Extiende la incertidumbre existente con:
- Bootstrap variabilidad de probabilidades
- Conformal prediction intervals (proxy via entropía)
- Data confidence score (calidad/disponibilidad de datos)
- Stake modular basado en confianza

No modifica edgebet/backtest/uncertainty.py existente.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Optional, Any, cast
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ── Constantes ───────────────────────────────────────────────────────────

DEFAULT_N_BOOTSTRAP = 50
DEFAULT_CONFORMAL_ALPHA = 0.10  # 90 % coverage
DEFAULT_CONFIDENCE_THRESHOLD = 0.5  # mínimo para apostar
MAX_BOOTSTRAP_STD = 0.15  # std > 15 % → incertidumbre alta
MIN_DATA_POINTS = 30      # mínimo para confidence score


@dataclass
class UncertaintyResult:
    """Resultado de cuantificación de incertidumbre."""

    variance_score: float = 0.0
    bootstrap_std: float = 0.0
    conformal_width: float = 0.0
    data_confidence: float = 0.0
    overall_confidence: float = 0.0
    recommended_stake_multiplier: float = 1.0

    @property
    def is_confident(self) -> bool:
        return self.overall_confidence >= DEFAULT_CONFIDENCE_THRESHOLD

    @property
    def stake_modulation(self) -> str:
        m = self.recommended_stake_multiplier
        if m >= 1.0:
            return "full"
        if m >= 0.5:
            return "half"
        return "skip"


class UncertaintyQuantifier:
    """Cuantificador completo de incertidumbre."""

    def __init__(
        self,
        n_bootstrap: int = DEFAULT_N_BOOTSTRAP,
        conformal_alpha: float = DEFAULT_CONFORMAL_ALPHA,
        bootstrap_seed: int = 42,
    ) -> None:
        self.n_bootstrap = n_bootstrap
        self.conformal_alpha = conformal_alpha
        self.bootstrap_seed = bootstrap_seed

    def quantify(
        self,
        model_probs: np.ndarray,  # (n, 3) — probs del modelo principal
        member_probs: tuple[np.ndarray, np.ndarray] | None = None,
        data_quality: dict[str, Any] | None = None,
    ) -> UncertaintyResult:
        """Cuantifica incertidumbre completa para un batch de partidos."""
        # 1. Variance score (ensemble disagreement)
        variance = 0.0
        if member_probs is not None:
            lp, dp = member_probs
            variance = float(np.mean(self._variance_score(lp, dp)))

        # 2. Bootstrap variabilidad
        bootstrap_std = self._bootstrap_std(model_probs)

        # 3. Conformal prediction intervals
        conformal_width = self._conformal_width(model_probs)

        # 4. Data confidence score
        data_conf = self._data_confidence_score(data_quality)

        # 5. Confidence combinada
        overall = self._combined_confidence(
            variance, bootstrap_std, conformal_width, data_conf
        )

        # 6. Stake modulation
        stake_mult = self._stake_multiplier(overall, bootstrap_std)

        return UncertaintyResult(
            variance_score=round(variance, 4),
            bootstrap_std=round(bootstrap_std, 4),
            conformal_width=round(conformal_width, 4),
            data_confidence=round(data_conf, 4),
            overall_confidence=round(overall, 4),
            recommended_stake_multiplier=round(stake_mult, 2),
        )

    # ── Componentes individuales ─────────────────────────────────────────

    @staticmethod
    def _variance_score(
        lp: np.ndarray, dp: np.ndarray
    ) -> np.ndarray:
        """Disparidad entre miembros: std(lp - dp) por clase."""
        diff = lp - dp
        return cast(np.ndarray, np.std(diff, axis=1))

    def _bootstrap_std(self, probs: np.ndarray) -> float:
        """Variabilidad bootstrap: re-muestrea y mide std de las medias."""
        rng = np.random.default_rng(self.bootstrap_seed)
        n_samples = probs.shape[0]
        if n_samples < 10:
            return 0.5  # muy pocos datos → incertidumbre máxima

        bootstrap_means: list[np.ndarray] = []
        for _ in range(self.n_bootstrap):
            indices = rng.integers(0, n_samples, size=n_samples)
            boot_probs = probs[indices]
            bootstrap_means.append(np.mean(boot_probs, axis=0))

        bm_arr = np.array(bootstrap_means)
        return float(np.mean(np.std(bm_arr, axis=0)))

    @staticmethod
    def _conformal_width(probs: np.ndarray) -> float:
        """Ancho de intervalos conformales (sin etiquetas: proxy via entropía).

        La entropía de la distribución de clases actúa como proxy del ancho
        del intervalo: uniforme → alto; concentrada → bajo.
        """
        n_classes = probs.shape[1]
        p = np.clip(probs, 1e-10, 1 - 1e-10)
        entropy = -np.mean(np.sum(p * np.log(p), axis=1))
        max_entropy = math.log(n_classes)
        normalized_entropy = entropy / max_entropy if max_entropy > 0 else 0
        return float(normalized_entropy * 0.5)

    @staticmethod
    def _data_confidence_score(data_quality: dict[str, Any] | None) -> float:
        """Puntuación de calidad/disponibilidad de datos (0-1)."""
        if data_quality is None:
            return 0.3  # default bajo

        score = 0.0
        n_samples = data_quality.get("n_samples", 0)
        n_features = data_quality.get("n_features", 0)
        has_odds = data_quality.get("has_odds", False)
        has_features = data_quality.get("has_features", False)
        recency_days = data_quality.get("recency_days", 365)

        # N muestras (0-0.3)
        if n_samples >= 500:
            score += 0.3
        elif n_samples >= MIN_DATA_POINTS:
            score += 0.3 * (n_samples / 500)

        # Features (0-0.2)
        if n_features >= 50:
            score += 0.2
        elif n_features >= 10:
            score += 0.2 * (n_features / 50)

        # Odds disponibles (0-0.2)
        score += 0.2 if has_odds else 0.0

        # Features disponibles (0-0.1)
        score += 0.1 if has_features else 0.0

        # Recencia (0-0.2) — últimos 30 días = máximo
        if recency_days <= 30:
            score += 0.2
        elif recency_days <= 90:
            score += 0.1
        elif recency_days <= 365:
            score += 0.05

        return min(1.0, score)

    # ── Combina y deriva ───────────────────────────────────────────────

    @staticmethod
    def _combined_confidence(
        variance: float,
        bootstrap_std: float,
        conformal_width: float,
        data_conf: float,
    ) -> float:
        """Confianza combinada: ponderación de componentes."""
        variance_conf = max(0.0, 1.0 - variance / 0.5)
        bootstrap_conf = max(0.0, 1.0 - bootstrap_std / MAX_BOOTSTRAP_STD)
        conformal_conf = max(0.0, 1.0 - conformal_width)

        weights = {
            "variance": 0.15,
            "bootstrap": 0.20,
            "conformal": 0.15,
            "data": 0.50,
        }

        confidence = (
            weights["variance"] * variance_conf
            + weights["bootstrap"] * bootstrap_conf
            + weights["conformal"] * conformal_conf
            + weights["data"] * data_conf
        )

        return min(1.0, max(0.0, confidence))

    @staticmethod
    def _stake_multiplier(
        confidence: float, bootstrap_std: float
    ) -> float:
        """Multiplicador de stake basado en confianza (0.5-2.0)."""
        if confidence >= 0.8:
            base = 1.5
        elif confidence >= 0.6:
            base = 1.0
        elif confidence >= 0.4:
            base = 0.7
        else:
            base = 0.5

        if bootstrap_std > MAX_BOOTSTRAP_STD:
            base *= 0.7

        return max(0.5, min(2.0, base))

    # ── Batch helpers ──────────────────────────────────────────────────

    def quantify_batch(
        self,
        df: pd.DataFrame,
        probs_col: str,
        member_lp_col: str | None = None,
        member_dp_col: str | None = None,
    ) -> pd.DataFrame:
        """Cuantifica incertidumbre por fila en un DataFrame."""
        results = []
        for _, row in df.iterrows():
            probs = row[probs_col]
            if isinstance(probs, (list, np.ndarray)):
                probs_arr = np.array(probs)
            else:
                probs_arr = np.array([0.33, 0.33, 0.34])

            if len(probs_arr) != 3:
                probs_arr = np.array([0.33, 0.33, 0.34])

            lp = dp = None
            if member_lp_col and member_dp_col:
                lp_row = row[member_lp_col]
                dp_row = row[member_dp_col]
                if lp_row is not None and dp_row is not None:
                    lp = np.array(lp_row, dtype=float).reshape(1, -1)
                    dp = np.array(dp_row, dtype=float).reshape(1, -1)

            data_q = {
                "n_samples": len(df),
                "n_features": len(df.columns),
                "has_odds": True,
                "has_features": len(df.columns) > 5,
                "recency_days": 30,
            }

            result = self.quantify(
                model_probs=np.array([probs_arr]),
                member_probs=(lp, dp) if lp is not None and dp is not None else None,
                data_quality=data_q,
            )
            results.append(
                {
                    "variance_score": result.variance_score,
                    "bootstrap_std": result.bootstrap_std,
                    "conformal_width": result.conformal_width,
                    "data_confidence": result.data_confidence,
                    "overall_confidence": result.overall_confidence,
                    "stake_multiplier": result.recommended_stake_multiplier,
                    "stake_modulation": result.stake_modulation,
                    "is_confident": result.is_confident,
                }
            )

        return df.join(pd.DataFrame(results))


def compute_stake_from_confidence(
    base_stake: float,
    confidence: float,
    bootstrap_std: float,
) -> float:
    """Calcula stake final a partir de confianza y variabilidad.

    Función standalone para modular stake en producción.
    """
    if confidence >= 0.8:
        multiplier = 1.5
    elif confidence >= 0.6:
        multiplier = 1.0
    elif confidence >= 0.4:
        multiplier = 0.7
    else:
        multiplier = 0.5

    if bootstrap_std > MAX_BOOTSTRAP_STD:
        multiplier *= 0.7

    return base_stake * max(0.5, min(2.0, multiplier))
