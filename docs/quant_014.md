# QUANT-014 — Feature Value Decay

- **Ticket GEAS:** `370679bf-2bf3-4a5f-ae40-82487099ff58`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

El valor de las features decae con el tiempo y debe ponderarse por antigüedad.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Features y OOF temporal; requiere medir importancia/decay y validar walk-forward.

## Decisión

**BLOQUEADO / feature_decay_sin_medir.** No se ha medido el decay de features oos.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-014.md`
- `docs/quant_000_diagnostico.md` (matriz)
