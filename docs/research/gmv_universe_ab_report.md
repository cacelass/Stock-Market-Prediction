# Covariance-CV GMV vs equal weight on the multi-ticker universe (yearly walk-forward)

> **Real data**, one yearly walk-forward per calendar year on `prices_universe.csv` (52 series, 4268 trading days, 2010-01-04 .. 2026-12-21). Weights come from the trailing 2 years only; every variant trades the same folds with the same costs. Experiment only: no production code was changed.

## Question

`inversion/risk/covariance_cv.py` implements a CV-selected shrinkage covariance and a long-only GMV fallback, with unit tests, but it was never run as a real portfolio against a benchmark. The prior 7-name allocation experiments could not give covariance estimation room: with 7 assets the cross-section is too narrow for diversification or shrinkage to matter. With ~45-50 names, does the GMV portfolio built from the CV covariance beat plain equal weight out of sample -- and does the CV shrinkage beat a plain sample covariance?

## Design

- Folds: one per calendar year 2012..2026 (15 folds). Partial fold(s) 2026 (data ends 2026-12-21); they are kept and flagged.
- Universe per fold: every series with a complete trailing window of daily returns (2 calendar years, no NaN, no imputation). Late IPOs enter once they have the full window, so the universe grows over time; the holding year is asserted complete for the selected series (NaNs in this file are leading-only).
- Weights are estimated at the start of the year on the trailing window and held for the year. Inside the year weights stay at target (daily rebalanced to target) and the only cost is at the yearly rebalance: 15 bps per side x |w_new - w_old|_1 (the first fold starts from cash, turnover 1). Net daily return on the rebalance day is reduced by the cost.
- Sharpe = mean/std of daily net returns x sqrt(252), risk-free rate 0; vol and max drawdown are annualized / computed on the fold's daily net equity curve. No shorting, always fully invested.
- **Pre-stated bar**: a variant is materially better than `ew` iff its paired mean Sharpe delta across folds is >= +0.10 AND the paired t is >= 2.

## Variant definitions

| variant | rule |
|---|---|
| `ew` | equal weight 1/n, rebalanced yearly -- the reference |
| `gmv_cv` | global minimum variance, long-only, with the CV-selected shrinkage covariance (`cross_validated_covariance`, 21 candidates 0..1 in steps of 0.05, 5 expanding folds) |
| `gmv_sample` | global minimum variance, long-only, with the plain sample covariance (`shrinkage_covariance(..., 0.0)`) -- the ablation that isolates the CV shrinkage |
| `rp_invvol` | inverse-volatility weights (1/sigma normalized) -- risk-parity baseline |

## Universe and CV intensity per fold

`eff. names` = 1 / sum(w^2), the effective number of names in the portfolio; `delta_cv` is the shrinkage intensity selected by the CV inside that fold's trailing window.

| year | assets | days | test span | delta_cv | gmv_cv eff. names | gmv_sample eff. names | rp_invvol eff. names |
|---:|---:|---:|---|---:|---:|---:|---:|
| 2012 | 45 | 250 | 2012-01-03 .. 2012-12-31 | 0.45 | 10.2 | 10.4 | 41.6 |
| 2013 | 46 | 252 | 2013-01-02 .. 2013-12-31 | 0.50 | 11.4 | 12.3 | 42.2 |
| 2014 | 46 | 252 | 2014-01-02 .. 2014-12-31 | 0.55 | 17.8 | 14.0 | 42.7 |
| 2015 | 47 | 252 | 2015-01-02 .. 2015-12-31 | 0.30 | 15.7 | 15.3 | 44.3 |
| 2016 | 47 | 252 | 2016-01-04 .. 2016-12-30 | 0.40 | 15.2 | 13.9 | 45.2 |
| 2017 | 48 | 251 | 2017-01-03 .. 2017-12-29 | 0.40 | 16.1 | 16.2 | 45.8 |
| 2018 | 48 | 251 | 2018-01-02 .. 2018-12-31 | 0.70 | 22.8 | 19.0 | 45.4 |
| 2019 | 49 | 252 | 2019-01-02 .. 2019-12-31 | 0.30 | 14.3 | 14.9 | 46.9 |
| 2020 | 49 | 253 | 2020-01-02 .. 2020-12-31 | 0.50 | 16.2 | 14.6 | 46.8 |
| 2021 | 49 | 252 | 2021-01-04 .. 2021-12-31 | 0.80 | 24.5 | 17.2 | 47.4 |
| 2022 | 49 | 251 | 2022-01-03 .. 2022-12-30 | 0.75 | 22.9 | 16.4 | 47.4 |
| 2023 | 50 | 250 | 2023-01-03 .. 2023-12-29 | 0.55 | 18.4 | 16.5 | 47.2 |
| 2024 | 50 | 252 | 2024-01-02 .. 2024-12-31 | 0.65 | 19.7 | 17.5 | 47.1 |
| 2025 | 50 | 250 | 2025-01-02 .. 2025-12-31 | 0.60 | 24.7 | 21.9 | 46.5 |
| 2026 | 50 | 244 | 2026-01-02 .. 2026-12-21 (partial) | 0.60 | 24.3 | 16.9 | 46.2 |

## Headline (pooled over folds)

Pooled = all folds' daily net returns concatenated in time (one equity curve). Mean fold = arithmetic mean of the per-fold metrics. Turnover and cost are per year.

| variant | mean net/yr | compounded | CAGR | Sharpe (pooled) | mean fold Sharpe | vol (pooled) | mean fold vol | maxDD (pooled) | worst fold maxDD | turnover/yr | cost/yr | realized/pred vol |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `ew` | 19.6% | 1241.2% | 19.0% | 1.10 | 1.44 | 17.2% | 15.9% | -34.1% | -34.1% | 0.08 | 0.01% | 0.99 |
| `gmv_cv` | 13.8% | 558.3% | 13.4% | 0.94 | 1.34 | 14.6% | 13.0% | -34.9% | -34.9% | 0.53 | 0.08% | 1.53 |
| `gmv_sample` | 15.4% | 705.5% | 15.0% | 0.99 | 1.40 | 15.3% | 13.6% | -36.3% | -36.3% | 0.70 | 0.11% | 1.10 |
| `rp_invvol` | 17.4% | 926.2% | 16.9% | 1.03 | 1.41 | 16.4% | 15.0% | -34.3% | -34.3% | 0.15 | 0.02% | 1.00 |

## Per-fold results

Net return per fold (cost included):

| year | assets | `ew` | `gmv_cv` | `gmv_sample` | `rp_invvol` |
|---:|---:|---:|---:|---:|---:|
| 2012 | 45 | 20.0% | 12.4% | 13.0% | 18.7% |
| 2013 | 46 | 38.8% | 30.8% | 32.7% | 36.6% |
| 2014 | 46 | 15.3% | 13.7% | 13.2% | 15.5% |
| 2015 | 47 | 5.2% | 4.4% | 2.9% | 3.9% |
| 2016 | 47 | 19.2% | 17.7% | 19.2% | 17.2% |
| 2017 | 48 | 29.8% | 26.3% | 28.1% | 28.7% |
| 2018 | 48 | 2.2% | 0.6% | 0.3% | 0.9% |
| 2019 | 49 | 34.5% | 32.4% | 33.9% | 32.3% |
| 2020 | 49 | 19.3% | 10.2% | 12.8% | 15.6% |
| 2021 | 49 | 31.8% | 22.9% | 25.3% | 29.7% |
| 2022 | 49 | -11.0% | -2.3% | -1.3% | -10.0% |
| 2023 | 50 | 24.8% | 4.1% | 8.4% | 19.2% |
| 2024 | 50 | 22.0% | 9.2% | 13.0% | 18.6% |
| 2025 | 50 | 21.6% | 11.5% | 14.4% | 17.6% |
| 2026* | 50 | 20.4% | 13.6% | 15.2% | 16.8% |

Annualized vol per fold:

| year | assets | `ew` | `gmv_cv` | `gmv_sample` | `rp_invvol` |
|---:|---:|---:|---:|---:|---:|
| 2012 | 45 | 13.7% | 9.6% | 10.3% | 12.5% |
| 2013 | 46 | 11.6% | 10.7% | 10.6% | 11.1% |
| 2014 | 46 | 11.8% | 9.9% | 9.9% | 11.3% |
| 2015 | 47 | 16.0% | 14.7% | 15.0% | 15.7% |
| 2016 | 47 | 14.5% | 10.5% | 11.0% | 13.8% |
| 2017 | 48 | 7.7% | 6.1% | 6.9% | 7.0% |
| 2018 | 48 | 18.0% | 15.1% | 15.4% | 17.2% |
| 2019 | 49 | 13.5% | 9.5% | 10.0% | 12.5% |
| 2020 | 49 | 37.0% | 35.6% | 37.5% | 36.7% |
| 2021 | 49 | 13.1% | 10.5% | 11.6% | 12.4% |
| 2022 | 49 | 23.5% | 18.5% | 19.3% | 22.5% |
| 2023 | 50 | 13.6% | 10.5% | 11.3% | 12.5% |
| 2024 | 50 | 11.8% | 9.1% | 9.2% | 10.7% |
| 2025 | 50 | 18.2% | 13.7% | 14.2% | 16.5% |
| 2026* | 50 | 14.6% | 11.3% | 11.4% | 12.4% |

Sharpe per fold:

| year | assets | `ew` | `gmv_cv` | `gmv_sample` | `rp_invvol` |
|---:|---:|---:|---:|---:|---:|
| 2012 | 45 | 1.41 | 1.28 | 1.25 | 1.45 |
| 2013 | 46 | 2.88 | 2.57 | 2.71 | 2.88 |
| 2014 | 46 | 1.27 | 1.35 | 1.30 | 1.33 |
| 2015 | 47 | 0.40 | 0.36 | 0.26 | 0.32 |
| 2016 | 47 | 1.28 | 1.61 | 1.65 | 1.22 |
| 2017 | 48 | 3.45 | 3.86 | 3.64 | 3.64 |
| 2018 | 48 | 0.21 | 0.12 | 0.09 | 0.14 |
| 2019 | 49 | 2.27 | 3.00 | 2.97 | 2.30 |
| 2020 | 49 | 0.66 | 0.45 | 0.51 | 0.58 |
| 2021 | 49 | 2.18 | 2.02 | 2.00 | 2.17 |
| 2022 | 49 | -0.38 | -0.04 | 0.03 | -0.36 |
| 2023 | 50 | 1.71 | 0.44 | 0.78 | 1.48 |
| 2024 | 50 | 1.74 | 1.01 | 1.37 | 1.66 |
| 2025 | 50 | 1.17 | 0.87 | 1.02 | 1.08 |
| 2026* | 50 | 1.39 | 1.22 | 1.34 | 1.35 |

Max drawdown per fold:

| year | assets | `ew` | `gmv_cv` | `gmv_sample` | `rp_invvol` |
|---:|---:|---:|---:|---:|---:|
| 2012 | 45 | -11.3% | -8.3% | -7.9% | -9.4% |
| 2013 | 46 | -4.8% | -5.2% | -5.0% | -4.8% |
| 2014 | 46 | -8.5% | -6.2% | -6.1% | -7.8% |
| 2015 | 47 | -12.4% | -10.4% | -10.6% | -12.0% |
| 2016 | 47 | -12.5% | -6.3% | -6.0% | -11.1% |
| 2017 | 48 | -2.3% | -1.6% | -2.1% | -2.1% |
| 2018 | 48 | -17.0% | -14.1% | -14.4% | -16.0% |
| 2019 | 49 | -7.3% | -3.7% | -4.1% | -6.8% |
| 2020 | 49 | -34.1% | -34.9% | -36.3% | -34.3% |
| 2021 | 49 | -4.8% | -5.1% | -5.8% | -4.8% |
| 2022 | 49 | -23.3% | -16.8% | -17.6% | -22.5% |
| 2023 | 50 | -9.7% | -9.2% | -10.8% | -9.2% |
| 2024 | 50 | -7.1% | -7.7% | -5.9% | -6.5% |
| 2025 | 50 | -16.9% | -10.5% | -11.0% | -14.7% |
| 2026* | 50 | -8.8% | -6.8% | -8.6% | -8.3% |

Turnover per fold (sum |dw| at the yearly rebalance, weight units):

| year | assets | `ew` | `gmv_cv` | `gmv_sample` | `rp_invvol` |
|---:|---:|---:|---:|---:|---:|
| 2012 | 45 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2013 | 46 | 0.04 | 0.27 | 0.52 | 0.07 |
| 2014 | 46 | 0.00 | 0.68 | 0.77 | 0.11 |
| 2015 | 47 | 0.04 | 0.52 | 0.60 | 0.10 |
| 2016 | 47 | 0.00 | 0.63 | 0.73 | 0.09 |
| 2017 | 48 | 0.04 | 0.41 | 0.44 | 0.09 |
| 2018 | 48 | 0.00 | 0.50 | 0.58 | 0.07 |
| 2019 | 49 | 0.04 | 0.81 | 1.00 | 0.14 |
| 2020 | 49 | 0.00 | 0.30 | 0.48 | 0.05 |
| 2021 | 49 | 0.00 | 0.91 | 1.11 | 0.15 |
| 2022 | 49 | 0.00 | 0.13 | 0.31 | 0.03 |
| 2023 | 50 | 0.04 | 0.59 | 0.91 | 0.12 |
| 2024 | 50 | 0.00 | 0.26 | 0.53 | 0.05 |
| 2025 | 50 | 0.00 | 0.53 | 0.74 | 0.11 |
| 2026* | 50 | 0.00 | 0.44 | 0.79 | 0.08 |

* partial fold (data ends before year end).

## Paired deltas vs `ew` (across folds)

Mean of the per-fold difference (variant - `ew`), paired t = mean / (std / sqrt(n)), win% = share of folds with a positive difference. A negative vol or maxDD delta is an improvement.
The Sharpe t excluding the partial fold(s) is shown separately as a robustness check.

| variant | Δnet (t, win%) | ΔSharpe (t, win%) | ΔSharpe t excl. partial | Δvol (t) | ΔmaxDD (t) | Δturnover (t) |
|---|---|---|---|---:|---:|---:|
| `gmv_cv` | -5.8% (t=-3.3, 7%) | -0.10 (t=-0.8, 33%) | -0.7 | -2.9% (t=-8.8) | +2.3% (t=3.5) | +0.45 (t=7.2) |
| `gmv_sample` | -4.2% (t=-2.9, 7%) | -0.05 (t=-0.5, 33%) | -0.5 | -2.3% (t=-6.6) | +1.9% (t=2.7) | +0.62 (t=8.7) |
| `rp_invvol` | -2.2% (t=-5.0, 13%) | -0.03 (t=-1.2, 33%) | -1.1 | -0.9% (t=-7.0) | +0.7% (t=4.0) | +0.07 (t=7.1) |

## Realized vs predicted risk

Predicted vol = sqrt(w' Sigma w x 252) with the covariance the rule used to build `w` (the CV-selected one for `gmv_cv`, the sample covariance for the others); realized vol = annualized std of the fold's daily net returns. Ratio > 1 means the covariance underestimated risk.

| variant | mean predicted vol | mean realized vol | mean ratio | fold corr(pred, realized) | ratio range |
|---|---:|---:|---:|---:|---|
| `ew` | 17.3% | 15.9% | 0.99 | 0.03 | 0.47 .. 2.34 |
| `gmv_cv` | 9.0% | 13.0% | 1.53 | -0.08 | 0.63 .. 4.14 |
| `gmv_sample` | 13.6% | 13.6% | 1.10 | 0.03 | 0.47 .. 3.11 |
| `rp_invvol` | 16.2% | 15.0% | 1.00 | 0.04 | 0.46 .. 2.47 |

## Verdict

Pre-stated bar: paired mean Sharpe delta >= +0.10 AND paired t >= 2 vs `ew`.

- `gmv_cv` vs `ew`: ΔSharpe -0.10 (t=-0.8, win 33%), Δnet -5.8%/yr (t=-3.3), Δvol -2.9% (t=-8.8), ΔmaxDD +2.3% (t=3.5) -> does not pass the pre-stated bar.
- `gmv_sample` vs `ew`: ΔSharpe -0.05 (t=-0.5, win 33%), Δnet -4.2%/yr (t=-2.9), Δvol -2.3% (t=-6.6), ΔmaxDD +1.9% (t=2.7) -> does not pass the pre-stated bar.
- `rp_invvol` vs `ew`: ΔSharpe -0.03 (t=-1.2, win 33%), Δnet -2.2%/yr (t=-5.0), Δvol -0.9% (t=-7.0), ΔmaxDD +0.7% (t=4.0) -> does not pass the pre-stated bar.

- Best pooled Sharpe: `ew` itself (1.10) -- no variant beats the reference; the best mean net/yr is also `ew` (19.6%). Variants passing the full bar: none.
- Does the CV shrinkage help over the plain sample covariance? `gmv_cv` - `gmv_sample` on fold Sharpe: -0.05 (t=-1.4, win 47%). Mean selected delta: 0.54 (range 0.30 .. 0.80).
- Risk forecast: mean realized/predicted vol is 0.99 for `ew` and 1.53 for `gmv_cv`, 1.10 for `gmv_sample`, 1.00 for `rp_invvol` (> 1 = the covariance underestimated risk). `gmv_cv` is the worst calibrated: its CV covariance predicts 9.0% annual vol against 13.0% realized, i.e. the in-window OOS score the CV optimizes is too optimistic about the next year.

- Honest read: the min-variance family did deliver lower risk -- mean vol falls by 0.9% to 2.9% across the three variants (paired t -8.8 to -7.0) -- but it did not turn that into a better Sharpe: `gmv_cv` -0.10 (t=-0.8), `gmv_sample` -0.05 (t=-0.5), `rp_invvol` -0.03 (t=-1.2) against `ew` (1.10 pooled). In this 2012-2026 sample the highest-vol names were also the highest-return ones, so cutting them lowered vol by much less than it lowered return (2.2% to 5.8%/yr), and the pooled max drawdown ended deeper for the GMV portfolios (ΔmaxDD +2.3% for `gmv_cv`, t=3.5). The classic min-variance trade-off -- better Sharpe and drawdown for lower return -- did not even show up on the risk-adjusted side here; both axes are reported because the opposite outcome is common in other samples, and the pre-stated bar is on Sharpe, not return.
- Caveats: 15 yearly folds give a noisy Sharpe per fold (one year of daily data), so the paired t is the binding constraint; the universe is survivorship-flavoured US large caps (today's constituents projected back), which flatters every long-only rule; and 2026 is a partial year.

## Execution notes

- Prices: `/home/cancelas/Proyectos/Stock-Market-Prediction/data/raw/prices_universe.csv` -- 52 series, 4268 days, 2010-01-04 .. 2026-12-21.
- Folds: 15 (2012..2026), train 2 calendar years, CV folds inside `cross_validated_covariance`: 5.
- Assets per fold: 45..50; holding days per fold: 244..253.
- Cost per side: 0.0015. Variants: ew, gmv_cv, gmv_sample, rp_invvol.
- Runtime: 1.1s.

## How to reproduce

```bash
uv run python docs/research/gmv_universe_ab.py
```
