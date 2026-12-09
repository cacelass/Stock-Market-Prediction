# QUANT-003 — Bookmaker Information Model

- **Ticket GEAS:** `bbb36d8c-6a1d-4172-9905-770342d3a9b7`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

La identidad de la casa y su margen aportan información sobre el error del modelo y el valor ejecutable.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Cuotas por casa del panel FDCO y OOF de EdgeBet; baseline mercado devigado. Requiere medir por casa y mercado, no asumir que la mejor cuota es la mejor casa.

## Decisión

**BLOQUEADO / bookmaker_sin_medir.** El panel por casa existe, pero no se ha medido contra el mercado.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-003.md`
- `docs/quant_000_diagnostico.md` (matriz)
