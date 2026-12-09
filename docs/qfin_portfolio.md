# QFIN cartera y riesgo — verificación

> Papers de cartera/riesgo del corpus QFIN. Se contrasta la implementación
> existente, no se añade código nuevo. Decisión: no conectar nada que no
> demuestre mejora OOS.

| Ticket | Paper | Estado | Evidencia | Decisión |
|---|---|---|---|---|
| QFIN-041 | Markowitz (1952) | **implementado, sin OOS vs Kelly** | `risk/portfolio.py`: `optimal_portfolio`, `efficient_frontier`, `_neg_sharpe`; `tests/test_portfolio.py` → 16 passed | **Bloqueado**: herramienta disponible, pero no hay experimento OOS Markowitz vs Kelly; no se usa para staking |
| QFIN-042 | Kelly (1956) | **implementado y conectado** | `risk/kelly.py`; `tests/test_kelly_risk_constrained.py` → 28 passed; `betting/ev_calculator.py` | Conectado al sizing; no cambia Brier/CLV |
| QFIN-045 | Thorp / Kelly fraccional | **duplicado de QFIN-052** | Título/URL no coinciden: el PDF es el paper de Thorp 2007, ya en QFIN-052 | **Bloqueado como duplicado**; no se implementa dos veces |
| QFIN-046 | Risk-constrained Kelly (Busseti et al.) | **implementado, no conectado** | `betting/risk_constrained_kelly.py` (`risk_constrained_kelly`, `cvar95`); 7 passed; evaluación 1.628 apuestas en `docs/risk_constrained_kelly.md` | No domina al Kelly actual + halt; no se conecta |
| QFIN-047 | Kelly práctico: crecimiento/nº trades/rebalanceo | **no aplicable** | El rebalanceo de una cartera de acciones no mapea a apuestas discretas; no hay métrica de turnover | **Bloqueado**: no aplicable al pipeline actual |
| QFIN-048 | CVaR (Rockafellar-Uryasev) | **implementado** | `cvar95` en `betting/risk_constrained_kelly.py`; 7 tests; `cvar95_return/pnl` en backtest; en `risk_summary` la clave es `cvar_95` | Se reporta como métrica de riesgo; no como filtro automático |

## C6: commit por ticket

La regla "un commit por ticket" aplica a **implementaciones**. Estos seis
tickets son verificación de código ya existente; el lote va en un commit de
verificación (`642ed963`) y se exime C6, documentado aquí y en
`docs/papers/README.md`.

## Notas

- Markowitz: `optimal_portfolio` resuelve media-varianza; `allocate_stakes`
  existe, pero el staking de producción usa Kelly. No hay evidencia de que
  Markowitz mejore el crecimiento geométrico.
- QFIN-047 es el único con un hueco real: no se ha medido la frecuencia de
  rebalanceo ni el coste de transacción. Se puede cubrir con `EVAL-006`/SIZING.
- RCK y CVaR comparten módulo; la diferencia es el uso: RCK optimiza, CVaR
  reporta.

## Enlaces

- `docs/risk_constrained_kelly.md`
- `docs/sizing_grid.md`
- `docs/papers/registry_qfin.json` (QFIN-041/042/045/046/047/048)
