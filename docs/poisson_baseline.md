---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - poisson
  - maher
  - baseline
---

# Baseline Poisson de Maher (PAPER-074)

> [!info] Resultado
> Un Poisson con efectos de equipo (Maher, 1982), ajustado walk-forward, es
> **peor que el mercado** en 4/4 ligas. Confirma que un modelo simple de goles
> no bate al cierre; sirve como baseline, no como estrategia.

## Método

`experiments/poisson_baseline.py`:

- Dos `PoissonRegressor` (goles local y visitante) con one-hot de equipo y
  ventaja de campo.
- Ajuste solo con temporadas anteriores; predicción de la temporada actual.
- Matriz de marcadores 0–8; probabilidades 1X2.
- Comparación con cuotas de cierre.

## Resultados

| Liga | n | Brier Poisson | Brier mercado | LogLoss Poisson | LogLoss mercado |
|---|---:|---:|---:|---:|---:|
| LaLiga | 4.558 | 0,5871 | **0,5666** | 0,9855 | **0,9553** |
| LaLiga2 | 5.480 | 0,6486 | **0,6260** | 1,0723 | **1,0392** |
| Bundesliga | 3.653 | 0,6026 | **0,5826** | 1,0089 | **0,9790** |
| Premier | 4.556 | 0,5937 | **0,5627** | 0,9973 | **0,9514** |

## Lectura

1. **Peor en Brier y log-loss en 4/4**: la diferencia es 1,5–3,5 puntos de
   Brier, no ruido.
2. **El Poisson no incorpora información de mercado** (lesiones, alineaciones,
   contexto); el cierre sí.
3. **Baseline útil**: cualquier modelo nuevo debe superar a este Poisson y al
   Elo antes de considerarse.
4. **No se conecta**.

## Relación con PAPER-017 (Wilkens)

El paper de Wilkens pregunta si modelos simples pueden batir las cuotas en la
Bundesliga. Nuestro Poisson (Bundesliga: Brier 0,6026 vs 0,5826) dice que no
con los datos y el ajuste actual. La conclusión es consistente con Elo
(`PAPER-078`): los modelos simples predicen, pero no superan el cierre.

## Enlaces

- `experiments/poisson_baseline.py` · `reports/poisson_baseline.json`
- `docs/elo_baseline.md`
- `docs/papers/registry_102.json` (PAPER-074)
