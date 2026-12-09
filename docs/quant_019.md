# QUANT-019 — Causality and Value of Information

- **Ticket GEAS:** `536f0111-5594-46d4-bd8e-f5f4990df147`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Solo las features con valor causal/informativo predicen OOS.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Features, intervenciones y folds; no hay diseño causal implementado.

## Decisión

**BLOQUEADO / causalidad_sin_diseno.** No hay diseño causal ni intervenciones.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-019.md`
- `docs/quant_000_diagnostico.md` (matriz)
