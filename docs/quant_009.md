# QUANT-009 — Portfolio Optimization

- **Ticket GEAS:** `bd69f602-e538-4063-ab0a-c83804a3da45`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Kelly multivariable con correlación mejora el crecimiento ajustado por riesgo.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Señales, correlación entre mercados y `edgebet/risk/portfolio_engine.py`; requiere backtest OOS de cartera.

## Decisión

**BLOQUEADO / portfolio_sin_medir.** El motor existe, pero no se ha medido oos contra kelly simple.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-009.md`
- `docs/quant_000_diagnostico.md` (matriz)
