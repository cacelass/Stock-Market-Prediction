# MODEL-056 — Selección de features y ΔBrier vs mercado

**Ticket:** `MODEL-056` · GEAS `e5e01fb5-0eb2-4cda-98fd-783d561cdd4c`
**Fecha:** 2026-11-22 · **Decisión:** **NO CONECTAR** (impacto medido: neutro)
**Evidencia:** `reports/model056_feature_selection.json`,
`experiments/model056_feature_selection.py`,
`tests/test_model056_feature_selection.py`.

## 1. Pregunta y regla predeclarada

¿Un subconjunto de las features `f_*` mejora el Brier y el log-loss OOS del
proxy LightGBM sin degradar la calibración?

Nota sobre el título: «ΔBrier vs mercado» es el nombre del ticket, pero este
experimento mide **Δ = candidato − full** sobre el proxy LGBM. El baseline del
mercado no se mide aquí; el criterio DIAG-001 P0-3 exige Brier OOS < mercado en
≥ 4/8 ligas, que este experimento no evalúa (no se inventa esa comparación).

La regla se fijó **antes** de mirar resultados: conectar solo si un candidato
mejora Brier **y** log-loss con IC95 superior < 0 en **≥ 6/8 ligas**, y su
ΔECE es ≤ 0,005 tanto en pooled como en todas las ligas. En caso contrario,
no se conecta nada y se documenta el resultado negativo.

## 2. Datos y método

- 8 ligas (`laliga`, `laliga2`, `bundesliga`, `bundesliga2`, `premier`,
  `seriea`, `ligue1`, `championship`), features `f_*` numéricas del parquet de
  producción y target FTR. Unión: **348 features** (320–334 por liga).
- Proxy: LightGBM por liga con la receta de `experiments/feature_pruning_exp.py`
  (250 árboles, lr 0,06, `num_leaves` 31, subsample/colsample 0,8, `n_jobs=4`,
  semilla 42). **No es el modelo de producción**: no reproduce stacking,
  calibración ni el contrato de features.
- Walk-forward expanding: 3 folds por liga (train < 50 %, test 50–60 %;
  train < 60 %, test 60–70 %; train < 70 %, test 70–80 %). Mismo split para el
  modelo completo y cada candidato. **15.860 filas OOS**.
- Métricas: Brier 1X2 dividido entre 3, log-loss y ECE top-label de 10 bins.
  Δ = candidato − full con block bootstrap semanal pareado (1.000 réplicas,
  seed 42; pooled con bloques `liga|semana ISO`).

## 3. Análisis

### 3.1 Importancia media

Media de `feature_importances` de los `models/*_meta.json` (top 50 por liga;
0 si la feature no aparece). LaLiga usa `edgebet_model_clean_meta.json`.

| Feature | Importancia media | Ligas en el meta |
|---|---:|---:|
| `f_prob_mkt_home` | 0,1724 | 8 |
| `f_prob_mkt_away` | 0,1524 | 8 |
| `f_prob_mkt_draw` | 0,0887 | 8 |
| `f_oa_defense_delta` | 0,0174 | 7 |
| `f_strength_score` | 0,0174 | 7 |
| `f_elo_diff` | 0,0127 | 7 |
| `f_games_7d_away` | 0,0125 | 6 |
| `f_overround_open` | 0,0120 | 4 |
| `f_odds_vol_away` | 0,0114 | 7 |
| `f_odds_vol_home` | 0,0114 | 7 |

Las tres probabilidades de mercado concentran ~41 % de la importancia media;
el resto de features aporta en el rango 0,001–0,017. Solo **130/348** features
tienen importancia media > 0.

### 3.2 Correlación con el residuo OOF

Se alinean las OOF de producción con el partido por fecha + `mkt_close_h` y se
calcula `residual = 1 − p_true` con la probabilidad calibrada. Solo entran
ligas con cobertura ≥ 50 %: **7/8**. LaLiga queda fuera porque
`oof_preds_laliga.parquet` es pooled (83,4 % de filas de otras ligas; ver
`docs/diag_001_plan.md`, punto 4 de "Qué NO hacer").

| Feature | \|Pearson\| medio | Ligas |
|---|---:|---:|
| `f_close_draw_shin` | 0,398 | 7 |
| `f_pinnacle_close_draw` | 0,398 | 7 |
| `f_prob_mkt_draw` | 0,388 | 7 |
| `f_draw_calibration_zone` | 0,292 | 7 |
| `f_draw_bias_continuous` | 0,287 | 7 |
| `f_pinnacle_close_home` | 0,266 | 7 |
| `f_prob_mkt_home` | 0,255 | 7 |
| `f_ou25_implied` | 0,240 | 7 |

La señal de empate del mercado es la que más correlaciona con el error: cuando
el modelo falla, suele ser en partidos donde el empate era probable. Es un
diagnóstico, **no causal**: eliminar esas features no garantiza mejorar.

### 3.3 Redundancia

**32 pares** con |Pearson| > 0,98 en ≥ 6/8 ligas. Los 20 primeros son
duplicados exactos o alias (|r| = 1,000 en 8/8 ligas), por ejemplo:

| Feature A | Feature B | Ligas | max \|r\| |
|---|---|---:|---:|
| `f_away_pts_away` | `f_points_last5_away` | 8 | 1,0000 |
| `f_close_draw_shin` | `f_pinnacle_close_draw` | 8 | 1,0000 |
| `f_elo_away` | `f_elo_away_norm` | 8 | 1,0000 |
| `f_elo_diff` | `f_elo_edge` | 8 | 1,0000 |
| `f_elo_home` | `f_elo_home_norm` | 8 | 1,0000 |
| `f_games_21d_away` | `f_games_7d_away` | 8 | 1,0000 |
| `f_h2h_avg_goals` | `f_h2h_goals_avg` | 8 | 1,0000 |
| `f_season_progress` | `f_season_stage` | 8 | 1,0000 |

## 4. Candidatos

| Candidato | Regla | Features | Fuera |
|---|---|---:|---:|
| `full` | todas | 348 | 0 |
| `drop_zero` | importancia 0 en ≥ 6/8 ligas | 273 | 75 |
| `top_importance` | top 60 por importancia media | 60 | 288 |
| `drop_redundant` | de cada par \|r\|>0,98 (≥6/8), conserva la de mayor importancia | 321 | 27 |
| `drop_residual_high` | fuera el 5 % con mayor \|corr\| media con el residuo | 331 | 17 |

`drop_redundant` resuelve los 32 pares; las cadenas (Elo, xG rolling, H2H)
hacen que se retiren 27 features, no 20.

## 5. Resultados OOS

### 5.1 Baseline (modelo completo, proxy)

| Liga | n OOS | Brier/3 | Log-loss | ECE |
|---|---:|---:|---:|---:|
| laliga | 1.746 | 0,2153 | 1,1194 | 0,1553 |
| laliga2 | 2.817 | 0,2266 | 1,1375 | 0,1328 |
| bundesliga | 1.401 | 0,2149 | 1,1392 | 0,1675 |
| bundesliga2 | 1.407 | 0,2398 | 1,2262 | 0,1805 |
| premier | 1.740 | 0,2145 | 1,1369 | 0,1722 |
| seriea | 1.743 | 0,2117 | 1,1013 | 0,1548 |
| ligue1 | 1.640 | 0,2228 | 1,1566 | 0,1734 |
| championship | 3.366 | 0,2193 | 1,0986 | 0,0898 |

La ECE del proxy es alta (0,09–0,18): el LGBM sin calibración es
sobreconfiado. Por eso la tolerancia de la decisión es **relativa** al full,
no un umbral absoluto.

### 5.2 ΔBrier por liga (candidato − full; negativo = mejora)

| Liga | `drop_zero` | `top_importance` | `drop_redundant` | `drop_residual_high` |
|---|---:|---:|---:|---:|
| laliga | −0,00126 | +0,00184 | −0,00039 | −0,00016 |
| laliga2 | +0,00013 | +0,00276 | +0,00027 | +0,00130 |
| bundesliga | +0,00128 | +0,00305 | +0,00075 | +0,00345 |
| bundesliga2 | +0,00337 | −0,00117 | +0,00061 | +0,00078 |
| premier | −0,00341 | −0,00420 | −0,00304 | −0,00182 |
| seriea | +0,00263 | +0,00542 | −0,00009 | −0,00055 |
| ligue1 | −0,00088 | −0,00415 | −0,00154 | +0,00062 |
| championship | +0,00067 | +0,00123 | +0,00164 | +0,00111 |

### 5.3 Pooled (bloques liga\|semana)

| Candidato | ΔBrier [IC95] | Δlog-loss [IC95] | ΔECE |
|---|---:|---:|---:|
| `drop_zero` | +0,00026 [−0,00070, +0,00132] | +0,00002 [−0,00487, +0,00530] | +0,00124 |
| `top_importance` | +0,00083 [−0,00083, +0,00250] | +0,00015 [−0,00814, +0,00859] | −0,00624 |
| `drop_redundant` | **−0,00003** [−0,00097, +0,00087] | **−0,00309** [−0,00788, +0,00158] | −0,00022 |
| `drop_residual_high` | +0,00063 [−0,00039, +0,00165] | +0,00001 [−0,00537, +0,00532] | +0,00419 |

El único candidato con signo favorable en ambas métricas pooled es
`drop_redundant`, pero el efecto es indistinguible de cero (el IC95 cruza 0) y
su mejora por liga se concentra en Premier: ΔBrier −0,00304, IC95
[−0,00575, −0,00047]; Δlog-loss −0,02688, IC95 [−0,04189, −0,01245]. En el
resto, 0 ligas adicionales cumplen ambos IC < 0.

## 6. Decisión

**NO CONECTAR.** Ningún candidato cumple la regla:

| Candidato | Ligas con Brier y log-loss IC95 < 0 | Peor ΔECE | ¿Cumple? |
|---|---:|---:|---|
| `drop_zero` | 1/8 (premier) | +0,01684 | No |
| `top_importance` | 0/8 | +0,00574 | No |
| `drop_redundant` | 1/8 (premier) | +0,01175 | No |
| `drop_residual_high` | 0/8 | +0,01799 | No |

Además del escaso número de ligas, todos los candidatos superan la tolerancia
de calibración en al menos una liga. `drop_redundant` es el más cercano a
neutro (Brier pooled ≈ 0, log-loss pooled algo mejor) pero no aporta evidencia
suficiente y su mejora no es consistente entre ligas.

**Impacto: neutro.** No se conecta nada, no se toca `edgebet/`, `models/` ni
`data/processed`, y el pipeline de producción sigue igual. El resultado
negativo evita repetir la selección por importancia/residuo/redundancia con
este proxy.

## 7. Limitaciones

- El proxy LGBM no reproduce el modelo de producción (stacking, calibración,
  contrato de features); sus métricas absolutas no son comparables a las del
  OOF de producción.
- Cortes por fracción de filas (50/60/70 %), no folds por fecha con purga y
  embargo del pipeline. Puede haber fuga de un día en la frontera.
- La importancia sale de otros entrenamientos y solo cubre el top 50 por liga:
  una feature útil fuera del top queda con importancia 0.
- La correlación con el residuo es diagnóstica y no causal; el filtro
  `drop_residual_high` puede eliminar señal legítima de partidos difíciles.
- LaLiga no entra en el diagnóstico de residuos (OOF pooled).
- Block bootstrap semanal de 1.000 réplicas; no modela dependencia entre ligas
  más allá del bloque `liga|semana`.
- La ECE es diagnóstico (10 bins), no scoring rule; la decisión se apoya en
  Brier y log-loss.
- Si un candidato hubiera ganado, habría requerido reentrenar y validar en el
  pipeline real antes de conectar; aquí no se conecta nada.
- **Selección full-sample (fuga documentada, Opción A).** Los conjuntos de
  features se construyen con estadísticas del periodo completo: importancias de
  las metas de producción, `zero_importance_*`, correlaciones de redundancia
  sobre todas las filas y residuos OOF completos. El walk-forward solo aísla el
  ajuste del modelo; la **selección de features no es train-only ni OOS**. El
  resultado negativo es conservador: si la selección in-sample sigue perdiendo,
  la versión train-only perdería igual o más. Trabajo futuro (no implementado
  ahora): repetir el experimento con candidatos train-only por fold.
- El Δ reportado es candidato − full sobre el proxy LGBM; no se mide contra el
  mercado. El criterio DIAG-001 P0-3 exige Brier OOS < mercado en ≥ 4/8 ligas,
  que este experimento no evalúa.

## 8. Reproducción

```bash
uv run python experiments/model056_feature_selection.py
uv run pytest tests/test_model056_feature_selection.py -q --no-cov
```

Salida: `reports/model056_feature_selection.json`. 22 tests herméticos cubren
candidatos, splits sin fuga, NaN/constantes, métricas, bootstrap, la regla de
decisión y la ausencia de fuga de entrenamiento con todo el dataset.
