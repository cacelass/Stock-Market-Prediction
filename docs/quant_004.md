# QUANT-004 — Joint Scoreline Distribution

- **Ticket GEAS:** `aa9cea23-08d6-41e7-a217-00eb22285f37`
- **Fecha:** 2026-11-23
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis

Un modelo conjunto de marcadores (bivariado) mejora 1X2/AH/O-U frente a Poisson independiente.

**Baseline:** mercado/modelo actual. **Refutación:** si el challenger no mejora
Brier/log-loss/CLV OOS, o si la mejora desaparece al cambiar la ventana, no
aporta y no se conecta.

## Datos y baseline

Goles por partido y cuotas; `edgebet/models/bivariate_poisson.py` ya compara AIC bivariate vs independiente. Falta challenger OOS con Brier/log-loss.

## Decisión

**BLOQUEADO / joint_scoreline_sin_medir.** El bivariado existe, pero no se ha medido como challenger oos.
**Impacto: no medible** — no se conecta ningún cambio al pipeline.

## Enlaces

- `docs/cierres/QUANT-004.md`
- `docs/quant_000_diagnostico.md` (matriz)
