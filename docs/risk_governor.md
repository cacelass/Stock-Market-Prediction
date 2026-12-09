# RISK-014 — overlays de riesgo: circuit breaker, ruina y change point

> [!warning] Resultado
> **No se conecta ninguno de los tres overlays.** Sobre 1.549 apuestas
> históricas de 8 ligas, el baseline ya es negativo e insolvente (ROI
> −7,76 %, bankroll final −961,7 sobre 1.000, ruina 100 %). El circuit
> breaker empeora el ROI (−8,11 %) y no evita la ruina; el gate de ruina
> reduce el stake pero tampoco la evita (−9,87 % de ROI); el change point
> no dispara **ninguna** alarma en las 8 series de Brier. El combinado
> termina positivo solo porque deja de apostar 709 de las 1.549 apuestas,
> no porque añada edge (ROI −10,06 %; la ruina bootstrap baja al 31,2 %,
> pero el ROI es 2,3 pp peor que el baseline).

## Qué se midió

`experiments/risk_governor_ablation.py` aplica cada overlay como
multiplicador de stake sobre los **mismos picks y el mismo stake histórico**
(ceteris paribus), de forma causal: el resultado de la apuesta `i` solo
actualiza el estado para `i+1`. No se resimula el Kelly dependiente del
bankroll; es un primer filtro de valor.

- **Circuit breaker**: `CircuitBreakerEngine.check_abnormal_losses` sobre la
  ventana de 10 resultados por liga; si el win rate cae por debajo del
  esperado por el modelo menos 0,30, se pausan 20 apuestas.
- **Risk of ruin**: bootstrap rodante de los últimos 200 retornos por unidad
  (500 simulaciones × 100 apuestas); si P(ruina) > 10 %, se reduce el stake
  al 50 % durante 20 apuestas.
- **Change point**: CUSUM de dos colas sobre la serie de Brier por liga
  (`baseline_size=50`, `drift=0,75`, `threshold=8`); si detecta un cambio a
  peor, reduce el stake al 50 % durante 20 apuestas.

## Resultado

| Variante | n apostadas | ROI | Bankroll final | MaxDD | CVaR 5 % | P(ruina)* | Disparos |
|---|---:|---:|---:|---:|---:|---:|---|
| baseline | 1.549 | −0,0776 | −961,7 | 1,9081 | −0,0279 | 1,000 | — |
| circuit_breaker | 840 | −0,0811 | −201,4 | 1,2993 | −0,0279 | 1,000 | cb=38 |
| risk_of_ruin | 1.549 | −0,0987 | −441,8 | 1,4199 | −0,0279 | 1,000 | ruin=68 |
| change_point | 1.549 | −0,0776 | −961,7 | 1,9081 | −0,0279 | 1,000 | cp=0 |
| combined | 840 | −0,1006 | +97,3 | 0,9764 | −0,0279 | 0,312 | cb=38, ruin=68 |

\* P(ruina) = probabilidad bootstrap de terminar por debajo del 50 % del
bankroll inicial, con retornos relativos al bankroll y el multiplicador
aplicado (500×100, semilla fija).

Lectura:

- **Circuit breaker**: pausa 709 apuestas (46 %) y mejora el bankroll final
  en términos absolutos, pero **empeora el ROI** y la ruina sigue al 100 %.
  No es una mejora neta: evita exposición a una estrategia negativa, no
  añade información.
- **Risk of ruin**: reduce el stake 68 veces, pero el ROI empeora y la ruina
  sigue al 100 %. El bootstrap i.i.d. sobre retornos negativos no distingue
  una racha de un cambio de régimen.
- **Change point**: 0 alarmas en las 8 ligas con los parámetros de
  producción. La serie de Brier es demasiado estable en esta muestra; el
  control queda inerte y no se puede validar.
- **Combinado**: termina con bankroll positivo solo porque apuesta 709
  apuestas menos. La ruina bootstrap baja al 31,2 %, pero el ROI es el peor
  de las cinco variantes (−10,06 %), así que no cumple la regla de ROI.

## Decisión

- **No se activa nada por defecto**: ni circuit breaker, ni gate de ruina, ni
  change point. El cableado existe **opt-in** en `edgebet/risk/governor.py`:
  `EDGEBET_RISK_GOVERNOR=1` activa el gobernador en `_save_scan_signals`, con
  estado por liga en `reports/risk_governor_state.json` y reset manual con
  `python -m edgebet.risk.governor --reset --league all`. Sin el flag es un
  no-op.
- El estado por liga y el reset están testeados (`tests/test_risk_governor.py`)
  y el flag queda apagado porque la ablación no justifica conectarlo.
- La regla de conexión era: `prob_ruin < 0,5`, bankroll final positivo, ROI
  no peor que baseline −0,002 y alguna métrica de riesgo mejor, con al menos
  el 20 % de las apuestas. Ninguna variante la cumple.
- El código de los tres mecanismos sigue disponible
  (`edgebet/risk/circuit_breakers.py`, `edgebet/monitoring/change_point.py`,
  `edgebet/risk/risk_of_ruin.py`) y el experimento es reproducible. Si en el
  futuro el modelo tiene edge positivo OOS, se reevalúa con datos OOS y una
  resimulación completa del bankroll.

## Cableado opt-in

- `EDGEBET_RISK_GOVERNOR=1`: `_save_scan_signals` multiplica el stake de cada
  señal por la decisión del gobernador (0, 0,5 o 1) y deja
  `_governor_multiplier`/`_governor_reason` en la señal.
- Estado por liga: `reports/risk_governor_state.json` (pausa, medio stake,
  último evento, reset manual).
- Reset: `python -m edgebet.risk.governor --reset --league all` (o una liga).
- Sin el flag, `apply_governor_to_signals` devuelve las señales sin cambios.

## Limitaciones

- **In-sample**: 1.549 apuestas históricas; no es una validación OOS.
- **Stake histórico fijo**: no se resimula el Kelly dependiente del bankroll;
  los overlays solo multiplican el stake existente.
- **Bootstrap i.i.d.**: ignora correlación entre apuestas y cambios de
  régimen; la ruina estimada es pesimista.
- **Baseline negativo e insolvente**: cualquier overlay que reduzca
  exposición "mejora" el bankroll absoluto sin aportar edge. La decisión
  correcta es no conectar, no elegir el overlay que menos pierde.
- El Brier se deriva de `ev/odds` del historial (`p_model = (ev+1)/odds`), no
  de las probabilidades calibradas originales.

## Enlaces

- `experiments/risk_governor_ablation.py`
- `reports/risk_governor_ablation.json` · `reports/risk_governor_ablation.md`
- `tests/test_risk_governor_ablation.py`
- Tickets `RISK-012` (bloqueado) y `RISK-014`
