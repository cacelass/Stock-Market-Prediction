# Fundamentals A/B (free yfinance feed) — walk-forward experiment

> **Experiment only.** Unblocks the fundamentals condition of the 2606.24575 / 1709.03226 adaptations. Nothing here is wired into production training, and no production file is touched.

## Headline verdict

**INCONCLUSIVE** — the fundamental component is near-constant (fundamental input changes in at most 1.39% of rows (median 2.0 distinct values), final ratios change in a median 1.00% of rows (price denominator), 441/7056 test rows (6.2%) with any fundamental); the A/B deltas are noise, not evidence against fundamentals.

Pre-registered I18 gate: **no-lift** (pooled mean ΔAUC +0.0036 < +0.005; pooled mean Δaccuracy -0.0028 < 0; ticker-mean ΔAUC +0.0036 < +0.005; worst-fold ΔAUC -0.1802 < -0.020).

Pooled paired folds: ΔAUC +0.0036±0.0750, Δaccuracy -0.0028, Δnet/fold +0.0025, Δposition changes/fold +0.0000 (n=112 folds).

## Data fetched

| ticker | raw records | statement quarters (income / balance) | period range | announcement dates | info snapshot fields |
|---|---|---|---|---|---|
| AAPL | 87 | 5 / 5 | 2025-09-30 → 2026-09-30 | 25 (2021-01-27 → 2027-01-28) | 12 |
| AMZN | 87 | 5 / 5 | 2025-06-30 → 2026-09-30 | 25 (2021-02-02 → 2027-02-04) | 12 |
| GOOGL | 87 | 5 / 5 | 2025-09-30 → 2026-09-30 | 25 (2021-02-02 → 2027-02-03) | 12 |
| META | 87 | 5 / 5 | 2025-09-30 → 2026-09-30 | 25 (2021-01-27 → 2027-01-27) | 12 |
| MSFT | 87 | 5 / 5 | 2025-09-30 → 2026-09-30 | 25 (2021-01-26 → 2027-01-27) | 12 |
| NVDA | 87 | 5 / 5 | 2025-07-31 → 2026-07-31 | 25 (2021-02-24 → 2027-02-24) | 12 |
| TSLA | 87 | 5 / 5 | 2025-09-30 → 2026-09-30 | 25 (2021-01-27 → 2027-01-27) | 12 |

Per-field availability (quarters with a non-null value / quarters fetched):

| ticker | Common Stock Equity | Gross Profit | Net Income | Net Income Common Stockholders | Operating Revenue | Ordinary Shares Number | Share Issued | Stockholders Equity | Total Assets | Total Debt |
|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| AMZN | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| GOOGL | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| META | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| MSFT | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| NVDA | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| TSLA | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |

`info` ratios are a TODAY snapshot with no history: saved for completeness, never used as features (that would be lookahead).

## Point-in-time alignment

yfinance stamps statements with the **period end**, not the publication date. For each period end the script takes the **first earnings announcement strictly after it** (actual past date, never a future estimate), and the values become usable from the **next business day** (announcements are typically 16:00 ET, after the close). Quarters without an announcement date fall back to `period_end + 45 calendar days`.

| ticker | alignment used | lag period_end → announcement (days, median) |
|---|---|---|
| AAPL | earnings_date | 30.0000 |
| AMZN | earnings_date | 30.0000 |
| GOOGL | earnings_date | 29.0000 |
| META | earnings_date | 29.0000 |
| MSFT | earnings_date | 29.0000 |
| NVDA | earnings_date | 25.0000 |
| TSLA | earnings_date | 22.0000 |

Alignment label for this run: **actual announcement dates (earnings_date + 1 business day)**.

## Feature definitions

- `fund_earnings_yield` = quarterly net income / shares / close (= EPS_q / price)
- `fund_book_to_price` = book equity / shares / close
- `fund_debt_to_equity` = total debt / book equity
- `fund_revenue_growth_yoy` = revenue quarter / same quarter one year earlier - 1
- `fund_net_margin` = quarterly net income / quarterly revenue
- `fund_available` = 1 once any fundamental is public, else 0

Single-quarter values: with 5–7 quarters the only 4-consecutive-quarter window ends after the interim series does, so TTM would have zero usable rows. Before the first announcement ratios are undefined and filled with 0.0 (neutral sentinel, never a future value) with `fund_available` separating the state. Rows are not dropped on fundamental NaN: dropping them would leave no fold (fundamentals cover only the tail).

## Feature variance (can this feature matter at all?)

The fundamental INPUT only moves when a new quarter is announced; the final ratio also moves daily through the price denominator. Both are reported so a daily-varying ratio is not mistaken for a varying fundamental.

| ticker | feature | fundamental input | valid rows | first valid | last valid | input distinct | input changes | input change share | ratio distinct | ratio change share |
|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | fund_earnings_yield | eps_q | 99/4638 | 2025-10-31 | 2026-03-25 | 2 | 1 | 1.01% | 98 | 98.99% |
| AAPL | fund_book_to_price | book_per_share | 99/4638 | 2025-10-31 | 2026-03-25 | 2 | 1 | 1.01% | 98 | 98.99% |
| AAPL | fund_debt_to_equity | debt_to_equity | 99/4638 | 2025-10-31 | 2026-03-25 | 2 | 1 | 1.01% | 2 | 1.01% |
| AAPL | fund_revenue_growth_yoy | revenue_yoy | 0/4638 | — | — | 0 | 0 | 0.00% | 0 | 0.00% |
| AAPL | fund_net_margin | net_margin | 99/4638 | 2025-10-31 | 2026-03-25 | 2 | 1 | 1.01% | 2 | 1.01% |
| AMZN | fund_earnings_yield | eps_q | 163/4638 | 2025-08-01 | 2026-03-25 | 3 | 2 | 1.23% | 161 | 99.39% |
| AMZN | fund_book_to_price | book_per_share | 163/4638 | 2025-08-01 | 2026-03-25 | 3 | 2 | 1.23% | 161 | 99.39% |
| AMZN | fund_debt_to_equity | debt_to_equity | 163/4638 | 2025-08-01 | 2026-03-25 | 3 | 2 | 1.23% | 3 | 1.23% |
| AMZN | fund_revenue_growth_yoy | revenue_yoy | 0/4638 | — | — | 0 | 0 | 0.00% | 0 | 0.00% |
| AMZN | fund_net_margin | net_margin | 163/4638 | 2025-08-01 | 2026-03-25 | 3 | 2 | 1.23% | 3 | 1.23% |
| GOOGL | fund_earnings_yield | eps_q | 100/4638 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 100 | 99.00% |
| GOOGL | fund_book_to_price | book_per_share | 100/4638 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 100 | 99.00% |
| GOOGL | fund_debt_to_equity | debt_to_equity | 100/4638 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 2 | 1.00% |
| GOOGL | fund_revenue_growth_yoy | revenue_yoy | 0/4638 | — | — | 0 | 0 | 0.00% | 0 | 0.00% |
| GOOGL | fund_net_margin | net_margin | 100/4638 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 2 | 1.00% |
| META | fund_earnings_yield | eps_q | 100/3283 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 100 | 99.00% |
| META | fund_book_to_price | book_per_share | 100/3283 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 100 | 99.00% |
| META | fund_debt_to_equity | debt_to_equity | 100/3283 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 2 | 1.00% |
| META | fund_revenue_growth_yoy | revenue_yoy | 0/3283 | — | — | 0 | 0 | 0.00% | 0 | 0.00% |
| META | fund_net_margin | net_margin | 100/3283 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 2 | 1.00% |
| MSFT | fund_earnings_yield | eps_q | 100/4638 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 99 | 99.00% |
| MSFT | fund_book_to_price | book_per_share | 100/4638 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 99 | 99.00% |
| MSFT | fund_debt_to_equity | debt_to_equity | 100/4638 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 2 | 1.00% |
| MSFT | fund_revenue_growth_yoy | revenue_yoy | 0/4638 | — | — | 0 | 0 | 0.00% | 0 | 0.00% |
| MSFT | fund_net_margin | net_margin | 100/4638 | 2025-10-30 | 2026-03-25 | 2 | 1 | 1.00% | 2 | 1.00% |
| NVDA | fund_earnings_yield | eps_q | 144/4638 | 2025-08-28 | 2026-03-25 | 3 | 2 | 1.39% | 143 | 99.31% |
| NVDA | fund_book_to_price | book_per_share | 144/4638 | 2025-08-28 | 2026-03-25 | 3 | 2 | 1.39% | 143 | 99.31% |
| NVDA | fund_debt_to_equity | debt_to_equity | 144/4638 | 2025-08-28 | 2026-03-25 | 3 | 2 | 1.39% | 3 | 1.39% |
| NVDA | fund_revenue_growth_yoy | revenue_yoy | 0/4638 | — | — | 0 | 0 | 0.00% | 0 | 0.00% |
| NVDA | fund_net_margin | net_margin | 144/4638 | 2025-08-28 | 2026-03-25 | 3 | 2 | 1.39% | 3 | 1.39% |
| TSLA | fund_earnings_yield | eps_q | 105/3760 | 2025-10-23 | 2026-03-25 | 2 | 1 | 0.95% | 105 | 99.05% |
| TSLA | fund_book_to_price | book_per_share | 105/3760 | 2025-10-23 | 2026-03-25 | 2 | 1 | 0.95% | 105 | 99.05% |
| TSLA | fund_debt_to_equity | debt_to_equity | 105/3760 | 2025-10-23 | 2026-03-25 | 2 | 1 | 0.95% | 2 | 0.95% |
| TSLA | fund_revenue_growth_yoy | revenue_yoy | 0/3760 | — | — | 0 | 0 | 0.00% | 0 | 0.00% |
| TSLA | fund_net_margin | net_margin | 105/3760 | 2025-10-23 | 2026-03-25 | 2 | 1 | 0.95% | 2 | 0.95% |

With 5–7 quarterly statements the fundamental input is a step function with at most a handful of values over thousands of rows. A tree cannot learn a stable relation from that, so any fold-level delta is dominated by which rows happen to sit in the covered tail.

## A/B methodology

- Data: `data/interim/features_<TICKER>_ml_ready.csv`; run: train=500, test=63, max_folds=16, embargo=5 (= horizon 5), cost=15 bps/side, RF(n_estimators=100, class_weight='balanced', seed=42). Elapsed wall time: 51.7s.
- Baseline = `available_feature_cols(df)` (36-column contract on frozen interim); treatment = baseline + the 6 fundamental columns above.
- `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import), identical folds for both arms, 16 folds per ticker spread evenly over the history; deltas paired per fold on ticker/period/test span.
- Gate: adopt-candidate iff pooled mean ΔAUC ≥ +0.005 AND pooled mean Δaccuracy ≥ 0 AND ticker-mean-of-means ΔAUC ≥ +0.005 AND ΔAUC > 0 in ≥ 4 tickers AND worst pooled-fold ΔAUC ≥ -0.020. If the features are near-constant the verdict is OVERRIDDEN to `inconclusive` (the gate result would be noise).

## A/B results

| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | base acc | Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean±std |
|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | 0.6047 | 0.5822 | -0.0225±0.0749 | 0.6181 | +0.0169±0.0957 | +0.0024±0.0632 | -1.0625±3.3560 |
| AMZN | 16 | 0.6122 | 0.6053 | -0.0069±0.0909 | 0.6220 | -0.0109±0.0590 | +0.0000±0.0406 | -0.5625±4.8300 |
| GOOGL | 16 | 0.5449 | 0.5681 | +0.0232±0.0642 | 0.6726 | -0.0069±0.0397 | -0.0109±0.0463 | +0.6875±4.3775 |
| META | 16 | 0.5370 | 0.5426 | +0.0055±0.0896 | 0.6042 | -0.0179±0.0409 | -0.0088±0.0498 | +0.4375±2.8976 |
| MSFT | 16 | 0.5763 | 0.5850 | +0.0087±0.0700 | 0.6766 | +0.0089±0.0317 | -0.0037±0.0197 | -0.5000±2.5033 |
| NVDA | 16 | 0.5618 | 0.5796 | +0.0179±0.0794 | 0.4990 | -0.0079±0.0553 | +0.0235±0.1005 | +0.3125±3.6646 |
| TSLA | 16 | 0.5736 | 0.5730 | -0.0006±0.0537 | 0.5615 | -0.0020±0.0258 | +0.0152±0.0664 | +0.6875±3.6463 |
| **POOLED (folds)** | 112 | 0.5729 | 0.5765 | +0.0036±0.0750 | 0.6077 | -0.0028±0.0540 | +0.0025±0.0595 | +0.0000±3.6441 |

Fundamental coverage: 441/7056 test rows (6.2%) have any fundamental; 7/112 folds have fundamentals in the test span and 2/112 in the train window (the rest are entirely outside the fundamental history).

Covered-fold subset (n=2, at most one fold per ticker - anecdote, not evidence): ΔAUC mean +0.0886, range [+0.0735, +0.1037], positive in 2/2.

## Per-fold paired deltas (appendix)

`test_fund_rows` = test rows with a fundamental available; `train_changes` = train rows where any fundamental input changes.

| ticker | period | test_start | test_fund_rows | train_changes | base AUC | treat AUC | ΔAUC | Δacc | Δnet |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 0 | 2010-08-04 | 0 | 0 | 0.4672 | 0.5368 | +0.0696 | -0.0159 | -0.0706 |
| AAPL | 1 | 2011-08-11 | 0 | 0 | 0.7381 | 0.7217 | -0.0164 | -0.0476 | -0.0228 |
| AAPL | 2 | 2012-08-20 | 0 | 0 | 0.5985 | 0.5692 | -0.0292 | +0.0476 | +0.0392 |
| AAPL | 3 | 2013-08-30 | 0 | 0 | 0.5005 | 0.4816 | -0.0189 | -0.0159 | -0.0479 |
| AAPL | 4 | 2014-09-10 | 0 | 0 | 0.3342 | 0.3859 | +0.0516 | +0.0000 | +0.0000 |
| AAPL | 5 | 2015-09-18 | 0 | 0 | 0.5958 | 0.4806 | -0.1153 | -0.0476 | -0.0223 |
| AAPL | 6 | 2016-09-27 | 0 | 0 | 0.4951 | 0.4271 | -0.0681 | +0.0000 | +0.0000 |
| AAPL | 7 | 2017-10-05 | 0 | 0 | 0.7000 | 0.6953 | -0.0047 | +0.0000 | +0.0000 |
| AAPL | 8 | 2018-10-15 | 0 | 0 | 0.6060 | 0.7644 | +0.1584 | +0.3651 | +0.2181 |
| AAPL | 9 | 2019-10-24 | 0 | 0 | 0.6242 | 0.5238 | -0.1004 | +0.0000 | +0.0000 |
| AAPL | 10 | 2020-11-02 | 0 | 0 | 0.5735 | 0.5406 | -0.0330 | +0.0000 | +0.0000 |
| AAPL | 11 | 2021-11-10 | 0 | 0 | 0.7600 | 0.7411 | -0.0189 | +0.0000 | +0.0000 |
| AAPL | 12 | 2022-11-18 | 0 | 0 | 0.4419 | 0.4314 | -0.0105 | +0.0000 | +0.0118 |
| AAPL | 13 | 2023-11-30 | 0 | 0 | 0.7334 | 0.7037 | -0.0297 | -0.0317 | -0.0245 |
| AAPL | 14 | 2024-12-10 | 0 | 0 | 0.7278 | 0.6958 | -0.0319 | +0.0159 | -0.0425 |
| AAPL | 15 | 2025-12-22 | 63 | 0 | 0.7792 | 0.6162 | -0.1631 | +0.0000 | +0.0000 |
| AMZN | 0 | 2010-08-05 | 0 | 0 | 0.5309 | 0.5365 | +0.0056 | +0.0317 | -0.0270 |
| AMZN | 1 | 2011-08-12 | 0 | 0 | 0.6169 | 0.6424 | +0.0255 | +0.0000 | +0.0000 |
| AMZN | 2 | 2012-08-21 | 0 | 0 | 0.6336 | 0.5697 | -0.0639 | -0.0159 | -0.0137 |
| AMZN | 3 | 2013-09-03 | 0 | 0 | 0.6106 | 0.5636 | -0.0470 | +0.0000 | +0.0000 |
| AMZN | 4 | 2014-09-11 | 0 | 0 | 0.5877 | 0.5617 | -0.0259 | -0.0159 | -0.0042 |
| AMZN | 5 | 2015-09-21 | 0 | 0 | 0.6515 | 0.6286 | -0.0230 | +0.0317 | +0.0298 |
| AMZN | 6 | 2016-09-28 | 0 | 0 | 0.6019 | 0.7302 | +0.1283 | -0.1111 | -0.0016 |
| AMZN | 7 | 2017-10-06 | 0 | 0 | 0.8215 | 0.6414 | -0.1802 | +0.0000 | +0.0000 |
| AMZN | 8 | 2018-10-16 | 0 | 0 | 0.5471 | 0.4836 | -0.0635 | +0.0635 | +0.1043 |
| AMZN | 9 | 2019-10-25 | 0 | 0 | 0.6629 | 0.7274 | +0.0645 | +0.0476 | -0.0297 |
| AMZN | 10 | 2020-11-03 | 0 | 0 | 0.6128 | 0.4994 | -0.1134 | -0.0952 | -0.0277 |
| AMZN | 11 | 2021-11-11 | 0 | 0 | 0.7206 | 0.7590 | +0.0384 | +0.0159 | +0.0100 |
| AMZN | 12 | 2022-11-21 | 0 | 0 | 0.5185 | 0.6782 | +0.1597 | +0.0476 | +0.0655 |
| AMZN | 13 | 2023-12-01 | 0 | 0 | 0.5924 | 0.5620 | -0.0304 | +0.0000 | +0.0000 |
| AMZN | 14 | 2024-12-11 | 0 | 0 | 0.6693 | 0.5807 | -0.0886 | -0.1429 | -0.0678 |
| AMZN | 15 | 2025-12-23 | 63 | 1 | 0.4169 | 0.5206 | +0.1037 | -0.0317 | -0.0376 |
| GOOGL | 0 | 2010-08-04 | 0 | 0 | 0.6459 | 0.6260 | -0.0199 | -0.0317 | -0.1309 |
| GOOGL | 1 | 2011-08-11 | 0 | 0 | 0.6656 | 0.6218 | -0.0438 | -0.0317 | -0.0532 |
| GOOGL | 2 | 2012-08-20 | 0 | 0 | 0.4315 | 0.4249 | -0.0066 | +0.0000 | -0.0140 |
| GOOGL | 3 | 2013-08-30 | 0 | 0 | 0.5154 | 0.4586 | -0.0568 | +0.0000 | +0.0000 |
| GOOGL | 4 | 2014-09-10 | 0 | 0 | 0.5175 | 0.4588 | -0.0586 | +0.0000 | +0.0000 |
| GOOGL | 5 | 2015-09-18 | 0 | 0 | 0.6130 | 0.6293 | +0.0163 | -0.0159 | -0.0253 |
| GOOGL | 6 | 2016-09-27 | 0 | 0 | 0.6275 | 0.7026 | +0.0752 | +0.0000 | +0.0000 |
| GOOGL | 7 | 2017-10-05 | 0 | 0 | 0.6712 | 0.8158 | +0.1446 | +0.0000 | +0.0000 |
| GOOGL | 8 | 2018-10-15 | 0 | 0 | 0.5473 | 0.6260 | +0.0786 | +0.0794 | +0.0366 |
| GOOGL | 9 | 2019-10-24 | 0 | 0 | 0.5878 | 0.6267 | +0.0390 | +0.0000 | +0.0000 |
| GOOGL | 10 | 2020-11-02 | 0 | 0 | 0.3773 | 0.4157 | +0.0384 | +0.0000 | +0.0000 |
| GOOGL | 11 | 2021-11-10 | 0 | 0 | 0.5798 | 0.5206 | -0.0592 | -0.1111 | -0.0831 |
| GOOGL | 12 | 2022-11-18 | 0 | 0 | 0.3876 | 0.4079 | +0.0203 | +0.0476 | +0.0678 |
| GOOGL | 13 | 2023-11-30 | 0 | 0 | 0.5291 | 0.5255 | -0.0036 | -0.0317 | +0.0074 |
| GOOGL | 14 | 2024-12-10 | 0 | 0 | 0.5663 | 0.6618 | +0.0955 | -0.0159 | +0.0204 |
| GOOGL | 15 | 2025-12-22 | 63 | 0 | 0.4555 | 0.5671 | +0.1115 | +0.0000 | +0.0000 |
| META | 0 | 2015-12-21 | 0 | 0 | 0.6394 | 0.5796 | -0.0598 | -0.0317 | +0.0356 |
| META | 1 | 2016-08-19 | 0 | 0 | 0.4340 | 0.5226 | +0.0887 | +0.0000 | +0.0000 |
| META | 2 | 2017-04-20 | 0 | 0 | 0.5026 | 0.6476 | +0.1450 | +0.0000 | +0.0000 |
| META | 3 | 2017-12-15 | 0 | 0 | 0.7953 | 0.7733 | -0.0221 | +0.0000 | +0.0026 |
| META | 4 | 2018-08-16 | 0 | 0 | 0.5686 | 0.4641 | -0.1046 | -0.0317 | -0.0160 |
| META | 5 | 2019-04-17 | 0 | 0 | 0.4283 | 0.4070 | -0.0213 | +0.0159 | -0.0366 |
| META | 6 | 2019-12-13 | 0 | 0 | 0.2717 | 0.4258 | +0.1541 | -0.0159 | +0.0483 |
| META | 7 | 2020-08-13 | 0 | 0 | 0.4673 | 0.3633 | -0.1041 | -0.1270 | -0.1324 |
| META | 8 | 2021-04-14 | 0 | 0 | 0.5385 | 0.4824 | -0.0561 | +0.0000 | +0.0000 |
| META | 9 | 2021-12-09 | 0 | 0 | 0.5970 | 0.5970 | -0.0000 | -0.0794 | -0.0890 |
| META | 10 | 2022-08-10 | 0 | 0 | 0.5492 | 0.5862 | +0.0369 | -0.0317 | +0.0288 |
| META | 11 | 2023-04-11 | 0 | 0 | 0.5652 | 0.5588 | -0.0064 | +0.0000 | -0.0048 |
| META | 12 | 2023-12-07 | 0 | 0 | 0.4192 | 0.5021 | +0.0828 | +0.0317 | +0.0418 |
| META | 13 | 2024-08-08 | 0 | 0 | 0.6630 | 0.5150 | -0.1480 | -0.0476 | -0.0480 |
| META | 14 | 2025-04-09 | 0 | 0 | 0.6698 | 0.6800 | +0.0103 | +0.0000 | -0.0217 |
| META | 15 | 2025-12-08 | 63 | 0 | 0.4833 | 0.5764 | +0.0931 | +0.0317 | +0.0500 |
| MSFT | 0 | 2010-08-04 | 0 | 0 | 0.4593 | 0.4802 | +0.0210 | +0.0635 | +0.0262 |
| MSFT | 1 | 2011-08-11 | 0 | 0 | 0.7965 | 0.6773 | -0.1192 | +0.0000 | +0.0000 |
| MSFT | 2 | 2012-08-20 | 0 | 0 | 0.5576 | 0.6975 | +0.1399 | -0.0159 | -0.0012 |
| MSFT | 3 | 2013-08-30 | 0 | 0 | 0.5288 | 0.5454 | +0.0166 | +0.0000 | +0.0000 |
| MSFT | 4 | 2014-09-10 | 0 | 0 | 0.3039 | 0.3816 | +0.0778 | +0.0159 | -0.0239 |
| MSFT | 5 | 2015-09-18 | 0 | 0 | 0.6000 | 0.4907 | -0.1093 | -0.0159 | +0.0301 |
| MSFT | 6 | 2016-09-27 | 0 | 0 | 0.6656 | 0.6755 | +0.0100 | +0.0000 | +0.0000 |
| MSFT | 7 | 2017-10-05 | 0 | 0 | 0.6217 | 0.6771 | +0.0554 | +0.0000 | +0.0000 |
| MSFT | 8 | 2018-10-15 | 0 | 0 | 0.4886 | 0.5496 | +0.0610 | +0.0317 | -0.0369 |
| MSFT | 9 | 2019-10-24 | 0 | 0 | 0.3651 | 0.4053 | +0.0402 | +0.0000 | +0.0000 |
| MSFT | 10 | 2020-11-02 | 0 | 0 | 0.8577 | 0.7948 | -0.0629 | +0.0000 | +0.0000 |
| MSFT | 11 | 2021-11-10 | 0 | 0 | 0.6085 | 0.5585 | -0.0500 | -0.0317 | +0.0185 |
| MSFT | 12 | 2022-11-18 | 0 | 0 | 0.5554 | 0.5698 | +0.0144 | +0.0159 | -0.0394 |
| MSFT | 13 | 2023-11-30 | 0 | 0 | 0.6253 | 0.5802 | -0.0451 | +0.0000 | +0.0000 |
| MSFT | 14 | 2024-12-10 | 0 | 0 | 0.5977 | 0.6193 | +0.0216 | +0.0952 | -0.0238 |
| MSFT | 15 | 2025-12-22 | 63 | 0 | 0.5896 | 0.6575 | +0.0679 | -0.0159 | -0.0088 |
| NVDA | 0 | 2010-08-04 | 0 | 0 | 0.7698 | 0.7360 | -0.0338 | -0.0952 | -0.1505 |
| NVDA | 1 | 2011-08-11 | 0 | 0 | 0.3337 | 0.3597 | +0.0260 | +0.0794 | -0.0380 |
| NVDA | 2 | 2012-08-20 | 0 | 0 | 0.5169 | 0.6854 | +0.1685 | -0.0159 | -0.0354 |
| NVDA | 3 | 2013-08-30 | 0 | 0 | 0.4719 | 0.6196 | +0.1477 | -0.0159 | -0.0318 |
| NVDA | 4 | 2014-09-10 | 0 | 0 | 0.6000 | 0.5234 | -0.0766 | +0.0000 | +0.0000 |
| NVDA | 5 | 2015-09-18 | 0 | 0 | 0.5930 | 0.5556 | -0.0374 | +0.0000 | +0.0000 |
| NVDA | 6 | 2016-09-27 | 0 | 0 | 0.6682 | 0.7121 | +0.0439 | +0.0159 | -0.0525 |
| NVDA | 7 | 2017-10-05 | 0 | 0 | 0.5136 | 0.4596 | -0.0540 | -0.0317 | +0.0558 |
| NVDA | 8 | 2018-10-15 | 0 | 0 | 0.4274 | 0.4728 | +0.0454 | -0.1111 | +0.1690 |
| NVDA | 9 | 2019-10-24 | 0 | 0 | 0.7586 | 0.6426 | -0.1159 | +0.0000 | +0.0000 |
| NVDA | 10 | 2020-11-02 | 0 | 0 | 0.5813 | 0.6980 | +0.1166 | +0.0635 | +0.0188 |
| NVDA | 11 | 2021-11-10 | 0 | 0 | 0.7010 | 0.7177 | +0.0167 | +0.0000 | +0.0000 |
| NVDA | 12 | 2022-11-18 | 0 | 0 | 0.5059 | 0.4818 | -0.0240 | +0.0635 | +0.0329 |
| NVDA | 13 | 2023-11-30 | 0 | 0 | 0.3932 | 0.3939 | +0.0006 | +0.0000 | +0.0000 |
| NVDA | 14 | 2024-12-10 | 0 | 0 | 0.4979 | 0.4866 | -0.0113 | -0.0952 | +0.2912 |
| NVDA | 15 | 2025-12-22 | 63 | 1 | 0.6560 | 0.7296 | +0.0735 | +0.0159 | +0.1157 |
| TSLA | 0 | 2014-01-30 | 0 | 0 | 0.7212 | 0.6624 | -0.0588 | +0.0000 | +0.0000 |
| TSLA | 1 | 2014-11-12 | 0 | 0 | 0.7926 | 0.7642 | -0.0284 | -0.0159 | -0.0254 |
| TSLA | 2 | 2015-08-28 | 0 | 0 | 0.3864 | 0.3947 | +0.0083 | -0.0159 | +0.0222 |
| TSLA | 3 | 2016-06-14 | 0 | 0 | 0.3075 | 0.2858 | -0.0217 | -0.0159 | -0.0627 |
| TSLA | 4 | 2017-03-29 | 0 | 0 | 0.5394 | 0.4636 | -0.0758 | +0.0000 | +0.0000 |
| TSLA | 5 | 2018-01-11 | 0 | 0 | 0.5326 | 0.5734 | +0.0408 | +0.0317 | +0.0341 |
| TSLA | 6 | 2018-10-25 | 0 | 0 | 0.7663 | 0.8189 | +0.0526 | -0.0159 | -0.0190 |
| TSLA | 7 | 2019-08-13 | 0 | 0 | 0.3138 | 0.3745 | +0.0607 | +0.0317 | +0.0470 |
| TSLA | 8 | 2020-05-28 | 0 | 0 | 0.4461 | 0.4444 | -0.0017 | -0.0159 | +0.0323 |
| TSLA | 9 | 2021-03-12 | 0 | 0 | 0.6678 | 0.6774 | +0.0096 | -0.0317 | +0.1331 |
| TSLA | 10 | 2021-12-23 | 0 | 0 | 0.6440 | 0.6740 | +0.0300 | +0.0000 | -0.0674 |
| TSLA | 11 | 2022-10-10 | 0 | 0 | 0.5416 | 0.5569 | +0.0153 | +0.0476 | -0.0112 |
| TSLA | 12 | 2023-07-27 | 0 | 0 | 0.6198 | 0.6436 | +0.0238 | -0.0476 | -0.0185 |
| TSLA | 13 | 2024-05-10 | 0 | 0 | 0.7295 | 0.6216 | -0.1079 | -0.0159 | +0.1629 |
| TSLA | 14 | 2025-02-27 | 0 | 0 | 0.6183 | 0.5684 | -0.0499 | +0.0000 | -0.0648 |
| TSLA | 15 | 2025-12-11 | 63 | 0 | 0.5500 | 0.6434 | +0.0934 | +0.0317 | +0.0804 |

## Limitations (honest)

- yfinance free statements expose only the last ~5–7 quarters: no multi-year fundamental history, so the walk-forward barely sees them.
- Quarterly statements are restated snapshots: values carry period-end dates and today's restated figures, not the numbers as originally published.
- `info` ratios are a today snapshot and are not usable historically.
- Per-share ratios assume the price series and share counts are on a consistent split basis.
- Announcement alignment removes the main lookahead, but the +1 business day shift is a conservative approximation (some companies report before the open).
- With this coverage the experiment is a pipeline/feasibility check, not a test of whether fundamentals predict the 5-day target.
- Empty all-NaN columns returned by Yahoo (balance-sheet period ends with no usable field) are not stored as data: availability is declared per field, nothing is filled.

## Execution notes

- AAPL: interim rows 4638 common-valid 4439 baseline cols 36 treatment cols 42 step 258 folds 16/16.
- AMZN: interim rows 4638 common-valid 4438 baseline cols 36 treatment cols 42 step 258 folds 16/16.
- GOOGL: interim rows 4638 common-valid 4439 baseline cols 36 treatment cols 42 step 258 folds 16/16.
- META: interim rows 3283 common-valid 3084 baseline cols 36 treatment cols 42 step 167 folds 16/16.
- MSFT: interim rows 4638 common-valid 4439 baseline cols 36 treatment cols 42 step 258 folds 16/16.
- NVDA: interim rows 4638 common-valid 4439 baseline cols 36 treatment cols 42 step 258 folds 16/16.
- TSLA: interim rows 3760 common-valid 3561 baseline cols 36 treatment cols 42 step 199 folds 16/16.

## How to reproduce

```bash
uv run --with lxml python docs/research/fundamentals_ab.py --fetch   # re-download raw fundamentals
uv run python docs/research/fundamentals_ab.py                        # cached CSVs + A/B
```
