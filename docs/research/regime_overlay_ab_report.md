# Regime de-risking overlay on an always-invested equal-weight B&H portfolio

> **Real data**, pure price-based exposure overlays on the 7-ticker equal-weight portfolio (no model, no OOF probability pass), on the canonical 39 portfolio folds of `tilt_exposure_ab_report.md` / `topk_risk_ab_report.md`. Experiment only: no production code was changed.

## Question

Could a regime de-risking overlay on an **always-invested** equal-weight B&H portfolio improve risk-adjusted return - cut the tail without losing the mean? The reference is `ew` itself (the benchmark that beat every selection/tilt variant so far). The regime is a RISK regime (trailing EW volatility / EW drawdown), not the weak price-probability signal, and exposure is bounded below by a floor (`e_t in [floor, 1.0]`) so the portfolio stays mostly invested.

## Why there is no OOF pass

Every rule here is a function of prices only (trailing 20-day EW volatility, EW drawdown, and train-window percentiles of those). No probability is used, so the RandomForest OOF pass of the other experiments is unnecessary and is skipped: this run takes seconds instead of ~80 s. `inversion/regime/temporal_clustering.py` was checked and is a correlation-state clusterer (KMeans over flattened correlation matrices), not a volatility-regime thresholder, so it is not used.

## Timeline and accounting

- Common OOF span of the 7 tickers: 2015-12-21 .. 2025-12-29 (2520 common dates); 2519 decision days with a next-day return, cut into 39 non-overlapping 63-trading-day portfolio folds (62 trailing days not scored). Each fold starts flat.
- Decision at close t from data up to t sets exposure e_t on the EW portfolio, earning the t -> t+1 return. Cost = 0.0015 (15 bps/side) x |de_t| (weights are e_t/n, so the traded notional is exactly |de_t|). No fold-end liquidation cost. Net/fold = gross - cost.
- Weekly rebalance: the exposure is recomputed every 5 trading days (aligned to the fold start) and held in between, so turnover is a handful of exposure changes per fold instead of daily ones.
- Causal calibration per fold: the train window is the 500 full-frame EW-return days before the fold (the canonical train length; every fold has the full window). `target_vol` = median 20d EW vol, `vol_q` = 80th pct of 20d EW vol, `dd_theta` = 95th pct of EW drawdown magnitudes (min 0.005). Nothing from the evaluated fold enters any threshold.

## Overlay definitions (pre-registered)

| variant | rule |
|---|---|
| `ew` | exposure 1.0 every day (always-invested equal weight, the B&H benchmark) |
| `voltarget_f{50,70}` | e_t = clip(target_vol / vol20_t, floor, 1.0); de-risk when realized vol exceeds its train median |
| `regime_f{50,70}` | e_t = floor when vol20_t > train-window 80th pct, else 1.0 (binary high-vol regime) |
| `dd_f{50,70}` | e_t = floor while EW drawdown magnitude > train 95th pct, restore below theta/2 |
| `combo_f{50,70}` | e_t = min(vol-target, drawdown) |

PRIMARY variant (pre-registered): `voltarget_f70`. Pre-stated bar: annualized Sharpe proxy gain >= +0.05 AND worst fold better than `ew` AND mean net/fold >= `ew` mean - 0.002 (20 bps).

## Reproduction check (span and EW benchmark)

The canonical span is rebuilt from the raw interim files by taking each ticker's walk-forward test blocks on its usable rows and intersecting them - no model is fitted. The `ew` benchmark is then checked against the `ew` row published in `tilt_exposure_ab_report.md` (same folds, same accounting).

| quantity | this run | canonical | diff |
|---|---:|---:|---:|
| first common OOF date | 2015-12-21 | 2015-12-21 | True |
| last common OOF date | 2025-12-29 | 2025-12-29 | True |
| common dates | 2520 | 2520 | 0 |
| portfolio folds | 39 | 39 | 0 |
| `ew` net mean/fold | 0.0887 | 0.0887 | -0.0000 |
| `ew` net std | 0.1447 | 0.1447 | 0.0000 |
| `ew` worst fold | -0.2414 | -0.2414 | -0.0000 |

Span and benchmark both reproduce the canonical experiment, so the folds and the accounting are the same ones the earlier reports used.

## Headline: risk / return (39 folds, net of costs)

Folds: 39 | `ew` net mean/std/worst: 0.0887 / 0.1447 / -0.2414 | Sharpe proxy (annualized, pooled daily) 1.22 | fold Sharpe 0.61 | max drawdown (pooled) 0.4976

Sharpe proxy = mean/std x sqrt(252) of the pooled daily net returns (same definition as the tilt report); fold Sharpe = mean/std of the per-fold nets. MDD pooled = max drawdown of the concatenated daily net path; MDD worst = worst per-fold max drawdown. Exposure = mean invested fraction; floor share = share of days at the variant's floor. Turnover = mean |de| per fold (1.0 = one full side).

| variant | net mean | net std | worst fold | Sharpe proxy | fold Sharpe | MDD pooled | MDD worst | exposure | floor share | turnover/fold | cost/fold | gross mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ew | 0.0887 | 0.1447 | -0.2414 | 1.22 | 0.61 | 0.4976 | 0.3299 | 1.000 | — | 1.00 | 0.0015 | 0.0902 |
| voltarget_f50 | 0.0782 | 0.1184 | -0.1875 | 1.39 | 0.66 | 0.3898 | 0.2160 | 0.861 | 0.07 | 1.37 | 0.0021 | 0.0803 |
| voltarget_f70 | 0.0811 | 0.1247 | -0.1907 | 1.35 | 0.65 | 0.4104 | 0.2470 | 0.889 | 0.22 | 1.27 | 0.0019 | 0.0830 |
| regime_f50 | 0.0790 | 0.1244 | -0.1728 | 1.33 | 0.63 | 0.4455 | 0.2406 | 0.888 | 0.22 | 1.31 | 0.0020 | 0.0810 |
| regime_f70 | 0.0829 | 0.1313 | -0.1916 | 1.29 | 0.63 | 0.4653 | 0.2752 | 0.933 | 0.22 | 1.18 | 0.0018 | 0.0846 |
| dd_f50 | 0.0790 | 0.1196 | -0.2017 | 1.33 | 0.66 | 0.3668 | 0.2829 | 0.893 | 0.21 | 1.06 | 0.0016 | 0.0806 |
| dd_f70 | 0.0829 | 0.1281 | -0.2017 | 1.29 | 0.65 | 0.4199 | 0.2955 | 0.936 | 0.21 | 1.04 | 0.0016 | 0.0844 |
| combo_f50 | 0.0740 | 0.1095 | -0.1875 | 1.40 | 0.68 | 0.3334 | 0.2110 | 0.827 | 0.23 | 1.26 | 0.0019 | 0.0759 |
| combo_f70 | 0.0785 | 0.1193 | -0.1907 | 1.33 | 0.66 | 0.3907 | 0.2470 | 0.877 | 0.30 | 1.20 | 0.0018 | 0.0803 |

## Overlays vs `ew` (paired over folds)

Delta = variant - `ew` on the same fold (net). The bar requires all three: Sharpe proxy gain >= +0.05, worst fold better than `ew`'s, and mean not worse than `ew` - 20 bps.

| variant | Δ net mean (t, win%) | Δ Sharpe proxy | worst fold better? | mean within 20 bps? | bar |
|---|---|---:|---|---|---|
| voltarget_f50 | -0.0104 (t=-1.44, 20.5%) | 0.17 | yes | no | fail |
| voltarget_f70 | -0.0076 (t=-1.50, 20.5%) | 0.13 | yes | no | fail |
| regime_f50 | -0.0097 (t=-1.45, 17.9%) | 0.11 | yes | no | fail |
| regime_f70 | -0.0058 (t=-1.45, 17.9%) | 0.08 | yes | no | fail |
| dd_f50 | -0.0096 (t=-1.24, 12.8%) | 0.11 | yes | no | fail |
| dd_f70 | -0.0058 (t=-1.24, 12.8%) | 0.08 | yes | no | fail |
| combo_f50 | -0.0147 (t=-1.65, 17.9%) | 0.18 | yes | no | fail |
| combo_f70 | -0.0101 (t=-1.76, 20.5%) | 0.12 | yes | no | fail |

## Proportionality check: is an overlay timing, or just holding less?

Gross ratio / mean exposure, where gross ratio = variant gross mean / `ew` gross mean. A value near 1 means the overlay only scales the portfolio down with exposure (pure de-risking, no timing); above 1 means the return per unit of exposure improved (the exposure cut avoided bad periods); below 1 the opposite.

| variant | gross ratio | exposure | gross ratio / exposure |
|---|---:|---:|---:|
| voltarget_f50 | 0.891 | 0.861 | 1.034 |
| voltarget_f70 | 0.920 | 0.889 | 1.035 |
| regime_f50 | 0.898 | 0.888 | 1.011 |
| regime_f70 | 0.939 | 0.933 | 1.006 |
| dd_f50 | 0.894 | 0.893 | 1.002 |
| dd_f70 | 0.937 | 0.936 | 1.001 |
| combo_f50 | 0.841 | 0.827 | 1.018 |
| combo_f70 | 0.891 | 0.877 | 1.015 |

## Primary variant fold by fold

`ew` vs `voltarget_f70` net per fold (same accounting; Δ = primary - ew).

| fold | start | end | ew net | primary net | Δ | primary exposure |
|---:|---|---|---:|---:|---:|---:|
| 0 | 2015-12-21 | 2016-03-22 | 0.0031 | -0.0062 | -0.0093 | 0.78 |
| 1 | 2016-03-23 | 2016-06-21 | 0.0392 | 0.0392 | 0.0000 | 1.00 |
| 2 | 2016-06-22 | 2016-09-20 | 0.1521 | 0.1437 | -0.0084 | 0.97 |
| 3 | 2016-09-21 | 2016-12-19 | 0.0887 | 0.0722 | -0.0165 | 0.90 |
| 4 | 2016-12-20 | 2017-03-22 | 0.1078 | 0.1078 | 0.0000 | 1.00 |
| 5 | 2017-03-23 | 2017-06-21 | 0.1985 | 0.1849 | -0.0136 | 0.95 |
| 6 | 2017-06-22 | 2017-09-20 | 0.0419 | 0.0284 | -0.0136 | 0.90 |
| 7 | 2017-09-21 | 2017-12-19 | 0.0948 | 0.0894 | -0.0053 | 0.93 |
| 8 | 2017-12-20 | 2018-03-22 | 0.0308 | 0.0233 | -0.0076 | 0.84 |
| 9 | 2018-03-23 | 2018-06-21 | 0.1476 | 0.1193 | -0.0283 | 0.78 |
| 10 | 2018-06-22 | 2018-09-20 | 0.0328 | 0.0080 | -0.0248 | 0.83 |
| 11 | 2018-09-21 | 2018-12-20 | -0.2414 | -0.1796 | 0.0618 | 0.76 |
| 12 | 2018-12-21 | 2019-03-25 | 0.2014 | 0.1529 | -0.0485 | 0.79 |
| 13 | 2019-03-26 | 2019-06-24 | -0.0028 | -0.0130 | -0.0101 | 0.90 |
| 14 | 2019-06-25 | 2019-09-23 | 0.0517 | 0.0217 | -0.0300 | 0.85 |
| 15 | 2019-09-24 | 2019-12-20 | 0.2398 | 0.2398 | 0.0000 | 1.00 |
| 16 | 2019-12-23 | 2020-03-24 | 0.0135 | 0.0627 | 0.0492 | 0.87 |
| 17 | 2020-03-25 | 2020-06-23 | 0.4138 | 0.2996 | -0.1142 | 0.75 |
| 18 | 2020-06-24 | 2020-09-22 | 0.2176 | 0.1666 | -0.0509 | 0.76 |
| 19 | 2020-09-23 | 2020-12-21 | 0.1985 | 0.1429 | -0.0556 | 0.82 |
| 20 | 2020-12-22 | 2021-03-24 | 0.0270 | 0.0230 | -0.0039 | 0.94 |
| 21 | 2021-03-25 | 2021-06-23 | 0.1878 | 0.1587 | -0.0291 | 0.96 |
| 22 | 2021-06-24 | 2021-09-22 | 0.0941 | 0.0941 | 0.0000 | 1.00 |
| 23 | 2021-09-23 | 2021-12-21 | 0.1370 | 0.1338 | -0.0032 | 0.98 |
| 24 | 2021-12-22 | 2022-03-23 | -0.0557 | -0.0537 | 0.0019 | 0.75 |
| 25 | 2022-03-24 | 2022-06-23 | -0.2358 | -0.1702 | 0.0656 | 0.71 |
| 26 | 2022-06-24 | 2022-09-22 | -0.0707 | -0.0488 | 0.0219 | 0.76 |
| 27 | 2022-09-23 | 2022-12-21 | -0.1511 | -0.1223 | 0.0287 | 0.76 |
| 28 | 2022-12-22 | 2023-03-24 | 0.3378 | 0.3371 | -0.0007 | 0.91 |
| 29 | 2023-03-27 | 2023-06-26 | 0.2815 | 0.2815 | 0.0000 | 1.00 |
| 30 | 2023-06-27 | 2023-09-25 | 0.0004 | 0.0004 | 0.0000 | 1.00 |
| 31 | 2023-09-26 | 2023-12-22 | 0.1495 | 0.1495 | 0.0000 | 1.00 |
| 32 | 2023-12-26 | 2024-03-26 | 0.1318 | 0.1318 | 0.0000 | 1.00 |
| 33 | 2024-03-27 | 2024-06-26 | 0.1660 | 0.1660 | 0.0000 | 1.00 |
| 34 | 2024-06-27 | 2024-09-25 | 0.0486 | 0.0360 | -0.0126 | 0.86 |
| 35 | 2024-09-26 | 2024-12-24 | 0.1980 | 0.1988 | 0.0008 | 0.98 |
| 36 | 2024-12-26 | 2025-03-28 | -0.2017 | -0.1907 | 0.0110 | 0.88 |
| 37 | 2025-03-31 | 2025-06-30 | 0.2045 | 0.1543 | -0.0503 | 0.80 |
| 38 | 2025-07-01 | 2025-09-29 | 0.1793 | 0.1793 | 0.0000 | 1.00 |

## Verdict

Pre-stated bar: Sharpe proxy gain >= +0.05 AND worst fold better than `ew` (-0.2414) AND mean net/fold >= 0.0867 (ew - 20 bps). PRIMARY = `voltarget_f70`.

- **Primary `voltarget_f70`**: net 0.0811 vs ew 0.0887 (Δ -0.0076, t=-1.50, win 20.5%); Sharpe proxy 1.35 vs 1.22 (Δ 0.13); worst fold -0.1907 vs -0.2414; MDD 0.4104 vs 0.4976 -> **fails the pre-stated bar** (Sharpe yes, tail yes, mean no).
- Variants passing the full bar: none. With 8 correlated variants tested, a single marginal pass would not be strong evidence.
- Best by net mean: `dd_f70` (0.0829); best by Sharpe proxy: `combo_f50` (1.40); best worst fold: `regime_f50` (-0.1728). ew: mean 0.0887 / Sharpe 1.22 / worst -0.2414.
- Tail vs mean: 8/8 variants improve the worst fold and 0/8 keep the mean within 20 bps. The sets do not overlap: every tail improvement is paid with mean, i.e. this sample rewards staying invested.
- Timing vs scaling: 8/8 overlays have gross/exposure > 1 (return per unit of exposure better than ew). A value at or below 1 means the de-risking did not avoid bad periods - it just held less of a bull market.
- Honest read: with 39 folds and a strong bull sample, a lower mean is the default outcome of any exposure cut; only the pre-stated bar (Sharpe gain + better tail + mean within 20 bps) separates a useful overlay from plain de-risking. The Sharpe gain (+0.08 .. +0.18) and the tail improvement are consistent across all variants, but the mean loss (-0.0058 .. -0.0147/fold) is 2.9x to 7.3x the 20 bps tolerance. It is not individually significant (|t| = 1.2..1.8 < 2), but the bar is a point-estimate bar and no variant comes close to it on the mean.

## Execution notes

- AAPL: 4439 usable rows.
- AMZN: 4438 usable rows.
- GOOGL: 4439 usable rows.
- META: 3084 usable rows.
- MSFT: 4439 usable rows.
- NVDA: 4439 usable rows.
- TSLA: 3561 usable rows.
- Train-window calibration (mean over 39 folds): target vol 0.0149 (daily), regime threshold 0.0206, drawdown threshold 0.2181, folds starting in drawdown 6/39.
- Runtime (no model fit, pure price overlays): 0.3s. cost/side=0.0015, max_folds=None, weekly rebalance every 5 days.

## How to reproduce

```bash
uv run python docs/research/regime_overlay_ab.py
```
