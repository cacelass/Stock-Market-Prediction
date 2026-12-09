# QUANT-001 — Market Residual Learning

- **Ticket GEAS:** `4fecea86-61fd-46c3-9e14-b88120d40c93`
- **Fecha:** 2026-11-23
- **Reproducible:** `uv run python experiments/quant_001_market_residual.py` →
  `reports/quant_001_market_residual.json` (requiere `reports/oof_preds_*.parquet`,
  generados por `make train` y no versionados).
- **Alcance:** diagnóstico; no conecta nada.

## Hipótesis falsable

El residuo entre el modelo y el mercado contiene señal corregible: un blend o
una corrección del residuo debería batir al mercado de cierre en
Brier/log-loss fuera de muestra.

**Baseline:** probabilidades devigadas del cierre.
**Test:** (a) blend con peso elegido en temporadas pasadas; (b) regresión
logística multinomial sobre `logit(modelo) − logit(mercado)` y
`logit(mercado)`.
**Refutación:** si ninguna corrección mejora el Brier/log-loss OOS del mercado,
no hay señal incremental y no se conecta.

## Dataset y validación

- 38.937 partidos de 8 ligas (2012-2025) con OOF calibrado y cierre.
- Walk-forward estricto: para cada temporada se entrena solo con las
  anteriores y se evalúa en la siguiente. 13 temporadas evaluables.
- Sin fuga: el mercado de cierre se usa como baseline, no como feature del
  modelo de producción; el blend se elige en train.

## Resultados OOS

| Métrica | Mercado | Modelo actual | Blend | Residual |
|---|---:|---:|---:|---:|
| Log-loss | **0,99726** | 1,00712 | 0,99727 | 0,99892 |
| Brier 1X2/3 | **0,59597** | 0,60247 | 0,59598 | 0,59701 |
| ECE top-label | 0,01929 | — | 0,01941 | 0,01913 |

- **Blend:** Δlog-loss +0,00001 y ΔBrier +0,000005 frente al mercado. Es ruido
  operativo (no relevante) y el peso elegido suele ser 0–0,1; el modelo no
  aporta.
- **Residual:** Δlog-loss +0,00166 y ΔBrier +0,00104 frente al mercado; empeora.
  El ECE top-label baja 0,00016, pero la métrica propia (log-loss/Brier) manda.
- Por temporada, el blend no mejora de forma consistente; el residual alterna
  signos y pierde en la mayoría.

## Decisión

**Hipótesis refutada.** El residuo modelo−mercado no contiene información
incremental que mejore las scoring rules propias fuera de muestra; el mercado
sigue siendo el baseline a batir. **No se conecta** ningún blend ni corrección
al pipeline. **Impacto: no aplica / no medible** (resultado negativo
documentado). El script queda como diagnóstico reproducible.

## Enlaces

- `experiments/quant_001_market_residual.py`
- `reports/quant_001_market_residual.json`
- `tests/test_quant_001.py`
- `reports/model_benchmark.json` · `docs/diag_001_diagnostico.md`
