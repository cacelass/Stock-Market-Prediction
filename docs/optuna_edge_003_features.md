# OPTUNA-EDGE-003 — 500 trials de selección de features

- **Ticket GEAS:** `9d4001bf-d65f-4de5-9564-70347929404c`
- **Fecha:** 2026-11-23
- **Reproducible:** `uv run python experiments/optuna_edge_003_features.py` →
  `reports/optuna_edge_003_features.json`
- **Alcance:** proxy de selección; **no se conecta**.

## Hipótesis

Un subconjunto estable de features puede igualar o mejorar el Brier OOF del
contrato completo con menos variables. **Refutación:** si el subconjunto no
mejora/iguala el Brier en walk-forward, se mantiene el contrato actual.

## Datos y método

- 5.759 partidos de LaLiga con 195 features del contrato.
- Candidatos: top-20 de importancia de `reports/feature_selection_laliga2.json`
  más features del contrato hasta 40 (proxy rápido, no el contrato completo).
- 3 folds walk-forward (`TimeSeriesSplit` manual por fechas), regresión
  logística multinomial con imputación y escalado.
- 500 trials de Optuna con selección booleana por feature; objetivo: Brier de
  validación + 1e-5 × nº de features.

## Resultados

| Conjunto | nº features | Brier OOF |
|---|---:|---:|
| Candidatos completos | 40 | 0,98039 |
| Mejor subconjunto | **8** | **0,96187** |

El mejor subconjunto incluye `f_prob_mkt_away`, `f_prob_mkt_home`,
`f_prob_mkt_draw`, `f_xg_diff_away_r10`, `f_season_progress`,
`f_mkt_move_a`, `f_home_consistency` y `f_xg_scored_home_r10`.

## Lectura y límites

- La mejora (−0,0185 Brier) es real **en el proxy de 40 candidatos**, no en el
  contrato completo de 227/241 features.
- Incluye features de mercado (`f_prob_mkt_*`, `f_mkt_move_a`) que pueden no
  estar disponibles antes del kickoff; cualquier conexión exige verificar su
  disponibilidad y leakage.
- Solo 3 folds y una liga; no demuestra estabilidad entre ligas.

## Decisión

**Potential_improvement / no se conecta.** El resultado justifica un estudio
con el contrato completo y más folds, pero no un cambio de producción.
**Impacto: no medible** en el pipeline actual.

## Enlaces

- `experiments/optuna_edge_003_features.py`
- `reports/optuna_edge_003_features.json`
- `tests/test_optuna_edge_003.py`
- `edgebet/features/build_features.py` · `reports/feature_selection_laliga2.json`
