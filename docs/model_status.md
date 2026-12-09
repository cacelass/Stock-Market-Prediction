# `make model-status` (OPS-014)

Comando único de diagnóstico del modelo. No carga joblibs, no entrena y no usa
red: lee metadatos, `reports/model_refresh.json` y `models/candidates/`.

## Uso

```bash
make model-status
make model-status LEAGUES=laliga,premier
uv run python tasks.py model-status --leagues laliga
```

## Qué muestra por liga

| Bloque | Campos |
|---|---|
| Salud | `model`, `trained_at`, `age_days`, `new_settled_matches`, `data_hash_match`, `drift`, `clv` (n/mean), `feature_contract`, `retrain_recommended`, `alerts` |
| Último refresh | `action`, `gate` (OK/BLOQ), `triggers`, `generated_at`, `dry_run` |
| Candidatos | ficheros/dirs en `models/candidates/<liga>/` |

## Diseño

- La salud sale de `model_health.collect_model_health()` (MODEL-050), que ya
  es read-only.
- El refresh sale de `reports/model_refresh.json` (MODEL-051).
- Los candidatos se listan del directorio `models/candidates/<liga>/`; no se
  cargan ni se evalúan.
- Si falta salud o refresh, el comando no falla: muestra `—` y sigue con las
  demás ligas.

## Tests

`tests/test_model_status.py`:

- combina salud + refresh + candidatos con JSON sintéticos;
- soporta ausencia total de datos;
- `task_model_status` devuelve el payload;
- `model-status` está registrado en `TASKS` y en el Makefile.
