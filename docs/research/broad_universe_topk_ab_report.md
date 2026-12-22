# Broad-universe cross-sectional top-k A/B (price-only pooled ranking)

> **Real data**: 52 US large-cap series, adjusted closes 2010-01-04 .. 2026-12-21 from `data/raw/prices_universe.csv`, pooled into one walk-forward model. Experiment only: no production code was changed.

## Question

Every earlier cross-sectional test in this repo ranked 7 highly correlated tech mega-caps, where the ranking had no power: `topk_allocation_ab` measured a random-control p-value of 0.070 for `top2_weekly`, and `tilt_exposure_ab` a mean daily Spearman of 0.0046 (t=0.54). With a cross-section of 46-52 names per date the same question finally has power: **does a pooled price-only probability rank names well enough to beat a random rotation of the same universe?** If the model has any cross-sectional skill, top-k should beat the random control clearly; if it does not, top-k sits inside the random distribution no matter how many names it ranks.

## Design (fixed before looking at results)

- **Universe**: every series in `prices_universe.csv` (52 names; late listings only exist from their first quote). A date/week is scored only if at least 20 names have features and a 5-day forward return.
- **Features** (identical for every ticker, prices only, all causal rolling windows):

| feature | definition |
|---|---|
| `ret_1` | 1-day simple return |
| `ret_5` | 5-day simple return |
| `ret_20` | 20-day simple return |
| `mom_60` | 60-day momentum (cumulative return) |
| `mom_126` | 126-day momentum (cumulative return) |
| `vol_20` | 20-day rolling std of daily returns |
| `vol_60` | 60-day rolling std of daily returns |
| `rsi_14` | 14-day Wilder RSI |
| `ma20_gap` | close / 20-day MA - 1 |
| `ma60_gap` | close / 60-day MA - 1 |
| `dd_252` | close / 252-day rolling max - 1 (drawdown) |

- `mom_20` is exactly `ret_20` (same 20-day window; simple vs log return is monotone), so it is counted once as `ret_20`. No volume feature exists: the source has prices only.
- **Label**: `fwd_5d = close(t+5)/close(t) - 1` per ticker. Primary `fwd_5d > 0`; secondary `fwd_5d > 2%` (the project's production threshold) is reported alongside.
- **Walk-forward**: pooled rows of all tickers; expanding train with at least 4 calendar years, test = next calendar year, step = 1 year. Embargo: the last 5 trading dates before each test start are purged from train, so no train label window (t -> t+5) can reach into the test block. No subsampling: the largest fit is ~200k pooled rows x 11 features.
- **Model**: `RandomForestClassifier(n_estimators=100, class_weight='balanced', random_state=42, n_jobs=-1)`, one fit per fold and label, predicting every test row. The same model ranks all tickers; no ticker identity is used.
- **Costs**: 15 bps per side on traded notional `|w_t - w_t-1|`; weekly grid every 5 trading days, equal weight 1/k, no end-of-fold liquidation. Each test year is an independent sleeve starting flat.
- **Random control**: 1000 draws of a k-name weekly rotation, uniform among the eligible names each week, same schedule and costs; the statistic is the mean net per fold so the comparison is against the real top-k mean net per fold.
- **Pre-stated skill bar**: top-k beats random for both k (p <= 0.05) AND bottom-k is worse than random for both k (p <= 0.05) AND at least one mechanistic measure passes (mean IC t >= 2 or mean per-date AUC t >= 2, both on non-overlapping dates). Otherwise the result is reported as suggestive or as no demonstrated skill.

## Data

- Prices: `data/raw/prices_universe.csv`, 4268 dates x 52 series, 2010-01-04 .. 2026-12-21.
- Pooled feature rows: 195,167 (52 tickers with >= 300 usable prices); rows with a 5-day label: 207,959 of 208,219 (only the last 5 dates of each series have no label).
- Names with a quote per calendar year (late listings enter the cross-section when they list):

| year | names |
|---:|---:|
| 2010 | 46 |
| 2011 | 46 |
| 2012 | 47 |
| 2013 | 47 |
| 2014 | 48 |
| 2015 | 48 |
| 2016 | 49 |
| 2017 | 49 |
| 2018 | 49 |
| 2019 | 49 |
| 2020 | 50 |
| 2021 | 50 |
| 2022 | 50 |
| 2023 | 50 |
| 2024 | 51 |
| 2025 | 52 |
| 2026 | 52 |

## Walk-forward folds

One row per test year and label run (both labels share the same date protocol; rows differ only in the label column and therefore in `n_train`).

| label | test year | train rows | train dates | train span | test rows | test rows labeled |
|---|---:|---:|---:|---|---:|---:|
| `pos` | 2015 | 46,244 | 1002 | 2010-12-31 .. 2014-12-23 | 11,990 | 11,990 |
| `pos` | 2016 | 58,229 | 1254 | 2010-12-31 .. 2015-12-23 | 12,096 | 12,096 |
| `pos` | 2017 | 70,325 | 1506 | 2010-12-31 .. 2016-12-22 | 12,143 | 12,143 |
| `pos` | 2018 | 82,463 | 1757 | 2010-12-31 .. 2017-12-21 | 12,299 | 12,299 |
| `pos` | 2019 | 94,762 | 2008 | 2010-12-31 .. 2018-12-21 | 12,348 | 12,348 |
| `pos` | 2020 | 107,110 | 2260 | 2010-12-31 .. 2019-12-23 | 12,397 | 12,397 |
| `pos` | 2021 | 119,507 | 2513 | 2010-12-31 .. 2020-12-23 | 12,414 | 12,414 |
| `pos` | 2022 | 131,916 | 2765 | 2010-12-31 .. 2021-12-23 | 12,550 | 12,550 |
| `pos` | 2023 | 144,466 | 3016 | 2010-12-31 .. 2022-12-22 | 12,500 | 12,500 |
| `pos` | 2024 | 156,966 | 3266 | 2010-12-31 .. 2023-12-21 | 12,600 | 12,600 |
| `pos` | 2025 | 169,566 | 3518 | 2010-12-31 .. 2024-12-23 | 12,692 | 12,692 |
| `pos` | 2026 | 182,253 | 3768 | 2010-12-31 .. 2025-12-23 | 12,659 | 12,399 |
| `gt2` | 2015 | 46,244 | 1002 | 2010-12-31 .. 2014-12-23 | 11,990 | 11,990 |
| `gt2` | 2016 | 58,229 | 1254 | 2010-12-31 .. 2015-12-23 | 12,096 | 12,096 |
| `gt2` | 2017 | 70,325 | 1506 | 2010-12-31 .. 2016-12-22 | 12,143 | 12,143 |
| `gt2` | 2018 | 82,463 | 1757 | 2010-12-31 .. 2017-12-21 | 12,299 | 12,299 |
| `gt2` | 2019 | 94,762 | 2008 | 2010-12-31 .. 2018-12-21 | 12,348 | 12,348 |
| `gt2` | 2020 | 107,110 | 2260 | 2010-12-31 .. 2019-12-23 | 12,397 | 12,397 |
| `gt2` | 2021 | 119,507 | 2513 | 2010-12-31 .. 2020-12-23 | 12,414 | 12,414 |
| `gt2` | 2022 | 131,916 | 2765 | 2010-12-31 .. 2021-12-23 | 12,550 | 12,550 |
| `gt2` | 2023 | 144,466 | 3016 | 2010-12-31 .. 2022-12-22 | 12,500 | 12,500 |
| `gt2` | 2024 | 156,966 | 3266 | 2010-12-31 .. 2023-12-21 | 12,600 | 12,600 |
| `gt2` | 2025 | 169,566 | 3518 | 2010-12-31 .. 2024-12-23 | 12,692 | 12,692 |
| `gt2` | 2026 | 182,253 | 3768 | 2010-12-31 .. 2025-12-23 | 12,659 | 12,399 |

## Ranking metrics (out-of-fold)

Pooled AUC mixes cross-time and cross-name variation; the per-date AUC and the per-date Spearman are the cross-sectional measures that actually drive top-k. Overlapping 5-day windows make the naive t of both optimistic; the non-overlap t uses every 5th date.

| label | role | rows | pos rate | pooled AUC | per-year AUC mean ± sd (min) | mean per-date AUC (t naive, t non-overlap) | mean IC | IC t naive | IC t non-overlap | dates IC>0 |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| `pos` | primary | 148,428 | 54.9% | 0.5027 | 0.5062 ± 0.0092 (0.4914) | 0.5037 (t=1.75, 0.93) | 0.0038 | 1.33 | 0.46 | 51.4% |
| `gt2` | secondary | 148,428 | 29.4% | 0.5631 | 0.5568 ± 0.0195 (0.5202) | 0.5345 (t=13.76, 7.20) | 0.0527 | 16.79 | 8.90 | 61.8% |

### AUC and cross-sectional IC per test year

| label | year | AUC (pooled rows) | mean per-date IC | dates |
|---|---:|---:|---:|---:|
| `pos` | 2015 | 0.5049 | 0.0089 | 245 |
| `pos` | 2016 | 0.5109 | 0.0135 | 251 |
| `pos` | 2017 | 0.4989 | -0.0055 | 251 |
| `pos` | 2018 | 0.5275 | 0.0325 | 243 |
| `pos` | 2019 | 0.4980 | 0.0027 | 250 |
| `pos` | 2020 | 0.5140 | 0.0140 | 243 |
| `pos` | 2021 | 0.5036 | -0.0089 | 252 |
| `pos` | 2022 | 0.5048 | -0.0040 | 241 |
| `pos` | 2023 | 0.5033 | 0.0093 | 249 |
| `pos` | 2024 | 0.5046 | -0.0051 | 252 |
| `pos` | 2025 | 0.5121 | 0.0038 | 250 |
| `pos` | 2026 | 0.4914 | -0.0157 | 239 |
| `gt2` | 2015 | 0.5786 | 0.0637 | 231 |
| `gt2` | 2016 | 0.5900 | 0.0773 | 241 |
| `gt2` | 2017 | 0.5374 | 0.0489 | 248 |
| `gt2` | 2018 | 0.5540 | 0.0362 | 236 |
| `gt2` | 2019 | 0.5743 | 0.0708 | 247 |
| `gt2` | 2020 | 0.5604 | 0.0307 | 242 |
| `gt2` | 2021 | 0.5593 | 0.0462 | 251 |
| `gt2` | 2022 | 0.5382 | 0.0143 | 228 |
| `gt2` | 2023 | 0.5592 | 0.0764 | 250 |
| `gt2` | 2024 | 0.5450 | 0.0574 | 251 |
| `gt2` | 2025 | 0.5644 | 0.0651 | 249 |
| `gt2` | 2026 | 0.5202 | 0.0418 | 237 |

## Top-k portfolios (primary label `fwd_5d > 0`)

Weekly rotation, equal weight, 15 bps/side; mean per fold. B&H EW is the same universe on the same weekly grid with no costs: arithmetic (sum of weekly equal-weight returns, same accounting as the strategies) and compounded. The last column is the random-control p-value for the top-k mean (P(random >= real)) and, for bottom-k, P(random <= real).

| strategy | net mean/fold | gross mean | cost mean | vs B&H Δ (paired t) | random p-value |
|---|---:|---:|---:|---:|---:|
| `top5_weekly` | 0.0484 | 0.1739 | 0.1255 | -0.1288 (t=-3.97) | 0.418 |
| `bottom5_weekly` | 0.0719 | 0.1950 | 0.1231 | -0.1053 (t=-2.59) | 0.840 |
| `top10_weekly` | 0.0759 | 0.1850 | 0.1090 | -0.1013 (t=-3.88) | 0.160 |
| `bottom10_weekly` | 0.0624 | 0.1705 | 0.1082 | -0.1149 (t=-6.15) | 0.617 |
| *EW B&H arithmetic* | 0.1772 | 0.1772 | 0.0000 | — | — |
| *EW B&H compounded* | 0.1847 | — | — | — | — |
| *EW B&H hold (equal capital)* | 0.1805 | — | — | — | — |

### Random-control distribution

| k | random mean | p5 | p50 | p95 | real top-k | real bottom-k | P(random >= top) | P(random <= bottom) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 0.0406 | -0.0098 | 0.0411 | 0.0909 | 0.0484 | 0.0719 | 0.418 | 0.840 |
| 10 | 0.0555 | 0.0215 | 0.0554 | 0.0907 | 0.0759 | 0.0624 | 0.160 | 0.617 |

### Net per fold, per strategy

| year | top5_weekly | bottom5_weekly | top10_weekly | bottom10_weekly | B&H arith |
|---:|---:|---:|---:|---:|---:|
| 2015 | -0.0451 | -0.1754 | -0.0031 | -0.1679 | 0.0088 |
| 2016 | -0.0968 | 0.2986 | 0.0035 | 0.0978 | 0.2180 |
| 2017 | 0.2558 | 0.1361 | 0.2207 | 0.0993 | 0.2917 |
| 2018 | 0.0453 | -0.2787 | -0.0008 | -0.1319 | 0.0500 |
| 2019 | 0.2026 | 0.2502 | 0.2065 | 0.2594 | 0.3050 |
| 2020 | 0.0944 | 0.0258 | 0.3122 | 0.0510 | 0.2176 |
| 2021 | 0.1527 | 0.2099 | 0.0720 | 0.2555 | 0.2903 |
| 2022 | -0.1130 | -0.1986 | -0.1748 | -0.2087 | -0.0936 |
| 2023 | 0.0526 | 0.0665 | 0.1126 | 0.1859 | 0.2277 |
| 2024 | 0.0855 | -0.0598 | 0.0593 | 0.0280 | 0.2141 |
| 2025 | -0.1323 | 0.3616 | 0.0350 | 0.2004 | 0.2364 |
| 2026 | 0.0795 | 0.2267 | 0.0679 | 0.0796 | 0.1606 |

## Secondary label (`fwd_5d > 2%`): top-k means

Same protocol and costs as above. `voltop{k}_weekly` is a pure volatility ranking (top-k by trailing 20-day vol) and is the control that matters here: the `> 2%` event is easier to hit for volatile names, so a model that merely ranks volatility would look skilled. Vol tilt = mean(held vol - universe vol).

| strategy | net mean/fold | gross mean | cost mean | vs B&H Δ (paired t) | random p-value | vol tilt |
|---|---:|---:|---:|---:|---:|---:|
| `top5_weekly` | 0.1662 | 0.2746 | 0.1084 | -0.0110 (t=-0.51) | 0.000 | 0.0055 |
| `bottom5_weekly` | -0.0149 | 0.0987 | 0.1136 | -0.1922 (t=-4.98) | 0.030 | -0.0033 |
| `voltop5_weekly` | 0.3673 | 0.4044 | 0.0372 | 0.1900 (t=2.71) | 0.000 | 0.0168 |
| `top10_weekly` | 0.1475 | 0.2386 | 0.0911 | -0.0298 (t=-1.23) | 0.000 | 0.0041 |
| `bottom10_weekly` | 0.0467 | 0.1438 | 0.0971 | -0.1305 (t=-4.79) | 0.344 | -0.0029 |
| `voltop10_weekly` | 0.2864 | 0.3184 | 0.0320 | 0.1092 (t=2.20) | 0.000 | 0.0116 |

## Volatility-tilt diagnostic

Per-date cross-sectional Spearman of the probability with trailing 20-day vol, and of vol with the label. If the probability mostly ranks volatility, the label's ranking power is a volatility tilt, not return timing.

| label | mean Spearman(proba, vol_20) (t) | mean Spearman(vol_20, label) (t) |
|---|---:|---:|
| `pos` | 0.0086 (t=2.62) | -0.0026 (t=-0.68) |
| `gt2` | 0.3838 (t=113.07) | 0.0980 (t=26.13) |

## Verdict

**NO demonstrated cross-sectional skill.**

- Ranking: pooled AUC 0.5027 (primary label); mean per-date AUC 0.5037 (t naive=1.75, non-overlap=0.93); mean per-date Spearman 0.0038 (naive t=1.33, non-overlap t=0.46). Prior 7-name IC was 0.0046; the question is whether the wider cross-section moves it away from zero.
- Selection: best top-k net mean 0.0759 vs random-control medians k=5: 0.0411, k=10: 0.0554 and EW B&H 0.1772. Random-control p-values: k=5: P(random >= top)=0.418, P(random <= bottom)=0.840, k=10: P(random >= top)=0.160, P(random <= bottom)=0.617.
- Direction check: bottom-k net mean 0.0624 vs top-k 0.0759. The direction is mixed across k (bottom-k minus top-k: k=5: 0.0235, k=10: -0.0136), so the ordering carries no consistent direction. With only a dozen folds the portfolio comparison is noisy, so the random-control p-value is the binding test, not the top-vs-bottom gap.
- Secondary label contrast (`fwd_5d > 2%`): this event is genuinely rankable (pooled AUC 0.5631, mean IC 0.0527 t=16.79, top-k random p k=5: 0.000, k=10: 0.000), unlike the primary label. But the event is asymmetric and rewarded by volatility: mean Spearman(proba, vol_20) is 0.3838 (t=113.07) and a pure vol ranking gets k=5: 0.3673, k=10: 0.2864 vs the model's k=5: 0.1662, k=10: 0.1475. So it is evidence of volatility ranking, not of expected-return skill, and even so it trails EW B&H (0.1772).
- Honest read: even with 46-52 names the pooled price-only ranking does not separate from a random rotation, so the earlier 7-name null result is not explained by the narrow cross-section alone. That is an honest no-skill result for this feature set and model, not a proof that no ranking exists.

## Execution notes

- Protocol: horizon=5d, embargo=5d, min train=4y, weekly grid=5d, k=[5, 10], random draws=1000, cost/side=0.0015, seed=42, max_years=None.
- Runtime: 131.6s on 52 series.
- No harness, no commit: this is an experiment-only artifact.

## How to reproduce

```bash
uv run python docs/research/broad_universe_topk_ab.py
```
