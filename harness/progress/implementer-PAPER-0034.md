# implementer · PAPER-0034

- **Fecha:** 2026-12-09
- **Veredicto:** ok

## Qué corregí
- docs/knowledge/papers/2602.19520v2.md, sección Linkage, línea 21:
  - `ConformalConfig` groups in `inversion/calibration/meta_models.py` → `ConformalCalibrator` groups in `inversion/calibration/meta_models.py:531` (la clase real; `ConformalConfig` no existe en el repo).
  - `ConditionalCalibrator.group_by` in `inversion/calibration/market_calibrate.py:143` → `...market_calibrate.py:158` (143 es la cabecera de la clase; 158 es la firma de `fit` con `group_by`).
- Ningún otro cambio: no se tocó el resto de la nota, ni código, ni tests, ni harness/.

## Verificación
- Leído inversion/calibration/meta_models.py:531 → `class ConformalCalibrator:` confirmado.
- Leído inversion/calibration/market_calibrate.py:143-158 → `class ConditionalCalibrator:` en 143, `group_by: str = "quota_segment"` en la firma de `fit` en 158, confirmado.

## Línea final (Linkage)
"**Linkage:** The adapted methodology would be evaluated walk-forward (`inversion/backtest/walk_forward_backtest.py`) by fitting slopes per segment on surfaces that already exist: regime/horizon/liquidity groups via `ConformalCalibrator` groups in `inversion/calibration/meta_models.py:531` (Mondrian τ per group with global fallback, `min_group_n=30`), `ConditionalCalibrator.group_by` in `inversion/calibration/market_calibrate.py:158`, and the per-regime classifiers in `inversion/models/regime_models.py` (trained, currently uncalibrated). Downstream consumers are the fixed signal threshold (`inversion/trading/signals.py:20`, `DEFAULT_THRESHOLD = 0.6`) and the per-ticker threshold calibration in `inversion/trading/viabilidad.py:165`. The clustered bootstrap can reuse the circular block bootstrap in `inversion/stats/forecast_tests.py:65`. EXP-002 (calibration levers) is the prior evaluation this builds on."

## Qué falta
- Nada pendiente del bloqueante; el cambio es solo documental.
