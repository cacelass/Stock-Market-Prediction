# Model improvement report (evidence-based)

Date: 2026-12-11  
Scope: assess whether recent repo changes improved the predictive model / trading performance.  
Constraint: no commits/push, no harness start/finish, no fabricated numbers.

## 1) Baseline (existing reports, pre-rerun)

Primary OOS baseline: `reports/backtest/VIABILIDAD.md` (generated 2026-08-11, git HEAD version).  
Method: per-ticker RandomForest retrained on first 70% chronological data, evaluated on last 30% (never seen), 0.1% commission + 0.05% slippage per side, signal threshold calibrated on last 20% of train (grid 0.51–0.70, max Sharpe). Same as `make viabilidad` / `inversion/trading/viabilidad.py`.

| Ticker | OOS return (baseline) | Buy&hold | Threshold | Sharpe | MaxDD | Win rate | Trades | Test window |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| AAPL | 112.98% | 111.28% | 0.58 | 0.65 | -33.36% | 32.28% | 1 | 2020-12-03 → 2026-03-25 |
| MSFT | 43.95% | 80.90% | 0.55 | 0.41 | -32.06% | 46.51% | 19 | 2020-12-03 → 2026-03-25 |
| GOOGL | 77.64% | 222.02% | 0.56 | 0.55 | -42.09% | 49.39% | 17 | 2020-12-03 → 2026-03-25 |
| AMZN | 84.18% | 32.87% | 0.68 | 0.53 | -43.49% | 33.33% | 1 | 2020-12-03 → 2026-03-25 |
| META | 37.73% | 258.52% | 0.57 | 0.45 | -51.46% | 55.01% | 10 | 2022-07-18 → 2026-03-25 |
| TSLA | 186.03% | 28.66% | 0.51 | 0.77 | -61.14% | 51.76% | 61 | 2021-12-20 → 2026-03-25 |
| NVDA | 0.00% | 1237.65% | 0.64 | 0.00 | 0.00% | 0.00% | 0 | 2020-12-03 → 2026-03-25 |
| **CARTERA** | **77.50%** | **281.70%** |  | **0.48** | **-37.66%** | **38.33%** | **109** | 2020-12-03 → 2026-03-25 |

Other stored baseline metrics (reports/):
- Walk-forward (`reports/walk_forward.csv`, 5 folds): AUC mean±std AAPL 0.520±0.050, MSFT 0.576±0.031, GOOGL 0.626±0.055, AMZN 0.573±0.039, META 0.564±0.075, TSLA 0.564±0.036, NVDA 0.501±0.036. Accuracy mean AAPL 0.567, MSFT 0.596, GOOGL 0.645, AMZN 0.596, META 0.582, TSLA 0.563, NVDA 0.491.
- Previous walk-forward before retuning (`reports/walk_forward_antes_retuning.csv`): AUC AAPL 0.483, MSFT 0.571, GOOGL 0.590, AMZN 0.563, META 0.541, TSLA 0.562, NVDA 0.503 (shows retuning helped WF AUC for most tickers historically; this is not a recent change).
- Calibration (`reports/calibration_by_regime.csv`): overall slope 0.162 (CI  -0.009 to 0.329), slope!=1 significant (True) => model probabilities are poorly calibrated; liquid bucket slope 0.185, illiquid/mid CIs wide.
- Confidence thresholds (`reports/confianza_thresholds.csv`): only GOOGL showed attractive precision/Sharpe at moderate thresholds (e.g. 0.55: 55.1% win, Sharpe 1.28, 14 trades) but small sample; NVDA/AAPL/META mostly no-trade at high thresholds.
- In-sample backtest (`reports/backtest/backtest_report.md`, generated 2026-08-02) was explicitly invalidated by VIABILIDAD as overfit (e.g. AAPL 1,722,124% in-sample vs 112.98% OOS baseline).

## 2) Recent repo changes inspected

Git history (last 10): `4af378c`, `3e839d7 feat: implement high-value adapt-paper improvements`, `231aa92`, `b685748`, `fd661c2`, `d326e7c`, `2f2a97a`, `8e5165d feat(PAPER-IMPL): implement and evaluate 16 paper-derived modules; close PAPER-0692`, ...

### Changes that could affect performance

- **`3e839d7` (code files only):** `inversion/evaluation/strategy_benchmark.py` (slice_metrics + cost-adjusted return helper), `inversion/features/volatility.py` (added `clustering_index`/`add_clustering_features`), `inversion/risk/evt.py` (empirical VaR/ES baseline), `inversion/risk/robust_kelly.py` (relative-regret Kelly option), plus test/doc.  
  **Pipeline impact:** none on production prediction/training/backtest. `add_clustering_features` is defined but not imported/used anywhere outside `inversion/features/volatility.py` (`grep` confirms). No changes to `main.py`, `inversion/features/build_features.py` (stock `add_derived_features`), `train_model.py`, `predict_model.py`, `make_dataset.py`, `backtest_engine.py`, `trading/viabilidad.py`, or signal logic.

- **`8e5165d` (non-test/doc code files):** added new standalone modules: `lstm_predictor.py`, `sarf.py`, `tsfm_baseline.py`, `exaone_finance.py`, DRL modules (`rl/*`), `trading/volts.py`, `trading/ensemble_strategy.py`, `sentiment/financial_sentiment.py`, `sentiment/stock_emotions.py`, `ensemble/*`, `regime/temporal_clustering.py`, `walk_forward_framework.py`, `candle_backtest.py`, etc.  
  **Pipeline impact:** no evidence these are wired into the production RF+VADER pipeline that produces the reported OOS/walk-forward metrics. They are additive/experimental modules with their own tests.

- **Uncommitted working-tree changes:** 39 modified files total; all inspected changes relevant to stock pipeline were limited to `inversion/features/build_features.py` adding only a deprecation comment (`# DEPRECATED...`) — no functional change. Other modified files are sports/multi-market/calibration/feature-selection modules not used by the stock OOS pipeline.

**Conclusion on code changes:** the predictive model/training pipeline used for the reported backtest/walk-forward was **not materially changed** by recent commits or current working-tree modifications.

## 3) Reproducible current measurement (run now)

Command run (existing project script, RF retrain per ticker, quick):  
`uv run python - <<'PY' ... runpy.run_path('inversion/trading/viabilidad.py', run_name='__main__') ... PY`  
(Equivalent to `make viabilidad` / `python inversion/trading/viabilidad.py`; required a small local import-chain workaround because `inversion/models/__init__.py` imports tuning/optuna and `optuna` is not installed in this environment. No model code changed.)

Result (generated 2026-12-11 by rerun):

| Ticker | OOS return (current run) | Buy&hold | Threshold | Sharpe | MaxDD | Win rate | Trades | Test window |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| AAPL | 109.59% | 111.28% | 0.54 | 0.64 | -33.36% | 51.75% | 1 | 2020-12-03 → 2026-03-25 |
| MSFT | 15.51% | 80.90% | 0.55 | 0.23 | -39.40% | 48.85% | 23 | 2020-12-03 → 2026-03-25 |
| GOOGL | 45.20% | 222.02% | 0.54 | 0.40 | -40.39% | 51.96% | 23 | 2020-12-03 → 2026-03-25 |
| AMZN | 70.99% | 29.54% | 0.52 | 0.46 | -49.55% | 50.96% | 31 | 2020-09-09 → 2026-03-25 |
| META | 20.43% | 258.52% | 0.51 | 0.32 | -51.46% | 53.23% | 37 | 2022-07-18 → 2026-03-25 |
| TSLA | 116.67% | 28.66% | 0.52 | 0.63 | -59.29% | 50.70% | 35 | 2021-12-20 → 2026-03-25 |
| NVDA | 47.17% | 1237.65% | 0.61 | 0.69 | -15.24% | 57.14% | 1 | 2020-12-03 → 2026-03-25 |
| **CARTERA** | **60.79%** | **281.23%** |  | **0.48** | **-41.24%** | **52.09%** | **151** | 2020-09-09 → 2026-03-25 |

## 4) Before/after comparison (honest)

| Metric | Baseline (stored report) | Current rerun | Delta | Interpretation |
|---|---:|---:|---:|---|
| OOS cartera return | 77.50% | 60.79% | -16.71 pp | Worse, but **not model-caused** (see below) |
| OOS cartera vs buy&hold | 77.50% vs 281.70% | 60.79% vs 281.23% | still underperforms | No improvement |
| Tickers beating buy&hold (OOS) | 3/7 | 2/7 | -1 | Worse |
| Cartera Sharpe | 0.48 | 0.48 | 0.00 | Unchanged |
| Cartera MaxDD | -37.66% | -41.24% | -3.58 pp | Worse |
| Cartera win rate | 38.33% | 52.09% | +13.76 pp | Higher, but with different trade mix |
| Cartera trades | 109 | 151 | +42 | Different thresholds/trade selection |
| Hybrid cartera return | 0.00% (0 trades, degenerate sentiment) | 19.65% (47 trades) | +19.65 pp | Data-coverage change, not model improvement |

Why the numbers moved despite no pipeline code change:
- Buy&hold and test windows moved (AMZN B&H 32.87%→29.54%, AMZN window start 2020-12-03→2020-09-09, CARTERA window start shifted). This indicates different underlying data rows / dataset state at rerun time.
- Calibrated thresholds changed materially (AAPL 0.58→0.54, AMZN 0.68→0.52, GOOGL 0.56→0.54, META 0.57→0.51, NVDA 0.64→0.61), which changes trade counts and returns. With unchanged model code but shifted data/calibration window, this is expected instability, not improvement.
- Hybrid signal went from degenerate (0 trades, sentiment all-zero over test in stored report) to 47 trades / 19.65% return, indicating sentiment coverage changed in the data used by the rerun.

Therefore the delta is **not attributable to recent model changes**.

## 5) Conclusion

- **Model improvement from recent repo changes: none evidenced.**
- Recent commits added evaluation/risk utilities and many standalone experimental modules, but did **not** change the production RF+VADER predictive pipeline or wire new models/features into it.
- The only pipeline-adjacent code touched (`inversion/features/volatility.py`) added `add_clustering_features` that is currently unused.
- Reproduced OOS measurement (`inversion/trading/viabilidad.py`) still shows the strategy **underperforming buy&hold** materially (cartera 60.79% vs 281.23%, Sharpe 0.48, 2/7 tickers beat B&H). Stored baseline also underperformed (77.50% vs 281.70%).
- Predictive quality remains weak/unstable by stored metrics: walk-forward mean AUCs ~0.50–0.63 (NVDA ~0.50), calibration slope ~0.16 overall (miscalibrated probabilities), and OOS threshold/trade selection is unstable across runs/data windows.
- Practical read: no deployable improvement; recent work expanded research surface area but did not move the production model's OOS edge.

## Evidence / commands

- Inspected: `git log --oneline -10`, `git show --name-only` for `3e839d7` and `8e5165d`, `git diff` on pipeline files, grep for `add_clustering_features`.
- Read baselines: `reports/backtest/VIABILIDAD.md` (HEAD), `reports/backtest/backtest_report.md`, `reports/walk_forward.csv`, `reports/walk_forward_antes_retuning.csv`, `reports/confianza_thresholds.csv`, `reports/calibration_by_regime.csv`, `docs/research/adapt_papers_implementation_report.md`.
- Executed: `uv run python ... runpy.run_path('inversion/trading/viabilidad.py', run_name='__main__')` (OOS rerun; succeeded after stub workaround for missing `optuna` import chain; no code edits).

## 6) Pass 2 (second check, 2026-12-11)

### What changed since Pass 1 report

Git state inspected: `git log --oneline -10` shows `a41bd18 feat: incremental adapt-paper improvements (pass 2)` (after the Pass 1 report commit `00b9dcb`) plus later `chore(harness): checkpoint paper review progress` commits with no predictive-pipeline code changes. `git status --short` also shows **uncommitted** working-tree changes.

Code changes inspected:
- **Committed (`a41bd18`)**: added `inversion/features/imbalance_handler.py` (`jitter` minority-oversampling option) and `inversion/features/regime_detection.py` (`confirm_regimes` persistence/confirmation helper), plus `tests/test_adapt_papers_pass2.py` and `docs/research/adapt_papers_implementation_report_pass2.md`.
- **Uncommitted (working tree)**: modified `inversion/evaluation/strategy_benchmark.py` (adds `break_even_hit_rate`, `timing_expected_value`), `inversion/risk/evt.py` (adds `scale_var_es_horizon`), `inversion/backtest/walk_forward_framework.py` (adds `validate_no_lookahead`), and `inversion/features/build_features.py` (2-line deprecation comment only). Untracked `tests/test_adapt_papers_pass3_eval_risk.py` exists. Many other modified files are sports/multi-market/calibration/feature-selection modules (not part of the stock OOS pipeline).

### Wiring check (actual predictive/trading pipeline)

Searched for the new helpers in the production stock pipeline entrypoints/modules:
- `grep -R "imbalance_handler|jitter|confirm_regimes|detect_regimes|break_even_hit_rate|timing_expected_value|scale_var_es_horizon|validate_no_lookahead|add_clustering_features|clustering_index" main.py inversion/data/make_dataset.py inversion/features/build_features.py inversion/models/train_model.py inversion/models/predict_model.py inversion/trading/viabilidad.py inversion/backtest/backtest_engine.py` => **no matches**.

Pipeline files with no functional predictive change: `main.py`, `inversion/data/make_dataset.py`, `inversion/models/train_model.py`, `inversion/models/predict_model.py`, `inversion/trading/viabilidad.py` unchanged; `inversion/features/build_features.py` diff is comment-only.

### Measurement

- **Small credible measurement run (new isolated helpers):** `uv run pytest -q tests/test_adapt_papers_pass3_eval_risk.py` → `6 passed in 0.81s` (2026-12-11). This confirms the uncommitted eval/risk/look-ahead helpers behave as unit-tested; it does **not** measure trading/model performance.
- **OOS predictive performance rerun:** **not rerun** in Pass 2 because no material change was wired into the stock training/prediction/backtest pipeline. A rerun would measure data-window/noise drift (as observed in Pass 1) rather than model improvement.
- **Current evidenced performance remains unchanged from Pass 1:** OOS cartera **60.79%** vs buy&hold **281.23%** (Sharpe 0.48, MaxDD -41.24%, 2/7 tickers beat B&H), per the Pass 1 rerun of `inversion/trading/viabilidad.py`; stored baseline report remained 77.50% vs 281.70%.

### Conclusion (Pass 2)

- **No measurable predictive-model improvement in Pass 2.**
- Pass 2 / pass-3 work added isolated imbalance/regime/evaluation/risk/validation helpers (some uncommitted), but they are **not wired** into the actual stock training/prediction pipeline (`main.py`, `make_dataset.py`, `build_features.py`, `train_model.py`, `predict_model.py`, `viabilidad.py`).
- Therefore the production model's OOS edge is unchanged in evidence: still materially underperforms buy&hold (60.79% vs 281.23%, Sharpe 0.48). Any next claim of improvement requires wiring a change into the pipeline and rerunning `inversion/trading/viabilidad.py` (or an equivalent OOS evaluation) with before/after numbers.

## 7) Pass 3 (third check, 2026-12-11)

### What changed (inspected)

Git commits inspected (`git show --name-only`):
- `c519fd4 feat: adapt models/ensemble pass3 (DMS/AE weighting)` — changed `inversion/ensemble/weighted_ensemble.py`, `inversion/models/predict_ensemble.py`, added `tests/test_adapt_papers_pass3.py` and report.
- `becb9f3 feat: adapt features/sentiment pass3 and stabilize model imports` — changed `inversion/features/sentiment_features.py`, `inversion/features/market_features.py`, `inversion/models/__init__.py` (lazy-load exports), added tests/report.
- `ce39238 feat: adapt eval/risk improvements (pass 3)` — changed `inversion/risk/evt.py`, `inversion/backtest/walk_forward_framework.py`, `inversion/evaluation/strategy_benchmark.py`, added tests/report.

### Wiring check (actual predictive/trading pipeline)

Searched production entrypoints/pipeline files (`main.py`, `inversion/data/make_dataset.py`, `inversion/features/build_features.py`, `inversion/models/train_model.py`, `inversion/models/predict_model.py`, `inversion/trading/viabilidad.py`, `inversion/backtest/backtest_engine.py`):

- **Sentiment/market feature helpers NOT wired:** no references to `add_sentiment_dynamics_features`, `add_emotion_features`, `add_predictability_features` outside `inversion/features/sentiment_features.py` and `inversion/features/market_features.py`. They cannot affect training/prediction/OOS metrics.
- **Eval/risk helpers NOT wired:** no references to `break_even_hit_rate`, `timing_expected_value`, `scale_var_es_horizon`, `validate_no_lookahead` in the production pipeline files listed above.
- **Ensemble change IS wired into the ensemble prediction path:** `inversion/models/predict_model.py` imports `predict_ensemble` (ensemble mode). `predict_ensemble.py` now loads `ensemble_config_<T>.json` weights via `_load_ensemble_weights()` and applies weighted average (AE, 2110.11156v3) instead of always equal-averaging. `weighted_ensemble.py` normalization fixed (divide by weight sum, not model count) and `select_model_dms()` added.
- **But the reported OOS baseline pipeline is unchanged:** `inversion/trading/viabilidad.py` (source of the main OOS cartera metrics) trains its own RF per ticker and does **not** use `predict_ensemble`/weighted ensemble. `main.py`/RF train/predict path also unchanged functionally.

### Measurement (evidence)

1. **Targeted tests (pass 3):** `uv run pytest tests/test_adapt_papers_pass3.py tests/test_adapt_papers_pass3_features_sentiment.py tests/test_adapt_papers_pass3_eval_risk.py -q` → `16 passed in 1.61s` (2026-12-11).

2. **Real wiring-effect measurement (saved ensemble models, 4 tickers with ensemble config/models on disk: AAPL/AMZN/GOOGL/META):** compared old behavior (equal average) vs new behavior (config weights applied by `predict_ensemble._load_ensemble_weights`) on the same saved models and the same last-30% chronological slice of `data/interim/features_<T>_ml_ready.csv` (`target_direction_5d`). This measures the effect of the pass-3 weighting change only (not a retrain, not the RF viabilidad pipeline).

| Ticker | n_test | pos_rate | AUC equal (old) | AUC weighted (new) | ΔAUC (new-old) | Acc equal (old) | Acc weighted (new) | ΔAcc | Weights used |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| AAPL | 1332 | 0.3213 | 0.649455 | 0.650662 | +0.001207 | 0.743243 | 0.731982 | -0.011261 | rf_tech 0.7, hgb 0.1, rf_sent 0.2 |
| AMZN | 1392 | 0.3261 | 0.681690 | 0.586488 | -0.095202 | 0.705460 | 0.538793 | -0.166667 | rf_tech 0.1, rf_sent 0.9 |
| GOOGL | 1332 | 0.3431 | 0.598822 | 0.614497 | +0.015675 | 0.716967 | 0.695946 | -0.021021 | rf_tech 0.3, hgb 0.1, rf_sent 0.6 |
| META | 926 | 0.3952 | 0.658704 | 0.604942 | -0.053762 | 0.709503 | 0.576674 | -0.132829 | hgb 0.1, rf_sent 0.9 |
| **Mean** |  |  | **0.647168** | **0.614147** | **-0.033021** | **0.718793** | **0.635849** | **-0.082944** |  |

Caveats (important): this is a weighting-scheme delta on pre-existing saved models; the last-30% slice may overlap with the data used when those ensemble models/weights were trained/optimized, so it is **not** a clean OOS retrain. But it is direct evidence of the pass-3 behavior change: applying the saved "optimized" weights is worse than the old equal average on 2/4 tickers by AUC and 4/4 by accuracy (mean ΔAUC -0.033, mean ΔAcc -0.083). The saved config files themselves already showed mixed `ensemble_optimized_auc` vs `ensemble_3model_auc` (AMZN/META optimized worse).

3. **Main RF OOS metric (viabilidad) not rerun:** no material change to `inversion/trading/viabilidad.py` or the RF feature/training/prediction path it uses. Rerunning would measure data-window drift, not a pass-3 model improvement (same reasoning as Pass 2). Current evidenced RF OOS performance remains: cartera **60.79%** vs buy&hold **281.23%** (Sharpe 0.48, MaxDD -41.24%, 2/7 tickers beat B&H), per Pass 1 rerun.

### Conclusion (Pass 3)

- **No evidenced predictive improvement from Pass 3.** Pass 3 wiring/normalization for ensemble weights is real (tests pass; behavior changes), but on the 4 saved ensemble configs it performs **worse on average** than the previous equal-average ensemble (mean ΔAUC -0.033, mean ΔAcc -0.083; AMZN/META materially worse).
- **No impact on the main reported OOS metric.** The RF+VADER viabilidad pipeline (the project's reported OOS baseline) was not changed; its evidenced result remains 60.79% vs 281.23% buy&hold.
- **Sentiment/market new features are not wired** (`add_sentiment_dynamics_features`, `add_emotion_features`, `add_predictability_features`) and **eval/risk helpers are not wired** (`scale_var_es_horizon`, `validate_no_lookahead`, `break_even_hit_rate`, `timing_expected_value`) into the predictive pipeline; they add no measured performance.
- **Practical read:** pass 3 improved code correctness for ensemble weight application but did not improve measured model performance; the saved "optimized" weights look overfit/unstable and should be revalidated (or defaulted to equal weighting) before treating the weighted ensemble as an improvement.
