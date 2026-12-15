# Auditoría del árbol sucio preexistente (dirty tree audit)

- **Fecha:** 2026-12-15, 23:31–23:42 CET · **Rama:** `desarrollo` · **HEAD:** `31dd8a4 fix(models): use temporal CV and validation block in train_calibrated_rf`
- **Ámbito:** cambios sin commitear anteriores a esta sesión, acotados a `inversion/` (33 ficheros).
  Excluidos según encargo: `docs/knowledge/papers/` (gitignored) y este informe.
  Nada staged al inicio (`git diff --cached --stat` vacío); sin untracked en el ámbito al inicio.
- **Método:** solo lectura (`git status/diff/show`, `grep`, imports con `PYTHONDONTWRITEBYTECODE=1`, pytest dirigido).
  No se ha editado, commiteado, revertido ni stasheado nada.
- **Datación:** los 33 ficheros tienen mtime del **2026-12-10 12:34–14:04** (p. ej. `hierarchical.py` 12:39,
  `market_calibrate.py` 12:54, `xg_structural.py` 13:30, `team_names.py` 14:04): una pasada única de esa tarde.

## Inventario (foto inicial = foto final en el ámbito acotado)

`git diff --stat` del ámbito, idéntico al empezar y al terminar la auditoría:

```text
 inversion/calibration/hierarchical.py                  | 18 +++++++++---------
 inversion/calibration/market_calibrate.py              | 12 ++++++------
 inversion/ensemble/calibration.py                      | 11 +++++++----
 inversion/ensemble/ensemble_calibrated.py              | 11 +++++++----
 inversion/ensemble/staking.py                          |  9 ++++++---
 inversion/features/*.py (19 ficheros)                  |  2 ++  (cada uno)
 inversion/multi_market/*.py (6 ficheros)               |  4 ++++ (cada uno)
 .../team_intelligence/collectors/injury_collector.py   |  4 ++--
 .../team_intelligence/features/team_news_features.py   |  2 ++
 inversion/utils/team_names.py                          |  3 +++
 33 files changed, 104 insertions(+), 28 deletions(-)
```

| Área | Ficheros | Líneas | Naturaleza del diff | Clase | Recomendación |
|---|---|---|---|---|---|
| `inversion/features/*` | 19 | +38/−0 | Solo cabecera `# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.` + línea en blanco. Cero lógica. | (a) cosmético | **Commit as-is** |
| `inversion/multi_market/*` | 6 | +24/−0 | Solo cabecera DEPRECATED, **duplicada** (la misma pareja de líneas 2 veces en los 6 ficheros). Cero lógica. | (a) cosmético, descuidado | **Commit as-is** (dedupe previo recomendado) |
| `inversion/ensemble/*` | 3 | +20/−11 (numstat 7/4, 7/4, 6/3) | Cabecera DEPRECATED + renames **solo dentro de `main()`** demo: parquet `matches_laliga_features`→`metrics_sector_features`, columna `result`→`signal`, listas de exclusión. Ninguna función de librería tocada. | (a) cosmético + demo muerta | **Commit as-is** (bajo riesgo) |
| `inversion/team_intelligence/*` + `inversion/utils/team_names.py` | 3 | +7/−2 | Cabeceras DEPRECATED (`team_news_features`, `team_names`) y cambio de redacción «edgebet»→«a sports betting project» (`injury_collector.py`). | (a) cosmético | **Commit as-is** |
| `inversion/calibration/market_calibrate.py` | 1 | 12 líneas | **Rename de API pública**: `calibrate_team_goals`→`calibrate_asset_returns`, clave de mercado `"team_goals"`→`"returns"`. Docstring de la función **sin actualizar** (sigue diciendo «goles de un equipo»). | (b) trabajo a medias | **Needs owner review** |
| `inversion/calibration/hierarchical.py` | 1 | 18 líneas | Rename `compare_goal_models`→`compare_models` en docstrings e imports perezosos; columnas `goals_home/away`→`return_score/conceded` para `outcome_index`. **Ninguno de los dos módulos existe** y `season_folds`/`outcome_index` no están definidos en ninguna parte del repo. | (b) trabajo a medias / roto (previo) | **Discard candidate** |

**Conteo de recomendaciones (6 áreas, 33 ficheros):**
commit as-is 4 áreas / 31 ficheros · needs owner review 1 área / 1 fichero ·
needs tests first 0 · discard candidate 1 área / 1 fichero.
Nada clasifica como (c) «trabajo completo listo para commitear» más allá de los banners,
y **ningún cambio del diff sucio introduce por sí mismo una rotura nueva** (ver §Tests);
los dos ficheros rotos ya lo estaban en HEAD.

## Evidencia por área

### features/* (19), team_intelligence, team_names — (a) cosmético

Diff idéntico en los 19: `+2` líneas al inicio de cada fichero. La cabecera no toca `__doc__`
ni lógica. El puntero citado existe: `inversion/features/market_features.py` está presente.
`injury_collector.py`: 2 líneas de redacción (nota: su docstring ya era DEPRECATED en HEAD).

### multi_market/ (6) — (a) cosmético, banner duplicado

Cada fichero lleva la pareja DEPRECATED **repetida dos veces** (de ahí `4 ++++`):

```python
# DEPRECATED: Sports-specific market logic (goals, settlement, etc.)
# Adapted from edgebet. For stock market data, use inversion.risk/ and inversion.features/ instead.
# DEPRECATED: Sports-specific market logic (goals, settlement, etc.)
# Adapted from edgebet. For stock market data, use inversion.risk/ and inversion.features/ instead.
```

La misma duplicación ya existe commiteada en HEAD en `inversion/multi_market/settlement_engine.py`
(verificado con `git show HEAD:... | head`), así que el script de banners ya se aplicó dos veces
una vez antes. Inofensivo, pero delata pasada automática sin revisión. Dedupe = borrado de 2 líneas × 6.

### ensemble/* (3) — (a) cosmético en `main()` demo

Los únicos cambios funcionales están en el bloque `if __name__ == "__main__"` / `main()` de
`calibration.py`, `ensemble_calibrated.py` y `staking.py`. Ni el parquet viejo ni el nuevo existen
(`ls data/processed/metrics_sector_features.parquet` y `matches_laliga_features.parquet` → no existen),
y el mapeo `{"H","D","A"}` sobre la nueva columna `signal` seguiría siendo código muerto.
Ningún test ni módulo del repo importa estos tres (ver §Tests). Riesgo real: ~cero.

### calibration/market_calibrate.py — (b) rename a medias, needs owner review

- `grep -rn calibrate_team_goals` en todo el repo: solo la definición (ya renombrada). **Cero callers internos.**
- `MarketCalibrator.fit/predict/brier_before_after` usan `market` como clave libre de dict
  (`inversion/calibration/market_calibrate.py:57-138`), sin validación contra un registro: `"returns"` funciona.
- Probe funcional real: `calibrate_asset_returns(p, y, method="platt")` sobre 200 muestras →
  `{'brier_before': 0.1536, 'brier_after': 0.205, 'improvement': -0.0514}` con forma `(200,)`. OK.
- Pero es un **rename de API pública sin alias** y con la docstring de la función sin tocar
  («Calibra goles de un equipo»). Si existe cualquier caller externo (notebooks, scripts no commiteados),
  rompe. Decisión del owner: commitear tal cual, añadir alias, o descartar.

### calibration/hierarchical.py — (b)/(d) roto antes y después, discard candidate

- El módulo **ya no importa en HEAD** por su import top-level (línea 44 en HEAD, intacta en el diff):
  `from inversion.models.benchmark_metrics import (classwise_ece_1x2, logloss_1x2)` —
  `inversion/models/benchmark_metrics.py` no existe.
- Además, los imports perezosos dentro de `nested_walk_forward()` (línea 288) y
  `evaluate_calibration()` (línea 468) apuntan ahora a `inversion.calibration.compare_models`,
  que **tampoco existe**; el nombre anterior (`compare_goal_models`) tampoco existía.
  `season_folds` y `outcome_index` no están definidos en ningún `.py` del repo.
- Sin callers ni tests en el repo. El diff sucio renombra hacia otro módulo inexistente:
  no rompe nada que funcionara y no arregla nada. Commitearlo perpetúa la ilusión de avance.
  Recomendación: **descartar**, o que el owner decida explícitamente «arreglar o borrar el módulo»
  como feature propia.

## Tests e imports (spot-check, resultados literales)

**Barrido de imports de los 33 módulos sucios** (`.venv/bin/python`, `PYTHONDONTWRITEBYTECODE=1`):
**30 OK, 3 FAIL** — y los 3 FAIL son **preexistentes en HEAD**, no causados por el diff
(las líneas culpables están en HEAD vía `git show HEAD:<fichero>` y fuera de los hunks del diff):

| Fallo | Causa | ¿Preexistente? |
|---|---|---|
| `inversion.calibration.hierarchical` | `ModuleNotFoundError: No module named 'inversion.models.benchmark_metrics'` (HEAD línea 44) | Sí |
| `inversion.features.xg_structural` | `No module named 'inversion.betting'` (`from inversion.betting.asian_handicap import ...`, HEAD líneas 41–45) | Sí |
| `inversion.features.availability_features` | `No module named 'inversion.data.scrape_availability_fpl'` (HEAD línea 23) | Sí |

El resto importa limpio, incluidos `inversion.multi_market` (paquete) y los 3 de `inversion.ensemble`.

**Pytest dirigido:**

- `tests/test_calibration_by_regime.py` → **`6 passed in 1.16s`** (exit 0). Ojo: este fichero ejercita
  `regime_calibration.py`, **no** los módulos sucios de calibration; sirve de sanity del área, no de cobertura.
- `tests/test_ensemble.py tests/test_calibration_by_regime.py` (48 tests colectados): la corrida
  **no terminó en 600 s** bajo contención de CPU con la corrida paralela del líder (ver Riesgos);
  la salida capturada mostraba 21 tests pasados en `test_ensemble.py` y **ningún fallo** antes de que
  detuviera mi propia corrida a los ~11 min para liberar CPU. Resultado: **inconcluso, no cuenta ni como pass ni como fail**.
  Además, `test_ensemble.py` no importa ninguno de los módulos sucios (`grep` sin coincidencias:
  importa `weighted_ensemble`/`stacking_learner`/`diverse_ensemble`), así que su resultado no cubre el diff.
- **Ningún test existente cubre los ficheros sucios** (ni calibration sucia, ni ensemble sucio, ni multi_market).
  Por eso «needs tests first» no aplica como bloqueo: no hay regresión detectable porque no hay red;
  los probes directos (imports ×33 + `calibrate_asset_returns` funcional) son la evidencia disponible.

## Riesgos y sorpresas

1. **🔴 El árbol NO está estable: otra sesión está trabajando en él ahora mismo.**
   Durante la auditoría (23:31–23:42): aparecieron y desaparecieron 7 CSVs de `data/interim/`
   (30 240 líneas tocadas en `git diff --stat`), 3 CSVs de noticias en `data/raw/`, un test nuevo
   (`tests/test_interim_schema_freeze.py`), y al cierre quedaban modificados sin commitear
   `inversion/models/predict_ensemble.py` y `tests/test_adapt_papers_pass3.py` más el untracked
   `tests/test_predict_ensemble_shrinkage.py`. Había además un `pytest` del líder corriendo en paralelo
   (incluye `test_ensemble.py`). El ámbito acotado de 33 ficheros sí se mantuvo estable
   (mismo `104 insertions(+), 28 deletions(-)` al inicio y al final), pero **cualquier commit debe
   re-inventariar el árbol justo antes** para no arrastrar WIP ajeno ni perder el propio;
   riesgo de colisión de commits entre sesiones.
2. Banner DEPRECATED duplicado ×2 en `multi_market/` (y ya commiteado así en `settlement_engine.py`):
   pasada automática sin revisión; si se commitea tal cual, se consolida el descuido.
3. `hierarchical.py` está doblemente muerto (import top-level + import perezoso a módulos inexistentes):
   quien commitee el rename creyendo que «ya apunta al módulo nuevo» se equivoca — no hay módulo nuevo.
4. `market_calibrate.py`: rename de API sin alias; callers externos desconocidos romperían en silencio.
5. `ensemble/*`: los `main()` siguen muertos (parquet inexistente en ambas versiones del nombre);
   el diff moderniza la apariencia, no la ejecutabilidad.
6. 3 módulos sucios no importan ya en HEAD: añadirles la cabecera DEPRECATED no los empeora,
   pero commitear encima sin anotarlo entierra el problema preexistente.

## Sin verificar

- Callers **externos** al repo de `calibrate_team_goals` (notebooks no commiteados, otros proyectos):
  no comprobable desde aquí; el grep interno da cero.
- Si `compare_models` es un módulo planeado (diseño futuro) o un nombre inventado por la pasada
  de renames del 2026-12-10: no consta en el repo.
- Identidad y plan de la sesión concurrente observada por `ps`/mtimes: inferida, no confirmada.
- Suite completa: no ejecutada (gate del líder en curso en paralelo, según el encargo).
