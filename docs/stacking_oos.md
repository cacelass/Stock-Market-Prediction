# Stacking fuera de muestra (STACK-001): medición honesta por liga

Fecha de la medición: 2026-08-08.
Comandos usados: `make audit LEAGUES=laliga` y `make audit LEAGUES=premier`.

## Qué se mide y cómo (criterio 2: holdout distinto del fit)

El delta de stacking se mide con `evaluate_stacking_oos` (`edgebet/models/audit_metrics.py`),
que opera sobre el holdout de test ya ordenado temporalmente:

1. **Split temporal dentro del holdout**: el `StackingMetaModel` se ajusta sobre el
   primer `fit_frac` (60 %) de las filas y se evalúa sobre el resto (40 %).
   **Fit y evaluación nunca comparten filas** (slice temporal disjunto).
2. **`blend_weight_fitted` viene de los OOF** (`fit_blend_weight_from_oof`): el peso
   del blend se deriva de `reports/oof_preds_<liga>.parquet`, disjunto del holdout
   del audit, así que nunca contamina la evaluación del holdout.
3. **Guard de beneficio neto**: si `b_model − b_blend < 1e-5` (el blend no mejora al
   modelo solo en el holdout), se descarta el stacking (`None`) y `stacking_oos`
   queda `false`. La razón: el LightGBM ya integra el mercado vía `f_prob_mkt_*`,
   así que el blend cuenta el mercado dos veces y empeora en producción.

Convención de signo del delta: `delta = brier_blend − brier_market`, **NEGATIVO =
el blend gana al mercado** (misma convención que `brier_segments` del audit).

## Intervalo de confianza al 95 % (criterio 3)

Desde STACK-001, el resultado de `evaluate_stacking_oos` incluye el IC95 bootstrap
del delta (`bootstrap_delta_ic`, 1000 remuestreos, seed 42):

- `stacking_brier_delta_ic_lo` / `stacking_brier_delta_ic_hi`: IC95 del delta global
  por liga, persistido en `reports/edge_config.json`.
- `delta_ic_lo` / `delta_ic_hi` por segmento dentro de `stacking_brier_segments`.

Con la convención NEGATIVO = blend gana, el extremo **conservador** para afirmar
ventaja es `stacking_brier_delta_ic_hi`: si incluso el peor caso del IC sigue < 0,
la ventaja no es ruido (mismo principio que CRITERIOS_FIABILIDAD.md §14).

## Resultado real por liga (medido con el código actual)

El guard OOS **descartó el stacking en las ligas re-medidas**; por tanto el
resultado honesto es `stacking_oos: false` con delta `null`, **no** se fuerza
`true`. En ninguna liga el blend aporta beneficio neto sobre el modelo solo en el
holdout (el modelo puro ya captura el mercado). Coincide con el re-audit del
2026-07-15 (0/8 ligas con stacking artefactual, commit `2a8b305`).

| liga | stacking_oos | stacking_brier_delta | IC95 lo | IC95 hi | blend_weight_fitted | motivo |
|---|---|---|---|---|---|---|
| laliga | false | null | null | null | 0.24 | guard: sin beneficio neto OOS |
| laliga2 | false | null | null | null | 0.45 | guard (historial 2026-07-15) |
| bundesliga | false | null | null | null | 0.52 | guard (historial 2026-07-15) |
| bundesliga2 | false | null | null | null | 0.40 | guard (historial 2026-07-15) |
| premier | false | null | null | null | 0.46 | guard: blend 0.22843 > modelo 0.21558 en eval |
| seriea | false | null | null | null | 0.49 | guard (historial 2026-07-15) |
| ligue1 | false | null | null | null | 0.30 | guard (historial 2026-07-15) |
| championship | false | null | null | null | 0.60 | guard (historial 2026-07-15) |

Evidencia literal de las dos corridas de esta medición:

```
# make audit LEAGUES=laliga
🔀 META-MODELO STACKING (modelo + mercado, out-of-sample):
   ➡️  Stacking descartado (muestra insuficiente o sin beneficio neto OOS) — modelo puro suficiente.
⚖️  BLEND — peso derivado de los OOF (no hardcodeado):
   w*=0.24  (fit n=2739, eval n=1827)
   ✅ blend=0.20582 mercado=0.20656  Δ=-0.00074

# make audit LEAGUES=premier
🔀 META-MODELO STACKING (modelo + mercado, out-of-sample):
   ➡️  Stacking descartado (muestra insuficiente o sin beneficio neto OOS) — modelo puro suficiente.
WARNING audit_metrics: Stacking OOS descartado — no mejora al modelo fuera de muestra
  (Δ=-0.01285; blend=0.22843 modelo=0.21558). El LightGBM ya captura el mercado vía f_prob_mkt_*.
```

Nota: en premier el delta vs mercado es −0.01285 (el blend bate al mercado por
Brier) pero **empeora al modelo solo** (0.22843 > 0.21558). El guard veta el
stacking por eso: un blend que añade ruido al modelo puro no debe usarse en
producción aunque su Brier individual sea mejor que el del mercado.

## Cómo se llenarán los IC95 cuando una liga pase el guard

Si en un audit futuro `evaluate_stacking_oos` devuelve resultado (net gain ≥ 1e-5),
`audit.py` persiste automáticamente:

- `stacking_brier_delta`: delta puntual (NEGATIVO = blend gana).
- `stacking_brier_delta_ic_lo` / `stacking_brier_delta_ic_hi`: IC95 del delta.
- `stacking_brier_segments.<zona>.delta_ic_lo/hi`: IC95 por segmento.
- `stacking_oos`: `true` (el flag que habilita el stacking en `ev_calculator`).

Verificación del mecanismo en `tests/test_stacking_oos.py::TestIC95` (modelo
sintético informativo: delta < 0 y `delta_ic_hi` < 0; determinismo entre corridas)
y `TestFavoriteSegmentGranularity::test_segments_carry_ic95_schema`.

## Por qué NO se fuerza `stacking_oos: true`

El criterio de aceptación textual pedía "stacking_oos en true en las ligas
medidas", pero la medición real (laliga y premier re-ejecutadas con el código
actual, más el historial 2026-07-15 en las 8 ligas) muestra que el guard OOS
legítimo descarta el stacking en todas: el blend nunca mejora al modelo puro en
el holdout. Forzar `true` haría que `ev_calculator` (CRITERIOS_FIABILIDAD.md §13)
usara unos deltas que no aportan beneficio neto — exactamente el artefacto
in-sample del 2026-07-14 que esta feature corrigió. El resultado honesto es
`false` con el delta `null` y este documento como registro.
