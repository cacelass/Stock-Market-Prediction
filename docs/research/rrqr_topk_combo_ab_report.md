# RRQR x top-2 / risk-parity allocation combo A/B (experiment only)

> **Experiment only.** Same 16 pooled folds, panel and pooled RF as `rrqr_pooled_profit_ab.py` (loader/folds/RRQR imported read-only), crossed with four allocation rules. Nothing is wired into production; the only production-touching imports are read-only.

## Headline

**Verdict: no combination evidence supports promotion: no RRQR x allocation arm moves net returns by the pre-stated bar (+50 bps/fold and paired t>=2) against the best single-factor arm.**

- Best arm overall: `base/top2_iv` at net +0.0304/fold; best baseline-predictor arm: `base/top2_iv` at +0.0304; best combination arm: `rrqr/rp7` at +0.0288 (Δ vs best single +0.0029, t=+0.1168).
- B&H EW on these folds: mean 0.0390 (std 0.1555, worst -0.2848); the prior 39-fold report span was 0.0940/0.1565/-0.2321.
- Pre-stated bar for "moves net returns": Δnet >= +0.005/fold AND paired t >= 2 vs the best single-factor arm (`top2_weekly` on the baseline predictor). Arms clearing it: none.

## B&H reference (recomputed on these folds)

| benchmark | mean | std | worst fold |
|---|---|---|---|
| B&H EW compounded (daily rebalanced) | 0.0390 | 0.1555 | -0.2848 |
| B&H EW arithmetic | 0.0381 | 0.1532 | -0.3176 |
| B&H EW no-rebalance (equal initial capital) | 0.0393 | 0.1587 | -0.2874 |
| _prior 39-fold report span (for scale only)_ | _0.0940_ | _0.1565_ | _-0.2321_ |

Folds are the 16 non-overlapping 63-day test windows of the RRQR pooled experiment (2015-12-21 → 2026-03-10), so B&H differs from the prior 39 contiguous-fold span; this run's own B&H is the reference used everywhere below.

## 8-arm grid (2 models x 4 allocations, paired folds)

Net per fold is a decimal sum of daily net returns (×100 = %); 0.005 = 50 bps. Sharpe proxy = mean/std across folds (not annualized; ×2 is the naive quarterly-to-annual scaling). Gap vs B&H = arm net mean − B&H EW compounded mean. Gap closed = (arm − band baseline) / (B&H − band baseline). The (d) rows are identical across models by construction: risk parity ignores the probability ranking.

| model | allocation | net mean/fold | net std | worst fold | Sharpe proxy | gross mean | cost mean | turnover/fold | exposure | gap vs B&H | gap closed |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| RF baseline | (a) band long/cash | -0.0031 | 0.0361 | -0.0751 | -0.085 | -0.0013 | 0.0018 | 1.19 | 12.0% | -0.0420 | +0.0% |
| RF baseline | (b) top2 weekly equal | +0.0259 | 0.1981 | -0.5263 | 0.131 | +0.0440 | 0.0181 | 12.06 | 100.0% | -0.0130 | +69.0% |
| RF baseline | (c) top2 weekly inv-vol | +0.0304 | 0.1886 | -0.4882 | 0.161 | +0.0503 | 0.0199 | 13.29 | 100.0% | -0.0086 | +79.5% |
| RF baseline | (d) full risk-parity (7) | +0.0288 | 0.1433 | -0.2917 | 0.201 | +0.0303 | 0.0015 | 1.00 | 100.0% | -0.0101 | +75.9% |
| RF +RRQR | (a) band long/cash | -0.0108 | 0.0380 | -0.0890 | -0.284 | -0.0086 | 0.0022 | 1.45 | 11.3% | -0.0498 | -18.4% |
| RF +RRQR | (b) top2 weekly equal | +0.0157 | 0.2105 | -0.5018 | 0.075 | +0.0343 | 0.0186 | 12.38 | 100.0% | -0.0232 | +44.7% |
| RF +RRQR | (c) top2 weekly inv-vol | +0.0158 | 0.2074 | -0.4985 | 0.076 | +0.0366 | 0.0208 | 13.88 | 100.0% | -0.0232 | +44.9% |
| RF +RRQR | (d) full risk-parity (7) | +0.0288 | 0.1433 | -0.2917 | 0.201 | +0.0303 | 0.0015 | 1.00 | 100.0% | -0.0101 | +75.9% |

## Paired comparisons

Δ vs best single-factor arm = `top2_eq` on the baseline predictor (arithmetic net, identical accounting). Δ vs B&H = compounded arm net − compounded B&H EW per fold. Win% = folds with Δ>0. The bar column applies the pre-stated rule (+50 bps and t>=2) vs the best single-factor arm.

| model | allocation | Δ vs best single (mean±std) | t | win% | Δ vs B&H (mean±std) | t | win% | bar |
|---|---|---|---:|---:|---|---:|---:|---|
| RF baseline | (a) band long/cash | -0.0290±0.1790 | -0.6482 | 25% | -0.0426±0.1442 | -1.1825 | 44% | — |
| RF baseline | (b) top2 weekly equal | +0.0000±0.0000 | — | 0% | -0.0125±0.0842 | -0.5956 | 44% | — |
| RF baseline | (c) top2 weekly inv-vol | +0.0044±0.0352 | +0.5008 | 50% | -0.0083±0.0663 | -0.5022 | 38% | — |
| RF baseline | (d) full risk-parity (7) | +0.0029±0.0995 | +0.1168 | 50% | -0.0096±0.0183 | -2.0943 | 25% | — |
| RF +RRQR | (a) band long/cash | -0.0367±0.1753 | -0.8386 | 31% | -0.0507±0.1439 | -1.4087 | 38% | fail |
| RF +RRQR | (b) top2 weekly equal | -0.0102±0.0811 | -0.5034 | 50% | -0.0195±0.0923 | -0.8460 | 50% | fail |
| RF +RRQR | (c) top2 weekly inv-vol | -0.0102±0.0919 | -0.4418 | 50% | -0.0193±0.0842 | -0.9164 | 56% | fail |
| RF +RRQR | (d) full risk-parity (7) | +0.0029±0.0995 | +0.1168 | 50% | -0.0096±0.0183 | -2.0943 | 25% | fail |

## Does RRQR help inside each allocation? (paired RRQR − baseline)

The (d) delta is exactly zero by construction (risk parity ignores the probabilities).
| allocation | base net mean | +RRQR net mean | Δ mean±std | t | worst Δfold |
|---|---:|---:|---|---:|---:|
| (a) band long/cash | -0.0031 | -0.0108 | -0.0077±0.0209 | -1.4798 | -0.0655 |
| (b) top2 weekly equal | +0.0259 | +0.0157 | -0.0102±0.0811 | -0.5034 | -0.2693 |
| (c) top2 weekly inv-vol | +0.0304 | +0.0158 | -0.0146±0.0711 | -0.8194 | -0.2273 |
| (d) full risk-parity (7) | +0.0288 | +0.0288 | +0.0000±0.0000 | — | +0.0000 |

## AUC reproduction (same folds as the RRQR experiments)

Pooled AUC mean/fold: baseline 0.5593, +RRQR 0.5689, Δ +0.0096±0.0192 (t=+1.9914, worst fold -0.0173). The prior pooled run reported +0.0096±0.0192 (t=+1.99).

## Methodology

- Panel: `data/interim/features_<TICKER>_ml_ready.csv`, 7 tickers (AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA), timestamp-aligned on the intersection, complete dates, common-valid rows (same loader as `panel_features_ab.py`). Contract cols (36): return, volatility, volatility_21, rsi, momentum_10, momentum_21, momentum_63, ma_50, ma_200, hl_range, oc_range, log_volume, vwap_ratio, lag_1, lag_5, lag_20, day_of_week, month, week_of_year, quarter, bb_upper, bb_lower, bb_position, bb_width, atr_14, atr_ratio, obv, obv_change, volume_ratio, rsi_change, rsi_ma, vol_5, vol_63, vol_ratio, rolling_max, drawdown.
- Folds: identical date splits to `rrqr_pooled_profit_ab.py` (`build_fold_specs`): rolling by date, train=500d, embargo=5d, test=63d, step=167d, max 16 → 16 paired folds. Each fold is a 63-date x 7-ticker test window.
- Models: pooled `RandomForestClassifier(n_estimators=100, class_weight='balanced', random_state=42, n_jobs=-1)`. **baseline** = 36 contract cols; **+RRQR** = contract + `rrqr_factor_0`, `rrqr_common`, `rrqr_residual` from an `RRQRFactors` fit on the fold's train wide-returns slice only, frozen and transformed on train+test dates.
- Allocation (a) `band`: per-ticker hysteresis long/cash (enter p ≥ 0.60, exit p ≤ 0.40), 1/7 capital each, state starts flat; (b) `top2_eq`: rank by probability, re-rank every 5 trading days, hold the top 2 equal-weighted (`TopKAllocator` read-only); (c) `top2_iv`: same weekly top-2 selection, weights inside the selection ∝ 1/σ; (d) `rp7`: all 7 names, weights ∝ 1/σ, weekly schedule.
- σ (inverse-vol input) is TRAIN-ONLY and frozen: rolling 20-day std of daily returns over the fold's 500 train dates, last value; the 63 test dates never enter the estimate. Range across folds/tickers: 0.0047 → 0.0601. With a frozen σ the weekly rebalance of `rp7` is a single entry rebalance (target constant); the schedule is still applied literally.
- Accounting: target weights at close t earn the t→t+1 close-to-close return; cost = 15 bps/side × Σ|Δw| on every target change; w_(−1)=0 at fold start; the last test day is not scored and there is no fold-end liquidation. Net/fold = arithmetic daily sum; compounded net only for the B&H paired test.
- Consistency check: the equal top-2 arm's compounded net matches `TopKAllocator.backtest` on every fold/model (max |diff| = 0.00e+00).
- t-stats are paired across 16 folds (`mean / (std(ddof=1)/sqrt(n))`): a descriptive summary with 16 folds and 8 arms, not a multiple-testing-corrected claim.

## Per-fold appendix (selected arms)

| fold | test span | B&H comp | band base | top2_eq base | top2_eq +RRQR | rp7 +RRQR |
|---|---|---|---|---|---|---|
| 0 | 2015-12-21 → 2016-03-22 | -0.0018 | +0.0559 | -0.0283 | -0.0664 | +0.0049 |
| 1 | 2016-08-19 → 2016-11-16 | +0.0279 | +0.0540 | +0.1532 | +0.1300 | +0.0272 |
| 2 | 2017-04-20 → 2017-07-19 | +0.1864 | +0.0089 | +0.1488 | +0.2021 | +0.1423 |
| 3 | 2017-12-15 → 2018-03-19 | +0.0755 | +0.0027 | +0.0164 | +0.0523 | +0.0685 |
| 4 | 2018-08-16 → 2018-11-13 | -0.1046 | +0.0021 | +0.0057 | -0.2636 | -0.1121 |
| 5 | 2019-04-17 → 2019-07-17 | +0.0159 | -0.0601 | -0.0104 | -0.0672 | +0.0302 |
| 6 | 2019-12-13 → 2020-03-16 | -0.0840 | -0.0343 | -0.1047 | -0.0353 | -0.0874 |
| 7 | 2020-08-13 → 2020-11-10 | +0.0889 | +0.0132 | +0.1114 | +0.1554 | +0.0937 |
| 8 | 2021-04-14 → 2021-07-13 | +0.1204 | -0.0105 | +0.0578 | +0.0302 | +0.1255 |
| 9 | 2021-12-09 → 2022-03-10 | -0.1847 | -0.0066 | -0.1693 | -0.1014 | -0.1693 |
| 10 | 2022-08-10 → 2022-11-07 | -0.2848 | -0.0751 | -0.5263 | -0.5018 | -0.2917 |
| 11 | 2023-04-11 → 2023-07-11 | +0.3111 | +0.0000 | +0.3715 | +0.3917 | +0.2528 |
| 12 | 2023-12-07 → 2024-03-08 | +0.1439 | -0.0343 | -0.0226 | -0.0298 | +0.1345 |
| 13 | 2024-08-08 → 2024-11-05 | +0.1549 | +0.0018 | +0.2083 | +0.1816 | +0.1126 |
| 14 | 2025-04-09 → 2025-07-10 | +0.2131 | +0.0398 | +0.1963 | +0.2266 | +0.1939 |
| 15 | 2025-12-08 → 2026-03-10 | -0.0548 | -0.0065 | +0.0074 | -0.0526 | -0.0641 |

## Caveats

- Weights are targets: drift between rebalances is not modeled, so turnover costs are lower bounds (repo convention, same as both prior experiments).
- The pooled model never sees ticker identity; the cross-sectional ranking is still applied per date across the 7 names. Absolute levels are not production performance.
- Inverse-vol is frozen per fold by design (train-only). A rolling past-only σ would make (c)/(d) timing-dependent; that variant is not tested here.
- 16 folds, one data snapshot, 8 arms: any single PASS is a candidate, and the prior random-control result (top-k ranking not distinguishable from random, p=0.070) still caps how much selection skill can be claimed.

## Execution notes

- Contract = available_feature_cols intersection (36 cols, uniform across tickers).
- Timestamp-aligned dates (intersection across 7 tickers): 3283 (2013-03-07 → 2026-03-25).
- Returns panel: 3283 aligned dates x 7 tickers from interim `return` column; complete-return dates: 3282.
- Rolling embedding on full aligned panel (window=60, n_components=2): 2 cols (market_emb0, market_emb1); NaN rows before common-valid filtering: 60 (warmup window-1=59 plus incomplete-return dates).
- Common-valid panel: 21588 rows = 3084 complete dates x 7 tickers (2013-12-18 → 2026-03-25); dropped vs aligned pooled: 1393 rows (contract warmup / incomplete dates / embedding warmup).
- Fold geometry: 3084 common dates, train=500d embargo=5d test=63d step=167d -> 16 pooled folds (identical to rrqr_pooled_profit_ab).
- Elapsed wall time: 8.2s.

## How to reproduce

```bash
uv run python docs/research/rrqr_topk_combo_ab.py
```
