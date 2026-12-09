---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - elo
  - baseline
  - paper
---

# Baseline Elo vs mercado (PAPER-078)

> [!info] Resultado
> El Elo walk-forward **no bate al mercado** en ninguna de las 4 ligas
> probadas. Es un baseline útil y barato, no una fuente de edge. Confirma la
> lección del paper: los modelos simples pueden predecir, pero no superan el
> cierre.

## Método

`experiments/elo_baseline.py`:

- Elo con K=20, ventaja de campo 65 y multiplicador por diferencia de goles.
- El Elo se actualiza **después** de predecir (sin leakage).
- Mapeo Elo→1X2 con regresión logística multinomial ajustada solo con partidos
  anteriores, refit cada 200 partidos.
- Comparación con cuotas de cierre (`mkt_close_*`).

## Resultados

| Liga | n | Brier Elo | Brier mercado | LogLoss Elo | LogLoss mercado |
|---|---:|---:|---:|---:|---:|
| LaLiga | 5.126 | 0,5868 | **0,5649** | 0,9851 | **0,9527** |
| LaLiga2 | 6.171 | 0,6390 | **0,6253** | 1,0586 | **1,0383** |
| Bundesliga | 4.125 | 0,6011 | **0,5816** | 1,0062 | **0,9775** |
| Premier | 5.150 | 0,5806 | **0,5633** | 0,9791 | **0,9523** |

## Lectura

1. El Elo es **peor en Brier y log-loss** en 4/4 ligas. La diferencia es
   grande (1,5–3,5 puntos de Brier), no ruido.
2. El Elo no incorpora información de mercado (lesiones, alineaciones,
   motivación); el cierre sí.
3. Sirve como **baseline** para comparar modelos nuevos: si un modelo no
   supera al Elo, no merece producción.
4. No se conecta.

## Decisión

- `PAPER-078`: probado, no aporta edge; se documenta y se cierra como
  **implementado como baseline**, no como estrategia.

## Enlaces

- `experiments/elo_baseline.py` · `reports/elo_baseline.json`
- `docs/papers/registry_102.json` (PAPER-078)
- `docs/papers/plan_88.md`
