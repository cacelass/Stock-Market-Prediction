# Validación de datos

## Completitud de las cachés FDCO antes del scan

`tools/check_fdco_cache_completeness.py` recorre
`data/raw/<liga>_<temporada>_fdco.csv`, salta la temporada en curso y valida
cada temporada cerrada con los mismos helpers que usa la ingesta
(`_fdco_cache_is_complete`): conteo esperado por liga/temporada, último partido
en el tramo final y temporadas cortas conocidas (`KNOWN_SHORT_SEASONS`).

```bash
uv run python tools/check_fdco_cache_completeness.py
```

- **Exit 0** — `OK: todas las temporadas cerradas completas`.
- **Exit 1** — una línea por temporada incompleta con liga, temporada, filas y
  esperadas, por ejemplo: `cache FDCO incompleto: laliga 2526: 305/380 filas`.

No descarga datos, no toca los CSV y no usa red: solo lee `data/raw`. La
temporada en curso se actualiza día a día y no se valida como cerrada.

Es un **warning no bloqueante**: `make scan` lo ejecuta con `|| true` y
`init.sh` lo reporta como aviso. Si el cache está corto, `make data` lo
re-descarga (`fetch_fdco_season`); el scan sigue con lo que haya para no
quedarse sin operar. El mismo criterio bloquea el reentrenamiento en
`docs/model_refresh.md` (precondición 4).

## Lag de ingesta raw vs features antes del scan

`tools/check_ingestion_lag.py` compara, para cada liga con datos, la fecha del
último partido del CSV FDCO de la temporada más reciente
(`data/raw/<liga>_<temporada>_fdco.csv`) con `max(date)` del parquet de
features (`data/processed/matches_<liga>_features.parquet`). Reutiliza
`_max_raw_date` y `_max_features_date` de `model_refresh`, la misma lógica de
la precondición 2.

```bash
uv run python tools/check_ingestion_lag.py
```

- **Exit 0** — `OK: sin lag de ingesta`.
- **Exit 1** — una línea por liga desfasada:
  `lag de ingesta: laliga raw 2026-11-16 > features 2026-11-09`. Si falta el
  CSV, el parquet o no se pueden leer: `no verificable: <liga>`.

No descarga datos y no usa red: solo lee `data/raw` y `data/processed`. Es un
**warning no bloqueante**: `make scan` lo ejecuta con `|| true` y `init.sh` lo
reporta como aviso. Si hay lag, `make features` reconstruye el parquet; el scan
sigue con lo que haya. El mismo criterio bloquea el reentrenamiento en
`docs/model_refresh.md` (precondición 2).
