# QUANT-018 — Adversarial Robustness

- **Ticket GEAS:** `23b54176-e9ce-48cf-a3df-058a44e55018`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

La decisión de apuesta es estable ante perturbaciones pequeñas de cuotas.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Cuotas sintéticas y modelo servido; requiere test de sensibilidad y umbral de cambio.

## Decisión

**BLOQUEADO / adversarial_sin_medir.** No se ha medido la robustez adversarial del scan.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-018.md`
- `docs/quant_000_diagnostico.md` (matriz)
