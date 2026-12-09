# Detección de cambios de régimen (CUSUM)

Implementación: `edgebet/monitoring/change_point.py`.
Experimento: `experiments/change_point_exp.py` (`make change-point`).

## Qué hace

CUSUM de dos colas sobre una serie de error (Brier mensual o rodante):

```
S+ = max(0, S+ + z − k)
S− = max(0, S− − z − k)
```

alerta si `S± > h`, con `z=(x−μ0)/σ0`. Tras una alarma recalibra μ0/σ0 con la
ventana reciente y respeta un `cooldown` para no repetir el mismo cambio.

Default: `baseline=12` meses, `drift=0.75`, `threshold=8` (validado en
sintético). Para la serie mensual se usa `drift=0.5, threshold=5`.

## Validación sintética (300 réplicas)

Escalón de +2σ en t=250 sobre una serie estable:

| drift | threshold | FP rate | Detección | Retardo |
|---:|---:|---:|---:|---:|
| 0.50 | 5 | 66.5 % | 55.5 % | 3 |
| 0.75 | 8 | **1.0 %** | **100 %** | **5** |
| 1.00 | 8 | 0.5 % | 100 % | 7 |

`drift=0.75, threshold=8` es el mejor compromiso: 1 % de falsos positivos y
retardo de 5 puntos.

## Validación real (Brier mensual, 8 ligas)

| Liga | Cambios CUSUM | Alertas fijas (+0.02) |
|---|---:|---:|
| premier | 3 (2016-01 ↑, 2018-08 ↓, **2026-03 ↑**) | 46 |
| seriea | 3 | 36 |
| ligue1 | 3 | 40 |
| laliga2 | 3 | 53 |
| bundesliga2 | 1 | 31 |
| championship | 0 | 32 |
| bundesliga | 0 | 47 |
| laliga | 0 | 42 |

CUSUM reduce el ruido de decenas de alertas a 0–3 cambios por liga en 10+
años y **detecta el drift conocido de Premier 2026 en marzo de 2026**. El
umbral fijo, en cambio, dispara decenas de veces y no distingue régimen de
racha.

## Decisión

Se conecta como **herramienta de diagnóstico** (`make change-point`), no como
alerta automática todavía: antes hay que decidir qué acción dispara un cambio
de régimen (reentrenar, revisar, reducir stake) y validarlo con CLV. Candidato
natural para ISSUE-031.
