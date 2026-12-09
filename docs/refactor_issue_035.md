# ISSUE-035 · Refactor de módulos >1500 líneas

Fecha: 2026-11-20
Ticket GEAS: `c9914438-4dc3-4136-a00c-4bab8bad279b`

## 1. Inventario: los 9 módulos >1500 líneas

| # | Módulo | Líneas (antes) | Estado |
|---|--------|---------------:|--------|
| 1 | `edgebet/models/audit_and_redesign.py` | 3401 | pendiente (alto riesgo) |
| 2 | `edgebet/cli/scan.py` | 2684 | pendiente (sucio por otra instancia) |
| 3 | `edgebet/cli/agents.py` | 2225 | pendiente (alto riesgo) |
| 4 | `edgebet/data/make_dataset.py` | 2177 | pendiente (alto riesgo) |
| 5 | `edgebet/betting/ev_calculator.py` | 2120 | **refactorizado** |
| 6 | `edgebet/web/dashboard.py` | 2064 | pendiente (sucio por otra instancia) |
| 7 | `edgebet/cli/audit.py` | 1884 | **refactorizado** |
| 8 | `edgebet/features/feature_impl.py` | 1700 | pendiente (alto riesgo) |
| 9 | `edgebet/calibration/calibrate.py` | 1698 | **refactorizado** |

## 2. Módulos refactorizados (3/9)

### `ev_calculator.py` — 2120 → 166 líneas

Fachada que re-exporta la implementación, extraída por responsabilidad:

| Submódulo | Líneas | Responsabilidad |
|-----------|-------:|-----------------|
| `edgebet/betting/ev_zones.py` | 1292 | `edge_config.json`, gates, zonas OOS, min-edge dinámico, priors de empate, CLV por lado, ΔBrier zonal, bad zones y CLV gate |
| `edgebet/betting/ev_math.py` | 340 | overround, Shin, cuota justa, EV, fiabilidad (`reliability_*`) y Kelly conservador |
| `edgebet/betting/ev_match.py` | 528 | guards de empate (DRAW-001), `_build_market`, `analyze_match_ev`, `optimal_bet`, `_bet_context` |

Imports preservados: todos los nombres públicos **y privados** que consumían
otros módulos (`_load_edge_config`, `_build_market`, `MAX_DRAW_EDGE`,
`OOS_ZONES`, etc.) se re-exportan desde `ev_calculator.py`. Se conserva la
semántica de `monkeypatch` de los tests: las funciones resuelven los
colaboradores parcheables a través del módulo fachada.

### `calibrate.py` — 1698 → 71 líneas

| Submódulo | Líneas | Responsabilidad |
|-----------|-------:|-----------------|
| `edgebet/calibration/calibrators.py` | 859 | métricas Brier/ECE, Platt, VectorScaling, Isotónica, segmentada, TailOnly, cross-fit y `calibrate()` |
| `edgebet/calibration/meta_models.py` | 866 | `StackingMetaModel`, `StackingDrawModel`, `ConformalCalibrator`, `StackingEnsembleV2` |

Compatibilidad de pickle: los `joblib` guardados referencian
`edgebet.calibration.calibrate.<Clase>`; la fachada mantiene esos atributos con
las mismas clases y nombres (`__name__` sin cambios), así que el unpickle sigue
resolviendo.

### `audit.py` — 1884 → 945 líneas

| Submódulo | Líneas | Responsabilidad |
|-----------|-------:|-----------------|
| `edgebet/cli/audit_runner.py` | 979 | `_run_audit_single` y helpers `_audit_*` (half-life, params, proxy, Shin, Brier, stacking, selección, persistencia, drift) |
| `edgebet/cli/audit_reports.py` | 137 | informe forense, resumen OOS, calibración por liga y resumen consolidado |

Se mantienen importables desde `edgebet.cli.audit` los helpers que usa
`scan.py` (`_predict_X`, `_build_synthetic`, `_trim_hist`, `_build_pred_full`,
`_draw_divergence_ok`) y `_audit_select_bets` (contrato del test AST de
`test_cli_regressions.py`). No se movió `task_scan` (no vive en este módulo) ni
cambió el orden de operaciones del audit.

## 3. Módulos pendientes (6/9) y por qué

| Módulo | Motivo |
|--------|--------|
| `cli/scan.py` | Con cambios sin commitear de otra instancia; tocarlo generaría conflicto. |
| `web/dashboard.py` | Con cambios sin commitear de otra instancia; tocarlo generaría conflicto. |
| `models/audit_and_redesign.py` | Alto riesgo: núcleo del entrenamiento/auditoría (3401 líneas, estado global y dependencias cruzadas). Requiere sesión dedicada. |
| `cli/agents.py` | Alto riesgo: dispatcher de tareas CLI con imports perezosos y contratos de agentes. |
| `data/make_dataset.py` | Alto riesgo: pipeline de datos/features; un movimiento mal delimitado puede alterar la construcción del dataset. |
| `features/feature_impl.py` | Alto riesgo: definiciones de features acopladas a contratos y tests de leakage. |

## 4. Criterio de «movimiento puro»

- **Sin cambios de lógica, firmas, defaults ni nombres públicos.** La
  verificación se hizo comparando el AST de cada función/clase entre el módulo
  original y el nuevo: todas son idénticas salvo 21 funciones que solo cambian
  la resolución de colaboradores parcheables por la fachada (`_facade_fn` /
  `_facade_state`) y dos que añaden un import perezoso para evitar un ciclo
  (`_run_audit_single`, `_audit_temperature_posthoc`).
- **Sin estado duplicado.** Los caches y locks (`_EDGE_CONFIG_CACHE`,
  `_ZONE_CACHE`, `_DRAW_RATE_DYNAMIC`, `_ZONE_OOS_CACHE`, `_ec_lock`, etc.)
  viven en un único módulo; la fachada solo re-exporta la misma referencia.
- **Fachadas con re-exports explícitos.** Nada de `import *`: los nombres
  privados que otros módulos importan se listan uno a uno.
- **Tests.** `tests/test_issue_035_refactor.py` comprueba la costura (APIs
  re-exportadas, nombres de clase, pickle antiguo y el límite de 1000 líneas).
  La suite funcional de cada módulo se ejecuta sin regresiones.

## 5. Evidencia

- `wc -l`: `ev_calculator.py` 166, `calibrate.py` 71, `audit.py` 945 (<1000).
- `pytest tests/test_issue_035_refactor.py -q --no-cov`: 15 passed (7 de
  costura + 8 de import limpio en subproceso).
- Tests de módulos afectados: `test_ev_calculator`, `test_betting`,
  `test_clv_gate`, `test_badz002`, `test_v0532_modules`,
  `test_cal_009_zone_gate`, `test_ev_config`, `test_leagues_config`,
  `test_leakage`, `test_scan_compute_signals_helpers`, `test_bankroll`,
  `test_audit_metrics`, `test_reporter`, `test_invariants`,
  `test_odds_conversion_integration`, `test_calibration`,
  `test_cross_fit_calibrate`, `test_vector_scaling`,
  `test_stacking_min_samples`, `test_issue_026_hierarchical_calibration`,
  `test_build_synthetic`, `test_drift`, `test_forensic_audit`,
  `test_cli_regressions`, `test_tasks_cli`.
- `ruff check` del repo: OK. `ruff format --check` del repo ya fallaba antes
  (562 ficheros ajenos); los 10 módulos de código de la feature (3 fachadas +
  7 submódulos) y su test (11 ficheros) están formateados.
- `mypy --strict` de los 10 módulos de código (3 fachadas + 7 submódulos; el
  test no entra en `--strict`): Success.
- `./init.sh` con `HARNESS_GATE_TIMEOUT=3000`: **ENTORNO LISTO** ·
  `5895 passed, 439 skipped` (línea base de la sesión: 5878 passed; +15 tests
  nuevos + 2 que la suite ya colectaba).

## 6. Impacto

`no aplica` — refactor sin cambio de comportamiento. La evidencia es la suite
sin regresiones y los conteos de líneas anteriores/después.
