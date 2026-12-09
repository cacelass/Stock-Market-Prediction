# reviewer · CAL-009

- **Fecha:** 2026-12-09
- **Veredicto:** ok
- **Certeza:** 0.90

## Criterios
1. CUMPLIDO. `inversion/calibration/regime_calibration.py` ajusta `y ~ b + a·logit(p)` por segmento (régimen GMM ajustado solo en pre-OOS, terciles de liquidez Amihud del tramo de entrenamiento, fold, régimen×liquidez y régimen×liquidez×fold) sobre 11.619 filas OOS walk-forward de los 7 tickers. Verificado que los folds son estrictamente temporales por ticker (max(ts fold k) < min(ts fold k+1)), sin shuffle. El horizonte no existe como eje (target único de 5 días) y se documenta en el informe.
2. CUMPLIDO. Bootstrap clusterizado por fecha y por ticker (500 réplicas, seed fija 42), IC conservador = unión de ambos esquemas, significativa solo si el IC excluye 1. Ejemplos del CSV: global a=0.162 IC [-0.009, 0.329] sig=True; illiquid a=-0.470 IC [-0.848, 1.326] sig=False; mid a=0.120 IC [-0.770, 2.072] sig=False.
3. CUMPLIDO. `reports/calibracion_condicional.md` con tabla por segmento y veredicto honesto (NO mejora). Recálculo independiente desde `reports/oos_predictions.csv`: raw Brier 0.24498/ECE 0.10077; Platt 0.23052/0.02252; segmento 0.23167/0.03206; ΔBrier +0.00115 y ΔECE +0.00954, idénticos al informe. La AUC OOS por ticker (0.457-0.566) también coincide y justifica la lectura de pendientes bajas.
4. CUMPLIDO. 6 tests deterministas con datos sintéticos: recupera sobreconfiado a≈0.5 y infraconfiado a≈2.0, identidad, reproducibilidad del bootstrap con seed, significancia vía IC y `cross_fold_compare` nunca evalúa fold 0. `uv run pytest tests/test_calibration_by_regime.py -q` → 6 passed in 1.43s.
5. CUMPLIDO. `./init.sh` → «✔ pytest 215 passed, 1 skipped, 1 warning in 51.46s» y «━━ ENTORNO LISTO ━━ 1 aviso(s)» (aviso preexistente: .venv es 3.13 y el proyecto declara 3.12). `harness gate` vía agente: success=true.

## Fuga
`cross_fold_compare` ajusta Platt global y calibradores por segmento solo con `oos[fold < k]` y evalúa en k. El GMM de régimen y los cuantiles de liquidez se ajustan solo en el tramo pre-OOS (60%), y las features de régimen son rolling hacia atrás (pct_change, rolling std/mean, RSI). Sin fuga.

## Bloqueantes
(vacío)

## No bloqueante
- Los hiperparámetros del RF salen de `best_params_<T>.json`, tuneados con walk-forward sobre el dataset completo (incluye el periodo OOS). Es práctica preexistente y afecta igual a Platt y a segmento, así que no cambia el veredicto comparativo; merecería una línea en limitaciones.
- El bootstrap por ticker descansa en 7 clusters (ya documentado en el informe).
- La versión final del módulo está sin commitear: f628cae cerró CAL-009 con la versión intermedia. Este veredicto aplica al worktree revisado; queda commitear la versión final.

μ.cert = 0.9
