# implementer · CAL-009

- **Fecha:** 2026-12-09
- **Veredicto:** ok

## Qué cambié
- `inversion/calibration/regime_calibration.py` (nuevo): pipeline completo — OOS walk-forward RF por ticker, segmentos (régimen GMM pre-OOS, terciles de liquidez Amihud, fold), pendiente logística `y ~ b + a·logit(p)` por segmento, bootstrap clusterizado por fecha y por ticker (500 réplicas, seed 42, IC conservador), comparación Brier/ECE sin fuga (calibradores ajustados en folds anteriores) e informe markdown.
- `tests/test_calibration_by_regime.py` (nuevo): 6 tests deterministas.
- `reports/calibration_by_regime.csv`, `reports/calibracion_condicional.md`, `reports/oos_predictions.csv` (artefactos generados con datos reales de los 7 tickers).
- `README.md`: una línea en «Resultados Honestos» con el resultado de CAL-009.

## Criterios de aceptación
1. Pendientes por segmento sobre OOS walk-forward de los 7 tickers → `uv run python -m inversion.calibration.regime_calibration` genera 11.619 filas OOS (7 tickers, folds 0-4) y ajusta a, b, n por régimen, liquidez, fold, régimen×liquidez y régimen×liquidez×fold.
2. Bootstrap clusterizado fecha/ticker con significancia → 500 réplicas por esquema, seed fija; `slope_ne_1_significant` solo si el IC conservador excluye 1. Global a=0.162 IC [-0.009, 0.329] (sig.); regímenes: bear 0.116, bull 0.077, high_vol 0.139, low_vol 0.216, neutral 0.288 (todos sig.); liquidez: liquid 0.185 (sig.), mid 0.120 (no sig.), illiquid -0.470 (no sig.).
3. Informe con tabla y veredicto honesto → `reports/calibracion_condicional.md`. Brier/ECE OOS sin fuga (n=9.297): raw 0.24498/0.10077 · Platt global 0.23052/0.02252 · segmento 0.23167/0.03206. ΔBrier segmento−Platt = +0.00115 IC [+0.00060, +0.00164] (empeora significativamente); ΔECE = +0.00954. Veredicto: NO mejora frente a Platt global.
4. Tests deterministas → `uv run pytest tests/test_calibration_by_regime.py -q` → 6 passed (segmento sobreconfiado a≈0.5, infraconfiado a≈2.0, identidad, bootstrap reproducible con seed, significancia con IC, sin fuga del fold 0).
5. init.sh verde → `./init.sh` → pytest 215 passed, 1 skipped · ENTORNO LISTO (1 aviso: .venv es 3.13 y el proyecto declara 3.12, preexistente).

## Evidencia
Salida real del script (resumen):
  [CAL-009] OOS: 11619 filas · 7 tickers · folds [0, 1, 2, 3, 4]
  all         all          n=11619 a= 0.162* b=-0.481 IC=[-0.009, 0.329]
  regime      bear         n=1183  a= 0.116* b=-0.431 IC=[-0.224, 0.481]
  regime      bull         n=3349  a= 0.077* b=-0.544 IC=[-0.036, 0.205]
  regime      high_vol     n=2628  a= 0.139* b=-0.503 IC=[-0.230, 0.573]
  regime      low_vol      n=3332  a= 0.216* b=-0.426 IC=[-0.016, 0.367]
  regime      neutral      n=1127  a= 0.288* b=-0.471 IC=[-0.047, 0.593]
  liq_bucket  illiquid     n=277   a=-0.470  b=-0.387 IC=[-0.848, 1.326]
  liq_bucket  liquid       n=10910 a= 0.185* b=-0.480 IC=[0.015, 0.352]
  liq_bucket  mid          n=432   a= 0.120  b=-0.471 IC=[-0.770, 2.072]
  fold        0            n=2322  a= 0.189* b=-0.343 IC=[-0.150, 0.559]
  fold        1            n=2322  a= 0.140* b=-0.491 IC=[-0.151, 0.412]
  fold        2            n=2322  a= 0.180* b=-0.530 IC=[0.017, 0.561]
  fold        3            n=2322  a= 0.328* b=-0.296 IC=[0.108, 0.503]
  fold        4            n=2331  a= 0.162* b=-0.623 IC=[-0.142, 0.620]
  raw      n=9297   Brier=0.24498 ECE=0.10077
  platt    n=9297   Brier=0.23052 ECE=0.02252
  segment  n=9297   Brier=0.23167 ECE=0.03206
  ΔBrier segmento−Platt = +0.00115 IC=[+0.00060, +0.00164]
  ΔECE   segmento−Platt = +0.00954

`./init.sh`:
  ✔ pytest                 215 passed, 1 skipped, 1 warning in 5.81s
  ━━ ENTORNO LISTO ━━  1 aviso(s)

## Qué falta
- Nada de CAL-009. Nota: `inversion.models` sigue sin importar en este checkout (cadena `models/__init__` → dependencias opcionales/rotas), así que el módulo documenta la selección local de features e hiperparámetros desde el JSON de Optuna; si se arregla el paquete, se puede volver a `available_feature_cols`/`load_best_params`.
- El árbol tenía trabajo concurrente: el commit f628cae ya cerró CAL-009 con una versión intermedia de mi módulo; el worktree contiene la versión final (tabla AUC por ticker, veredicto afinado y limitaciones ampliadas) sin commitear.
