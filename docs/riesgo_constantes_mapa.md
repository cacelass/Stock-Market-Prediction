# Mapa de constantes de gestión de riesgo (RISK-006)

Fecha: 2026-09-15
Estado: alineado tras RISK-006

## Configuración de producción (usada por make scan)

El scan usa la cascada `edgebet/cli/scan.py` → `_select_optimal_and_manage_risk`
(`edgebet/cli/scan_signals.py`) → `apply_risk_management` y
`kelly_with_drawdown_limit` (`edgebet/tracking/bankroll.py`) → `kelly_pct_conservative`
(`edgebet/betting/ev_calculator.py`).

| Constante | Valor | Módulo fuente | Uso en producción |
|---|---|---|---|
| `KELLY_FRACTION` | 0.10 | `edgebet/risk/kelly.py` | Backtest/walk-forward (`apply_kelly_to_bets`), NO en scan |
| `MAX_STAKE_PCT` | 0.03 | `edgebet/risk/kelly.py` | Backtest; cap de stake |
| `MIN_STAKE_PCT` | 0.005 | `edgebet/risk/kelly.py` | Backtest; mín stake |
| `MAX_EXPOSURE_PCT` | 0.15 | `edgebet/risk/kelly.py` | Portfolio cap del backtest |
| `DD_WARN` | 0.15 | `edgebet/tracking/bankroll.py` | **Scan: reduce kelly con drawdown** |
| `DD_HALT` | 0.25 | `edgebet/tracking/bankroll.py` | **Scan: stake=0 (pausa automática)** |
| `MAX_STAKE_PCT` (bankroll) | 0.03 | `edgebet/tracking/bankroll.py` | Scan (portfolio cap 15% exposure) |
| `MIN_STAKE_EUR` | 1.0 | `edgebet/tracking/bankroll.py` | Scan: suelo absoluto de stake |
| `KellyConfig.fraction` | 0.10 | `edgebet/betting/kelly_quarter.py` | Helpers `kl_*` en scan (no sizing directo) |
| `KellyConfig.max_stake_pct` | 0.03 | `edgebet/betting/kelly_quarter.py` | Helpers AH (`asian_handicap.py`) |
| `KellyConfig.max_exposure_pct` | 0.15 | `edgebet/betting/kelly_quarter.py` | Helpers AH |
| `KellyConfig.drawdown_halt_pct` | 0.25 | `edgebet/betting/kelly_quarter.py` | Documental; la fuente operativa es `DD_HALT` |
| `TRUSTED_EDGE_CAP` | 0.15 | `edgebet/betting/kelly_quarter.py` | Edge declaration cap para sizing (`calculate_kelly_bet`) |
| `kelly_ev_fraction` | 0.10 | `reports/edge_config.json` (`ev_calculator`) | Config dynamic: fracción Kelly por liga/modelo |
| `max_stake_pct` (config) | 0.03 | `reports/edge_config.json` | Config dynamic: cap stake |

## Divergencias encontradas y resolución

1. `KellyConfig.drawdown_halt_pct` era 0.20 mientras `DD_HALT` (producción scan)
   es 0.25. La constante estaba declarada pero **no se consumía** en
   `kelly_quarter.py` (ningún flujo de sizing la usaba). Se alineó a 0.25 para
   que la política documentada coincida con el halt operativo real. Sin cambio
   de comportamiento en producción (ningún path de scan pasa por ese campo).
2. `risk/kelly.py` define sus propias constantes (`KELLY_FRACTION`,
   `MAX_STAKE_PCT`, `MAX_EXPOSURE_PCT`) con los mismos valores que los de
   `bankroll.py`/`KellyConfig`. Es una duplicación de valores pero todos
   coinciden; se documenta como fuente canónica para backtest, no hay
   divergencia numérica pendiente.

## Guard de regresión

`tests/test_risk_constants_alignment.py` comprueba:
- `KellyConfig.drawdown_halt_pct == DD_HALT` (0.25)
- `KellyConfig.fraction == KELLY_FRACTION` (0.10)
- `KellyConfig.max_stake_pct == MAX_STAKE_PCT` (0.03)
- `KellyConfig.max_exposure_pct == MAX_EXPOSURE_PCT` (0.15)

Si alguien cambia una constante de producción sin alinear el resto, el test
falla y la divergencia vuelve a ser visible.