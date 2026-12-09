# QUANT-013 — Alternative Probability Distributions

- **Ticket GEAS:** `b23367d6-ff0c-4a52-af5f-30d3daeebc2a`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Distribuciones alternativas (negativo binomial, compuesta) mejoran la cola de goles.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Goles por equipo y folds; requiere challenger OOS vs Poisson/bivariado.

## Decisión

**BLOQUEADO / alt_dist_sin_medir.** No se ha medido una distribución alternativa oos.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-013.md`
- `docs/quant_000_diagnostico.md` (matriz)
