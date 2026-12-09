# QUANT-010 — Regime Change Detection

- **Ticket GEAS:** `11df37da-5499-4c63-bcfe-35299494638a`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Detectar cambios de régimen antes de que caiga el CLV/Brier reduce drawdown.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Series de CLV/Brier y docs/adaptive_drift.md; requiere un detector y validación temporal.

## Decisión

**BLOQUEADO / regime_sin_medir.** Hay monitorización, pero no un detector de régimen medido.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-010.md`
- `docs/quant_000_diagnostico.md` (matriz)
