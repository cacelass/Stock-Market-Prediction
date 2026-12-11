# Audit ML / Modelo / Pipeline — Oportunidades y debilidades

Fecha: 2026-06-10 (exploración estática, sin ejecutar tests/modelos)
Alcance: `main.py`, `inversion/data/make_dataset.py`, `inversion/features/build_features.py`, `inversion/models/*`, `inversion/sentiment/*`, `inversion/backtest/*`, `inversion/tuning/tune_model.py`, `config/tickers.yaml`, `references/00-objetivo.md`.

## Hallazgos críticos (Alta)

1. **Desalineación objetivo ↔ implementación.** `references/00-objetivo.md` define objetivo primario = riesgo/volatilidad realizada 10d (R²>=0.15, Spearman>=0.40), dirección secundaria AUC>=0.55. El pipeline principal (`main.py`, `make_dataset.py`, `train_model.py`) entrena clasificador binario “sube >2% en 5 días” y reporta accuracy/AUC. No hay pipeline que mida el objetivo primario declarado.
2. **Evaluación no robusta OOS.** `main.py`/`train_ticker` hacen un único split temporal 80/20. `tune_model.py` usa walk-forward para hiperparámetros pero el rendimiento final sigue siendo single-split. `walk_forward_backtest.py` es esqueleto; `walk_forward_framework.py` es serio (rolling+embargo+costes) pero no está cableado al flujo oficial.
3. **Target frágil en `main.py` (leakage latente).** `future_close.shift(-5)` produce NaN en cola; `NaN > x` da `False` y `dropna` no lo elimina (queda como 0). Se salva por `iloc[:-PREDICTION_WINDOW]` posterior. `make_dataset.build_ml_ready` sí lo hace bien. Dos implementaciones divergentes = riesgo de regresión.
4. **Sentiment no integrado / riesgo de leakage si se integra mal.** `main.py`/`make_dataset` no añaden sentimiento; `constants.SENTIMENT_COLS` existe pero no hay pipeline reproducible que las construya. `sentiment/analyzer.py` agrupa por día sin cutoff de cierre de mercado/timezone-aware → lookahead si se mergea por calendario.

## Hallazgos medios

5. **Dos pipelines inconsistentes (train/serve skew).** `main.py` (12 features, RF defaults) vs `train_model.train_ticker` (constants/Optuna/ensemble/calibrated opcional) vs `predict_model` (rutas pooled/global/ensemble confusas). No hay schema único de features.
6. **Sin purga/embargo en evaluación principal.** Target a 5 días solapa train/test en el borde; `walk_forward_framework.py` tiene embargo pero no se usa.
7. **Métricas insuficientes.** Solo accuracy/AUC/classification_report. Falta Brier/logloss, PR-AUC, tasa base, calibración, matriz de confusión persistida. `train_calibrated_rf` y `conformal.py` existen pero no son camino por defecto.
8. **Target >2%/5d poco realista.** Umbral fijo no ajustado por volatilidad/costes; decisión a 0.5 fija. `backtest/realistic.py` no conectado a señales.
9. **Calidad de datos/definiciones.** RSI usa SMA (no Wilder), VWAP es proxy `(H+L+C)/3`, `main.py` hardcodea NVDA aunque config tiene 7 tickers.

## Hallazgos bajos

10. **Ensemble/predict_ensemble con defectos de implementación** (mezcla escalado/probas, promedio inconsistente). Ruta no confiable.
11. **Walk-forward simple induce falsa confianza** (win_rate por signo, sin costes/posición).

## Oportunidades priorizadas

- **P0** Alinear problema al objetivo (volatilidad 10d como primario) o redefinir objetivo explícitamente; medir R2/Spearman walk-forward.
- **P0** Evaluación walk-forward canónica (expanding, embargo>=horizonte, por fold/ticker, con costes) como gate.
- **P0** Unificar construcción de target en función segura única (patrón `make_dataset`).
- **P1** Contrato único de features/schema versionado compartido por train/predict.
- **P1** Protocolo de sentimiento con cutoff de mercado/timezone, solo pasado, impacto medido vs baseline.
- **P1** Brier/logloss/PR-AUC/calibración + conformal/abstención como camino por defecto.
- **P1** Umbral por utilidad neta de costes; considerar target ajustado por volatilidad.
- **P2** Robustez estadística (DSR/PBO sobre trials Optuna).
- **P2** Reparar/retirar rutas rotas (predict_ensemble) y añadir tests de no-leakage/alineación/schema.

## Mínimo para confiabilidad

Objetivo único medible; walk-forward OOS con embargo como gate; un builder/schema; target seguro único; calibración+incertidumbre; sentimiento solo con alineación demostrable; evidencia de robustez (DSR/PBO).
