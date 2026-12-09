# Métricas de riesgo: VaR, CVaR y sus dos nombres (RISK-013)

> [!info] Decisión
> `cvar95` (RCK/backtest) y `cvar_95` (Monte Carlo de cartera) miden **lo
> mismo**: la media de la cola izquierda del P&L al 95 %. Se unifica el
> cálculo en `edgebet/betting/risk_constrained_kelly.py` (`var95`/`cvar95`) y
> `portfolio_var_cvar` los reutiliza. No cambia ningún número de producción:
> la equivalencia es exacta sobre la misma muestra.

## Las dos funciones

| Nombre | Dónde vive | Qué recibe | Qué devuelve |
|---|---|---|---|
| `cvar95(pnl, level=0.95)` | `betting/risk_constrained_kelly.py` | muestra de P&L (€ o retornos) | media de la cola ≤ cuantil 5 % |
| `cvar_95` | `tracking/bankroll.py` → `portfolio_var_cvar` | P&L simulado de la cartera | el mismo estadístico, en € |
| `cvar95_return` / `cvar95_pnl` | `backtest/backtest_engine.py` | P&L empírico del backtest | retorno (%) y € por apuesta |

`var95` es el cuantil 5 %; `cvar95` es la media de los valores que caen por
debajo de ese cuantil. Ambos usan `level=0.95` (cola del 5 %).

## Por qué hay dos nombres

- `cvar_95` es el nombre que ya consumía el `risk_summary` del scan
  (`scan_signals.py`, `scan_display.py`) y el tracker de bankroll.
- `cvar95` es el nombre que usaba el motor de backtest y el Kelly con
  restricción de riesgo (RCK).

No eran dos definiciones distintas: eran dos implementaciones del mismo
estadístico. La diferencia real está en **qué distribución** se evalúa:

1. **`portfolio_var_cvar` (scan)**: Monte Carlo de las señales activas.
   Modela exclusión mutua dentro del mismo partido (1X2) y un factor común
   de jornada/liga (ρ = 0,10) entre partidos del mismo día.
2. **`cvar95` (backtest)**: distribución empírica de los P&L del backtest,
   sin supuestos de correlación más allá de los del propio backtest.

Esa diferencia es de **estimador**, no de definición. Por eso se documenta y
no se fuerza una a calcular lo de la otra.

## Implementación

```python
from edgebet.betting.risk_constrained_kelly import var95, cvar95

q = var95(pnl, level=0.95)   # cuantil 5 %
c = cvar95(pnl, level=0.95)  # media de la cola
```

`portfolio_var_cvar` usa esas dos funciones sobre `pnl_total`; el resultado
es idéntico al cálculo inline anterior (test de equivalencia de RISK-013).

## Tests

- Equivalencia `cvar95` ↔ media manual de la cola (varias n y distribuciones).
- `var95` ↔ `np.quantile(x, 1-level)`.
- `portfolio_var_cvar` sigue siendo determinista con semilla fija y
  `cvar_95 ≤ var_95`.
