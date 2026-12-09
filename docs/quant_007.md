# QUANT-007 — xG Generation and Conversion Model

- **Ticket GEAS:** `56fd1c4c-ac89-49b0-bfc2-c629b5e3640c`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

xG→goles con conversión por equipo mejora el baseline de goles.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

xG Understat y goles; `edgebet/models/xg_skellam.py` ya existe. Falta medir Brier/log-loss OOS vs baseline.

## Decisión

**BLOQUEADO / xg_conversion_sin_medir.** Xg_skellam existe, pero no se ha medido como challenger.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-007.md`
- `docs/quant_000_diagnostico.md` (matriz)
