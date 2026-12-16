# Probability tilt on an always-invested portfolio (fair B&H A/B)

> **Real data**, one shared OOF probability pass per ticker on the canonical folds of `reports/walk_forward_canonical.md` (train=500, test=63, step=63, embargo=5, RF(100, `class_weight='balanced')` per fold, seed=42). Experiment only: no production code was changed.

## Question

The probability-band strategy spends 83-86 % of decision days in cash, so in a bull market it cannot compete with buy & hold and it is unclear whether that is the signal's fault or abstention's. Here the portfolio is **always fully invested**: the probability only tilts the allocation around 1/n. The fair benchmark is equal weight (`ew`) on the same dates, so a positive delta means the probability allocates better than B&H, not merely that it is invested more often.

## Timeline and accounting

- OOF intersection of 7 tickers: 2015-12-21 .. 2025-12-29 (2520 common dates); 2519 decision days with a next-day return, cut into 39 non-overlapping 63-trading-day portfolio folds (62 trailing days not scored). Each fold starts flat.
- Decision at close t from p_t sets target weights w_t earning the t -> t+1 return. Cost = 0.0015 (15 bps/side) x sum_i |w_t,i - w_{t-1,i}|, w_{t-1} from the previous day of the fold (zero at the fold start, so the initial entry is charged once). No fold-end liquidation cost. Weights are targets: drift between rebalances is not charged (same convention as the canonical framework and `topk_allocation_ab.py`).
- Net/fold = sum_t sum_i w_t,i r_{t+1,i} - cost. All comparisons (including the paired t) use this arithmetic P&L for both sides; the compounded and no-rebalance B&H readings are reported separately as context because they are not on the same accounting axis.

## Variant definitions

| variant | rule |
|---|---|
| `ew` (B&H benchmark) | w_i = 1/n every day; daily-rebalanced equal weight |
| `tilt_{lam}_daily` | z_i = (p_i - mean_j p_j)/sd_j p_j that day; v_i = (1/n)(1 + lam z_i); w = projection of v onto {sum w = 1, 0.05 <= w <= 0.25} |
| `tilt_{lam}_weekly` | same target, recomputed every 5 trading days and held in between |
| `tilt_0.5_threshold` | same daily target, traded only when L1 change vs the held target >= 0.25 |
| `tilt_ls_1.0_weekly` | v_i = 1/n + z_i/n, bounds [0, 2/n] (underweight allowed, no shorts), weekly |
| `probw_daily` / `probw_weekly` | w_i proportional to max(p_i - 0.5, 0.001), renormalized |

The projection is the exact Euclidean projection (bisection on the dual variable), not clip+renormalize, so the cap still holds after normalization. PRIMARY variant: `tilt_0.5_weekly`.

## Reproduction check vs the current canonical WF report

Reference parsed at runtime from `reports/walk_forward_canonical.md`.

| ticker | folds run | folds published | canonical net mean (this run) | published | diff | B&H mean (this run) | published |
|---|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 62 | 62 | -0.0011 | -0.0011 | -0.0000 | 0.0644 | 0.0644 |
| AMZN | 62 | 62 | -0.0067 | -0.0067 | 0.0000 | 0.0692 | 0.0692 |
| GOOGL | 62 | 62 | -0.0053 | -0.0053 | 0.0000 | 0.0593 | 0.0593 |
| META | 40 | 40 | 0.0022 | 0.0022 | -0.0000 | 0.0745 | 0.0745 |
| MSFT | 62 | 62 | 0.0057 | 0.0057 | 0.0000 | 0.0537 | 0.0537 |
| NVDA | 62 | 62 | 0.0178 | 0.0178 | 0.0000 | 0.1402 | 0.1402 |
| TSLA | 48 | 48 | 0.0490 | 0.0490 | 0.0000 | 0.1061 | 0.1061 |

Max |diff| on canonical net mean across tickers: 0.0000. A 0.0000 max diff confirms this OOF pass is the same folds/model as the canonical report.

## Headline: always-invested variants vs equal-weight B&H

Folds: 39 | `ew` net mean/std/worst: 0.0887 / 0.1447 / -0.2414 | `ew` gross (arithmetic B&H) mean: 0.0902 | compounded EW B&H mean: 0.0940 | no-rebalance B&H mean: 0.0951

Sharpe proxy = annualized from the pooled daily net returns (mean/std x sqrt(252)); it includes the cost spikes of rebalance days. Turnover = mean sum_i |dw| per fold (1.0 = one full portfolio side).

| variant | net mean/fold | net std | worst fold | Sharpe proxy | turnover/fold | cost/fold | gross mean | Δ vs ew (mean, t, win%) | bar (Δ>=50bps & t>=2) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| ew | 0.0887 | 0.1447 | -0.2414 | 1.22 | 1.00 | 0.0015 | 0.0902 | — (benchmark) | — |
| tilt_0.25_daily | 0.0812 | 0.1479 | -0.2624 | 1.08 | 7.32 | 0.0110 | 0.0921 | -0.0075 (t=-3.68, 28.2%) | fail |
| tilt_0.5_daily | 0.0760 | 0.1511 | -0.2901 | 0.98 | 11.98 | 0.0180 | 0.0940 | -0.0126 (t=-3.34, 30.8%) | fail |
| tilt_1.0_daily | 0.0723 | 0.1538 | -0.3127 | 0.92 | 14.49 | 0.0217 | 0.0941 | -0.0163 (t=-3.50, 28.2%) | fail |
| tilt_0.25_weekly | 0.0884 | 0.1473 | -0.2503 | 1.18 | 2.88 | 0.0043 | 0.0927 | -0.0003 (t=-0.14, 51.3%) | fail |
| tilt_0.5_weekly | 0.0882 | 0.1493 | -0.2663 | 1.14 | 4.32 | 0.0065 | 0.0947 | -0.0004 (t=-0.12, 53.8%) | fail |
| tilt_1.0_weekly | 0.0877 | 0.1498 | -0.2934 | 1.12 | 5.11 | 0.0077 | 0.0953 | -0.0010 (t=-0.20, 46.2%) | fail |
| tilt_0.5_threshold | 0.0844 | 0.1503 | -0.2880 | 1.09 | 6.50 | 0.0097 | 0.0941 | -0.0043 (t=-1.33, 41.0%) | fail |
| tilt_ls_1.0_weekly | 0.0875 | 0.1526 | -0.2982 | 1.08 | 6.45 | 0.0097 | 0.0972 | -0.0011 (t=-0.19, 48.7%) | fail |
| probw_daily | 0.0590 | 0.2011 | -0.4652 | 0.57 | 30.43 | 0.0457 | 0.1046 | -0.0297 (t=-2.04, 30.8%) | fail |
| probw_weekly | 0.0695 | 0.1852 | -0.3588 | 0.67 | 9.66 | 0.0145 | 0.0840 | -0.0192 (t=-1.35, 43.6%) | fail |

## Cross-sectional signal diagnostic (z vs next-day return)

Per day, Spearman across the 7 names between z_t (equivalently p_t: z is affine in p within a day) and r_{t+1}; then mean over days and the t-stat of the daily series. Top-2-minus-bottom-2 is the next-day return spread of the two highest-z names minus the two lowest-z names.

| diagnostic | value |
|---|---:|
| days | 2519 |
| mean daily Spearman(z, r_next) | 0.0046 |
| std of daily Spearman | 0.4252 |
| t-stat of mean Spearman | 0.54 |
| share of days with positive Spearman | 49.3% |
| mean daily Spearman(p, r_next) | 0.0046 |
| t-stat of mean Spearman(p, r_next) | 0.54 |
| top2-minus-bottom2 next-day spread | 0.0003 |
| t-stat of that spread | 0.78 |
| share of days with positive spread | 49.3% |

## Primary variant fold by fold

`ew` vs `tilt_0.5_weekly` net per fold (same accounting; Δ = primary - ew).

| fold | start | end | ew net | primary net | Δ |
|---:|---|---|---:|---:|---:|
| 0 | 2015-12-21 | 2016-03-22 | 0.0031 | 0.0258 | 0.0226 |
| 1 | 2016-03-23 | 2016-06-21 | 0.0392 | 0.0308 | -0.0084 |
| 2 | 2016-06-22 | 2016-09-20 | 0.1521 | 0.1531 | 0.0009 |
| 3 | 2016-09-21 | 2016-12-19 | 0.0887 | 0.1195 | 0.0309 |
| 4 | 2016-12-20 | 2017-03-22 | 0.1078 | 0.1194 | 0.0116 |
| 5 | 2017-03-23 | 2017-06-21 | 0.1985 | 0.2118 | 0.0133 |
| 6 | 2017-06-22 | 2017-09-20 | 0.0419 | 0.0292 | -0.0127 |
| 7 | 2017-09-21 | 2017-12-19 | 0.0948 | 0.1073 | 0.0125 |
| 8 | 2017-12-20 | 2018-03-22 | 0.0308 | 0.0336 | 0.0028 |
| 9 | 2018-03-23 | 2018-06-21 | 0.1476 | 0.1660 | 0.0184 |
| 10 | 2018-06-22 | 2018-09-20 | 0.0328 | -0.0075 | -0.0403 |
| 11 | 2018-09-21 | 2018-12-20 | -0.2414 | -0.2576 | -0.0161 |
| 12 | 2018-12-21 | 2019-03-25 | 0.2014 | 0.2151 | 0.0137 |
| 13 | 2019-03-26 | 2019-06-24 | -0.0028 | -0.0203 | -0.0174 |
| 14 | 2019-06-25 | 2019-09-23 | 0.0517 | 0.0572 | 0.0055 |
| 15 | 2019-09-24 | 2019-12-20 | 0.2398 | 0.2578 | 0.0180 |
| 16 | 2019-12-23 | 2020-03-24 | 0.0135 | 0.0227 | 0.0092 |
| 17 | 2020-03-25 | 2020-06-23 | 0.4138 | 0.4140 | 0.0002 |
| 18 | 2020-06-24 | 2020-09-22 | 0.2176 | 0.1924 | -0.0252 |
| 19 | 2020-09-23 | 2020-12-21 | 0.1985 | 0.1660 | -0.0325 |
| 20 | 2020-12-22 | 2021-03-24 | 0.0270 | 0.0228 | -0.0042 |
| 21 | 2021-03-25 | 2021-06-23 | 0.1878 | 0.1772 | -0.0106 |
| 22 | 2021-06-24 | 2021-09-22 | 0.0941 | 0.1135 | 0.0194 |
| 23 | 2021-09-23 | 2021-12-21 | 0.1370 | 0.0954 | -0.0416 |
| 24 | 2021-12-22 | 2022-03-23 | -0.0557 | -0.0461 | 0.0096 |
| 25 | 2022-03-24 | 2022-06-23 | -0.2358 | -0.2663 | -0.0305 |
| 26 | 2022-06-24 | 2022-09-22 | -0.0707 | -0.0859 | -0.0152 |
| 27 | 2022-09-23 | 2022-12-21 | -0.1511 | -0.2045 | -0.0535 |
| 28 | 2022-12-22 | 2023-03-24 | 0.3378 | 0.3231 | -0.0147 |
| 29 | 2023-03-27 | 2023-06-26 | 0.2815 | 0.3152 | 0.0337 |
| 30 | 2023-06-27 | 2023-09-25 | 0.0004 | 0.0240 | 0.0236 |
| 31 | 2023-09-26 | 2023-12-22 | 0.1495 | 0.1469 | -0.0026 |
| 32 | 2023-12-26 | 2024-03-26 | 0.1318 | 0.1305 | -0.0013 |
| 33 | 2024-03-27 | 2024-06-26 | 0.1660 | 0.1626 | -0.0034 |
| 34 | 2024-06-27 | 2024-09-25 | 0.0486 | 0.0903 | 0.0418 |
| 35 | 2024-09-26 | 2024-12-24 | 0.1980 | 0.1862 | -0.0118 |
| 36 | 2024-12-26 | 2025-03-28 | -0.2017 | -0.1682 | 0.0335 |
| 37 | 2025-03-31 | 2025-06-30 | 0.2045 | 0.2060 | 0.0015 |
| 38 | 2025-07-01 | 2025-09-29 | 0.1793 | 0.1818 | 0.0025 |

## Where the tilt puts its weight

Mean target weight per ticker over all decision days, and the primary variant's gross contribution delta vs ew per fold.

| ticker | ew weight | tilt_0.5_weekly weight | probw_weekly weight | Δ gross/fold (primary - ew) |
|---|---:|---:|---:|---:|
| AAPL | 0.143 | 0.123 | 0.115 | -0.0011 |
| AMZN | 0.143 | 0.142 | 0.099 | -0.0008 |
| GOOGL | 0.143 | 0.133 | 0.097 | 0.0008 |
| META | 0.143 | 0.127 | 0.106 | -0.0018 |
| MSFT | 0.143 | 0.127 | 0.094 | -0.0009 |
| NVDA | 0.143 | 0.170 | 0.219 | 0.0019 |
| TSLA | 0.143 | 0.178 | 0.270 | 0.0064 |

## Verdict

Pre-stated bar for the primary (`tilt_0.5_weekly`): paired mean Δ net vs `ew` >= +0.005/fold (50 bps) AND paired t >= 2.

- **Primary**: Δ net -0.0004/fold (t=-0.12, win 53.8% of folds); gross Δ 0.0045 (t=1.28); turnover/fold 4.32 vs 1.00 for ew -> **fails the bar: the tilt does not beat always-invested EW after costs.**
- **Signal diagnostic**: no detectable cross-sectional rank signal (mean Spearman 0.0046, t=0.54): the probability does not order these 7 names better than chance.
- **Best non-EW variant**: `tilt_0.25_weekly` at 0.0884/fold vs ew 0.0887 (Δ -0.0003, B&H EW compounded 0.0940).
- **Honest read**: gross Δ is 0.0045 (t=1.28) but rebalancing costs 0.0065/fold turn it into -0.0004 net: the apparent edge is smaller than the cost of trading it. The positive gross attribution is carried by TSLA (+0.0064/fold, 69.9% of the positive total). With a cross-sectional Spearman t of 0.54, this is consistent with noise rather than a harvestable ranking edge.

## Execution notes

- AAPL: 36 features, 4439 usable rows.
- AMZN: 36 features, 4438 usable rows.
- GOOGL: 36 features, 4439 usable rows.
- META: 36 features, 3084 usable rows.
- MSFT: 36 features, 4439 usable rows.
- NVDA: 36 features, 4439 usable rows.
- TSLA: 36 features, 3561 usable rows.
- AAPL: 62 folds through the shared OOF pass.
- AMZN: 62 folds through the shared OOF pass.
- GOOGL: 62 folds through the shared OOF pass.
- META: 40 folds through the shared OOF pass.
- MSFT: 62 folds through the shared OOF pass.
- NVDA: 62 folds through the shared OOF pass.
- TSLA: 48 folds through the shared OOF pass.
- Runtime (single OOF pass per ticker, all portfolio variants analytic): 82.4s. n_estimators=100, seed=42, max_folds=None, cost/side=0.0015.

## How to reproduce

```bash
uv run python docs/research/tilt_exposure_ab.py
```
