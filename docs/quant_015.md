# QUANT-015 — Match State and Conditional Probabilities

- **Ticket GEAS:** `92dc3adc-2a6a-4f72-9c38-4a4f873abdb8`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

El estado del partido (marcador, minuto) mejora las probabilidades in-play.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Eventos in-play minuto a minuto; EdgeBet no los ingiere.

## Decisión

**NO_DATA / no_inplay_state.** Sin datos de estado in-play.
**Impacto: no aplica** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-015.md`
- `docs/quant_000_diagnostico.md` (matriz)
