# QUANT-012 — Edge Decay and Execution

- **Ticket GEAS:** `62f0012b-9c91-4ed9-8686-be9a00a1aa73`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

El edge decae entre la señal y la ejecución; medirlo mejora el timing.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Timestamps de señal, cuota aceptada y cierre; `accepted_odds` no existe en el libro.

## Decisión

**NO_DATA / no_execution_data.** Sin accepted_odds ni timestamps de ejecución.
**Impacto: no aplica** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-012.md`
- `docs/quant_000_diagnostico.md` (matriz)
