# Calibración condicional por régimen (CAL-009)

Generado por `inversion/calibration/regime_calibration.py` sobre 7 tickers
(AAPL, MSFT, GOOGL, AMZN, META, TSLA, NVDA) y 11619 observaciones OOS walk-forward.

## Protocolo

- **Probabilidades OOS**: RandomForest expanding-window (5 folds, último 40% del
  histórico), sin shuffle. Cada fold entrena solo con el pasado.
- **Segmentos**: régimen GMM de 5 estados (`inversion/market_regime.py`) ajustado
  **solo** en el tramo pre-OOS; liquidez de Amihud en terciles del tramo de
  entrenamiento; fold temporal.
- **Horizonte**: el target del proyecto es único ("sube >2% en 5 días"), así que
  no existe un eje de horizonte que segmentar. Se usa el fold como tercer eje
  temporal y se documenta aquí en vez de inventar horizontes.
- **Pendiente de recalibración**: `y ~ b + a·logit(p)` por máxima verosimilitud.
  `a<1` ⇒ sobreconfianza; `a>1` ⇒ infraconfianza; `a=1` ⇒ escala correcta.
- **Bootstrap**: 500 réplicas remuestreando **fechas** completas (dependencia
  cross-ticker) y, por separado, **tickers** completos (dependencia serial). El IC
  es el conservador (unión de ambos). Una pendiente es significativa solo si su
  IC excluye 1.
- **Comparación sin fuga**: para cada fold k≥1, Platt global y calibración por
  segmento se ajustan solo con folds anteriores y se evalúan en k.

### Señal OOS por ticker

| ticker | n | auc | mean_p | mean_y |
|---|---|---|---|---|
| AAPL | 1776 | 0.492 | 0.417 | 0.359 |
| AMZN | 1856 | 0.548 | 0.415 | 0.330 |
| GOOGL | 1776 | 0.549 | 0.310 | 0.346 |
| META | 1234 | 0.513 | 0.367 | 0.374 |
| MSFT | 1776 | 0.563 | 0.440 | 0.316 |
| NVDA | 1776 | 0.457 | 0.418 | 0.450 |
| TSLA | 1425 | 0.566 | 0.463 | 0.400 |

Si el AUC es ≈0.5 el modelo OOS apenas discrimina: la pendiente de
recalibración baja hacia 0 no es un fallo del ajuste, sino que las
probabilidades no ordenan los outcomes.

## Pendientes por segmento

### Global

| segmento | n | a | b | se_date | se_ticker | ci_lo | ci_hi | a≠1 sig. |
|---|---|---|---|---|---|---|---|---|
| all | 11619 | 0.162 | -0.481 | 0.041 | 0.085 | -0.009 | 0.329 | True |

### Por régimen

| segmento | n | a | b | se_date | se_ticker | ci_lo | ci_hi | a≠1 sig. |
|---|---|---|---|---|---|---|---|---|
| bear | 1183 | 0.116 | -0.431 | 0.115 | 0.188 | -0.224 | 0.481 | True |
| bull | 3349 | 0.077 | -0.544 | 0.060 | 0.059 | -0.036 | 0.205 | True |
| high_vol | 2628 | 0.139 | -0.503 | 0.076 | 0.215 | -0.230 | 0.573 | True |
| low_vol | 3332 | 0.216 | -0.426 | 0.060 | 0.103 | -0.016 | 0.367 | True |
| neutral | 1127 | 0.288 | -0.471 | 0.112 | 0.172 | -0.047 | 0.593 | True |

### Por liquidez

| segmento | n | a | b | se_date | se_ticker | ci_lo | ci_hi | a≠1 sig. |
|---|---|---|---|---|---|---|---|---|
| illiquid | 277 | -0.470 | -0.387 | 0.185 | 0.645 | -0.848 | 1.326 | False |
| liquid | 10910 | 0.185 | -0.480 | 0.042 | 0.089 | 0.015 | 0.352 | True |
| mid | 432 | 0.120 | -0.471 | 0.184 | 0.492 | -0.770 | 2.072 | False |

### Por fold

| segmento | n | a | b | se_date | se_ticker | ci_lo | ci_hi | a≠1 sig. |
|---|---|---|---|---|---|---|---|---|
| 0 | 2322 | 0.189 | -0.343 | 0.080 | 0.181 | -0.150 | 0.559 | True |
| 1 | 2322 | 0.140 | -0.491 | 0.064 | 0.148 | -0.151 | 0.412 | True |
| 2 | 2322 | 0.180 | -0.530 | 0.082 | 0.145 | 0.017 | 0.561 | True |
| 3 | 2322 | 0.328 | -0.296 | 0.094 | 0.096 | 0.108 | 0.503 | True |
| 4 | 2331 | 0.162 | -0.623 | 0.103 | 0.241 | -0.142 | 0.620 | True |

### Régimen × liquidez

| segmento | n | a | b | se_date | se_ticker | ci_lo | ci_hi | a≠1 sig. |
|---|---|---|---|---|---|---|---|---|
| bear|liquid | 1038 | 0.095 | -0.433 | 0.133 | 0.184 | -0.216 | 0.508 | True |
| bull|liquid | 3160 | 0.098 | -0.542 | 0.063 | 0.056 | -0.034 | 0.220 | True |
| bull|mid | 148 | -0.211 | -0.644 | 0.300 | 0.799 | -1.315 | 3.006 | False |
| high_vol|liquid | 2510 | 0.155 | -0.512 | 0.084 | 0.227 | -0.234 | 0.597 | True |
| low_vol|liquid | 3133 | 0.248 | -0.422 | 0.063 | 0.095 | 0.034 | 0.402 | True |
| low_vol|mid | 113 | 0.130 | -0.404 | 0.366 | 3.081 | -0.746 | 15.396 | False |
| neutral|liquid | 1069 | 0.349 | -0.428 | 0.119 | 0.152 | 0.069 | 0.620 | True |

De 7 segmentos régimen×liquidez con n≥100, **5** tienen
pendiente significativamente distinta de 1 (IC bootstrap sin 1). El detalle por
fold está en `reports/calibration_by_regime.csv`.

## Brier/ECE: raw vs Platt global vs segmento

### Agregado (folds evaluados)

| method | n | brier | ece |
|---|---|---|---|
| raw | 9297 | 0.245 | 0.101 |
| platt | 9297 | 0.231 | 0.023 |
| segment | 9297 | 0.232 | 0.032 |

### Por fold

| fold | method | n | brier | ece |
|---|---|---|---|---|
| 1 | raw | 2322 | 0.254 | 0.127 |
| 1 | platt | 2322 | 0.234 | 0.032 |
| 1 | segment | 2322 | 0.237 | 0.059 |
| 2 | raw | 2322 | 0.256 | 0.138 |
| 2 | platt | 2322 | 0.232 | 0.024 |
| 2 | segment | 2322 | 0.233 | 0.031 |
| 3 | raw | 2322 | 0.238 | 0.074 |
| 3 | platt | 2322 | 0.233 | 0.012 |
| 3 | segment | 2322 | 0.233 | 0.015 |
| 4 | raw | 2331 | 0.232 | 0.086 |
| 4 | platt | 2331 | 0.223 | 0.044 |
| 4 | segment | 2331 | 0.223 | 0.046 |

ΔBrier (segmento − Platt) = **+0.00115**
(IC bootstrap conservador [+0.00060, +0.00164]).
ΔECE (segmento − Platt) = **+0.00954**.
Negativo = el segmento mejora.

## Veredicto

**No:** la calibración por segmento empeora el Brier de forma significativa (el IC del ΔBrier excluye 0 por arriba); el condicionamiento no aporta.

## Limitaciones

- La comparación sin fuga solo puede evaluar folds 1-4: el primer fold OOS no
  tiene pasado OOS con el que ajustar calibradores.
- Los terciles de liquidez se fijan en el tramo de entrenamiento; como el
  volumen en dólares crece con el tiempo, el tramo OOS cae mayoritariamente en
  el bucket líquido y los otros dos son pequeños (SE anchos).
- `inversion.models` no importa en este checkout (import roto preexistente en
  `train_ensemble.py` → `fit_and_save_scaler`), así que las features se
  seleccionan del propio dataset ml_ready (numéricas salvo OHLCV y target) en
  vez de con `available_feature_cols`, y los mejores hiperparámetros se leen
  del JSON de Optuna directamente.
- El régimen es una etiqueta descriptiva del GMM, no una señal tradeable; el
  mapeo estado→nombre es el fijo del repo y no se reordena por datos.
- La liquidez de Amihud se calcula desde `return`, `close` y `volume` porque la
  columna `amihud_illiquidity` no está cableada en el dataset ml_ready.
- Con 7 tickers, el bootstrap por ticker es grueso (7 clusters); por eso se
  reporta junto al de fecha y se usa el IC conservador.
- El bootstrap condiciona en los segmentos observados: no cubre incertidumbre
  sobre la asignación de régimen.
