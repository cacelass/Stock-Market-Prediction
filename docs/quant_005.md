# QUANT-005 — Bayesian Parameter Uncertainty

- **Ticket GEAS:** `52a5b8cd-53c3-4033-99b1-003a388a93f3`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Incorporar la incertidumbre de parámetros mejora calibración y sizing frente a plug-in.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

OOF por folds y `edgebet/risk/probability_lower_bound.py`; requiere comparar crecimiento/drawdown OOS.

## Decisión

**BLOQUEADO / uncertainty_sin_medir.** Hay una implementación parcial, pero no se ha medido oos.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-005.md`
- `docs/quant_000_diagnostico.md` (matriz)
