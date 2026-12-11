# Adapt Papers Implementation Report — Pass 3 (evaluation / backtest / risk)

Date: 2026-12-11
Scope: adapt-marked papers relevant to **evaluation / backtest / risk** for the RF+VADER >2%/5d pipeline (7 tickers: AAPL/MSFT/GOOGL/AMZN/META/TSLA/NVDA). Compared against pass 1 and pass 2 reports to avoid duplicates.

## Summary

- Adapt papers total (current): **170** (`grep -rl "**Decision: adapt**" docs/knowledge/papers | wc -l`)
- Prior reports reviewed: `docs/research/adapt_papers_implementation_report.md` (170 covered), `docs/research/adapt_papers_implementation_report_pass2.md` (4 newly marked, 2 implemented)
- This pass implemented: **3** small, tested, no-new-dependency improvements
- Scope areas touched only: `inversion/evaluation/`, `inversion/backtest/`, `inversion/risk/`, `tests/`

## Implemented

| Paper | Title | What was implemented | Why it improves the pipeline | Files |
|---|---|---|---|---|
| 1408.2462v1 | Value-at-Risk time scaling for long-term risk estimation | Added `scale_var_es_horizon(var_1d, es_1d, horizon_days, method="sqrt"|"linear")` to scale 1-period VaR/ES to the holding horizon. `sqrt` gives the standard iid/Gaussian baseline; `linear` gives a conservative dependence/clustering upper bound (the range highlighted by Spadafora et al. for leptokurtic tails). | The strategy target is a **5-day** move (>2%/5d) but EVT/empirical risk (`fit_evt`, `empirical_var_es`) report 1-period tail risk. Horizon scaling makes VaR/ES comparable to the actual trade horizon and exposes sqrt-vs-linear uncertainty instead of silently assuming sqrt. Pure function, no deps, integrates with existing EVT outputs. | `inversion/risk/evt.py`, `tests/test_adapt_papers_pass3_eval_risk.py` |
| 0810.1922v1 | Look-Ahead Benchmark Bias in Portfolio Performance Evaluation | Added `validate_no_lookahead(results, min_embargo=..., index=...)` to walk-forward framework. It checks train/test ordering, no temporal overlap, and (optionally) that row-gap >= embargo on the source index; raises on violations and returns a structured report otherwise. | Pass 1 treated look-ahead as a "process constraint"; this turns it into an executable guard. Walk-forward evaluation (`walk_forward_validate`) already enforces embargo by construction, but the validator makes leakage detectable in tests/pipelines and prevents accidental split regressions (the bias Daniel et al. show can materially inflate Sharpe/drawdown). | `inversion/backtest/walk_forward_framework.py`, `tests/test_adapt_papers_pass3_eval_risk.py` |
| 1712.05031v1 | The Mathematics of Market Timing | Added `break_even_hit_rate(avg_win, avg_loss, cost_per_trade=...)` and `timing_expected_value(hit_rate, avg_win, avg_loss, cost_per_trade=...)` to strategy evaluation. | Converts the >2%/5d directional signal into a concrete decision rule: required accuracy given payoff asymmetry and costs, and expected value per trade. This makes "is the model good enough?" measurable against the actual win/loss profile instead of accuracy alone (Metcalfe's payoff-asymmetry framing, applied as a lightweight evaluation metric). | `inversion/evaluation/strategy_benchmark.py`, `tests/test_adapt_papers_pass3_eval_risk.py` |

## Tests / evidence

Targeted tests (pass 3 + existing adapt + touched modules):

```bash
uv run pytest tests/test_adapt_papers_pass3_eval_risk.py tests/test_adapt_papers_implementations.py tests/test_walk_forward_framework.py tests/test_strategy_benchmark.py tests/test_risk.py -q
# 30 passed in 4.59s
```

New pass 3 tests:
- `test_scale_var_es_horizon_sqrt_and_linear` (sqrt/linear scaling, linear >= sqrt bound)
- `test_scale_var_es_horizon_one_day_identity_and_validation` (identity + input validation)
- `test_scale_var_es_horizon_integrates_with_evt_outputs` (works with `fit_evt`/`empirical_var_es` outputs)
- `test_validate_no_lookahead_accepts_real_walk_forward_output` (real `walk_forward_validate` output passes with embargo)
- `test_validate_no_lookahead_detects_overlap_and_bad_embargo` (overlap and insufficient embargo rejected)
- `test_break_even_hit_rate_and_timing_ev` (break-even, cost effect, EV sign/identity, validation)

Environment sanity:

```bash
./init.sh --quick
# ENTORNO LISTO (2 avisos: python 3.13 vs 3.12 venv note; pytest omitido por --quick)
```

## Skipped (evaluation/backtest/risk scope) — why

Only papers in scope (eval/backtest/risk) that were considered and not implemented here are listed; full dispositions for all 170 remain in pass 1/pass 2.

| Paper | Disposition | Reason skipped now |
|---|---|---|
| 1902.04489v3 Evaluating Range Value at Risk Forecasts | skipped (no clean small fit) | RVaR is not elicitable alone and the paper's scoring machinery (RVaR+2 VaR triplet, Murphy diagrams) is more complexity than value for this single-asset 5-day RF signal; standard Kupiec/Christoffersen would be useful, but attributing them to this RVaR paper would be forced and the codebase has no VaR-forecast backtest pipeline yet. |
| 0904.0624v2 A new approach for scenario generation in Risk management | skipped | Scenario generation is conceptual/heavy relative to current risk stack (EVT/empirical/Kelly/ruin already present); no small testable gain. |
| 1408.0925v2 / 1611.08088v1 network/multivariate structure | skipped | 7-ticker universe already small; network risk adds complexity without a validated decision point in the RF signal path. |
| 1910.13960v5 / 2204.00204v1 covariance/portfolio optimization | skipped | Portfolio optimizer exists but is research/offline and not wired to production RF signal; CV covariance tuning would not improve active signal/risk path. |
| 2302.13979v1 Wasserstein-Kelly Portfolios | skipped | Robust Kelly already exists (`robust_kelly.py`); Wasserstein variant adds deps/complexity with no validated gain over existing uncertainty interval. |
| 2608.17481v1 generic nonparametric value-at-risk estimator for high dimensions | skipped | EVT + empirical VaR/ES baselines already exist; a nonparametric high-dim VaR/CVaR estimator is unnecessary for current single-asset risk use. |
| 2301.02754v1 Frequency-Based Optimal Portfolio with Transaction Costs | skipped | Cost/turnover adjustment already added (`cost_adjusted_returns`); frequency optimization would need a portfolio/execution layer not present. |
| 1710.05204v2 Sequential Design and Spatial Modeling for Portfolio Tail Risk Measurement | skipped | Spatial/GP sequential design is not applicable to 7 independent equity tickers with daily OHLCV; EVT baseline already present. |
| 0812.4210v1 A Stochastic Processes Toolkit for Risk Management | already-covered (pass 1) | EVT/empirical VaR/ES already implemented; horizon scaling added this pass is attributed to the more specific 1408.2462v1 paper. |
| 1312.1645v4 / cond-mat/0102304v1 (VaR vs ES) | already-covered (pass 1) | Empirical VaR/ES baseline already implemented. |
| 1909.12475v2 Hidden Stratification | already-covered (pass 1) | Slice metrics already implemented. |
| 2605.28853v2 Financially Guided Deep Portfolio Optimization | already-covered (pass 1) | Cost-adjusted return evaluation already implemented. |
| 1305.0144v2 Relative Robust Portfolio Optimization | already-covered (pass 1) | Max-regret robust Kelly already implemented. |

## Notes / honesty

- No DL, no heavy deps, no speculative rewrites. Changes are small pure functions/methods with unit tests.
- Did **not** modify `docs/knowledge/papers/` notes, did **not** touch harness files, did **not** commit/push.
- The look-ahead guard is a defensive diagnostic (raises on bad splits) — it does not change `walk_forward_validate` output/behavior for valid splits.
- Horizon scaling exposes sqrt vs linear bounds; it does not claim a fitted leptokurtic exponent (that would require extra estimation/assumptions). This is an intentional small/safe adaptation of 1408.2462v1.
