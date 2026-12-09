# Viabilidad de datos: cuotas de mercados + datos de jugador (2026-12-04)

Estado: **NOT_VALIDATED | PAPER | 0 EUR | NO BET**

Sondeo económico de las APIs para saber, con hechos y no con supuestos, qué es
posible construir para las tres líneas estratégicas (info en tiempo real,
mercados menos eficientes, timing). Todas las pruebas se hicieron con las claves
del `.env` actuales.

## Línea 2 — Cuotas de córners y tarjetas

### TheOddsAPI (clave `ODDSAPI_KEY`, plan free, ~149 req restantes)

- **No ofrece el mercado de córners**: `markets=corners` → `422 Invalid markets`.
  Tarjetas tampoco.
- **Histórico de pago**: `/historical/...` → `401 HISTORICAL_UNAVAILABLE_ON_FREE_USAGE_PLAN`.
- Veredicto: **inservible** para validación económica de córners/tarjetas.

### API-Football (clave `APIFOOTBALL_KEY`, plan Free, ~100 req/día)

Sí tiene los mercados:
- bet **45** = "Corners Over Under", bet **56** = "Corners Asian Handicap",
  bet **57/58** = Home/Away Corners, bet **80** = "Cards Over/Under".

Pero el **plan Free** impone dos límites que lo bloquean todo:
1. **Solo acceso a temporadas 2022–2024**:
   `errors={'plan': 'Free plans do not have access to this season, try from 2022 to 2024.'}`
   → No hay acceso a 2025/2026 (futuro).
2. **Las odds de partidos pasados están purgadas**: un fixture de 2024 que sí
   existe devuelve `/odds?fixture=...` con **0 filas**. API-Football guarda odds
   solo para partidos próximos, no histórico.
3. El parámetro `next` (próximos fixtures) también está **bloqueado** en Free:
   `errors={'plan': 'Free plans do not have access to the Next parameter.'}`.

**Conclusión Línea 2:** con el plan Free actual **no existe ninguna fuente
accesible de odds de córners/tarjetas**, ni histórica ni forward. Es imposible
construir un backtest económico o medir CLV de estos mercados. Se ha dejado el
colector `edgebet/betting/mm_odds_collector.py` (`make`/`tasks.py grab-mm-odds`)
**correcto y listo**, usando ventanas de fecha (`from`/`to`, no `next`), para
que funcione en cuanto haya una clave con acceso a temporada en curso. Un **plan
de pago de API-Football** desbloquea 2025+ y, por tanto, odds forward de
córners/tarjetas → único camino a validación económica.

## Línea 1 — Información en tiempo real (jugadores, alineaciones)

API-Football **sí expone datos de jugador** por partido (verificado en un
fixture 2024):
- `/fixtures/players`: `rating` (p.ej. 6.6), `minutes`, `position`,
  `substitute`, `captain`.
- `/fixtures/lineups`: formación (p.ej. 4-2-3-1) y los **11 titulares** con ID.

Pero:
- **Histórico limitado a 2022–2024** (plan Free). Suficiente para entrenar
  *features* de ratings/alineación y validar OOS sobre esas temporadas.
- **Live/futuro bloqueado**: sin acceso a temporada en curso no se pueden
  capturar alineaciones/lesiones antes del kickoff → la ventaja informativa real
  (saber antes que el mercado) **no es alcanzable** con Free.

Además, los ratings son **post-partido**: como feature predictiva de un modelo
histórico compiten contra las mismas variables históricas del 1X2 (el callejón
sin salida ya documentado). Su valor real es la alineación/lesión **previa** al
partido, que requiere acceso live.

## Qué desbloquea un plan de pago

| Necesidad | Plan free | Plan de pago |
|---|---|---|
| Odds córners/tarjetas forward | ❌ (sin 2025+) | ✅ |
| Odds históricas para backtest | ❌ | ✅ (según proveedor) |
| Alineaciones/lesiones live | ❌ | ✅ |
| Ratings de jugador 2022-24 | ✅ (para entrenar) | ✅ |

## Decisión pendiente (requiere al usuario)

Sin dinero en APIs, las Líneas 1 y 2 quedan **bloqueadas por datos**, no por
modelo. El modelo de tarjetas (entregado aparte) mejora la predicción y está
OOS-validado, pero su validación económica depende de conseguir odds reales.

Opciones:
1. **Plan de pago API-Football** (desbloquea odds forward + live lineups) →
   habilita el colector ya escrito y la validación económica de córners/tarjetas.
2. **Proveedor de odds histórico de córners/tarjetas** de pago (p.ej. proveedor
   especializado) si existe cobertura de estos mercados.
3. **Seguir sin coste**: máximo ya entregado (modelo predictivo + colector
   listo), sin validación económica posible.

Estado operativo invariante hasta que exista evidencia: **PAPER | 0 EUR | NO BET**.
