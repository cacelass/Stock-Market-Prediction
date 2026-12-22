# Market-level news sentiment as a timing signal for the equal-weight portfolio

> **Real data**, news-mood exposure overlays on the 7-ticker equal-weight portfolio (38,203 scored articles, 2017-01-04 .. 2026-03-25). Experiment only: no production code was changed.

## Question

The per-ticker sentiment A/B (`news_history_ab_report.md`) found no lift when sentiment is added as features to the price model. This asks a different question: does the **aggregate** news mood of the covered names have market-timing value - can an exposure overlay driven by market sentiment beat always-invested equal weight? It is the news counterpart of the price-regime overlay (`regime_overlay_ab_report.md`: Sharpe up, mean down, bar failed): a different signal (news mood, not price volatility), the same bar.

## Data and market sentiment index

- Sentiment: `data/raw/news_<T>_daily_sentiment.csv` (pipeline VADER+LM), 7 tickers, 13,138 daily rows, 38,203 articles, 2017-01-03 .. 2026-03-26.
- Prices: `data/interim/features_<T>_ml_ready.csv` close columns - the same 7-name mega-cap tech basket as the rest of the research. Span used: 2017-01-04 .. 2026-03-25 (2318 trading days) = sentiment span intersected with the price span.
- `mood_t` = news-count-weighted cross-ticker mean of `sentiment_compound` over the tickers with news on t; `breadth_t` = share of those tickers with compound > 0; `volume_t` = total articles that day. The daily sentiment files are already keyed by effective trading date (16:00 ET cutoff upstream), so mood_t is known at the close of t.
- Days with no news across all 7 tickers: 0 (neutral fill would apply, none needed). Sentiment dates outside the price index: 3 (exchange holidays / one past the price end).
- Mood summary: mean 0.1025, std 0.1750, lag-1 autocorr 0.12, mean tickers with news/day 5.7/7. The index is positive on average (VADER compound is positively biased on news text), which is why the gate uses a train-window MEDIAN, not zero.
- Caveat: mood is weighted by news_count, so TSLA/NVDA (the most covered) dominate it, and the 'market' is the same 7 tech names that make up the portfolio - this is a tech-basket mood, not the broad market.

## Timeline and accounting

- 1817 decision days with a next-day return after a 500-day warm-up (2017-01-04 .. 2018-12-28), cut into 28 non-overlapping 63-trading-day folds (53 trailing days not scored). Each fold starts flat.
- Decision at close t from data up to t sets exposure e_t on the EW portfolio, earning the t -> t+1 return. Cost = 0.0015 (15 bps/side) x |de_t| (weights are e_t/n, so the traded notional is exactly |de_t|). No fold-end liquidation cost. Net/fold = gross - cost.
- Weekly rebalance: exposure recomputed every 5 trading days (aligned to the fold start) and held in between.
- Causal calibration per fold: the 500 mood/volume days before the fold set the mood median, the volume z-score mean/std and its 80th percentile. Nothing from the evaluated fold enters any threshold. The first fold starts only when the full train window exists.

## Overlay definitions (pre-registered)

| variant | rule |
|---|---|
| `ew` | exposure 1.0 every day (always-invested equal weight, the B&H reference) |
| `mood_gate` | e = 1.0 if rolling-20d mood >= train median, else 0.5 (follow the mood) |
| `mood_contra` | e = 0.5 if rolling-20d mood >= train median, else 1.0 (fade the mood) |
| `volume_risk` | e = 0.5 if news-volume z-score > train q80, else 1.0 (attention = risk) |
| `mood_vol_combo` | e = min(mood_gate, volume_risk) |

PRIMARY variant (pre-registered): `mood_gate`. Pre-stated bar: annualized Sharpe proxy gain >= +0.05 AND worst fold better than `ew` AND mean net/fold >= `ew` mean - 0.002 (20 bps).

## Headline: risk / return (28 folds, net of costs)

Folds: 28 | `ew` net mean/std/worst: 0.0982 / 0.1772 / -0.3114 | Sharpe proxy (annualized, pooled daily) 1.25 | fold Sharpe 0.55 | max drawdown (pooled) 0.4968

Sharpe proxy = mean/std x sqrt(252) of the pooled daily net returns; fold Sharpe = mean/std of the per-fold nets. MDD pooled = max drawdown of the concatenated daily net path; MDD worst = worst per-fold max drawdown. Exposure = mean invested fraction; floor share = share of days at 0.5. Turnover = mean |de| per fold (1.0 = one full side).

| variant | net mean | net std | worst fold | Sharpe proxy | fold Sharpe | MDD pooled | MDD worst | exposure | floor share | turnover/fold | cost/fold | gross mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ew | 0.0982 | 0.1772 | -0.3114 | 1.25 | 0.55 | 0.4968 | 0.3299 | 1.000 | — | 1.00 | 0.0015 | 0.0997 |
| mood_gate | 0.0731 | 0.1303 | -0.1557 | 1.24 | 0.56 | 0.3918 | 0.2829 | 0.789 | 0.42 | 1.64 | 0.0025 | 0.0756 |
| mood_contra | 0.0716 | 0.1471 | -0.3114 | 1.11 | 0.49 | 0.4336 | 0.3299 | 0.711 | 0.58 | 1.61 | 0.0024 | 0.0740 |
| volume_risk | 0.0752 | 0.1632 | -0.3050 | 1.06 | 0.46 | 0.4600 | 0.3284 | 0.889 | 0.22 | 2.84 | 0.0043 | 0.0794 |
| mood_vol_combo | 0.0695 | 0.1231 | -0.1557 | 1.24 | 0.56 | 0.3722 | 0.2840 | 0.744 | 0.51 | 2.21 | 0.0033 | 0.0728 |

## Overlays vs `ew` (paired over folds)

Delta = variant - `ew` on the same fold (net). The bar requires all three: Sharpe proxy gain >= +0.05, worst fold better than `ew`'s, and mean not worse than `ew` - 20 bps.

| variant | Δ net mean (t, win%) | Δ Sharpe proxy | worst fold better? | mean within 20 bps? | bar |
|---|---|---:|---|---|---|
| mood_gate | -0.0251 (t=-1.96, 17.9%) | -0.02 | yes | no | fail |
| mood_contra | -0.0266 (t=-2.62, 28.6%) | -0.15 | no | no | fail |
| volume_risk | -0.0230 (t=-3.10, 17.9%) | -0.19 | yes | no | fail |
| mood_vol_combo | -0.0287 (t=-2.15, 21.4%) | -0.02 | yes | no | fail |

## Proportionality check: timing or just holding less?

Gross ratio / mean exposure, where gross ratio = variant gross mean / `ew` gross mean. Near 1 = the overlay only scales the portfolio down with exposure; above 1 = return per unit of exposure improved (the cut avoided bad periods); below 1 = the opposite.

| variant | gross ratio | exposure | gross ratio / exposure |
|---|---:|---:|---:|
| mood_gate | 0.758 | 0.789 | 0.961 |
| mood_contra | 0.742 | 0.711 | 1.043 |
| volume_risk | 0.797 | 0.889 | 0.896 |
| mood_vol_combo | 0.730 | 0.744 | 0.981 |

## Mood vs future market return (honest inference)

Spearman correlation between the signal at t and the compounded EW return over t+1 .. t+20 (overlapping windows, so the pairs are serially dependent). CI/p = circular block bootstrap (block 20 days, 2000 resamples); `t_eff` = plain t with the deliberately conservative n_eff = n/20. No threshold or fold enters this table - it is the raw timing information.

| signal | pairs | Spearman rho | bootstrap 95% CI | bootstrap p | t_eff |
|---|---:|---:|---|---:|---:|
| mood (daily) vs next-20d EW return | 2298 | 0.0059 | [-0.0512, 0.0627] | 0.851 | 0.06 |
| mood20 vs next-20d EW return | 2279 | 0.0869 | [-0.0641, 0.2250] | 0.241 | 0.92 |
| breadth vs next-20d EW return | 2298 | -0.0273 | [-0.0814, 0.0246] | 0.298 | -0.29 |
| volume (news count) vs next-20d EW return | 2298 | -0.0306 | [-0.1036, 0.0401] | 0.404 | -0.32 |
| mood20 vs next-1d EW return | 2298 | 0.0078 | [-0.0330, 0.0450] | 0.738 | 0.37 |
| mood20 vs TRAILING 20d return (momentum diagnostic) | 2299 | 0.3474 | [0.2287, 0.4504] | 0.000 | 3.94 |

Descriptive only, IN-SAMPLE: mean next-20d EW return by full-sample quintile of the signal (quintiles are computed on the whole span, so a monotone pattern here would be an upper bound, not a test).

| mood quintile | days | mean next-20d EW return |
|---:|---:|---:|
| 1 | 440 | 3.53% |
| 2 | 460 | 0.68% |
| 3 | 459 | 2.22% |
| 4 | 460 | 3.33% |
| 5 | 460 | 3.79% |

## Primary variant fold by fold

`ew` vs `mood_gate` net per fold (same accounting; Δ = primary - ew).

| fold | start | end | ew net | primary net | Δ | primary exposure | mood median (train) |
|---:|---|---|---:|---:|---:|---:|---:|
| 0 | 2018-12-31 | 2019-04-01 | 0.1808 | 0.1282 | -0.0526 | 0.80 | 0.0671 |
| 1 | 2019-04-02 | 2019-07-01 | -0.0003 | -0.0133 | -0.0130 | 0.86 | 0.0676 |
| 2 | 2019-07-02 | 2019-09-30 | 0.0307 | 0.0108 | -0.0199 | 0.88 | 0.0689 |
| 3 | 2019-10-01 | 2019-12-30 | 0.2324 | 0.1374 | -0.0950 | 0.70 | 0.0757 |
| 4 | 2019-12-31 | 2020-03-31 | 0.0019 | 0.0145 | 0.0126 | 0.90 | 0.0789 |
| 5 | 2020-04-01 | 2020-06-30 | 0.4656 | 0.3368 | -0.1287 | 0.72 | 0.0892 |
| 6 | 2020-07-01 | 2020-09-29 | 0.2434 | 0.2434 | 0.0000 | 1.00 | 0.0858 |
| 7 | 2020-09-30 | 2020-12-29 | 0.1458 | 0.1458 | 0.0000 | 1.00 | 0.0893 |
| 8 | 2020-12-30 | 2021-03-31 | 0.0585 | 0.0146 | -0.0438 | 0.86 | 0.1093 |
| 9 | 2021-04-01 | 2021-06-30 | 0.1555 | 0.0945 | -0.0610 | 0.82 | 0.1137 |
| 10 | 2021-07-01 | 2021-09-29 | 0.0392 | 0.0333 | -0.0060 | 0.76 | 0.1216 |
| 11 | 2021-09-30 | 2021-12-29 | 0.1923 | 0.1353 | -0.0570 | 0.64 | 0.1260 |
| 12 | 2021-12-30 | 2022-03-30 | -0.0677 | -0.1040 | -0.0363 | 0.62 | 0.1278 |
| 13 | 2022-03-31 | 2022-06-30 | -0.3114 | -0.1557 | 0.1557 | 0.50 | 0.1214 |
| 14 | 2022-07-01 | 2022-09-29 | -0.0350 | -0.0175 | 0.0175 | 0.50 | 0.1152 |
| 15 | 2022-09-30 | 2022-12-29 | -0.1207 | -0.1348 | -0.0141 | 0.64 | 0.1035 |
| 16 | 2022-12-30 | 2023-03-31 | 0.3801 | 0.2118 | -0.1684 | 0.70 | 0.0916 |
| 17 | 2023-04-03 | 2023-07-03 | 0.2750 | 0.2840 | 0.0090 | 0.96 | 0.0853 |
| 18 | 2023-07-05 | 2023-10-02 | -0.0200 | -0.0200 | 0.0000 | 1.00 | 0.0873 |
| 19 | 2023-10-03 | 2024-01-02 | 0.1025 | 0.1025 | 0.0000 | 1.00 | 0.0905 |
| 20 | 2024-01-03 | 2024-04-03 | 0.1528 | 0.1200 | -0.0327 | 0.88 | 0.1009 |
| 21 | 2024-04-04 | 2024-07-03 | 0.2422 | 0.2086 | -0.0336 | 0.88 | 0.1108 |
| 22 | 2024-07-05 | 2024-10-02 | -0.0290 | -0.0824 | -0.0534 | 0.76 | 0.1240 |
| 23 | 2024-10-03 | 2025-01-02 | 0.1869 | 0.1833 | -0.0036 | 0.98 | 0.1307 |
| 24 | 2025-01-03 | 2025-04-04 | -0.2704 | -0.1352 | 0.1352 | 0.50 | 0.1443 |
| 25 | 2025-04-07 | 2025-07-08 | 0.3170 | 0.1640 | -0.1530 | 0.64 | 0.1421 |
| 26 | 2025-07-09 | 2025-10-06 | 0.1592 | 0.1269 | -0.0323 | 0.84 | 0.1317 |
| 27 | 2025-10-07 | 2026-01-06 | 0.0425 | 0.0138 | -0.0286 | 0.74 | 0.1362 |

## Verdict

Pre-stated bar: Sharpe proxy gain >= +0.05 AND worst fold better than `ew` (-0.3114) AND mean net/fold >= 0.0962 (ew - 20 bps). PRIMARY = `mood_gate`.

- **Primary `mood_gate`**: net 0.0731 vs ew 0.0982 (Δ -0.0251, t=-1.96, win 17.9%); Sharpe proxy 1.24 vs 1.25 (Δ -0.02); worst fold -0.1557 vs -0.3114; MDD 0.3918 vs 0.4968 -> **fails the pre-stated bar** (Sharpe no, tail yes, mean no).
- Variants passing the full bar: none. With 4 correlated variants tested, a single marginal pass would not be strong evidence.
- Best by net mean: `volume_risk` (0.0752); best by Sharpe proxy: `mood_gate` (1.24); best worst fold: `mood_gate` (-0.1557). ew: mean 0.0982 / Sharpe 1.25 / worst -0.3114.
- Tail vs mean: 3/4 variants improve the worst fold and 0/4 keep the mean within 20 bps. The sets do not overlap: every tail improvement is paid with mean.
- Timing signal itself: Spearman(mood20, next-20d EW return) = 0.0869 (bootstrap 95% CI [-0.0641, 0.2250], p=0.241); volume vs next-20d = -0.0306 (p=0.404). Neither is distinguishable from zero, so there is no timing edge to harvest.
- The only correlation that clearly clears zero is with the PAST: mood20 vs trailing 20d return rho = 0.3474 (CI [0.2287, 0.4504], p=0.000). The mood index partly echoes recent price action (momentum leak), and what it adds about the future is not significant - exactly what an overlay on it would need.
- Honest read: sentiment here is a weak, noisy, mean-reverting-ish mood index; an exposure overlay on it can only subtract mean in a bull sample unless the signal is genuinely predictive. The bar is a point-estimate bar, and the correlation table is the honest test of whether there is anything to time.

## Execution notes

- AAPL: 1823 daily sentiment rows, 5143 articles.
- AMZN: 1912 daily sentiment rows, 5588 articles.
- GOOGL: 1880 daily sentiment rows, 5143 articles.
- META: 1842 daily sentiment rows, 4917 articles.
- MSFT: 1864 daily sentiment rows, 5011 articles.
- NVDA: 1934 daily sentiment rows, 5855 articles.
- TSLA: 1883 daily sentiment rows, 6546 articles.
- The two in-span sentiment dates on exchange holidays (2018-12-05, 2025-01-09) are dropped by the price-index alignment; their news is lost, not attributed elsewhere.
- Train-window calibration (mean over 28 folds): mood median 0.1049, volume mean 15.1, volume z q80 0.67.
- Runtime: 0.8s. cost/side=0.0015, max_folds=None, weekly rebalance every 5 days, floor=0.5.

## How to reproduce

```bash
uv run python docs/research/market_sentiment_timing_ab.py
```
