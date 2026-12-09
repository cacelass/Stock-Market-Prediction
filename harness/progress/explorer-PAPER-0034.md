# explorer · PAPER-0034

- **Fecha:** 2026-12-09
- **Veredicto:** ok

Fecha: 2026-12-09 · Veredicto: adapt

## Respuesta

**Qué mide el paper.** Calibración de precios binarios en prediction markets (Kalshi/Polymarket; 353M trades, 429k contratos) condicionada por dominio del evento, tiempo al vencimiento y tamaño del trade. Metodología concreta: (a) descomposición descriptiva de pendientes logísticas de recalibración por celda (regresión `resultado ~ a·logit(precio) + b` por celda y atribución de la varianza de las pendientes a los ejes), (b) modelo bayesiano de error de medición que propaga la incertidumbre de la primera etapa, (c) bootstraps clusterizados por mercado y por evento. Hallazgos: infraconfianza persistente en mercados políticos (precios comprimidos hacia 50%), los trades grandes comprimen más, y con SE clusterizados ~la mitad de la variación bruta de pendientes es ruido de estimación.

**Qué es transferible.** La idea diagnóstica, no los resultados: la calibración es condicional y se juzga por la pendiente por segmento, no solo por ECE/Brier agregado. Segmentos naturales aquí: régimen de mercado (bucket de volatilidad, tendencia), horizonte (dirección 5d vs volatilidad 10d), liquidez/volumen y ticker. Pendiente <1 = sobreconfianza (probabilidades demasiado extremas); >1 = infraconfianza. Importa porque las probabilidades alimentan dimensionado (`inversion/risk/kelly_market.py`) y umbrales de viabilidad (`inversion/trading/viabilidad.py:165`). El bootstrap clusterizado por fecha (correlación transversal) y ticker también es directamente adaptable.

**Qué no es transferible.** El objeto medido: precios de contratos binarios de eventos, no retornos de acciones. No hay eje de tamaño de trade equiparable (solo OHLCV diario + volumen), ni "tiempo al vencimiento" equivalente al horizonte de predicción, ni el dominio político. Los hallazgos empíricos (infraconfianza en política) no dicen nada sobre equities.

**Decisión: adapt** (coincide con la que ya anota la nota, pero por metodología de diagnóstico, no por keywords). No `adopt`: no hay modelo ni método que se adopte tal cual. No `discard`: la descomposición de pendientes + bootstrap clusterizado mejora cómo se evalúa la calibración, ya una palanca del proyecto (EXP-002). Es trabajo real, no un atajo: el código de calibración actual es en buena parte heredado de la plantilla de fútbol y hay módulos que no importan.

## Dónde está

- Nota del paper: `docs/knowledge/papers/2602.19520v2.md` (abstract en líneas 11-19; la sección de relevancia dice `adapt` por 4 keywords)
- Calibración jerárquica ya existente, lo más cercano a calibración por dominio: `inversion/calibration/hierarchical.py` (niveles global/sector/season, Platt/isotónico/segmentado, bootstrap de folds en líneas 400-412)
- Métricas y monitor: `inversion/calibration/calibrators.py` (`expected_calibration_error`, `monitor_calibration_drift` línea 816, `DRIFT_BRIER_THRESHOLD`)
- Gap de calibración en monitorización: `inversion/monitoring/model_monitor.py:361` (`_monitor_calibration`; `calibration_gap` línea 63)
- Bootstrap ya disponible para adaptar: `inversion/stats/forecast_tests.py` (circular block bootstrap, línea 65) y `inversion/models/audit_metrics.py:21` (`bootstrap_delta_ic`)
- Marco de evaluación walk-forward: `inversion/backtest/walk_forward_backtest.py`
- Consumidores de la probabilidad: `inversion/risk/kelly_market.py`, `inversion/trading/viabilidad.py:165`
- Feature de calibración ya cerrada: `EXP-002` en `harness/featureslist.json`. No hay feature abierta a la que enlazar.

## Riesgos y sorpresas

- El paper avisa de que ~la mitad de la variación de pendientes es ruido: adaptar la descomposición sin bootstrap clusterizado produce narrativas falsas por régimen.
- El código de calibración está a medio migrar: `inversion/calibration/hierarchical.py:44` importa `inversion.models.benchmark_metrics` (no existe en el árbol) y `inversion/monitoring/market_monitor.py:41` importa `inversion.backtest.eval_ah_calibration` (ausente). `import inversion.calibration.hierarchical` falla hoy vía `inversion/models/__init__.py` (`fit_and_save_scaler` ausente).
- La calibración no es el objetivo principal (volatilidad, R²); dirección es secundaria. Vale como diagnóstico del clasificador y del sizing, no como prioridad.
- El mercado binario invita a analogías fáciles (precio=probabilidad) que no se sostienen en un precio de acción.

## Sin verificar

- No leí el PDF (no está descargado); todo sale del abstract y de la nota.
- No comprobé si los tests que cubren `hierarchical.py` se ejecutan (el módulo no importa en el estado actual).
- No medí el beneficio real de una pendiente por régimen en este dataset; sería trabajo de implementación.
