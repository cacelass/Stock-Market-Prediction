# QUANT-017 — Meta-Model Selection

- **Ticket GEAS:** `ee87b381-8e51-4cd4-b701-50ab79ca0fbb`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Un meta-modelo elige el mejor modelo por liga/zona y bate al modelo único.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

OOF de varios modelos y folds; requiere stacking con validación temporal.

## Decisión

**BLOQUEADO / meta_model_sin_medir.** No hay meta-modelo medido oos.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-017.md`
- `docs/quant_000_diagnostico.md` (matriz)
