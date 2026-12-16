# Cross-sectional top-k allocation A/B on canonical WF folds (idea #2 experiment)

> **Real data**, one shared OOF probability pass per ticker on the canonical folds (train=500, test=63, step=63, embargo=5, RF(100, `class_weight='balanced')` per fold, seed=42), then every portfolio variant applied analytically to the same probabilities. Experiment only: no production code was changed.

## Question and pre-stated design

The holding-smoothing experiment left 83-86 % of decision days in cash as the binding drag. This experiment removes cash by construction: rank the 7 tickers daily and hold the top-k. The comparison that matters is against an **equal-weight buy & hold of the same 7 names** on the same dates: does top-k close that gap, or is it still just a worse-dressed tech beta?

- Portfolio timeline: intersection of the 7 tickers' OOF test dates = 2015-12-21 .. 2025-12-29 (2520 common dates), cut into 39 non-overlapping 63-trading-day portfolio folds starting at the first common date; 62 trailing decision days are not scored. Each fold starts flat.
- Accounting: a decision at close t sets weights w_t that earn the t -> t+1 return; every weight change costs 0.0015 x |dw| (15 bps/side); no fold-end liquidation cost. Net/fold = gross - cost.
- Baseline: the current per-ticker rule (0.60/0.40 band, long/cash) with 1/7 capital per ticker, so its exposure is ~n_long/7 and it pays cash days exactly as the system does today.
- Top-k: always invested (except `*_evcash`), so exposure is 1.0 by construction and the cash-drag question is separated from the selection question.
- B&H benchmark: equal-weight portfolio of the 7 tickers over the same fold span. Primary = daily-rebalanced, compounded (`prod_t(1 + mean_i r_t,i) - 1`); the arithmetic version (`sum_t mean_i r_t,i`, same accounting basis as the strategy) and the no-rebalance buy & hold (`mean_i(prod_t(1 + r_t,i) - 1)`, equal initial capital) are reported alongside.
- **Pre-stated materiality bar** for "materially better than the baseline": paired mean delta of net/fold >= +0.005 (50 bps) AND paired t >= 2 AND worst fold not worse than -2x baseline std. The literal worst-fold reading (variant min >= -2 * baseline std) and the relative one (variant min >= baseline min - 2 * baseline std) are both reported; the relative one is treated as primary because the baseline's own worst fold can sit below -2 * its std.

## Variant definitions

| variant | rule |
|---|---|
| `baseline_band` | independent long/cash hysteresis per ticker (enter p>=0.60, exit p<=0.40, else hold), 1/7 capital each; the system's current rule |
| `top2_daily` | each day hold the top-k tickers by p, equal weight 1/k |
| `top3_daily` | each day hold the top-k tickers by p, equal weight 1/k |
| `top2_weekly` | re-rank every 5 trading days, hold the selection in between |
| `top3_weekly` | re-rank every 5 trading days, hold the selection in between |
| `top2_minhold5` | re-rank daily, but a held name is swapped out only after >= 5 held days (always k names) |
| `top3_minhold5` | re-rank daily, but a held name is swapped out only after >= 5 held days (always k names) |
| `top2_probw` | top-k daily, weights proportional to p inside the selected set |
| `top3_probw` | top-k daily, weights proportional to p inside the selected set |
| `top2_daily_evcash` | top-k daily, all cash when every p is below that ticker's train-only break-even p* |
| `top3_daily_evcash` | top-k daily, all cash when every p is below that ticker's train-only break-even p* |
| `top3_daily_z` | top-3 daily ranked by each ticker's expanding z-score of p inside the fold (raw p for the first 9 days) |

Notes: ties in the ranking keep ticker alphabetical order. `top{k}_minhold5` keeps exactly k names at all times (a name past its minimum hold is replaced by the best unheld name). `*_evcash` is the optional cash arm: p* is computed per ticker per fold from the train window only, so it can never see test data; a cost-aware threshold as a first-class rule is idea #3's experiment, not this one.

## Reproduction check

`shipped` = `scripts/walk_forward_canonical.py` re-run on the current data snapshot (to /tmp, nothing in `reports/` touched); `prior` = the earlier holding-smoothing experiment's published canonical column.

| ticker | folds | net (this run) | net (shipped) | diff | net (prior) | diff | B&H (this run) | B&H (prior) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 62 | -0.0011 | -0.0011 | -0.0000 | -0.0010 | -0.0001 | 0.0644 | 0.0644 |
| AMZN | 62 | -0.0067 | -0.0067 | 0.0000 | 0.0004 | -0.0071 | 0.0692 | 0.0714 |
| GOOGL | 62 | -0.0053 | -0.0053 | 0.0000 | 0.0059 | -0.0112 | 0.0593 | 0.0593 |
| META | 40 | 0.0022 | 0.0022 | -0.0000 | 0.0037 | -0.0015 | 0.0745 | 0.0745 |
| MSFT | 62 | 0.0057 | 0.0057 | 0.0000 | 0.0073 | -0.0016 | 0.0537 | 0.0537 |
| NVDA | 62 | 0.0178 | 0.0178 | 0.0000 | 0.0152 | 0.0026 | 0.1402 | 0.1402 |
| TSLA | 48 | 0.0490 | 0.0490 | 0.0000 | 0.0363 | 0.0127 | 0.1061 | 0.1061 |

Max |diff| vs shipped script: 0.0000; vs prior experiment: 0.0127; per-ticker B&H vs prior: 0.0022.
The OOF pass reproduces the shipped canonical script exactly on the current snapshot, so the folds, model and accounting are the canonical ones. The prior experiment's strategy numbers are not reproduced, and the reason is data drift: the interim feature files changed since it ran (this run sees 36 feature columns; that report recorded 39, and AMZN has fewer usable rows), so the RF fits differ while the protocol is identical. Its B&H columns match wherever the price rows are unchanged, which rules out an alignment error on this side. Cross-experiment comparisons carry that caveat.

## Portfolio results (pooled over folds)

Folds: 39 | B&H EW (compounded, daily rebalanced) mean/std/min: 0.0940 / 0.1565 / -0.2321 | B&H EW arithmetic mean: 0.0902 | B&H EW no-rebalance mean: 0.0951

Turnover = mean |dw| sides per fold (weight units, 1.0 = full portfolio); exposure = mean invested fraction of decision days; gap vs B&H = net mean - B&H EW compounded mean; gap closed = (variant - baseline) / (B&H - baseline), i.e. how much of the baseline-to-B&H gap the variant recovers.

| variant | net mean | net std | worst fold | gross mean | cost mean | turnover/fold | exposure | gap vs B&H | Δ vs baseline (mean, t, win%) | Δ vs B&H (mean, t, win%) | gap closed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| baseline_band | 0.0093 | 0.0365 | -0.0796 | 0.0112 | 0.0019 | 1.27 | 0.145 | -0.0847 | — (baseline) | -0.0847 (t=-4.01, 23.1%) | 0.0% |
| top2_daily | 0.0391 | 0.1918 | -0.4917 | 0.0899 | 0.0507 | 33.82 | 1.000 | -0.0549 | 0.0299 (t=1.15, 74.4%) | -0.0549 (t=-3.60, 25.6%) | 35.2% |
| top2_weekly | 0.0860 | 0.1940 | -0.4659 | 0.1020 | 0.0160 | 10.67 | 1.000 | -0.0080 | 0.0768 (t=2.88, 71.8%) | -0.0080 (t=-0.54, 51.3%) | 90.6% |
| top2_minhold5 | 0.0652 | 0.1883 | -0.4089 | 0.0878 | 0.0226 | 15.05 | 1.000 | -0.0288 | 0.0559 (t=2.19, 66.7%) | -0.0288 (t=-1.86, 43.6%) | 66.0% |
| top2_probw | 0.0364 | 0.1938 | -0.4814 | 0.0886 | 0.0522 | 34.83 | 1.000 | -0.0576 | 0.0271 (t=1.03, 69.2%) | -0.0576 (t=-3.81, 20.5%) | 32.0% |
| top2_daily_evcash | 0.0150 | 0.1765 | -0.4720 | 0.0552 | 0.0402 | 26.77 | 0.652 | -0.0790 | 0.0057 (t=0.24, 61.5%) | -0.0790 (t=-4.58, 20.5%) | 6.7% |
| top3_daily | 0.0620 | 0.1734 | -0.4080 | 0.1027 | 0.0407 | 27.14 | 1.000 | -0.0320 | 0.0528 (t=2.26, 69.2%) | -0.0320 (t=-3.11, 28.2%) | 62.3% |
| top3_weekly | 0.0781 | 0.1640 | -0.3520 | 0.0910 | 0.0129 | 8.61 | 1.000 | -0.0159 | 0.0688 (t=3.10, 74.4%) | -0.0159 (t=-1.38, 56.4%) | 81.2% |
| top3_minhold5 | 0.0739 | 0.1777 | -0.3772 | 0.0933 | 0.0194 | 12.97 | 1.000 | -0.0201 | 0.0646 (t=2.70, 74.4%) | -0.0201 (t=-1.87, 35.9%) | 76.2% |
| top3_probw | 0.0574 | 0.1776 | -0.4138 | 0.1002 | 0.0428 | 28.53 | 1.000 | -0.0366 | 0.0481 (t=2.02, 74.4%) | -0.0366 (t=-3.33, 23.1%) | 56.8% |
| top3_daily_evcash | 0.0255 | 0.1569 | -0.3840 | 0.0618 | 0.0363 | 24.20 | 0.652 | -0.0685 | 0.0163 (t=0.80, 61.5%) | -0.0685 (t=-5.05, 17.9%) | 19.2% |
| top3_daily_z | 0.0296 | 0.1621 | -0.4704 | 0.0840 | 0.0544 | 36.30 | 1.000 | -0.0644 | 0.0203 (t=0.92, 64.1%) | -0.0644 (t=-5.28, 23.1%) | 23.9% |

## Random top-k control (does the ranking select anything?)

Monte Carlo over 200 random draws of a k-name weekly rotation (same 5-day rebalance schedule, same costs; one net mean/fold per draw). If the real ranking carried selection value, `top{k}_weekly` should sit clearly above this distribution's p95; if it sits inside it, any gap closure is concentration beta, not skill.

| k | random net mean (MC) | p5 | p50 | p95 | real top-k weekly | P(random >= real) |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.0629 | 0.0409 | 0.0619 | 0.0877 | 0.0860 | 0.070 |
| 3 | 0.0670 | 0.0501 | 0.0671 | 0.0833 | 0.0781 | 0.135 |

## Verdicts

Pre-stated bar: Δ vs `baseline_band` >= +0.005/fold, paired t >= 2, and worst fold not worse than -2x baseline std (both readings shown).

- `top2_daily` vs baseline: Δ 0.0299/fold (t=1.15, win 74.4%), worst fold -0.4917 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 35.2% -> not materially better by the pre-stated bar.
- `top2_weekly` vs baseline: Δ 0.0768/fold (t=2.88, win 71.8%), worst fold -0.4659 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 90.6% -> not materially better by the pre-stated bar.
- `top2_minhold5` vs baseline: Δ 0.0559/fold (t=2.19, win 66.7%), worst fold -0.4089 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 66.0% -> not materially better by the pre-stated bar.
- `top2_probw` vs baseline: Δ 0.0271/fold (t=1.03, win 69.2%), worst fold -0.4814 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 32.0% -> not materially better by the pre-stated bar.
- `top2_daily_evcash` vs baseline: Δ 0.0057/fold (t=0.24, win 61.5%), worst fold -0.4720 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 6.7% -> not materially better by the pre-stated bar.
- `top3_daily` vs baseline: Δ 0.0528/fold (t=2.26, win 69.2%), worst fold -0.4080 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 62.3% -> not materially better by the pre-stated bar.
- `top3_weekly` vs baseline: Δ 0.0688/fold (t=3.10, win 74.4%), worst fold -0.3520 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 81.2% -> not materially better by the pre-stated bar.
- `top3_minhold5` vs baseline: Δ 0.0646/fold (t=2.70, win 74.4%), worst fold -0.3772 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 76.2% -> not materially better by the pre-stated bar.
- `top3_probw` vs baseline: Δ 0.0481/fold (t=2.02, win 74.4%), worst fold -0.4138 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 56.8% -> not materially better by the pre-stated bar.
- `top3_daily_evcash` vs baseline: Δ 0.0163/fold (t=0.80, win 61.5%), worst fold -0.3840 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 19.2% -> not materially better by the pre-stated bar.
- `top3_daily_z` vs baseline: Δ 0.0203/fold (t=0.92, win 64.1%), worst fold -0.4704 vs baseline min -0.0796 and std 0.0365 (relative tail FAIL, literal -2x std floor FAIL), gap to B&H closed 23.9% -> not materially better by the pre-stated bar.

- Best variant by net mean/fold: `top2_weekly` at 0.0860 vs baseline 0.0093 and B&H EW 0.0940. Variants passing the full bar: none.
- Gap to B&H: the baseline is -0.0847/fold behind equal-weight B&H; the best top-k is -0.0080 behind, i.e. it closes 90.6% of the gap. The best variant gets within 2 pts of B&H in the mean.
- Tail check in context: the baseline is only 0.145 invested, so its worst fold (-0.0796) is the tail of a mostly-cash portfolio and the literal floor (-2x baseline std = -0.0730) is violated by the baseline itself (-0.0796 < -0.0730). The fairer tail reference is B&H EW (worst fold -0.2321): `top2_weekly` has worst fold -0.4659 and mean/std 0.0860/0.1940 = 0.44 vs B&H 0.60 - the mean gap closes but the risk-adjusted ratio and the tail do not improve over simply holding all 7.
- Cost side: `top2_weekly` gross mean is 0.1020 vs B&H EW 0.0940 (nominally above, but within one standard error: fold std 0.1940, SE ~0.031); 0.0160/fold of costs (15 bps x 10.7 sides) consume the excess and leave net 0.0860. The binding constraint is turnover, not signal direction.
- Honest read: always-invested top-k removes the cash drag, but a gain over the baseline is selection value only if the ranking also beats the random top-k control. It does not clear that control (min MC p-value 0.070 vs the p95 line), so the gap closure is concentration beta - holding a few mega-caps - not demonstrated ranking skill; the probabilities do not rank these 7 names better than chance.

## Per-ticker contribution (gross mean per fold)

Sum over the fold of w_i,t * r_t+1,i, averaged over folds; costs are portfolio-level and shown above.

| variant | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline_band | 0.0002 | -0.0021 | 0.0016 | 0.0030 | 0.0017 | 0.0014 | 0.0054 |
| top2_daily | 0.0027 | 0.0035 | 0.0091 | 0.0070 | 0.0101 | 0.0116 | 0.0460 |
| top2_weekly | 0.0045 | 0.0044 | 0.0099 | 0.0054 | 0.0122 | 0.0243 | 0.0413 |
| top2_minhold5 | 0.0043 | 0.0074 | 0.0081 | 0.0027 | 0.0103 | 0.0187 | 0.0363 |
| top2_probw | 0.0027 | 0.0032 | 0.0089 | 0.0066 | 0.0097 | 0.0092 | 0.0484 |
| top2_daily_evcash | -0.0005 | -0.0023 | 0.0023 | 0.0004 | 0.0070 | 0.0140 | 0.0343 |
| top3_daily | 0.0055 | 0.0043 | 0.0124 | 0.0120 | 0.0094 | 0.0216 | 0.0374 |
| top3_weekly | 0.0054 | 0.0067 | 0.0113 | 0.0067 | 0.0092 | 0.0239 | 0.0279 |
| top3_minhold5 | 0.0078 | 0.0083 | 0.0097 | 0.0109 | 0.0090 | 0.0212 | 0.0264 |
| top3_probw | 0.0048 | 0.0037 | 0.0114 | 0.0112 | 0.0091 | 0.0198 | 0.0402 |
| top3_daily_evcash | 0.0039 | 0.0004 | 0.0057 | 0.0079 | 0.0036 | 0.0128 | 0.0276 |
| top3_daily_z | 0.0109 | 0.0029 | 0.0104 | 0.0120 | 0.0138 | 0.0156 | 0.0184 |
| *B&H EW sleeve (arith, 1/n each)* | 0.0101 | 0.0088 | 0.0083 | 0.0098 | 0.0100 | 0.0244 | 0.0186 |

## Per-ticker held-day fraction

Fraction of decision days with a nonzero weight in that ticker (baseline = long fraction; top-k = selection frequency).

| variant | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline_band | 0.09 | 0.07 | 0.08 | 0.10 | 0.10 | 0.27 | 0.31 |
| top2_daily | 0.21 | 0.23 | 0.21 | 0.21 | 0.17 | 0.46 | 0.50 |
| top2_weekly | 0.22 | 0.22 | 0.22 | 0.20 | 0.17 | 0.46 | 0.51 |
| top2_minhold5 | 0.20 | 0.23 | 0.23 | 0.22 | 0.17 | 0.47 | 0.49 |
| top2_probw | 0.21 | 0.23 | 0.21 | 0.21 | 0.17 | 0.46 | 0.50 |
| top2_daily_evcash | 0.13 | 0.13 | 0.13 | 0.13 | 0.12 | 0.33 | 0.33 |
| top3_daily | 0.33 | 0.42 | 0.36 | 0.32 | 0.34 | 0.61 | 0.63 |
| top3_weekly | 0.34 | 0.44 | 0.36 | 0.31 | 0.35 | 0.59 | 0.62 |
| top3_minhold5 | 0.34 | 0.43 | 0.35 | 0.32 | 0.35 | 0.60 | 0.61 |
| top3_probw | 0.33 | 0.42 | 0.36 | 0.32 | 0.34 | 0.61 | 0.63 |
| top3_daily_evcash | 0.20 | 0.26 | 0.24 | 0.19 | 0.24 | 0.41 | 0.41 |
| top3_daily_z | 0.41 | 0.42 | 0.42 | 0.40 | 0.43 | 0.46 | 0.45 |

## Execution notes

- AAPL: features_AAPL_ml_ready.csv, 36 features, 4439 usable rows.
- AMZN: features_AMZN_ml_ready.csv, 36 features, 4438 usable rows.
- GOOGL: features_GOOGL_ml_ready.csv, 36 features, 4439 usable rows.
- META: features_META_ml_ready.csv, 36 features, 3084 usable rows.
- MSFT: features_MSFT_ml_ready.csv, 36 features, 4439 usable rows.
- NVDA: features_NVDA_ml_ready.csv, 36 features, 4439 usable rows.
- TSLA: features_TSLA_ml_ready.csv, 36 features, 3561 usable rows.
- AAPL: 62 folds through the shared OOF pass.
- AMZN: 62 folds through the shared OOF pass.
- GOOGL: 62 folds through the shared OOF pass.
- META: 40 folds through the shared OOF pass.
- MSFT: 62 folds through the shared OOF pass.
- NVDA: 62 folds through the shared OOF pass.
- TSLA: 48 folds through the shared OOF pass.
- Runtime (single OOF pass per ticker, all portfolio variants analytic): 84.7s. n_estimators=100, seed=42, max_folds=None.
- Cost per side: 0.0015. Tickers: AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA.

## How to reproduce

```bash
uv run python docs/research/topk_allocation_ab.py
```
