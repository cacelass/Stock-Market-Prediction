# Reentrenamiento con gate (`model-refresh`)

`make model-refresh` separa el reentrenamiento de `make scan`. La tarea
`edgebet.cli.model_refresh.task_model_refresh` decide liga a liga si hay motivo
para un challenger, comprueba precondiciones **fail-closed**, entrena con la
misma receta que producción (`task_train`) y valida el resultado con el gate
MODEL-001 que ya usa `save_clean_model` (`edgebet/models/model_compare.py`).

Por defecto es **dry-run**: el challenger se guarda en `models/candidates/` y
los modelos de producción **no se tocan**. Solo con `--yes` se promueve un
challenger que pase el gate.

```bash
make model-refresh            # dry-run — decide + entrena challengers
make model-refresh-promote    # promueve los challengers que pasen el gate

# equivalente directo
uv run python tasks.py model-refresh --leagues laliga,laliga2
uv run python tasks.py model-refresh --leagues laliga,laliga2 --yes
```

## Flujo

```
para cada liga de --leagues
  ├─ precondiciones fail-closed  ── si falla → action="blocked" (no entrena)
  ├─ disparadores (health + CLV) ── si no hay  → action="no_trigger"
  ├─ task_train(leagues=<liga>)  ── wrapper temporal de save_clean_model
  │    ├─ dry-run: reports de producción en sandbox (snapshot/restore)
  │    └─ --yes:   gate OK → promueve; gate bloquea → no sobrescribe
  └─ challenger → models/candidates/<liga>/<modelo>
reporte → reports/model_refresh.json
```

`task_train` no se reimplementa: aporta la receta completa (contrato de
features, `train_clean`, CV temporal, dispersion fallback y benchmark). El
wrapper solo intercepta el momento de guardar.

## Precondiciones (fail-closed)

Si no se puede verificar una precondición, se trata como fallo. No se entrena
«por si acaso»: un modelo entrenado sobre datos viejos o incompletos es peor
que no entrenar.

| # | Precondición | Se bloquea si |
|---|---|---|
| 1 | Features frescos | `data/processed/matches_<liga>_features.parquet` no existe o su mtime tiene más de **24 h**. Razón: `features de X.Xd (max 1d)`. |
| 2 | Sin lag de ingesta | `max(date)` del CSV FDCO de la temporada más reciente (`data/raw/<liga>_<temporada>_fdco.csv`) es mayor que `max(date)` del parquet. Razón: `lag de ingesta: raw X > features Y`. |
| 3 | Contrato de features | `feature_contract.ok is not True` según `collect_model_health`. Razón: `contrato de features no OK`. |
| 4 | Cachés FDCO completas | Alguna temporada ya cerrada tiene un CSV incompleto (`_fdco_cache_is_complete`): no llega al tramo final **o** no tiene el conteo esperado por liga/temporada. Ligue 1 espera 306 desde 2324 (380 antes); las temporadas cortas conocidas se validan con su número exacto. Razón: `cache FDCO incompleto: <temporada>`. |
| 5 | Temporada localizable | No hay ningún CSV FDCO de la liga. Razón: `sin CSV FDCO de temporada`. |

Las temporadas cerradas se comprueban una a una porque un cache congelado a
mitad de temporada produce features incompletos aunque el mtime sea reciente
(mismo diagnóstico que SCAN-006). El chequeo no se conforma con que el último
partido sea de mayo: un CSV con 305 de 306 partidos pasaba esa fecha y se coló
hasta que OPS-012 lo detectó a mano, así que ahora también se exige el conteo
esperado de la liga/temporada. `make scan` e `init.sh` ejecutan el mismo
chequeo como warning no bloqueante (ver `docs/data_validation.md`).

La precondición 2 (lag de ingesta) tiene su propio checker en `make scan` e
`init.sh`, también como warning no bloqueante: `tools/check_ingestion_lag.py`
(ver `docs/data_validation.md`).

## Disparadores (solo con precondiciones OK)

Se usan las `reasons` de `collect_model_health` —edad > 7 días, partidos nuevos
≥ `max(50, 5 % del train)`, drift crítico o warning reciente, contrato roto—
**excepto** `hash de datos distinto`, que no dispara por sí solo.

Además se calcula el CLV raw desde `reports/audit_bets_history/<liga>.csv`:
para cada fila válida (`odds`, `outcome` home/draw/away y
`closing_odds_h/d/a` positivos) se usa la definición canónica del proyecto
(`docs/clv_metric.md`):
`clv = log(odds / closing_odds_<outcome>)`. Dispara solo si:

- `n >= 30` filas válidas,
- `mean(clv) < 0`, y
- el IC95 % normal `mean ± 1.96·sd/√n` tiene el límite superior **también**
  negativo.

Es CLV raw (cierre bruto): no se deviga con Shin. El mensaje del trigger lo
marca como `log mean` para que no se confunda con el retorno simple.

Si el CSV no existe o no tiene las columnas, no se dispara: no se inventa una
señal sin historial. El umbral es el mismo `MIN_CLV_N = 30` de `model_health`.

### Por qué el hash solo no dispara

Regenerar el parquet cambia el SHA256 aunque no haya ni un partido nuevo. Ese
cambio no dice nada sobre si el modelo ha dejado de representar los datos, así
que usarlo como disparador haría reentrenar por ruido de empaquetado. Tampoco
es una precondición: cuando llegan datos nuevos y se reconstruyen features, el
hash del modelo es viejo por definición; bloquear por eso impediría el refresh
justo cuando toca. `model_health` lo sigue mostrando en `reasons` para
diagnóstico, pero `model-refresh` lo filtra: ni dispara ni bloquea.

## Dry-run vs `--yes`

| | Sin `--yes` (dry-run) | Con `--yes` |
|---|---|---|
| Precondiciones + disparadores | Sí | Sí |
| Entrena challenger (`task_train`) | Sí | Sí |
| Evalúa el gate MODEL-001 | Sí | Sí |
| Escribe `models/candidates/<liga>/` | Sí | Solo si el gate bloquea (para inspección) |
| Sobrescribe `models/<modelo>_*` | **No** | Solo si el gate no bloquea |
| Reports de producción (`zero_importance_*`, `rho_*`, `oof_preds_*`, ...) | **No** (se restauran) | Sí, no se restauran |
| `action` | `trained` | `promoted` o `gate_blocked` |

Un dry-run solo deja `reports/model_refresh.json` y `models/candidates/`;
cualquier otro report que escriba `train_clean`/el gate se restaura (incluidos
`oof_preds_*` e `integrity_*`). Es la forma barata de ver qué haría un refresh
antes de decidir.

### Qué escribe cada modo

Un dry-run solo deja artefactos nuevos en `models/candidates/<liga>/` y
`reports/model_refresh.json`. Pero `task_train` —vía `train_clean`,
`dixon_coles`, `build_model_benchmark` y el gate `evaluate_save_gate`— escribe
reports de producción aunque no se promueva nada:

- `zero_importance_<liga>.json` — features con importancia 0 acumuladas.
- `train_folds_<liga>.json` — evidencia fold a fold de la CV.
- `rho_<liga>.json` — rho global y por zona (Dixon-Coles).
- `oof_preds_<liga>.parquet` — predicciones OOF del challenger (las consumen
  `oos_summary`, calibración y backtests).
- `integrity_<liga>.json` — informe de integridad del frame de entrenamiento.
- `model_benchmark.json`, `model_compare.json` y `model_baselines.json`.

Como `zero_importance_*` condiciona el siguiente `make train`, el dry-run los
respalda antes de entrenar en
`reports/candidates/<liga>/_production_snapshot/` y los restaura después con
`shutil.copy2` (contenido y mtime). Los ficheros que cree el entrenamiento y
que no existieran antes se eliminan (por ejemplo un
`zero_importance_championship.json` nuevo, o un `oof_preds_*`/`integrity_*` de
otra liga). Así el siguiente `make train` lee exactamente lo mismo que antes del
dry-run. El snapshot es defensivo: si un fichero no se puede copiar o restaurar
se emite un `warning` y el refresh continúa.

Con `--yes` no hay snapshot ni restore: la promoción actualiza esos reports de
producción de forma explícita.

## Gate MODEL-001

El wrapper construye exactamente el mismo `new_metrics` que `save_clean_model`:

```
brier_cal, brier_raw, brier_oof (= brier_raw), logloss, rps, ece,
rho, n_features
```

y llama a `evaluate_save_gate` con el baseline congelado
(`reports/model_baselines.json`) y el meta del modelo activo. El gate es
multi-métrica (Brier, logloss, RPS y ECE; el ECE se registra pero no bloquea) y
bloquea si el candidato empeora cualquiera de las bloqueantes más allá de su
tolerancia. La decisión completa queda en `reports/model_compare.json`.

En `--yes` se evalúa el gate **antes** de llamar al guardado real: si bloquea,
el modelo activo no se sobrescribe y el challenger queda en
`models/candidates/`. Si pasa, se llama a `save_clean_model` con el nombre de
producción y `gate_against_baseline=True` (la puerta de siempre). La promoción
solo se da por buena si el `models/<modelo>_meta.json` cambió de mtime; un save
que no escribe (porque su gate interno bloqueó) se reporta como
`gate_blocked`, no como `promoted`, y el challenger se conserva en candidates.

## Reporte `reports/model_refresh.json`

```json
{
  "generated_at": "2026-11-19T12:39:39+00:00",
  "dry_run": true,
  "leagues": {
    "laliga": {
      "triggers": [],
      "preconditions": {"ok": false, "reasons": ["features de 3.0d (max 1d)", "cache FDCO incompleto: 2526"]},
      "action": "blocked",
      "candidate": null,
      "metrics": null,
      "gate": null,
      "error": null
    }
  },
  "summary": {"triggered": [], "blocked": ["laliga"], "promoted": [], "no_trigger": []}
}
```

`action` es uno de:

- `blocked` — falló una precondición; no se entrenó.
- `no_trigger` — precondiciones OK pero no hay motivo para refresh.
- `trained` — challenger entrenado en dry-run y guardado en candidates.
- `gate_blocked` — con `--yes`, el gate MODEL-001 no autorizó la promoción.
- `promoted` — con `--yes`, el challenger pasó el gate y sustituyó al activo.
- `error` — `task_train` lanzó una excepción/`SystemExit`; se captura, se
  registra el motivo y las demás ligas siguen procesándose.

`gate` contiene `blocked`, `reason` y `delta_vs_baseline` (Brier OOF frente al
baseline congelado). `metrics` son las métricas del challenger que vio el gate.

La tabla por consola muestra `liga`, `trigger`, `preconditions`, `action`,
`gate` y `candidate`.

## `models/candidates/`

Los challengers no pisan producción: se guardan con nombre
`candidates/<liga>/<modelo>` y el mismo formato que un modelo normal
(`_meta.json`, `_home.joblib`, ...). Se pueden cargar con las herramientas de
diagnóstico sin que `make scan` los vea. Un challenger bloqueado por el gate se
conserva para inspección; la siguiente ejecución lo sobrescribe.

### Retención (`model-candidates-clean`)

`models/candidates/` no se versiona (`.gitignore`). Cada run ocupa
`models/candidates/<liga>/`; para que no crezca sin control, MODEL-053
conserva por defecto los **3 runs más recientes por liga** y elimina el resto:

```bash
make model-candidates-clean       # dry-run: lista lo que borraría (keep=3)
make model-candidates-clean-yes   # aplica la retención

# equivalente directo
uv run python tasks.py model-candidates-clean --keep 3
uv run python tasks.py model-candidates-clean --keep 2 --yes
make model-candidates-clean CANDIDATES_KEEP=5
```

- **Dry-run por defecto:** sin `--yes` no borra nada; solo imprime
  `conserva N, a borrar M` y los nombres de run afectados.
- **Run:** si la liga tiene subdirectorios, cada subdirectorio es un run; si
  los ficheros están planos, se agrupa por prefijo de modelo (lo anterior a
  `_meta.json`, `_home.joblib`, `_away_sN.joblib`, etc.). En el layout plano
  actual hay un solo run por liga, así que el comando es un **no-op** hasta
  que se acumulen runs.
- **`--keep 0`:** borra todos los runs de candidatos de la liga.
- **Qué NO toca:** los modelos de producción (`models/*.joblib`,
  `models/*_meta.json`), los ficheros sueltos directamente en
  `models/candidates/` ni los candidatos de otras ligas. No carga joblibs ni
  usa red.

El reporte que imprime es `{liga: {kept: [...], removed: [...], dry_run}}`,
ordenado de run más reciente a más antiguo.

## Ejemplo real (2026-11-19)

Las features son del 16/11 (3 días) y las cachés FDCO 2025/26 de laliga,
laliga2, bundesliga y seriea están incompletas. `laliga2` además tiene lag de
ingesta (`raw 2026-11-16 > features 2026-11-09`). Resultado del dry-run:

```
liga           trigger                            preconditions                                  action
laliga         -                                  features de 3.0d (max 1d); cache FDCO incompleto: 2526  blocked
laliga2        -                                  features de 3.0d (max 1d); lag de ingesta: raw 2026-11-16 > features 2026-11-09; cache FDCO incompleto: 2526  blocked
bundesliga     -                                  features de 3.0d (max 1d); cache FDCO incompleto: 2526  blocked
seriea         -                                  features de 3.0d (max 1d); cache FDCO incompleto: 2526  blocked
championship   -                                  features de 3.0d (max 1d)                      blocked
```

Ninguna liga entrena: primero hay que regenerar datos/features (`make data` +
`make features`). Como las precondiciones fallan, los disparadores ni siquiera
se evalúan (por eso `triggers` queda vacío); es el orden fail-closed.

## Shadow mode (MODEL-052)

Un challenger puede convivir con el champion sin tocar producción: se entrena
con la misma receta (`task_train`) y se guarda **solo** en
`models/shadow/<liga>/`. Cada `make scan` reconstruye las features de los
partidos vistos y registra `p_shadow`, `p_champion` y la cuota en
`reports/shadow_predictions.jsonl`; no cambia señales, stakes ni
notificaciones.

```bash
make model-refresh-shadow         # challengers aislados en models/shadow/<liga>/
make model-shadow                 # entrena shadow (models/shadow/<liga>/)
make model-shadow-log             # registra p_shadow/p_champion del scan
make model-shadow-compare         # Brier/log-loss/RPS/ECE/CLV + bootstrap
make model-shadow-promote         # solo con config y --promote-shadow
make model-shadow-rollback        # restaura el champion respaldado
make model-shadow-disable         # kill switch (enabled=false)

# equivalente directo
uv run python tasks.py model-shadow --leagues laliga --fast
uv run python tasks.py model-refresh --leagues laliga --shadow
uv run python tasks.py model-shadow-log --leagues laliga
uv run python tasks.py model-shadow-compare --leagues laliga --min-n 30
uv run python tasks.py model-shadow-promote --leagues laliga --promote-shadow
uv run python tasks.py model-shadow-rollback --leagues laliga
```

`make model-refresh-shadow` (o `tasks.py model-refresh --leagues ... --shadow`)
entrena en `models/shadow/<liga>/` y **no** escribe ni `models/candidates/` ni
producción. Sin `--shadow`, el comportamiento de `model-refresh` es el de
siempre.

### Config y kill switch

`reports/shadow_config.json`:

```json
{"enabled": true, "auto_promote": false, "min_days": 30}
```

- `enabled=false` (kill switch) desactiva train, logging y promoción; los
  comandos devuelven `skipped: disabled` sin escribir.
- `auto_promote=false` (default) impide promover aunque se pase el flag.
- `min_days` es la antigüedad mínima **forward** del shadow: `now - min(logged_at)`
  de las predicciones registradas, no la mtime del artefacto.

### Universo forward, dedupe y corte temporal

- **Dedupe por kickoff**: el scan puede repetir el mismo partido en días
  distintos. `_match_key_from_entry` usa `(home, away, kickoff)` parseado de
  `fecha` (`DD/MM HH:MM`) con el año inferido desde `scanned_at`; el sufijo del
  `id` (fecha del scan) no identifica al partido. El JSONL guarda `date` =
  kickoff y `logged_at` UTC.
- **Solo forward**: `train_shadow` persiste `trained_at` por liga en
  `reports/shadow_train.json` (si un shadow antiguo no lo tiene, se usa la
  mtime de su `_meta.json` como fallback y se guarda). `log_shadow_predictions`
  descarta los partidos con `kickoff <= trained_at` como `skipped_backfill`:
  no son OOS y no entran al JSONL. Si no hay partidos forward, el JSONL queda
  vacío y `compare_shadow` devuelve `n=0`; es el resultado honesto.
- **Corte temporal en features**: `_build_feature_rows` procesa cada partido
  con `df_hist[date < kickoff]`, aplica `_trim_hist` **después** del corte,
  fecha la fila sintética en el kickoff y deriva la temporada del kickoff
  (mes ≥ 7 → `2627`; mes < 7 → `2526`). Ni las rolling features ni la forma de
  los equipos ven partidos posteriores al kickoff.

### Comparación

La comparación es **core vs core**, no pipeline completo vs core. Para cada
partido, `log_shadow_predictions` reconstruye una única fila de features y
evalúa con ella el modelo shadow y el de producción con la misma función
(`_predict_X` + `_dc_probs_calibrated`, sin stacking de mercado ni
`_apply_market_shrinkage`, que necesitan cuotas del scan y no están
disponibles al reconstruir el partido). En el JSONL:

- `p_shadow` — core del challenger.
- `p_champion` — core del modelo de producción (la comparación usa este).
- `p_champion_scan` — predicción completa que emitió el scan (`pred_*`),
  conservada solo como referencia; no entra en las métricas. Un JSONL antiguo
  sin este campo sigue funcionando.

`compare_shadow` une `shadow_predictions.jsonl` con `scan_log.json` por
`scan_id` (o por `home/away/date` si el id no coincide), exige resultados
liquidados (`score` o `result` H/D/A) y calcula sobre los mismos partidos:

- Brier, log-loss, RPS y ECE (classwise) de shadow y champion.
- CLV medio de las señales liquidadas y `clv_n`. El CLV es **informativo**:
  no es gate de promoción en este ticket (si `clv_n=0`, no bloquea).
- ΔBrier = shadow − champion y su IC95 por **block bootstrap semanal**
  (bloques de 7 días, 2.000 remuestreos, semilla 42), no i.i.d. Con menos de
  dos semanas el IC es `[null, null]` y se añade `weeks<2`: no se publica un
  intervalo degenerado.
- `n`, `weeks`, `forward_days`, `trained_at`, `promotion_eligible` y `reasons`.

`promotion_eligible` exige `n >= min_n` (30 por defecto), al menos 2 semanas,
ΔBrier < 0 con IC95 que excluya 0 y ΔECE <= 0.005. El resultado queda en
`reports/shadow_compare.json`.

### Promoción y rollback

`promote_shadow` solo actúa si `auto_promote=true` **y** se pasa
`--promote-shadow` (o `force=True`). Además exige `forward_days >= min_days`,
gate MODEL-001 sin bloqueo (`evaluate_save_gate` con las métricas del shadow)
y la elegibilidad estadística de `compare_shadow`. Antes de tocar producción
valida que el shadow tenga al menos `_meta.json`, `_home.joblib`,
`_away.joblib` y `_iso_*` (más `_stk_*`/`_conformal` si el meta los declara);
si falta algo, bloquea la liga sin tocar producción. Después copia todos los
artefactos del champion (`<modelo>_meta.json`, `_home.joblib`,
`_away*.joblib`, `_iso_*`, `_draw`, `_conformal`, etc.) a un backup **nuevo y
timestamped** `models/shadow/<liga>/champion_backup_YYYYmmddTHHMMSSZ/`. Los
backups anteriores no se borran: dos promociones seguidas producen dos
backups y el primero conserva el champion original.

La sustitución es segura ante fallos de copia: los artefactos nuevos se copian
primero a nombres temporales en `models/`; solo si **todas** las copias salen
bien se apartan los antiguos y se instalan los nuevos. Un fallo de copia deja
producción intacta y la promoción se reporta como bloqueada. Después copia los
del shadow a `models/<modelo>_*`. Deja `reports/shadow_promotions.jsonl` y una
entrada en `.vvault/03_OBSERVACIONES/sesion_2026-11-20_model052_shadow.md`.

`rollback_shadow` restaura **byte a byte** el backup **más antiguo** (el
champion original; los backups no se consumen ni se borran) a producción con
el mismo orden seguro de copia, escribe `reports/shadow_rollbacks.jsonl` y
deja `enabled=false` (kill switch) para que el shadow no siga registrando.

## Rollback

- **Dry-run:** no hay nada que revertir; producción no se toca.
- **`--yes`:** el gate bloquea degradaciones antes de sobrescribir. Si un
  modelo promovido resulta peor después, `model-shadow-rollback` restaura el
  champion que el shadow respaldó antes de promover; si el modelo se promovió
  sin shadow (o no hay backup), la vuelta atrás sigue siendo manual:
  reentrenar desde un commit/datos conocidos (`make train`) o restaurar una
  copia de `models/`. Los challengers en `models/candidates/` y el histórico
  de `reports/model_compare.json` dejan la traza de qué se probó y con qué
  métricas.

## Tests

`tests/test_model_refresh.py` cubre: no-disparo con modelo al día, hash solo,
precondiciones que bloquean, disparo por edad, gate que bloquea, promoción solo
con `--yes`, CLV con y sin muestra suficiente, esquema del reporte, error de
`task_train` que no rompe el resto, `make -n` de los dos targets, que el dry-run
no cambia los reports de producción —`zero_importance_*`, `rho_*`,
`train_folds_*`, `oof_preds_*`, `integrity_*`, `model_benchmark`,
`model_compare`, `model_baselines`— (sha256 y mtime antes/después), que borra
los `oof_preds_*`/`integrity_*` nuevos, que un fallo de snapshot solo avisa,
que `--yes` sí los actualiza y que el challenger en `models/candidates/` se
guarda tras el restore. Todo con `tmp_path` y dobles de
`task_train`/`save_clean_model`/`evaluate_save_gate`; ningún test entrena.

La retención de `models/candidates/` se cubre en
`tests/test_model_candidates_clean.py`: `keep` 0/3, varias ligas, dry-run frente
a `--yes`, producción intacta y cableado CLI/Makefile, siempre con `tmp_path`.

El shadow se cubre en `tests/test_model_shadow.py`: train aislado en
`models/shadow/` con hashes de producción intactos, kill switch (sin llamar a
`_run_challenger`), JSONL idempotente, dedupe por kickoff, filtro forward
(`trained_at`/`logged_at`), corte temporal de features y temporada derivada
del kickoff, Brier/log-loss/RPS/ECE con block bootstrap (`weeks<2` → IC nulo),
elegibilidad por `n`/IC/ECE, promoción que exige config + flag, rechazo si
falla el gate o falta un artefacto, backup timestamped, dos promociones con
rollback al original y fallos de copia que dejan producción intacta. Todo con
`tmp_path` y dobles de `task_train`/`save_clean_model`.


## Drift persistente + CLV negativo (DRIFT-001)

Además de los `reasons` de `model_health`, `model-refresh` aplica una regla de
política: si el último snapshot de drift está en **warning** con más de
`DRIFT_RETRAIN_DAYS` (14 por defecto) **y** el CLV es negativo con
`n >= MIN_CLV_N` (30), se añade un trigger de refresh:

```
drift warning 20d (>14d) + CLV negativo (mean -3.0%, n=40)
```

- Un drift warning **reciente** (≤14d) ya entra por `model_health`; uno viejo
  solo no basta (pediría reauditar).
- Sin `n >= 30` o con CLV no negativo, no dispara.
- El refresh sigue siendo **dry-run** por defecto: entrena en
  `models/candidates/` y solo `--yes` promueve con el gate MODEL-001.
- Constante: `edgebet/cli/model_refresh.py::DRIFT_RETRAIN_DAYS`.
- Tests: `tests/test_model_refresh.py::test_trigger_por_drift_persistente_y_clv_negativo`
  y `test_no_trigger_drift_clv_sin_regla`.
