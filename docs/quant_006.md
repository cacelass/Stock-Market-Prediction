# QUANT-006 — Hierarchical League and Team Model

- **Ticket GEAS:** `a8e563bf-0f7b-4c7c-8016-14be45f59925`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Un jerárquico por liga/equipo mejora ligas con n pequeño al compartir información.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Goles multipaís y folds walk-forward; no hay jerárquico implementado en `edgebet/models/`.

## Decisión

**BLOQUEADO / hierarchical_sin_medir.** No hay modelo jerárquico; requiere challenger oos.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-006.md`
- `docs/quant_000_diagnostico.md` (matriz)
