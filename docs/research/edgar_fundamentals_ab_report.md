# EDGAR fundamentals A/B (SEC XBRL, point-in-time) — walk-forward experiment

> **Experiment only.** Unblocks the fundamentals condition of the 2606.24575 / 1709.03226 adaptations with a real multi-year point-in-time feed. Nothing here is wired into production training, and no production file is touched.

## Headline verdict

**NO-LIFT** — pooled mean dAUC +0.0030 < +0.005; pooled mean dAccuracy -0.0030 < 0; ticker-mean dAUC +0.0030 < +0.005; worst-fold dAUC -0.2085 < -0.020 (median 66 distinct input values per feature, 6711/7056 test rows (95.1%) with any fundamental).

Pre-registered I18 gate: **no-lift** (pooled mean dAUC +0.0030 < +0.005; pooled mean dAccuracy -0.0030 < 0; ticker-mean dAUC +0.0030 < +0.005; worst-fold dAUC -0.2085 < -0.020).

Pooled paired folds: dAUC +0.0030±0.0890, dAccuracy -0.0030, dNet/fold +0.0049, dPosition changes/fold -0.1250 (n=112 folds).

## Data source and CIK map

SEC EDGAR XBRL company facts (`https://data.sec.gov/api/xbrl/companyfacts/`), free and keyless, with CIKs resolved from `https://www.sec.gov/files/company_tickers.json`. Every request declares a contact User-Agent and is spaced by 0.2s (<= 10 req/s). SEC rejects github.com contact domains as undeclared automated tools (403), so the project-domain contact below is used.

User-Agent for this run: `Stock-Market-Prediction research opencode-iceman@cancelas.dev`.

| ticker | CIK | entity | SEC facts kept | concepts found | split events |
|---|---|---|---|---|---|
| AAPL | 320193 | Apple Inc. | 2258 | assets, eps_diluted, equity, liabilities, net_income, revenue, shares | 5 |
| AMZN | 1018724 | AMAZON COM INC | 2311 | assets, eps_diluted, equity, net_income, revenue, shares | 4 |
| GOOGL | 1652044 | Alphabet Inc. | 984 | assets, eps_diluted, equity, liabilities, net_income, revenue, shares | 2 |
| META | 1326801 | Meta Platforms, Inc. | 1442 | assets, eps_diluted, equity, liabilities, net_income, revenue, shares | 0 |
| MSFT | 789019 | MICROSOFT CORP | 2244 | assets, eps_diluted, equity, liabilities, net_income, revenue, shares | 9 |
| NVDA | 1045810 | NVIDIA CORP | 1993 | assets, eps_diluted, equity, liabilities, net_income, revenue, shares | 6 |
| TSLA | 1318605 | Tesla, Inc. | 1939 | assets, eps_diluted, equity, liabilities, net_income, revenue, shares | 2 |

## Tag mapping per ticker

Every alias fact is stored in `data/raw/edgar_<T>.csv`; at each filed date the highest-priority tag with a value for that period wins (priority order below). A company only ever contributes the tags it actually files.

| ticker | concept | tags used (priority order: n facts, period range) |
|---|---|---|
| AAPL | assets | Assets (145; 2008-09-27..2026-09-26) |
| AAPL | eps_diluted | EarningsPerShareDiluted (339; 2007-09-29..2026-09-26) |
| AAPL | equity | StockholdersEquity (265; 2006-09-30..2026-09-26) |
| AAPL | liabilities | Liabilities (143; 2008-09-27..2026-09-26) |
| AAPL | net_income | NetIncomeLoss (339; 2007-09-29..2026-09-26) |
| AAPL | revenue | RevenueFromContractWithCustomerExcludingAssessedTax (120; 2017-09-30..2026-09-26) > Revenues (11; 2016-09-24..2018-09-29) > SalesRevenueNet (208; 2007-09-29..2018-06-30) |
| AAPL | shares | CommonStockSharesOutstanding (143; 2008-09-27..2026-09-26) > EntityCommonStockSharesOutstanding (71; 2009-06-27..2026-10-23) > WeightedAverageNumberOfSharesOutstandingBasic (237; 2007-09-29..2026-09-26) > WeightedAverageNumberOfDilutedSharesOutstanding (237; 2007-09-29..2026-09-26) |
| AMZN | assets | Assets (151; 2008-12-31..2026-09-30) |
| AMZN | eps_diluted | EarningsPerShareDiluted (317; 2007-12-31..2026-09-30) |
| AMZN | equity | StockholdersEquity (254; 2006-12-31..2026-09-30) |
| AMZN | net_income | NetIncomeLoss (428; 2007-12-31..2026-09-30) |
| AMZN | revenue | RevenueFromContractWithCustomerExcludingAssessedTax (132; 2016-12-31..2026-09-30) > SalesRevenueNet (185; 2007-12-31..2018-06-30) |
| AMZN | shares | CommonStockSharesOutstanding (140; 2008-12-31..2026-09-30) > EntityCommonStockSharesOutstanding (70; 2009-07-17..2026-10-21) > WeightedAverageNumberOfSharesOutstandingBasic (317; 2007-12-31..2026-09-30) > WeightedAverageNumberOfDilutedSharesOutstanding (317; 2007-12-31..2026-09-30) |
| GOOGL | assets | Assets (91; 2014-12-31..2026-09-30) |
| GOOGL | eps_diluted | EarningsPerShareDiluted (131; 2013-12-31..2026-09-30) |
| GOOGL | equity | StockholdersEquity (195; 2012-12-31..2026-09-30) |
| GOOGL | liabilities | Liabilities (86; 2015-12-31..2026-09-30) |
| GOOGL | net_income | NetIncomeLoss (156; 2013-12-31..2026-09-30) |
| GOOGL | revenue | RevenueFromContractWithCustomerExcludingAssessedTax (87; 2016-12-31..2025-03-31) > Revenues (81; 2013-12-31..2026-09-30) |
| GOOGL | shares | CommonStockSharesOutstanding (89; 2014-12-31..2026-09-30) > WeightedAverageNumberOfSharesOutstandingBasic (34; 2022-12-31..2026-09-30) > WeightedAverageNumberOfDilutedSharesOutstanding (34; 2022-12-31..2026-09-30) |
| META | assets | Assets (119; 2011-12-31..2026-09-30) |
| META | eps_diluted | EarningsPerShareDiluted (193; 2010-12-31..2026-09-30) |
| META | equity | StockholdersEquity (220; 2011-12-31..2026-09-30) |
| META | liabilities | Liabilities (119; 2011-12-31..2026-09-30) |
| META | net_income | NetIncomeLoss (208; 2010-12-31..2026-09-30) |
| META | revenue | RevenueFromContractWithCustomerExcludingAssessedTax (114; 2016-12-31..2026-09-30) > Revenues (86; 2010-12-31..2018-09-30) |
| META | shares | WeightedAverageNumberOfSharesOutstandingBasic (190; 2010-12-31..2026-09-30) > WeightedAverageNumberOfDilutedSharesOutstanding (193; 2010-12-31..2026-09-30) |
| MSFT | assets | Assets (144; 2009-06-30..2026-09-30) |
| MSFT | eps_diluted | EarningsPerShareDiluted (342; 2007-09-30..2026-09-30) |
| MSFT | equity | StockholdersEquity (216; 2008-06-30..2026-09-30) |
| MSFT | liabilities | Liabilities (136; 2010-06-30..2026-09-30) |
| MSFT | net_income | NetIncomeLoss (347; 2007-09-30..2026-09-30) |
| MSFT | revenue | RevenueFromContractWithCustomerExcludingAssessedTax (136; 2016-06-30..2026-09-30) > Revenues (31; 2007-09-30..2010-12-31) > SalesRevenueNet (173; 2009-06-30..2018-03-31) |
| MSFT | shares | CommonStockSharesOutstanding (184; 2007-06-30..2026-09-30) > EntityCommonStockSharesOutstanding (69; 2009-10-19..2026-10-22) > WeightedAverageNumberOfSharesOutstandingBasic (232; 2008-06-30..2026-09-30) > WeightedAverageNumberOfDilutedSharesOutstanding (234; 2008-06-30..2026-09-30) |
| NVDA | assets | Assets (140; 2009-01-25..2026-10-25) |
| NVDA | eps_diluted | EarningsPerShareDiluted (313; 2008-01-27..2026-10-25) |
| NVDA | equity | StockholdersEquity (254; 2007-01-28..2026-10-25) |
| NVDA | liabilities | Liabilities (88; 2015-01-25..2026-10-25) |
| NVDA | net_income | NetIncomeLoss (318; 2008-01-27..2026-10-25) |
| NVDA | revenue | RevenueFromContractWithCustomerExcludingAssessedTax (28; 2017-01-29..2022-01-30) > Revenues (284; 2008-01-27..2026-10-25) |
| NVDA | shares | CommonStockSharesOutstanding (34; 2009-01-25..2026-01-25) > EntityCommonStockSharesOutstanding (70; 2009-08-17..2026-12-07) > WeightedAverageNumberOfSharesOutstandingBasic (229; 2008-01-27..2026-10-25) > WeightedAverageNumberOfDilutedSharesOutstanding (235; 2008-01-27..2026-10-25) |
| TSLA | assets | Assets (126; 2010-12-31..2026-09-30) |
| TSLA | eps_diluted | EarningsPerShareDiluted (132; 2012-03-31..2026-09-30) > EarningsPerShareBasicAndDiluted (39; 2012-12-31..2017-06-30) |
| TSLA | equity | StockholdersEquity (140; 2008-12-31..2026-09-30) > StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest (165; 2014-12-31..2026-09-30) |
| TSLA | liabilities | Liabilities (126; 2010-12-31..2026-09-30) |
| TSLA | net_income | NetIncomeLoss (294; 2009-12-31..2026-09-30) > ProfitLoss (130; 2014-12-31..2026-09-30) |
| TSLA | revenue | RevenueFromContractWithCustomerExcludingAssessedTax (49; 2018-03-31..2026-09-30) > Revenues (286; 2009-12-31..2026-09-30) |
| TSLA | shares | CommonStockSharesOutstanding (126; 2010-12-31..2026-09-30) > EntityCommonStockSharesOutstanding (68; 2011-07-31..2026-10-15) > WeightedAverageNumberOfSharesOutstandingBasic (129; 2012-03-31..2026-09-30) > WeightedAverageNumberOfDilutedSharesOutstanding (129; 2012-03-31..2026-09-30) |

Fallbacks that are not a plain tag swap (documented, not hidden):

- META: no `CommonStockSharesOutstanding` and no dei cover-page share count in companyfacts; `WeightedAverageNumberOfSharesOutstandingBasic` is used (documented approximation for book-per-share).
- AMZN: `us-gaap:Liabilities` is never tagged; total liabilities are derived from the accounting identity `Assets - StockholdersEquity` (Assets == LiabilitiesAndStockholdersEquity).
- GOOGL: no dei share count; `CommonStockSharesOutstanding` (all classes) is used.
- NVDA: balance-sheet `CommonStockSharesOutstanding` exists only for part of the history; dei cover-page count fills the rest.
- Per-share EPS and share counts are converted to the price series' split basis with the split events stored in the raw CSV (source=yfinance); monetary values (revenue, net income, equity, assets, liabilities) are split-invariant and left as filed.

## Point-in-time alignment

A fact for period end E is used only from `filed + 1 calendar day` (filings are often disseminated after the close; the extra day is conservative). Trading rows are joined with `merge_asof(direction='backward')`, so a row can only see facts with effective date <= its own date. There is no fallback lag and no estimated announcement date: the filed date is the actual publication date carried by XBRL.

| ticker | concept | period end | value | filed | effective | form | period→filed (days) |
|---|---|---|---|---|---|---|---|
| AAPL | revenue (first period) | 2007-09-29 | 2.401e+10 | 2009-10-27 | 2009-10-28 | 10-K | 759 |
| AAPL | revenue (last period) | 2026-09-26 | 4.788e+11 | 2026-11-03 | 2026-11-04 | 10-K | 38 |
| AMZN | revenue (first period) | 2007-12-31 | 1.484e+10 | 2010-01-29 | 2010-01-30 | 10-K | 760 |
| AMZN | revenue (last period) | 2026-09-30 | 5.841e+11 | 2026-10-30 | 2026-10-31 | 10-Q | 30 |
| GOOGL | revenue (first period) | 2013-12-31 | 5.552e+10 | 2016-02-11 | 2016-02-12 | 10-K | 772 |
| GOOGL | revenue (last period) | 2026-09-30 | 3.573e+11 | 2026-10-29 | 2026-10-30 | 10-Q | 29 |
| META | revenue (first period) | 2010-12-31 | 1.974e+09 | 2013-02-01 | 2013-02-02 | 10-K | 763 |
| META | revenue (last period) | 2026-09-30 | 6.46e+10 | 2026-10-22 | 2026-10-23 | 10-Q | 22 |
| MSFT | revenue (first period) | 2007-09-30 | 1.376e+10 | 2010-07-30 | 2010-07-31 | 10-K | 1034 |
| MSFT | revenue (last period) | 2026-09-30 | 9.228e+10 | 2026-10-28 | 2026-10-29 | 10-Q | 28 |
| NVDA | revenue (first period) | 2008-01-27 | 4.098e+09 | 2010-03-18 | 2010-03-19 | 10-K | 781 |
| NVDA | revenue (last period) | 2026-10-25 | 2.937e+11 | 2026-12-09 | 2026-12-10 | 10-Q | 45 |
| TSLA | revenue (first period) | 2009-12-31 | 1.119e+08 | 2012-02-27 | 2012-02-28 | 10-K | 788 |
| TSLA | revenue (last period) | 2026-09-30 | 7.867e+10 | 2026-10-22 | 2026-10-23 | 10-Q | 22 |

Alignment check across all kept facts: 13171 facts, 13171 with effective > filed, 0 used before filing; median period-end → first-filed lag 30 days (10-Q/10-K statutory deadlines are 40-90 days; later re-filings of the same comparative period only make the data more conservative, never earlier).

## Coverage on the trading frame

Coverage is measured on the frozen interim rows after the fundamental merge. The 2007-2009 pre-XBRL era has no machine-readable facts (XBRL became mandatory in 2009-2011), which is a data-source boundary, not a gap we filled. GOOGL starts in 2015 because the CIK mandated by `company_tickers.json` is Alphabet Inc. (1652044, incorporated in 2015); Google Inc.'s earlier filings live under predecessor CIK 1288776 and are deliberately not mixed in.

| ticker | trading rows | rows with any fundamental | first fundamental | last fundamental | rows with all 5 | any-input change share |
|---|---|---|---|---|---|---|
| AAPL | 4638 | 4194 (90.43%) | 2009-07-23 | 2026-03-25 | 4194 | 1.47% |
| AMZN | 4638 | 4192 (90.38%) | 2009-07-27 | 2026-03-25 | 4192 | 1.47% |
| GOOGL | 4638 | 2614 (56.36%) | 2015-10-30 | 2026-03-25 | 2543 | 0.93% |
| META | 3283 | 3283 (100.00%) | 2013-03-07 | 2026-03-25 | 3283 | 1.61% |
| MSFT | 4638 | 4128 (89.00%) | 2009-10-26 | 2026-03-25 | 4128 | 1.44% |
| NVDA | 4638 | 4173 (89.97%) | 2009-08-21 | 2026-03-25 | 4173 | 1.47% |
| TSLA | 3760 | 3674 (97.71%) | 2011-08-15 | 2026-03-25 | 3237 | 1.62% |

## Feature variance (measured BEFORE the A/B)

The fundamental INPUT only moves when a filing arrives; the final ratio also moves daily through the price denominator. Both are reported so a daily-varying ratio is not mistaken for a varying fundamental. The prior yfinance attempt had 2-3 distinct input values over the whole history; this table is the check that the EDGAR feed actually fixed that.

| ticker | feature | input | valid rows | first valid | last valid | input distinct | input changes | input change share | ratio distinct | ratio change share |
|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | fund_earnings_yield | eps_ttm | 4194/4638 | 2009-07-23 | 2026-03-25 | 64 | 65 | 1.55% | 4147 | 99.81% |
| AAPL | fund_book_to_price | book_per_share | 4194/4638 | 2009-07-23 | 2026-03-25 | 67 | 66 | 1.57% | 4147 | 99.81% |
| AAPL | fund_debt_ratio | debt_ratio | 4194/4638 | 2009-07-23 | 2026-03-25 | 67 | 66 | 1.57% | 67 | 1.57% |
| AAPL | fund_net_margin | net_margin | 4194/4638 | 2009-07-23 | 2026-03-25 | 67 | 66 | 1.57% | 67 | 1.57% |
| AAPL | fund_revenue_growth_yoy | revenue_yoy | 4194/4638 | 2009-07-23 | 2026-03-25 | 67 | 66 | 1.57% | 67 | 1.57% |
| AMZN | fund_earnings_yield | eps_ttm | 4192/4638 | 2009-07-27 | 2026-03-25 | 65 | 65 | 1.55% | 4160 | 99.76% |
| AMZN | fund_book_to_price | book_per_share | 4192/4638 | 2009-07-27 | 2026-03-25 | 67 | 66 | 1.57% | 4161 | 99.76% |
| AMZN | fund_debt_ratio | debt_ratio | 4192/4638 | 2009-07-27 | 2026-03-25 | 67 | 66 | 1.57% | 67 | 1.57% |
| AMZN | fund_net_margin | net_margin | 4192/4638 | 2009-07-27 | 2026-03-25 | 66 | 66 | 1.57% | 66 | 1.57% |
| AMZN | fund_revenue_growth_yoy | revenue_yoy | 4192/4638 | 2009-07-27 | 2026-03-25 | 67 | 66 | 1.57% | 67 | 1.57% |
| GOOGL | fund_earnings_yield | eps_ttm | 2614/4638 | 2015-10-30 | 2026-03-25 | 31 | 30 | 1.15% | 2593 | 99.85% |
| GOOGL | fund_book_to_price | book_per_share | 2543/4638 | 2016-02-12 | 2026-03-25 | 41 | 40 | 1.57% | 2527 | 99.84% |
| GOOGL | fund_debt_ratio | debt_ratio | 2614/4638 | 2015-10-30 | 2026-03-25 | 42 | 41 | 1.57% | 42 | 1.57% |
| GOOGL | fund_net_margin | net_margin | 2614/4638 | 2015-10-30 | 2026-03-25 | 41 | 40 | 1.53% | 41 | 1.53% |
| GOOGL | fund_revenue_growth_yoy | revenue_yoy | 2614/4638 | 2015-10-30 | 2026-03-25 | 42 | 41 | 1.57% | 42 | 1.57% |
| META | fund_earnings_yield | eps_ttm | 3283/3283 | 2013-03-07 | 2026-03-25 | 51 | 52 | 1.58% | 3236 | 99.73% |
| META | fund_book_to_price | book_per_share | 3283/3283 | 2013-03-07 | 2026-03-25 | 53 | 52 | 1.58% | 3237 | 99.73% |
| META | fund_debt_ratio | debt_ratio | 3283/3283 | 2013-03-07 | 2026-03-25 | 53 | 52 | 1.58% | 53 | 1.58% |
| META | fund_net_margin | net_margin | 3283/3283 | 2013-03-07 | 2026-03-25 | 53 | 52 | 1.58% | 53 | 1.58% |
| META | fund_revenue_growth_yoy | revenue_yoy | 3283/3283 | 2013-03-07 | 2026-03-25 | 53 | 52 | 1.58% | 53 | 1.58% |
| MSFT | fund_earnings_yield | eps_ttm | 4128/4638 | 2009-10-26 | 2026-03-25 | 61 | 65 | 1.57% | 3976 | 99.32% |
| MSFT | fund_book_to_price | book_per_share | 4128/4638 | 2009-10-26 | 2026-03-25 | 66 | 65 | 1.57% | 3976 | 99.32% |
| MSFT | fund_debt_ratio | debt_ratio | 4128/4638 | 2009-10-26 | 2026-03-25 | 66 | 65 | 1.57% | 66 | 1.57% |
| MSFT | fund_net_margin | net_margin | 4128/4638 | 2009-10-26 | 2026-03-25 | 66 | 65 | 1.57% | 66 | 1.57% |
| MSFT | fund_revenue_growth_yoy | revenue_yoy | 4128/4638 | 2009-10-26 | 2026-03-25 | 66 | 65 | 1.57% | 66 | 1.57% |
| NVDA | fund_earnings_yield | eps_ttm | 4173/4638 | 2009-08-21 | 2026-03-25 | 60 | 64 | 1.53% | 3979 | 99.45% |
| NVDA | fund_book_to_price | book_per_share | 4173/4638 | 2009-08-21 | 2026-03-25 | 67 | 66 | 1.58% | 3979 | 99.45% |
| NVDA | fund_debt_ratio | debt_ratio | 4173/4638 | 2009-08-21 | 2026-03-25 | 67 | 66 | 1.58% | 67 | 1.58% |
| NVDA | fund_net_margin | net_margin | 4173/4638 | 2009-08-21 | 2026-03-25 | 67 | 66 | 1.58% | 67 | 1.58% |
| NVDA | fund_revenue_growth_yoy | revenue_yoy | 4173/4638 | 2009-08-21 | 2026-03-25 | 67 | 66 | 1.58% | 67 | 1.58% |
| TSLA | fund_earnings_yield | eps_ttm | 3237/3760 | 2013-05-13 | 2026-03-25 | 49 | 48 | 1.48% | 2972 | 92.15% |
| TSLA | fund_book_to_price | book_per_share | 3674/3760 | 2011-08-15 | 2026-03-25 | 59 | 58 | 1.58% | 3639 | 99.84% |
| TSLA | fund_debt_ratio | debt_ratio | 3674/3760 | 2011-08-15 | 2026-03-25 | 59 | 58 | 1.58% | 59 | 1.58% |
| TSLA | fund_net_margin | net_margin | 3674/3760 | 2011-08-15 | 2026-03-25 | 60 | 59 | 1.61% | 60 | 1.61% |
| TSLA | fund_revenue_growth_yoy | revenue_yoy | 3674/3760 | 2011-08-15 | 2026-03-25 | 59 | 58 | 1.58% | 59 | 1.58% |

Variance summary: median input distinct values per feature 66; max input change share 1.61%; median ratio change share 1.57%.

## A/B methodology

- Data: `data/interim/features_<TICKER>_ml_ready.csv`; run: train=500, test=63, max_folds=16, embargo=5 (= horizon 5), cost=15 bps/side, RF(n_estimators=100, class_weight='balanced', seed=42). Elapsed wall time: 50.1s.
- Baseline = `available_feature_cols(df)` (36-column contract on frozen interim); treatment = baseline + the 6 fundamental columns.
- `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import), identical folds for both arms, 16 folds per ticker spread evenly over the history; deltas paired per fold on ticker/period/test span.
- Gate: adopt-candidate iff pooled mean dAUC >= +0.005 AND pooled mean dAccuracy >= 0 AND ticker-mean-of-means dAUC >= +0.005 AND dAUC > 0 in >= 4 tickers AND worst pooled-fold dAUC >= -0.020. If the features are near-constant the verdict is OVERRIDDEN to `inconclusive` (the gate result would be noise).

## A/B results

| ticker | folds | base AUC | treat AUC | dAUC mean±std | base acc | dAcc mean±std | dNet/fold mean±std | dPos.changes mean±std |
|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | 0.6047 | 0.5775 | -0.0273±0.0767 | 0.6181 | -0.0020±0.0599 | -0.0055±0.0654 | +1.1875±3.6372 |
| AMZN | 16 | 0.6122 | 0.5988 | -0.0134±0.0922 | 0.6220 | -0.0188±0.0486 | -0.0180±0.0537 | -1.5000±4.0166 |
| GOOGL | 16 | 0.5449 | 0.5282 | -0.0167±0.0687 | 0.6726 | -0.0069±0.0192 | -0.0099±0.0452 | +1.1875±3.7277 |
| META | 16 | 0.5370 | 0.5713 | +0.0342±0.0840 | 0.6042 | -0.0060±0.0568 | +0.0038±0.0603 | +0.4375±3.0325 |
| MSFT | 16 | 0.5763 | 0.5812 | +0.0049±0.1017 | 0.6766 | +0.0099±0.0327 | -0.0019±0.0330 | +0.4375±2.7072 |
| NVDA | 16 | 0.5618 | 0.5841 | +0.0224±0.0978 | 0.4990 | -0.0010±0.0806 | +0.0412±0.1047 | -1.6875±4.3775 |
| TSLA | 16 | 0.5736 | 0.5903 | +0.0167±0.0963 | 0.5615 | +0.0040±0.0787 | +0.0246±0.1199 | -0.9375±5.3475 |
| **POOLED (folds)** | 112 | 0.5729 | 0.5759 | +0.0030±0.0890 | 0.6077 | -0.0030±0.0568 | +0.0049±0.0754 | -0.1250±3.9800 |

Fundamental coverage in the A/B: 6711/7056 test rows (95.1%) have any fundamental; 107/112 folds have fundamentals in the test span and 106/112 in the train window.

## Per-fold paired deltas (appendix)

`test_fund_rows` = test rows with a fundamental available; `train_changes` = train rows where any fundamental input changes.

| ticker | period | test_start | test_fund_rows | train_changes | base AUC | treat AUC | dAUC | dAcc | dNet |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 0 | 2010-08-04 | 63 | 5 | 0.4672 | 0.4924 | +0.0252 | -0.0159 | -0.0853 |
| AAPL | 1 | 2011-08-11 | 63 | 8 | 0.7381 | 0.7772 | +0.0391 | -0.0159 | -0.0020 |
| AAPL | 2 | 2012-08-20 | 63 | 8 | 0.5985 | 0.5423 | -0.0562 | -0.0159 | -0.0142 |
| AAPL | 3 | 2013-08-30 | 63 | 8 | 0.5005 | 0.4568 | -0.0437 | -0.0476 | -0.0163 |
| AAPL | 4 | 2014-09-10 | 63 | 8 | 0.3342 | 0.3995 | +0.0652 | +0.0000 | +0.0000 |
| AAPL | 5 | 2015-09-18 | 63 | 8 | 0.5958 | 0.6674 | +0.0715 | -0.0635 | -0.0303 |
| AAPL | 6 | 2016-09-27 | 63 | 8 | 0.4951 | 0.3799 | -0.1153 | +0.0000 | +0.0000 |
| AAPL | 7 | 2017-10-05 | 63 | 8 | 0.7000 | 0.6535 | -0.0465 | +0.0000 | +0.0000 |
| AAPL | 8 | 2018-10-15 | 63 | 8 | 0.6060 | 0.6986 | +0.0926 | +0.2063 | +0.2056 |
| AAPL | 9 | 2019-10-24 | 63 | 8 | 0.6242 | 0.4975 | -0.1268 | +0.0000 | +0.0000 |
| AAPL | 10 | 2020-11-02 | 63 | 8 | 0.5735 | 0.5730 | -0.0005 | +0.0000 | +0.0000 |
| AAPL | 11 | 2021-11-10 | 63 | 8 | 0.7600 | 0.6595 | -0.1005 | +0.0000 | +0.0000 |
| AAPL | 12 | 2022-11-18 | 63 | 8 | 0.4419 | 0.4657 | +0.0238 | -0.0159 | -0.0318 |
| AAPL | 13 | 2023-11-30 | 63 | 8 | 0.7334 | 0.7142 | -0.0192 | +0.0000 | +0.0000 |
| AAPL | 14 | 2024-12-10 | 63 | 8 | 0.7278 | 0.6389 | -0.0889 | -0.0635 | -0.1129 |
| AAPL | 15 | 2025-12-22 | 63 | 8 | 0.7792 | 0.6231 | -0.1562 | +0.0000 | +0.0000 |
| AMZN | 0 | 2010-08-05 | 63 | 5 | 0.5309 | 0.4838 | -0.0472 | -0.0159 | -0.0261 |
| AMZN | 1 | 2011-08-12 | 63 | 8 | 0.6169 | 0.6590 | +0.0421 | +0.0000 | +0.0000 |
| AMZN | 2 | 2012-08-21 | 63 | 8 | 0.6336 | 0.6017 | -0.0320 | +0.0000 | +0.0000 |
| AMZN | 3 | 2013-09-03 | 63 | 8 | 0.6106 | 0.5157 | -0.0949 | +0.0000 | +0.0000 |
| AMZN | 4 | 2014-09-11 | 63 | 8 | 0.5877 | 0.5093 | -0.0784 | +0.0000 | -0.0799 |
| AMZN | 5 | 2015-09-21 | 63 | 8 | 0.6515 | 0.5781 | -0.0735 | -0.0159 | +0.0095 |
| AMZN | 6 | 2016-09-28 | 63 | 8 | 0.6019 | 0.7406 | +0.1387 | -0.0635 | +0.0450 |
| AMZN | 7 | 2017-10-06 | 63 | 8 | 0.8215 | 0.7206 | -0.1009 | +0.0000 | +0.0000 |
| AMZN | 8 | 2018-10-16 | 63 | 8 | 0.5471 | 0.5550 | +0.0079 | +0.0476 | -0.1184 |
| AMZN | 9 | 2019-10-25 | 63 | 8 | 0.6629 | 0.6908 | +0.0279 | -0.0159 | -0.0512 |
| AMZN | 10 | 2020-11-03 | 63 | 7 | 0.6128 | 0.5329 | -0.0799 | -0.0159 | -0.0025 |
| AMZN | 11 | 2021-11-11 | 63 | 8 | 0.7206 | 0.7459 | +0.0253 | +0.0317 | +0.0462 |
| AMZN | 12 | 2022-11-21 | 63 | 8 | 0.5185 | 0.6417 | +0.1232 | +0.0000 | +0.0321 |
| AMZN | 13 | 2023-12-01 | 63 | 8 | 0.5924 | 0.6608 | +0.0684 | +0.0000 | +0.0000 |
| AMZN | 14 | 2024-12-11 | 63 | 8 | 0.6693 | 0.4614 | -0.2080 | -0.1429 | -0.1391 |
| AMZN | 15 | 2025-12-23 | 63 | 8 | 0.4169 | 0.4840 | +0.0672 | -0.1111 | -0.0034 |
| GOOGL | 0 | 2010-08-04 | 0 | 0 | 0.6459 | 0.6260 | -0.0199 | -0.0317 | -0.1309 |
| GOOGL | 1 | 2011-08-11 | 0 | 0 | 0.6656 | 0.6218 | -0.0438 | -0.0317 | -0.0532 |
| GOOGL | 2 | 2012-08-20 | 0 | 0 | 0.4315 | 0.4249 | -0.0066 | +0.0000 | -0.0140 |
| GOOGL | 3 | 2013-08-30 | 0 | 0 | 0.5154 | 0.4586 | -0.0568 | +0.0000 | +0.0000 |
| GOOGL | 4 | 2014-09-10 | 0 | 0 | 0.5175 | 0.4588 | -0.0586 | +0.0000 | +0.0000 |
| GOOGL | 5 | 2015-09-18 | 33 | 0 | 0.6130 | 0.6293 | +0.0163 | -0.0159 | -0.0253 |
| GOOGL | 6 | 2016-09-27 | 63 | 4 | 0.6275 | 0.6887 | +0.0613 | +0.0000 | +0.0000 |
| GOOGL | 7 | 2017-10-05 | 63 | 8 | 0.6712 | 0.7149 | +0.0437 | +0.0000 | +0.0000 |
| GOOGL | 8 | 2018-10-15 | 63 | 8 | 0.5473 | 0.6311 | +0.0838 | +0.0000 | +0.0318 |
| GOOGL | 9 | 2019-10-24 | 63 | 8 | 0.5878 | 0.5407 | -0.0471 | +0.0000 | +0.0000 |
| GOOGL | 10 | 2020-11-02 | 63 | 7 | 0.3773 | 0.3860 | +0.0087 | +0.0000 | +0.0000 |
| GOOGL | 11 | 2021-11-10 | 63 | 8 | 0.5798 | 0.5738 | -0.0060 | -0.0159 | -0.0756 |
| GOOGL | 12 | 2022-11-18 | 63 | 8 | 0.3876 | 0.3254 | -0.0622 | -0.0317 | +0.0569 |
| GOOGL | 13 | 2023-11-30 | 63 | 8 | 0.5291 | 0.5852 | +0.0561 | +0.0476 | +0.0354 |
| GOOGL | 14 | 2024-12-10 | 63 | 8 | 0.5663 | 0.5386 | -0.0277 | -0.0159 | +0.0157 |
| GOOGL | 15 | 2025-12-22 | 63 | 8 | 0.4555 | 0.2478 | -0.2077 | -0.0159 | +0.0005 |
| META | 0 | 2015-12-21 | 63 | 8 | 0.6394 | 0.6720 | +0.0326 | +0.0476 | +0.0663 |
| META | 1 | 2016-08-19 | 63 | 8 | 0.4340 | 0.6679 | +0.2340 | +0.0000 | +0.0000 |
| META | 2 | 2017-04-20 | 63 | 8 | 0.5026 | 0.6195 | +0.1169 | +0.0000 | +0.0000 |
| META | 3 | 2017-12-15 | 63 | 8 | 0.7953 | 0.7279 | -0.0674 | -0.0317 | -0.0033 |
| META | 4 | 2018-08-16 | 63 | 8 | 0.5686 | 0.5065 | -0.0621 | -0.0952 | +0.0176 |
| META | 5 | 2019-04-17 | 63 | 8 | 0.4283 | 0.4688 | +0.0405 | -0.0159 | -0.0410 |
| META | 6 | 2019-12-13 | 63 | 8 | 0.2717 | 0.3242 | +0.0524 | -0.0317 | +0.1506 |
| META | 7 | 2020-08-13 | 63 | 8 | 0.4673 | 0.4883 | +0.0209 | +0.0952 | -0.1173 |
| META | 8 | 2021-04-14 | 63 | 8 | 0.5385 | 0.6468 | +0.1083 | +0.0000 | +0.0000 |
| META | 9 | 2021-12-09 | 63 | 8 | 0.5970 | 0.6110 | +0.0140 | -0.0635 | +0.0055 |
| META | 10 | 2022-08-10 | 63 | 8 | 0.5492 | 0.6762 | +0.1269 | +0.0794 | -0.0632 |
| META | 11 | 2023-04-11 | 63 | 8 | 0.5652 | 0.5091 | -0.0561 | +0.0159 | +0.0074 |
| META | 12 | 2023-12-07 | 63 | 8 | 0.4192 | 0.4460 | +0.0267 | +0.0476 | +0.0441 |
| META | 13 | 2024-08-08 | 63 | 7 | 0.6630 | 0.5826 | -0.0804 | +0.0000 | +0.0049 |
| META | 14 | 2025-04-09 | 63 | 8 | 0.6698 | 0.7258 | +0.0561 | -0.0317 | -0.0597 |
| META | 15 | 2025-12-08 | 63 | 8 | 0.4833 | 0.4674 | -0.0160 | -0.1111 | +0.0483 |
| MSFT | 0 | 2010-08-04 | 63 | 3 | 0.4593 | 0.5370 | +0.0778 | +0.0476 | +0.0841 |
| MSFT | 1 | 2011-08-11 | 63 | 8 | 0.7965 | 0.7535 | -0.0430 | +0.0317 | +0.0188 |
| MSFT | 2 | 2012-08-20 | 63 | 8 | 0.5576 | 0.7160 | +0.1584 | -0.0317 | -0.0334 |
| MSFT | 3 | 2013-08-30 | 63 | 8 | 0.5288 | 0.6496 | +0.1207 | -0.0159 | +0.0088 |
| MSFT | 4 | 2014-09-10 | 63 | 8 | 0.3039 | 0.3597 | +0.0559 | +0.0635 | +0.0067 |
| MSFT | 5 | 2015-09-18 | 63 | 8 | 0.6000 | 0.6414 | +0.0414 | +0.0000 | +0.0032 |
| MSFT | 6 | 2016-09-27 | 63 | 8 | 0.6656 | 0.7500 | +0.0844 | +0.0000 | +0.0000 |
| MSFT | 7 | 2017-10-05 | 63 | 8 | 0.6217 | 0.4133 | -0.2085 | +0.0000 | +0.0000 |
| MSFT | 8 | 2018-10-15 | 63 | 8 | 0.4886 | 0.5550 | +0.0664 | +0.0476 | -0.0601 |
| MSFT | 9 | 2019-10-24 | 63 | 8 | 0.3651 | 0.3719 | +0.0068 | +0.0000 | +0.0000 |
| MSFT | 10 | 2020-11-02 | 63 | 7 | 0.8577 | 0.6548 | -0.2029 | +0.0000 | +0.0000 |
| MSFT | 11 | 2021-11-10 | 63 | 8 | 0.6085 | 0.5515 | -0.0569 | -0.0635 | -0.0582 |
| MSFT | 12 | 2022-11-18 | 63 | 8 | 0.5554 | 0.5754 | +0.0200 | +0.0159 | -0.0212 |
| MSFT | 13 | 2023-11-30 | 63 | 8 | 0.6253 | 0.5728 | -0.0525 | +0.0159 | +0.0101 |
| MSFT | 14 | 2024-12-10 | 63 | 8 | 0.5977 | 0.5885 | -0.0093 | +0.0476 | +0.0105 |
| MSFT | 15 | 2025-12-22 | 63 | 8 | 0.5896 | 0.6094 | +0.0198 | +0.0000 | +0.0000 |
| NVDA | 0 | 2010-08-04 | 63 | 4 | 0.7698 | 0.6793 | -0.0904 | -0.1111 | -0.0290 |
| NVDA | 1 | 2011-08-11 | 63 | 8 | 0.3337 | 0.3617 | +0.0281 | +0.0952 | +0.1091 |
| NVDA | 2 | 2012-08-20 | 63 | 8 | 0.5169 | 0.7508 | +0.2338 | +0.2222 | -0.0605 |
| NVDA | 3 | 2013-08-30 | 63 | 8 | 0.4719 | 0.5736 | +0.1017 | +0.0000 | +0.0000 |
| NVDA | 4 | 2014-09-10 | 63 | 8 | 0.6000 | 0.5293 | -0.0707 | -0.0159 | +0.0154 |
| NVDA | 5 | 2015-09-18 | 63 | 8 | 0.5930 | 0.6627 | +0.0696 | +0.0000 | +0.0000 |
| NVDA | 6 | 2016-09-27 | 63 | 8 | 0.6682 | 0.7475 | +0.0793 | +0.0159 | +0.0213 |
| NVDA | 7 | 2017-10-05 | 63 | 8 | 0.5136 | 0.4212 | -0.0924 | -0.1111 | -0.0160 |
| NVDA | 8 | 2018-10-15 | 63 | 8 | 0.4274 | 0.5123 | +0.0849 | -0.0635 | +0.3850 |
| NVDA | 9 | 2019-10-24 | 63 | 8 | 0.7586 | 0.6895 | -0.0691 | +0.0000 | +0.0000 |
| NVDA | 10 | 2020-11-02 | 63 | 8 | 0.5813 | 0.6411 | +0.0598 | +0.0476 | +0.0230 |
| NVDA | 11 | 2021-11-10 | 63 | 8 | 0.7010 | 0.6585 | -0.0425 | +0.0000 | +0.0000 |
| NVDA | 12 | 2022-11-18 | 63 | 8 | 0.5059 | 0.4530 | -0.0529 | +0.0159 | +0.0246 |
| NVDA | 13 | 2023-11-30 | 63 | 7 | 0.3932 | 0.3018 | -0.0914 | +0.0000 | +0.0215 |
| NVDA | 14 | 2024-12-10 | 63 | 8 | 0.4979 | 0.6368 | +0.1389 | -0.0317 | +0.1554 |
| NVDA | 15 | 2025-12-22 | 63 | 8 | 0.6560 | 0.7271 | +0.0711 | -0.0794 | +0.0088 |
| TSLA | 0 | 2014-01-30 | 63 | 9 | 0.7212 | 0.5369 | -0.1843 | +0.0000 | +0.0000 |
| TSLA | 1 | 2014-11-12 | 63 | 7 | 0.7926 | 0.8006 | +0.0080 | -0.1746 | -0.0393 |
| TSLA | 2 | 2015-08-28 | 63 | 8 | 0.3864 | 0.4396 | +0.0532 | +0.0952 | +0.0389 |
| TSLA | 3 | 2016-06-14 | 63 | 8 | 0.3075 | 0.5128 | +0.2052 | +0.1111 | +0.1214 |
| TSLA | 4 | 2017-03-29 | 63 | 8 | 0.5394 | 0.5793 | +0.0399 | +0.0000 | +0.0000 |
| TSLA | 5 | 2018-01-11 | 63 | 8 | 0.5326 | 0.6179 | +0.0853 | +0.1270 | -0.0210 |
| TSLA | 6 | 2018-10-25 | 63 | 8 | 0.7663 | 0.7561 | -0.0102 | -0.0159 | -0.0207 |
| TSLA | 7 | 2019-08-13 | 63 | 8 | 0.3138 | 0.4162 | +0.1024 | +0.0000 | +0.0000 |
| TSLA | 8 | 2020-05-28 | 63 | 8 | 0.4461 | 0.4643 | +0.0181 | -0.0159 | +0.0323 |
| TSLA | 9 | 2021-03-12 | 63 | 8 | 0.6678 | 0.7341 | +0.0663 | +0.0000 | +0.0550 |
| TSLA | 10 | 2021-12-23 | 63 | 8 | 0.6440 | 0.7007 | +0.0567 | +0.0635 | +0.1943 |
| TSLA | 11 | 2022-10-10 | 63 | 8 | 0.5416 | 0.3958 | -0.1458 | -0.0317 | +0.0207 |
| TSLA | 12 | 2023-07-27 | 63 | 8 | 0.6198 | 0.6064 | -0.0134 | -0.1111 | -0.0365 |
| TSLA | 13 | 2024-05-10 | 63 | 8 | 0.7295 | 0.6726 | -0.0568 | +0.0476 | +0.2630 |
| TSLA | 14 | 2025-02-27 | 63 | 8 | 0.6183 | 0.5633 | -0.0550 | -0.0635 | -0.2956 |
| TSLA | 15 | 2025-12-11 | 63 | 8 | 0.5500 | 0.6481 | +0.0981 | +0.0317 | +0.0804 |

## Limitations (honest)

- XBRL starts around 2009: the 2007-2009 rows of the price history have no machine-readable fundamentals and are sentinel-filled with `fund_available=0`.
- Prices in the interim files are adjusted (splits AND dividends). Split factors are applied to per-share fundamentals; the dividend adjustment remains a slow residual bias in the price-denominated ratios.
- Quarterly values are the numbers as filed at the time (point-in-time), including restatements only from the date they were filed; this is the intended behaviour, not a bug.
- TTM uses the last 4 quarter ends when they span ~1 year, else the last annual value, else the last quarter annualized; the method is recorded per row in the timeline.
- 10-Q/10-K filed dates can precede the earnings call by a day or follow it; `filed + 1 day` is the conservative bound, not an exchange-timestamp reconstruction.
- META has no balance-sheet share count in companyfacts (weighted-average shares used); AMZN never tags total liabilities (Assets - Equity used); both are documented above.
- A no-lift result would mean the 5-day tree does not improve with these slow ratios under this protocol; it is not evidence that value investing does not work at longer horizons.

## Execution notes

- AAPL: fetch -> edgar_AAPL.csv (cached).
- AMZN: fetch -> edgar_AMZN.csv (cached).
- GOOGL: fetch -> edgar_GOOGL.csv (cached).
- META: fetch -> edgar_META.csv (cached).
- MSFT: fetch -> edgar_MSFT.csv (cached).
- NVDA: fetch -> edgar_NVDA.csv (cached).
- TSLA: fetch -> edgar_TSLA.csv (cached).
- AAPL: interim rows 4638 common-valid 4439 timeline rows 70 baseline cols 36 treatment cols 42 step 258 folds 16.
- AMZN: interim rows 4638 common-valid 4438 timeline rows 71 baseline cols 36 treatment cols 42 step 258 folds 16.
- GOOGL: interim rows 4638 common-valid 4439 timeline rows 46 baseline cols 36 treatment cols 42 step 258 folds 16.
- META: interim rows 3283 common-valid 3084 timeline rows 61 baseline cols 36 treatment cols 42 step 167 folds 16.
- MSFT: interim rows 4638 common-valid 4439 timeline rows 73 baseline cols 36 treatment cols 42 step 258 folds 16.
- NVDA: interim rows 4638 common-valid 4439 timeline rows 71 baseline cols 36 treatment cols 42 step 258 folds 16.
- TSLA: interim rows 3760 common-valid 3561 timeline rows 69 baseline cols 36 treatment cols 42 step 199 folds 16.

## How to reproduce

```bash
uv run python docs/research/edgar_fundamentals_ab.py --fetch   # SEC + splits, write data/raw/edgar_*.csv, run A/B
uv run python docs/research/edgar_fundamentals_ab.py           # cached CSVs + A/B
```
