# Control dinámico del bankroll: drawdown y exposición (RISK-012)

> [!warning] Estado
> **Medido y documentado, no cerrado como RISK-012 completo.** Los frenos de
> drawdown + cap de exposición que ya están en el scan reducen el drawdown
> máximo de **68–90 % a 26–27 %** y la prob_ruin de **51–95 % a 31–64 %**.
> El ROI mejora en 3/4 ligas, pero en Premier empeora (−7,45 % → −33,25 %):
> el freno es control de riesgo, no un optimizador de retorno. `circuit_breakers`,
> `risk_of_ruin` y `change_point` **no están integrados**; se propone
> `RISK-014`. No se conecta nada nuevo.

## Qué se midió

`experiments/drawdown_regime.py` sobre los mismos picks que SIZING-006
(Kelly 0,12, cap 3 %, OOF y cuotas de cierre, sin filtro de zonas):

- **base**: stake = 0,12 × Kelly, sin frenos.
- **dd_exposure**: replica `scan_signals._select_optimal_and_manage_risk`:
  - drawdown < 5 % → ×1,00; 5–15 % → ×0,75; 15–25 % → ×max(0,5; 1 − (dd−0,15)/0,10).
  - ≥ 25 % → halt con **cooldown de 30 días**; al reanudar, referencia de
    drawdown reiniciada en el bankroll actual y stake ×0,5 (no halt terminal).
  - cap de exposición total: suma de stakes de la jornada ≤ 15 % del bankroll.

Peak actualizado **por apuesta** (igual que SIZING-006 y `BankrollTracker`).
Block bootstrap por jornada (1.000 remuestreos), reaplicando los frenos.
`prob_ruin` = bankroll ≤ 50 % del inicial.

## Resultados

| Liga | Política | ROI | DD máx | CVaR95 € | prob_ruin | Apuestas |
|---|---|---:|---:|---:|---:|---:|
| LaLiga | base | −85,27 % | 90,12 % | −16,40 | 94,6 % | 3.636 |
| LaLiga | **dd+exposure** | **−66,42 %** | **25,58 %** | **−12,54** | **64,1 %** | 3.073 |
| LaLiga2 | base | −65,31 % | 73,52 % | −11,26 | 81,0 % | 4.027 |
| LaLiga2 | **dd+exposure** | **−47,02 %** | **26,14 %** | **−10,79** | **35,6 %** | 3.644 |
| Bundesliga | base | −60,31 % | 73,22 % | −21,03 | 80,2 % | 3.048 |
| Bundesliga | **dd+exposure** | **−36,56 %** | **27,09 %** | **−20,01** | **34,4 %** | 2.633 |
| Premier | base | −7,45 % | 68,51 % | −26,58 | 50,8 % | 3.318 |
| Premier | **dd+exposure** | **−33,25 %** | **25,97 %** | **−21,11** | **31,1 %** | 2.989 |

## Lectura

1. **El drawdown es el agujero**: sin frenos, el bankroll se hunde un 68–90 %
   y la mitad o más de las trayectorias bootstrap tocan el −50 %. Con frenos,
   el DD se queda en 26–27 %.
2. **La ruina baja pero no desaparece** (31–64 %): el modelo no tiene edge
   (EVAL-003); los frenos conservan capital, no convierten pérdidas en
   ganancias. El ROI mejora en 3/4 (LaLiga, LaLiga2, Bundesliga); en Premier
   empeora porque el freno recorta una racha que sin él era menos mala.
3. **El cooldown importa**: un halt terminal dejaba de apostar para siempre y
   hacía incomparable el ROI. Con cooldown de 30 días y reset de referencia,
   se reanuda al 0,5× y la comparación es válida.
4. **El cap de exposición y el halt del 25 % son los que más aportan**; el
   factor 0,75 de 5–15 % suaviza la transición. `drawdown_stake_multiplier`
   es ahora una función pura y monótona: antes, a 15 % devolvía 1,00 (subía
   el stake al entrar en la zona de riesgo). No se hizo ablación separada de
   cada mecanismo (queda para RISK-014).

## Qué hay integrado y qué no

| Mecanismo | Estado |
|---|---|
| Factor por drawdown (5/15/25 %) + cooldown | En `scan_signals._select_optimal_and_manage_risk` |
| Cap de exposición total 15 % | En la misma función, tras el factor |
| Kill switches (HALT por liga) | `edgebet/monitoring/kill_switches.py`, cableado en scan |
| Detector de régimen (soft) | `edgebet/models/regime_detector.py`, cableado en scan |
| `circuit_breakers` | Módulo disponible; **no cableado** |
| `risk_of_ruin` | Módulo disponible; **no cableado** como gate |
| `change_point` / `drift_classification` | Disponible; **no usado** como freno de stake |

`circuit_breakers`, `risk_of_ruin` y `change_point` no se cablean sin una
ablación propia: el experimento muestra que el freno por drawdown ya captura
la mayor parte del beneficio de DD, y añadir tres mecanismos más sin medirlos
sería complejidad sin evidencia. **`RISK-014`** queda para medirlos y decidir.

## Decisión

- Mantener los frenos actuales de drawdown + exposición.
- No añadir un gate de `risk_of_ruin`, circuit breakers ni change point sin
  medición OOS contra este baseline.
- Repetir este experimento si cambia la fracción de Kelly o el cap del 3 %.

## Enlaces

- `experiments/drawdown_regime.py` · `reports/drawdown_regime.json`
- `edgebet/cli/scan_signals.py` · `edgebet/monitoring/kill_switches.py`
- `docs/kelly_variants.md` (SIZING-006) · Tickets `RISK-012`, `RISK-014`
