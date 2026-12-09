# QUANT-020 — Automated Research Engine

- **Ticket GEAS:** `d167ff4c-4f89-4b9e-a6cb-7dba95823300`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Un pipeline reproducible acelera la investigación y reduce errores manuales.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

`experiments/`, `reports/` y `docs/` ya existen; el motor es infraestructura, no una señal.

## Decisión

**NO_APLICA / infra_existente.** La infraestructura de experimentos ya existe; no hay señal que conectar.
**Impacto: no aplica** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-020.md`
- `docs/quant_000_diagnostico.md` (matriz)
