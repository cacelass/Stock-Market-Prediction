# Calibración OOS del clasificador direccional (CAL-009)

> [!warning] Resultado
> Las probabilidades OOS del modelo están **severamente sobreconfiadas**
> (pendiente de recalibración global a ≈ 0.16), pero el problema de fondo es
> que **apenas discriminan**: AUC OOS por ticker 0.46–0.57. Condicionar la
> calibración por régimen o liquidez **no mejora** a un Platt global.

## Medición

- 11.619 probabilidades OOS walk-forward (RandomForest expanding-window,
  5 folds, último 40 % del histórico, sin shuffle) sobre 7 tickers.
- Pendiente de recalibración `y ~ b + a·logit(p)` por máxima verosimilitud:
  `a < 1` sobreconfianza, `a > 1` infraconfianza, `a = 1` escala correcta.
- Bootstrap clusterizado por fecha y por ticker (500 réplicas, seed 42, IC
  conservador = unión). Significativa solo si el IC excluye 1.
- Régimen GMM de 5 estados ajustado solo en el tramo pre-OOS; liquidez de
  Amihud en terciles del tramo de entrenamiento.

## Números

| segmento | n | a | IC bootstrap | ¿a≠1? |
|---|---:|---:|---|---|
| global | 11619 | 0.162 | [−0.009, 0.329] | sí |
| bull | 3349 | 0.077 | [−0.036, 0.205] | sí |
| bear | 1183 | 0.116 | [−0.224, 0.481] | sí |
| high_vol | 2628 | 0.139 | [−0.230, 0.573] | sí |
| low_vol | 3332 | 0.216 | [−0.016, 0.367] | sí |
| neutral | 1127 | 0.288 | [−0.047, 0.593] | sí |

Brier/ECE OOS (n = 9.297): raw 0.245/0.101 → Platt global 0.231/0.023 →
segmento 0.232/0.032.

- ΔBrier (segmento − Platt) = **+0.00115**, IC [+0.00060, +0.00164] → empeora.
- ΔECE = **+0.00954**.
- AUC OOS por ticker: AAPL 0.492, AMZN 0.548, GOOGL 0.549, META 0.513,
  MSFT 0.563, NVDA 0.457, TSLA 0.566.

## Lectura

1. **La pendiente baja no es un fallo del calibrador**: con AUC ≈ 0.5 las
   probabilidades no ordenan los outcomes y la recalibración tiende a colapsar
   hacia la base rate.
2. **Platt global basta.** No invertir en calibradores por régimen/liquidez
   hasta que la discriminación (AUC) mejore; el condicionamiento añade ruido de
   estimación, como el paper 2602.19520v2 muestra en prediction markets.
3. El umbral de señal (`DEFAULT_THRESHOLD = 0.6`) opera sobre probabilidades
   sin calibrar en producción; cualquier cambio de umbral debe hacerse sobre
   probabilidades calibradas y con CLV OOS positivo.
4. Coherente con `docs/mispriced_odds.md`: Platt global no corrige los bins
   extremos; la cola necesita tratamiento específico.

## Enlaces

- `reports/calibracion_condicional.md` · `reports/calibration_by_regime.csv` · `reports/oos_predictions.csv`
- `inversion/calibration/regime_calibration.py` · `tests/test_calibration_by_regime.py`
- `docs/knowledge/papers/2602.19520v2.md` (paper adaptado) · feature `CAL-009`
