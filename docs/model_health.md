# Salud del modelo (`model_health`)

`edgebet/cli/model_health.py` añade a `make scan` un bloque de diagnóstico
**solo lectura** que responde: *¿el modelo que emite señales sigue
representando los datos de hoy?* Se ejecuta al principio de `task_scan`,
imprime una tabla por liga, escribe `reports/model_health.json` y **no**
bloquea señales ni cambia el exit code.

El diagnóstico separa dos cosas que no son lo mismo:

- **`reasons`** — motivos para **reentrenar** ahora.
- **`alerts`** — avisos que piden **otra acción** (reauditar, vigilar), no un
  reentrenamiento. Un drift viejo o un CLV negativo no se arreglan
  reentrenando los mismos datos.

## Garantías read-only

- Solo lee ficheros locales: metadatos del modelo, `reports/dataset_manifest.json`,
  el parquet procesado, `reports/drift_history_<liga>.json` y
  `reports/edge_config.json`.
- **No** carga joblibs (`load_clean_model`), **no** entrena (`train_clean`) y
  **no** guarda modelos (`save_clean_model`). Los tests lo verifican
  parcheando esas funciones para fallar.
- **No** hace llamadas de red (los tests parchean `socket.socket`).
- **No** modifica señales, stakes, veredictos de liga ni el exit code del scan.
  Si `model_health` falla, `task_scan` registra un warning y continúa.
- Coste medido: ~40 ms para una liga (lectura de 3 columnas del parquet + las
  features del contrato).

## Columnas de la tabla

| Columna | Cómo se calcula |
|---|---|
| `liga` | Clave de liga tal como se pasa al scan (`laliga`, `laliga2`, ...). |
| `entrenado` | Fecha de `provenance.created_at` del `_meta.json`; si falta, `trained_at`; si tampoco, el mtime del meta (fallback documentado). |
| `edad` | Días de calendario entre esa fecha y hoy: `(today - trained_at.date()).days`. |
| `nuevos` | Partidos del parquet procesado con `date > trained_at` y `goals_home`/`goals_away` no nulos (settled). `-` si no se pudo leer. |
| `hash` | `OK` si el `sha256` del manifest coincide con `provenance.data_hash`; `DIST` si difiere; `-` si falta alguno. |
| `drift` | Estado del **último** snapshot de `reports/drift_history_<liga>.json`: `ok`, `warn`, `crit` o `sin_dato`, con la antigüedad del snapshot en días. |
| `CLV` | `clv_mean` y `clv_n` de `reports/edge_config.json[liga]`. Solo informativo (ver avisos). |
| `contrato` | `OK` si las `feature_cols` del modelo existen en el parquet, su número coincide con `cv_scores.n_features` y ninguna está muerta (100 % NaN). `ROTO` si falla cualquiera; `-` si no es verificable. |
| `veredicto` | `OK` o `REENTRENAR` según `reasons` (los avisos no lo cambian). |

La última línea resume el veredicto: `Reentrenamiento recomendado: NO` o
`Reentrenamiento recomendado: SÍ: <liga> (<motivos>); ...`. Debajo, si hay
avisos, una línea por liga: `Avisos: <liga> — <alerta>; <alerta>`.

El metadato consultado es el del modelo por liga
(`models/edgebet_model_<liga>_meta.json`; `laliga` sola usa
`edgebet_model_clean`), el mismo que intenta cargar el scan. Si no existe, esa
liga se marca `modelo ausente`: es exactamente la señal de que `make scan`
tendrá que caer a un modelo fallback.

## Motivos de reentrenamiento (`reasons`)

| Motivo | Umbral |
|---|---|
| Modelo ausente | No existe `models/<modelo>_meta.json`. |
| Modelo viejo | `edad > 7` días de calendario. |
| Datos nuevos | `nuevos >= max(50, int(0.05 * n_train_samples))`. Con `n_train=0`, 50. |
| Hash distinto | El `sha256` del manifest no coincide con `provenance.data_hash`. |
| Drift crítico | Último snapshot en `critical`. |
| Drift warning reciente | Último snapshot en `warning` y `age_days <= 7`: puede estar degradándose ahora. |
| Contrato roto | Falta alguna `feature_cols` en el parquet, `len(feature_cols) != cv_scores.n_features`, o una feature está muerta (100 % NaN). |
| Sin parquet de features | No se pudo leer el parquet: no se puede verificar el estado de los datos. |

`retrain_recommended = bool(reasons)`: si aparece cualquiera de los motivos
anteriores, la liga pasa a `REENTRENAR` y entra en `summary.leagues`.

## Avisos (`alerts`)

No cambian el veredicto. Piden una acción distinta:

| Aviso | Cuándo |
|---|---|
| `drift warning con snapshot de Xd — ejecutar audit antes de reentrenar` | Snapshot en `warning` con `age_days > 7`. Un warning viejo no demuestra degradación actual: primero se reaudita (`tasks.py audit`). |
| `drift critical (snapshot de Xd)` | Snapshot en `critical`; el motivo de reentrenamiento ya está en `reasons`, el aviso conserva la antigüedad. |
| `CLV negativo (x%, n=...)` | `clv_n >= 30` y `clv_mean < 0`. El CLV negativo no se arregla reentrenando con los mismos datos. |

Un `drift` en `ok` o `sin_dato` no genera nada.

## NaN parcial no es contrato roto

`f_ou25_implied` (y otras features de mercado) tiene ~52 % de NaN en varias
ligas porque solo existe desde 2020/21. LightGBM acepta NaN y el modelo está
entrenado con ese régimen, así que **un NaN parcial es normal**. Solo se
considera contrato roto si una feature está **100 % NaN** (`max_nan_pct >=
0.999`, margen de redondeo) o si falta la columna. El umbral de 50 % anterior
marcaba como rotas ligas perfectamente operativas.

## `reports/model_health.json`

Se regenera en cada `make scan`. Es determinista para el mismo `today` y los
mismos ficheros, salvo `generated_at` (marca de la ejecución):

```json
{
  "generated_at": "2026-11-19T12:00:00+00:00",
  "leagues": {
    "laliga": {
      "model": "edgebet_model_clean",
      "trained_at": "2026-11-16T19:06:26+00:00",
      "age_days": 3.0,
      "n_train_samples": 5759,
      "new_settled_matches": 0,
      "data_hash_match": true,
      "drift": {"status": "warning", "age_days": 11.0, "timestamp": "2026-11-08T21:02:55+00:00"},
      "clv": {"mean": -0.07041, "n": 236, "pvalue": 1.0},
      "feature_contract": {
        "ok": true, "missing": [], "max_nan_pct": 0.5279,
        "n_features": 59, "expected_n_features": 59
      },
      "reasons": [],
      "alerts": [
        "drift warning con snapshot de 11d — ejecutar audit antes de reentrenar",
        "CLV negativo (-7.0%, n=236)"
      ],
      "retrain_recommended": false
    }
  },
  "summary": {"retrain_recommended": false, "leagues": [], "alerts": ["laliga"]}
}
```

- `summary.leagues` lista las ligas que recomiendan reentrenar.
- `summary.alerts` lista las ligas con avisos (el detalle está en
  `leagues[<liga>].alerts`).
- Modelo ausente deja el resto de campos a `null`, `reasons = ["modelo ausente"]`
  y `alerts = []`.

## Ejemplo de salida en el scan

Con los datos reales del 2026-11-19 (modelos de hace 3 días, sin partidos
nuevos, hash OK):

```
🩺 Salud del modelo (read-only)
  liga         entrenado  edad nuevos hash drift     CLV           contrato veredicto
  laliga       2026-11-16   3d      0 OK   warn 11d  -7.0% n=236   OK       OK
  laliga2      2026-11-16   3d      0 OK   warn 14d  -4.6% n=305   OK       OK
  ...
Reentrenamiento recomendado: NO
Avisos: laliga — drift warning con snapshot de 11d — ejecutar audit antes de reentrenar; CLV negativo (-7.0%, n=236)
Avisos: laliga2 — drift warning con snapshot de 14d — ejecutar audit antes de reentrenar; CLV negativo (-4.6%, n=305)
```

## Uso programático

```python
from edgebet.cli.model_health import collect_model_health, log_model_health

payload = collect_model_health("laliga,laliga2")   # solo datos, sin prints
log_model_health("laliga,laliga2")                 # imprime + escribe el JSON
```

Usa `today=` (un `datetime.date`) para pruebas deterministas; en producción se
omite.
