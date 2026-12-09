# Blend & Metric Consistency — auditoría EDGEBET_BLEND_AND_METRIC_CONSISTENCY

> Auditoría de la capa `Blend(EV)` y de las métricas mostradas en Scan.
> Modo: AUDIT + MINIMAL FIXES. No se modifican modelos, pesos, umbrales ni kill switches.

## 1. Blend probability

Fuente: `edgebet/models/audit_metrics.py::blend_with_market` (re-exportada en
`edgebet/models/audit_features.py` y consumida por `edgebet/cli/scan_part2.py`).

Variables internas del scan:

- `p_model_raw` (`pm`): probabilidad cruda del modelo para el outcome.
- `p_model_calibrated` (`pm_corrected`): `_apply_prod_calibration(pm, league)` —
  calibración de producción (temperatura + tail).
- `p_market_no_vig` (`pi`): probabilidad implícita del mercado (Shin no-vig)
  para el outcome.
- `p_blend` (`pm_blend`): mezcla zona-dependiente (ver fórmula).
- `p_ev` (`ev`): EV calculado con `pm_corrected` (probabilidad calibrada).
- `p_edge`: edge = `pm_corrected - 1/odd_eff` (modelo vs mercado).
- `p_fair`: cuota justa = `1 / p` (según fuente: modelo o blend).

Fórmula exacta del blend (NO es una media simple):

```
in_edge_zone[i] = OR over edge_zones(league) of (odds[i] in [lo, hi))
w[i] = where(in_edge_zone, model_weight_edge, model_weight_neutral)
# zonas malas confirmadas (bad_zones.json) fuerzan peso neutral:
if bad_zones: in_bad_zone[i] = OR over bad_zones of (odds[i] in [lo, hi))
              w[i] = where(in_bad_zone, model_weight_neutral, w[i])
p_blend[i] = clip( w[i] * p_model_calibrated[i] + (1 - w[i]) * p_market_no_vig[i],
                   0.0, 1.0 )
```

- `model_weight_edge` / `model_weight_neutral` vienen de `_get_blend_weights_from_meta`
  (meta del modelo: `blend_weight_fitted` o escalera por liga).
- Las zonas de edge son por liga (`_EDGE_ZONES_BY_LEAGUE`).
- Las zonas malas (bad_zones.json) tienen prioridad y bajan el peso a neutral.

## 2. EV consistency

- EV (modelo calibrado): `ev = pm_corrected * odd_eff - 1`.
- EV (blend): `ev_blend = pm_blend * odd_eff - 1`.
- `odd_eff = odd * (1 + clv_mean)` si `clv_mean < 0` (ajuste por CLV esperado al
  cierre); si no, `odd_eff = odd`.

Para mercados asiáticos (AH) se usa la distribución de resultados y las reglas de
liquidación (push/half-win) de `edgebet/betting/asian_handicap.py`, no el EV simple.

## 3. Fair odds and edge

- `cuota_j` (cuota justa mostrada) = `1 / pm_corrected` (fair odds del modelo
  calibrado). Es `model_fair_odds`.
- `blended_fair_odds` = `1 / pm_blend`.
- `market_fair_odds` = `1 / p_market_no_vig`.
- `edge` = `pm_corrected - 1/odd_eff` (modelo vs mercado, en probabilidad).
- `edge_blend` = `pm_blend - 1/odd_eff`.

No se mezclan probabilidades: `cuota_j` deriva de `pm_corrected`, `ev` de
`pm_corrected`, `ev_blend` de `pm_blend`.

## 4. KGR null handling

`kelly_growth_rate` devuelve 0 cuando `fraction_staked <= 0`. Para no confundir
"sin apuesta" con "crecimiento cero", el scan asigna `kgr_status`:

- `UNAVAILABLE`: no hay stake (`fraction_staked <= 0`) → se muestra `KGR n/d`.
- `ZERO`: stake > 0 pero crecimiento ≈ 0 → `KGR 0.0000 (cero)`.
- `POSITIVE` / `NEGATIVE`: crecimiento con signo.

Nunca se convierte n/d en 0.0000 en la presentación.

## 5. Scan presentation

El card muestra explícitamente:
- Modelo (mercado): `p_modelo` (= pm_corrected).
- Mercado: `p_mercado` (= p_market_no_vig).
- Blend(EV): `p_blend` cuando difiere de `p_modelo`.
- Cuota ofrecida y cuota justa (`cuota_j`, fuente = modelo calibrado).
- Edge y EV (con su probabilidad subyacente).
- Reliability (0-100).
- KGR status.
- Blocking reasons / execution status.

## 1b. Pesos del blend por liga

Prioridad 1: `blend_weight_fitted` de `reports/edge_config.json` (w óptimo derivado
de OOF por `fit_blend_weight`). Si existe, `(w_edge, w_neutral) = (w, round(w*0.7,3))`.

Prioridad 2 (fallback), escalera por Δ = Brier_market − Brier_model:

| Δ (mkt − modelo) | (w_edge, w_neutral) |
|---|---|
| ≥ 0.0015 | (0.65, 0.45) |
| ≥ 0.0008 | (0.58, 0.40) |
| ≥ 0.0002 | (0.50, 0.35) |
| ≥ −0.001 | (0.40, 0.28) |
| < −0.001 | (0.30, 0.20) |

Zonas de edge por liga (`_EDGE_ZONES_BY_LEAGUE`, cuotas del local):

| Liga | Zonas edge |
|---|---|
| laliga | [1.0,1.5), [2.5,10.0) |
| laliga2 | (ninguna) |
| bundesliga | [2.0,10.0) |
| bundesliga2 | [1.5,2.5) |
| premier | [1.5,10.0) |
| championship | (ninguna) |
| seriea | [1.0,1.5), [2.5,10.0) |
| ligue1 | [2.0,3.5) |

Las zonas malas confirmadas (bad_zones.json) fuerzan peso neutral.

## 1c. Calibración por mercado

- `_apply_prod_calibration(pm, league)`: calibración de producción (temperatura +
  tail). Se aplica a `pm` (probabilidad cruda) → `pm_corrected`.
- `_dc_probs_calibrated`: Dixon-Coles sobre lambdas calibrados.
- Draw: `draw_expected_loss`, `draw_calib_ok`, `draw_edge_guard_ok`.
- AH: `compute_ah_probabilities` + liquidación push/half-win (no EV simple).
- O/U, BTTS, corners: derivados de la matriz DC o modelo ML.

## 6. Tests de regresión

Ver `tests/test_blend_metric_consistency.py`:
- `blend_with_market` reproduce `w*p_m + (1-w)*p_k` clipped.
- `EV = p_blend * odds - 1` y `EV = pm_corrected * odds - 1`.
- `fair_odds = 1/p`.
- KGR status mapping.
- Reproducibilidad de señales reales (Tottenham vs Fulham, Bologna vs Roma,
  Bielefeld vs Dresden, Cottbus vs Osnabruck) desde valores redondeados del
  scan log con tolerancia por redondeo.
