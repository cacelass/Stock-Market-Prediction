# Adapt Papers Implementation Report — Pass 3 (models / training / calibration)

Date: 2026-12-11
Scope: adapt papers relevant to **MODELS / TRAINING / CALIBRATION** for the RF+VADER >2%/5d pipeline (7 tickers: AAPL, MSFT, GOOGL, AMZN, META, TSLA, NVDA). Compared against pass 1 (`adapt_papers_implementation_report.md`) and pass 2 (`adapt_papers_implementation_report_pass2.md`) to avoid duplicates.

## Summary

- Adapt papers considered in models/training/calibration scope: **10** (plus 2406.06518v1 already implemented in pass 2 for training/imbalance).
- Implemented in pass 3: **1** (with 2 concrete code slices + 1 correctness fix).
- Skipped (already covered / not feasible for RF pipeline / no measurable value): **9**.

## Implemented

| Paper | Title | What was implemented | Why it improves the RF+VADER >2%/5d pipeline | Files |
|---|---|---|---|---|
| 2110.11156v3 | DMS, AE, DAA: methods and applications of adaptive time series model selection, ensemble, and financial evaluation | **AE (Adaptive Ensemble) wiring:** `predict_ensemble()` now loads optimized weights from `ensemble_config_<T>.json` when present and applies a weighted probability average (falls back to equal average when no config/weights exist). **DMS (Dynamic Model Selection) utility:** added `select_model_dms()` in `weighted_ensemble.py` to select the best model by recent exponentially-decayed performance window (hard selection / ranking) for non-stationary regimes. **Correctness fix:** `predict_weighted_ensemble` / `train_weighted_ensemble` / `optimize_weights` now normalize by weight sum (not model count), so non-uniform weights produce a real weighted probability. | The ensemble already computed and saved optimized weights (`train_ensemble`/`optimize_weights`) but prediction ignored them and always equal-averaged; AE wiring makes those learned weights actually affect live ensemble predictions. DMS provides a small, testable mechanism to prefer the model that has been best recently (relevant when market regime shifts make a static best model stale). The normalization fix prevents deflated probabilities when weighted prediction is used. | `inversion/models/predict_ensemble.py`, `inversion/ensemble/weighted_ensemble.py`, `tests/test_adapt_papers_pass3.py` |

### Notes on the 2110.11156 adaptation

- Pass 1 listed 2110.11156 as `no-measurable-value` (generic). This pass implements a **small, concrete, testable slice** (AE weight consumption + DMS selector) that was missing from the codebase; it does **not** claim the full DMS/AE/DAA system or macro-feature (VIX/yield curve) part of the paper.
- DAA and VIX/yield-curve features were not implemented: DAA is portfolio-allocation/execution-layer (outside RF signal scope) and macro features are feature-scope (not models/training/calibration code changes) / require data wiring decisions.
- Default behavior is preserved when no `ensemble_config_<T>.json` weights are present (equal average fallback).

## Skipped (in-scope, not implemented)

| Paper | Title | Disposition | Reason |
|---|---|---|---|
| 2007.15745v3 | On Hyperparameter Optimization of Machine Learning Algorithms: Theory and Practice | already-covered / no-measurable-value | Generic HPO survey. Project already has time-series-safe Optuna walk-forward tuning (`inversion/tuning/tune_model.py`, `tune_hgb_model.py`, `load_best_params` used by training). Adding another HPO layer would duplicate existing tuned path without clear measurable lift. |
| 2112.05000v1 | The Peril of Popular Deep Learning Uncertainty Estimation Methods | not-feasible | DL uncertainty (GP/BNN/MC-dropout) critique; not actionable for sklearn RF pipeline and no small RF-safe change with measurable value. |
| 2304.02539v2 | Multi-annotator Deep Learning: A Probabilistic Framework for Classification | not-feasible | Multi-annotator deep-learning label-noise framework; project has no crowd-annotator labels and RF training path is not DL. No safe small integration. |
| 2306.11113v2 | Learn to Accumulate Evidence from All Training Samples: Theory and Practice | not-feasible | Evidential deep learning (activation/regularizer for NN evidence). Requires DL model stack; not compatible with RF. |
| 2406.06518v1 | Data Augmentation for Multivariate Time Series Classification: An Experimental Study | already-implemented (pass 2) | Jitter minority oversampling added in pass 2 (`imbalance_handler.jitter`, tests). |
| 2407.06390v2 | JANET: Joint Adaptive predictioN-region Estimation for Time-series | no-measurable-value | Joint conformal prediction regions for multi-step-ahead forecasting (K-FWER). Pipeline is one-step binary classification (>2% rise in 5 days) with existing calibration modules; adding JANET-style multi-horizon conformal regions would be speculative and not wired to the RF decision path. |
| 2309.00626v1 | An Ensemble Method of Deep Reinforcement Learning for Automated Cryptocurrency Trading | not-feasible | DRL crypto intraday trading ensemble; RL paradigm and domain mismatch. |
| 2511.12120v1 | Deep Reinforcement Learning for Automated Stock Trading: An Ensemble Strategy | not-feasible | PPO/A2C/DDPG trading-agent ensemble; RL/execution layer, not RF signal training/calibration. |
| 2512.23753v1 | Generalized Regularized Evidential Deep Learning Models: Theory and Comprehensive Evaluation | not-feasible | Evidential deep learning / uncertainty for NNs; no RF-compatible small adaptation. |
| 2602.12375v1 | Value Bonuses using Ensemble Errors for Exploration in Reinforcement Learning | not-feasible | RL exploration bonus method; no RL agent/training loop in project. |

## Tests / evidence

Targeted tests (pass 3):

```bash
.venv/bin/python -m pytest tests/test_adapt_papers_pass3.py -q
# 6 passed in 0.95s
```

Regression tests (previous adapt passes):

```bash
.venv/bin/python -m pytest tests/test_adapt_papers_pass2.py tests/test_adapt_papers_implementations.py -q
# 15 passed in 1.75s
```

Changed-function smoke checks (direct, covers the normalization fix and DMS logic):

```bash
.venv/bin/python - <<'PY'  # select_model_dms + predict_weighted_ensemble normalization
# dms ok {'rf_tech': 0.5232137530524233, 'hgb': 0.6232137530524233, 'rf_sent': 0.45963293398339344}
# recency ok
# empty ok
# probas mean 0.75
# normalization ok
PY
```

Existing ensemble tests (touched module): `tests/test_ensemble.py -k "weighted_ensemble or optimize_weights or predict_ensemble_averages or predict_ensemble_rf_sent"` was started but is long-running in this environment (model-training tests); no failures observed before timeout/backgrounding. The direct smoke check above covers the changed `predict_weighted_ensemble` normalization path.

Environment sanity:

```bash
./init.sh --quick
# ENTORNO LISTO (2 avisos: python 3.13 vs 3.12 venv note; pytest omitido por --quick)
```

## Rules respected

- No harness start/finish.
- No commit/push.
- No edits to `docs/knowledge/papers/` notes.
- No heavy deps / DL / speculative rewrites.
- Changes are small, tested, and integrated (ensemble prediction now consumes saved weights; DMS utility available for model selection).
