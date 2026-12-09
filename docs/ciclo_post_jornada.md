# Ciclo post-jornada (OPS-006)

Este documento describe el ciclo completo del cron (`edgebet_cron.sh`): cómo
se escanea, cómo se captura el cierre real pre-kickoff (OPS-005) y cómo se
liquida y se mide todo tras cada jornada (OPS-006).

## Ligas cubiertas

Desde OPS-006, la variable `LEAGUES` del script cubre las 8 ligas con parquet
y señales AH:

```
laliga, laliga2, bundesliga, bundesliga2, premier, seriea, ligue1, championship
```

Todas las acciones del script que consumen `LEAGUES` (`scan`,
`grab-closing-postscan`, `clv-auto`, `post-jornada`, `odds-history`) trabajan
con las 8 ligas. `update` y `train` del script siguen acotados a España
(`laliga,laliga2`) para no disparar entrenamientos muy largos en la Pi.

## Ciclo diario/semanal

| Hora | Acción | Qué hace |
|---|---|---|
| 9:00 / 15:00 / 20:00 | `scan` | Emite señales AH/1X2 para los próximos días con edge ≥ `MIN_EDGE` |
| 20:30 | `grab-closing-postscan` | Captura el cierre pre-kickoff de las señales del día siguiente (OPS-005) |
| 23:30 | `clv-auto` | Liquida las señales pendientes del día (idempotente: solo pendientes) |
| Mar 04:00 (ejemplo) | `post-jornada` | Cierra el ciclo: data-incremental → clv-auto → performance |
| Lun 6:00 | `update` | Actualiza datos España (laliga/laliga2) + reentrena |
| Dom 21:00 | `clv` | Report CLV semanal |
| cada 4h (opcional) | `odds-history` | Serie temporal de cuotas — OJO con la cuota de The Odds API |

El `clv-auto` diario de las 23:30 es opcional si activas `post-jornada`: la
liquidación solo toca señales `pending`, así que ejecutarlo dos veces no
duplica nada. Se mantiene por compatibilidad y para liquidar mismo día.

## Cadena post-jornada

La action `post-jornada` (script y `make post-jornada`) ejecuta en orden:

1. `data --leagues ${LEAGUES} --incremental`
   — descarga únicamente los partidos nuevos desde el último procesado (todas
   las ligas), de forma que `clv-auto` tenga resultados frescos de la jornada.
2. `clv-auto --leagues ${LEAGUES} --days-back ${DAYS_BACK}`
   — cruza las señales pendientes con los resultados reales y las liquida
   usando la cuota de cierre ya capturada por `grab-closing-postscan`
   (`cuota_cierre` + `clv_source=real_close`).
3. `performance --bankroll ${BANKROLL}`
   — actualiza el panel de rendimiento (yield/ROI, CLV real, desglose por
   liga/mercado/zona de cuota/mes).

Se puede lanzar manualmente con:

```bash
make post-jornada                          # todas las ligas
make post-jornada LEAGUES=laliga           # solo LaLiga
./edgebet_cron.sh post-jornada             # equivalente vía script
```

## Robustez ante fallos

- `edgebet_cron.sh` usa `set -euo pipefail`: si `data` falla (red/API), la
  cadena se detiene y **no** se ejecuta `clv-auto` con resultados incompletos.
  Preferimos no liquidar a liquidar mal; la liquidación es idempotente y se
  reintenta en la siguiente ejecución del cron.
- `task_data --incremental` degrada a descarga completa si el incremental
  falla por cualquier motivo.
- `clv-auto` solo liquida señales `pending` con resultado local disponible;
  las que no tienen resultado quedan pendientes para la siguiente jornada.
- `performance` es read-only sobre `bets_history.json` y `scan_log.json`: no
  modifica datos, solo reporta.
- `grab-closing-postscan` consume Odds API **solo cuando hay señales
  pendientes** (0 requests si no hay nada que capturar).

## Configuración del crontab

Las líneas de `edgebet_cron.sh` (bloque CRONTAB recomendado):

```cron
# Scan cada día a las 9:00, 15:00 y 20:00 (hora local)
0 9,15,20 * * * /home/pi/edgebet_cron.sh scan >> /home/pi/edgebet_cron.log 2>&1

# OPS-005: captura del cierre pre-kickoff tras el scan de las 20h
30 20 * * * /home/pi/edgebet_cron.sh grab-closing-postscan >> /home/pi/edgebet_cron.log 2>&1

# OPS-006: cierre del ciclo post-jornada (data-incremental + clv-auto + performance)
0 4 * * 2 /home/pi/edgebet_cron.sh post-jornada >> /home/pi/edgebet_cron.log 2>&1
```

La hora de `post-jornada` es orientativa: las 8 ligas juegan sobre todo de
viernes a domingo, pero LaLiga y Premier pueden cerrar la jornada el lunes por
la noche, por eso el ejemplo usa el martes a las 04:00. Ajusta al final real
de la jornada en tu huso.

## Notificación opcional (Telegram)

El script ya exporta `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`. El resumen del
panel (después de `performance`) se puede notificar con
`edgebet.notifications.telegram.notify_clv_report(entries)` (lee
`reports/scan_log.json` y envía el resumen CLV cuando hay liquidadas). El
panel web (`make dashboard`) sigue siendo la vista principal en la Pi.