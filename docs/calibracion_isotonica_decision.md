# CAL-002 — Decisión sobre calibración isotonica

Fecha: 2026-08-24
Estado: documentado (sin cambio de código en producción)

## 1. Estado actual

**DESACTIVADA en producción desde 2026-08-27 (commit `d7801ff`).**
Esta sección describía el estado anterior: hasta esa fecha `train_clean()`
instanciaba `SegmentedIsotonicCalibrator` para `iso_h` y `iso_a`
(edgebet/models/audit_train.py:267-275) y `_dc_probs_calibrated()`
las aplicaba via `hasattr(iso_h, "_seg_isos")`
(edgebet/models/dixon_coles.py:573-576). El código actual fija
`iso_h = None; iso_a = None` (audit_train.py:460-461) y la sección 5
ya está implementada. DOCS-001 actualizó este doc para reflejar la realidad.

## 2. Evidencia OOS

Datos de `reports/oof_preds_laliga.parquet` (Brier promedio por fold) y
`reports/oos_summary.json` (Premier):

| Métrica | Valor | Fuente |
|---|---|---|
| brier_cal (con isotónica) | 0.192017 | oof_preds_laliga.parquet |
| brier_raw (sin isotónica) | 0.190800 | oof_preds_laliga.parquet |
| **Δ Brier** | **+0.001217** (+1.2 miliBrier) | calculado |

La isotónica **empeora** Brier OOF en LaLiga (+1.2 miliBrier).

Nota: el audit del 2026-06-22 reportaba "mejora +0.5–1.3pp Brier en todas
las ligas auditadas". Esta conclusión fue sobre datos de entrenamiento (in-sample),
no OOS. El análisis OOS posterior (temporadas recientes) muestra el efecto
contrario: empeora +1.2 miliBrier.

## 3. Causa probable del empeoramiento

La isotónica se entrena con cross-validation sobre temporadas viejas. Las
temporadas recientes son más eficientes (mercados más ajustados), lo que
provoca un **temporal distribution shift**: la curva isotonica aprendida en
datos antiguos no generaliza a datos nuevos.

## 4. Decisión recomendada

**Desactivar la isotónica para home/away.**

Razones:
- Empeora la métrica principal (Brier) sin beneficio demostrado en CLV
- La causa raíz del CLV negativo no es la calibración sino que el modelo
  no bate al cierre (ΔBrier positivo en 8/8 ligas)
- La temperatura post-hoc (CAL-001) tampoco mejora CLV
- Mantener isotónica activa introduce complejidad sin retorno

## 5. Desactivación (IMPLEMENTADA desde 2026-08-27, d7801ff)

En `edgebet/models/audit_and_redesign.py`, función `train_clean()`
(líneas 1696-1704), se cambió:

```python
# ANTES (vigente hasta d7801ff):
iso_h = SegmentedIsotonicCalibrator(segments=_prob_segs).fit(...)
iso_a = SegmentedIsotonicCalibrator(segments=_prob_segs).fit(...)

# DESPUÉS (aplicado en d7801ff, 2026-08-27):
iso_h = None
iso_a = None
```

Se implementó junto con el reentrenado de los modelos activos y la validación
con backtest completo. `dixon_coles.py:748-756` documenta la desactivación.

## 6. Impacto en la contradicción de dixon_coles.py

El docstring de `_dc_probs_calibrated()` (líneas 548-550) decía
"iso_h e iso_a NO se aplican". Esto era falso: el código SÍ las aplica
(líneas 573-576). El docstring ha sido corregido en CAL-002 para reflejar
el estado real y referenciar este documento.

## 7. Archivos tocados

- edgebet/models/dixon_coles.py — corrección de docstring y comment
- docs/calibracion_isotonica_decision.md — este documento

---

## CAL-003 — La calibración OOF cross-fitted también estaba sobreconfiada (2026-11-16)

### Hallazgo

`cal_probs_oof` (el artefacto de **medición** que alimenta `brier_vs_market`,
`meta.json`, `oos_summary.json` y los diagramas de fiabilidad) se generaba con
isotónica segmentada cross-fitted para home/away + Platt para el empate. Aunque
el Brier bajaba, el **log-loss empeoraba frente al modelo crudo** en las 8
ligas: la isotónica segmentada queda sobreconfiada fuera de muestra.

Ejemplo (laliga2, OOF completo, escala canónica /3):

| Métrica | Antes (isotónica segmentada) | Después (Platt por liga) |
|---|---:|---:|
| Brier cal | 0.209439 | **0.208472** |
| Log-loss cal | 1.080756 | **1.039963** |
| RPS cal | 0.211358 | **0.210025** |
| Log-loss raw (referencia) | 1.050114 | 1.047694 |

El log-loss calibrado pasó de ser **peor que el raw** a ser mejor.

### Evidencia walk-forward (8 ligas, `experiments/hierarchical_calibration_exp.py`)

- Platt por liga vs calibración actual: ΔBrier −0.0020 de media (mejora en 7/8),
  ΔLogLoss −0.054 de media (mejora en **8/8**, de −0.003 a −0.104).
- Pooling parcial liga↔global (empirical Bayes, k∈{50,150,400,1000}) solo añade
  −0.0001 sobre Platt por liga: no compensa la complejidad. **No se conecta.**
- Temperature scaling por liga: peor que Platt en Brier y log-loss.
  Confirma CAL-001 (la temperatura no arregla el problema).

### Cambio aplicado

En `audit_and_redesign.py`, el cross-fit de home/away para el OOF usa
`PlattCalibrator` por liga (`_mk_platt_oof`) en vez de
`SegmentedIsotonicCalibrator`. **Producción no cambia**: `iso_h = iso_a = None`
y home/away siguen yendo raw; lo que cambia es la calidad del artefacto con el
que se mide y se decide el peso modelo/mercado.

Verificado end-to-end con `tasks.py train --leagues <8 ligas>` y
`oos_by_season()`. El ticket GEAS es `CAL-003`.
