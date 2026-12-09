# PERF-001 — Plan de extracción de subfunciones

- **Ticket GEAS:** `cc9aec6a-4851-411a-9f5b-67705914f7f5`
- **Estado:** 15/15 del lote inicial — cerrada
- **Último gate:** 6143 passed, 485 skipped
- **Regla:** una extracción = un commit con test; `./init.sh` en verde antes de
  cerrar el ticket.

## Inventario inicial (top 15 por tamaño, tras CODE-002/REFACTOR-001)

| # | Función | Fichero | Líneas | Estado |
|---:|---|---|---:|---|
| 1 | `train_clean` | `models/audit_train.py` | 1437 | **hecho** (49; `audit_train_data` + `audit_train_calib`) |
| 2 | `_run_audit_single` | `cli/audit_runner.py` | 475 | **hecho** (87; 15 etapas) |
| 3 | `task_predict_today` | `cli/predict.py` | 471 | **hecho** (58; fetch/histórico/batch/cuotas/lineup) |
| 4 | `_display_results` | `cli/scan_display.py` | 383 | **hecho** (5 subfunciones) |
| 5 | `tune_hyperparams` | `models/tune.py` | 354 | **hecho** (41; datos/sampler/warm-start/adaptive/fase 2/resultado) |
| 6 | `get_feature_columns` | `features/build_features.py` | 339 | **hecho** (4 bloques) |
| 7 | `_select_optimal_and_manage_risk` | `cli/scan_signals.py` | 328 | **hecho** (56; selección/joint-Kelly/dedup/CLV/riesgo/brazos) |
| 8 | `add_contextual_features` | `features/contextual_factors.py` | 322 | **hecho** (67; 12 helpers de contexto) |
| 9 | `_optimize_rho_bad_zones_de` | `models/dixon_coles.py` | 314 | **hecho** (88; zonas/brier/kgr/DE/validación/persistencia) |
| 10 | `run_season` | `backtest/walk_forward_backtest.py` | 281 | **hecho** (62; universo/modelo/métricas/bets/zonas/informe/resultado) |
| 11 | `_evaluate_outcome` | `cli/scan_part2.py` | 271 | **hecho** (20; pricing/guards/sizing/entry/gate) |
| 12 | `generate_match_report` | `betting/reporter.py` | 264 | **hecho** (4 bloques) |
| 13 | `run_pipeline` | `data/make_dataset.py` | 263 | **hecho** (68; temporadas/fdco/understat/proxy/odds) |
| 14 | `tune_ensemble` | `models/tune_ensemble.py` | 262 | **hecho** (75; datos/eval/blend/objective/resultado) |
| 15 | `compare_model_to_baseline` | `models/model_compare.py` | 249 | **hecho** (70; init/baseline/activo/bridge/persistencia) |
| + | `notify_signals` | `notifications/telegram.py` | 223 | **hecho** (dead `_build` eliminado) |

## Hecho

- `get_feature_columns`: 4 helpers (`_feature_columns_1_10`, `_11_15`,
  `_16_20`, `_21_29`), contrato de 226 features intacto.
- `notify_signals`: eliminado el `_build` anidado muerto; 223 → 49 líneas.
- `generate_match_report`: 4 helpers (`_append_report_header`,
  `_report_1x2_lines`, `_append_report_markets`,
  `_append_report_recommendation`); 264 → 53 líneas.
- `_run_audit_single`: extraído `_audit_fit_conformal_proxy` (76 líneas);
  475 → 418, aún pendiente de más extracciones.
- `task_predict_today`: 471 → 58 (`_fd_get`, `_get_odds_api`, `_resolve_leagues`, `_fetch_today_matches`, `_prepare_pred_frame`, `_resolve_match_odds`, `_load_lineup_context`, `_fill_fair_market`, `_add_ah_signals`, `_predict_and_report`).
- `tune_hyperparams`: 354 → 41 (`_prepare_tune_data`, `_create_tune_study`, `_enqueue_warm_start`, `_run_adaptive`, `_phase2_best`, `_build_tune_result`).
- `_select_optimal_and_manage_risk`: 328 → 56 (selección KGR, joint-Kelly, dedup, CLV gate, riesgo, frenos, VaR/CVaR, event exposure).
- `_optimize_rho_bad_zones_de`: 314 → 88 (`_rho_de_bad_zones`, `_zone_brier`, `_zone_kgr`, `_run_zone_de`, `_validate_zone_rho`, `_optimize_rho_zones`, `_persist_rho_de`).
- `run_season`: 281 → 62 (universo, fit/predict, métricas, bets, zonas, informe, resultado).
- `run_pipeline`: 263 → 68 (temporadas, fdco, understat, proxy xG, odds).
- `tune_ensemble`: 262 → 75 (datos, eval, blend, objective, resultado).
- `compare_model_to_baseline`: 249 → 70 (init, baseline, activo, bridge, persistencia).
- `_display_results`: 5 helpers (`_print_no_signals_summary`,
  `_prepare_signal_card`, `_print_signal_card`, `_print_portfolio_risk`,
  `_print_accumulator`); 383 → 43 líneas.

## Tests

- `tests/test_perf_001_feature_columns.py` (8 tests) + `test_perf_001_tune_baseline.py`, `test_perf_001_contextual.py`, `test_perf_001_predict_odds.py`: contrato de 226
  features, bloques sin duplicados, helpers ≤100 líneas, `notify_signals`
  sin el bloque muerto y `generate_match_report` con sus 4 subfunciones.

## Impacto

- **Impacto:** no aplica — refactor sin cambio de comportamiento; la evidencia es el gate completo y los tests de equivalencia/guardas. No se conecta ningún módulo nuevo al pipeline de producción.

## Criterio de cierre

Cuando las 15 funciones del lote estén extraídas, `./init.sh` en verde, tests
en `origin/main` y el recuento de funciones top-level >100 haya bajado al
menos en 15. Las que queden se documentan como deuda separada.
