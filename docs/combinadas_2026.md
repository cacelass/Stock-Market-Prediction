---
type: referencia
status: active
created: 2026-11-17
tags:
  - edgebet
  - combinadas
  - calibracion
  - evaluacion
---

# Combinadas y calibración de la cola (2026-11-17)

> [!danger] Decisión
> **Las combinadas no se conectan.** El motor existe y está testeado, pero la
> evidencia OOS no justifica usarlo: componen el margen de la casa (4,7–8,3 %)
> y amplifican la sobreconfianza del modelo (+5 a +9 pp en la cola). Se quedan
> como análisis.

## Qué se construyó

`edgebet/betting/combos.py`:

- `Leg`, `Combo`, `ComboConfig`.
- `combo_probability` (independencia + haircut de correlación).
- `combo_odds`, `combo_ev`, `combo_kelly`, `combo_margin`.
- `build_combos` (2–3 patas, sin repetir evento), `rank_combos`.
- `settle_combo` (pata anulada = cuota 1,0; se recalcula).
- `required_edge` y `line_type` (política por línea AH, opt-in).

Tests: `tests/test_combos.py` (10).

## Experimento

- Datos: `reports/oof_preds_<liga>.parquet` (OOF, cuotas de **cierre**).
- Selección: mejor resultado por partido con `EV ≥ 0,02` y `p_model > p_fair`.
- Staking: 10 € fijos por apuesta (1000 € inicial), para comparar ROI.
- Combinadas: por fecha, las 3 mejores señales de partidos distintos; 2 y 3
  patas.
- Reproducible: `uv run python experiments/combo_eval.py --leagues ...`.

## Resultados

| Liga | Señales | Simple ROI | 2 patas ROI | 3 patas ROI | Margen 2/3 |
|---|---:|---:|---:|---:|---:|
| LaLiga | 4.156 | −3,48 % | +6,45 % | −0,60 % | 4,8 / 7,1 % |
| LaLiga2 | 4.954 | −7,51 % | −11,30 % | −31,48 % | 5,7 / 8,3 % |
| Bundesliga | 3.385 | +0,94 % | −3,94 % | +16,72 % | 4,9 / 7,3 % |
| Premier | 3.988 | −0,39 % | +14,85 % | +34,78 % | 4,7 / 7,0 % |

**No es evidencia de edge.** El signo cambia por liga y el ROI de 3 patas pasa
de −31 % a +35 % con la misma metodología. Es exactamente el patrón que
Winkelmann et al. (2023) advierten: muestras y selección producen
ineficiencias aparentes.

## El diagnóstico real: sobreconfianza en la cola

Para cada selección se compara `p_model` con la frecuencia observada:

| Liga | EV ≥ 0,02 | EV ≥ 0,05 | EV ≥ 0,10 | EV ≥ 0,20 |
|---|---:|---:|---:|---:|
| LaLiga | +6,0 pp | +6,2 pp | +7,1 pp | **+9,1 pp** |
| LaLiga2 | +5,3 pp | +6,2 pp | +7,3 pp | +7,3 pp |

Cuanto más “edge” pide el filtro, **más sobreconfiado** está el modelo y peor
es el ROI. Eso invalida la intuición de “subir el umbral para apostar solo a
lo mejor”: subir el umbral selecciona la cola donde el modelo miente más.

## ¿Se arregla con recalibración?

`experiments/tail_calibration.py`: split temporal 70/30, isotónica y shrink
fijo sobre la probabilidad de la selección.

| Liga | Raw ROI | Shrink ROI | Isotónica ROI |
|---|---:|---:|---:|
| LaLiga | −1,90 % | −12,69 % | +0,32 % |
| LaLiga2 | −8,62 % | +14,90 % | −0,86 % |
| Bundesliga | −2,56 % | −13,70 % | −12,50 % |
| Premier | −4,21 % | +8,81 % | −3,75 % |

Tampoco es estable: la isotónica queda cerca de cero en dos ligas y muy
negativa en otra; el shrink cambia de signo. **No se conecta.**

La **cota inferior** (`edgebet/risk/probability_lower_bound.py`, tabla de
sobreconfianza por bin + Wilson) tampoco estabiliza:

| Liga | Raw ROI | Cota inferior ROI | n cota |
|---|---:|---:|---:|
| LaLiga | −1,90 % | −2,45 % | 83 |
| LaLiga2 | −8,62 % | +18,07 % | 166 |
| Bundesliga | −2,56 % | −23,56 % | 217 |
| Premier | −4,21 % | +5,11 % | 131 |

El signo sigue cambiando por liga y el n es pequeño. Es un diagnóstico, no una
solución: la sobreconfianza de la cola no se arregla con una capa post-hoc.

## SIZING-005: cota inferior en Kelly

`experiments/lower_bound_staking.py`: split 70/30, Kelly 0,10, cap 3 %,
`p_lower` = tabla de sobreconfianza + Wilson (z=1). CLV no medible con cuotas
de cierre.

| Liga | p_model ret / DD | p_lower ret / DD | n model / lower |
|---|---:|---:|---:|
| LaLiga | +12,79 % / 30,7 % | −1,53 % / **6,4 %** | 1053 / 86 |
| LaLiga2 | −21,76 % / 47,0 % | +27,00 % / **4,5 %** | 1555 / 167 |
| Bundesliga | −38,34 % / 54,9 % | −9,20 % / **23,1 %** | 884 / 219 |
| Premier | −0,80 % / 37,1 % | +4,86 % / **5,3 %** | 990 / 133 |

La cota inferior **reduce el drawdown en las 4 ligas** y selecciona 5–10×
menos apuestas. El retorno mejora en **3/4** (LaLiga2, Bundesliga, Premier) y
empeora en 1/4 (LaLiga): no hay evidencia suficiente para conectarla como
estrategia de retorno, pero sí como control de riesgo. **No se conecta**; queda como candidata de `RISK-012`.

## Decisión

1. **Combinadas**: solo análisis. No se añaden a `scan`, no se apuestan.
2. **Umbral de EV**: no subirlo para “mejorar”. Sube la sobreconfianza.
3. **Calibración**: la global (Platt por liga) no basta en la cola. La línea
   correcta es **cota inferior de probabilidad** (conformal/quantile) y
   shrinkage hacia el mercado, no otro calibrador global.
4. **CLV**: sigue siendo el juez. Una combinada con CLV positivo y estable
   sería la única puerta; hoy no la hay.

## Qué haría falta para cambiar la decisión

- Un modelo con **cota inferior** de probabilidad que, aplicada a la cola,
  elimine la sobreconfianza OOS en ≥ 3 ligas.
- CLV positivo y persistente en simples; después, y solo después, probar
  combinadas de 2 patas.
- Capacidad y límites verificados: una combinada de 3 patas con 8 % de margen
  necesita un edge bruto > 8 % solo para empatar.

## Enlaces

- `edgebet/betting/combos.py` · `tests/test_combos.py`
- `experiments/combo_eval.py` · `experiments/tail_calibration.py`
- [[08_ARQUITECTURA/sizing]] · [[08_ARQUITECTURA/calibracion]]
- `docs/forecast_tests.md` · `docs/overfitting.md`
