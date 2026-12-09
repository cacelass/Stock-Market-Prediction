# PAPER-006 — overreaction en cuotas (Wheatcroft 2020)

> [!warning] Proxy, no réplica
> El paper es **open access** (LSE Research Online). El **COD exacto**
> (cuantil simulado m=512, r=N−1, mínimo 6 jornadas, cuota máxima entre casas
> y estrategia de deciles) **no está implementado**; este experimento usa un
> proxy de 5 partidos con apertura Bet365 y apuesta a Pinnacle cierre. El
> resultado **no refuta el paper**; ver `docs/overreaction_cod.md` para el
> test previo con umbral 1.0.

> [!warning] Resultado
> 41505 apuestas COD (42031 partidos). OOS: bajo-COD ROI -0.0563 (n=8002), alto-COD -0.0531, local -0.0447, favorito -0.0105. Decisión: **no replicado / no conectar**.

## Hipótesis

Las cuotas sobrerreaccionan a rachas recientes: los equipos con COD bajo
(rinden por debajo de lo esperado por el mercado) reciben cuotas más
generosas y apostarles es rentable (hot-hand fallacy).

## Réplica

- COD proxy por equipo: media de (puntos reales − esperados) en los
  últimos 5 partidos, con probabilidades de apertura devigadas.
- Se apuesta al lado con COD más bajo, a cuota de cierre.
- OOS: último 20 % de fechas; baseline en las mismas filas.

| Estrategia | n | ROI | CLV | Acierto |
|---|---:|---:|---:|---:|
| bajo-COD | 8002 | -0.0563 | -0.0369 | 0.351 |
| alto-COD | 8002 | -0.0531 | -0.0327 | 0.389 |
| local | 8002 | -0.0447 | -0.0249 | 0.441 |
| favorito | 8002 | -0.0105 | -0.0125 | 0.518 |

## Decisión

- **No replicado**; El lado bajo-COD no supera al baseline en ROI OOS; no se conecta.

## Limitaciones

- COD proxy: media de puntos reales − esperados (apertura devigada) en 5 partidos; no es el estadístico exacto del paper (texto no disponible).
- Se apuesta al cierre; el CLV apertura→cierre es diagnóstico.
- Sin costes de ejecución ni límites; ROI a cuota de cierre.
- OOS = último 20 % de fechas; no se reentrena nada (COD es causal).

## Enlaces

- `experiments/paper006_overreaction_cod.py` (proxy diagnóstico)
- `docs/overreaction_cod.md` (test previo con umbral 1.0)
- `harness/progress/reviewer-158b8650-b715-4a3e-a898-dbfe96d535da.md` (rechazo)
- `docs/papers/registry_102.json` (PAPER-006)
