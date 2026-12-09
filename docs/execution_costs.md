# Rentabilidad neta con límites, slippage y capacidad (EXEC-003)

> [!danger] Decisión
> **No se conecta nada.** Cada capa de fricción empeora una estrategia que ya
> era negativa: LaLiga pasa de −48,5 % bruto a −80,9 % en estrés; Premier de
> −7,5 % a −55,4 % en exchange. La capacidad **no se puede verificar** (no hay
> límites reales por casa en los datos) y no llega a enlazar con 1.000 € y cap
> del 3 %. El techo de ejecución (`ceiling.json`) se mide contra el cierre
> **fair** (devigado): **−2,07 %** con el panel de 7 casas y **−2,86 %** con
> las cuentas confirmadas (Pinnacle+Bet365). El modelo debe aportar **+2,86 %**
> de **CLV fair** para empatar en la operativa real. Su CLV fair es **−4,74 %**
> (CLV-003); el raw **−1,06 %** no es comparable con el techo fair: otra
> definición de cierre.

## Escenarios

`experiments/execution_costs.py`, mismos picks que SIZING-006 (0,12 × Kelly,
cap 3 %), 1.000 € iniciales:

- **gross**: sin comisión, sin slippage, sin límite.
- **book**: 0,5 % de slippage (peor cuota), sin comisión.
- **exchange**: 2 % de comisión sobre la ganancia + 1 % de slippage.
- **stress**: exchange + capacidad 50 €/apuesta + 2 % de mercados suspendidos.

La cuota ejecutada usa `betting.execution.effective_odds` (comisión sobre la
ganancia) y el slippage se aplica siempre en contra del apostante.

## Resultados (ROI / DD máximo)

| Liga | gross | book | exchange | stress |
|---|---:|---:|---:|---:|
| LaLiga | −48,46 / 86,1 | −57,18 / 87,6 | −77,42 / 91,8 | **−80,88 / 92,4** |
| LaLiga2 | −65,31 / 73,5 | −70,39 / 75,8 | −82,87 / 85,2 | **−83,62 / 85,7** |
| Bundesliga | −60,31 / 73,2 | −66,08 / 76,4 | −80,76 / 84,9 | **−78,78 / 83,6** |
| Premier | −7,45 / 68,5 | −21,64 / 71,9 | −55,36 / 81,1 | **−46,79 / 78,7** |

- **Capacidad**: 0 enganches en las 4 ligas con 50 €/apuesta, porque el stake
  máximo (3 % de 1.000 €) es 30 €. No se puede verificar sin límites reales.
- **Suspensión**: 2 % de mercados caídos elimina 50–68 apuestas; no cambia la
  conclusión.
- El CVaR95 (€) mejora ligeramente al recortar stakes, pero el ROI se hunde:
  recortar pérdidas no es ganar.
- Nota de muestra: los picks son el OOF actual (3.583 en LaLiga); SIZING-006
  se midió antes del refresco de datos (3.636). La comparación gross vs net
  es dentro del mismo fichero y no depende de esa diferencia.

## Lectura

1. **El slippage es el coste dominante** en esta muestra: 0,5 % ya quita ~9 pp
   de ROI en LaLiga/Premier.
2. **La comisión de exchange es brutal** para una señal sin edge: 2 % sobre
   ganancias convierte −7,5 % en −55 % en Premier.
3. **El techo manda**: `reports/ceiling.json` mide el CLV **fair** de la
   ejecución sola: −2,07 % (7 casas) o −2,86 % (cuentas confirmadas). El
   modelo necesita **+2,86 %** de CLV fair para llegar a cero; su CLV fair es
   **−4,74 %** (CLV-003), peor que el techo. El raw −1,06 % no se compara con
   el techo fair. Con fricción, el neto es negativo por construcción.
4. **Capacidad no verificada**: sin topes reales por casa, no se afirma que la
   estrategia escale; el `capacity_binding=0` es un artefacto del bankroll
   pequeño, no una prueba de liquidez.

## Decisión

- No conectar el modelo a producción por esta vía.
- Si se quiere operar, primero: (a) medir CLV **fair** > +2,86 % (o el raw
  equivalente tras devigar) con n suficiente, (b) obtener límites reales por
  casa, (c) repetir este experimento con esos límites y comisiones reales.
- El motor de ejecución queda como diagnóstico (`experiments/execution_costs.py`);
  no se toca el pipeline.

## Enlaces

- `experiments/execution_costs.py` · `reports/execution_costs.json`
- `edgebet/betting/execution.py` · `reports/ceiling.json`
- `docs/kelly_variants.md` (SIZING-006) · Ticket `EXEC-003`
