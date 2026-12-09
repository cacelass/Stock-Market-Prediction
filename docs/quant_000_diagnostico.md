# QUANT-000 — Diagnóstico y matriz de los 20 experimentos

- **Ticket GEAS:** `8344c947-174e-4c84-b858-adaa470c336b`
- **Fecha:** 2026-11-22
- **Alcance:** plan de investigación cuantitativa; no modifica producción.
- **Base medida:** `docs/diag_001_diagnostico.md`, `reports/diag_001.json`,
  `reports/model_benchmark.json` y `docs/cobertura_xg_understat.md`.

## 1. Diagnóstico del estado actual

| Pregunta | Respuesta medida | Fuente |
|---|---|---|
| ¿El modelo bate al mercado? | **No: 0/8 ligas**. ΔBrier/3 entre +0,0012 y +0,0031 (positivo = peor) | `reports/model_benchmark.json` |
| CLV canónico global | **−0,84 %** (IC95 −1,23 % a −0,48 %), n=1.300 | `docs/diag_001_diagnostico.md` |
| Cobertura de cierre | 83,9 % histórico; 0/53 del libro vivo con cierre real | `reports/clv_coverage.json` |
| Calibración | ECE mejora en 6/7 ligas; Brier en 5/7 (empeora Bundesliga y Ligue 1) | `reports/oof_preds_*.parquet` |
| Walk-forward | Parcial: 36/45 folds con `train_end == val_start`, sin purga/embargo global | `reports/train_folds_*.json` |
| xG real | Bundesliga 2014-2025 completo (306/temporada); proxies solo ≤2014 | `docs/cobertura_xg_understat.md` |
| Ejecución | Sin `accepted_odds`, rechazos ni latencia real medible | `reports/scan_log.json` |

**Conclusión:** el cuello de botella no es un modelo más complejo, sino medir
mejor (cierre, walk-forward, ejecución) y encontrar una señal con información
incremental sobre el mercado. Cualquier experimento que no declare baseline y
criterio de refutación antes de mirar el resultado se considera no concluyente.

## 2. Matriz de los 20 experimentos

| ID | Experimento | Hipótesis | Datos necesarios | ¿Disponible? | Prioridad |
|---|---|---|---|---|---|
| QUANT-001 | Market Residual Learning | El residuo modelo−mercado contiene señal corregible | OOF + cierre por lado | Parcial (cierre 83,9 %) | P1 |
| QUANT-002 | Odds Movement Engine | El movimiento apertura→cierre predice el lado con valor | `odds_history/*.jsonl` + cierre | Sí, cobertura variable | P1 |
| QUANT-003 | Bookmaker Information Model | La identidad de la casa aporta información sobre el error | Cuotas por casa | Sí (panel FDCO) | P2 |
| QUANT-004 | Joint Scoreline Distribution | Un modelo conjunto de marcadores mejora 1X2/AH/O-U | Goles + cuotas | Sí | P1 |
| QUANT-005 | Bayesian Parameter Uncertainty | La incertidumbre de parámetros mejora sizing/calibración | Goles + folds | Sí | P2 |
| QUANT-006 | Hierarchical League and Team Model | El jerárquico por liga/equipo mejora ligas con n pequeño | Goles multipaís | Sí | P2 |
| QUANT-007 | xG Generation and Conversion Model | xG→goles con conversión por equipo mejora el baseline | xG Understat + goles | Sí (5 ligas) | P1 |
| QUANT-008 | False Edge Detector | Un clasificador de edges falsos filtra señales sin matar CLV | Señales históricas + resultado | Parcial (n bajo) | P2 |
| QUANT-009 | Portfolio Optimization | Kelly multivariable con correlación mejora el crecimiento | Señales + correlación | Parcial | P2 |
| QUANT-010 | Regime Change Detection | Detecta cambios de régimen antes de que el CLV caiga | Series de CLV/Brier | Parcial | P2 |
| QUANT-011 | Market Inefficiency and FLB | El sesgo favorito−longshot es explotable en 1X2 | Cuotas 1X2 por liga | Sí | P1 |
| QUANT-012 | Edge Decay and Execution | El edge decae entre señal y ejecución | Timestamps + cuotas | No (falta accepted_odds) | P3 |
| QUANT-013 | Alternative Probability Distributions | Negativo/compuesto mejora la cola de goles | Goles por equipo | Sí | P2 |
| QUANT-014 | Feature Value Decay | Las features pierden valor con el tiempo | Features + OOF temporal | Sí | P2 |
| QUANT-015 | Match State and Conditional Probabilities | El estado del partido mejora in-play | Eventos in-play | No | P3 |
| QUANT-016 | Information Value and Feature Redundancy | Eliminar redundancia mejora estabilidad | Features + OOF | Sí | P2 |
| QUANT-017 | Meta-Model Selection | Un meta-modelo elige el mejor modelo por liga/zona | OOF de varios modelos | Parcial | P2 |
| QUANT-018 | Adversarial Robustness | Perturbaciones de cuotas no cambian la decisión | Cuotas sintéticas | Sí | P3 |
| QUANT-019 | Causality and Value of Information | Solo las features con valor causal predicen OOS | Features + intervenciones | Parcial | P3 |
| QUANT-020 | Automated Research Engine | Un pipeline reproducible acelera la investigación | Infra de experimentos | Sí | P2 |

## 3. Tres experimentos con mayor valor esperado

### 3.1 QUANT-002 — Odds Movement Engine (primero)

**Por qué:** el movimiento apertura→cierre ya está capturado en
`reports/odds_history/*.jsonl` y es la señal más barata de medir. Si el
movimiento no tiene información incremental sobre el cierre, se descarta y se
evita construir un motor encima.

- **Baseline:** probabilidad del mercado a apertura y a cierre, sin señal.
- **Test:** features de drift, volatilidad y número de movimientos
  (`f_odsm_*`) en walk-forward.
- **Refutación:** CLV OOS ≤ 0 o IC95 que incluye 0, o mejora que desaparece al
  excluir la liga con más cobertura.
- **PRs pequeños:** (1) dataset apertura→cierre y test de esquema; (2) baseline
  y métricas; (3) features; (4) walk-forward y decisión.

### 3.2 QUANT-001 — Market Residual Learning

**Por qué:** el modelo ya pierde contra el mercado en 8/8 ligas; el residuo
modelo−mercado es la pregunta central. Hay OOF y cierre parcial para medirlo.

- **Baseline:** mercado (cierre devigado) y modelo actual.
- **Test:** corregir el residuo con features de mercado/equipo en un modelo
  simple, walk-forward.
- **Refutación:** ΔBrier/3 OOS ≥ 0 o CLV ≤ 0 con IC que incluye 0.
- **PRs pequeños:** (1) construir el residuo y su test; (2) baseline; (3)
  modelo de corrección; (4) evaluación y decisión.

### 3.3 QUANT-011 — Market Inefficiency and Favourite-Longshot Bias

**Por qué:** el sesgo favorito−longshot está documentado y los datos 1X2 por
liga existen; es la hipótesis de ineficiencia más contrastable sin datos
nuevos.

- **Baseline:** probabilidad implícita devigada.
- **Test:** sesgo por zona de cuota y liga, con block bootstrap por jornada.
- **Refutación:** el sesgo no supera el margen después de costes o no es
  estable entre temporadas.
- **PRs pequeños:** (1) tabla por zona/liga; (2) bootstrap; (3) backtest con
  costes; (4) decisión.

## 4. Decisión

- **No se conecta nada en este ticket.** QUANT-000 solo diagnostica y ordena.
- Los tres experimentos anteriores se ejecutan uno por ticket, con baseline y
  criterio de refutación escritos antes de mirar el resultado.
- **Impacto: no aplica** (documento de planificación); el impacto se medirá en
  cada experimento.

## Enlaces

- `docs/diag_001_diagnostico.md` · `reports/diag_001.json`
- `reports/model_benchmark.json` · `docs/cobertura_xg_understat.md`
- `docs/features_contrato.md` · `docs/validation_protocol.md`
