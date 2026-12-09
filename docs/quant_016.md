# QUANT-016 — Information Value and Feature Redundancy

- **Ticket GEAS:** `c8422d03-c622-4486-a6e8-53b0631d8de9`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Eliminar features redundantes mejora estabilidad sin perder Brier.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Features OOF, correlaciones y selector elasticnet; requiere medir subconjuntos walk-forward.

## Decisión

**BLOQUEADO / redundancy_sin_medir.** No se ha medido un subconjunto reducido oos.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-016.md`
- `docs/quant_000_diagnostico.md` (matriz)
