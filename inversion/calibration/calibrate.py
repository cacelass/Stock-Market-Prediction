"""Calibración de probabilidades — fachada de re-exportación (ISSUE-035).

La implementación vive en:
  - ``calibrators``: métricas (Brier/ECE), calibradores Platt/Isotónica/Vector/
    Tail, cross-fit y la calibración principal.
  - ``meta_models``: ``StackingMetaModel``, ``StackingDrawModel``,
    ``ConformalCalibrator`` y ``StackingEnsembleV2``.

Se mantienen aquí todos los nombres históricos para que los ``joblib``
guardados que referencian ``edgebet.calibration.calibrate.<Clase>`` sigan
cargando (pickle resuelve por módulo+nombre).
"""

from __future__ import annotations

from inversion.calibration.calibrators import (
    DRIFT_BRIER_THRESHOLD,
    ODD_SEGMENTS,
    CalibrationMethod,
    IsotonicCalibrator,
    PlattCalibrator,
    SegmentedIsotonicCalibrator,
    TailOnlyCalibrator,
    VectorScalingCalibrator,
    _single_threaded_blas,
    brier_score,
    calibrate,
    calibration_based_model_selection,
    classwise_expected_calibration_error,
    cross_fit_calibrate,
    cross_fit_tail_calibrate,
    expected_calibration_error,
    get_calibration_curve,
    monitor_calibration_drift,
    odds_zone_label,
    resolve_tail_calibrator,
    zone_flip_rate,
)
from inversion.calibration.meta_models import (
    ConformalCalibrator,
    StackingDrawModel,
    StackingEnsembleV2,
    StackingMetaModel,
)

__all__ = [
    "CalibrationMethod",
    "DRIFT_BRIER_THRESHOLD",
    "ODD_SEGMENTS",
    "PlattCalibrator",
    "VectorScalingCalibrator",
    "IsotonicCalibrator",
    "SegmentedIsotonicCalibrator",
    "TailOnlyCalibrator",
    "StackingMetaModel",
    "StackingDrawModel",
    "ConformalCalibrator",
    "StackingEnsembleV2",
    "odds_zone_label",
    "zone_flip_rate",
    "brier_score",
    "expected_calibration_error",
    "classwise_expected_calibration_error",
    "calibration_based_model_selection",
    "cross_fit_calibrate",
    "cross_fit_tail_calibrate",
    "resolve_tail_calibrator",
    "calibrate",
    "get_calibration_curve",
    "monitor_calibration_drift",
]
