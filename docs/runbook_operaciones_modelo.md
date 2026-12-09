# Runbook de operaciones del modelo

Punto de entrada para operar el ciclo **scan → salud → refresh → promote →
shadow → rollback**. Cada sección enlaza al documento detallado; este runbook
solo reúne los comandos, las salidas y qué hacer cuando algo falla.

## Requisitos

- `.venv` creada (`make setup`) y claves en `.env` (`FOOTBALLDATA_KEY`,
  `ODDSAPI_KEY`; Telegram opcional).
- `./init.sh` en verde antes de tocar producción.
- Presupuesto HTTP configurado (`EDGEBET_HTTP_BUDGET`) — ver `docs/api_cache.md`.

## Referencia rápida

| Necesitas | Comando | Salida |
|---|---|---|
| Scan diario (red + caché) | `make scan` | señales, `reports/scan_log.json`, `betting/bets_history.json` |
| Scan sin gastar cuota | `make scan-dev` | mismas señales, 0 red |
| Salud del modelo | `make model-status` | tabla por liga (salud + refresh + candidatos) |
| Reentrenar sin tocar producción | `make model-refresh` | `models/candidates/<liga>/`, `reports/model_refresh.json` |
| Promover challenger que pase el gate | `make model-refresh-promote` | modelos de producción actualizados |
| Entrenar shadow aislado | `make model-refresh-shadow` | `models/shadow/<liga>/` |
| Registrar shadow tras un scan | `make model-shadow-log` | `reports/shadow_predictions.jsonl` |
| Comparar shadow vs champion | `make model-shadow-compare` | `reports/shadow_compare.json` |
| Promover shadow (solo con config) | `make model-shadow-promote` | producción + backup |
| Rollback del champion | `make model-shadow-rollback` | restaura el backup |
| Kill switch shadow | `make model-shadow-disable` | `shadow_config.enabled=false` |
| Limpiar candidatos viejos | `make model-candidates-clean` | conserva `CANDIDATES_KEEP` runs/liga |

## 1. Scan diario

```bash
make scan                 # normal: actualiza datos si hay lag y escanea
make scan-dev             # offline: solo caché, 0 créditos
make scan LEAGUES=laliga DAYS=2
```

`make scan` hace, en orden:

1. Comprueba frescura (`tools/check_scan_data_freshness.py`); si hay lag,
   actualiza datos + features (o sigue con lo que hay y avisa).
2. `tools/check_fdco_cache_completeness.py` y `tools/check_ingestion_lag.py`
   (warnings no bloqueantes).
3. `tasks.py scan` con `EDGEBET_ALLOW_EMPTY_SCAN=1`.
4. `tasks.py model-shadow-log` (si el shadow está activo).

**Exit codes** (`_exit_scan`): `0` OK (incluye 0 señales con configuración
correcta), `1` faltan claves/cuota, `2` 0 fixtures, `3` todos los kill
switches en HALT y 0 señales.

Si algo falla: `make api-usage` para ver presupuesto/caché; `make scan-dev`
para reproducir sin red; `make model-status` para descartar modelo roto.

## 2. Salud del modelo

```bash
make model-status
make model-status LEAGUES=laliga,premier
```

Muestra por liga: edad, partidos nuevos, hash, drift, CLV, contrato, último
refresh (acción/gate/fecha) y candidatos. Es **read-only**: no carga joblibs,
no entrena y no usa red.

Interpretación rápida:

- `REENTRENAR` → hay `reasons` (edad > 7d, ≥ 50 partidos nuevos o 5 % del
  train, hash distinto, drift crítico, contrato roto).
- `Avisos` → no obligan a reentrenar: drift warning viejo (reauditar) o CLV
  negativo (no se arregla con los mismos datos).
- `modelo ausente` → `make scan` caerá a fallback; revisa `models/`.

Detalle de umbrales y columnas: `docs/model_health.md`. El comando y su
serialización: `docs/model_status.md`.

## 3. Refresh con gate

```bash
make model-refresh            # dry-run: challenger a models/candidates/<liga>/
make model-refresh-promote    # promueve solo lo que pase MODEL-001
uv run python tasks.py model-refresh --leagues laliga --yes
```

Precondiciones **fail-closed** (no entrena «por si acaso»):

1. features con mtime < 24 h;
2. sin lag de ingesta raw vs features;
3. contrato de features OK;
4. cachés FDCO completas (fecha y conteo esperado);
5. temporada localizable.

Salida: `reports/model_refresh.json` con `action`, `triggers`, `gate`,
`candidate` (singular) y `error`. Acciones y qué hacer:

| `action` | Significado | Qué hacer |
|---|---|---|
| `blocked` | Falló una precondición fail-closed | Revisa `preconditions`; `make data`/`make features`, completar cachés FDCO, arreglar contrato |
| `no_trigger` | No hay motivo para reentrenar | Nada; el champion sigue |
| `trained` | Challenger entrenado en `models/candidates/` (dry-run) | Revisar `metrics`/`gate`; promover solo si el gate lo permite |
| `shadow_trained` | Challenger aislado en `models/shadow/<liga>/` | `make model-shadow-compare` y esperar `min_days` |
| `promoted` | Challenger promovido a producción | Verificar `make model-status` y, si hace falta, `model-shadow-rollback` |
| `gate_blocked` | El gate MODEL-001 no aprobó el challenger | No promover; documentar el porqué y revisar features/datos |
| `error` | Excepción durante el entrenamiento | Leer `error` en el JSON y el log; no reintentar a ciegas |

Detalle: `docs/model_refresh.md`.

## 4. Shadow mode (MODEL-052)

Un challenger convive con el champion sin tocar producción:

```bash
make model-refresh-shadow     # entrena en models/shadow/<liga>/
make model-shadow             # entrena shadow (misma receta)
make model-shadow-log         # registra p_shadow/p_champion tras cada scan
make model-shadow-compare     # Brier/log-loss/RPS/ECE/CLV + bootstrap
make model-shadow-promote     # solo si shadow_config lo permite
make model-shadow-rollback    # restaura el champion respaldado
make model-shadow-disable     # kill switch
```

Config `reports/shadow_config.json`:

```json
{"enabled": true, "auto_promote": false, "min_days": 30}
```

- `enabled=false` → los comandos devuelven `skipped: disabled`.
- `auto_promote=false` → no se promueve aunque se pase el flag.
- `min_days` → antigüedad **forward** mínima de las predicciones registradas.

Datos: `models/shadow/<liga>/`, `reports/shadow_predictions.jsonl`,
`reports/shadow_compare.json`. Detalle y garantías: `docs/model_refresh.md`
§Shadow mode.

## 5. Limpieza de candidatos

```bash
make model-candidates-clean CANDIDATES_KEEP=3
```

Conserva los `CANDIDATES_KEEP` runs más recientes por liga en
`models/candidates/`. Sin `--yes` solo lista; nunca toca los modelos de
producción (`models/*.joblib`).

## 6. Cadencia recomendada

| Frecuencia | Tarea |
|---|---|
| Diaria (pre-jornada) | `make scan`; revisar señales y `make api-usage` |
| Diaria (sin cuota) | `make scan-dev` para desarrollo |
| Semanal | `make audit` + `make model-status`; `make model-refresh` si hay `REENTRENAR` |
| Mensual | `make model-candidates-clean`; revisar drift/CLV |
| Tras un cambio de modelo | `make model-refresh` → gate → `make model-refresh-promote` |
| Shadow | `make model-shadow*` durante ≥ `min_days`; comparar antes de promover |

## 7. Troubleshooting

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `Sin trabajo pendiente` / 0 señales | rango sin partidos o temporada baja | `EDGEBET_ALLOW_EMPTY_SCAN=1` ya está en `make scan`; revisa `DAYS`/`LEAGUES` |
| Exit 1 | faltan claves o cuota Odds API | `.env`, `make api-usage`, `make api-warmup` |
| Exit 2 | 0 fixtures | revisa `FOOTBALLDATA_KEY`, rango y `make data` |
| Exit 3 | kill switches en HALT | `make model-status`; revisa drift/CLV; no fuerces el scan |
| `modelo ausente` | falta `models/<modelo>_meta.json` | `make train` o `make model-refresh` |
| `features de Xd (max 1d)` | features viejos | `make data && make features` |
| `cache FDCO incompleto` | CSV congelado a mitad de temporada | `make data LEAGUES=<liga>` |
| `ruff check` rojo | estilo | `uv run ruff check --fix edgebet/ tests/` |
| `make lint` rojo solo en format | deuda de formato preexistente | ticket de formateo; no mezclar con features |

## 8. Reglas de seguridad

- **No promover sin gate**: `model-refresh-promote` y
  `model-shadow-promote` solo actúan si el gate/config lo permiten.
- **No rollback sin backup**: `model-shadow-rollback` restaura el champion
  respaldado; si no hay backup, no inventa uno.
- **Health es read-only**: si falla, el scan sigue; no lo conviertas en gate
  sin medir el coste.
- **Presupuesto**: `make scan` gasta cuota; para iterar usa `make scan-dev`.
- **Un cambio, un ticket**: no mezcles un refresh con un refactor.

## Enlaces

- `docs/model_health.md` — salud, umbrales y avisos.
- `docs/model_refresh.md` — refresh, precondiciones y shadow.
- `docs/model_status.md` — `make model-status`.
- `docs/data_validation.md` — completitud FDCO e ingesta.
- `docs/api_cache.md` — caché, presupuesto y modos offline.
- `AGENTS.md` — reglas del arnés y cierre de tickets.
