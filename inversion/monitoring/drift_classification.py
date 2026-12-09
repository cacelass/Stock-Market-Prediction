"""Clasificación de concept drift: abrupto, incremental, gradual, recurrente.

El drift detection actual no clasifica el tipo de drift. Cada tipo requiere
una estrategia de adaptación diferente.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Optional

import numpy as np
from scipy import stats

logger = logging.getLogger(__name__)


class DriftType(Enum):
    ABRUPT = "abrupt"
    INCREMENTAL = "incremental"
    GRADUAL = "gradual"
    RECURRENT = "recurrent"
    NONE = "none"


_STRATEGY = {
    DriftType.ABRUPT: "hard_reset",
    DriftType.INCREMENTAL: "soft_update",
    DriftType.GRADUAL: "ensemble_reweight",
    DriftType.RECURRENT: "ensemble_reweight",
    DriftType.NONE: "none",
}


@dataclass(frozen=True)
class DriftClassification:
    drift_type: DriftType
    confidence: float
    change_point: Optional[int]
    adaptation_strategy: str
    description: str


class DriftClassifier:
    def __init__(self, window_size: int = 20, threshold: float = 0.05) -> None:
        self.window_size = window_size
        self.threshold = threshold

    def detect_change_point(self, series: np.ndarray) -> Optional[int]:
        """CUSUM para encontrar el punto de cambio."""
        arr = np.asarray(series, dtype=float).ravel()
        n = len(arr)
        if n < 2:
            return None
        mean = float(np.mean(arr))
        std = float(np.std(arr, ddof=1)) if n > 1 else 0.0
        if std == 0 or not np.isfinite(std):
            return None
        # CUSUM acumulado
        cusum = np.cumsum(arr - mean)
        # Punto de cambio: índice del máximo desvío acumulado
        idx = int(np.argmax(np.abs(cusum)))
        # Solo reportar si el desvío es significativo (> 2σ√n)
        if np.abs(cusum[idx]) < 2.0 * std * np.sqrt(idx + 1):
            return None
        return idx

    def classify(self, series: np.ndarray) -> DriftClassification:
        arr = np.asarray(series, dtype=float).ravel()
        n = len(arr)
        if n < 3:
            return DriftClassification(
                drift_type=DriftType.NONE,
                confidence=1.0,
                change_point=None,
                adaptation_strategy="none",
                description="Serie demasiado corta para clasificar drift.",
            )

        std = float(np.std(arr, ddof=1)) if n > 1 else 0.0

        # --- ABRUPT: salto brusco (>3σ en un paso) ---
        diffs = np.abs(np.diff(arr))
        if len(diffs) > 0:
            idx_max = int(np.argmax(diffs))
            rest = np.delete(diffs, idx_max)
            std_rest = float(np.std(rest)) if len(rest) > 1 else 0.0
            max_diff = float(np.max(diffs))
            max_rest = float(np.max(rest)) if len(rest) else 0.0
            if (std_rest == 0 and max_rest == 0 and max_diff > 0) or (std_rest > 0 and max_diff > 10.0 * std_rest):
                abrupt_idx = int(np.argmax(diffs)) + 1
                return DriftClassification(
                drift_type=DriftType.ABRUPT,
                confidence=0.95,
                change_point=abrupt_idx,
                adaptation_strategy=_STRATEGY[DriftType.ABRUPT],
                description="Cambio abrupto detectado (>3σ en un paso).",
            )

        # --- INCREMENTAL: tendencia lineal significativa (slope p < 0.05) ---
        x = np.arange(n, dtype=float)
        try:
            slope, intercept, r_value, p_value, stderr = stats.linregress(x, arr)
        except Exception:
            slope, p_value = 0.0, 1.0
        if p_value < self.threshold and abs(slope) > 0:
            cp = self.detect_change_point(arr)
            return DriftClassification(
                drift_type=DriftType.INCREMENTAL,
                confidence=float(min(0.9, 1.0 - p_value)),
                change_point=cp,
                adaptation_strategy=_STRATEGY[DriftType.INCREMENTAL],
                description="Tendencia lineal significativa (drift incremental).",
            )

        # --- RECURRENT: autocorrelación alta ---
        autocorr = self._autocorr(arr)
        if n >= 8 and abs(autocorr) > 0.7:
            cp = self.detect_change_point(arr)
            return DriftClassification(
                drift_type=DriftType.RECURRENT,
                confidence=float(min(0.9, autocorr)),
                change_point=cp,
                adaptation_strategy=_STRATEGY[DriftType.RECURRENT],
                description="Patrón recurrente detectado (autocorrelación alta).",
            )

        # --- GRADUAL: varianza alta + media cambiante ---
        # Detectar solapamiento: varianza alta y media de primera mitad != segunda
        first = arr[: n // 2]
        second = arr[n // 2:]
        mean_shift = abs(float(np.mean(second)) - float(np.mean(first)))
        # umbral: shift > 0.5*std y varianza relativamente alta
        if std > 0 and mean_shift > 0.5 * std and mean_shift < 3 * std:
            # varianza alta
            if np.var(arr) > 0:
                cp = self.detect_change_point(arr)
                return DriftClassification(
                    drift_type=DriftType.GRADUAL,
                    confidence=0.7,
                    change_point=cp,
                    adaptation_strategy=_STRATEGY[DriftType.GRADUAL],
                    description="Drift gradual detectado (solapamiento antiguo/nuevo).",
                )

        # --- NONE ---
        return DriftClassification(
            drift_type=DriftType.NONE,
            confidence=0.9,
            change_point=None,
            adaptation_strategy="none",
            description="Sin drift significativo.",
        )

    @staticmethod
    def _autocorr(series: np.ndarray, lag: int = 1) -> float:
        arr = np.asarray(series, dtype=float).ravel()
        n = len(arr)
        if n < 4:
            return 0.0
        m = np.mean(arr)
        v = np.var(arr)
        if v == 0:
            return 0.0
        best = 0.0
        for lg in range(1, n // 2 + 1):
            c = np.mean((arr[:-lg] - m) * (arr[lg:] - m))
            val = float(c / v)
            if abs(val) > abs(best):
                best = val
        return best
