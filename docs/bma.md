# BMA / combinación de pronósticos

Experimento: `experiments/bma_exp.py`. Walk-forward por temporada, 8 ligas,
30.499 partidos OOS.

## Qué se probó

Pesos sobre el simplex aprendidos en train minimizando log-loss (BMA
aproximada) para combinar modelo calibrado (Platt) y mercado (Shin). Se
comparan: modelo, mercado, pool lineal 50/50, log-opinion pool 50/50, BMA,
log-BMA y best-single elegido en train.

## Resultado (pooled)

| Método | Brier | LogLoss | RPS |
|---|---:|---:|---:|
| modelo | 0.600055 | 1.003634 | 0.203898 |
| **mercado** | **0.594178** | **0.994754** | **0.201364** |
| linear50 | 0.595272 | 0.996403 | 0.201811 |
| log50 | 0.595224 | 0.996306 | 0.201787 |
| BMA | 0.594171 | 0.994726 | 0.201359 |
| log-BMA | **0.594166** | **0.994722** | **0.201357** |
| best-single | 0.594178 | 0.994754 | 0.201364 |

BMA/log-BMA mejoran al mercado en **1.2e-5 Brier** y **3.2e-5 log-loss**:
ruido, no una mejora operativa.

## Pesos del modelo

| Liga | w_model medio |
|---|---:|
| bundesliga | 0.123 |
| bundesliga2 | 0.175 |
| premier | 0.137 |
| laliga2 | 0.136 |
| championship | 0.023 |
| laliga | 0.020 |
| seriea | 0.018 |
| ligue1 | 0.002 |

El modelo aporta algo de información independiente en Bundesliga/Premier/
LaLiga2 (peso 0.12–0.18), pero el peso conjunto es demasiado bajo para mover
las métricas.

## Decisión

**No se conecta.** El efecto es de 1e-5 y el peso del modelo es marginal; no
supera la regla de tamaño del efecto de `AGENTS.md`. Se documenta como
evidencia de que el modelo no añade sobre el cierre.
