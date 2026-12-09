# Cap de exposición conjunta por correlación (SIZING-004)

> [!info] Decisión
> El cap (`EDGEBET_CORR_CAP=1`) **no se activa por defecto**: sobre las
> señales reales de `reports/scan_log.json` engancha **0 veces**. No aporta
> mejora medible en DD/CVaR/yield porque nunca reduce nada; se queda como
> opt-in para carteras con varias señales correlacionadas del mismo partido.

## Qué hace

`edgebet/cli/scan_signals.py::_apply_correlation_cap`:

1. Convierte las señales a `BetSignal` (1X2 + AH + O/U).
2. `compute_correlation_matrix`: correlación 0,7 entre señales con el mismo
   `correlation_id` (mismo partido); 0 entre partidos distintos.
3. `joint_exposure`: `exposure = sᵀ C s`. Si supera el 15 % del bankroll,
   reduce **todos** los stakes por el mismo factor.

No modela correlación entre partidos distintos de la misma jornada: eso lo
hace el Monte Carlo de `portfolio_var_cvar` (ρ = 0,10), no este cap.

## Medición sobre datos reales

> [!note] Snapshot
> Las cifras son el snapshot commitido en `reports/correlation_cap_impact.json`
> (2026-11-19). `reports/scan_log.json` es estado runtime y cambia con cada
> escaneo; el experimento se puede re-ejecutar, pero el doc cita el snapshot.

Replay de `reports/scan_log.json` (34 grupos de escaneo, 976 señales, 47 con
stake > 0, 195,25 € de stake) con bankroll 1.000 € y `EDGEBET_CORR_CAP=1`:

| Métrica | Cap off | Cap on |
|---|---:|---:|
| Grupos con reducción | — | **0 / 34** |
| Stake total | 195,25 € | 195,25 € |
| Stake máximo por señal | 8,17 € (0,82 %) | 8,17 € |

Con stakes de 0,8 % y una señal por partido, `sᵀ C s` se queda muy por debajo
del 15 %: el cap no engancha. Por tanto DD máximo, CVaR95 y yield son
**idénticos** con cap on y off en el histórico disponible.

## AH

Las señales AH entran en el cap: mismo `partido` y `mercado` propio. Test de
regresión en `tests/test_scan_correlation_cap.py` con una señal 1X2 y una AH
del mismo partido. Si en el futuro el scan emite 1X2 + AH para el mismo
partido con stakes altos, el cap sí reduce ambas.

## Prueba de estrés

Dos señales del mismo partido con 50 € cada una y bankroll **100 €**:
`s = 0,5` por señal, `sᵀCs = 0,5² + 0,5² + 2·0,7·0,5·0,5 = 0,85`. El umbral
del motor no es 0,15 sino `0,15² = 0,0225` (la exposición está en fracción²),
así que `factor = sqrt(0,0225/0,85) = 0,163` → ~8,13 € por señal. Así se
prueba que la reducción se aplica a las dos señales (el bug FIX-002 hacía que
el factor se calculara y no se usara).

## Decisión

- Mantener el cap **opt-in** (`EDGEBET_CORR_CAP=0` por defecto).
- No conectarlo: no hay evidencia de que reduzca DD/CVaR en las señales
  actuales porque no se activa.
- Revisar si el scan empieza a emitir carteras con varias señales del mismo
  partido o si se sube el stake máximo por señal.

## Enlaces

- `edgebet/cli/scan_signals.py` · `edgebet/risk/portfolio_engine.py`
- `tests/test_scan_correlation_cap.py`
- Ticket `SIZING-004`
