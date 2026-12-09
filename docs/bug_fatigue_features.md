# Bug: `add_fatigue_features` asume `datetime64[ns]` pero el parquet es `datetime64[us]`

**Fecha de detección:** 2026-11-25 (durante PH300-123).
**Estado:** corregido y **conectado** (fix aplicado en `add_fatigue_features`, parquet regenerado).

## Causa

`edgebet/features/feature_impl_rolling.py:433`:
```python
dates_ns = df["date"].values.astype(np.int64)  # asume nanosegundos
```
pandas moderno devuelve `datetime64[us]`, así que `dates_ns` queda en
microsegundos. `window_ns = FATIGUE_DAYS * 86_400 * 10**9` está en
nanosegundos, por lo que el `cutoff` es ~1000× demasiado pequeño y cuenta todo
el historial. La división `(d - prev[-1]) / 86_400 / 10**9` da días en
unidades de 1e-3.

## Features afectadas
- `f_games_21d_*`, `f_games_7d_*` (en el contrato, usadas por el modelo).
- `f_fatigue_*`, `f_load_30d_*`, `f_short_turnaround_*` (calculadas pero no en
  el contrato).
- `f_rest_days_*` **no** se ve afectada (sobrescrita después por
  `_add_rest_features`).

## Valores degenerados (premier, 5.800 partidos)
| Feature | Degenerado | Correcto |
|---|---:|---:|
| `f_games_7d_home` (media) | 212,24 | 0,73 |
| `f_load_30d_home` (media) | 0,97 (saturado) | 0,19 |
| `f_short_turnaround_home` (media) | 0,997 | 0,12 |

## Experimento de impacto (walk-forward)
Para cada liga, split temporal por temporada (train = temporadas anteriores,
test = temporada actual), rolling. HistGradientBoosting, target home win,
features del contrato. Brier/log-loss OOS pooled (49.125 partidos de test):
- Original (degenerado): Brier pooled **0,249242**
- Corregido: Brier pooled **0,248638** (−0,000603; mejora en 6/8 ligas); log-loss pooled
  **−0,002125** (mejora en 6/8 ligas).

Resultados por liga (delta Brier pooled):
- laliga −0,000130; laliga2 −0,000128; premier −0,000445; seriea −0,000454;
  bundesliga −0,003513; bundesliga2 +0,002504; ligue1 +0,000101;
  championship −0,001805.

El fix es consistente (6/8 ligas mejoran) y el efecto en log-loss supera 0,001
pooled. Se conecta: código corregido, parquet regenerado para las 8 ligas.

## Decisión
**Se conecta.** El código se corrige en `add_fatigue_features` y los parquet
se regeneran con el comportamiento corregido. El bug queda resuelto.

## Fix propuesto (cuando se autorice)
1. Una línea en `add_fatigue_features`:
   ```python
   dates_ns = pd.to_datetime(df["date"]).astype("datetime64[ns]").values.astype(np.int64)
   ```
2. Añadir `f_season_progress` explícito (jornada/total) para que el modelo no
   dependa del proxy degenerado.
3. Regenerar features y reentrenar con walk-forward + block bootstrap.
4. Si el Brier mejora y es relevante, conectar; si no, revertir.

## Enlaces
- `edgebet/features/feature_impl_rolling.py:433` (bug)
- `edgebet/features/contextual_factors.py:316` (`_add_rest_features`, correcto)
- `tests/test_feature_modules.py` (tests de fatiga, sin aserción de conteo)
- `docs/papers/paperhunt_ph300_123_congested_fixtures_decision.md`
