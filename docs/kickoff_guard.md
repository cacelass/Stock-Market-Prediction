# Freno de kickoff y rechazo de cuotas in-play (P0-KICKOFF)

**Origen:** P0-2 de DIAG-001 (`docs/diag_001_diagnostico.md` §5.2).
**Código:** `edgebet/cli/scan.py` · **Migración:** `tools/annotate_post_kickoff_signals.py`
**Tests:** `tests/test_kickoff_guard.py`

## El fallo que corrige

El scan podía emitir una señal con el partido ya empezado. La cuota 121.0 de
Osasuna–Ath Bilbao se escaneó a las 20:00 UTC con kickoff a las 17:30 UTC y
pasó como viable con `p_mercado=0.0042`, `ev=38.18` y `edge=0.3395`. Esa cuota
es in-play: el EV/edge se calculó con un precio que no existía antes del
partido. Cualquier backtest o decisión que herede esa fila hereda el sesgo.

El filtro de `fecha` de `_save_scan_signals` no bastaba: `fecha` no lleva año
y `fromisoformat("07/11 17:30")` falla, así que la señal pasaba por la rama de
excepción. El guard debe ser explícito.

## La regla

Antes de que una señal entre en `signals` (display, Telegram, persistencia),
`_kickoff_block_reason()` evalúa en este orden:

| Condición | `_blocked_reason` | Efecto |
|---|---|---|
| No se puede parsear el kickoff (`match["date"]`) | `kickoff_unknown` | **fail-closed**: no se emite |
| `scanned_at >= kickoff` | `post_kickoff` | no se emite |
| `odds_timestamp > kickoff` | `odds_in_play` | no se emite |
| Resto | — | sigue el pipeline normal |

- **1X2:** `_finalize_viable_entry()` aplica el guard antes del veredicto de
  liga, kill switch y reliability. La entrada queda en `all_outcomes` como
  `viable=false` y `_blocked_reason` (auditoría en `scan_log.json` como
  `tracked`), pero **no** entra en `signals`, no se muestra como oportunidad y
  no se persiste en `bets_history.json`.
- **AH:** `_generate_ah_signals()` omite el partido completo con el mismo
  guard; no se construye ninguna señal AH.
- No se tocan umbrales de EV/edge, sizing ni el resto de filtros.

## Zonas horarias

`scanned_at` es UTC (`datetime.now(timezone.utc)`). El kickoff puede llegar
como `datetime`/`Timestamp` naive. Se normaliza con `_coerce_utc()`:

- timestamp aware → se convierte a UTC;
- timestamp naive → **se interpreta como UTC**, no como hora local.

La decisión no es arbitraria: los fixtures del scan vienen de
football-data.org (`utcDate`) y de The Odds API (`commence_time`), ambos UTC,
y el parquet histórico también se guarda en UTC naive. Es la misma convención
que `edgebet.cli.agents._parse_kickoff`. Si en el futuro un proveedor sirviera
hora local, el guard quedaría desplazado por el offset de esa zona; en ese
caso hay que convertir en el loader, no relajar la comparación.

`pd.NaT` y los strings no parseables se tratan como kickoff desconocido. Un
`odds_timestamp` ausente o no parseable **no** bloquea: solo el kickoff es
fail-closed, porque no todos los proveedores rellenan ese campo y bloquear por
su ausencia descartaría señales válidas.

## Migración del historial

`tools/annotate_post_kickoff_signals.py` recorre `reports/scan_log.json` y
`betting/bets_history.json` y anota las señales con `scanned_at > kickoff`:

```json
"_blocked_reason": "post_kickoff",
"viable": false,
"post_kickoff": true
```

No borra, no reordena y no modifica ningún otro campo (cuota, stake, P&L,
`status`). Es idempotente: una segunda pasada anota 0 y no reescribe.

El kickoff se reconstruye desde `fecha` (`DD/MM HH:MM`) con el año de
`scanned_at`. Como `fecha` no lleva año, se elige la ocurrencia anual más
cercana al scan: si la fecha construida queda a más de 180 días, se desplaza
±1 año. Eso cubre los dos cambios de año:

- scan 30/12, fecha 02/01 → kickoff del año siguiente (pre-partido, no se anota);
- scan 02/01, fecha 31/12 → kickoff del año anterior (post-partido, se anota).

La migración usa `>` estricto; el guard en vivo usa `>=` porque en el instante
exacto del kickoff la cuota ya no es pre-match.

### Resultado sobre el histórico

```
scan_log.json: 12 señal(es) anotadas
bets_history.json: 5 señal(es) anotadas
Total: 14 señal(es) únicas anotadas
--- segunda pasada ---
scan_log.json: 0 señal(es) anotadas
bets_history.json: 0 señal(es) anotadas
Total: 0 señal(es) únicas anotadas
```

Las 14 únicas son las que reporta DIAG-001 (12 + 5 − 3 solapadas). Las cuotas
121.0 y 31.0 de Osasuna–Ath Bilbao quedan `viable=false`,
`_blocked_reason="post_kickoff"` y `post_kickoff=true`.

## Verificación

```bash
uv run pytest tests/test_kickoff_guard.py -q --no-cov
uv run python tools/annotate_post_kickoff_signals.py   # 12 + 5 → 14 únicas
uv run python tools/annotate_post_kickoff_signals.py   # segunda pasada → 0
```

Los tests cubren: partido empezado, partido futuro, escaneo exactamente en el
kickoff, cambio de año en ambos sentidos, `odds_timestamp` posterior al
kickoff, kickoff no parseable (fail-closed), kickoff naive, AH post-kickoff,
las señales 121.0/31.0, y la migración idempotente sin pérdida de filas.

## Limitación conocida

El guard compara contra `match["date"]`, la hora de kickoff que publica el
proveedor. No valida retrasos, cambios de horario ni partidos aplazados: si el
proveedor mantiene el kickoff original y el partido se retrasa, una cuota
capturada durante el retraso seguiría considerándose pre-kickoff. Es una
limitación de la fuente, no del guard; el caso observado (cuota in-play con el
partido en juego) sí queda cubierto.
