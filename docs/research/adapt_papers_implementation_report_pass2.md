# Adapt Papers Implementation Report — Pass 2 (incremental)

Date: 2026-12-11
Scope: incremental pass over papers in `docs/knowledge/papers/*.md` marked `**Decision: adapt**`, compared against `docs/research/adapt_papers_implementation_report.md` (pass 1).

## Summary

- Adapt papers currently marked: **174** (`grep -rl "**Decision: adapt**" docs/knowledge/papers | wc -l`)
- Covered by pass 1 report: **170** (all 170 rows present; 4 `cond-mat_*` filenames map to the existing `cond-mat/...` rows 167-170 by arXiv ID normalization)
- Newly uncovered / newly marked since pass 1: **4**
- Implemented in pass 2: **2**
- Already covered / no-measurable-value in pass 2: **2**

## Newly implemented adaptations (small, tested, no new deps)

| Paper | Title | What was implemented | Files |
|---|---|---|---|
| 2406.06518v1 | Data Augmentation for Multivariate Time Series Classification: An Experimental Study | Added `jitter` minority-oversampling method to tabular imbalance handler (Gaussian noise scaled by per-feature std), adapting the paper's jittering augmentation to the RF tabular feature matrix without SMOTE interpolation artifacts. Available as `handle_class_imbalance(..., method="jitter")`; not wired into default training to avoid leakage/behavior change. | `inversion/features/imbalance_handler.py`, `tests/test_adapt_papers_pass2.py` |
| 2610.20366v2 | Regime Detection in Latent Factor Models -- A Bayesian Decision-Theoretic Approach | Added `confirm_regimes(min_run=...)` persistence filter that accepts a regime switch only after N consecutive observations, implementing the paper's false-alarm/detection-delay tradeoff in a lightweight form (no particle-filter/DP). Complements existing rule-based regime detector. | `inversion/features/regime_detection.py`, `tests/test_adapt_papers_pass2.py` |

## Disposition of every new/uncovered adapt paper

| # | arXiv | Title | Disposition | Reason |
|---:|---|---|---|---|
| 1 | 2311.10723v2 | Large Language Models in Finance: A Survey | no-measurable-value | Survey of LLM finance use (zero/few-shot, fine-tuning, custom LLMs). Only touchpoint is sentiment; replacing/augmenting VADER with FinBERT/LLM would add heavy deps/cost/latency with no benchmark on this 7-ticker >2%/5-day task. Current lightweight VADER+lexicon baseline already integrated; no small testable lift. |
| 2 | 2406.06518v1 | Data Augmentation for Multivariate Time Series Classification: An Experimental Study | implemented | Paper benchmarks MTS jittering/warping/magnitude augmentations (raw sequence classifiers). Tabular analogue implemented as `jitter` Gaussian-noise minority oversampling in `imbalance_handler.py` (small, tested, no deps). Sequence-level warping not transferable to per-day engineered-feature rows; SMOTE/ADASYN already existed. |
| 3 | 2506.06653v1 | Explaining Risks: Axiomatic Risk Attributions for Financial Models | no-measurable-value | Axiomatic/Shapley risk attribution for model risk explanation. Post-hoc interpretability only; no predictive lift for the RF >2%/5-day target. Project already has SHAP explainability (`inversion/models/explain_shap.py`). Full risk-attribution functional would need a risk definition over classifier outputs and adds analysis complexity without measurable pipeline value. |
| 4 | 2610.20366v2 | Regime Detection in Latent Factor Models -- A Bayesian Decision-Theoretic Approach | implemented | Full particle-filter + Monte Carlo DP method is not feasible for daily RF pipeline, but the core false-alarm/detection-delay/misclassification tradeoff was adapted as a lightweight regime persistence confirmation filter (`confirm_regimes`). Existing regime detection (`inversion/features/regime_detection.py`, market_regime) remains the base detector. |

## Naming/coverage note

The 4 `cond-mat_*` filenames (`cond-mat_0102304v1`, `cond-mat_0107208v1`, `cond-mat_0203511v2`, `cond-mat_0401009v2`) appeared as ID-format mismatches (`_` vs `/`) during diffing but are already covered by pass 1 rows 167-170. No new action required.

## Tests / evidence

Targeted tests (pass 2 + prior adapt + touched modules):

```bash
uv run pytest tests/test_adapt_papers_pass2.py tests/test_adapt_papers_implementations.py tests/test_market_regime.py tests/test_volatility.py -q
# 50 passed, 166 warnings in 50.16s
```

New pass 2 tests:
- `test_jitter_balances_and_preserves_shape`
- `test_jitter_deterministic_and_finite`
- `test_confirm_regimes_filters_false_alarm_flips`
- `test_confirm_regimes_accepts_persistent_switch`
- `test_confirm_regimes_min_run_one_is_identity`

Environment sanity:

```bash
./init.sh --quick
# ENTORNO LISTO (2 avisos: python 3.13 vs 3.12 venv note; pytest omitido por --quick)
```

## Rules respected

- No harness start/finish.
- No commit/push.
- No edits to `docs/knowledge/papers/` notes.
- No heavy deps / DL / speculative additions.
- Changes are small, tested, and integrated as reusable module functions.
