"""Calibración isotónica para Asian Handicap.

El AH tiene ECE 0.1646 (muy mal calibrado). El calibrate_ah_matrix rescala
la matriz DC a marginales 1X2 calibradas, pero no garantiza que las
probabilidades AH estén bien calibradas.

Este módulo entrena un calibrador isotónico sobre las probabilidades AH
vs outcomes reales de AH (win/loss para cada línea).

Uso:
    from inversion.calibration.ah_isotonic import AHIsotonicCalibrator

    cal = AHIsotonicCalibrator()
    cal.fit(ah_probs_train, ah_outcomes_train)
    ah_probs_cal = cal.predict(ah_probs_test)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass(frozen=True)
class AHCalibrationResult:
    """Resultado de calibración AH."""

    brier_before: float
    brier_after: float
    ece_before: float
    ece_after: float
    n_samples: int
    improvement: float  # brier_before - brier_after (positivo = mejora)


class AHIsotonicCalibrator:
    """Calibrador isotónico para probabilidades de Asian Handicap.

    Entrena un IsotonicRegression sobre p_ah vs outcome_ah (1=win, 0=loss).
    Aplica la calibración a nuevas probabilidades.
    """

    def __init__(self, min_samples: int = 30) -> None:
        self.min_samples = min_samples
        self._calibrator = None
        self._fitted = False

    def fit(self, ah_probs: np.ndarray, ah_outcomes: np.ndarray) -> "AHIsotonicCalibrator":
        """Entrena el calibrador.

        Args:
            ah_probs: array de probabilidades AH (0-1)
            ah_outcomes: array de outcomes (1=win, 0=loss, 0.5=half)
        """
        from sklearn.isotonic import IsotonicRegression

        ah_probs = np.asarray(ah_probs, dtype=float).ravel()
        ah_outcomes = np.asarray(ah_outcomes, dtype=float).ravel()

        # Filtrar NaN
        mask = np.isfinite(ah_probs) & np.isfinite(ah_outcomes)
        ah_probs = ah_probs[mask]
        ah_outcomes = ah_outcomes[mask]

        if len(ah_probs) < self.min_samples:
            self._fitted = False
            return self

        cal = IsotonicRegression(out_of_bounds="clip")
        cal.fit(ah_probs, ah_outcomes)
        self._calibrator = cal
        self._fitted = True
        return self

    def predict(self, ah_probs: np.ndarray) -> np.ndarray:
        """Aplica la calibración."""
        ah_probs = np.asarray(ah_probs, dtype=float).ravel()
        result = ah_probs.copy()
        mask = np.isfinite(ah_probs)
        if self._fitted and self._calibrator is not None and mask.any():
            result[mask] = self._calibrator.predict(ah_probs[mask])
        return result

    def evaluate(self, ah_probs: np.ndarray, ah_outcomes: np.ndarray) -> AHCalibrationResult:
        """Evalúa la calibración antes y después."""
        ah_probs = np.asarray(ah_probs, dtype=float).ravel()
        ah_outcomes = np.asarray(ah_outcomes, dtype=float).ravel()

        mask = np.isfinite(ah_probs) & np.isfinite(ah_outcomes)
        ah_probs = ah_probs[mask]
        ah_outcomes = ah_outcomes[mask]

        # Brier before
        brier_before = float(np.mean((ah_probs - ah_outcomes) ** 2))

        # ECE before
        ece_before = self._ece(ah_probs, ah_outcomes)

        # Calibrate
        cal_probs = self.predict(ah_probs)

        # Brier after
        brier_after = float(np.mean((cal_probs - ah_outcomes) ** 2))

        # ECE after
        ece_after = self._ece(cal_probs, ah_outcomes)

        return AHCalibrationResult(
            brier_before=round(brier_before, 6),
            brier_after=round(brier_after, 6),
            ece_before=round(ece_before, 6),
            ece_after=round(ece_after, 6),
            n_samples=len(ah_probs),
            improvement=round(brier_before - brier_after, 6),
        )

    @staticmethod
    def _ece(probs: np.ndarray, outcomes: np.ndarray, n_bins: int = 10) -> float:
        ece = 0.0
        bins = np.linspace(0, 1, n_bins + 1)
        for i in range(n_bins):
            mask = (probs >= bins[i]) & (probs < bins[i + 1])
            if mask.sum() > 0:
                ece += abs(probs[mask].mean() - outcomes[mask].mean()) * mask.sum()
        return float(ece / len(probs)) if len(probs) > 0 else 0.0
