# Changelog

## [0.1.34] — 2026-12-17

### Añadido

- Revisión individual de los 700 papers ingeridos (backlog 784/784 cerrado): decisiones adopt/adapt/discard por nota, decenas de decisiones prefijadas por keyword corregidas contra el código real.
- Módulos opt-in derivados de papers: `models/meta_label.py`, `trading/topk_strategy.py`, `trading/log_optimal_rebalance.py`, `risk/worst_case_cvar.py`, `features/trend_ratios.py`, `features/relative_strength.py`, `features/range_volatility.py`, `features/candle_features.py`, `features/market_embedding.py`, `features/factor_rrqr.py`, `features/neutralization.py`, entre otros.
- Pipeline de noticias/sentimiento usable en vivo: `sentiment/pipeline.py` (TZ-safe, sin fuga post-cierre, HTML stripping, archivo diario acumulativo), interfaz social CSV.
- Mandato de fondo `docs/research/fund_mandate.md` con D1–D11 aprobadas.

### Cambiado

- `predict_ensemble` usa pesos iguales por defecto (shrinkage opt-in); `include_rrqr=True` por defecto en entrenamiento pooled; asignación top-k semanal como default en `allocate_capital` cuando hay probabilidades (aprobado por el usuario, paper-only).
- `train_calibrated_rf` usa TimeSeriesSplit (antes cv=5 barajado) y cablea el bloque de validación.

### Corregido

- Fugas `inf` en `obv_change`; Bollinger degeneradas (`bb_upper==ma_50`); `oc_range` duplicado de `return`.
- Imports muertos de módulos deportivos desaparecidos; `optuna` opcional blindado en `inversion/tuning/`; API SENT-002 restaurada en `sentiment/analyzer.py`.

## [0.1.33] — 2026-12-09

### Añadido

- CAL-009: calibración condicional por régimen con pendientes de recalibración por segmento y bootstrap clusterizado (fecha/ticker). Veredicto: las probabilidades OOS están severamente sobreconfiadas (a≈0.16), pero condicionar por régimen/liquidez no mejora el Brier frente a Platt global (Δ +0.00115, IC [+0.00060, +0.00164]).

## [Unreleased] — 2026-08-01

### Añadido

- EDA del dataset principal (DATA-001)

## [Unreleased] — 2026-08-01

### Añadido

- EDA del dataset principal (DATA-001)

## [Unreleased] — 2026-08-25

### Añadido

- feat(model): feature importance, confianza con umbral y walk-forward honesto (IMP-001)

## [Unreleased] — 2026-08-25

### Añadido

- feat(model): re-tuning Optuna con features actuales y walk-forward validado (IMP-002)

## [Unreleased] — 2026-08-25

### Añadido

- feat(tuning): Optuna optimiza sobre walk-forward en vez de split único (IMP-003)

## [Unreleased] — 2026-08-25

### Añadido

- fix(tests): parchear ARTIFACTS_DIR para que tuning no escriba artefactos reales (IMP-004)

## [Unreleased] — 2026-08-25

### Añadido

- feat(model): modelo global pooled comparado contra por-ticker en walk-forward (IMP-005)

## [Unreleased] — 2026-08-25

### Añadido

- feat(model): enrutado híbrido — pool como fallback para tickers sin señal propia (IMP-006)

## [Unreleased] — 2026-08-26

### Añadido

- feat(model): comparación de clases de modelo y calibración — veredictos documentados (MOD-001)

## [Unreleased] — 2026-08-26

### Añadido

- feat(sentiment): fetcher NewsAPI.ai en vivo + puntuación de noticias reales (SENT-006)

## [Unreleased] — 2026-08-26

### Añadido

- docs: README y PRD al día con el ciclo de mejora del modelo (DOC-001)

## [Unreleased] — 2026-08-26

### Añadido

- fix(types): mypy estricto en verde para pooled, fetch y re-exports (FIX-001)

<<<<<<< HEAD
## [Unreleased] — 2026-10-12

### Añadido

- feat(sentiment): cobertura real de noticias y docs honestas (SENT-005)

## [Unreleased] — 2026-10-12

### Añadido

- feat(sentiment): limpiar datos sintéticos, pipeline noticias reales, fixes warnings (SENT-005)

## [Unreleased] — 2026-10-12

### Añadido

- fix(tests): scaler conserva feature names, elimina warnings sklearn (SENT-005)

## [Unreleased] — 2026-10-12

### Añadido

- fix(tech-debt): pkl gitignore, bandit CI, dead imports, stale reports (SENT-005)
=======
## [Unreleased] — 2026-10-13

### Añadido

- HAR features in volatility model (+0.011 R2, 7/7 tickers) (EXP-007)
>>>>>>> origin/desarrollo

## [Unreleased] — 2026-10-29

### Añadido

- feat: Markov chains + HMM regime detection and signal filtering (MARKOV-001)

## [Unreleased] — 2026-12-09

### Añadido

- Event Store y cadena de eventos auditable (AUDIT-001)

## [Unreleased] — 2026-12-09

### Añadido

- Evaluate paper: Decomposing Crowd Wisdom (calibration dynamics) (PAPER-0034)

