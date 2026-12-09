# MODEL-052 — Calibración a cuota de cierre (Weibull/calibración a mercado): evaluación y decisión

Fecha: 2026-09-11 · Feature: MODEL-052 · Decisión: **DONT_SWITCH (no integrar calibración a cierre)**

## Propuesta

arXiv 2605.16066 (Weibull continuo calibrate a odds pre-partido de Betfair):
4.5% ROI con Kelly en in-play sobre 17,458 apuestas (Sharpe 5.94); la
calibración a precios de mercado es el driver dominante. La feature pide
documentar la cobertura de cuotas de cierre/in-play en Edgebet, y si hay cierre
pre-partido, evaluar calibrar el modelo a la cuota de cierre con DeltaBrier por
liga.

## Cobertura de datos (criterio 1 — evidencia del explorer)

Informe en `harness/progress/explorer-MODEL-052.md`:

| Dato | Hallazgo |
|------|----------|
| Columnas mkt_* | 77 por parquet. Apertura: `mkt_open_*`, `mkt_pinn_*`, `mkt_bk_*`. Cierre: `mkt_close_h/d/a` (Pinnacle) y `mkt_bkc_*_h/d/a` por bookmaker. |
| Cierre pre-partido | `mkt_close_h` notna: bundesliga 4125/4572 (90.2%), laliga 5127/5671 (90.4%), premier 5150/5720 (90.0%), seriea 5136/5680 (90.4%), ligue1 4844/5395 (89.8%). Temporadas 100%: 1213–2425. 1112 sin cierre; 2526 parcial 50–59%; 2627 0%. |
| Odds por minuto / in-play | **NO existen** (ni columnas por minuto ni archivos in-play en data/). Betfair Exchange ~6.5% de cobertura. |
| Uso actual del cierre | Solo para **medir**: `_clv_real()` en `tracking/performance.py` L108-124; `bss_close`/`bpc` en `walk_forward_backtest.py`; DeltaBrier vs cierre en `audit_metrics.py`. NO se calibra a cierre en ningún punto. Las features `f_pinnacle_close_*` se **calculan** en `feature_impl.py` (parquet histórico) pero están **excluidas del contrato de entrenamiento** desde EDGEBET-SKEW-004 (`LEAKY_FEATURES`, 2026-10-01): en producción `scan.py` las inyecta con cuotas de apertura (patrón inyectar-sin-entrenar), así que no son señal de cierre disponible. |
| Weibull | `scipy.stats.weibull_min` disponible, sin uso en `edgebet/`. |

**El escenario in-play del paper (Weibull + datos por minuto) no es reproducible
con los datos actuales**: solo hay cuota pre-partido y de cierre. La evaluación
se limita al cierre pre-partido (criterio 2).

## Gate OOS (edgebet/models/eval_close_calibration.py)

Metodología (misma que los gates del repo):

- train = temporadas estrictamente anteriores al test; test = última temporada
  con ≥100 partidos y cobertura de cierre ≥90% = **2425 completa** (n válidas
  305–380 por liga, apertura y cierre Pinnacle no nulos).
- Devig proporcional idéntico en ambos precios.
- tres brazos por liga:
  1. `apertura_devigado` — baseline actual del pipeline (`mkt_pinn_*`).
  2. `cierre_devigado` — techo: el cierre como predictor directo (`mkt_close_*`).
  3. `calibrado_a_cierre` — IsotonicRegression per-class fit EN TRAIN que mapea
     p_apertura → p_cierre, aplicado al test (la "calibración a mercado" real).
- CANDIDATE solo si `brier_calibrado < brier_apertura − 0.005`.

## Evidencia (reports/close_calibration_compare.json)

| Liga      | Brier apertura | Brier cierre | Brier calibrado | Δcal_vs_open | Δclose_vs_open | Decisión |
|-----------|---------------:|-------------:|----------------:|-------------:|---------------:|----------|
| bundesliga| 0.59320        | 0.59204      | 0.59342         | +0.00022     | −0.00117       | DONT_SWITCH |
| laliga    | 0.56349        | 0.55926      | 0.56309         | −0.00040     | −0.00423       | DONT_SWITCH |
| ligue1    | 0.56681        | 0.56430      | 0.56765         | +0.00084     | −0.00250       | DONT_SWITCH |
| premier   | 0.57877        | 0.57508      | 0.57906         | +0.00029     | −0.00369       | DONT_SWITCH |
| seriea    | 0.56603        | 0.56689      | 0.56577         | −0.00027     | +0.00086       | DONT_SWITCH |

(Semilla de la validación: ejecución con cobertura 0.5 cayó en la parcial 2526 y
dio el mismo veredicto en las 5 ligas; la tabla usa la 2425 completa por ser el
test más limpio y con más partidos.)

## Lectura

1. **La cuota de cierre apenas mejora a la apertura devigada** como predictor
   Brier (Δ −0.004 en laliga, −0.001 en bundesliga/premier, ≈0 en ligue1,
   +0.001 en seriea). La apertura Pinnacle devigada ya captura casi toda la
   señal del cierre. El CLV implícito (apertura→cierre) existe pero es pequeño
   y no se traduce en una mejora Brier significativa.
2. **La calibración isotónica open→close no supera a la apertura en ninguna
   liga** (Δ −0.0004..+0.0008, ninguna bajo −0.005). Mapear el modelo al precio
   de cierre no añade precisión porque el target (cierre devigado) apenas es más
   informativo que el baseline.
3. El **Weibull in-play del paper no es evaluable** (no hay datos por minuto) y
   su beneficio declarado (ROI con Kelly en in-play) depende de la ventana de
   tiempo, no de un 1X2 pre-partido; no se implementa.

## Conclusión

**NO integrar**: calibrar el modelo a la cuota de cierre no mejora el Brier OOS
contra la apertura Pinnacle devigada en ninguna de las 5 grandes ligas, y usar
el cierre como precio de referencia en producción añadiría complejidad y un
riesgo de leakage (el cierre solo se conoce cerca del kick-off) sin ganancia
medible. Se mantiene el uso actual del cierre como **medida** (CLV, bss_close,
features de drift), que es donde sí tiene valor. El script `eval_close_calibration.py`
y sus tests (`tests/test_eval_close_calibration.py`) quedan como herramienta de
evaluación.

No se introduce leakage: split estricto `season < test`, isotonic fit solo en
train, y el cierre del test se usa únicamente como precio evaluado (el pipeline
sigue apostando/apertura).