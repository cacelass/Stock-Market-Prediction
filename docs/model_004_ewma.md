# MODEL-004 — EWMA de fuerzas vs Dixon-Coles (1X2, walk-forward)

> [!warning] Resultado
> El filtro EWMA de fuerzas **mejora al baseline estático** (ΔBrier medio
> −0,013 en 8/8 ligas, `reports/dynamic_strength_exp.txt`) pero **pierde
> contra el Dixon-Coles de producción en 8/8 ligas**: ΔBrier +0,007 a +0,014
> y Δlogloss +0,010 a +0,021. **No se conecta.**

## Método

`experiments/model_004_ewma_vs_dc.py`:

- **EWMA causal** de ataque/defensa por equipo (halflife 10 y 20): para cada
  partido se predice **antes** de actualizar con su resultado. Las lambdas
  usan medias expansivas previas y EWMA de goles a favor/en contra.
- **1X2** = Poisson independiente con esas lambdas (truncado a 10 goles).
- **Baseline**: `prob_home_cal/prob_draw_cal/prob_away_cal` del OOF de
  producción (Dixon-Coles calibrado), cruzado por fecha y cuotas de cierre.
- **Test**: último 40 % de fechas por liga; mismas filas para EWMA y DC.

Cobertura del cruce: 3.650/3.890 filas OOF en Bundesliga (94 %); el resto de
ligas similar.

## Resultado (EWMA halflife 20)

| Liga | n test | Brier DC | Brier EWMA | ΔBrier | LogLoss DC | LogLoss EWMA | ΔLL |
|---|---:|---:|---:|---:|---:|---:|---:|
| laliga | 2026 | 0.571339 | 0.585116 | +0.013777 | 0.962167 | 0.982800 | +0.020633 |
| laliga2 | 2470 | 0.629120 | 0.636330 | +0.007210 | 1.044660 | 1.054827 | +0.010167 |
| bundesliga | 1460 | 0.583268 | 0.597106 | +0.013838 | 0.980459 | 1.000080 | +0.019621 |
| bundesliga2 | 1480 | 0.624383 | 0.634163 | +0.009780 | 1.038356 | 1.052733 | +0.014376 |
| premier | 1824 | 0.566622 | 0.578966 | +0.012344 | 0.956114 | 0.974103 | +0.017988 |
| championship | 2980 | 0.627347 | 0.634529 | +0.007182 | 1.043033 | 1.053055 | +0.010022 |
| ligue1 | 1724 | 0.591637 | 0.598674 | +0.007037 | 0.992743 | 1.003534 | +0.010791 |
| seriea | 1820 | 0.577636 | 0.587914 | +0.010278 | 0.969346 | 0.985699 | +0.016352 |

EWMA20 mejora el Brier en **0/8** ligas y el logloss en **0/8**. Halflife 10
es aún peor; se reporta en el JSON.

## Decisión

- **No conectar.** El Dixon-Coles de producción gana en Brier y logloss en
  todas las ligas; el EWMA no aporta sobre el pipeline actual.
- Se conserva como **diagnóstico** y por su valor experimental: confirma que
  un filtro simple de fuerzas bate a un baseline estático, pero no al modelo
  con features de producción.
- El `DynamicStrengthModel` (Kalman) se descartó: produce NaNs/overflow en
  muchas predicciones (`reports/dynamic_strength_exp.txt`); el EWMA es el
  filtro estable del ticket.

## Limitaciones

- El OOF del Dixon-Coles es **cross-fitted**, no estrictamente walk-forward.
- EWMA + Poisson independiente no modela marcador completo ni correlación.
- El test es el último 40 % de fechas; no se resimula staking ni CLV.
- Las cuotas de cierre se usan solo como clave de cruce, no como feature.

## Enlaces

- `experiments/model_004_ewma_vs_dc.py`
- `reports/model_004_ewma_vs_dc.json` · `reports/model_004_ewma_vs_dc.md`
- `reports/dynamic_strength_exp.txt` (EWMA vs estático)
- `tests/test_model_004_ewma.py`
