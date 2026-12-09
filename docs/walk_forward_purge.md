# Walk-forward con fronteras estrictas, purga y embargo

**Ticket:** P0-WF-PURGE · DIAG-001 P0-4

## Problema

El camino principal de `train_clean` partía con `TimeSeriesSplit` (sklearn),
que corta **por índice**, no por fecha. Con partidos el mismo día, un corte
podía dejar parte del día en train y parte en validación:

- 36/45 folds con `train_end == val_start`.
- 256 filas cuyo día caía en más de un rango de validación (84 en LaLiga
  pooled).
- Sin purga ni embargo en el entrenamiento principal; `_apply_temporal_embargo`
  existía solo en el backtest y su default era 0 días.
- `reports/oof_preds_<liga>.parquet` no tenía `fold_id`, así que una fila OOF
  no se podía asignar sin ambigüedad a su fold.

La consecuencia no es cosmética: el calibrador y el modelo se evalúan sobre
una partición que no es estrictamente futura, y las métricas OOF pueden estar
infladas por información del mismo día.

## Regla

`build_date_walk_forward_folds` (en `edgebet/models/audit_and_redesign.py`)
sustituye al `TimeSeriesSplit` del camino principal:

1. Se ordenan las **fechas únicas** y se reparten en `n_splits + 1` bloques
   contiguos. El primero es solo train (sus filas no se validan nunca, igual
   que el primer bloque del `TimeSeriesSplit` original) y los demás son
   bloques de validación **disjuntos**, uno por fold. Un día completo cae
   siempre en un único bloque.
2. Para cada fold, `train = filas con date < val_start - embargo_days`.
   `val_start`/`val_end` son la primera y la última fecha del bloque.
3. `purge_days=1` (default) mantiene la desigualdad **estricta**: el mismo día
   de `val_start` queda fuera del train. `purge_days=0` reproduce el
   comportamiento legacy (permite el mismo día) y existe solo para
   tests/diagnóstico; en ese caso `boundary_ok` pasa a `False` **solo si
   además `embargo_days=0`** (con `embargo_days >= 1` el corte ya deja
   `train_end < val_start`) — es decir, solo falla si el corte permite
   `train_end == val_start` — y `validate_walk_forward_folds` lanza
   `AssertionError`.
4. `embargo_days=1` (default) es el hueco mínimo entre el último día de train
   y el primero de validación. **Por qué 1:** el horizonte de la etiqueta es
   el propio partido; su resultado se conoce al terminar ese mismo día, así
   que el día anterior a `val_start` todavía puede contener información
   contemporánea a la validación. El valor es configurable por parámetro
   (`train_clean(..., embargo_days=N)`), no por variable de entorno: un
   default silencioso distinto por liga volvería a hacer incomparables los
   `train_folds_*`.

Invariantes que se comprueban en cada entrenamiento:

- `boundary_ok = train_end < val_start` en todos los folds (estricto).
- `rows_in_multiple_val_folds = 0`: los bloques de validación son disjuntos.
- Cada fila fuera de los folds (primer bloque) tiene `fold_id = -1`.

`validate_walk_forward_folds` lanza `AssertionError` si un fold incumple la
frontera estricta; `train_clean` no arranca la CV si hay solape.

## Artefactos

`reports/train_folds_<liga>.json` añade, por fold: `fold_id`, `embargo_days`,
`purge_days`, `train_end`, `val_start` y `boundary_ok`. En el nivel superior,
`walk_forward` declara el método (`date_blocks`), el embargo/purga aplicados,
`boundary_ok_all` y `rows_in_multiple_val_folds`. Las métricas por fold
(`brier_oof`, devianzas) no cambian de definición.

`reports/oof_preds_<liga>.parquet` añade la columna `fold_id` (1..K; -1 si la
fila no pertenece a ningún fold de validación). Las columnas existentes se
mantienen intactas.

## Resultados (8 ligas)

<!-- RESULTS_TABLE -->
Tras reentrenar las 8 ligas (sin `--fast`) y el modelo combinado:

| Liga | Folds | `n_matches` | Filas OOF | Brier OOF nuevo | Brier activo | Δ vs activo | Gate |
|---|---:|---:|---:|---:|---:|---:|---|
| laliga (pooled) | 5 | 52.867 | 47.898 | 0,22205 | 0,22113 | +0,00092 | Guardado |
| laliga2 | 7 | 9.391 | 7.713 | 0,23907 | 0,23820 | +0,00087 | Guardado |
| bundesliga | 5 | 4.671 | 3.879 | 0,21927 | 0,21915 | +0,00012 | Guardado |
| bundesliga2 | 6 | 4.689 | 4.072 | 0,23865 | 0,23828 | +0,00037 | Guardado |
| premier | 5 | 5.800 | 4.725 | 0,20989 | 0,21021 | −0,00032 | Guardado |
| seriea | 5 | 5.810 | 4.680 | 0,20195 | 0,20204 | −0,00009 | Guardado |
| ligue1 | 5 | 5.467 | 4.477 | 0,21808 | 0,21847 | −0,00039 | Guardado |
| championship | 7 | 11.220 | 9.673 | 0,23656 | 0,23603 | +0,00053 | Guardado |

- 45/45 folds con `boundary_ok=true` y `train_end < val_start` estricto
  (antes: 36/45 con frontera igual).
- `rows_in_multiple_val_folds = 0` en las 8 ligas y 0 filas OOF dentro de más
  de un rango de validación (antes: 256 filas, 84 en LaLiga pooled).
- `fold_id` presente en los 8 `oof_preds_<liga>.parquet`; en estas corridas
  todas las filas exportadas son OOF (fold 1..K), porque el primer bloque de
  fechas no se valida y no se exporta.
- El modelo laliga-only (`edgebet_model_clean`) también se reentrenó y pasó el
  gate: Brier 0,21427 vs 0,21348 activo (Δ +0,00079). La corrida pooled se
  ejecutó al final y, por la convención existente (DIAG-001 marca laliga como
  pooled), sobrescribe `train_folds_laliga`/`oof_preds_laliga`. Eso **no**
  implica que producción use el modelo pooled para laliga: `scan_loaders.py`
  carga `edgebet_model_clean` para esa liga; el pooled es el fallback
  multi-liga.

## Impacto

<!-- IMPACT -->
**Impacto: mejora operativa (validación más honesta); Brier neutro.**

- Los 8 gates MODEL-001 guardaron el modelo (`blocked=false`). Ningún ΔBrier
  supera la tolerancia del gate (±0,005); el rango observado es
  [−0,00039, +0,00092]. No se declara mejora de Brier: no hay IC y el tamaño
  del efecto es ruido operativo.
- Lo que sí cambia es la validez de la medición: cada fold entrena solo con
  fechas estrictamente anteriores (`train_end < val_start`), con el mismo día
  purgado y 1 día de embargo, y cada fila OOF sabe a qué fold pertenece.
  Cualquier métrica calculada sobre `oof_preds_*` deja de heredar información
  del mismo día.
- El coste es un OOF marginalmente más pesimista en 5/8 ligas
  (+0,0001…+0,0009 Brier) y marginalmente más optimista en 3/8
  (−0,0001…−0,0004). Consistente con eliminar leakage de frontera sin cambiar
  features ni modelo.
- No se tocaron `scan.py`, `scan_loaders.py`, `feature_store.py`, dashboard ni
  datos crudos. Los modelos que no pasaron el gate (ninguno en esta corrida)
  se habrían conservado, no forzado.

## Reproducir

```bash
# una liga
uv run python tasks.py train --leagues laliga

# las 8 ligas (cada una con su modelo; el modelo combinado se reentrena aparte)
for lg in laliga laliga2 bundesliga bundesliga2 premier seriea ligue1 championship; do
  uv run python tasks.py train --leagues "$lg"
done

# tests herméticos de la partición
uv run pytest tests/test_p0_wf_purge.py -q --no-cov

# verificación de artefactos
uv run python - <<'PY'
import json
for lg in ("laliga", "laliga2", "bundesliga", "bundesliga2",
           "premier", "seriea", "ligue1", "championship"):
    d = json.load(open(f"reports/train_folds_{lg}.json"))
    print(lg, d["walk_forward"], sum(not f["boundary_ok"] for f in d["folds"]))
PY
```
