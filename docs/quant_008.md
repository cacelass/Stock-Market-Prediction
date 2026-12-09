# QUANT-008 — False Edge Detector

- **Ticket GEAS:** `69d03093-85e8-475b-bffe-f5cee4c01aeb`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Un clasificador de edges falsos filtra señales sin destruir el CLV de las buenas.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Señales históricas con resultado y cierre; n insuficiente para entrenar/validar con garantías.

## Decisión

**BLOQUEADO / false_edge_sin_etiquetas.** Faltan etiquetas históricas suficientes de edge falso.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-008.md`
- `docs/quant_000_diagnostico.md` (matriz)
