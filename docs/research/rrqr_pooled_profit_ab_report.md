# RRQR pooled A/B: AUC lift vs NET profitability (experiment only)

> **Experiment only.** Same paired panel, fold date splits and pooled RF as `panel_features_ab.py` (RRQR arm: +0.0096 pooled AUC), plus the canonical prob-band decision layer. Nothing here is wired into production; the only production-touching import is read-only.

## Headline

| metric | baseline | +RRQR | paired Δ (RRQR − baseline) | t-stat |
|---|---|---|---|---|
| pooled AUC (mean/fold) | 0.5593 | 0.5689 | +0.0096±0.0192 | +1.9914 |
| portfolio net (mean/fold, 0.60/0.40 band, 15 bps/side) | -0.31% | -1.08% | -0.77%±2.09% | -1.4798 |
| portfolio net worst fold | -7.51% | -8.90% | -6.55% | |
| position changes (all ticker-folds) | 133 | 162 | +29 | |
| mean long exposure | 12.01% | 11.35% | -0.66% | |

- **AUC**: reproduced adopt-candidate — pooled ΔAUC +0.0096±0.0192 over 16 paired folds (t=+1.9914), worst fold -0.0173, tickers not worse 5/7.
- **Net profitability**: no net lift (AUC lift only) — portfolio Δnet -0.77%±2.09% per fold over 16 paired folds (t=-1.4798), worst fold -6.55%, tickers with positive Δnet mean 4/7.
- **Plainly**: the RRQR AUC bump does **not** translate into a significant net-return bump under the canonical long/cash band and 15 bps/side. Better ranking of test rows did not produce more money after the band rule and costs.
- Per-fold correlation between ΔAUC and portfolio Δnet: r = +0.1150.

## Methodology

- Panel: identical to `panel_features_ab.py` (loader imported read-only): `data/interim/features_<TICKER>_ml_ready.csv`, 7 tickers (AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA), timestamp-aligned on the intersection of dates, complete dates only, common-valid rows (contract features + target + wide returns + embedding warmup, the prior experiment's exact filter). Contract cols (36): return, volatility, volatility_21, rsi, momentum_10, momentum_21, momentum_63, ma_50, ma_200, hl_range, oc_range, log_volume, vwap_ratio, lag_1, lag_5, lag_20, day_of_week, month, week_of_year, quarter, bb_upper, bb_lower, bb_position, bb_width, atr_14, atr_ratio, obv, obv_change, volume_ratio, rsi_change, rsi_ma, vol_5, vol_63, vol_ratio, rolling_max, drawdown.
- Folds: identical date splits to the prior experiment (same `build_fold_specs`): rolling by date, train=500 trading days, embargo=5 excluded dates (= target horizon 5), test=63 days, step=167 days auto-spread, max 16 folds -> 16 paired folds. Test windows do not overlap (step 167 > test 63), so fold deltas are independent-ish and a paired t-stat is meaningful as a descriptive summary.
- Arms (paired, same folds): **baseline** = 36 contract cols; **+RRQR** = contract + `rrqr_factor_0`, `rrqr_common`, `rrqr_residual` (own-ticker common/residual from the transform). `RRQRFactors` (module defaults, lags=(0,1,2), rtol=0.05) is fit on the fold's **train** wide-returns slice only, then frozen and transformed on train+test dates.
- Model per fold/arm: `RandomForestClassifier(n_estimators=100, class_weight='balanced', random_state=42, n_jobs=-1)`, same as the prior experiment. No scaler (trees are scale-invariant).
- Decision layer, per ticker on the pooled model's per-row probabilities: hysteresis long/cash band (enter p ≥ 0.60, exit p ≤ 0.40, else hold), state starts flat at each fold's first test day. The position decided at close t earns the t→t+1 close-to-close return (shifted one day, no same-day look-ahead). Cost = 15 bps per side on every position change (0.1% commission + 0.05% slippage, repo convention). Net = gross − cost, no shorting.
- t-stat: paired across folds, `mean / (std(ddof=1) / sqrt(n))`. It is a descriptive signal with 16 folds, not a multiple-testing-corrected claim.

## Data inventory per ticker

| ticker | raw rows | aligned rows | common-valid rows | common span |
|---|---|---|---|---|
| AAPL | 4638 | 3283 | 3084 | 2013-12-18 → 2026-03-25 |
| AMZN | 4638 | 3283 | 3084 | 2013-12-18 → 2026-03-25 |
| GOOGL | 4638 | 3283 | 3084 | 2013-12-18 → 2026-03-25 |
| META | 3283 | 3283 | 3084 | 2013-12-18 → 2026-03-25 |
| MSFT | 4638 | 3283 | 3084 | 2013-12-18 → 2026-03-25 |
| NVDA | 4638 | 3283 | 3084 | 2013-12-18 → 2026-03-25 |
| TSLA | 3760 | 3283 | 3084 | 2013-12-18 → 2026-03-25 |

## AUC (reproduction check) per ticker

| ticker | paired folds | ΔAUC mean±std | t-stat | worst fold |
|---|---|---|---|---|
| AAPL | 16 | -0.0076±0.0508 | -0.5999 | -0.0969 |
| AMZN | 16 | +0.0142±0.0731 | +0.7748 | -0.0848 |
| GOOGL | 16 | +0.0229±0.0550 | +1.6683 | -0.1036 |
| META | 16 | +0.0093±0.0751 | +0.4981 | -0.0845 |
| MSFT | 16 | -0.0078±0.0879 | -0.3552 | -0.2203 |
| NVDA | 16 | +0.0508±0.0701 | +2.9000 | -0.0370 |
| TSLA | 16 | +0.0096±0.0367 | +1.0437 | -0.0439 |
| **POOLED folds** | 16 | +0.0096±0.0192 | +1.9914 | -0.0173 |

## Net profitability per ticker (0.60/0.40 band, 15 bps/side, shift 1 day)

| ticker | base net mean/fold | +RRQR net mean/fold | Δnet mean±std | t-stat | worst Δfold | base trades/fold | +RRQR trades/fold | exposure base→RRQR | B&H mean/fold |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | -0.70%±2.17% | +1.18%±3.91% | +1.88%±4.73% | +1.5926 | -5.54% | 0.8 | 1.6 | 6.45%→6.45% | -1.04% |
| AMZN | -0.84%±9.66% | -0.72%±8.23% | +0.11%±7.81% | +0.0588 | -20.51% | 1.6 | 1.8 | 11.90%→9.48% | +3.15% |
| GOOGL | -2.00%±6.11% | -1.47%±6.29% | +0.52%±2.83% | +0.7397 | -4.87% | 1.3 | 1.4 | 9.78%→10.18% | -0.62% |
| META | -1.29%±8.19% | -2.16%±8.40% | -0.88%±3.65% | -0.9609 | -8.68% | 0.8 | 1.1 | 9.58%→11.29% | +2.75% |
| MSFT | +0.81%±4.18% | +1.21%±2.53% | +0.41%±2.58% | +0.6288 | -4.68% | 1.1 | 1.0 | 5.65%→5.04% | +2.61% |
| NVDA | +2.78%±10.92% | -0.48%±10.35% | -3.26%±5.01% | -2.6055 | -17.29% | 1.2 | 1.8 | 20.06%→19.66% | +19.60% |
| TSLA | -0.90%±10.16% | -5.11%±11.13% | -4.21%±7.72% | -2.1809 | -21.21% | 1.5 | 1.5 | 20.67%→17.34% | +1.04% |
| **PORTFOLIO (equal-weight, folds)** | -0.31%±3.61% | -1.08%±3.80% | -0.77%±2.09% | -1.4798 | -6.55% | 1.2 | 1.4 | 12.01%→11.35% | |

## Fold-level appendix

| fold | test span | base AUC | +RRQR AUC | ΔAUC | base net | +RRQR net | Δnet |
|---|---|---|---|---|---|---|---|
| 0 | 2015-12-21 → 2016-03-22 | 0.5763 | 0.6037 | +0.0274 | +5.59% | -0.96% | -6.55% |
| 1 | 2016-08-19 → 2016-11-16 | 0.6274 | 0.6296 | +0.0022 | +5.40% | +4.62% | -0.78% |
| 2 | 2017-04-20 → 2017-07-19 | 0.5927 | 0.6071 | +0.0145 | +0.89% | +0.00% | -0.89% |
| 3 | 2017-12-15 → 2018-03-19 | 0.5453 | 0.5824 | +0.0372 | +0.27% | +1.22% | +0.95% |
| 4 | 2018-08-16 → 2018-11-13 | 0.5335 | 0.5522 | +0.0187 | +0.21% | +3.93% | +3.73% |
| 5 | 2019-04-17 → 2019-07-17 | 0.4991 | 0.5021 | +0.0030 | -6.01% | -7.59% | -1.59% |
| 6 | 2019-12-13 → 2020-03-16 | 0.4498 | 0.4326 | -0.0173 | -3.43% | -5.61% | -2.19% |
| 7 | 2020-08-13 → 2020-11-10 | 0.4949 | 0.5281 | +0.0332 | +1.32% | +1.33% | +0.01% |
| 8 | 2021-04-14 → 2021-07-13 | 0.5106 | 0.5030 | -0.0076 | -1.05% | -1.79% | -0.75% |
| 9 | 2021-12-09 → 2022-03-10 | 0.6033 | 0.6003 | -0.0030 | -0.66% | -1.81% | -1.15% |
| 10 | 2022-08-10 → 2022-11-07 | 0.6269 | 0.6529 | +0.0261 | -7.51% | -8.90% | -1.39% |
| 11 | 2023-04-11 → 2023-07-11 | 0.5619 | 0.6036 | +0.0417 | +0.00% | +0.00% | +0.00% |
| 12 | 2023-12-07 → 2024-03-08 | 0.5523 | 0.5359 | -0.0163 | -3.43% | -3.97% | -0.53% |
| 13 | 2024-08-08 → 2024-11-05 | 0.6025 | 0.6035 | +0.0010 | +0.18% | +0.50% | +0.32% |
| 14 | 2025-04-09 → 2025-07-10 | 0.5758 | 0.5649 | -0.0109 | +3.98% | +1.86% | -2.12% |
| 15 | 2025-12-08 → 2026-03-10 | 0.5970 | 0.6000 | +0.0030 | -0.65% | -0.12% | +0.53% |

## RRQR per-fold fit info (train-only fits)

| fold | train span | test span | rank_ |
|---|---|---|---|
| 0 | 2013-12-18 → 2015-12-11 | 2015-12-21 → 2016-03-22 | 1 |
| 1 | 2014-08-19 → 2016-08-11 | 2016-08-19 → 2016-11-16 | 1 |
| 2 | 2015-04-20 → 2017-04-11 | 2017-04-20 → 2017-07-19 | 1 |
| 3 | 2015-12-15 → 2017-12-07 | 2017-12-15 → 2018-03-19 | 1 |
| 4 | 2016-08-15 → 2018-08-08 | 2018-08-16 → 2018-11-13 | 1 |
| 5 | 2017-04-13 → 2019-04-09 | 2019-04-17 → 2019-07-17 | 1 |
| 6 | 2017-12-11 → 2019-12-05 | 2019-12-13 → 2020-03-16 | 1 |
| 7 | 2018-08-10 → 2020-08-05 | 2020-08-13 → 2020-11-10 | 1 |
| 8 | 2019-04-11 → 2021-04-06 | 2021-04-14 → 2021-07-13 | 1 |
| 9 | 2019-12-09 → 2021-12-01 | 2021-12-09 → 2022-03-10 | 1 |
| 10 | 2020-08-07 → 2022-08-02 | 2022-08-10 → 2022-11-07 | 1 |
| 11 | 2021-04-08 → 2023-03-31 | 2023-04-11 → 2023-07-11 | 1 |
| 12 | 2021-12-03 → 2023-11-29 | 2023-12-07 → 2024-03-08 | 1 |
| 13 | 2022-08-04 → 2024-07-31 | 2024-08-08 → 2024-11-05 | 1 |
| 14 | 2023-04-04 → 2025-04-01 | 2025-04-09 → 2025-07-10 | 1 |
| 15 | 2023-12-01 → 2025-11-28 | 2025-12-08 → 2026-03-10 | 1 |

## Verdict

- **AUC**: reproduced adopt-candidate. The ranking improvement over the same 16 folds is +0.0096 (t=+1.9914), consistent with the prior adopt-candidate read.
- **Net**: no net lift (AUC lift only). Portfolio Δnet -0.77%±2.09%/fold, t=-1.4798; only 4/7 tickers have a positive mean Δnet; position changes 133→162.
- **Honest read**: AUC lift without net lift. RRQR improves the pooled model's ranking (AUC) but the 0.60/0.40 band + 15 bps/side converts that into no significant net return. AUC is not a sufficient adoption criterion for this decision layer.

## Caveats

- The net evaluation reuses the pooled model's probabilities per ticker; the model itself never sees the ticker identity (no dummies), but the decision rule is applied per ticker series.
- Each fold's band state starts flat and the 63-day test window truncates the first/last position (the last day's position earns nothing inside the fold). Fold boundaries therefore cost a little turnover the canonical per-ticker run would not have.
- Costs are the repo convention (15 bps/side); no borrow, no shorting, no slippage model beyond it. Absolute net levels are not production performance.
- AUC and net deltas are noisy over 16 folds and several tickers; the paired t-stat is a summary, not proof. The AUC lift itself was only t≈2 in the prior experiment.

## Execution notes

- Contract = available_feature_cols intersection (36 cols, uniform across tickers).
- Timestamp-aligned dates (intersection across 7 tickers): 3283 (2013-03-07 → 2026-03-25).
- Returns panel: 3283 aligned dates x 7 tickers from interim `return` column; complete-return dates: 3282.
- Rolling embedding on full aligned panel (window=60, n_components=2): 2 cols (market_emb0, market_emb1); NaN rows before common-valid filtering: 60 (warmup window-1=59 plus incomplete-return dates).
- Common-valid panel: 21588 rows = 3084 complete dates x 7 tickers (2013-12-18 → 2026-03-25); dropped vs aligned pooled: 1393 rows (contract warmup / incomplete dates / embedding warmup).
- Fold geometry: 3084 common dates, train=500d embargo=5d test=63d step=167d -> 16 pooled folds (auto-spread, same as panel_features_ab.py).
- Elapsed wall time: 8.4s.

## How to reproduce

```bash
uv run python docs/research/rrqr_pooled_profit_ab.py
```
