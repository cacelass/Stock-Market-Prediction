# Kelly completo vs fraccionado vs risk-constrained (SIZING-006)

> [!danger] Decisión
> **No se conecta RCK para 1X2** y **no se sube la fracción**. El Kelly
> fraccionado 0,12 es la única política que no arruina la cartera en las 4
> ligas; el Kelly completo y el RCK por jornada acaban en ruina (DD ≥ 93 %).
> La causa: el modelo no tiene edge OOS (EVAL-003); ninguna política de stake
> convierte una señal perdedora en ganadora. Corrección 2026-11-19: la primera
> versión aplicaba el cap del 3 % **antes** de multiplicar por 0,12 (máx.
> 0,36 %, más conservador que producción); la tabla usa ya la fracción real
> (0,12 × Kelly sin cap previo, cap final 3 %).

## Metodología

`experiments/kelly_variants.py`, OOF y cuotas de cierre, mismos picks para las
tres políticas (backtest conservador 0,12 sin filtro OOS). Cap del 3 % en las
tres. Block bootstrap por jornada (1.000 remuestreos). `prob_ruin` es la
fracción de trayectorias que caen por debajo del 50 % del bankroll inicial
(umbral operativo de parada, no ruina total).

- **full**: Kelly completo sobre `p_modelo`.
- **frac**: 0,12 × Kelly completo sobre `p_modelo`, cap 3 % **después** de
  fraccionar (la ruta de producción, sin `p_conservative` ni multiplicadores).
- **rck**: Kelly con restricción de drawdown por jornada (`alpha=0,7`,
  `beta=0,1`), cap 3 %.

## Resultados

### LaLiga (n=3.636)

| Política | ROI | DD máx | CVaR95 € | prob_ruin |
|---|---:|---:|---:|---:|
| full | −99,98 % | 99,99 % | −25,69 | 99,9 % |
| frac | **−85,27 %** | **90,12 %** | **−16,40** | **94,6 %** |
| rck | −98,57 % | 99,23 % | −22,34 | 99,4 % |

### LaLiga2 (n=4.027)

| Política | ROI | DD máx | CVaR95 € | prob_ruin |
|---|---:|---:|---:|---:|
| full | −100,00 % | 100,00 % | −16,22 | 100,0 % |
| frac | **−65,31 %** | **73,52 %** | **−11,26** | **81,0 %** |
| rck | −96,87 % | 97,38 % | −14,14 | 99,0 % |

### Bundesliga (n=3.048)

| Política | ROI | DD máx | CVaR95 € | prob_ruin |
|---|---:|---:|---:|---:|
| full | −97,31 % | 97,99 % | −24,99 | 96,6 % |
| frac | **−60,31 %** | **73,22 %** | **−21,03** | **80,2 %** |
| rck | −90,42 % | 93,30 % | −22,55 | 94,8 % |

### Premier (n=3.318)

| Política | ROI | DD máx | CVaR95 € | prob_ruin |
|---|---:|---:|---:|---:|
| full | −99,59 % | 99,96 % | −77,10 | 99,4 % |
| frac | **−7,45 %** | **68,51 %** | **−26,58** | **50,8 %** |
| rck | −52,70 % | 92,97 % | −52,29 | 80,1 % |

## Lectura

1. **El Kelly completo arruina** en las 4 ligas (DD ≈ 100 %, ruina ≥ 96,6 %).
   Con un modelo peor que el mercado, sobreapostar acelera la pérdida.
2. **El fraccionado 0,12 es el menos malo** en todas las métricas: ROI, DD,
   CVaR y prob_ruin. Es la fracción que usa producción (0,12 × Kelly, cap 3 %
   final), sin la capa extra de `p_conservative` y multiplicadores de
   confianza que aplica el scan. Aun así, su prob_ruin en este backtest es
   alta (50,8 %–94,6 %): no es una política segura, es la menos mala.
3. **El RCK por jornada no aporta**: su restricción es de la cartera del día,
   no del camino del bankroll. Con 1–3 apuestas/día asigna cerca del cap del
   3 %, que es demasiado para una señal sin edge. Se queda como diagnóstico.
4. **El Kelly completo arruina** (DD ≈ 100 %); la diferencia con 0,12 es
   menor de lo que parecía con el cap mal ordenado, pero sigue siendo clara.
4. **Block bootstrap**: en full/RCK el IC95 del ROI se corta en −50 % porque
   la trayectoria se detiene al alcanzar la ruina; no es un IC interpretable,
   es la firma de que la política no es viable. En frac, el IC95 incluye 0 en
   LaLiga y Bundesliga y queda negativo en LaLiga2: la señal no gana.

## Decisión

- Mantener `kelly_fraction = 0,12` en producción (la mejor de las tres, no
  una política segura).
- Revisar a la baja si el modelo no mejora: con prob_ruin 50–95 %, la
  fracción 0,12 sigue siendo agresiva para una señal sin edge.
- No conectar RCK para 1X2.
- No conectar Kelly completo.
- Si algún día el modelo tiene edge OOS, repetir este grid antes de subir la
  fracción: el resultado de hoy está dominado por la ausencia de edge.

## Enlaces

- `experiments/kelly_variants.py` · `reports/kelly_variants.json`
- `docs/sizing_grid.md` (SIZING-003) · `docs/validation_protocol.md` (EVAL-006)
