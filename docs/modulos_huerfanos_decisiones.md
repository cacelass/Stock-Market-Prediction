# Decisiones sobre módulos huérfanos (2026-11-16)

Módulos creados pero no integrados en el pipeline de apuestas. Se revisó su
impacto potencial en Brier/CLV antes de integrar.

| Módulo | Impacto Brier/CLV | Decisión | Evidencia |
|---|---|---|---|
| `betting/non_transitive` | Brier/CLV idénticos por construcción (solo diagnóstico) | **No integrar** | `reports/triads_ah_compare.json`: decision DOCUMENTAR_BASELINE; CLV dirección -0.125% vs nonfavorite +3.70% |
| `models/residual_model` | Empeora Brier (-0.006 a -0.010) en laliga2 | **No integrar como primario**; solo filtro/diagnóstico | prueba walk-forward sobre `matches_laliga2_features` |
| `betting/market_selector` | **No mejora CLV**: ΔCLV high−all +0,75 pp con IC95 [−0,55, +1,09] pp (n_high=287; 1.441 OOS) | **No integrar**: el CLV no supera la regla predeclarada; queda como diagnóstico | `reports/market_selector_offline.json`, `docs/market_selector_decision.md` |
| `betting/bookmaker_efficiency` | **No mejora**: la mejor casa por Brier empeora la prob media en 6/8 ligas (delta +0.0001 a +0.0038) | **No integrar** como referencia de mercado | `reports/bookmaker_efficiency_exp.txt` |
| `models/contextual_meta` | **Empeora** Brier: +0.0419 vs promedio fijo en laliga2 | **No integrar** | `reports/contextual_meta_exp.txt` |
| `ensemble/calibration` | Isotonic no mejora: Δ −0.0009 (laliga2), +0.0020 (premier), +0.0010 (seriea) vs raw; peor que cal actual en laliga2 | **No integrar por redundancia** | `reports/ensemble_calibration_exp.txt` |
| `monitoring/model_monitor` | No cambia Brier/CLV; mejora salida operativa | **Integrado** como `make monitor-model` (corregidos calibración, zonas, CLV, adapter) | `harness/progress/explorer-MONITOR-001.md` |
| `risk/sizing_uncertainty` | No cambia Brier/CLV; mejora sizing | **Integrado** como opt-in `EDGEBET_IC_SIZING=1` | `tests/test_scan_sizing_ic.py` |
| `risk/portfolio_engine` | No cambia Brier/CLV; mejora riesgo | **Integrado** como opt-in `EDGEBET_CORR_CAP=1` | `tests/test_scan_correlation_cap.py` |
| `risk/robust_kelly` | No cambia Brier/CLV; mejora sizing | **Integrado** como opt-in `EDGEBET_ROBUST_KELLY=1` | `tests/test_scan_robust_kelly.py` |
| `betting/ev_calibration` | No cambia Brier/CLV; mejora auditoría de edge | **Integrado** como `make ev-calibration` | `tests/test_ev_calibration_task.py` |
| `betting/stale_odds` | Detecta cuotas retrasadas; requiere snapshots `updated_at` por bookmaker | **No integrar**: el pipeline no guarda latencia de actualización | `explorer-ORPHAN-001.md` |
| `betting/odds_alignment` | Valida H/A swap; mejora la salida | **Pendiente** de cablear en scan (requiere equipos + dict de cuotas) | `explorer-ORPHAN-001.md` |

## Notas

- `MODEL-005` (2026-11-20): adaptación objetiva de Constantinou 2022 (ratings
  Maher + red bayesiana sobre goles) evaluada para AH en 8 ligas walk-forward:
  empeora al DC de producción (pooled ΔBrier +0,00939, Δlog-loss +0,02043,
  IC95<0; 0/8 ligas mejoran). El CLV se reporta descriptivo (common same-side
  Δ=0) y no es evidencia. Queda como diagnóstico; no se conecta. No se
  replican los pi-ratings ni la BN híbrida posesión/tiros del paper de 2022.
  Evidencia: `reports/ah_ratings_bn.json`, `docs/ah_ratings_bn_decision.md`.
- `DATA-LONG-001` crea `edgebet/data/bookmaker_long.py`: convierte parquets
  wide (BWH/BWD/BWA) a filas por bookmaker. `clv` y `latency` son 0.0 porque
  los datos históricos no los tienen. Habilita `bookmaker_efficiency` para
  Brier/ECE, no para CLV real.
- La regla aplicada: si el módulo no mejora Brier/CLV medido, no se integra;
  se documenta y se deja como diagnóstico/experimental.

## Resto de huérfanos (no integrados por diseño)

Estos módulos no se conectan al pipeline porque son diagnóstico, modelos
alternativos no evaluados o infraestructura de apoyo. No se borran: se
mantienen como experimental/diagnóstico, con sus tests.

| Grupo | Módulos | Razón |
|---|---|---|
| Modelos alternativos | `goal_hazard`, `hawkes_process`, `copula_scoreline`, `bivariate_poisson`, `com_poisson`, `temporal_xt`, `referee_effect`, `tactical_matchup`, `lineup_impact`, `lineup_uncertainty`, `next_match_xg` | **No aportan**: `reports/compare_goal_models.json` da ΔBrier máximo −0.00023 (DC vs Poisson) y Skellam +0.00002; `referee`/`lineup` requieren datos que no existen (100% NaN) |
| Sizing / riesgo | `black_litterman`, `circuit_breakers`, `hedge`, `kelly_market`, `multi_asset_kelly`, `portfolio`, `risk_of_ruin` | `hedge` **aporta** (ROI −1.60%→+1.04%, maxDD 67.5%→23.1%) y ya anota en scan; falta liquidar. `kelly_market` **empeora** (growth 6.7e-5→1.8e-5). El resto solapa o no está medido |
| Diagnóstico | `alpha_decay`, `draw_anomaly`, `edge_fragility`, `odds_surface`, `price_surface`, `information_latency`, `market_monitor`, `market_inefficiency_engine`, `drift_classification`, `signal_validator` | **No aportan**: `draw_anomaly` duplica el guard DRAW-003; `edge_fragility` equivale a min-edge 3pp ya dinámico; `price_surface` coherencia siempre 1.0; `alpha_decay`/`information_latency` necesitan datos intraday inexistentes; `signal_validator` solapa con `scan_validation` |
| Calibración | `calibration/hierarchical`, `calibration/market_calibrate`, `ensemble/ensemble_calibrated` | `train_clean` ya calibra; no hay evidencia de mejora |
| Benchmark one-off | `benchmark/eval_lit*`, `benchmark/benchmark_ml`, `benchmark/benchmark_online`, `benchmark/tune_lightgbm` | Scripts de evaluación puntual, no pipeline |
| Sin tests | `models/tabnet`, `ft_transformer`, `tab_transformer`, `quality/*`, `api/*` | Candidatos a limpieza; no se conectan sin tests |
| Operativo | `web/dashboard`, `visualization/visualize`, `sentiment/*`, `research/*`, `stats/multiple_testing` | Ya cubiertos por dashboard/audit o fuera del camino de apuestas |

**Regla aplicada:** si un módulo no demuestra que **aporta** en algún sentido
(Brier, CLV, calibración, fórmula, backtest, calidad de salida, sizing, riesgo
latencia u operación), no se conecta. Se documenta aquí y se deja como
diagnóstico.

## Tickets de la sesión (2026-11-16)

Todos cerrados con evidencia en `harness/progress/history.md`:

| Ticket | Decisión |
|---|---|
| DEVIG-001 | Unificar devig (re-exports) → sin cambio Brier/CLV |
| METRIC-001 | Brier parcial: helper binario + 2 conversiones |
| CONFIG-001 | URL pública y CORS configurables |
| DATA-LONG-001 | Builder long-format por bookmaker |
| EXP-BOOKMAKER-EFF-001 | No integrar (mejor casa empeora 6/8 ligas) |
| MONITOR-001 | `make monitor-model` corregido y cableado |
| SIZING-001 | Stake por IC de ΔBrier (opt-in) |
| CORR-001 | Cap de correlación (opt-in) |
| EXEC-001 | EV realizable por P(ejecución) (opt-in) |
| SHADOW-001 | Shadow bets (opt-in) |
| EV-CAL-001 | `make ev-calibration` |
| RK-001 | Kelly robusto (opt-in) |
| BAYES-EDGE-001 | Intervalo bayesiano del EV (opt-in) |
| HEDGE-001 | Liquidación del hedge con lock return |
