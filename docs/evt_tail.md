---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - evt
  - tail
  - riesgo
---

# EVT y cola de pérdidas (QFIN-081)

> [!warning] Resultado
> El módulo EVT funciona con datos continuos (test sintético), pero **no es
> aplicable a los retornos por apuesta AH OOF**: son discretos (1,0 pérdida
> completa, 0,5 media pérdida). La GPD es continua y no encuentra excesos
> válidos. No se conecta.

## Módulo

`edgebet/risk/evt.py`:

- `fit_evt(losses, q=0.95, threshold_q=0.90)`.
- Ajusta Generalized Pareto a los excesos sobre el umbral.
- Devuelve `xi`, `beta`, `var_q`, `es_q`.
- Tests en `tests/test_risk_of_ruin.py` (31 passed en total).

## Por qué no aplica a AH OOF

`reports/ah_oof_*.json`: 10.057 retornos, 3.522 pérdidas. El VaR empírico al
95 % y 99 % es **1,0** (pérdida completa), con una masa enorme en 1,0 y 0,5.
La GPD asume una cola continua; con esa masa discreta, `x > u` no tiene
excesos suficientes y el ajuste devuelve `None`.

## Dónde sí aplicaría

- **P&L diario del portfolio** (continuo, con stakes variables): requiere ≥50
  días de P&L liquidado; hoy no hay esa serie.
- **Pérdidas de una estrategia con stake continuo** (p.ej. Kelly fraccionado
  sobre bankroll), no retornos por unidad.

## Decisión

- Módulo implementado y testeado con datos sintéticos.
- En apuestas discretas, **no aplica**; documentado.
- No se conecta. Candidato para cuando exista P&L diario continuo.

## Enlaces

- `edgebet/risk/evt.py` · `experiments/evt_tail.py` · `reports/evt_tail.json`
- `docs/papers/registry_qfin.json` (QFIN-081; relacionados 082/085/087/088)
- `edgebet/risk/risk_of_ruin.py`
