# Suelo de stake: decisión con la evidencia de SIZING-003 (SIZING-010)

> [!danger] Decisión
> El suelo de **0,5 %** sigue **desactivado por defecto** en 1X2
> (`EDGEBET_1X2_FLOOR=0`). El suelo de **0,1 %** es inerte con los stakes
> actuales y tampoco se activa. La ruta AH conservadora mantiene su clip
> histórico: no hay serie OOS de AH para medir el suelo y no se cambia
> producción sin medición.

## Qué se comparó

> [!note] Snapshot
> Las cifras de señales reales son el snapshot commitido en
> `reports/stake_floor_impact.json` (2026-11-19). `reports/scan_log.json` es
> estado runtime y cambia con cada escaneo; el doc cita el snapshot.

Grid de SIZING-003 (`reports/sizing_grid.json`), backtest conservador sobre
OOF y cuotas de cierre, 1.000 € iniciales, fracción Kelly 0,12. El suelo se
aplica como clip inferior de la fracción de bankroll.

| Liga | Suelo 0 | Suelo 0,1 % | Suelo 0,5 % |
|---|---:|---:|---:|
| LaLiga | −37,83 % / DD −51,56 | −40,36 % / DD −53,09 | **−63,12 % / DD −72,00** |
| LaLiga2 | **+10,78 %** / DD −25,02 | +3,62 % / DD −27,66 | **−73,52 % / DD −74,39** |
| Bundesliga | −8,93 % / DD −29,85 | −6,12 % / DD −28,33 | +0,19 % / DD −40,68 |
| Premier | **+24,33 %** / DD −35,15 | +16,93 % / DD −34,65 | **−37,74 % / DD −65,59** |

(ROI / drawdown máximo, ambos en %.)

- 0,5 % destruye el ROI en 3/4 ligas y dispara el drawdown en 4/4.
- 0,1 % empeora 3/4 y solo mejora Bundesliga (que ya pierde sin suelo).
- El único caso donde 0,5 % "mejora" el ROI (Bundesliga, −8,93 → +0,19)
  duplica el drawdown (−29,85 → −40,68): no es una mejora de riesgo.

## Impacto en las señales reales

`reports/scan_log.json` (34 escaneos, 976 señales, 47 con stake > 0,
195,25 € de stake total):

| Suelo | Señales donde engancha | Incremento de stake |
|---|---:|---:|
| 0,1 % (1 € con bankroll 1.000) | 0/47 (0 %) | 0,00 € (0 %) |
| 0,5 % (5 € con bankroll 1.000) | 15/47 (32 %) | +49,30 € (+25 %) |

El suelo de 0,5 % no es un detalle: un tercio de las señales reales sube de
stake y el total apostado un 25 %. Con la evidencia de SIZING-003, eso es
pagar más por las señales que el modelo considera más débiles.

## CLV

No se puede usar el CLV para discriminar el suelo con el material actual: el
backtest de SIZING-003 coloca **a cuota de cierre**, así que el CLV contra el
cierre es 0 por construcción. Medir CLV real exige una serie de cuotas de
ejecución (apertura/intradía) que hoy no existe. Queda como criterio pendiente
cuando haya snapshots.

## AH

La ruta AH conservadora usa `kelly_pct_conservative`, que aplica el clip
`MIN_STAKE_PCT` (0,5 %); la ruta alternativa (`use_conservative=False`) no
aplica suelo. No hay backtest OOS de AH con y sin suelo, así que:
**no se toca**. Si se genera esa serie, el mismo grid decide.

## Decisión

- Mantener `EDGEBET_1X2_FLOOR=0` (opt-in).
- No introducir un suelo de 0,1 %: no engancha hoy y añade una regla sin
  efecto medible.
- El stake mínimo absoluto de 1 € (`MIN_STAKE_EUR`) sigue activo: es una
  restricción operativa (casas no aceptan céntimos), no una apuesta forzada.
- Revisar AH cuando exista serie OOS.

## Enlaces

- `reports/sizing_grid.json` · `docs/sizing_grid.md`
- `reports/scan_log.json` · `edgebet/cli/scan.py` (`_kelly_stake`)
- Ticket `SIZING-010`
