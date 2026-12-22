# Long-horizon EDGAR fundamentals A/B (126d / 252d) — walk-forward

> **Experiment only.** The prior 5-day EDGAR A/B found no lift; this run tests the same PIT fundamentals on 6m/12m direction targets, where a value hypothesis is actually meaningful. No production file is touched.

## Headline verdict

- **126** (`absolute`): dAUC +0.0032 (block-bootstrap p=0.366 one-sided, 90% CI [-0.0090, +0.0170]); dNet/fold +0.0055 (p=0.090); dAlpha +0.0003 (p=0.340). **INCONCLUSIVE**.
  - absence of evidence: dAUC +0.0032 with 90% CI [-0.0090, +0.0170], block-bootstrap p=0.366; the CI still covers effects of practical size.
- **252** (`absolute`): dAUC -0.0044 (block-bootstrap p=0.644 one-sided, 90% CI [-0.0259, +0.0136]); dNet/fold +0.0151 (p=<0.001); dAlpha -0.0004 (p=0.738). **INCONCLUSIVE**.
  - absence of evidence: dAUC -0.0044 with 90% CI [-0.0259, +0.0136], block-bootstrap p=0.644; the CI still covers effects of practical size. The net-return delta is positive (p=<0.001) but the exposure-adjusted timing alpha is not (dAlpha -0.0004, p=0.738): the money gain is the higher long share, not timing skill.
- **excess126** (`excess`): dAUC -0.0076 (block-bootstrap p=0.782 one-sided, 90% CI [-0.0263, +0.0099]); dNet/fold -0.0155 (p=0.998); dAlpha -0.0001 (p=0.542). **INCONCLUSIVE**.
  - absence of evidence: dAUC -0.0076 with 90% CI [-0.0263, +0.0099], block-bootstrap p=0.782; the CI still covers effects of practical size.
- **excess252** (`excess`): dAUC +0.0129 (block-bootstrap p=0.264 one-sided, 90% CI [-0.0179, +0.0402]); dNet/fold -0.0049 (p=0.914); dAlpha +0.0002 (p=0.398). **INCONCLUSIVE**.
  - absence of evidence: dAUC +0.0129 with 90% CI [-0.0179, +0.0402], block-bootstrap p=0.264; the CI still covers effects of practical size.

## Why this experiment

- The 5-day result said the 5-day tree does not improve with slow fundamental ratios; its limitations section explicitly notes this is not evidence against value investing at longer horizons.
- A 126d/252d label is the horizon at which a fundamental ratio can plausibly change the direction of the outcome, so the same A/B protocol is repeated with embargo = horizon and a hold-for-horizon money metric.
- The question is narrow: does adding the EDGAR fundamental block to the 36-column contract change OOS AUC / net return at long horizons, by more than the noise of a handful of independent windows?

## Data and protocol

- Tickers: AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA; interim frames `data/interim/features_<T>_ml_ready.csv`.
- EDGAR fundamentals: cached `data/raw/edgar_<T>.csv`, point-in-time (effective = filed + 1 day), merged with `merge_asof(direction='backward')` by importing the prior experiment's own helpers (no re-fetch, no duplicated merge logic).
- Feature arms: **contract-only** = `available_feature_cols(df)` (36 columns); **contract+EDGAR** = the same 36 + `fund_earnings_yield`, `fund_book_to_price`, `fund_debt_ratio`, `fund_net_margin`, `fund_revenue_growth_yoy`, `fund_available`.
- Folds: train=500 / test=63 / step=63 rows, **embargo = horizon** (126 / 252 / 126 / 252 rows), max_folds=all.
- Model: `RandomForestClassifier(n_estimators=100, class_weight='balanced', random_state=42)`, refit per fold.
- Money: hold each test-row signal for the full horizon, earning that row's h-day forward return; 15 bps round-trip charged on 0→1 entries. `net` is the per-signal mean, not a compounded curve (h-day labels overlap, so compounding would be fiction). `alpha` is the exposure-adjusted timing component: `(position - fold exposure) * h-day return - cost`.
- Significance: circular block bootstrap over the OOS rows with block = horizon rows (primary; the exact overlap length of h-day labels), over folds with block = horizon/step (126: 2, 252: 4, excess126: 2, excess252: 4 folds) as a secondary check, plus a conservative fold block = max(horizon, train)/step (8 folds) that also accounts for overlapping train windows. Naive paired t is reported as a reference only.

## Base rates (share of positive labels)

| arm | ticker | rows | base rate |
|---|---|---|---|
| 126 | AAPL | 4313 | 0.781 |
| 126 | AMZN | 4312 | 0.748 |
| 126 | GOOGL | 4313 | 0.756 |
| 126 | META | 2958 | 0.778 |
| 126 | MSFT | 4313 | 0.753 |
| 126 | NVDA | 4313 | 0.765 |
| 126 | TSLA | 3435 | 0.629 |
| 252 | AAPL | 4187 | 0.840 |
| 252 | AMZN | 4186 | 0.864 |
| 252 | GOOGL | 4187 | 0.833 |
| 252 | META | 2832 | 0.810 |
| 252 | MSFT | 4187 | 0.850 |
| 252 | NVDA | 4187 | 0.790 |
| 252 | TSLA | 3309 | 0.685 |
| excess126 | AAPL | 4313 | 0.432 |
| excess126 | AMZN | 4312 | 0.447 |
| excess126 | GOOGL | 4313 | 0.298 |
| excess126 | META | 2958 | 0.404 |
| excess126 | MSFT | 4313 | 0.338 |
| excess126 | NVDA | 4313 | 0.558 |
| excess126 | TSLA | 3435 | 0.521 |
| excess252 | AAPL | 4187 | 0.439 |
| excess252 | AMZN | 4186 | 0.367 |
| excess252 | GOOGL | 4187 | 0.227 |
| excess252 | META | 2832 | 0.377 |
| excess252 | MSFT | 4187 | 0.265 |
| excess252 | NVDA | 4187 | 0.593 |
| excess252 | TSLA | 3309 | 0.467 |

## Fold geometry

| arm | ticker | usable rows | first test | last test | folds | effective windows (h) | effective windows (train) | test rows with fundamentals |
|---|---|---|---|---|---|---|---|---|
| 126 | AAPL | 4313 | 2011-01-26 | 2025-08-06 | 58 | 29.0 | 7.3 | 3654/3654 |
| 126 | AMZN | 4312 | 2011-01-27 | 2025-08-07 | 58 | 29.0 | 7.3 | 3654/3654 |
| 126 | GOOGL | 4313 | 2011-01-26 | 2025-08-06 | 58 | 29.0 | 7.3 | 2455/3654 |
| 126 | META | 2958 | 2016-06-15 | 2025-09-22 | 37 | 18.5 | 4.7 | 2331/2331 |
| 126 | MSFT | 4313 | 2011-01-26 | 2025-08-06 | 58 | 29.0 | 7.3 | 3654/3654 |
| 126 | NVDA | 4313 | 2011-01-26 | 2025-08-06 | 58 | 29.0 | 7.3 | 3654/3654 |
| 126 | TSLA | 3435 | 2014-07-24 | 2025-07-31 | 44 | 22.0 | 5.5 | 2772/2772 |
| 252 | AAPL | 4187 | 2011-07-27 | 2025-02-04 | 54 | 13.5 | 6.8 | 3402/3402 |
| 252 | AMZN | 4186 | 2011-07-28 | 2025-02-05 | 54 | 13.5 | 6.8 | 3402/3402 |
| 252 | GOOGL | 4187 | 2011-07-27 | 2025-02-04 | 54 | 13.5 | 6.8 | 2329/3402 |
| 252 | META | 2832 | 2016-12-13 | 2025-03-21 | 33 | 8.2 | 4.2 | 2079/2079 |
| 252 | MSFT | 4187 | 2011-07-27 | 2025-02-04 | 54 | 13.5 | 6.8 | 3402/3402 |
| 252 | NVDA | 4187 | 2011-07-27 | 2025-02-04 | 54 | 13.5 | 6.8 | 3402/3402 |
| 252 | TSLA | 3309 | 2015-01-23 | 2025-01-29 | 40 | 10.0 | 5.0 | 2520/2520 |
| excess126 | AAPL | 4313 | 2011-01-26 | 2025-08-06 | 58 | 29.0 | 7.3 | 3654/3654 |
| excess126 | AMZN | 4312 | 2011-01-27 | 2025-08-07 | 58 | 29.0 | 7.3 | 3654/3654 |
| excess126 | GOOGL | 4313 | 2011-01-26 | 2025-08-06 | 58 | 29.0 | 7.3 | 2455/3654 |
| excess126 | META | 2958 | 2016-06-15 | 2025-09-22 | 37 | 18.5 | 4.7 | 2331/2331 |
| excess126 | MSFT | 4313 | 2011-01-26 | 2025-08-06 | 58 | 29.0 | 7.3 | 3654/3654 |
| excess126 | NVDA | 4313 | 2011-01-26 | 2025-08-06 | 58 | 29.0 | 7.3 | 3654/3654 |
| excess126 | TSLA | 3435 | 2014-07-24 | 2025-07-31 | 44 | 22.0 | 5.5 | 2772/2772 |
| excess252 | AAPL | 4187 | 2011-07-27 | 2025-02-04 | 54 | 13.5 | 6.8 | 3402/3402 |
| excess252 | AMZN | 4186 | 2011-07-28 | 2025-02-05 | 54 | 13.5 | 6.8 | 3402/3402 |
| excess252 | GOOGL | 4187 | 2011-07-27 | 2025-02-04 | 54 | 13.5 | 6.8 | 2329/3402 |
| excess252 | META | 2832 | 2016-12-13 | 2025-03-21 | 33 | 8.2 | 4.2 | 2079/2079 |
| excess252 | MSFT | 4187 | 2011-07-27 | 2025-02-04 | 54 | 13.5 | 6.8 | 3402/3402 |
| excess252 | NVDA | 4187 | 2011-07-27 | 2025-02-04 | 54 | 13.5 | 6.8 | 3402/3402 |
| excess252 | TSLA | 3309 | 2015-01-23 | 2025-01-29 | 40 | 10.0 | 5.0 | 2520/2520 |

`effective windows (h)` = folds × step / horizon: the number of non-overlapping h-day label windows in the history. `(train)` uses train=500 instead of the horizon and is the more conservative notion, because consecutive folds also share 437/500 training rows.

## Results per arm (fundamentals vs contract-only)

### 126 (absolute target, horizon 126d)

| ticker | folds | base rate | AUC base | AUC fund | dAUC mean±std | acc base | acc fund | dAcc | balAcc base | balAcc fund | dBalAcc | net base | net fund | dNet mean±std | alpha base | alpha fund | dAlpha | pos base | pos fund |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 58 | 0.755 | 0.5198 | 0.4873 | -0.0325±0.1594 | 0.4956 | 0.5920 | +0.0963 | 0.7618 | 0.7637 | +0.0019 | +0.0753 | +0.0985 | +0.0232±0.0629 | +0.0017 | +0.0018 | +0.0001 | 0.6645 | 0.7756 |
| AMZN | 58 | 0.736 | 0.5966 | 0.6487 | +0.0521±0.2032 | 0.5112 | 0.5159 | +0.0047 | 0.7072 | 0.7040 | -0.0032 | +0.0714 | +0.0723 | +0.0009±0.0303 | +0.0016 | +0.0014 | -0.0001 | 0.6801 | 0.6979 |
| GOOGL | 58 | 0.777 | 0.6065 | 0.5806 | -0.0259±0.1488 | 0.6032 | 0.6125 | +0.0093 | 0.7504 | 0.7394 | -0.0110 | +0.0925 | +0.0940 | +0.0015±0.0089 | +0.0005 | +0.0005 | -0.0000 | 0.7291 | 0.7466 |
| META | 37 | 0.725 | 0.5412 | 0.5600 | +0.0188±0.2759 | 0.4959 | 0.5461 | +0.0502 | 0.7226 | 0.7296 | +0.0070 | +0.0646 | +0.0818 | +0.0172±0.0680 | +0.0022 | +0.0036 | +0.0014 | 0.7186 | 0.7816 |
| MSFT | 58 | 0.793 | 0.5749 | 0.5752 | +0.0003±0.1353 | 0.6658 | 0.6461 | -0.0197 | 0.7736 | 0.7814 | +0.0078 | +0.1027 | +0.0987 | -0.0040±0.0303 | +0.0005 | +0.0009 | +0.0004 | 0.7830 | 0.7808 |
| NVDA | 58 | 0.773 | 0.4734 | 0.5257 | +0.0522±0.1933 | 0.5761 | 0.5577 | -0.0183 | 0.7296 | 0.7274 | -0.0022 | +0.2177 | +0.2055 | -0.0122±0.0705 | +0.0011 | +0.0026 | +0.0015 | 0.7025 | 0.6585 |
| TSLA | 44 | 0.580 | 0.6330 | 0.6804 | +0.0474±0.1804 | 0.5260 | 0.5545 | +0.0285 | 0.5730 | 0.5836 | +0.0106 | +0.1389 | +0.1506 | +0.0118±0.1469 | +0.0128 | +0.0118 | -0.0010 | 0.6411 | 0.6688 |
| **POOLED** | 371 | 0.740 | 0.5679 | 0.5849 | +0.0171±0.1857 | 0.5577 | 0.5774 | +0.0197 | 0.7220 | 0.7229 | +0.0009 | +0.1104 | +0.1150 | +0.0046±0.0690 | +0.0026 | +0.0029 | +0.0003 | 0.7041 | 0.7293 |

Base rate is the share of positive h-day labels; accuracy must be read against it (majority-class accuracy = max(rate, 1-rate)), balanced accuracy = (TPR+TNR)/2 is threshold-bound but base-rate free. Folds with a finite AUC: 157/371 (single-class test spans have no AUC, never an invented one).
`alpha` = timing alpha: mean of `(position - fold exposure) * h-day return - cost`, i.e. the return of the position relative to a constant exposure of the same size. In a sample with positive drift, dNet alone rewards being long more often; dAlpha is the part that needs timing skill.

Naive paired t (reference only, treats overlapping folds as independent): dAUC t=+1.1515 p=0.251; dNet t=+1.2758 p=0.203.
Buy-and-hold h-day mean over the same test rows: +0.1756 (the always-long benchmark the net numbers should be judged against).

### 252 (absolute target, horizon 252d)

| ticker | folds | base rate | AUC base | AUC fund | dAUC mean±std | acc base | acc fund | dAcc | balAcc base | balAcc fund | dBalAcc | net base | net fund | dNet mean±std | alpha base | alpha fund | dAlpha | pos base | pos fund |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 54 | 0.809 | 0.5211 | 0.4771 | -0.0440±0.1645 | 0.5750 | 0.6190 | +0.0441 | 0.8004 | 0.7999 | -0.0006 | +0.1874 | +0.2013 | +0.0139±0.0472 | +0.0031 | +0.0030 | -0.0001 | 0.6214 | 0.6978 |
| AMZN | 54 | 0.850 | 0.5149 | 0.5068 | -0.0081±0.2118 | 0.7016 | 0.7196 | +0.0179 | 0.7909 | 0.7870 | -0.0039 | +0.2463 | +0.2579 | +0.0116±0.0613 | +0.0021 | +0.0019 | -0.0003 | 0.8354 | 0.8580 |
| GOOGL | 54 | 0.832 | 0.5627 | 0.5554 | -0.0073±0.2028 | 0.6170 | 0.6652 | +0.0482 | 0.8247 | 0.8233 | -0.0014 | +0.1747 | +0.1892 | +0.0145±0.0414 | +0.0029 | +0.0012 | -0.0016 | 0.7387 | 0.7922 |
| META | 33 | 0.742 | 0.5502 | 0.5368 | -0.0134±0.1121 | 0.4781 | 0.5219 | +0.0438 | 0.7114 | 0.7147 | +0.0033 | +0.1951 | +0.2213 | +0.0263±0.0801 | +0.0035 | +0.0021 | -0.0014 | 0.6729 | 0.7359 |
| MSFT | 54 | 0.897 | 0.6041 | 0.6961 | +0.0920±0.1272 | 0.7172 | 0.7693 | +0.0520 | 0.9133 | 0.9093 | -0.0040 | +0.2214 | +0.2292 | +0.0078±0.0356 | +0.0018 | +0.0019 | +0.0002 | 0.7481 | 0.8136 |
| NVDA | 54 | 0.825 | 0.6378 | 0.6909 | +0.0531±0.1896 | 0.4709 | 0.4788 | +0.0079 | 0.8271 | 0.8345 | +0.0074 | +0.4430 | +0.4428 | -0.0002±0.0631 | +0.0041 | +0.0036 | -0.0005 | 0.6399 | 0.6337 |
| TSLA | 40 | 0.628 | 0.5871 | 0.6679 | +0.0809±0.1829 | 0.4885 | 0.5024 | +0.0139 | 0.6491 | 0.6334 | -0.0157 | +0.4085 | +0.4405 | +0.0319±0.1575 | +0.0068 | +0.0074 | +0.0006 | 0.6492 | 0.7433 |
| **POOLED** | 343 | 0.808 | 0.5634 | 0.5839 | +0.0205±0.1784 | 0.5881 | 0.6208 | +0.0326 | 0.7985 | 0.7966 | -0.0019 | +0.2668 | +0.2805 | +0.0137±0.0743 | +0.0033 | +0.0029 | -0.0004 | 0.7046 | 0.7550 |

Base rate is the share of positive h-day labels; accuracy must be read against it (majority-class accuracy = max(rate, 1-rate)), balanced accuracy = (TPR+TNR)/2 is threshold-bound but base-rate free. Folds with a finite AUC: 90/343 (single-class test spans have no AUC, never an invented one).
`alpha` = timing alpha: mean of `(position - fold exposure) * h-day return - cost`, i.e. the return of the position relative to a constant exposure of the same size. In a sample with positive drift, dNet alone rewards being long more often; dAlpha is the part that needs timing skill.

Naive paired t (reference only, treats overlapping folds as independent): dAUC t=+1.0895 p=0.279; dNet t=+3.4236 p=<0.001.
Buy-and-hold h-day mean over the same test rows: +0.4153 (the always-long benchmark the net numbers should be judged against).

### excess126 (excess target, horizon 126d)

| ticker | folds | base rate | AUC base | AUC fund | dAUC mean±std | acc base | acc fund | dAcc | balAcc base | balAcc fund | dBalAcc | net base | net fund | dNet mean±std | alpha base | alpha fund | dAlpha | pos base | pos fund |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 58 | 0.390 | 0.4954 | 0.5330 | +0.0376±0.2216 | 0.4540 | 0.4702 | +0.0161 | 0.4415 | 0.4260 | -0.0155 | +0.0661 | +0.0678 | +0.0017±0.0399 | -0.0001 | +0.0003 | +0.0004 | 0.4485 | 0.4499 |
| AMZN | 58 | 0.401 | 0.5187 | 0.4806 | -0.0381±0.1670 | 0.5057 | 0.5167 | +0.0109 | 0.4096 | 0.4108 | +0.0012 | +0.0631 | +0.0524 | -0.0106±0.0578 | +0.0019 | +0.0022 | +0.0004 | 0.3952 | 0.3410 |
| GOOGL | 58 | 0.317 | 0.4247 | 0.4499 | +0.0252±0.1721 | 0.5099 | 0.5337 | +0.0238 | 0.3197 | 0.3370 | +0.0173 | +0.0285 | +0.0247 | -0.0038±0.0197 | +0.0009 | +0.0009 | +0.0001 | 0.1965 | 0.1689 |
| META | 37 | 0.357 | 0.4160 | 0.4900 | +0.0740±0.2899 | 0.4968 | 0.5075 | +0.0107 | 0.3779 | 0.3826 | +0.0046 | +0.0116 | +0.0057 | -0.0059±0.0369 | +0.0014 | +0.0022 | +0.0009 | 0.2209 | 0.2059 |
| MSFT | 58 | 0.388 | 0.4896 | 0.4307 | -0.0589±0.1937 | 0.5542 | 0.5610 | +0.0068 | 0.3691 | 0.3767 | +0.0076 | +0.0449 | +0.0467 | +0.0019±0.0113 | -0.0005 | -0.0007 | -0.0002 | 0.2901 | 0.2904 |
| NVDA | 58 | 0.569 | 0.5354 | 0.5198 | -0.0157±0.1675 | 0.5553 | 0.5036 | -0.0517 | 0.5728 | 0.5851 | +0.0123 | +0.1509 | +0.1023 | -0.0486±0.1532 | +0.0050 | +0.0028 | -0.0022 | 0.4940 | 0.4247 |
| TSLA | 44 | 0.469 | 0.6356 | 0.6432 | +0.0076±0.2047 | 0.5238 | 0.5119 | -0.0119 | 0.4434 | 0.4599 | +0.0165 | +0.1571 | +0.1137 | -0.0434±0.2884 | +0.0078 | +0.0075 | -0.0003 | 0.4167 | 0.4019 |
| **POOLED** | 371 | 0.414 | 0.5032 | 0.5023 | -0.0010±0.1977 | 0.5149 | 0.5155 | +0.0006 | 0.4206 | 0.4266 | +0.0060 | +0.0750 | +0.0600 | -0.0150±0.1210 | +0.0022 | +0.0020 | -0.0002 | 0.3567 | 0.3300 |

Base rate is the share of positive h-day labels; accuracy must be read against it (majority-class accuracy = max(rate, 1-rate)), balanced accuracy = (TPR+TNR)/2 is threshold-bound but base-rate free. Folds with a finite AUC: 172/371 (single-class test spans have no AUC, never an invented one).
`alpha` = timing alpha: mean of `(position - fold exposure) * h-day return - cost`, i.e. the return of the position relative to a constant exposure of the same size. In a sample with positive drift, dNet alone rewards being long more often; dAlpha is the part that needs timing skill.

Naive paired t (reference only, treats overlapping folds as independent): dAUC t=-0.0640 p=0.949; dNet t=-2.3922 p=0.017.
Buy-and-hold h-day mean over the same test rows: +0.1756 (the always-long benchmark the net numbers should be judged against).

### excess252 (excess target, horizon 252d)

| ticker | folds | base rate | AUC base | AUC fund | dAUC mean±std | acc base | acc fund | dAcc | balAcc base | balAcc fund | dBalAcc | net base | net fund | dNet mean±std | alpha base | alpha fund | dAlpha | pos base | pos fund |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 54 | 0.333 | 0.5720 | 0.6126 | +0.0406±0.1769 | 0.3810 | 0.3933 | +0.0123 | 0.3430 | 0.3467 | +0.0036 | +0.1324 | +0.1188 | -0.0136±0.0607 | -0.0020 | -0.0011 | +0.0009 | 0.4292 | 0.4009 |
| AMZN | 54 | 0.284 | 0.5407 | 0.4509 | -0.0898±0.2312 | 0.4985 | 0.5356 | +0.0370 | 0.3148 | 0.3161 | +0.0013 | +0.0755 | +0.0630 | -0.0126±0.0584 | -0.0001 | -0.0001 | +0.0000 | 0.3448 | 0.3042 |
| GOOGL | 54 | 0.260 | 0.5789 | 0.5091 | -0.0698±0.1826 | 0.6049 | 0.6196 | +0.0147 | 0.2651 | 0.2491 | -0.0160 | +0.0675 | +0.0588 | -0.0087±0.0793 | +0.0023 | +0.0009 | -0.0013 | 0.2966 | 0.2307 |
| META | 33 | 0.375 | 0.5604 | 0.6407 | +0.0804±0.1797 | 0.7196 | 0.7177 | -0.0019 | 0.3788 | 0.3788 | +0.0000 | +0.1441 | +0.1514 | +0.0073±0.0519 | +0.0004 | +0.0038 | +0.0034 | 0.1477 | 0.1496 |
| MSFT | 54 | 0.287 | 0.4549 | 0.4554 | +0.0006±0.1671 | 0.5317 | 0.5432 | +0.0115 | 0.3098 | 0.3056 | -0.0042 | +0.1132 | +0.1106 | -0.0026±0.0383 | +0.0001 | -0.0005 | -0.0006 | 0.3530 | 0.3304 |
| NVDA | 54 | 0.642 | 0.5242 | 0.5027 | -0.0214±0.1629 | 0.5805 | 0.5902 | +0.0097 | 0.6174 | 0.6087 | -0.0087 | +0.4511 | +0.4485 | -0.0027±0.0398 | +0.0021 | -0.0003 | -0.0024 | 0.5885 | 0.5947 |
| TSLA | 40 | 0.406 | 0.5739 | 0.5992 | +0.0253±0.1920 | 0.3754 | 0.3881 | +0.0127 | 0.4088 | 0.4115 | +0.0027 | +0.0075 | +0.0064 | -0.0011±0.0567 | +0.0016 | +0.0033 | +0.0017 | 0.3306 | 0.3496 |
| **POOLED** | 343 | 0.368 | 0.5437 | 0.5303 | -0.0135±0.1856 | 0.5218 | 0.5365 | +0.0147 | 0.3754 | 0.3719 | -0.0035 | +0.1470 | +0.1412 | -0.0058±0.0566 | +0.0006 | +0.0006 | -0.0000 | 0.3695 | 0.3481 |

Base rate is the share of positive h-day labels; accuracy must be read against it (majority-class accuracy = max(rate, 1-rate)), balanced accuracy = (TPR+TNR)/2 is threshold-bound but base-rate free. Folds with a finite AUC: 101/343 (single-class test spans have no AUC, never an invented one).
`alpha` = timing alpha: mean of `(position - fold exposure) * h-day return - cost`, i.e. the return of the position relative to a constant exposure of the same size. In a sample with positive drift, dNet alone rewards being long more often; dAlpha is the part that needs timing skill.

Naive paired t (reference only, treats overlapping folds as independent): dAUC t=-0.7289 p=0.468; dNet t=-1.8849 p=0.060.
Buy-and-hold h-day mean over the same test rows: +0.4153 (the always-long benchmark the net numbers should be judged against).

## Pooled out-of-sample AUC (all concatenated test rows)

Per-fold AUC is undefined in most folds (a 63-row test span of an h-day label is usually single-class), so AUC is also computed on the whole concatenated OOS series per ticker -- the honest way to use every test row without inventing bars. The row-block bootstrap below resamples this series in blocks of h rows.

| arm | ticker | OOS rows | base rate | AUC base | AUC fund | dAUC | net base | net fund | dNet | alpha base | alpha fund | dAlpha |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 126 | AAPL | 3654 | 0.755 | 0.2870 | 0.3284 | +0.0414 | +0.0753 | +0.0985 | +0.0232 | +0.0017 | +0.0018 | +0.0001 |
| 126 | AMZN | 3654 | 0.736 | 0.3925 | 0.3773 | -0.0152 | +0.0714 | +0.0723 | +0.0009 | +0.0016 | +0.0014 | -0.0001 |
| 126 | GOOGL | 3654 | 0.777 | 0.3719 | 0.3995 | +0.0276 | +0.0925 | +0.0940 | +0.0015 | +0.0005 | +0.0005 | -0.0000 |
| 126 | META | 2331 | 0.725 | 0.3209 | 0.3074 | -0.0134 | +0.0646 | +0.0818 | +0.0172 | +0.0022 | +0.0036 | +0.0014 |
| 126 | MSFT | 3654 | 0.793 | 0.4649 | 0.4618 | -0.0031 | +0.1027 | +0.0987 | -0.0040 | +0.0005 | +0.0009 | +0.0004 |
| 126 | NVDA | 3654 | 0.773 | 0.4799 | 0.4637 | -0.0162 | +0.2177 | +0.2055 | -0.0122 | +0.0011 | +0.0026 | +0.0015 |
| 126 | TSLA | 2772 | 0.580 | 0.4872 | 0.4885 | +0.0013 | +0.1389 | +0.1506 | +0.0118 | +0.0128 | +0.0118 | -0.0010 |
| 252 | AAPL | 3402 | 0.809 | 0.3898 | 0.3811 | -0.0087 | +0.1874 | +0.2013 | +0.0139 | +0.0031 | +0.0030 | -0.0001 |
| 252 | AMZN | 3402 | 0.850 | 0.4031 | 0.3411 | -0.0620 | +0.2463 | +0.2579 | +0.0116 | +0.0021 | +0.0019 | -0.0003 |
| 252 | GOOGL | 3402 | 0.832 | 0.2578 | 0.3238 | +0.0660 | +0.1747 | +0.1892 | +0.0145 | +0.0029 | +0.0012 | -0.0016 |
| 252 | META | 2079 | 0.742 | 0.2802 | 0.3016 | +0.0214 | +0.1951 | +0.2213 | +0.0263 | +0.0035 | +0.0021 | -0.0014 |
| 252 | MSFT | 3402 | 0.897 | 0.4736 | 0.4689 | -0.0047 | +0.2214 | +0.2292 | +0.0078 | +0.0018 | +0.0019 | +0.0002 |
| 252 | NVDA | 3402 | 0.825 | 0.2867 | 0.2581 | -0.0286 | +0.4430 | +0.4428 | -0.0002 | +0.0041 | +0.0036 | -0.0005 |
| 252 | TSLA | 2520 | 0.628 | 0.3740 | 0.3596 | -0.0144 | +0.4085 | +0.4405 | +0.0319 | +0.0068 | +0.0074 | +0.0006 |
| excess126 | AAPL | 3654 | 0.390 | 0.4180 | 0.4395 | +0.0215 | +0.0661 | +0.0678 | +0.0017 | -0.0001 | +0.0003 | +0.0004 |
| excess126 | AMZN | 3654 | 0.401 | 0.4427 | 0.4307 | -0.0120 | +0.0631 | +0.0524 | -0.0106 | +0.0019 | +0.0022 | +0.0004 |
| excess126 | GOOGL | 3654 | 0.317 | 0.3513 | 0.3633 | +0.0120 | +0.0285 | +0.0247 | -0.0038 | +0.0009 | +0.0009 | +0.0001 |
| excess126 | META | 2331 | 0.357 | 0.3608 | 0.3380 | -0.0227 | +0.0116 | +0.0057 | -0.0059 | +0.0014 | +0.0022 | +0.0009 |
| excess126 | MSFT | 3654 | 0.388 | 0.4305 | 0.4033 | -0.0273 | +0.0449 | +0.0467 | +0.0019 | -0.0005 | -0.0007 | -0.0002 |
| excess126 | NVDA | 3654 | 0.569 | 0.5613 | 0.5503 | -0.0110 | +0.1509 | +0.1023 | -0.0486 | +0.0050 | +0.0028 | -0.0022 |
| excess126 | TSLA | 2772 | 0.469 | 0.5072 | 0.4933 | -0.0139 | +0.1571 | +0.1137 | -0.0434 | +0.0078 | +0.0075 | -0.0003 |
| excess252 | AAPL | 3402 | 0.333 | 0.2909 | 0.2973 | +0.0064 | +0.1324 | +0.1188 | -0.0136 | -0.0020 | -0.0011 | +0.0009 |
| excess252 | AMZN | 3402 | 0.284 | 0.4467 | 0.4171 | -0.0296 | +0.0755 | +0.0630 | -0.0126 | -0.0001 | -0.0001 | +0.0000 |
| excess252 | GOOGL | 3402 | 0.260 | 0.5173 | 0.4582 | -0.0590 | +0.0675 | +0.0588 | -0.0087 | +0.0023 | +0.0009 | -0.0013 |
| excess252 | META | 2079 | 0.375 | 0.5565 | 0.6704 | +0.1139 | +0.1441 | +0.1514 | +0.0073 | +0.0004 | +0.0038 | +0.0034 |
| excess252 | MSFT | 3402 | 0.287 | 0.3256 | 0.4122 | +0.0867 | +0.1132 | +0.1106 | -0.0026 | +0.0001 | -0.0005 | -0.0006 |
| excess252 | NVDA | 3402 | 0.642 | 0.5210 | 0.5157 | -0.0053 | +0.4511 | +0.4485 | -0.0027 | +0.0021 | -0.0003 | -0.0024 |
| excess252 | TSLA | 2520 | 0.406 | 0.4369 | 0.4139 | -0.0230 | +0.0075 | +0.0064 | -0.0011 | +0.0016 | +0.0033 | +0.0017 |

Read the **delta**, not the AUC level: each fold is a separately fitted model with its own score scale, so pooling probabilities across folds mixes calibrations and the pooled level can sit far below 0.5 even when the within-fold AUC is ~0.55. The paired delta between feature arms is unaffected by that shared distortion, which is why the row bootstrap tests it. The correlation below is a partial diagnostic (fold mean probability vs fold base rate): a negative value means the model tends to be more bullish in folds with lower h-day returns, one contributor to the low pooled level.

| arm | corr(fold mean proba, fold base rate) contract | corr(...) fundamentals |
|---|---|---|
| 126 | -0.1711 | -0.1601 |
| 252 | -0.1755 | -0.1988 |
| excess126 | -0.0457 | -0.0548 |
| excess252 | -0.0187 | -0.0018 |

## Paired-delta significance (block bootstrap)

Primary = **row** blocks of exactly h OOS rows (the label-overlap length, as requested); secondary = **fold** blocks (h/step folds) with a conservative variant of max(h, train)/step folds for the overlap of the train windows as well. `MDE` = 1.645 × bootstrap SE: the smallest positive effect this design could detect at 95% one-sided. If the MDE is several times +0.005, a null result is absence of evidence, not evidence of absence.

| arm | unit | metric | pooled mean | naive t p | p one-sided | p two-sided | 90% CI | MDE |
|---|---|---|---|---|---|---|---|---|
| 126 | row (block=h) | auc | +0.0032 | — | 0.366 | 0.732 | [-0.0090, +0.0170] | 0.0138 |
| 126 | row (block=h) | strategy_return_net | +0.0055 | — | 0.090 | 0.180 | [-0.0009, +0.0119] | 0.0066 |
| 126 | row (block=h) | timing_alpha | +0.0003 | — | 0.340 | 0.680 | [-0.0013, +0.0015] | 0.0014 |
| 126 | fold (block=h/step) | auc | +0.0161 | 0.251 | 0.142 | 0.285 | [-0.0093, +0.0430] | 0.0190 |
| 126 | fold (block=h/step) | strategy_return_net | +0.0055 | 0.203 | 0.090 | 0.180 | [-0.0012, +0.0124] | 0.0063 |
| 126 | fold (block=h/step) | timing_alpha | +0.0003 | 0.641 | 0.298 | 0.597 | [-0.0011, +0.0015] | 0.0012 |
| 252 | row (block=h) | auc | -0.0044 | — | 0.644 | 0.712 | [-0.0259, +0.0136] | 0.0204 |
| 252 | row (block=h) | strategy_return_net | +0.0151 | — | <0.001 | <0.001 | [+0.0079, +0.0233] | 0.0079 |
| 252 | row (block=h) | timing_alpha | -0.0004 | — | 0.738 | 0.524 | [-0.0017, +0.0008] | 0.0013 |
| 252 | fold (block=h/step) | auc | +0.0219 | 0.279 | 0.067 | 0.133 | [-0.0017, +0.0466] | 0.0169 |
| 252 | fold (block=h/step) | strategy_return_net | +0.0151 | <0.001 | <0.001 | <0.001 | [+0.0076, +0.0237] | 0.0079 |
| 252 | fold (block=h/step) | timing_alpha | -0.0004 | 0.224 | 0.875 | 0.250 | [-0.0011, +0.0002] | 0.0006 |
| excess126 | row (block=h) | auc | -0.0076 | — | 0.782 | 0.436 | [-0.0263, +0.0099] | 0.0181 |
| excess126 | row (block=h) | strategy_return_net | -0.0155 | — | 0.998 | 0.004 | [-0.0278, -0.0059] | 0.0110 |
| excess126 | row (block=h) | timing_alpha | -0.0001 | — | 0.542 | 0.916 | [-0.0014, +0.0011] | 0.0012 |
| excess126 | fold (block=h/step) | auc | +0.0045 | 0.949 | 0.380 | 0.760 | [-0.0229, +0.0309] | 0.0192 |
| excess126 | fold (block=h/step) | strategy_return_net | -0.0155 | 0.017 | 0.999 | 0.002 | [-0.0279, -0.0051] | 0.0118 |
| excess126 | fold (block=h/step) | timing_alpha | -0.0001 | 0.641 | 0.632 | 0.735 | [-0.0007, +0.0005] | 0.0005 |
| excess252 | row (block=h) | auc | +0.0129 | — | 0.264 | 0.528 | [-0.0179, +0.0402] | 0.0287 |
| excess252 | row (block=h) | strategy_return_net | -0.0049 | — | 0.914 | 0.172 | [-0.0110, +0.0011] | 0.0060 |
| excess252 | row (block=h) | timing_alpha | +0.0002 | — | 0.398 | 0.796 | [-0.0012, +0.0017] | 0.0015 |
| excess252 | fold (block=h/step) | auc | -0.0049 | 0.468 | 0.614 | 0.773 | [-0.0341, +0.0231] | 0.0229 |
| excess252 | fold (block=h/step) | strategy_return_net | -0.0049 | 0.060 | 0.920 | 0.160 | [-0.0107, +0.0008] | 0.0060 |
| excess252 | fold (block=h/step) | timing_alpha | +0.0002 | 0.973 | 0.369 | 0.738 | [-0.0007, +0.0013] | 0.0009 |

## Coverage sensitivity

Deltas restricted to folds whose test span actually contains fundamental data (the fundamentals cannot move a model when no filing exists in the test span).

| arm | folds with fundamentals | dAUC (covered) | dNet (covered) | dAUC (all) | dNet (all) | finite-AUC folds | dAUC (finite AUC) | dNet (finite AUC) |
|---|---|---|---|---|---|---|---|---|
| 126 | 352/371 | +0.0186 | +0.0049 | +0.0171 | +0.0046 | 157 | +0.0171 | +0.0018 |
| 252 | 326/343 | +0.0176 | +0.0140 | +0.0205 | +0.0137 | 90 | +0.0205 | +0.0030 |
| excess126 | 352/371 | -0.0027 | -0.0158 | -0.0010 | -0.0150 | 172 | -0.0010 | -0.0050 |
| excess252 | 326/343 | -0.0093 | -0.0061 | -0.0135 | -0.0058 | 101 | -0.0135 | -0.0047 |

## Verdict, stated fairly

### 126 (126d)

**Indistinguishable from noise.** absence of evidence: dAUC +0.0032 with 90% CI [-0.0090, +0.0170], block-bootstrap p=0.366; the CI still covers effects of practical size.

This is *absence of evidence*, not evidence of absence: with ~26 non-overlapping h-day label windows per ticker (~7 once the overlapping train windows are counted), the design simply cannot resolve a small fundamental effect. Equally, the data do not show a value premium either; both readings remain open.

### 252 (252d)

**Indistinguishable from noise.** absence of evidence: dAUC -0.0044 with 90% CI [-0.0259, +0.0136], block-bootstrap p=0.644; the CI still covers effects of practical size. The net-return delta is positive (p=<0.001) but the exposure-adjusted timing alpha is not (dAlpha -0.0004, p=0.738): the money gain is the higher long share, not timing skill.

This is *absence of evidence*, not evidence of absence: with ~12 non-overlapping h-day label windows per ticker (~6 once the overlapping train windows are counted), the design simply cannot resolve a small fundamental effect. Equally, the data do not show a value premium either; both readings remain open.

### excess126 (126d)

**Indistinguishable from noise.** absence of evidence: dAUC -0.0076 with 90% CI [-0.0263, +0.0099], block-bootstrap p=0.782; the CI still covers effects of practical size.

This is *absence of evidence*, not evidence of absence: with ~26 non-overlapping h-day label windows per ticker (~7 once the overlapping train windows are counted), the design simply cannot resolve a small fundamental effect. Equally, the data do not show a value premium either; both readings remain open.

### excess252 (252d)

**Indistinguishable from noise.** absence of evidence: dAUC +0.0129 with 90% CI [-0.0179, +0.0402], block-bootstrap p=0.264; the CI still covers effects of practical size.

This is *absence of evidence*, not evidence of absence: with ~12 non-overlapping h-day label windows per ticker (~6 once the overlapping train windows are counted), the design simply cannot resolve a small fundamental effect. Equally, the data do not show a value premium either; both readings remain open.

## Limitations (honest)

- Only 7 mega-cap US tech names, 2010s-2020s bull market: a value strategy on this panel is not the value universe and the sample is small.
- Long-horizon labels overlap by construction; the block bootstrap mitigates but cannot fully remove the dependence, and the train windows overlap more than the labels do.
- The 500-row train window (~2 years) contains at most 2 annual filings and ~8 quarterly filings, so the fundamental block is nearly constant inside a fold; a longer train window would give it more to learn from but fewer folds.
- Trees are scale-invariant but cannot extrapolate: a fundamental ratio outside the train range is treated as the nearest split. This is a property of RF, not of the data.
- The target is direction (> 0), a coarse summary of a 6-12 month return; a regression or ranking target could extract more, and is a different experiment.
- The cross-sectional excess arm (if run) needs >= 3 tickers per date, so the earliest rows of the panel are dropped there.
- Costs are 15 bps round-trip on entries; with h-day holds the cost is negligible relative to the return scale, so the money deltas are driven by signal quality, not by turnover.

## Execution notes

- Runtime: 572.5s wall clock; folds per ticker/arm are the full geometry (no cap) unless `max_folds` is set (max_folds=all).
- Arms run: 126, 252, excess126, excess252; seed=42; n_estimators=100; bootstrap draws=2000.

## How to reproduce

```bash
uv run python docs/research/long_horizon_fundamentals_ab.py
uv run python docs/research/long_horizon_fundamentals_ab.py --arms 126,252,excess126,excess252
```

## Appendix: per-fold paired deltas

| arm | ticker | fold | test_start | test_end | base rate | AUC base | AUC fund | dAUC | net base | net fund | dNet | test fund rows |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 126 | AAPL | 0 | 2011-01-26 | 2011-04-26 | 1.000 | — | — | — | +0.1216 | +0.1216 | +0.0000 | 63 |
| 126 | AAPL | 1 | 2011-04-27 | 2011-07-26 | 1.000 | — | — | — | +0.1544 | +0.1544 | +0.0000 | 63 |
| 126 | AAPL | 2 | 2011-07-27 | 2011-10-24 | 1.000 | — | — | — | +0.4246 | +0.4246 | +0.0000 | 63 |
| 126 | AAPL | 3 | 2011-10-25 | 2012-01-25 | 1.000 | — | — | — | +0.4563 | +0.4563 | +0.0000 | 63 |
| 126 | AAPL | 4 | 2012-01-26 | 2012-04-25 | 1.000 | — | — | — | +0.1928 | +0.1928 | +0.0000 | 63 |
| 126 | AAPL | 5 | 2012-04-26 | 2012-07-25 | 0.302 | 0.6591 | 0.6477 | -0.0114 | -0.0601 | -0.0601 | +0.0000 | 63 |
| 126 | AAPL | 6 | 2012-07-26 | 2012-10-23 | 0.000 | — | — | — | -0.3163 | -0.3163 | +0.0000 | 63 |
| 126 | AAPL | 7 | 2012-10-24 | 2013-01-28 | 0.032 | 0.5082 | 0.5000 | -0.0082 | -0.1838 | -0.1838 | +0.0000 | 63 |
| 126 | AAPL | 8 | 2013-01-29 | 2013-04-29 | 0.952 | 0.2500 | 0.1278 | -0.1222 | +0.1270 | +0.1270 | +0.0000 | 63 |
| 126 | AAPL | 9 | 2013-04-30 | 2013-07-29 | 1.000 | — | — | — | +0.2677 | +0.2677 | +0.0000 | 63 |
| 126 | AAPL | 10 | 2013-07-30 | 2013-10-25 | 1.000 | — | — | — | +0.1047 | +0.1047 | +0.0000 | 63 |
| 126 | AAPL | 11 | 2013-10-28 | 2014-01-28 | 1.000 | — | — | — | +0.0377 | +0.1901 | +0.1523 | 63 |
| 126 | AAPL | 12 | 2014-01-29 | 2014-04-29 | 1.000 | — | — | — | +0.0425 | +0.3284 | +0.2859 | 63 |
| 126 | AAPL | 13 | 2014-04-30 | 2014-07-29 | 1.000 | — | — | — | +0.0044 | +0.2115 | +0.2071 | 63 |
| 126 | AAPL | 14 | 2014-07-30 | 2014-10-27 | 1.000 | — | — | — | +0.0000 | +0.2745 | +0.2745 | 63 |
| 126 | AAPL | 15 | 2014-10-28 | 2015-01-28 | 1.000 | — | — | — | +0.0000 | +0.1003 | +0.1003 | 63 |
| 126 | AAPL | 16 | 2015-01-29 | 2015-04-29 | 0.063 | 0.2585 | 0.4068 | +0.1483 | -0.0932 | -0.0932 | +0.0000 | 63 |
| 126 | AAPL | 17 | 2015-04-30 | 2015-07-29 | 0.000 | — | — | — | -0.1264 | -0.1264 | +0.0000 | 63 |
| 126 | AAPL | 18 | 2015-07-30 | 2015-10-27 | 0.143 | 0.6574 | 0.7407 | +0.0833 | -0.0845 | -0.0845 | +0.0000 | 63 |
| 126 | AAPL | 19 | 2015-10-28 | 2016-01-28 | 0.175 | 0.9292 | 0.9467 | +0.0175 | +0.0024 | +0.0044 | +0.0020 | 63 |
| 126 | AAPL | 20 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +0.0985 | +0.0985 | +0.0000 | 63 |
| 126 | AAPL | 21 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +0.1978 | +0.1978 | +0.0000 | 63 |
| 126 | AAPL | 22 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +0.1864 | +0.2000 | +0.0136 | 63 |
| 126 | AAPL | 23 | 2016-10-27 | 2017-01-27 | 1.000 | — | — | — | +0.0000 | +0.0698 | +0.0698 | 63 |
| 126 | AAPL | 24 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AAPL | 25 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AAPL | 26 | 2017-07-31 | 2017-10-26 | 0.984 | 0.5403 | 0.1694 | -0.3710 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AAPL | 27 | 2017-10-27 | 2018-01-29 | 1.000 | — | — | — | +0.0299 | +0.0983 | +0.0684 | 63 |
| 126 | AAPL | 28 | 2018-01-30 | 2018-04-30 | 1.000 | — | — | — | +0.2897 | +0.2897 | +0.0000 | 63 |
| 126 | AAPL | 29 | 2018-05-01 | 2018-07-30 | 0.254 | 0.0060 | 0.1456 | +0.1396 | -0.0761 | -0.0761 | +0.0000 | 63 |
| 126 | AAPL | 30 | 2018-07-31 | 2018-10-26 | 0.000 | — | — | — | -0.1426 | -0.1426 | +0.0000 | 63 |
| 126 | AAPL | 31 | 2018-10-29 | 2019-01-30 | 0.762 | 0.4792 | 0.4458 | -0.0333 | +0.1677 | +0.1677 | +0.0000 | 63 |
| 126 | AAPL | 32 | 2019-01-31 | 2019-05-01 | 1.000 | — | — | — | +0.1260 | +0.1260 | +0.0000 | 63 |
| 126 | AAPL | 33 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AAPL | 34 | 2019-08-01 | 2019-10-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AAPL | 35 | 2019-10-30 | 2020-01-30 | 1.000 | — | — | — | +0.0899 | +0.0803 | -0.0096 | 63 |
| 126 | AAPL | 36 | 2020-01-31 | 2020-04-30 | 1.000 | — | — | — | +0.6759 | +0.6759 | +0.0000 | 63 |
| 126 | AAPL | 37 | 2020-05-01 | 2020-07-30 | 1.000 | — | — | — | +0.4572 | +0.4572 | +0.0000 | 63 |
| 126 | AAPL | 38 | 2020-07-31 | 2020-10-28 | 0.889 | 0.2054 | 0.1224 | -0.0829 | +0.1087 | +0.1087 | +0.0000 | 63 |
| 126 | AAPL | 39 | 2020-10-29 | 2021-01-29 | 1.000 | — | — | — | +0.0748 | +0.0748 | +0.0000 | 63 |
| 126 | AAPL | 40 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.1566 | +0.1566 | +0.0000 | 63 |
| 126 | AAPL | 41 | 2021-05-03 | 2021-07-30 | 1.000 | — | — | — | +0.2417 | +0.2417 | +0.0000 | 63 |
| 126 | AAPL | 42 | 2021-08-02 | 2021-10-28 | 1.000 | — | — | — | +0.1402 | +0.1402 | +0.0000 | 63 |
| 126 | AAPL | 43 | 2021-10-29 | 2022-01-28 | 0.127 | 0.7273 | 0.6818 | -0.0455 | -0.1096 | -0.1096 | +0.0000 | 63 |
| 126 | AAPL | 44 | 2022-01-31 | 2022-04-29 | 0.206 | 0.5000 | 0.5400 | +0.0400 | -0.0679 | -0.0679 | +0.0000 | 63 |
| 126 | AAPL | 45 | 2022-05-02 | 2022-08-01 | 0.317 | 0.6395 | 0.4483 | -0.1913 | -0.0361 | -0.0361 | +0.0000 | 63 |
| 126 | AAPL | 46 | 2022-08-02 | 2022-10-28 | 0.524 | 0.9101 | 0.9152 | +0.0051 | +0.0263 | +0.0055 | -0.0208 | 63 |
| 126 | AAPL | 47 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +0.2910 | +0.3201 | +0.0291 | 63 |
| 126 | AAPL | 48 | 2023-02-01 | 2023-05-02 | 0.968 | 0.9262 | 0.8074 | -0.1189 | +0.0050 | +0.0209 | +0.0159 | 63 |
| 126 | AAPL | 49 | 2023-05-03 | 2023-08-02 | 0.698 | 0.2470 | 0.0622 | -0.1848 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AAPL | 50 | 2023-08-03 | 2023-10-31 | 0.365 | 0.7886 | 0.7011 | -0.0875 | +0.0000 | -0.0025 | -0.0025 | 63 |
| 126 | AAPL | 51 | 2023-11-01 | 2024-02-01 | 0.937 | 0.1907 | 0.4534 | +0.2627 | +0.0716 | +0.0973 | +0.0257 | 63 |
| 126 | AAPL | 52 | 2024-02-02 | 2024-05-02 | 1.000 | — | — | — | +0.0256 | +0.1311 | +0.1055 | 63 |
| 126 | AAPL | 53 | 2024-05-03 | 2024-08-02 | 0.937 | 0.4703 | 0.6165 | +0.1462 | +0.0336 | +0.0585 | +0.0248 | 63 |
| 126 | AAPL | 54 | 2024-08-05 | 2024-10-31 | 0.381 | 0.1811 | 0.2676 | +0.0865 | -0.0256 | -0.0256 | +0.0000 | 63 |
| 126 | AAPL | 55 | 2024-11-01 | 2025-02-04 | 0.000 | — | — | — | -0.1294 | -0.1294 | +0.0000 | 63 |
| 126 | AAPL | 56 | 2025-02-05 | 2025-05-06 | 0.746 | 0.8418 | 0.4860 | -0.3557 | +0.1363 | +0.1363 | +0.0000 | 63 |
| 126 | AAPL | 57 | 2025-05-07 | 2025-08-06 | 1.000 | — | — | — | +0.2547 | +0.2585 | +0.0038 | 63 |
| 126 | AMZN | 0 | 2011-01-27 | 2011-04-27 | 0.952 | 0.3028 | 0.6278 | +0.3250 | +0.2279 | +0.2279 | +0.0000 | 63 |
| 126 | AMZN | 1 | 2011-04-28 | 2011-07-27 | 0.413 | 0.7318 | 0.7755 | +0.0437 | -0.0361 | -0.0361 | +0.0000 | 63 |
| 126 | AMZN | 2 | 2011-07-28 | 2011-10-25 | 0.032 | 0.0943 | 0.7541 | +0.6598 | -0.1269 | -0.1269 | +0.0000 | 63 |
| 126 | AMZN | 3 | 2011-10-26 | 2012-01-26 | 1.000 | — | — | — | +0.1533 | +0.1533 | +0.0000 | 63 |
| 126 | AMZN | 4 | 2012-01-27 | 2012-04-26 | 1.000 | — | — | — | +0.2878 | +0.2878 | +0.0000 | 63 |
| 126 | AMZN | 5 | 2012-04-27 | 2012-07-26 | 0.921 | 0.0793 | 0.0914 | +0.0121 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AMZN | 6 | 2012-07-27 | 2012-10-24 | 0.905 | 0.4664 | 0.6901 | +0.2237 | +0.0288 | +0.0759 | +0.0471 | 63 |
| 126 | AMZN | 7 | 2012-10-25 | 2013-01-29 | 1.000 | — | — | — | +0.1129 | +0.1129 | +0.0000 | 63 |
| 126 | AMZN | 8 | 2013-01-30 | 2013-04-30 | 1.000 | — | — | — | +0.1550 | +0.1550 | +0.0000 | 63 |
| 126 | AMZN | 9 | 2013-05-01 | 2013-07-30 | 1.000 | — | — | — | +0.3308 | +0.3390 | +0.0081 | 63 |
| 126 | AMZN | 10 | 2013-07-31 | 2013-10-28 | 0.905 | 0.5906 | 0.4371 | -0.1535 | +0.1437 | +0.1437 | +0.0000 | 63 |
| 126 | AMZN | 11 | 2013-10-29 | 2014-01-29 | 0.000 | — | — | — | -0.1573 | -0.1573 | +0.0000 | 63 |
| 126 | AMZN | 12 | 2014-01-30 | 2014-04-30 | 0.032 | 0.6639 | 0.8074 | +0.1434 | -0.0686 | -0.0686 | +0.0000 | 63 |
| 126 | AMZN | 13 | 2014-05-01 | 2014-07-30 | 0.317 | 0.9052 | 0.7831 | -0.1221 | -0.0350 | -0.0343 | +0.0007 | 63 |
| 126 | AMZN | 14 | 2014-07-31 | 2014-10-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AMZN | 15 | 2014-10-29 | 2015-01-29 | 1.000 | — | — | — | +0.0234 | +0.0000 | -0.0234 | 63 |
| 126 | AMZN | 16 | 2015-01-30 | 2015-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AMZN | 17 | 2015-05-01 | 2015-07-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AMZN | 18 | 2015-07-31 | 2015-10-28 | 0.794 | 0.4192 | 0.8700 | +0.4508 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AMZN | 19 | 2015-10-29 | 2016-01-29 | 1.000 | — | — | — | +0.0502 | +0.0046 | -0.0456 | 63 |
| 126 | AMZN | 20 | 2016-02-01 | 2016-04-29 | 1.000 | — | — | — | +0.3868 | +0.3532 | -0.0336 | 63 |
| 126 | AMZN | 21 | 2016-05-02 | 2016-07-29 | 1.000 | — | — | — | +0.0825 | +0.0319 | -0.0507 | 63 |
| 126 | AMZN | 22 | 2016-08-01 | 2016-10-27 | 1.000 | — | — | — | +0.0915 | +0.0915 | +0.0000 | 63 |
| 126 | AMZN | 23 | 2016-10-28 | 2017-01-30 | 1.000 | — | — | — | +0.2707 | +0.2707 | +0.0000 | 63 |
| 126 | AMZN | 24 | 2017-01-31 | 2017-05-01 | 1.000 | — | — | — | +0.1308 | +0.1308 | +0.0000 | 63 |
| 126 | AMZN | 25 | 2017-05-02 | 2017-07-31 | 1.000 | — | — | — | +0.2147 | +0.2147 | +0.0000 | 63 |
| 126 | AMZN | 26 | 2017-08-01 | 2017-10-27 | 1.000 | — | — | — | +0.5222 | +0.5222 | +0.0000 | 63 |
| 126 | AMZN | 27 | 2017-10-30 | 2018-01-30 | 1.000 | — | — | — | +0.4138 | +0.4138 | +0.0000 | 63 |
| 126 | AMZN | 28 | 2018-01-31 | 2018-05-01 | 0.984 | 0.8790 | 0.4274 | -0.4516 | +0.2723 | +0.2723 | +0.0000 | 63 |
| 126 | AMZN | 29 | 2018-05-02 | 2018-07-31 | 0.286 | 0.5000 | 0.5000 | +0.0000 | -0.0480 | -0.0480 | +0.0000 | 63 |
| 126 | AMZN | 30 | 2018-08-01 | 2018-10-29 | 0.222 | 0.5000 | 0.5000 | +0.0000 | -0.0696 | -0.0696 | +0.0000 | 63 |
| 126 | AMZN | 31 | 2018-10-30 | 2019-01-31 | 0.984 | 0.7581 | 0.8629 | +0.1048 | +0.1828 | +0.1828 | +0.0000 | 63 |
| 126 | AMZN | 32 | 2019-02-01 | 2019-05-02 | 0.587 | 0.9948 | 0.9964 | +0.0016 | +0.0184 | +0.0324 | +0.0140 | 63 |
| 126 | AMZN | 33 | 2019-05-03 | 2019-08-01 | 0.111 | 0.9286 | 0.9362 | +0.0077 | +0.0013 | +0.0012 | -0.0000 | 63 |
| 126 | AMZN | 34 | 2019-08-02 | 2019-10-30 | 0.921 | 0.8879 | 0.8672 | -0.0207 | +0.0127 | +0.1564 | +0.1437 | 63 |
| 126 | AMZN | 35 | 2019-10-31 | 2020-01-31 | 1.000 | — | — | — | +0.0320 | +0.0760 | +0.0439 | 63 |
| 126 | AMZN | 36 | 2020-02-03 | 2020-05-01 | 1.000 | — | — | — | +0.4639 | +0.5114 | +0.0475 | 63 |
| 126 | AMZN | 37 | 2020-05-04 | 2020-07-31 | 0.952 | 0.3667 | 0.3750 | +0.0083 | +0.0582 | +0.1268 | +0.0686 | 63 |
| 126 | AMZN | 38 | 2020-08-03 | 2020-10-29 | 0.587 | 0.5946 | 0.6523 | +0.0577 | +0.0114 | +0.0101 | -0.0012 | 63 |
| 126 | AMZN | 39 | 2020-10-30 | 2021-02-01 | 0.937 | 0.2373 | 0.3072 | +0.0699 | +0.0727 | +0.0727 | +0.0000 | 63 |
| 126 | AMZN | 40 | 2021-02-02 | 2021-05-03 | 0.683 | 0.8372 | 0.9081 | +0.0709 | +0.0445 | +0.0445 | +0.0000 | 63 |
| 126 | AMZN | 41 | 2021-05-04 | 2021-08-02 | 0.492 | 0.9617 | 0.9294 | -0.0323 | +0.0161 | -0.0109 | -0.0269 | 63 |
| 126 | AMZN | 42 | 2021-08-03 | 2021-10-29 | 0.063 | 0.7987 | 0.8093 | +0.0106 | -0.0642 | -0.0892 | -0.0250 | 63 |
| 126 | AMZN | 43 | 2021-11-01 | 2022-01-31 | 0.000 | — | — | — | -0.3116 | -0.2684 | +0.0432 | 63 |
| 126 | AMZN | 44 | 2022-02-01 | 2022-05-02 | 0.016 | 0.4194 | 0.5645 | +0.1452 | -0.1777 | -0.1777 | +0.0000 | 63 |
| 126 | AMZN | 45 | 2022-05-03 | 2022-08-02 | 0.000 | — | — | — | -0.1931 | -0.1931 | +0.0000 | 63 |
| 126 | AMZN | 46 | 2022-08-03 | 2022-10-31 | 0.032 | 0.9795 | 0.8115 | -0.1680 | -0.1935 | -0.1965 | -0.0030 | 63 |
| 126 | AMZN | 47 | 2022-11-01 | 2023-02-01 | 1.000 | — | — | — | +0.3477 | +0.3381 | -0.0096 | 63 |
| 126 | AMZN | 48 | 2023-02-02 | 2023-05-03 | 1.000 | — | — | — | +0.0856 | +0.0000 | -0.0856 | 63 |
| 126 | AMZN | 49 | 2023-05-04 | 2023-08-03 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AMZN | 50 | 2023-08-04 | 2023-11-01 | 1.000 | — | — | — | +0.0116 | +0.0000 | -0.0116 | 63 |
| 126 | AMZN | 51 | 2023-11-02 | 2024-02-02 | 0.984 | 1.0000 | 1.0000 | +0.0000 | +0.1558 | +0.0978 | -0.0580 | 63 |
| 126 | AMZN | 52 | 2024-02-05 | 2024-05-03 | 0.746 | 0.4574 | 0.4601 | +0.0027 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AMZN | 53 | 2024-05-06 | 2024-08-05 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | AMZN | 54 | 2024-08-06 | 2024-11-01 | 0.667 | 0.0782 | 0.1525 | +0.0743 | -0.0080 | +0.0000 | +0.0080 | 63 |
| 126 | AMZN | 55 | 2024-11-04 | 2025-02-05 | 0.302 | 0.7596 | 0.7614 | +0.0018 | -0.0196 | -0.0196 | +0.0000 | 63 |
| 126 | AMZN | 56 | 2025-02-06 | 2025-05-07 | 0.905 | 0.2310 | 0.5380 | +0.3070 | +0.1520 | +0.1520 | +0.0000 | 63 |
| 126 | AMZN | 57 | 2025-05-08 | 2025-08-07 | 0.984 | 0.4758 | 0.2661 | -0.2097 | +0.0844 | +0.0844 | +0.0000 | 63 |
| 126 | GOOGL | 0 | 2011-01-26 | 2011-04-26 | 0.143 | 0.9198 | 0.8807 | -0.0391 | +0.0129 | +0.0129 | +0.0000 | 0 |
| 126 | GOOGL | 1 | 2011-04-27 | 2011-07-26 | 0.937 | 0.9280 | 0.9873 | +0.0593 | +0.1593 | +0.1616 | +0.0023 | 0 |
| 126 | GOOGL | 2 | 2011-07-27 | 2011-10-24 | 0.905 | 0.7851 | 0.9181 | +0.1330 | +0.1297 | +0.1318 | +0.0021 | 0 |
| 126 | GOOGL | 3 | 2011-10-25 | 2012-01-25 | 0.429 | 0.7387 | 0.7423 | +0.0036 | +0.0033 | +0.0033 | +0.0000 | 0 |
| 126 | GOOGL | 4 | 2012-01-26 | 2012-04-25 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| 126 | GOOGL | 5 | 2012-04-26 | 2012-07-25 | 1.000 | — | — | — | +0.0346 | +0.0018 | -0.0328 | 0 |
| 126 | GOOGL | 6 | 2012-07-26 | 2012-10-23 | 1.000 | — | — | — | +0.0118 | +0.0147 | +0.0029 | 0 |
| 126 | GOOGL | 7 | 2012-10-24 | 2013-01-28 | 1.000 | — | — | — | +0.2676 | +0.2676 | +0.0000 | 0 |
| 126 | GOOGL | 8 | 2013-01-29 | 2013-04-29 | 1.000 | — | — | — | +0.1192 | +0.1192 | +0.0000 | 0 |
| 126 | GOOGL | 9 | 2013-04-30 | 2013-07-29 | 1.000 | — | — | — | +0.2197 | +0.2197 | +0.0000 | 0 |
| 126 | GOOGL | 10 | 2013-07-30 | 2013-10-25 | 1.000 | — | — | — | +0.2980 | +0.2980 | +0.0000 | 0 |
| 126 | GOOGL | 11 | 2013-10-28 | 2014-01-28 | 1.000 | — | — | — | +0.0504 | +0.0504 | +0.0000 | 0 |
| 126 | GOOGL | 12 | 2014-01-29 | 2014-04-29 | 0.413 | 0.4574 | 0.3758 | -0.0816 | +0.0020 | +0.0020 | +0.0000 | 0 |
| 126 | GOOGL | 13 | 2014-04-30 | 2014-07-29 | 0.238 | 0.4389 | 0.5208 | +0.0819 | -0.0549 | -0.0549 | +0.0000 | 0 |
| 126 | GOOGL | 14 | 2014-07-30 | 2014-10-27 | 0.127 | 0.5000 | 0.5000 | +0.0000 | -0.0448 | -0.0448 | +0.0000 | 0 |
| 126 | GOOGL | 15 | 2014-10-28 | 2015-01-28 | 0.746 | 0.9694 | 0.9461 | -0.0233 | +0.0688 | +0.0695 | +0.0007 | 0 |
| 126 | GOOGL | 16 | 2015-01-29 | 2015-04-29 | 1.000 | — | — | — | +0.1019 | +0.0916 | -0.0104 | 0 |
| 126 | GOOGL | 17 | 2015-04-30 | 2015-07-29 | 1.000 | — | — | — | +0.0057 | +0.0037 | -0.0019 | 0 |
| 126 | GOOGL | 18 | 2015-07-30 | 2015-10-27 | 0.968 | 0.5205 | 0.3074 | -0.2131 | +0.0051 | +0.0296 | +0.0245 | 0 |
| 126 | GOOGL | 19 | 2015-10-28 | 2016-01-28 | 0.175 | 0.9528 | 0.9423 | -0.0105 | +0.0047 | +0.0009 | -0.0038 | 61 |
| 126 | GOOGL | 20 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +0.0614 | +0.0667 | +0.0053 | 63 |
| 126 | GOOGL | 21 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +0.0862 | +0.0959 | +0.0098 | 63 |
| 126 | GOOGL | 22 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | GOOGL | 23 | 2016-10-27 | 2017-01-27 | 1.000 | — | — | — | +0.0506 | +0.0751 | +0.0245 | 63 |
| 126 | GOOGL | 24 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +0.1267 | +0.1267 | +0.0000 | 63 |
| 126 | GOOGL | 25 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.1127 | +0.1127 | +0.0000 | 63 |
| 126 | GOOGL | 26 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.1273 | +0.1273 | +0.0000 | 63 |
| 126 | GOOGL | 27 | 2017-10-27 | 2018-01-29 | 0.968 | 0.7459 | 0.5123 | -0.2336 | +0.0597 | +0.0597 | +0.0000 | 63 |
| 126 | GOOGL | 28 | 2018-01-30 | 2018-04-30 | 1.000 | — | — | — | +0.1043 | +0.1043 | +0.0000 | 63 |
| 126 | GOOGL | 29 | 2018-05-01 | 2018-07-30 | 0.095 | 0.8860 | 0.8918 | +0.0058 | -0.0637 | -0.0637 | +0.0000 | 63 |
| 126 | GOOGL | 30 | 2018-07-31 | 2018-10-26 | 0.476 | 0.4783 | 0.4439 | -0.0343 | -0.0038 | -0.0038 | +0.0000 | 63 |
| 126 | GOOGL | 31 | 2018-10-29 | 2019-01-30 | 0.937 | 0.7924 | 0.8263 | +0.0339 | +0.0634 | +0.0634 | +0.0000 | 63 |
| 126 | GOOGL | 32 | 2019-01-31 | 2019-05-01 | 0.762 | 0.4285 | 0.1951 | -0.2333 | +0.0251 | +0.0269 | +0.0019 | 63 |
| 126 | GOOGL | 33 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +0.1689 | +0.2005 | +0.0316 | 63 |
| 126 | GOOGL | 34 | 2019-08-01 | 2019-10-29 | 0.667 | 0.7398 | 0.6814 | -0.0584 | +0.0371 | +0.0682 | +0.0311 | 63 |
| 126 | GOOGL | 35 | 2019-10-30 | 2020-01-30 | 1.000 | — | — | — | +0.0622 | +0.0532 | -0.0089 | 63 |
| 126 | GOOGL | 36 | 2020-01-31 | 2020-04-30 | 0.921 | 0.5259 | 0.9328 | +0.4069 | +0.2012 | +0.2012 | +0.0000 | 63 |
| 126 | GOOGL | 37 | 2020-05-01 | 2020-07-30 | 1.000 | — | — | — | +0.2228 | +0.2228 | +0.0000 | 63 |
| 126 | GOOGL | 38 | 2020-07-31 | 2020-10-28 | 1.000 | — | — | — | +0.3910 | +0.3910 | +0.0000 | 63 |
| 126 | GOOGL | 39 | 2020-10-29 | 2021-01-29 | 1.000 | — | — | — | +0.3810 | +0.3810 | +0.0000 | 63 |
| 126 | GOOGL | 40 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.3182 | +0.3182 | +0.0000 | 63 |
| 126 | GOOGL | 41 | 2021-05-03 | 2021-07-30 | 0.905 | 0.2164 | 0.3743 | +0.1579 | +0.1787 | +0.1787 | +0.0000 | 63 |
| 126 | GOOGL | 42 | 2021-08-02 | 2021-10-28 | 0.302 | 0.7165 | 0.4581 | -0.2584 | -0.0448 | -0.0448 | +0.0000 | 63 |
| 126 | GOOGL | 43 | 2021-10-29 | 2022-01-28 | 0.000 | — | — | — | -0.2098 | -0.2098 | +0.0000 | 63 |
| 126 | GOOGL | 44 | 2022-01-31 | 2022-04-29 | 0.000 | — | — | — | -0.1997 | -0.1997 | +0.0000 | 63 |
| 126 | GOOGL | 45 | 2022-05-02 | 2022-08-01 | 0.000 | — | — | — | -0.1733 | -0.1733 | +0.0000 | 63 |
| 126 | GOOGL | 46 | 2022-08-02 | 2022-10-28 | 0.476 | 0.7343 | 0.6071 | -0.1273 | -0.0515 | -0.0515 | +0.0000 | 63 |
| 126 | GOOGL | 47 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +0.3031 | +0.3031 | +0.0000 | 63 |
| 126 | GOOGL | 48 | 2023-02-01 | 2023-05-02 | 1.000 | — | — | — | +0.3334 | +0.3334 | +0.0000 | 63 |
| 126 | GOOGL | 49 | 2023-05-03 | 2023-08-02 | 1.000 | — | — | — | +0.1244 | +0.1300 | +0.0056 | 63 |
| 126 | GOOGL | 50 | 2023-08-03 | 2023-10-31 | 0.937 | 0.5318 | 0.5042 | -0.0275 | +0.0052 | +0.0080 | +0.0028 | 63 |
| 126 | GOOGL | 51 | 2023-11-01 | 2024-02-01 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | GOOGL | 52 | 2024-02-02 | 2024-05-02 | 0.984 | 0.0887 | 0.0806 | -0.0081 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | GOOGL | 53 | 2024-05-03 | 2024-08-02 | 0.794 | 0.5508 | 0.6262 | +0.0754 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | GOOGL | 54 | 2024-08-05 | 2024-10-31 | 0.571 | 0.0000 | 0.0098 | +0.0098 | -0.0166 | -0.0196 | -0.0030 | 63 |
| 126 | GOOGL | 55 | 2024-11-01 | 2025-02-04 | 0.175 | 0.5157 | 0.2491 | -0.2666 | -0.0492 | -0.0492 | +0.0000 | 63 |
| 126 | GOOGL | 56 | 2025-02-05 | 2025-05-06 | 1.000 | — | — | — | +0.4481 | +0.4481 | +0.0000 | 63 |
| 126 | GOOGL | 57 | 2025-05-07 | 2025-08-06 | 1.000 | — | — | — | +0.7900 | +0.7900 | +0.0000 | 63 |
| 126 | META | 0 | 2016-06-15 | 2016-09-13 | 1.000 | — | — | — | +0.0655 | +0.0655 | +0.0000 | 63 |
| 126 | META | 1 | 2016-09-14 | 2016-12-12 | 1.000 | — | — | — | +0.1756 | +0.1756 | +0.0000 | 63 |
| 126 | META | 2 | 2016-12-13 | 2017-03-15 | 1.000 | — | — | — | +0.2672 | +0.2672 | +0.0000 | 63 |
| 126 | META | 3 | 2017-03-16 | 2017-06-14 | 1.000 | — | — | — | +0.1961 | +0.1961 | +0.0000 | 63 |
| 126 | META | 4 | 2017-06-15 | 2017-09-13 | 1.000 | — | — | — | +0.1131 | +0.1131 | +0.0000 | 63 |
| 126 | META | 5 | 2017-09-14 | 2017-12-12 | 0.492 | 0.5000 | 0.4995 | -0.0005 | -0.0007 | -0.0007 | +0.0000 | 63 |
| 126 | META | 6 | 2017-12-13 | 2018-03-15 | 0.571 | 0.5000 | 0.6872 | +0.1872 | +0.0296 | +0.0296 | +0.0000 | 63 |
| 126 | META | 7 | 2018-03-16 | 2018-06-14 | 0.175 | 0.6538 | 0.5481 | -0.1058 | -0.1347 | -0.1347 | +0.0000 | 63 |
| 126 | META | 8 | 2018-06-15 | 2018-09-13 | 0.095 | 0.1228 | 0.0336 | -0.0892 | -0.1669 | -0.1669 | +0.0000 | 63 |
| 126 | META | 9 | 2018-09-14 | 2018-12-13 | 0.952 | 0.9583 | 0.9167 | -0.0417 | +0.1997 | +0.1994 | -0.0003 | 63 |
| 126 | META | 10 | 2018-12-14 | 2019-03-18 | 1.000 | — | — | — | +0.2449 | +0.2500 | +0.0051 | 63 |
| 126 | META | 11 | 2019-03-19 | 2019-06-17 | 0.857 | 0.8704 | 0.9815 | +0.1111 | +0.0111 | +0.0295 | +0.0184 | 63 |
| 126 | META | 12 | 2019-06-18 | 2019-09-16 | 0.857 | 0.9311 | 0.2191 | -0.7119 | +0.0000 | +0.0054 | +0.0054 | 63 |
| 126 | META | 13 | 2019-09-17 | 2019-12-13 | 0.587 | 0.8992 | 0.5878 | -0.3113 | +0.0599 | +0.0421 | -0.0178 | 63 |
| 126 | META | 14 | 2019-12-16 | 2020-03-17 | 1.000 | — | — | — | +0.0099 | +0.2315 | +0.2216 | 63 |
| 126 | META | 15 | 2020-03-18 | 2020-06-16 | 1.000 | — | — | — | +0.0411 | +0.3962 | +0.3552 | 63 |
| 126 | META | 16 | 2020-06-17 | 2020-09-15 | 0.762 | 0.1958 | 0.6410 | +0.4451 | +0.0000 | +0.0277 | +0.0277 | 63 |
| 126 | META | 17 | 2020-09-16 | 2020-12-14 | 1.000 | — | — | — | +0.1294 | +0.1519 | +0.0225 | 63 |
| 126 | META | 18 | 2020-12-15 | 2021-03-17 | 1.000 | — | — | — | +0.3440 | +0.3440 | +0.0000 | 63 |
| 126 | META | 19 | 2021-03-18 | 2021-06-16 | 0.810 | 0.3783 | 0.7892 | +0.4109 | +0.0750 | +0.0750 | +0.0000 | 63 |
| 126 | META | 20 | 2021-06-17 | 2021-09-15 | 0.048 | 0.8194 | 0.8778 | +0.0583 | -0.2358 | -0.2358 | +0.0000 | 63 |
| 126 | META | 21 | 2021-09-16 | 2021-12-14 | 0.000 | — | — | — | -0.3942 | -0.3942 | +0.0000 | 63 |
| 126 | META | 22 | 2021-12-15 | 2022-03-16 | 0.000 | — | — | — | -0.3583 | -0.3583 | +0.0000 | 63 |
| 126 | META | 23 | 2022-03-17 | 2022-06-15 | 0.000 | — | — | — | -0.3978 | -0.3978 | +0.0000 | 63 |
| 126 | META | 24 | 2022-06-16 | 2022-09-15 | 0.381 | 0.2810 | 0.5267 | +0.2457 | -0.0584 | -0.0584 | +0.0000 | 63 |
| 126 | META | 25 | 2022-09-16 | 2022-12-14 | 1.000 | — | — | — | +0.9804 | +0.9804 | +0.0000 | 63 |
| 126 | META | 26 | 2022-12-15 | 2023-03-17 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | META | 27 | 2023-03-20 | 2023-06-16 | 1.000 | — | — | — | +0.1821 | +0.1746 | -0.0075 | 63 |
| 126 | META | 28 | 2023-06-20 | 2023-09-18 | 1.000 | — | — | — | +0.4285 | +0.4285 | +0.0000 | 63 |
| 126 | META | 29 | 2023-09-19 | 2023-12-15 | 1.000 | — | — | — | +0.3655 | +0.3727 | +0.0072 | 63 |
| 126 | META | 30 | 2023-12-18 | 2024-03-19 | 0.968 | 0.2951 | 0.2131 | -0.0820 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | META | 31 | 2024-03-20 | 2024-06-18 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | META | 32 | 2024-06-20 | 2024-09-18 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | META | 33 | 2024-09-19 | 2024-12-17 | 0.698 | 0.4707 | 0.5108 | +0.0401 | +0.0445 | +0.0445 | +0.0000 | 63 |
| 126 | META | 34 | 2024-12-18 | 2025-03-21 | 1.000 | — | — | — | +0.1621 | +0.1621 | +0.0000 | 63 |
| 126 | META | 35 | 2025-03-24 | 2025-06-23 | 0.556 | 0.6301 | 0.5888 | -0.0413 | +0.1320 | +0.1320 | +0.0000 | 63 |
| 126 | META | 36 | 2025-06-24 | 2025-09-22 | 0.016 | 0.1532 | 0.3387 | +0.1855 | -0.1216 | -0.1216 | +0.0000 | 63 |
| 126 | MSFT | 0 | 2011-01-26 | 2011-04-26 | 0.540 | 0.8590 | 0.8545 | -0.0046 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | MSFT | 1 | 2011-04-27 | 2011-07-26 | 0.984 | 0.3790 | 0.4516 | +0.0726 | +0.0574 | +0.0574 | +0.0000 | 63 |
| 126 | MSFT | 2 | 2011-07-27 | 2011-10-24 | 1.000 | — | — | — | +0.2098 | +0.1720 | -0.0378 | 63 |
| 126 | MSFT | 3 | 2011-10-25 | 2012-01-25 | 0.968 | 0.9631 | 0.9713 | +0.0082 | +0.0540 | +0.1052 | +0.0512 | 63 |
| 126 | MSFT | 4 | 2012-01-26 | 2012-04-25 | 0.206 | 0.7154 | 0.6069 | -0.1085 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | MSFT | 5 | 2012-04-26 | 2012-07-25 | 0.000 | — | — | — | -0.0254 | -0.0341 | -0.0087 | 63 |
| 126 | MSFT | 6 | 2012-07-26 | 2012-10-23 | 0.190 | 0.1593 | 0.3399 | +0.1806 | -0.0330 | -0.0375 | -0.0045 | 63 |
| 126 | MSFT | 7 | 2012-10-24 | 2013-01-28 | 1.000 | — | — | — | +0.2187 | +0.0047 | -0.2140 | 63 |
| 126 | MSFT | 8 | 2013-01-29 | 2013-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | MSFT | 9 | 2013-04-30 | 2013-07-29 | 0.984 | 0.6048 | 0.2903 | -0.3145 | +0.0178 | +0.0076 | -0.0103 | 63 |
| 126 | MSFT | 10 | 2013-07-30 | 2013-10-25 | 1.000 | — | — | — | +0.0540 | +0.0959 | +0.0418 | 63 |
| 126 | MSFT | 11 | 2013-10-28 | 2014-01-28 | 1.000 | — | — | — | +0.0789 | +0.0814 | +0.0025 | 63 |
| 126 | MSFT | 12 | 2014-01-29 | 2014-04-29 | 1.000 | — | — | — | +0.1824 | +0.1824 | +0.0000 | 63 |
| 126 | MSFT | 13 | 2014-04-30 | 2014-07-29 | 0.968 | 0.2254 | 0.2008 | -0.0246 | +0.1567 | +0.1567 | +0.0000 | 63 |
| 126 | MSFT | 14 | 2014-07-30 | 2014-10-27 | 0.111 | 0.6837 | 0.8393 | +0.1556 | -0.0399 | -0.0399 | +0.0000 | 63 |
| 126 | MSFT | 15 | 2014-10-28 | 2015-01-28 | 0.333 | 0.5306 | 0.5828 | +0.0522 | -0.0053 | -0.0053 | +0.0000 | 63 |
| 126 | MSFT | 16 | 2015-01-29 | 2015-04-29 | 0.921 | 0.7379 | 0.8293 | +0.0914 | +0.0828 | +0.0828 | +0.0000 | 63 |
| 126 | MSFT | 17 | 2015-04-30 | 2015-07-29 | 1.000 | — | — | — | +0.1795 | +0.1692 | -0.0104 | 63 |
| 126 | MSFT | 18 | 2015-07-30 | 2015-10-27 | 0.952 | 0.3722 | 0.3361 | -0.0361 | +0.1302 | +0.1027 | -0.0275 | 63 |
| 126 | MSFT | 19 | 2015-10-28 | 2016-01-28 | 0.238 | 0.8847 | 0.8569 | -0.0278 | -0.0193 | -0.0233 | -0.0040 | 63 |
| 126 | MSFT | 20 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +0.1033 | +0.1033 | +0.0000 | 63 |
| 126 | MSFT | 21 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +0.2037 | +0.2037 | +0.0000 | 63 |
| 126 | MSFT | 22 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +0.0409 | +0.0409 | +0.0000 | 63 |
| 126 | MSFT | 23 | 2016-10-27 | 2017-01-27 | 1.000 | — | — | — | +0.1394 | +0.1421 | +0.0027 | 63 |
| 126 | MSFT | 24 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +0.1596 | +0.1596 | +0.0000 | 63 |
| 126 | MSFT | 25 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.2320 | +0.2320 | +0.0000 | 63 |
| 126 | MSFT | 26 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.2541 | +0.2541 | +0.0000 | 63 |
| 126 | MSFT | 27 | 2017-10-27 | 2018-01-29 | 1.000 | — | — | — | +0.1829 | +0.1829 | +0.0000 | 63 |
| 126 | MSFT | 28 | 2018-01-30 | 2018-04-30 | 1.000 | — | — | — | +0.2002 | +0.2002 | +0.0000 | 63 |
| 126 | MSFT | 29 | 2018-05-01 | 2018-07-30 | 0.841 | 0.4311 | 0.4604 | +0.0292 | +0.0567 | +0.0567 | +0.0000 | 63 |
| 126 | MSFT | 30 | 2018-07-31 | 2018-10-26 | 0.825 | 0.5000 | 0.5000 | +0.0000 | +0.0588 | +0.0588 | +0.0000 | 63 |
| 126 | MSFT | 31 | 2018-10-29 | 2019-01-30 | 1.000 | — | — | — | +0.2684 | +0.2684 | +0.0000 | 63 |
| 126 | MSFT | 32 | 2019-01-31 | 2019-05-01 | 1.000 | — | — | — | +0.2019 | +0.2047 | +0.0028 | 63 |
| 126 | MSFT | 33 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +0.1796 | +0.1796 | +0.0000 | 63 |
| 126 | MSFT | 34 | 2019-08-01 | 2019-10-29 | 0.952 | 0.3083 | 0.2583 | -0.0500 | +0.2146 | +0.2146 | +0.0000 | 63 |
| 126 | MSFT | 35 | 2019-10-30 | 2020-01-30 | 1.000 | — | — | — | +0.2606 | +0.2606 | +0.0000 | 63 |
| 126 | MSFT | 36 | 2020-01-31 | 2020-04-30 | 1.000 | — | — | — | +0.2916 | +0.2916 | +0.0000 | 63 |
| 126 | MSFT | 37 | 2020-05-01 | 2020-07-30 | 1.000 | — | — | — | +0.1279 | +0.1279 | +0.0000 | 63 |
| 126 | MSFT | 38 | 2020-07-31 | 2020-10-28 | 1.000 | — | — | — | +0.1516 | +0.1516 | +0.0000 | 63 |
| 126 | MSFT | 39 | 2020-10-29 | 2021-01-29 | 1.000 | — | — | — | +0.2140 | +0.2140 | +0.0000 | 63 |
| 126 | MSFT | 40 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.2325 | +0.2325 | +0.0000 | 63 |
| 126 | MSFT | 41 | 2021-05-03 | 2021-07-30 | 1.000 | — | — | — | +0.2534 | +0.2534 | +0.0000 | 63 |
| 126 | MSFT | 42 | 2021-08-02 | 2021-10-28 | 0.476 | 0.5152 | 0.4712 | -0.0439 | -0.0045 | -0.0045 | +0.0000 | 63 |
| 126 | MSFT | 43 | 2021-10-29 | 2022-01-28 | 0.000 | — | — | — | -0.1892 | -0.1892 | +0.0000 | 63 |
| 126 | MSFT | 44 | 2022-01-31 | 2022-04-29 | 0.000 | — | — | — | -0.1270 | -0.1270 | +0.0000 | 63 |
| 126 | MSFT | 45 | 2022-05-02 | 2022-08-01 | 0.063 | 0.9492 | 0.9110 | -0.0381 | -0.0816 | -0.0816 | +0.0000 | 63 |
| 126 | MSFT | 46 | 2022-08-02 | 2022-10-28 | 0.556 | 0.9862 | 0.9730 | -0.0133 | +0.0808 | +0.0808 | +0.0000 | 63 |
| 126 | MSFT | 47 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +0.3861 | +0.3861 | +0.0000 | 63 |
| 126 | MSFT | 48 | 2023-02-01 | 2023-05-02 | 1.000 | — | — | — | +0.1890 | +0.1690 | -0.0200 | 63 |
| 126 | MSFT | 49 | 2023-05-03 | 2023-08-02 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | MSFT | 50 | 2023-08-03 | 2023-10-31 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | MSFT | 51 | 2023-11-01 | 2024-02-01 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | MSFT | 52 | 2024-02-02 | 2024-05-02 | 0.762 | 0.6382 | 0.6243 | -0.0139 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | MSFT | 53 | 2024-05-03 | 2024-08-02 | 0.492 | 0.5902 | 0.4814 | -0.1089 | -0.0080 | -0.0080 | +0.0000 | 63 |
| 126 | MSFT | 54 | 2024-08-05 | 2024-10-31 | 0.159 | 0.4283 | 0.2472 | -0.1811 | -0.0581 | -0.0581 | +0.0000 | 63 |
| 126 | MSFT | 55 | 2024-11-01 | 2025-02-04 | 1.000 | — | — | — | +0.1350 | +0.1350 | +0.0000 | 63 |
| 126 | MSFT | 56 | 2025-02-05 | 2025-05-06 | 1.000 | — | — | — | +0.3174 | +0.3174 | +0.0000 | 63 |
| 126 | MSFT | 57 | 2025-05-07 | 2025-08-06 | 0.476 | 0.1869 | 0.5687 | +0.3818 | -0.0106 | -0.0090 | +0.0016 | 63 |
| 126 | NVDA | 0 | 2011-01-26 | 2011-04-26 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | NVDA | 1 | 2011-04-27 | 2011-07-26 | 0.063 | 0.9640 | 0.9661 | +0.0021 | -0.0040 | -0.0057 | -0.0017 | 63 |
| 126 | NVDA | 2 | 2011-07-27 | 2011-10-24 | 0.730 | 0.9533 | 0.9674 | +0.0141 | +0.0929 | +0.0929 | +0.0000 | 63 |
| 126 | NVDA | 3 | 2011-10-25 | 2012-01-25 | 0.016 | 0.6452 | 0.4274 | -0.2177 | -0.0963 | -0.0686 | +0.0278 | 63 |
| 126 | NVDA | 4 | 2012-01-26 | 2012-04-25 | 0.000 | — | — | — | -0.0457 | -0.0067 | +0.0391 | 63 |
| 126 | NVDA | 5 | 2012-04-26 | 2012-07-25 | 0.222 | 0.4431 | 0.6188 | +0.1757 | -0.0308 | -0.0308 | +0.0000 | 63 |
| 126 | NVDA | 6 | 2012-07-26 | 2012-10-23 | 0.159 | 0.4811 | 0.3887 | -0.0925 | -0.0609 | -0.0566 | +0.0043 | 63 |
| 126 | NVDA | 7 | 2012-10-24 | 2013-01-28 | 1.000 | — | — | — | +0.1846 | +0.1846 | +0.0000 | 63 |
| 126 | NVDA | 8 | 2013-01-29 | 2013-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | NVDA | 9 | 2013-04-30 | 2013-07-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | NVDA | 10 | 2013-07-30 | 2013-10-25 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | NVDA | 11 | 2013-10-28 | 2014-01-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | NVDA | 12 | 2014-01-29 | 2014-04-29 | 0.714 | 0.5025 | 0.6068 | +0.1043 | +0.0013 | +0.0015 | +0.0002 | 63 |
| 126 | NVDA | 13 | 2014-04-30 | 2014-07-29 | 0.984 | 0.0323 | 0.0484 | +0.0161 | +0.0103 | +0.0000 | -0.0103 | 63 |
| 126 | NVDA | 14 | 2014-07-30 | 2014-10-27 | 1.000 | — | — | — | +0.0405 | +0.0325 | -0.0080 | 63 |
| 126 | NVDA | 15 | 2014-10-28 | 2015-01-28 | 0.873 | 0.1818 | 0.2580 | +0.0761 | +0.0086 | +0.0178 | +0.0092 | 63 |
| 126 | NVDA | 16 | 2015-01-29 | 2015-04-29 | 0.810 | 0.3938 | 0.4077 | +0.0139 | +0.0946 | +0.0946 | +0.0000 | 63 |
| 126 | NVDA | 17 | 2015-04-30 | 2015-07-29 | 1.000 | — | — | — | +0.4860 | +0.4860 | +0.0000 | 63 |
| 126 | NVDA | 18 | 2015-07-30 | 2015-10-27 | 1.000 | — | — | — | +0.3886 | +0.3886 | +0.0000 | 63 |
| 126 | NVDA | 19 | 2015-10-28 | 2016-01-28 | 1.000 | — | — | — | +0.5148 | +0.5148 | +0.0000 | 63 |
| 126 | NVDA | 20 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +0.9658 | +0.9658 | +0.0000 | 63 |
| 126 | NVDA | 21 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +1.0466 | +1.0466 | +0.0000 | 63 |
| 126 | NVDA | 22 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +0.6702 | +0.6702 | +0.0000 | 63 |
| 126 | NVDA | 23 | 2016-10-27 | 2017-01-27 | 1.000 | — | — | — | +0.5455 | +0.5455 | +0.0000 | 63 |
| 126 | NVDA | 24 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +0.6813 | +0.6813 | +0.0000 | 63 |
| 126 | NVDA | 25 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.4738 | +0.4738 | +0.0000 | 63 |
| 126 | NVDA | 26 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.3452 | +0.3452 | +0.0000 | 63 |
| 126 | NVDA | 27 | 2017-10-27 | 2018-01-29 | 0.984 | 0.5000 | 0.5000 | +0.0000 | +0.2056 | +0.2056 | +0.0000 | 63 |
| 126 | NVDA | 28 | 2018-01-30 | 2018-04-30 | 0.921 | 0.5000 | 0.5000 | +0.0000 | +0.1068 | +0.1068 | +0.0000 | 63 |
| 126 | NVDA | 29 | 2018-05-01 | 2018-07-30 | 0.000 | — | — | — | -0.3621 | -0.3621 | +0.0000 | 63 |
| 126 | NVDA | 30 | 2018-07-31 | 2018-10-26 | 0.000 | — | — | — | -0.3342 | -0.3397 | -0.0055 | 63 |
| 126 | NVDA | 31 | 2018-10-29 | 2019-01-30 | 0.540 | 0.5051 | 0.5390 | +0.0340 | +0.0236 | +0.0236 | +0.0000 | 63 |
| 126 | NVDA | 32 | 2019-01-31 | 2019-05-01 | 0.746 | 0.6024 | 0.6217 | +0.0193 | +0.0404 | +0.0404 | +0.0000 | 63 |
| 126 | NVDA | 33 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +0.4281 | +0.4281 | +0.0000 | 63 |
| 126 | NVDA | 34 | 2019-08-01 | 2019-10-29 | 1.000 | — | — | — | +0.5086 | +0.5086 | +0.0000 | 63 |
| 126 | NVDA | 35 | 2019-10-30 | 2020-01-30 | 1.000 | — | — | — | +0.6253 | +0.6253 | +0.0000 | 63 |
| 126 | NVDA | 36 | 2020-01-31 | 2020-04-30 | 1.000 | — | — | — | +0.4952 | +0.3502 | -0.1450 | 63 |
| 126 | NVDA | 37 | 2020-05-01 | 2020-07-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | NVDA | 38 | 2020-07-31 | 2020-10-28 | 0.905 | 0.4050 | 0.5731 | +0.1681 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | NVDA | 39 | 2020-10-29 | 2021-01-29 | 0.984 | 0.3710 | 0.4839 | +0.1129 | +0.1847 | +0.1431 | -0.0416 | 63 |
| 126 | NVDA | 40 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.5463 | +0.5463 | +0.0000 | 63 |
| 126 | NVDA | 41 | 2021-05-03 | 2021-07-30 | 1.000 | — | — | — | +0.6738 | +0.6738 | +0.0000 | 63 |
| 126 | NVDA | 42 | 2021-08-02 | 2021-10-28 | 0.762 | 0.6875 | 0.7403 | +0.0528 | +0.1175 | +0.1175 | +0.0000 | 63 |
| 126 | NVDA | 43 | 2021-10-29 | 2022-01-28 | 0.000 | — | — | — | -0.3996 | -0.3996 | +0.0000 | 63 |
| 126 | NVDA | 44 | 2022-01-31 | 2022-04-29 | 0.000 | — | — | — | -0.3868 | -0.3868 | +0.0000 | 63 |
| 126 | NVDA | 45 | 2022-05-02 | 2022-08-01 | 0.349 | 0.6912 | 0.6353 | -0.0560 | -0.0452 | -0.0452 | +0.0000 | 63 |
| 126 | NVDA | 46 | 2022-08-02 | 2022-10-28 | 1.000 | — | — | — | +0.7883 | +0.7883 | +0.0000 | 63 |
| 126 | NVDA | 47 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +1.4227 | +1.4227 | +0.0000 | 63 |
| 126 | NVDA | 48 | 2023-02-01 | 2023-05-02 | 1.000 | — | — | — | +0.1660 | +0.2196 | +0.0536 | 63 |
| 126 | NVDA | 49 | 2023-05-03 | 2023-08-02 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | NVDA | 50 | 2023-08-03 | 2023-10-31 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | NVDA | 51 | 2023-11-01 | 2024-02-01 | 1.000 | — | — | — | +0.1043 | +0.0000 | -0.1043 | 63 |
| 126 | NVDA | 52 | 2024-02-02 | 2024-05-02 | 1.000 | — | — | — | +0.4928 | +0.0000 | -0.4928 | 63 |
| 126 | NVDA | 53 | 2024-05-03 | 2024-08-02 | 0.968 | 0.4836 | 0.4590 | -0.0246 | +0.2261 | +0.1407 | -0.0854 | 63 |
| 126 | NVDA | 54 | 2024-08-05 | 2024-10-31 | 0.429 | 0.0602 | 0.0237 | -0.0365 | -0.0429 | -0.0429 | +0.0000 | 63 |
| 126 | NVDA | 55 | 2024-11-01 | 2025-02-04 | 0.698 | 0.3750 | 0.3068 | -0.0682 | +0.1068 | +0.1068 | +0.0000 | 63 |
| 126 | NVDA | 56 | 2025-02-05 | 2025-05-06 | 1.000 | — | — | — | +0.5850 | +0.5850 | +0.0000 | 63 |
| 126 | NVDA | 57 | 2025-05-07 | 2025-08-06 | 0.968 | 0.1639 | 0.9672 | +0.8033 | +0.0360 | +0.0900 | +0.0540 | 63 |
| 126 | TSLA | 0 | 2014-07-24 | 2014-10-21 | 0.000 | — | — | — | -0.1895 | -0.1895 | +0.0000 | 63 |
| 126 | TSLA | 1 | 2014-10-22 | 2015-01-22 | 0.714 | 0.6210 | 0.5383 | -0.0827 | +0.1305 | +0.1305 | +0.0000 | 63 |
| 126 | TSLA | 2 | 2015-01-23 | 2015-04-23 | 0.968 | 0.5246 | 0.6107 | +0.0861 | +0.2078 | +0.2020 | -0.0058 | 63 |
| 126 | TSLA | 3 | 2015-04-24 | 2015-07-23 | 0.000 | — | — | — | -0.0117 | -0.0021 | +0.0096 | 63 |
| 126 | TSLA | 4 | 2015-07-24 | 2015-10-21 | 0.238 | 0.9889 | 0.9861 | -0.0028 | +0.0115 | -0.0123 | -0.0238 | 63 |
| 126 | TSLA | 5 | 2015-10-22 | 2016-01-22 | 0.413 | 0.7121 | 0.5161 | -0.1959 | +0.0010 | -0.0002 | -0.0012 | 63 |
| 126 | TSLA | 6 | 2016-01-25 | 2016-04-22 | 0.460 | 0.9980 | 0.9944 | -0.0035 | +0.0558 | +0.1034 | +0.0476 | 63 |
| 126 | TSLA | 7 | 2016-04-25 | 2016-07-22 | 0.333 | 0.9076 | 0.6451 | -0.2625 | -0.0078 | -0.0205 | -0.0127 | 63 |
| 126 | TSLA | 8 | 2016-07-25 | 2016-10-20 | 1.000 | — | — | — | +0.1598 | +0.1636 | +0.0038 | 63 |
| 126 | TSLA | 9 | 2016-10-21 | 2017-01-23 | 1.000 | — | — | — | +0.5165 | +0.4902 | -0.0263 | 63 |
| 126 | TSLA | 10 | 2017-01-24 | 2017-04-24 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | TSLA | 11 | 2017-04-25 | 2017-07-24 | 0.397 | 0.7316 | 0.7053 | -0.0263 | +0.0000 | +0.0039 | +0.0039 | 63 |
| 126 | TSLA | 12 | 2017-07-25 | 2017-10-20 | 0.159 | 0.4538 | 0.5245 | +0.0708 | -0.0020 | -0.0949 | -0.0930 | 63 |
| 126 | TSLA | 13 | 2017-10-23 | 2018-01-23 | 0.349 | 0.1247 | 0.3276 | +0.2029 | -0.0326 | -0.0326 | +0.0000 | 63 |
| 126 | TSLA | 14 | 2018-01-24 | 2018-04-24 | 0.270 | 0.6464 | 0.6618 | +0.0153 | -0.0446 | -0.0397 | +0.0049 | 63 |
| 126 | TSLA | 15 | 2018-04-25 | 2018-07-24 | 0.746 | 0.4887 | 0.5086 | +0.0199 | +0.0588 | +0.0563 | -0.0025 | 63 |
| 126 | TSLA | 16 | 2018-07-25 | 2018-10-22 | 0.286 | 0.6895 | 0.6809 | -0.0086 | -0.0418 | -0.0411 | +0.0006 | 63 |
| 126 | TSLA | 17 | 2018-10-23 | 2019-01-24 | 0.000 | — | — | — | -0.1889 | -0.1298 | +0.0591 | 63 |
| 126 | TSLA | 18 | 2019-01-25 | 2019-04-25 | 0.016 | 0.9274 | 0.6935 | -0.2339 | -0.1673 | -0.1277 | +0.0395 | 63 |
| 126 | TSLA | 19 | 2019-04-26 | 2019-07-25 | 1.000 | — | — | — | +0.7381 | +0.7381 | +0.0000 | 63 |
| 126 | TSLA | 20 | 2019-07-26 | 2019-10-23 | 1.000 | — | — | — | +1.7923 | +1.7923 | +0.0000 | 63 |
| 126 | TSLA | 21 | 2019-10-24 | 2020-01-24 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | TSLA | 22 | 2020-01-27 | 2020-04-24 | 1.000 | — | — | — | +0.4773 | +0.0000 | -0.4773 | 63 |
| 126 | TSLA | 23 | 2020-04-27 | 2020-07-24 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | TSLA | 24 | 2020-07-27 | 2020-10-22 | 1.000 | — | — | — | +0.0587 | +0.8845 | +0.8258 | 63 |
| 126 | TSLA | 25 | 2020-10-23 | 2021-01-25 | 0.587 | 0.2573 | 0.5837 | +0.3264 | +0.1185 | +0.1185 | +0.0000 | 63 |
| 126 | TSLA | 26 | 2021-01-26 | 2021-04-26 | 0.667 | 0.0641 | 0.6015 | +0.5374 | +0.0470 | +0.0470 | +0.0000 | 63 |
| 126 | TSLA | 27 | 2021-04-27 | 2021-07-26 | 1.000 | — | — | — | +0.6748 | +0.6748 | +0.0000 | 63 |
| 126 | TSLA | 28 | 2021-07-27 | 2021-10-22 | 1.000 | — | — | — | +0.1932 | +0.2026 | +0.0094 | 63 |
| 126 | TSLA | 29 | 2021-10-25 | 2022-01-24 | 0.000 | — | — | — | -0.2808 | -0.2980 | -0.0173 | 63 |
| 126 | TSLA | 30 | 2022-01-25 | 2022-04-25 | 0.349 | 0.6718 | 0.9174 | +0.2456 | -0.1013 | -0.1013 | +0.0000 | 63 |
| 126 | TSLA | 31 | 2022-04-26 | 2022-07-26 | 0.000 | — | — | — | -0.3379 | -0.3379 | +0.0000 | 63 |
| 126 | TSLA | 32 | 2022-07-27 | 2022-10-24 | 0.000 | — | — | — | -0.0089 | -0.0023 | +0.0066 | 63 |
| 126 | TSLA | 33 | 2022-10-25 | 2023-01-25 | 0.730 | 0.7896 | 0.7417 | -0.0480 | +0.5067 | +0.5067 | +0.0000 | 63 |
| 126 | TSLA | 34 | 2023-01-26 | 2023-04-26 | 1.000 | — | — | — | +0.2323 | +0.2323 | +0.0000 | 63 |
| 126 | TSLA | 35 | 2023-04-27 | 2023-07-27 | 0.524 | 0.9475 | 0.9571 | +0.0096 | +0.0966 | +0.1162 | +0.0197 | 63 |
| 126 | TSLA | 36 | 2023-07-28 | 2023-10-25 | 0.000 | — | — | — | -0.1126 | -0.0642 | +0.0484 | 63 |
| 126 | TSLA | 37 | 2023-10-26 | 2024-01-26 | 0.270 | 0.6464 | 0.8235 | +0.1771 | -0.1275 | -0.1275 | +0.0000 | 63 |
| 126 | TSLA | 38 | 2024-01-29 | 2024-04-26 | 1.000 | — | — | — | +0.2789 | +0.2789 | +0.0000 | 63 |
| 126 | TSLA | 39 | 2024-04-29 | 2024-07-29 | 1.000 | — | — | — | +0.7026 | +0.7288 | +0.0262 | 63 |
| 126 | TSLA | 40 | 2024-07-30 | 2024-10-25 | 0.921 | 0.5966 | 0.7086 | +0.1121 | +0.0000 | +0.0383 | +0.0383 | 63 |
| 126 | TSLA | 41 | 2024-10-28 | 2025-01-29 | 0.333 | 0.2920 | 0.3707 | +0.0788 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 126 | TSLA | 42 | 2025-01-30 | 2025-04-30 | 0.778 | 0.8469 | 0.8724 | +0.0255 | +0.4141 | +0.4193 | +0.0052 | 63 |
| 126 | TSLA | 43 | 2025-05-01 | 2025-07-31 | 1.000 | — | — | — | +0.2920 | +0.3222 | +0.0302 | 63 |
| 252 | AAPL | 0 | 2011-07-27 | 2011-10-24 | 1.000 | — | — | — | +0.6879 | +0.6879 | +0.0000 | 63 |
| 252 | AAPL | 1 | 2011-10-25 | 2012-01-25 | 1.000 | — | — | — | +0.3700 | +0.3700 | +0.0000 | 63 |
| 252 | AAPL | 2 | 2012-01-26 | 2012-04-25 | 0.143 | 0.5000 | 0.5000 | +0.0000 | -0.1815 | -0.1815 | +0.0000 | 63 |
| 252 | AAPL | 3 | 2012-04-26 | 2012-07-25 | 0.000 | — | — | — | -0.2360 | -0.2360 | +0.0000 | 63 |
| 252 | AAPL | 4 | 2012-07-26 | 2012-10-23 | 0.000 | — | — | — | -0.2321 | -0.2321 | +0.0000 | 63 |
| 252 | AAPL | 5 | 2012-10-24 | 2013-01-28 | 0.635 | 0.5000 | 0.5000 | +0.0000 | +0.0345 | +0.0345 | +0.0000 | 63 |
| 252 | AAPL | 6 | 2013-01-29 | 2013-04-29 | 1.000 | — | — | — | +0.2432 | +0.2432 | +0.0000 | 63 |
| 252 | AAPL | 7 | 2013-04-30 | 2013-07-29 | 1.000 | — | — | — | +0.4968 | +0.4487 | -0.0481 | 63 |
| 252 | AAPL | 8 | 2013-07-30 | 2013-10-25 | 1.000 | — | — | — | +0.0776 | +0.0464 | -0.0313 | 63 |
| 252 | AAPL | 9 | 2013-10-28 | 2014-01-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AAPL | 10 | 2014-01-29 | 2014-04-29 | 1.000 | — | — | — | +0.0110 | +0.0465 | +0.0355 | 63 |
| 252 | AAPL | 11 | 2014-04-30 | 2014-07-29 | 1.000 | — | — | — | +0.0000 | +0.0668 | +0.0668 | 63 |
| 252 | AAPL | 12 | 2014-07-30 | 2014-10-27 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AAPL | 13 | 2014-10-28 | 2015-01-28 | 0.571 | 0.0751 | 0.1055 | +0.0303 | +0.0000 | -0.0010 | -0.0010 | 63 |
| 252 | AAPL | 14 | 2015-01-29 | 2015-04-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AAPL | 15 | 2015-04-30 | 2015-07-29 | 0.000 | — | — | — | +0.0000 | -0.0022 | -0.0022 | 63 |
| 252 | AAPL | 16 | 2015-07-30 | 2015-10-27 | 0.571 | 0.8004 | 0.7150 | -0.0854 | +0.0073 | +0.0036 | -0.0037 | 63 |
| 252 | AAPL | 17 | 2015-10-28 | 2016-01-28 | 0.524 | 0.2005 | 0.1374 | -0.0631 | +0.0689 | +0.0689 | +0.0000 | 63 |
| 252 | AAPL | 18 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +0.3745 | +0.3745 | +0.0000 | 63 |
| 252 | AAPL | 19 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +0.5795 | +0.5795 | +0.0000 | 63 |
| 252 | AAPL | 20 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +0.2662 | +0.2662 | +0.0000 | 63 |
| 252 | AAPL | 21 | 2016-10-27 | 2017-01-27 | 1.000 | — | — | — | +0.3957 | +0.3957 | +0.0000 | 63 |
| 252 | AAPL | 22 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AAPL | 23 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AAPL | 24 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AAPL | 25 | 2017-10-27 | 2018-01-29 | 0.476 | 0.6576 | 0.6631 | +0.0056 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AAPL | 26 | 2018-01-30 | 2018-04-30 | 0.937 | 0.2987 | 0.5254 | +0.2267 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AAPL | 27 | 2018-05-01 | 2018-07-30 | 0.778 | 0.3382 | 0.4643 | +0.1261 | +0.0034 | +0.0488 | +0.0454 | 63 |
| 252 | AAPL | 28 | 2018-07-31 | 2018-10-26 | 0.587 | 0.3108 | 0.3602 | +0.0494 | -0.0050 | +0.0076 | +0.0126 | 63 |
| 252 | AAPL | 29 | 2018-10-29 | 2019-01-30 | 1.000 | — | — | — | +0.6862 | +0.6954 | +0.0092 | 63 |
| 252 | AAPL | 30 | 2019-01-31 | 2019-05-01 | 1.000 | — | — | — | +0.3399 | +0.3959 | +0.0560 | 63 |
| 252 | AAPL | 31 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +0.7831 | +0.7831 | +0.0000 | 63 |
| 252 | AAPL | 32 | 2019-08-01 | 2019-10-29 | 1.000 | — | — | — | +1.1546 | +1.1546 | +0.0000 | 63 |
| 252 | AAPL | 33 | 2019-10-30 | 2020-01-30 | 1.000 | — | — | — | +0.5796 | +0.6849 | +0.1053 | 63 |
| 252 | AAPL | 34 | 2020-01-31 | 2020-04-30 | 1.000 | — | — | — | +0.8496 | +0.8496 | +0.0000 | 63 |
| 252 | AAPL | 35 | 2020-05-01 | 2020-07-30 | 1.000 | — | — | — | +0.5650 | +0.5650 | +0.0000 | 63 |
| 252 | AAPL | 36 | 2020-07-31 | 2020-10-28 | 1.000 | — | — | — | +0.2781 | +0.2781 | +0.0000 | 63 |
| 252 | AAPL | 37 | 2020-10-29 | 2021-01-29 | 1.000 | — | — | — | +0.3327 | +0.3327 | +0.0000 | 63 |
| 252 | AAPL | 38 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.3162 | +0.3162 | +0.0000 | 63 |
| 252 | AAPL | 39 | 2021-05-03 | 2021-07-30 | 0.984 | 0.7661 | 0.3387 | -0.4274 | +0.1002 | +0.1002 | +0.0000 | 63 |
| 252 | AAPL | 40 | 2021-08-02 | 2021-10-28 | 0.810 | 0.6928 | 0.5645 | -0.1283 | +0.0598 | +0.0598 | +0.0000 | 63 |
| 252 | AAPL | 41 | 2021-10-29 | 2022-01-28 | 0.063 | 0.5000 | 0.5000 | +0.0000 | -0.1434 | -0.1434 | +0.0000 | 63 |
| 252 | AAPL | 42 | 2022-01-31 | 2022-04-29 | 0.190 | 0.5000 | 0.5000 | +0.0000 | -0.0531 | -0.0531 | +0.0000 | 63 |
| 252 | AAPL | 43 | 2022-05-02 | 2022-08-01 | 1.000 | — | — | — | +0.2675 | +0.2675 | +0.0000 | 63 |
| 252 | AAPL | 44 | 2022-08-02 | 2022-10-28 | 1.000 | — | — | — | +0.1522 | +0.1522 | +0.0000 | 63 |
| 252 | AAPL | 45 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +0.3617 | +0.3617 | +0.0000 | 63 |
| 252 | AAPL | 46 | 2023-02-01 | 2023-05-02 | 0.984 | 0.7419 | 0.7016 | -0.0403 | +0.0936 | +0.0629 | -0.0307 | 63 |
| 252 | AAPL | 47 | 2023-05-03 | 2023-08-02 | 1.000 | — | — | — | +0.0043 | +0.0231 | +0.0188 | 63 |
| 252 | AAPL | 48 | 2023-08-03 | 2023-10-31 | 1.000 | — | — | — | +0.1546 | +0.2721 | +0.1174 | 63 |
| 252 | AAPL | 49 | 2023-11-01 | 2024-02-01 | 1.000 | — | — | — | +0.0000 | +0.2602 | +0.2602 | 63 |
| 252 | AAPL | 50 | 2024-02-02 | 2024-05-02 | 1.000 | — | — | — | +0.0351 | +0.1769 | +0.1418 | 63 |
| 252 | AAPL | 51 | 2024-05-03 | 2024-08-02 | 0.429 | 0.9347 | 0.5808 | -0.3539 | +0.0071 | +0.0063 | -0.0008 | 63 |
| 252 | AAPL | 52 | 2024-08-05 | 2024-10-31 | 1.000 | — | — | — | +0.0937 | +0.0937 | +0.0000 | 63 |
| 252 | AAPL | 53 | 2024-11-01 | 2025-02-04 | 1.000 | — | — | — | +0.1409 | +0.1409 | +0.0000 | 63 |
| 252 | AMZN | 0 | 2011-07-28 | 2011-10-25 | 0.952 | 0.3250 | 0.2667 | -0.0583 | +0.1410 | +0.1410 | +0.0000 | 63 |
| 252 | AMZN | 1 | 2011-10-26 | 2012-01-26 | 1.000 | — | — | — | +0.3114 | +0.3114 | +0.0000 | 63 |
| 252 | AMZN | 2 | 2012-01-27 | 2012-04-26 | 1.000 | — | — | — | +0.4057 | +0.4057 | +0.0000 | 63 |
| 252 | AMZN | 3 | 2012-04-27 | 2012-07-26 | 1.000 | — | — | — | +0.2263 | +0.2215 | -0.0047 | 63 |
| 252 | AMZN | 4 | 2012-07-27 | 2012-10-24 | 1.000 | — | — | — | +0.2339 | +0.2304 | -0.0035 | 63 |
| 252 | AMZN | 5 | 2012-10-25 | 2013-01-29 | 1.000 | — | — | — | +0.5329 | +0.5184 | -0.0145 | 63 |
| 252 | AMZN | 6 | 2013-01-30 | 2013-04-30 | 1.000 | — | — | — | +0.3133 | +0.3133 | +0.0000 | 63 |
| 252 | AMZN | 7 | 2013-05-01 | 2013-07-30 | 1.000 | — | — | — | +0.1586 | +0.1608 | +0.0021 | 63 |
| 252 | AMZN | 8 | 2013-07-31 | 2013-10-28 | 0.778 | 0.5343 | 0.5029 | -0.0313 | +0.0623 | +0.0623 | +0.0000 | 63 |
| 252 | AMZN | 9 | 2013-10-29 | 2014-01-29 | 0.000 | — | — | — | -0.1924 | -0.1924 | +0.0000 | 63 |
| 252 | AMZN | 10 | 2014-01-30 | 2014-04-30 | 0.889 | 0.5969 | 0.3661 | -0.2309 | +0.1056 | +0.1056 | +0.0000 | 63 |
| 252 | AMZN | 11 | 2014-05-01 | 2014-07-30 | 1.000 | — | — | — | +0.3808 | +0.3808 | +0.0000 | 63 |
| 252 | AMZN | 12 | 2014-07-31 | 2014-10-28 | 1.000 | — | — | — | +0.6584 | +0.6584 | +0.0000 | 63 |
| 252 | AMZN | 13 | 2014-10-29 | 2015-01-29 | 1.000 | — | — | — | +0.7988 | +0.8153 | +0.0165 | 63 |
| 252 | AMZN | 14 | 2015-01-30 | 2015-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AMZN | 15 | 2015-05-01 | 2015-07-30 | 1.000 | — | — | — | +0.3263 | +0.4710 | +0.1447 | 63 |
| 252 | AMZN | 16 | 2015-07-31 | 2015-10-28 | 1.000 | — | — | — | +0.3924 | +0.4125 | +0.0201 | 63 |
| 252 | AMZN | 17 | 2015-10-29 | 2016-01-29 | 1.000 | — | — | — | +0.1069 | +0.1110 | +0.0041 | 63 |
| 252 | AMZN | 18 | 2016-02-01 | 2016-04-29 | 1.000 | — | — | — | +0.4927 | +0.5129 | +0.0202 | 63 |
| 252 | AMZN | 19 | 2016-05-02 | 2016-07-29 | 1.000 | — | — | — | +0.3747 | +0.3623 | -0.0124 | 63 |
| 252 | AMZN | 20 | 2016-08-01 | 2016-10-27 | 1.000 | — | — | — | +0.2343 | +0.2343 | +0.0000 | 63 |
| 252 | AMZN | 21 | 2016-10-28 | 2017-01-30 | 1.000 | — | — | — | +0.5425 | +0.5425 | +0.0000 | 63 |
| 252 | AMZN | 22 | 2017-01-31 | 2017-05-01 | 1.000 | — | — | — | +0.7207 | +0.7207 | +0.0000 | 63 |
| 252 | AMZN | 23 | 2017-05-02 | 2017-07-31 | 1.000 | — | — | — | +0.7151 | +0.7151 | +0.0000 | 63 |
| 252 | AMZN | 24 | 2017-08-01 | 2017-10-27 | 1.000 | — | — | — | +0.9344 | +0.9344 | +0.0000 | 63 |
| 252 | AMZN | 25 | 2017-10-30 | 2018-01-30 | 1.000 | — | — | — | +0.3461 | +0.3461 | +0.0000 | 63 |
| 252 | AMZN | 26 | 2018-01-31 | 2018-05-01 | 1.000 | — | — | — | +0.1777 | +0.1777 | +0.0000 | 63 |
| 252 | AMZN | 27 | 2018-05-02 | 2018-07-31 | 1.000 | — | — | — | +0.1217 | +0.1217 | +0.0000 | 63 |
| 252 | AMZN | 28 | 2018-08-01 | 2018-10-29 | 0.143 | 0.5000 | 0.5000 | +0.0000 | -0.0543 | -0.0543 | +0.0000 | 63 |
| 252 | AMZN | 29 | 2018-10-30 | 2019-01-31 | 0.984 | 0.5000 | 0.5000 | +0.0000 | +0.1317 | +0.1317 | +0.0000 | 63 |
| 252 | AMZN | 30 | 2019-02-01 | 2019-05-02 | 0.968 | 0.5000 | 0.5000 | +0.0000 | +0.1779 | +0.1779 | +0.0000 | 63 |
| 252 | AMZN | 31 | 2019-05-03 | 2019-08-01 | 1.000 | — | — | — | +0.4236 | +0.4236 | +0.0000 | 63 |
| 252 | AMZN | 32 | 2019-08-02 | 2019-10-30 | 1.000 | — | — | — | +0.8083 | +0.8083 | +0.0000 | 63 |
| 252 | AMZN | 33 | 2019-10-31 | 2020-01-31 | 1.000 | — | — | — | +0.0732 | +0.4996 | +0.4264 | 63 |
| 252 | AMZN | 34 | 2020-02-03 | 2020-05-01 | 1.000 | — | — | — | +0.5371 | +0.5763 | +0.0392 | 63 |
| 252 | AMZN | 35 | 2020-05-04 | 2020-07-31 | 1.000 | — | — | — | +0.2644 | +0.2696 | +0.0052 | 63 |
| 252 | AMZN | 36 | 2020-08-03 | 2020-10-29 | 0.778 | 0.7179 | 0.9716 | +0.2536 | +0.0430 | +0.0455 | +0.0025 | 63 |
| 252 | AMZN | 37 | 2020-10-30 | 2021-02-01 | 0.857 | 0.1656 | 0.2521 | +0.0864 | +0.0556 | +0.0556 | +0.0000 | 63 |
| 252 | AMZN | 38 | 2021-02-02 | 2021-05-03 | 0.238 | 0.2215 | 0.5056 | +0.2840 | -0.0499 | -0.0499 | +0.0000 | 63 |
| 252 | AMZN | 39 | 2021-05-04 | 2021-08-02 | 0.000 | — | — | — | -0.3266 | -0.3266 | +0.0000 | 63 |
| 252 | AMZN | 40 | 2021-08-03 | 2021-10-29 | 0.000 | — | — | — | -0.2540 | -0.2540 | +0.0000 | 63 |
| 252 | AMZN | 41 | 2021-11-01 | 2022-01-31 | 0.000 | — | — | — | -0.4308 | -0.4465 | -0.0157 | 63 |
| 252 | AMZN | 42 | 2022-02-01 | 2022-05-02 | 0.000 | — | — | — | -0.3452 | -0.3452 | +0.0000 | 63 |
| 252 | AMZN | 43 | 2022-05-03 | 2022-08-02 | 0.857 | 0.8323 | 0.5298 | -0.3025 | +0.0866 | +0.0866 | +0.0000 | 63 |
| 252 | AMZN | 44 | 2022-08-03 | 2022-10-31 | 0.762 | 0.2938 | 0.2083 | -0.0854 | +0.0712 | +0.0712 | +0.0000 | 63 |
| 252 | AMZN | 45 | 2022-11-01 | 2023-02-01 | 1.000 | — | — | — | +0.6281 | +0.6281 | +0.0000 | 63 |
| 252 | AMZN | 46 | 2023-02-02 | 2023-05-03 | 1.000 | — | — | — | +0.7823 | +0.7823 | +0.0000 | 63 |
| 252 | AMZN | 47 | 2023-05-04 | 2023-08-03 | 1.000 | — | — | — | +0.5087 | +0.5087 | +0.0000 | 63 |
| 252 | AMZN | 48 | 2023-08-04 | 2023-11-01 | 1.000 | — | — | — | +0.3563 | +0.3437 | -0.0127 | 63 |
| 252 | AMZN | 49 | 2023-11-02 | 2024-02-02 | 1.000 | — | — | — | +0.1906 | +0.1990 | +0.0084 | 63 |
| 252 | AMZN | 50 | 2024-02-05 | 2024-05-03 | 0.810 | 0.9747 | 0.6250 | -0.3497 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AMZN | 51 | 2024-05-06 | 2024-08-05 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AMZN | 52 | 2024-08-06 | 2024-11-01 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | AMZN | 53 | 2024-11-04 | 2025-02-05 | 0.873 | 0.5318 | 0.8602 | +0.3284 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | GOOGL | 0 | 2011-07-27 | 2011-10-24 | 1.000 | — | — | — | +0.2496 | +0.2357 | -0.0140 | 0 |
| 252 | GOOGL | 1 | 2011-10-25 | 2012-01-25 | 1.000 | — | — | — | +0.1152 | +0.1293 | +0.0140 | 0 |
| 252 | GOOGL | 2 | 2012-01-26 | 2012-04-25 | 1.000 | — | — | — | +0.2674 | +0.2791 | +0.0117 | 0 |
| 252 | GOOGL | 3 | 2012-04-26 | 2012-07-25 | 1.000 | — | — | — | +0.5016 | +0.5016 | +0.0000 | 0 |
| 252 | GOOGL | 4 | 2012-07-26 | 2012-10-23 | 1.000 | — | — | — | +0.0858 | +0.2245 | +0.1386 | 0 |
| 252 | GOOGL | 5 | 2012-10-24 | 2013-01-28 | 1.000 | — | — | — | +0.5443 | +0.5443 | +0.0000 | 0 |
| 252 | GOOGL | 6 | 2013-01-29 | 2013-04-29 | 1.000 | — | — | — | +0.4478 | +0.4478 | +0.0000 | 0 |
| 252 | GOOGL | 7 | 2013-04-30 | 2013-07-29 | 1.000 | — | — | — | +0.2809 | +0.2809 | +0.0000 | 0 |
| 252 | GOOGL | 8 | 2013-07-30 | 2013-10-25 | 1.000 | — | — | — | +0.2988 | +0.2988 | +0.0000 | 0 |
| 252 | GOOGL | 9 | 2013-10-28 | 2014-01-28 | 0.429 | 0.3097 | 0.2577 | -0.0520 | -0.0074 | -0.0074 | +0.0000 | 0 |
| 252 | GOOGL | 10 | 2014-01-29 | 2014-04-29 | 0.190 | 0.4240 | 0.8333 | +0.4093 | -0.0430 | -0.0430 | +0.0000 | 0 |
| 252 | GOOGL | 11 | 2014-04-30 | 2014-07-29 | 0.413 | 0.5811 | 0.5343 | -0.0468 | +0.0046 | +0.0046 | +0.0000 | 0 |
| 252 | GOOGL | 12 | 2014-07-30 | 2014-10-27 | 1.000 | — | — | — | +0.1532 | +0.1532 | +0.0000 | 0 |
| 252 | GOOGL | 13 | 2014-10-28 | 2015-01-28 | 1.000 | — | — | — | +0.4162 | +0.4162 | +0.0000 | 0 |
| 252 | GOOGL | 14 | 2015-01-29 | 2015-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| 252 | GOOGL | 15 | 2015-04-30 | 2015-07-29 | 1.000 | — | — | — | +0.0172 | +0.0172 | +0.0000 | 0 |
| 252 | GOOGL | 16 | 2015-07-30 | 2015-10-27 | 1.000 | — | — | — | +0.2094 | +0.2094 | +0.0000 | 0 |
| 252 | GOOGL | 17 | 2015-10-28 | 2016-01-28 | 0.937 | 0.3898 | 0.4809 | +0.0911 | +0.0381 | +0.0387 | +0.0006 | 61 |
| 252 | GOOGL | 18 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +0.0741 | +0.1134 | +0.0392 | 63 |
| 252 | GOOGL | 19 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +0.3293 | +0.3293 | +0.0000 | 63 |
| 252 | GOOGL | 20 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +0.1903 | +0.1903 | +0.0000 | 63 |
| 252 | GOOGL | 21 | 2016-10-27 | 2017-01-27 | 1.000 | — | — | — | +0.3357 | +0.3357 | +0.0000 | 63 |
| 252 | GOOGL | 22 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +0.2691 | +0.2691 | +0.0000 | 63 |
| 252 | GOOGL | 23 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.1790 | +0.1790 | +0.0000 | 63 |
| 252 | GOOGL | 24 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.2437 | +0.2437 | +0.0000 | 63 |
| 252 | GOOGL | 25 | 2017-10-27 | 2018-01-29 | 0.444 | 0.4332 | 0.2699 | -0.1633 | -0.0087 | -0.0087 | +0.0000 | 63 |
| 252 | GOOGL | 26 | 2018-01-30 | 2018-04-30 | 0.921 | 0.4224 | 0.2207 | -0.2017 | +0.0974 | +0.0974 | +0.0000 | 63 |
| 252 | GOOGL | 27 | 2018-05-01 | 2018-07-30 | 0.349 | 0.6890 | 0.7007 | +0.0116 | -0.0045 | -0.0045 | +0.0000 | 63 |
| 252 | GOOGL | 28 | 2018-07-31 | 2018-10-26 | 0.556 | 0.5714 | 0.4158 | -0.1556 | +0.0213 | +0.0213 | +0.0000 | 63 |
| 252 | GOOGL | 29 | 2018-10-29 | 2019-01-30 | 1.000 | — | — | — | +0.2750 | +0.2750 | +0.0000 | 63 |
| 252 | GOOGL | 30 | 2019-01-31 | 2019-05-01 | 0.651 | 0.6857 | 0.6729 | -0.0127 | +0.1019 | +0.0991 | -0.0028 | 63 |
| 252 | GOOGL | 31 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +0.2782 | +0.2782 | +0.0000 | 63 |
| 252 | GOOGL | 32 | 2019-08-01 | 2019-10-29 | 1.000 | — | — | — | +0.1249 | +0.2544 | +0.1295 | 63 |
| 252 | GOOGL | 33 | 2019-10-30 | 2020-01-30 | 1.000 | — | — | — | +0.0000 | +0.1896 | +0.1896 | 63 |
| 252 | GOOGL | 34 | 2020-01-31 | 2020-04-30 | 1.000 | — | — | — | +0.6192 | +0.6723 | +0.0531 | 63 |
| 252 | GOOGL | 35 | 2020-05-01 | 2020-07-30 | 1.000 | — | — | — | +0.6867 | +0.6867 | +0.0000 | 63 |
| 252 | GOOGL | 36 | 2020-07-31 | 2020-10-28 | 1.000 | — | — | — | +0.7454 | +0.8283 | +0.0829 | 63 |
| 252 | GOOGL | 37 | 2020-10-29 | 2021-01-29 | 1.000 | — | — | — | +0.6242 | +0.6242 | +0.0000 | 63 |
| 252 | GOOGL | 38 | 2021-02-01 | 2021-04-30 | 0.952 | 0.8611 | 0.7306 | -0.1306 | +0.2597 | +0.2597 | +0.0000 | 63 |
| 252 | GOOGL | 39 | 2021-05-03 | 2021-07-30 | 0.127 | 0.8750 | 0.7432 | -0.1318 | -0.0713 | -0.0713 | +0.0000 | 63 |
| 252 | GOOGL | 40 | 2021-08-02 | 2021-10-28 | 0.000 | — | — | — | -0.2369 | -0.2369 | +0.0000 | 63 |
| 252 | GOOGL | 41 | 2021-10-29 | 2022-01-28 | 0.000 | — | — | — | -0.3473 | -0.3473 | +0.0000 | 63 |
| 252 | GOOGL | 42 | 2022-01-31 | 2022-04-29 | 0.000 | — | — | — | -0.2464 | -0.2464 | +0.0000 | 63 |
| 252 | GOOGL | 43 | 2022-05-02 | 2022-08-01 | 0.873 | 0.7739 | 0.7261 | -0.0477 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | GOOGL | 44 | 2022-08-02 | 2022-10-28 | 1.000 | — | — | — | +0.2423 | +0.2457 | +0.0034 | 63 |
| 252 | GOOGL | 45 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +0.4821 | +0.4821 | +0.0000 | 63 |
| 252 | GOOGL | 46 | 2023-02-01 | 2023-05-02 | 1.000 | — | — | — | +0.4837 | +0.4837 | +0.0000 | 63 |
| 252 | GOOGL | 47 | 2023-05-03 | 2023-08-02 | 1.000 | — | — | — | +0.1049 | +0.2407 | +0.1357 | 63 |
| 252 | GOOGL | 48 | 2023-08-03 | 2023-10-31 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | GOOGL | 49 | 2023-11-01 | 2024-02-01 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | GOOGL | 50 | 2024-02-02 | 2024-05-02 | 0.794 | 0.3500 | 0.8077 | +0.4577 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | GOOGL | 51 | 2024-05-03 | 2024-08-02 | 0.317 | 0.5110 | 0.3820 | -0.1291 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | GOOGL | 52 | 2024-08-05 | 2024-10-31 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | GOOGL | 53 | 2024-11-01 | 2025-02-04 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | META | 0 | 2016-12-13 | 2017-03-15 | 1.000 | — | — | — | +0.4109 | +0.4109 | +0.0000 | 63 |
| 252 | META | 1 | 2017-03-16 | 2017-06-14 | 1.000 | — | — | — | +0.1946 | +0.1946 | +0.0000 | 63 |
| 252 | META | 2 | 2017-06-15 | 2017-09-13 | 0.857 | 0.5000 | 0.5000 | +0.0000 | +0.1490 | +0.1490 | +0.0000 | 63 |
| 252 | META | 3 | 2017-09-14 | 2017-12-12 | 0.048 | 0.5000 | 0.5000 | +0.0000 | -0.1410 | -0.1410 | +0.0000 | 63 |
| 252 | META | 4 | 2017-12-13 | 2018-03-15 | 0.000 | — | — | — | -0.1532 | -0.1532 | +0.0000 | 63 |
| 252 | META | 5 | 2018-03-16 | 2018-06-14 | 0.603 | 0.5000 | 0.5000 | +0.0000 | +0.0285 | +0.0285 | +0.0000 | 63 |
| 252 | META | 6 | 2018-06-15 | 2018-09-13 | 0.571 | 0.5000 | 0.5000 | +0.0000 | +0.0263 | +0.0263 | +0.0000 | 63 |
| 252 | META | 7 | 2018-09-14 | 2018-12-13 | 1.000 | — | — | — | +0.2767 | +0.2767 | +0.0000 | 63 |
| 252 | META | 8 | 2018-12-14 | 2019-03-18 | 0.921 | 0.9121 | 0.9586 | +0.0466 | +0.3393 | +0.3431 | +0.0038 | 63 |
| 252 | META | 9 | 2019-03-19 | 2019-06-17 | 0.571 | 0.1132 | 0.0540 | -0.0592 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | META | 10 | 2019-06-18 | 2019-09-16 | 1.000 | — | — | — | +0.0039 | +0.0409 | +0.0370 | 63 |
| 252 | META | 11 | 2019-09-17 | 2019-12-13 | 1.000 | — | — | — | +0.1029 | +0.1524 | +0.0495 | 63 |
| 252 | META | 12 | 2019-12-16 | 2020-03-17 | 1.000 | — | — | — | +0.1280 | +0.2259 | +0.0979 | 63 |
| 252 | META | 13 | 2020-03-18 | 2020-06-16 | 1.000 | — | — | — | +0.5735 | +0.6119 | +0.0384 | 63 |
| 252 | META | 14 | 2020-06-17 | 2020-09-15 | 1.000 | — | — | — | +0.3079 | +0.3829 | +0.0750 | 63 |
| 252 | META | 15 | 2020-09-16 | 2020-12-14 | 1.000 | — | — | — | +0.2343 | +0.2364 | +0.0021 | 63 |
| 252 | META | 16 | 2020-12-15 | 2021-03-17 | 0.540 | 0.8448 | 0.7120 | -0.1329 | +0.0527 | +0.0186 | -0.0341 | 63 |
| 252 | META | 17 | 2021-03-18 | 2021-06-16 | 0.000 | — | — | — | -0.3485 | -0.3485 | +0.0000 | 63 |
| 252 | META | 18 | 2021-06-17 | 2021-09-15 | 0.000 | — | — | — | -0.5371 | -0.5371 | +0.0000 | 63 |
| 252 | META | 19 | 2021-09-16 | 2021-12-14 | 0.000 | — | — | — | -0.6368 | -0.6368 | +0.0000 | 63 |
| 252 | META | 20 | 2021-12-15 | 2022-03-16 | 0.048 | 0.5250 | 0.7417 | +0.2167 | -0.3751 | -0.3751 | +0.0000 | 63 |
| 252 | META | 21 | 2022-03-17 | 2022-06-15 | 0.714 | 0.8951 | 0.9012 | +0.0062 | +0.1751 | +0.1751 | +0.0000 | 63 |
| 252 | META | 22 | 2022-06-16 | 2022-09-15 | 1.000 | — | — | — | +0.8077 | +0.8077 | +0.0000 | 63 |
| 252 | META | 23 | 2022-09-16 | 2022-12-14 | 1.000 | — | — | — | +1.6731 | +1.6731 | +0.0000 | 63 |
| 252 | META | 24 | 2022-12-15 | 2023-03-17 | 1.000 | — | — | — | +1.7609 | +1.7609 | +0.0000 | 63 |
| 252 | META | 25 | 2023-03-20 | 2023-06-16 | 1.000 | — | — | — | +1.0958 | +1.0958 | +0.0000 | 63 |
| 252 | META | 26 | 2023-06-20 | 2023-09-18 | 1.000 | — | — | — | +0.2883 | +0.6961 | +0.4078 | 63 |
| 252 | META | 27 | 2023-09-19 | 2023-12-15 | 1.000 | — | — | — | +0.0000 | +0.2004 | +0.2004 | 63 |
| 252 | META | 28 | 2023-12-18 | 2024-03-19 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | META | 29 | 2024-03-20 | 2024-06-18 | 0.952 | 0.5250 | 0.2861 | -0.2389 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | META | 30 | 2024-06-20 | 2024-09-18 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | META | 31 | 2024-09-19 | 2024-12-17 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | META | 32 | 2024-12-18 | 2025-03-21 | 0.651 | 0.2373 | 0.2511 | +0.0139 | +0.0000 | -0.0111 | -0.0111 | 63 |
| 252 | MSFT | 0 | 2011-07-27 | 2011-10-24 | 1.000 | — | — | — | +0.0971 | +0.0468 | -0.0503 | 63 |
| 252 | MSFT | 1 | 2011-10-25 | 2012-01-25 | 0.778 | 0.9264 | 0.9701 | +0.0437 | +0.0403 | +0.0540 | +0.0137 | 63 |
| 252 | MSFT | 2 | 2012-01-26 | 2012-04-25 | 0.095 | 0.6754 | 0.8012 | +0.1257 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | MSFT | 3 | 2012-04-26 | 2012-07-25 | 1.000 | — | — | — | +0.0000 | +0.0041 | +0.0041 | 63 |
| 252 | MSFT | 4 | 2012-07-26 | 2012-10-23 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | MSFT | 5 | 2012-10-24 | 2013-01-28 | 1.000 | — | — | — | +0.0563 | +0.0000 | -0.0563 | 63 |
| 252 | MSFT | 6 | 2013-01-29 | 2013-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | MSFT | 7 | 2013-04-30 | 2013-07-29 | 1.000 | — | — | — | +0.2412 | +0.2412 | +0.0000 | 63 |
| 252 | MSFT | 8 | 2013-07-30 | 2013-10-25 | 1.000 | — | — | — | +0.4094 | +0.4094 | +0.0000 | 63 |
| 252 | MSFT | 9 | 2013-10-28 | 2014-01-28 | 1.000 | — | — | — | +0.3154 | +0.3154 | +0.0000 | 63 |
| 252 | MSFT | 10 | 2014-01-29 | 2014-04-29 | 1.000 | — | — | — | +0.1316 | +0.1347 | +0.0031 | 63 |
| 252 | MSFT | 11 | 2014-04-30 | 2014-07-29 | 1.000 | — | — | — | +0.1496 | +0.1496 | +0.0000 | 63 |
| 252 | MSFT | 12 | 2014-07-30 | 2014-10-27 | 0.571 | 0.5967 | 0.8894 | +0.2927 | +0.0396 | +0.0396 | +0.0000 | 63 |
| 252 | MSFT | 13 | 2014-10-28 | 2015-01-28 | 1.000 | — | — | — | +0.1723 | +0.1723 | +0.0000 | 63 |
| 252 | MSFT | 14 | 2015-01-29 | 2015-04-29 | 1.000 | — | — | — | +0.2787 | +0.2787 | +0.0000 | 63 |
| 252 | MSFT | 15 | 2015-04-30 | 2015-07-29 | 1.000 | — | — | — | +0.1503 | +0.1503 | +0.0000 | 63 |
| 252 | MSFT | 16 | 2015-07-30 | 2015-10-27 | 1.000 | — | — | — | +0.3020 | +0.3020 | +0.0000 | 63 |
| 252 | MSFT | 17 | 2015-10-28 | 2016-01-28 | 1.000 | — | — | — | +0.1737 | +0.1737 | +0.0000 | 63 |
| 252 | MSFT | 18 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +0.2595 | +0.2595 | +0.0000 | 63 |
| 252 | MSFT | 19 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +0.3933 | +0.3933 | +0.0000 | 63 |
| 252 | MSFT | 20 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +0.3245 | +0.3245 | +0.0000 | 63 |
| 252 | MSFT | 21 | 2016-10-27 | 2017-01-27 | 1.000 | — | — | — | +0.4266 | +0.4266 | +0.0000 | 63 |
| 252 | MSFT | 22 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +0.4540 | +0.4540 | +0.0000 | 63 |
| 252 | MSFT | 23 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.4568 | +0.4568 | +0.0000 | 63 |
| 252 | MSFT | 24 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.5043 | +0.5043 | +0.0000 | 63 |
| 252 | MSFT | 25 | 2017-10-27 | 2018-01-29 | 1.000 | — | — | — | +0.2499 | +0.2499 | +0.0000 | 63 |
| 252 | MSFT | 26 | 2018-01-30 | 2018-04-30 | 1.000 | — | — | — | +0.2694 | +0.2694 | +0.0000 | 63 |
| 252 | MSFT | 27 | 2018-05-01 | 2018-07-30 | 1.000 | — | — | — | +0.3365 | +0.3365 | +0.0000 | 63 |
| 252 | MSFT | 28 | 2018-07-31 | 2018-10-26 | 1.000 | — | — | — | +0.2718 | +0.2718 | +0.0000 | 63 |
| 252 | MSFT | 29 | 2018-10-29 | 2019-01-30 | 1.000 | — | — | — | +0.4958 | +0.4958 | +0.0000 | 63 |
| 252 | MSFT | 30 | 2019-01-31 | 2019-05-01 | 1.000 | — | — | — | +0.4659 | +0.4659 | +0.0000 | 63 |
| 252 | MSFT | 31 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +0.4865 | +0.4865 | +0.0000 | 63 |
| 252 | MSFT | 32 | 2019-08-01 | 2019-10-29 | 1.000 | — | — | — | +0.5585 | +0.5585 | +0.0000 | 63 |
| 252 | MSFT | 33 | 2019-10-30 | 2020-01-30 | 1.000 | — | — | — | +0.4207 | +0.4207 | +0.0000 | 63 |
| 252 | MSFT | 34 | 2020-01-31 | 2020-04-30 | 1.000 | — | — | — | +0.4854 | +0.4854 | +0.0000 | 63 |
| 252 | MSFT | 35 | 2020-05-01 | 2020-07-30 | 1.000 | — | — | — | +0.3668 | +0.3668 | +0.0000 | 63 |
| 252 | MSFT | 36 | 2020-07-31 | 2020-10-28 | 1.000 | — | — | — | +0.4171 | +0.4171 | +0.0000 | 63 |
| 252 | MSFT | 37 | 2020-10-29 | 2021-01-29 | 1.000 | — | — | — | +0.5166 | +0.5166 | +0.0000 | 63 |
| 252 | MSFT | 38 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.2258 | +0.2258 | +0.0000 | 63 |
| 252 | MSFT | 39 | 2021-05-03 | 2021-07-30 | 0.476 | 0.5000 | 0.5000 | +0.0000 | +0.0126 | +0.0126 | +0.0000 | 63 |
| 252 | MSFT | 40 | 2021-08-02 | 2021-10-28 | 0.111 | 0.5000 | 0.5000 | +0.0000 | -0.1316 | -0.1316 | +0.0000 | 63 |
| 252 | MSFT | 41 | 2021-10-29 | 2022-01-28 | 0.000 | — | — | — | -0.2568 | -0.2568 | +0.0000 | 63 |
| 252 | MSFT | 42 | 2022-01-31 | 2022-04-29 | 0.222 | 0.5000 | 0.5000 | +0.0000 | -0.0647 | -0.0647 | +0.0000 | 63 |
| 252 | MSFT | 43 | 2022-05-02 | 2022-08-01 | 1.000 | — | — | — | +0.2719 | +0.2719 | +0.0000 | 63 |
| 252 | MSFT | 44 | 2022-08-02 | 2022-10-28 | 1.000 | — | — | — | +0.2851 | +0.2794 | -0.0057 | 63 |
| 252 | MSFT | 45 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +0.5882 | +0.5882 | +0.0000 | 63 |
| 252 | MSFT | 46 | 2023-02-01 | 2023-05-02 | 1.000 | — | — | — | +0.2284 | +0.2185 | -0.0099 | 63 |
| 252 | MSFT | 47 | 2023-05-03 | 2023-08-02 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | MSFT | 48 | 2023-08-03 | 2023-10-31 | 1.000 | — | — | — | +0.0000 | +0.0423 | +0.0423 | 63 |
| 252 | MSFT | 49 | 2023-11-01 | 2024-02-01 | 1.000 | — | — | — | +0.0000 | +0.1035 | +0.1035 | 63 |
| 252 | MSFT | 50 | 2024-02-02 | 2024-05-02 | 0.238 | 0.3799 | 0.6583 | +0.2785 | +0.0000 | -0.0108 | -0.0108 | 63 |
| 252 | MSFT | 51 | 2024-05-03 | 2024-08-02 | 1.000 | — | — | — | +0.0000 | +0.1071 | +0.1071 | 63 |
| 252 | MSFT | 52 | 2024-08-05 | 2024-10-31 | 1.000 | — | — | — | +0.0771 | +0.2382 | +0.1611 | 63 |
| 252 | MSFT | 53 | 2024-11-01 | 2025-02-04 | 0.937 | 0.7542 | 0.7500 | -0.0042 | +0.0000 | +0.1201 | +0.1201 | 63 |
| 252 | NVDA | 0 | 2011-07-27 | 2011-10-24 | 0.460 | 0.9914 | 0.9752 | -0.0162 | +0.0075 | -0.0037 | -0.0112 | 63 |
| 252 | NVDA | 1 | 2011-10-25 | 2012-01-25 | 0.000 | — | — | — | -0.1479 | -0.1479 | +0.0000 | 63 |
| 252 | NVDA | 2 | 2012-01-26 | 2012-04-25 | 0.063 | 0.8835 | 0.8941 | +0.0106 | -0.1327 | -0.1427 | -0.0100 | 63 |
| 252 | NVDA | 3 | 2012-04-26 | 2012-07-25 | 1.000 | — | — | — | +0.1473 | +0.1473 | +0.0000 | 63 |
| 252 | NVDA | 4 | 2012-07-26 | 2012-10-23 | 0.984 | 0.3548 | 0.8710 | +0.5161 | +0.1464 | +0.1464 | +0.0000 | 63 |
| 252 | NVDA | 5 | 2012-10-24 | 2013-01-28 | 1.000 | — | — | — | +0.3025 | +0.3025 | +0.0000 | 63 |
| 252 | NVDA | 6 | 2013-01-29 | 2013-04-29 | 1.000 | — | — | — | +0.4525 | +0.4525 | +0.0000 | 63 |
| 252 | NVDA | 7 | 2013-04-30 | 2013-07-29 | 1.000 | — | — | — | +0.3077 | +0.2885 | -0.0193 | 63 |
| 252 | NVDA | 8 | 2013-07-30 | 2013-10-25 | 1.000 | — | — | — | +0.0435 | +0.0756 | +0.0321 | 63 |
| 252 | NVDA | 9 | 2013-10-28 | 2014-01-28 | 1.000 | — | — | — | +0.0083 | +0.0000 | -0.0083 | 63 |
| 252 | NVDA | 10 | 2014-01-29 | 2014-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 11 | 2014-04-30 | 2014-07-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 12 | 2014-07-30 | 2014-10-27 | 1.000 | — | — | — | +0.0287 | +0.0287 | +0.0000 | 63 |
| 252 | NVDA | 13 | 2014-10-28 | 2015-01-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 14 | 2015-01-29 | 2015-04-29 | 1.000 | — | — | — | +0.1120 | +0.4661 | +0.3542 | 63 |
| 252 | NVDA | 15 | 2015-04-30 | 2015-07-29 | 1.000 | — | — | — | +1.2507 | +1.2507 | +0.0000 | 63 |
| 252 | NVDA | 16 | 2015-07-30 | 2015-10-27 | 1.000 | — | — | — | +1.7159 | +1.7159 | +0.0000 | 63 |
| 252 | NVDA | 17 | 2015-10-28 | 2016-01-28 | 1.000 | — | — | — | +2.0927 | +2.0927 | +0.0000 | 63 |
| 252 | NVDA | 18 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +2.2989 | +2.2989 | +0.0000 | 63 |
| 252 | NVDA | 19 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +2.1498 | +2.1498 | +0.0000 | 63 |
| 252 | NVDA | 20 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +1.7832 | +1.7832 | +0.0000 | 63 |
| 252 | NVDA | 21 | 2016-10-27 | 2017-01-27 | 1.000 | — | — | — | +1.2762 | +1.2762 | +0.0000 | 63 |
| 252 | NVDA | 22 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +1.2460 | +1.2460 | +0.0000 | 63 |
| 252 | NVDA | 23 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.7668 | +0.7668 | +0.0000 | 63 |
| 252 | NVDA | 24 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.4890 | +0.4890 | +0.0000 | 63 |
| 252 | NVDA | 25 | 2017-10-27 | 2018-01-29 | 0.111 | 0.5000 | 0.5000 | +0.0000 | -0.2334 | -0.2334 | +0.0000 | 63 |
| 252 | NVDA | 26 | 2018-01-30 | 2018-04-30 | 0.000 | — | — | — | -0.2732 | -0.2732 | +0.0000 | 63 |
| 252 | NVDA | 27 | 2018-05-01 | 2018-07-30 | 0.000 | — | — | — | -0.3606 | -0.3606 | +0.0000 | 63 |
| 252 | NVDA | 28 | 2018-07-31 | 2018-10-26 | 0.032 | 0.5000 | 0.5000 | +0.0000 | -0.3137 | -0.3137 | +0.0000 | 63 |
| 252 | NVDA | 29 | 2018-10-29 | 2019-01-30 | 0.889 | 0.5000 | 0.5000 | +0.0000 | +0.4696 | +0.4696 | +0.0000 | 63 |
| 252 | NVDA | 30 | 2019-01-31 | 2019-05-01 | 1.000 | — | — | — | +0.5691 | +0.5691 | +0.0000 | 63 |
| 252 | NVDA | 31 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +1.3262 | +1.3262 | +0.0000 | 63 |
| 252 | NVDA | 32 | 2019-08-01 | 2019-10-29 | 1.000 | — | — | — | +1.9200 | +1.9200 | +0.0000 | 63 |
| 252 | NVDA | 33 | 2019-10-30 | 2020-01-30 | 1.000 | — | — | — | +0.0000 | +0.0249 | +0.0249 | 63 |
| 252 | NVDA | 34 | 2020-01-31 | 2020-04-30 | 1.000 | — | — | — | +0.1668 | +0.1204 | -0.0464 | 63 |
| 252 | NVDA | 35 | 2020-05-01 | 2020-07-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 36 | 2020-07-31 | 2020-10-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 37 | 2020-10-29 | 2021-01-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 38 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 39 | 2021-05-03 | 2021-07-30 | 0.444 | 0.8724 | 0.7867 | -0.0857 | +0.0043 | +0.0262 | +0.0219 | 63 |
| 252 | NVDA | 40 | 2021-08-02 | 2021-10-28 | 0.000 | — | — | — | -0.3185 | -0.3185 | +0.0000 | 63 |
| 252 | NVDA | 41 | 2021-10-29 | 2022-01-28 | 0.000 | — | — | — | -0.4271 | -0.4271 | +0.0000 | 63 |
| 252 | NVDA | 42 | 2022-01-31 | 2022-04-29 | 0.540 | 0.5000 | 0.5000 | +0.0000 | +0.0594 | +0.0594 | +0.0000 | 63 |
| 252 | NVDA | 43 | 2022-05-02 | 2022-08-01 | 1.000 | — | — | — | +1.3261 | +1.3261 | +0.0000 | 63 |
| 252 | NVDA | 44 | 2022-08-02 | 2022-10-28 | 1.000 | — | — | — | +1.2157 | +1.2157 | +0.0000 | 63 |
| 252 | NVDA | 45 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +1.6083 | +1.3341 | -0.2742 | 63 |
| 252 | NVDA | 46 | 2023-02-01 | 2023-05-02 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 47 | 2023-05-03 | 2023-08-02 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 48 | 2023-08-03 | 2023-10-31 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 49 | 2023-11-01 | 2024-02-01 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 50 | 2024-02-02 | 2024-05-02 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 51 | 2024-05-03 | 2024-08-02 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | NVDA | 52 | 2024-08-05 | 2024-10-31 | 1.000 | — | — | — | +0.4926 | +0.4182 | -0.0743 | 63 |
| 252 | NVDA | 53 | 2024-11-01 | 2025-02-04 | 1.000 | — | — | — | +0.3431 | +0.3431 | +0.0000 | 63 |
| 252 | TSLA | 0 | 2015-01-23 | 2015-04-23 | 0.556 | 0.3806 | 0.3097 | -0.0709 | +0.0290 | +0.0290 | +0.0000 | 63 |
| 252 | TSLA | 1 | 2015-04-24 | 2015-07-23 | 0.111 | 0.2908 | 0.7449 | +0.4541 | -0.1270 | -0.1270 | +0.0000 | 63 |
| 252 | TSLA | 2 | 2015-07-24 | 2015-10-21 | 0.032 | 0.5615 | 0.8484 | +0.2869 | -0.1309 | -0.1309 | +0.0000 | 63 |
| 252 | TSLA | 3 | 2015-10-22 | 2016-01-22 | 0.206 | 0.5962 | 0.7623 | +0.1662 | -0.0697 | -0.0697 | +0.0000 | 63 |
| 252 | TSLA | 4 | 2016-01-25 | 2016-04-22 | 1.000 | — | — | — | +0.2867 | +0.3212 | +0.0345 | 63 |
| 252 | TSLA | 5 | 2016-04-25 | 2016-07-22 | 1.000 | — | — | — | +0.4308 | +0.4231 | -0.0077 | 63 |
| 252 | TSLA | 6 | 2016-07-25 | 2016-10-20 | 1.000 | — | — | — | +0.6247 | +0.6126 | -0.0121 | 63 |
| 252 | TSLA | 7 | 2016-10-21 | 2017-01-23 | 1.000 | — | — | — | +0.5590 | +0.5592 | +0.0002 | 63 |
| 252 | TSLA | 8 | 2017-01-24 | 2017-04-24 | 0.762 | 0.4750 | 0.5194 | +0.0444 | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | TSLA | 9 | 2017-04-25 | 2017-07-24 | 0.063 | 0.9915 | 0.9682 | -0.0233 | -0.0008 | -0.0068 | -0.0060 | 63 |
| 252 | TSLA | 10 | 2017-07-25 | 2017-10-20 | 0.079 | 0.5879 | 0.4172 | -0.1707 | -0.0035 | -0.0051 | -0.0016 | 63 |
| 252 | TSLA | 11 | 2017-10-23 | 2018-01-23 | 0.746 | 0.4382 | 0.7041 | +0.2660 | +0.0002 | +0.0556 | +0.0554 | 63 |
| 252 | TSLA | 12 | 2018-01-24 | 2018-04-24 | 0.079 | 0.7707 | 0.8638 | +0.0931 | -0.0799 | -0.0751 | +0.0048 | 63 |
| 252 | TSLA | 13 | 2018-04-25 | 2018-07-24 | 0.000 | — | — | — | -0.1122 | -0.2731 | -0.1610 | 63 |
| 252 | TSLA | 14 | 2018-07-25 | 2018-10-22 | 0.032 | 0.9303 | 0.8852 | -0.0451 | -0.0048 | -0.1708 | -0.1660 | 63 |
| 252 | TSLA | 15 | 2018-10-23 | 2019-01-24 | 0.587 | 0.7620 | 0.7957 | +0.0338 | +0.1616 | +0.1798 | +0.0183 | 63 |
| 252 | TSLA | 16 | 2019-01-25 | 2019-04-25 | 1.000 | — | — | — | +1.2771 | +1.2771 | +0.0000 | 63 |
| 252 | TSLA | 17 | 2019-04-26 | 2019-07-25 | 1.000 | — | — | — | +3.5593 | +3.5593 | +0.0000 | 63 |
| 252 | TSLA | 18 | 2019-07-26 | 2019-10-23 | 1.000 | — | — | — | +7.3005 | +7.3005 | +0.0000 | 63 |
| 252 | TSLA | 19 | 2019-10-24 | 2020-01-24 | 1.000 | — | — | — | +0.0000 | +0.0894 | +0.0894 | 63 |
| 252 | TSLA | 20 | 2020-01-27 | 2020-04-24 | 1.000 | — | — | — | +0.9737 | +1.8806 | +0.9069 | 63 |
| 252 | TSLA | 21 | 2020-04-27 | 2020-07-24 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | TSLA | 22 | 2020-07-27 | 2020-10-22 | 1.000 | — | — | — | +0.0000 | +0.0372 | +0.0372 | 63 |
| 252 | TSLA | 23 | 2020-10-23 | 2021-01-25 | 1.000 | — | — | — | +0.8871 | +0.8871 | +0.0000 | 63 |
| 252 | TSLA | 24 | 2021-01-26 | 2021-04-26 | 0.984 | 0.0968 | 0.2984 | +0.2016 | +0.0376 | +0.2995 | +0.2619 | 63 |
| 252 | TSLA | 25 | 2021-04-27 | 2021-07-26 | 0.984 | 0.3952 | 0.9194 | +0.5242 | +0.1697 | +0.1697 | +0.0000 | 63 |
| 252 | TSLA | 26 | 2021-07-27 | 2021-10-22 | 0.746 | 0.4441 | 0.5126 | +0.0685 | +0.1115 | +0.1115 | +0.0000 | 63 |
| 252 | TSLA | 27 | 2021-10-25 | 2022-01-24 | 0.000 | — | — | — | -0.5354 | -0.5354 | +0.0000 | 63 |
| 252 | TSLA | 28 | 2022-01-25 | 2022-04-25 | 0.000 | — | — | — | -0.3872 | -0.3872 | +0.0000 | 63 |
| 252 | TSLA | 29 | 2022-04-26 | 2022-07-26 | 0.460 | 0.8940 | 0.8433 | -0.0507 | -0.0683 | -0.0683 | +0.0000 | 63 |
| 252 | TSLA | 30 | 2022-07-27 | 2022-10-24 | 0.222 | 0.4745 | 0.5292 | +0.0547 | -0.0815 | -0.0815 | +0.0000 | 63 |
| 252 | TSLA | 31 | 2022-10-25 | 2023-01-25 | 0.905 | 0.7558 | 0.8596 | +0.1038 | +0.4818 | +0.4818 | +0.0000 | 63 |
| 252 | TSLA | 32 | 2023-01-26 | 2023-04-26 | 0.175 | 0.2150 | 0.2343 | +0.0192 | -0.0509 | -0.0509 | +0.0000 | 63 |
| 252 | TSLA | 33 | 2023-04-27 | 2023-07-27 | 0.222 | 0.8885 | 0.7996 | -0.0889 | -0.1020 | -0.1020 | +0.0000 | 63 |
| 252 | TSLA | 34 | 2023-07-28 | 2023-10-25 | 0.190 | 0.4526 | 0.4453 | -0.0074 | -0.0874 | -0.0874 | +0.0000 | 63 |
| 252 | TSLA | 35 | 2023-10-26 | 2024-01-26 | 1.000 | — | — | — | +0.6122 | +0.6122 | +0.0000 | 63 |
| 252 | TSLA | 36 | 2024-01-29 | 2024-04-26 | 1.000 | — | — | — | +0.6107 | +0.6107 | +0.0000 | 63 |
| 252 | TSLA | 37 | 2024-04-29 | 2024-07-29 | 1.000 | — | — | — | +0.0698 | +0.2924 | +0.2226 | 63 |
| 252 | TSLA | 38 | 2024-07-30 | 2024-10-25 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| 252 | TSLA | 39 | 2024-10-28 | 2025-01-29 | 0.984 | 0.9274 | 0.7661 | -0.1613 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 0 | 2011-01-26 | 2011-04-26 | 1.000 | — | — | — | +0.1216 | +0.1216 | +0.0000 | 63 |
| excess126 | AAPL | 1 | 2011-04-27 | 2011-07-26 | 1.000 | — | — | — | +0.0565 | +0.0629 | +0.0065 | 63 |
| excess126 | AAPL | 2 | 2011-07-27 | 2011-10-24 | 1.000 | — | — | — | +0.4246 | +0.4246 | +0.0000 | 63 |
| excess126 | AAPL | 3 | 2011-10-25 | 2012-01-25 | 1.000 | — | — | — | +0.4563 | +0.4563 | +0.0000 | 63 |
| excess126 | AAPL | 4 | 2012-01-26 | 2012-04-25 | 0.937 | 0.3729 | 0.7585 | +0.3856 | +0.1928 | +0.1928 | +0.0000 | 63 |
| excess126 | AAPL | 5 | 2012-04-26 | 2012-07-25 | 0.143 | 0.7634 | 0.9311 | +0.1677 | -0.0601 | -0.0601 | +0.0000 | 63 |
| excess126 | AAPL | 6 | 2012-07-26 | 2012-10-23 | 0.000 | — | — | — | -0.3163 | -0.3163 | +0.0000 | 63 |
| excess126 | AAPL | 7 | 2012-10-24 | 2013-01-28 | 0.000 | — | — | — | -0.1838 | -0.1838 | +0.0000 | 63 |
| excess126 | AAPL | 8 | 2013-01-29 | 2013-04-29 | 0.000 | — | — | — | +0.1270 | +0.1270 | +0.0000 | 63 |
| excess126 | AAPL | 9 | 2013-04-30 | 2013-07-29 | 0.016 | 0.9355 | 0.8065 | -0.1290 | +0.2677 | +0.2677 | +0.0000 | 63 |
| excess126 | AAPL | 10 | 2013-07-30 | 2013-10-25 | 0.032 | 0.0000 | 0.4672 | +0.4672 | +0.1047 | +0.1047 | +0.0000 | 63 |
| excess126 | AAPL | 11 | 2013-10-28 | 2014-01-28 | 0.667 | 0.4036 | 0.3010 | -0.1026 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 12 | 2014-01-29 | 2014-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 13 | 2014-04-30 | 2014-07-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 14 | 2014-07-30 | 2014-10-27 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 15 | 2014-10-28 | 2015-01-28 | 0.714 | 0.2043 | 0.0802 | -0.1241 | +0.0000 | +0.0153 | +0.0153 | 63 |
| excess126 | AAPL | 16 | 2015-01-29 | 2015-04-29 | 0.000 | — | — | — | -0.0486 | -0.0017 | +0.0469 | 63 |
| excess126 | AAPL | 17 | 2015-04-30 | 2015-07-29 | 0.000 | — | — | — | -0.1264 | -0.1264 | +0.0000 | 63 |
| excess126 | AAPL | 18 | 2015-07-30 | 2015-10-27 | 0.000 | — | — | — | +0.0000 | -0.0086 | -0.0086 | 63 |
| excess126 | AAPL | 19 | 2015-10-28 | 2016-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 20 | 2016-01-29 | 2016-04-28 | 0.000 | — | — | — | +0.0381 | +0.0180 | -0.0201 | 63 |
| excess126 | AAPL | 21 | 2016-04-29 | 2016-07-28 | 0.063 | 0.5932 | 0.9449 | +0.3517 | +0.1978 | +0.0105 | -0.1873 | 63 |
| excess126 | AAPL | 22 | 2016-07-29 | 2016-10-26 | 0.714 | 0.4475 | 0.4389 | -0.0086 | +0.1255 | +0.1365 | +0.0110 | 63 |
| excess126 | AAPL | 23 | 2016-10-27 | 2017-01-27 | 0.365 | 0.5049 | 0.5163 | +0.0114 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 24 | 2017-01-30 | 2017-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 25 | 2017-05-01 | 2017-07-28 | 0.397 | 0.5532 | 0.6974 | +0.1442 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 26 | 2017-07-31 | 2017-10-26 | 0.063 | 0.4852 | 0.3220 | -0.1631 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 27 | 2017-10-27 | 2018-01-29 | 0.063 | 0.3220 | 0.8305 | +0.5085 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 28 | 2018-01-30 | 2018-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 29 | 2018-05-01 | 2018-07-30 | 0.603 | 0.4695 | 0.3495 | -0.1200 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 30 | 2018-07-31 | 2018-10-26 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 31 | 2018-10-29 | 2019-01-30 | 0.683 | 0.9227 | 0.6035 | -0.3192 | +0.1677 | +0.1677 | +0.0000 | 63 |
| excess126 | AAPL | 32 | 2019-01-31 | 2019-05-01 | 1.000 | — | — | — | +0.1754 | +0.1584 | -0.0170 | 63 |
| excess126 | AAPL | 33 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +0.2430 | +0.1710 | -0.0721 | 63 |
| excess126 | AAPL | 34 | 2019-08-01 | 2019-10-29 | 0.095 | 0.6871 | 0.6798 | -0.0073 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 35 | 2019-10-30 | 2020-01-30 | 0.000 | — | — | — | +0.0723 | +0.0723 | +0.0000 | 63 |
| excess126 | AAPL | 36 | 2020-01-31 | 2020-04-30 | 0.238 | 0.6028 | 0.2569 | -0.3458 | +0.6759 | +0.6759 | +0.0000 | 63 |
| excess126 | AAPL | 37 | 2020-05-01 | 2020-07-30 | 0.159 | 0.2491 | 0.2991 | +0.0500 | +0.3368 | +0.3219 | -0.0149 | 63 |
| excess126 | AAPL | 38 | 2020-07-31 | 2020-10-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 39 | 2020-10-29 | 2021-01-29 | 0.000 | — | — | — | +0.0171 | +0.0291 | +0.0119 | 63 |
| excess126 | AAPL | 40 | 2021-02-01 | 2021-04-30 | 0.000 | — | — | — | +0.0983 | +0.1492 | +0.0508 | 63 |
| excess126 | AAPL | 41 | 2021-05-03 | 2021-07-30 | 0.524 | 0.2465 | 0.2995 | +0.0530 | +0.0214 | +0.0214 | +0.0000 | 63 |
| excess126 | AAPL | 42 | 2021-08-02 | 2021-10-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 43 | 2021-10-29 | 2022-01-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 44 | 2022-01-31 | 2022-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 45 | 2022-05-02 | 2022-08-01 | 1.000 | — | — | — | -0.0391 | -0.0378 | +0.0013 | 63 |
| excess126 | AAPL | 46 | 2022-08-02 | 2022-10-28 | 0.190 | 0.1912 | 0.1577 | -0.0335 | +0.0229 | +0.0229 | +0.0000 | 63 |
| excess126 | AAPL | 47 | 2022-10-31 | 2023-01-31 | 0.000 | — | — | — | +0.3201 | +0.3201 | +0.0000 | 63 |
| excess126 | AAPL | 48 | 2023-02-01 | 2023-05-02 | 0.000 | — | — | — | +0.1328 | +0.1328 | +0.0000 | 63 |
| excess126 | AAPL | 49 | 2023-05-03 | 2023-08-02 | 0.000 | — | — | — | +0.0351 | +0.0351 | +0.0000 | 63 |
| excess126 | AAPL | 50 | 2023-08-03 | 2023-10-31 | 0.000 | — | — | — | -0.0081 | -0.0081 | +0.0000 | 63 |
| excess126 | AAPL | 51 | 2023-11-01 | 2024-02-01 | 0.000 | — | — | — | +0.0986 | +0.0986 | +0.0000 | 63 |
| excess126 | AAPL | 52 | 2024-02-02 | 2024-05-02 | 0.968 | 0.7623 | 0.7582 | -0.0041 | +0.0748 | +0.2746 | +0.1998 | 63 |
| excess126 | AAPL | 53 | 2024-05-03 | 2024-08-02 | 0.063 | 0.7818 | 0.7987 | +0.0169 | +0.0104 | +0.0778 | +0.0674 | 63 |
| excess126 | AAPL | 54 | 2024-08-05 | 2024-10-31 | 0.048 | 0.4361 | 0.4611 | +0.0250 | +0.0000 | +0.0076 | +0.0076 | 63 |
| excess126 | AAPL | 55 | 2024-11-01 | 2025-02-04 | 0.000 | — | — | — | -0.0017 | +0.0000 | +0.0017 | 63 |
| excess126 | AAPL | 56 | 2025-02-05 | 2025-05-06 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AAPL | 57 | 2025-05-07 | 2025-08-06 | 0.889 | 0.4592 | 0.5000 | +0.0408 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 0 | 2011-01-27 | 2011-04-27 | 1.000 | — | — | — | +0.2279 | +0.2279 | +0.0000 | 63 |
| excess126 | AMZN | 1 | 2011-04-28 | 2011-07-27 | 0.190 | 0.5874 | 0.5212 | -0.0662 | +0.0059 | +0.0145 | +0.0087 | 63 |
| excess126 | AMZN | 2 | 2011-07-28 | 2011-10-25 | 0.000 | — | — | — | -0.1269 | -0.1269 | +0.0000 | 63 |
| excess126 | AMZN | 3 | 2011-10-26 | 2012-01-26 | 0.698 | 0.7177 | 0.6525 | -0.0652 | +0.1533 | +0.1533 | +0.0000 | 63 |
| excess126 | AMZN | 4 | 2012-01-27 | 2012-04-26 | 1.000 | — | — | — | +0.3030 | +0.3077 | +0.0047 | 63 |
| excess126 | AMZN | 5 | 2012-04-27 | 2012-07-26 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 6 | 2012-07-27 | 2012-10-24 | 0.825 | 0.3497 | 0.7395 | +0.3899 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 7 | 2012-10-25 | 2013-01-29 | 0.000 | — | — | — | +0.0596 | +0.0591 | -0.0006 | 63 |
| excess126 | AMZN | 8 | 2013-01-30 | 2013-04-30 | 0.000 | — | — | — | +0.1550 | +0.1550 | +0.0000 | 63 |
| excess126 | AMZN | 9 | 2013-05-01 | 2013-07-30 | 0.587 | 0.4641 | 0.4288 | -0.0353 | +0.3785 | +0.3785 | +0.0000 | 63 |
| excess126 | AMZN | 10 | 2013-07-31 | 2013-10-28 | 0.016 | 0.9194 | 0.8065 | -0.1129 | +0.1402 | +0.0000 | -0.1402 | 63 |
| excess126 | AMZN | 11 | 2013-10-29 | 2014-01-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 12 | 2014-01-30 | 2014-04-30 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 13 | 2014-05-01 | 2014-07-30 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 14 | 2014-07-31 | 2014-10-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 15 | 2014-10-29 | 2015-01-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 16 | 2015-01-30 | 2015-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 17 | 2015-05-01 | 2015-07-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 18 | 2015-07-31 | 2015-10-28 | 0.127 | 0.7159 | 0.4341 | -0.2818 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 19 | 2015-10-29 | 2016-01-29 | 0.889 | 0.5370 | 0.5446 | +0.0077 | +0.0334 | +0.0000 | -0.0334 | 63 |
| excess126 | AMZN | 20 | 2016-02-01 | 2016-04-29 | 0.984 | 0.1532 | 0.1613 | +0.0081 | +0.3868 | +0.0000 | -0.3868 | 63 |
| excess126 | AMZN | 21 | 2016-05-02 | 2016-07-29 | 0.000 | — | — | — | +0.0527 | +0.0000 | -0.0527 | 63 |
| excess126 | AMZN | 22 | 2016-08-01 | 2016-10-27 | 0.000 | — | — | — | +0.0915 | +0.0000 | -0.0915 | 63 |
| excess126 | AMZN | 23 | 2016-10-28 | 2017-01-30 | 0.032 | 0.6434 | 0.8730 | +0.2295 | +0.2707 | +0.2707 | +0.0000 | 63 |
| excess126 | AMZN | 24 | 2017-01-31 | 2017-05-01 | 0.000 | — | — | — | +0.0348 | +0.0274 | -0.0074 | 63 |
| excess126 | AMZN | 25 | 2017-05-02 | 2017-07-31 | 0.714 | 0.7512 | 0.6346 | -0.1167 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 26 | 2017-08-01 | 2017-10-27 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 27 | 2017-10-30 | 2018-01-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 28 | 2018-01-31 | 2018-05-01 | 0.968 | 0.5902 | 0.0000 | -0.5902 | +0.2723 | +0.2723 | +0.0000 | 63 |
| excess126 | AMZN | 29 | 2018-05-02 | 2018-07-31 | 0.968 | 0.9754 | 0.8689 | -0.1066 | -0.0480 | -0.0480 | +0.0000 | 63 |
| excess126 | AMZN | 30 | 2018-08-01 | 2018-10-29 | 0.476 | 0.2419 | 0.1732 | -0.0687 | -0.0696 | -0.0696 | +0.0000 | 63 |
| excess126 | AMZN | 31 | 2018-10-30 | 2019-01-31 | 0.921 | 0.8655 | 0.8500 | -0.0155 | +0.1255 | +0.0745 | -0.0509 | 63 |
| excess126 | AMZN | 32 | 2019-02-01 | 2019-05-02 | 0.413 | 0.0696 | 0.1221 | +0.0525 | +0.0230 | +0.0230 | +0.0000 | 63 |
| excess126 | AMZN | 33 | 2019-05-03 | 2019-08-01 | 0.000 | — | — | — | -0.0222 | -0.0192 | +0.0030 | 63 |
| excess126 | AMZN | 34 | 2019-08-02 | 2019-10-30 | 0.000 | — | — | — | +0.1564 | +0.1586 | +0.0022 | 63 |
| excess126 | AMZN | 35 | 2019-10-31 | 2020-01-31 | 0.444 | 0.1015 | 0.0990 | -0.0026 | +0.3378 | +0.3290 | -0.0089 | 63 |
| excess126 | AMZN | 36 | 2020-02-03 | 2020-05-01 | 0.286 | 0.0414 | 0.0210 | -0.0204 | +0.4639 | +0.4428 | -0.0211 | 63 |
| excess126 | AMZN | 37 | 2020-05-04 | 2020-07-31 | 0.000 | — | — | — | +0.0473 | +0.0083 | -0.0390 | 63 |
| excess126 | AMZN | 38 | 2020-08-03 | 2020-10-29 | 0.000 | — | — | — | +0.0174 | +0.0136 | -0.0039 | 63 |
| excess126 | AMZN | 39 | 2020-10-30 | 2021-02-01 | 0.000 | — | — | — | +0.0408 | +0.0372 | -0.0036 | 63 |
| excess126 | AMZN | 40 | 2021-02-02 | 2021-05-03 | 0.000 | — | — | — | +0.0005 | +0.0000 | -0.0005 | 63 |
| excess126 | AMZN | 41 | 2021-05-04 | 2021-08-02 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 42 | 2021-08-03 | 2021-10-29 | 0.016 | 0.4677 | 0.2500 | -0.2177 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 43 | 2021-11-01 | 2022-01-31 | 0.222 | 0.8251 | 0.7063 | -0.1188 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 44 | 2022-02-01 | 2022-05-02 | 0.762 | 0.5563 | 0.4278 | -0.1285 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 45 | 2022-05-03 | 2022-08-02 | 0.302 | 0.5550 | 0.5730 | +0.0179 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 46 | 2022-08-03 | 2022-10-31 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 47 | 2022-11-01 | 2023-02-01 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 48 | 2023-02-02 | 2023-05-03 | 0.222 | 0.4074 | 0.4774 | +0.0700 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 49 | 2023-05-04 | 2023-08-03 | 0.873 | 0.1830 | 0.1250 | -0.0580 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 50 | 2023-08-04 | 2023-11-01 | 0.762 | 0.4875 | 0.5264 | +0.0389 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 51 | 2023-11-02 | 2024-02-02 | 0.190 | 0.0784 | 0.0408 | -0.0376 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 52 | 2024-02-05 | 2024-05-03 | 0.000 | — | — | — | +0.0118 | +0.0214 | +0.0096 | 63 |
| excess126 | AMZN | 53 | 2024-05-06 | 2024-08-05 | 0.238 | 0.6875 | 0.8090 | +0.1215 | +0.0144 | +0.0499 | +0.0355 | 63 |
| excess126 | AMZN | 54 | 2024-08-06 | 2024-11-01 | 0.984 | 0.8226 | 0.8468 | +0.0242 | +0.0490 | +0.0931 | +0.0442 | 63 |
| excess126 | AMZN | 55 | 2024-11-04 | 2025-02-05 | 0.159 | 0.7283 | 0.7443 | +0.0160 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | AMZN | 56 | 2025-02-06 | 2025-05-07 | 0.000 | — | — | — | +0.0314 | +0.1111 | +0.0797 | 63 |
| excess126 | AMZN | 57 | 2025-05-08 | 2025-08-07 | 0.000 | — | — | — | +0.0401 | +0.0759 | +0.0359 | 63 |
| excess126 | GOOGL | 0 | 2011-01-26 | 2011-04-26 | 0.222 | 0.5707 | 0.4286 | -0.1421 | +0.0129 | +0.0129 | +0.0000 | 0 |
| excess126 | GOOGL | 1 | 2011-04-27 | 2011-07-26 | 0.937 | 0.4174 | 0.7542 | +0.3369 | +0.0017 | +0.0045 | +0.0027 | 0 |
| excess126 | GOOGL | 2 | 2011-07-27 | 2011-10-24 | 0.175 | 0.3794 | 0.4878 | +0.1084 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 3 | 2011-10-25 | 2012-01-25 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 4 | 2012-01-26 | 2012-04-25 | 0.921 | 0.3207 | 0.1052 | -0.2155 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 5 | 2012-04-26 | 2012-07-25 | 1.000 | — | — | — | +0.0316 | +0.0042 | -0.0274 | 0 |
| excess126 | GOOGL | 6 | 2012-07-26 | 2012-10-23 | 0.841 | 0.4868 | 0.4264 | -0.0604 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 7 | 2012-10-24 | 2013-01-28 | 0.095 | 0.0365 | 0.0541 | +0.0175 | +0.0720 | +0.0706 | -0.0014 | 0 |
| excess126 | GOOGL | 8 | 2013-01-29 | 2013-04-29 | 0.000 | — | — | — | +0.1053 | +0.0998 | -0.0055 | 0 |
| excess126 | GOOGL | 9 | 2013-04-30 | 2013-07-29 | 0.016 | 0.0242 | 0.1532 | +0.1290 | +0.2158 | +0.2197 | +0.0039 | 0 |
| excess126 | GOOGL | 10 | 2013-07-30 | 2013-10-25 | 0.889 | 0.1224 | 0.1403 | +0.0179 | +0.0002 | +0.0012 | +0.0010 | 0 |
| excess126 | GOOGL | 11 | 2013-10-28 | 2014-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 12 | 2014-01-29 | 2014-04-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 13 | 2014-04-30 | 2014-07-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 14 | 2014-07-30 | 2014-10-27 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 15 | 2014-10-28 | 2015-01-28 | 0.127 | 0.0455 | 0.0977 | +0.0523 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 16 | 2015-01-29 | 2015-04-29 | 0.889 | 0.5000 | 0.5536 | +0.0536 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 17 | 2015-04-30 | 2015-07-29 | 0.984 | 0.6371 | 0.7177 | +0.0806 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 18 | 2015-07-30 | 2015-10-27 | 0.571 | 0.5041 | 0.3966 | -0.1075 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess126 | GOOGL | 19 | 2015-10-28 | 2016-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 61 |
| excess126 | GOOGL | 20 | 2016-01-29 | 2016-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 21 | 2016-04-29 | 2016-07-28 | 0.000 | — | — | — | +0.0013 | +0.0000 | -0.0013 | 63 |
| excess126 | GOOGL | 22 | 2016-07-29 | 2016-10-26 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 23 | 2016-10-27 | 2017-01-27 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 24 | 2017-01-30 | 2017-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 25 | 2017-05-01 | 2017-07-28 | 0.032 | 0.4836 | 0.5000 | +0.0164 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 26 | 2017-07-31 | 2017-10-26 | 0.016 | 0.5000 | 0.5000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 27 | 2017-10-27 | 2018-01-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 28 | 2018-01-30 | 2018-04-30 | 0.190 | 0.5850 | 0.4902 | -0.0948 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 29 | 2018-05-01 | 2018-07-30 | 0.810 | 0.6315 | 0.7059 | +0.0743 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 30 | 2018-07-31 | 2018-10-26 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 31 | 2018-10-29 | 2019-01-30 | 0.349 | 0.3492 | 0.3448 | -0.0044 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 32 | 2019-01-31 | 2019-05-01 | 0.048 | 0.8806 | 0.8750 | -0.0056 | +0.0040 | +0.0000 | -0.0040 | 63 |
| excess126 | GOOGL | 33 | 2019-05-02 | 2019-07-31 | 0.000 | — | — | — | +0.2005 | +0.2005 | +0.0000 | 63 |
| excess126 | GOOGL | 34 | 2019-08-01 | 2019-10-29 | 0.000 | — | — | — | +0.0661 | +0.0661 | +0.0000 | 63 |
| excess126 | GOOGL | 35 | 2019-10-30 | 2020-01-30 | 0.000 | — | — | — | +0.0189 | +0.0000 | -0.0189 | 63 |
| excess126 | GOOGL | 36 | 2020-01-31 | 2020-04-30 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 37 | 2020-05-01 | 2020-07-30 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 38 | 2020-07-31 | 2020-10-28 | 0.857 | 0.3724 | 0.2562 | -0.1163 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 39 | 2020-10-29 | 2021-01-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 40 | 2021-02-01 | 2021-04-30 | 0.937 | 0.6017 | 0.1674 | -0.4343 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 41 | 2021-05-03 | 2021-07-30 | 0.000 | — | — | — | +0.1464 | +0.0000 | -0.1464 | 63 |
| excess126 | GOOGL | 42 | 2021-08-02 | 2021-10-28 | 0.111 | 0.4247 | 0.5740 | +0.1492 | -0.0448 | -0.0448 | +0.0000 | 63 |
| excess126 | GOOGL | 43 | 2021-10-29 | 2022-01-28 | 0.968 | 0.5287 | 0.4549 | -0.0738 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 44 | 2022-01-31 | 2022-04-29 | 0.413 | 0.4465 | 0.6622 | +0.2157 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 45 | 2022-05-02 | 2022-08-01 | 0.460 | 0.2591 | 0.4559 | +0.1968 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 46 | 2022-08-02 | 2022-10-28 | 0.000 | — | — | — | +0.0120 | +0.0141 | +0.0021 | 63 |
| excess126 | GOOGL | 47 | 2022-10-31 | 2023-01-31 | 0.000 | — | — | — | +0.3031 | +0.3031 | +0.0000 | 63 |
| excess126 | GOOGL | 48 | 2023-02-01 | 2023-05-02 | 0.127 | 0.5580 | 0.6114 | +0.0534 | +0.3334 | +0.3334 | +0.0000 | 63 |
| excess126 | GOOGL | 49 | 2023-05-03 | 2023-08-02 | 0.429 | 0.1960 | 0.2022 | +0.0062 | +0.0198 | +0.0028 | -0.0170 | 63 |
| excess126 | GOOGL | 50 | 2023-08-03 | 2023-10-31 | 0.032 | 0.9262 | 0.9877 | +0.0615 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 51 | 2023-11-01 | 2024-02-01 | 0.206 | 0.0100 | 0.0808 | +0.0708 | +0.0118 | +0.0020 | -0.0098 | 63 |
| excess126 | GOOGL | 52 | 2024-02-02 | 2024-05-02 | 0.175 | 0.5568 | 0.4747 | -0.0822 | +0.0955 | +0.0968 | +0.0013 | 63 |
| excess126 | GOOGL | 53 | 2024-05-03 | 2024-08-02 | 0.000 | — | — | — | +0.0480 | +0.0480 | +0.0000 | 63 |
| excess126 | GOOGL | 54 | 2024-08-05 | 2024-10-31 | 0.492 | 0.3402 | 0.3916 | +0.0514 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 55 | 2024-11-01 | 2025-02-04 | 0.143 | 0.6595 | 0.5319 | -0.1276 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 56 | 2025-02-05 | 2025-05-06 | 0.905 | 0.2368 | 0.8158 | +0.5789 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | GOOGL | 57 | 2025-05-07 | 2025-08-06 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 0 | 2016-06-15 | 2016-09-13 | 0.000 | — | — | — | +0.0655 | +0.0655 | +0.0000 | 63 |
| excess126 | META | 1 | 2016-09-14 | 2016-12-12 | 0.000 | — | — | — | +0.1310 | +0.0151 | -0.1159 | 63 |
| excess126 | META | 2 | 2016-12-13 | 2017-03-15 | 0.333 | 0.2948 | 0.4478 | +0.1531 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 3 | 2017-03-16 | 2017-06-14 | 0.317 | 0.3849 | 0.9116 | +0.5267 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 4 | 2017-06-15 | 2017-09-13 | 0.222 | 0.6152 | 0.1086 | -0.5066 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 5 | 2017-09-14 | 2017-12-12 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 6 | 2017-12-13 | 2018-03-15 | 0.127 | 0.6852 | 0.4148 | -0.2705 | +0.0296 | +0.0296 | +0.0000 | 63 |
| excess126 | META | 7 | 2018-03-16 | 2018-06-14 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 8 | 2018-06-15 | 2018-09-13 | 0.508 | 0.3750 | 0.4995 | +0.1245 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 9 | 2018-09-14 | 2018-12-13 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 10 | 2018-12-14 | 2019-03-18 | 0.984 | 0.3629 | 0.8871 | +0.5242 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 11 | 2019-03-19 | 2019-06-17 | 0.302 | 0.4910 | 0.8798 | +0.3888 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 12 | 2019-06-18 | 2019-09-16 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 13 | 2019-09-17 | 2019-12-13 | 0.000 | — | — | — | +0.0000 | -0.0037 | -0.0037 | 63 |
| excess126 | META | 14 | 2019-12-16 | 2020-03-17 | 0.000 | — | — | — | +0.0220 | +0.0220 | +0.0000 | 63 |
| excess126 | META | 15 | 2020-03-18 | 2020-06-16 | 0.000 | — | — | — | +0.3401 | +0.2575 | -0.0826 | 63 |
| excess126 | META | 16 | 2020-06-17 | 2020-09-15 | 0.000 | — | — | — | -0.0004 | +0.0000 | +0.0004 | 63 |
| excess126 | META | 17 | 2020-09-16 | 2020-12-14 | 0.286 | 0.4753 | 0.4074 | -0.0679 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 18 | 2020-12-15 | 2021-03-17 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 19 | 2021-03-18 | 2021-06-16 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 20 | 2021-06-17 | 2021-09-15 | 0.000 | — | — | — | +0.0000 | -0.1220 | -0.1220 | 63 |
| excess126 | META | 21 | 2021-09-16 | 2021-12-14 | 0.000 | — | — | — | -0.3872 | -0.3942 | -0.0070 | 63 |
| excess126 | META | 22 | 2021-12-15 | 2022-03-16 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 23 | 2022-03-17 | 2022-06-15 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 24 | 2022-06-16 | 2022-09-15 | 0.571 | 0.4727 | 0.4444 | -0.0283 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 25 | 2022-09-16 | 2022-12-14 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 26 | 2022-12-15 | 2023-03-17 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 27 | 2023-03-20 | 2023-06-16 | 1.000 | — | — | — | +0.0370 | +0.1535 | +0.1165 | 63 |
| excess126 | META | 28 | 2023-06-20 | 2023-09-18 | 1.000 | — | — | — | +0.0504 | +0.0709 | +0.0205 | 63 |
| excess126 | META | 29 | 2023-09-19 | 2023-12-15 | 1.000 | — | — | — | +0.0000 | +0.0096 | +0.0096 | 63 |
| excess126 | META | 30 | 2023-12-18 | 2024-03-19 | 0.254 | 0.0977 | 0.2201 | +0.1223 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 31 | 2024-03-20 | 2024-06-18 | 0.143 | 0.3930 | 0.2706 | -0.1224 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 32 | 2024-06-20 | 2024-09-18 | 0.841 | 0.5906 | 0.5811 | -0.0094 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | META | 33 | 2024-09-19 | 2024-12-17 | 0.810 | 0.3448 | 0.5891 | +0.2443 | +0.0445 | +0.0410 | -0.0036 | 63 |
| excess126 | META | 34 | 2024-12-18 | 2025-03-21 | 0.508 | 0.2409 | 0.1981 | -0.0428 | +0.0851 | +0.0541 | -0.0310 | 63 |
| excess126 | META | 35 | 2025-03-24 | 2025-06-23 | 0.000 | — | — | — | +0.1320 | +0.1320 | +0.0000 | 63 |
| excess126 | META | 36 | 2025-06-24 | 2025-09-22 | 0.000 | — | — | — | -0.1207 | -0.1216 | -0.0009 | 63 |
| excess126 | MSFT | 0 | 2011-01-26 | 2011-04-26 | 0.571 | 0.3807 | 0.5000 | +0.1193 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 1 | 2011-04-27 | 2011-07-26 | 0.619 | 0.5000 | 0.5000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 2 | 2011-07-27 | 2011-10-24 | 0.905 | 0.5000 | 0.5088 | +0.0088 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 3 | 2011-10-25 | 2012-01-25 | 0.762 | 0.0187 | 0.0208 | +0.0021 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 4 | 2012-01-26 | 2012-04-25 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 5 | 2012-04-26 | 2012-07-25 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 6 | 2012-07-26 | 2012-10-23 | 0.016 | 0.3952 | 0.2581 | -0.1371 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 7 | 2012-10-24 | 2013-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 8 | 2013-01-29 | 2013-04-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 9 | 2013-04-30 | 2013-07-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 10 | 2013-07-30 | 2013-10-25 | 0.413 | 0.1237 | 0.1715 | +0.0478 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 11 | 2013-10-28 | 2014-01-28 | 0.317 | 0.2442 | 0.1814 | -0.0628 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 12 | 2014-01-29 | 2014-04-29 | 0.921 | 0.6793 | 0.4224 | -0.2569 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 13 | 2014-04-30 | 2014-07-29 | 0.968 | 0.6803 | 0.1803 | -0.5000 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 14 | 2014-07-30 | 2014-10-27 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 15 | 2014-10-28 | 2015-01-28 | 0.000 | — | — | — | -0.0012 | +0.0000 | +0.0012 | 63 |
| excess126 | MSFT | 16 | 2015-01-29 | 2015-04-29 | 0.016 | 0.7097 | 0.9677 | +0.2581 | +0.0400 | +0.0193 | -0.0207 | 63 |
| excess126 | MSFT | 17 | 2015-04-30 | 2015-07-29 | 0.397 | 0.1605 | 0.2216 | +0.0611 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 18 | 2015-07-30 | 2015-10-27 | 0.921 | 0.4776 | 0.6586 | +0.1810 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 19 | 2015-10-28 | 2016-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 20 | 2016-01-29 | 2016-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 21 | 2016-04-29 | 2016-07-28 | 0.190 | 0.4175 | 0.3807 | -0.0368 | +0.0928 | +0.1453 | +0.0525 | 63 |
| excess126 | MSFT | 22 | 2016-07-29 | 2016-10-26 | 0.000 | — | — | — | +0.0025 | +0.0000 | -0.0025 | 63 |
| excess126 | MSFT | 23 | 2016-10-27 | 2017-01-27 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 24 | 2017-01-30 | 2017-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 25 | 2017-05-01 | 2017-07-28 | 0.889 | 0.4120 | 0.1212 | -0.2908 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 26 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 27 | 2017-10-27 | 2018-01-29 | 0.873 | 0.5614 | 0.5545 | -0.0068 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 28 | 2018-01-30 | 2018-04-30 | 1.000 | — | — | — | +0.2002 | +0.2002 | +0.0000 | 63 |
| excess126 | MSFT | 29 | 2018-05-01 | 2018-07-30 | 1.000 | — | — | — | +0.0567 | +0.0567 | +0.0000 | 63 |
| excess126 | MSFT | 30 | 2018-07-31 | 2018-10-26 | 1.000 | — | — | — | +0.0588 | +0.0588 | +0.0000 | 63 |
| excess126 | MSFT | 31 | 2018-10-29 | 2019-01-30 | 1.000 | — | — | — | +0.2684 | +0.2684 | +0.0000 | 63 |
| excess126 | MSFT | 32 | 2019-01-31 | 2019-05-01 | 0.968 | 0.7664 | 0.1434 | -0.6230 | +0.2047 | +0.2047 | +0.0000 | 63 |
| excess126 | MSFT | 33 | 2019-05-02 | 2019-07-31 | 0.095 | 0.7018 | 0.7208 | +0.0190 | +0.1796 | +0.1796 | +0.0000 | 63 |
| excess126 | MSFT | 34 | 2019-08-01 | 2019-10-29 | 0.000 | — | — | — | +0.2146 | +0.2146 | +0.0000 | 63 |
| excess126 | MSFT | 35 | 2019-10-30 | 2020-01-30 | 0.000 | — | — | — | +0.2606 | +0.2606 | +0.0000 | 63 |
| excess126 | MSFT | 36 | 2020-01-31 | 2020-04-30 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 37 | 2020-05-01 | 2020-07-30 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 38 | 2020-07-31 | 2020-10-28 | 0.016 | 0.9758 | 0.8065 | -0.1694 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 39 | 2020-10-29 | 2021-01-29 | 0.683 | 0.3581 | 0.4756 | +0.1174 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 40 | 2021-02-01 | 2021-04-30 | 0.460 | 0.6232 | 0.5137 | -0.1095 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 41 | 2021-05-03 | 2021-07-30 | 0.222 | 0.7464 | 0.6232 | -0.1232 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 42 | 2021-08-02 | 2021-10-28 | 0.492 | 0.3972 | 0.3493 | -0.0479 | +0.0046 | +0.0001 | -0.0045 | 63 |
| excess126 | MSFT | 43 | 2021-10-29 | 2022-01-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 44 | 2022-01-31 | 2022-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 45 | 2022-05-02 | 2022-08-01 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 46 | 2022-08-02 | 2022-10-28 | 0.349 | 0.8420 | 0.8742 | +0.0322 | -0.0117 | -0.0207 | -0.0090 | 63 |
| excess126 | MSFT | 47 | 2022-10-31 | 2023-01-31 | 0.000 | — | — | — | +0.3362 | +0.3796 | +0.0435 | 63 |
| excess126 | MSFT | 48 | 2023-02-01 | 2023-05-02 | 0.000 | — | — | — | +0.1102 | +0.1581 | +0.0479 | 63 |
| excess126 | MSFT | 49 | 2023-05-03 | 2023-08-02 | 0.460 | 0.6410 | 0.4772 | -0.1638 | +0.1464 | +0.1464 | +0.0000 | 63 |
| excess126 | MSFT | 50 | 2023-08-03 | 2023-10-31 | 0.571 | 0.2438 | 0.1939 | -0.0499 | +0.2704 | +0.2704 | +0.0000 | 63 |
| excess126 | MSFT | 51 | 2023-11-01 | 2024-02-01 | 0.000 | — | — | — | +0.1562 | +0.1562 | +0.0000 | 63 |
| excess126 | MSFT | 52 | 2024-02-02 | 2024-05-02 | 0.000 | — | — | — | +0.0191 | +0.0191 | +0.0000 | 63 |
| excess126 | MSFT | 53 | 2024-05-03 | 2024-08-02 | 0.000 | — | — | — | -0.0080 | -0.0080 | +0.0000 | 63 |
| excess126 | MSFT | 54 | 2024-08-05 | 2024-10-31 | 0.095 | 0.1096 | 0.2909 | +0.1813 | +0.0010 | +0.0000 | -0.0010 | 63 |
| excess126 | MSFT | 55 | 2024-11-01 | 2025-02-04 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 56 | 2025-02-05 | 2025-05-06 | 0.333 | 0.5527 | 0.5119 | -0.0408 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | MSFT | 57 | 2025-05-07 | 2025-08-06 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 0 | 2011-01-26 | 2011-04-26 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 1 | 2011-04-27 | 2011-07-26 | 0.048 | 0.9250 | 0.8778 | -0.0472 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 2 | 2011-07-27 | 2011-10-24 | 0.254 | 0.7786 | 0.6177 | -0.1609 | +0.0038 | +0.0248 | +0.0210 | 63 |
| excess126 | NVDA | 3 | 2011-10-25 | 2012-01-25 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 4 | 2012-01-26 | 2012-04-25 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 5 | 2012-04-26 | 2012-07-25 | 0.048 | 0.1778 | 0.2111 | +0.0333 | -0.0152 | -0.0152 | +0.0000 | 63 |
| excess126 | NVDA | 6 | 2012-07-26 | 2012-10-23 | 0.000 | — | — | — | -0.0609 | -0.0490 | +0.0119 | 63 |
| excess126 | NVDA | 7 | 2012-10-24 | 2013-01-28 | 0.000 | — | — | — | +0.1346 | +0.1346 | +0.0000 | 63 |
| excess126 | NVDA | 8 | 2013-01-29 | 2013-04-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 9 | 2013-04-30 | 2013-07-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 10 | 2013-07-30 | 2013-10-25 | 0.317 | 0.7430 | 0.6622 | -0.0808 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 11 | 2013-10-28 | 2014-01-28 | 0.889 | 0.6071 | 0.7704 | +0.1633 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 12 | 2014-01-29 | 2014-04-29 | 0.063 | 0.2881 | 0.2373 | -0.0508 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 13 | 2014-04-30 | 2014-07-29 | 0.476 | 0.7727 | 0.8429 | +0.0702 | +0.0000 | +0.0185 | +0.0185 | 63 |
| excess126 | NVDA | 14 | 2014-07-30 | 2014-10-27 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 15 | 2014-10-28 | 2015-01-28 | 0.159 | 0.5179 | 0.4943 | -0.0236 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 16 | 2015-01-29 | 2015-04-29 | 0.286 | 0.4642 | 0.5512 | +0.0870 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 17 | 2015-04-30 | 2015-07-29 | 1.000 | — | — | — | +0.2525 | +0.2700 | +0.0175 | 63 |
| excess126 | NVDA | 18 | 2015-07-30 | 2015-10-27 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 19 | 2015-10-28 | 2016-01-28 | 1.000 | — | — | — | +0.1474 | +0.0703 | -0.0771 | 63 |
| excess126 | NVDA | 20 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +0.9658 | +0.8661 | -0.0998 | 63 |
| excess126 | NVDA | 21 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +1.0466 | +1.0466 | +0.0000 | 63 |
| excess126 | NVDA | 22 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +0.6702 | +0.6702 | +0.0000 | 63 |
| excess126 | NVDA | 23 | 2016-10-27 | 2017-01-27 | 0.984 | 0.3871 | 0.4032 | +0.0161 | +0.5455 | +0.5455 | +0.0000 | 63 |
| excess126 | NVDA | 24 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +0.6813 | +0.6813 | +0.0000 | 63 |
| excess126 | NVDA | 25 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.4738 | +0.4738 | +0.0000 | 63 |
| excess126 | NVDA | 26 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.3452 | +0.3452 | +0.0000 | 63 |
| excess126 | NVDA | 27 | 2017-10-27 | 2018-01-29 | 0.794 | 0.0862 | 0.2600 | +0.1738 | +0.2056 | +0.2056 | +0.0000 | 63 |
| excess126 | NVDA | 28 | 2018-01-30 | 2018-04-30 | 0.381 | 0.4834 | 0.5016 | +0.0182 | +0.1068 | +0.1068 | +0.0000 | 63 |
| excess126 | NVDA | 29 | 2018-05-01 | 2018-07-30 | 0.000 | — | — | — | -0.3621 | -0.3621 | +0.0000 | 63 |
| excess126 | NVDA | 30 | 2018-07-31 | 2018-10-26 | 0.000 | — | — | — | -0.0878 | -0.3276 | -0.2398 | 63 |
| excess126 | NVDA | 31 | 2018-10-29 | 2019-01-30 | 0.111 | 0.7781 | 0.7526 | -0.0255 | +0.0236 | +0.0236 | +0.0000 | 63 |
| excess126 | NVDA | 32 | 2019-01-31 | 2019-05-01 | 0.254 | 0.2680 | 0.2693 | +0.0013 | +0.0404 | +0.0404 | +0.0000 | 63 |
| excess126 | NVDA | 33 | 2019-05-02 | 2019-07-31 | 0.968 | 0.5820 | 0.0369 | -0.5451 | +0.4281 | +0.4281 | +0.0000 | 63 |
| excess126 | NVDA | 34 | 2019-08-01 | 2019-10-29 | 0.889 | 0.5867 | 0.6199 | +0.0332 | +0.5086 | +0.5086 | +0.0000 | 63 |
| excess126 | NVDA | 35 | 2019-10-30 | 2020-01-30 | 1.000 | — | — | — | +0.2875 | +0.2379 | -0.0496 | 63 |
| excess126 | NVDA | 36 | 2020-01-31 | 2020-04-30 | 0.984 | 0.5161 | 0.6855 | +0.1694 | +0.0000 | +0.0513 | +0.0513 | 63 |
| excess126 | NVDA | 37 | 2020-05-01 | 2020-07-30 | 0.206 | 0.4492 | 0.0315 | -0.4177 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 38 | 2020-07-31 | 2020-10-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 39 | 2020-10-29 | 2021-01-29 | 0.746 | 0.3783 | 0.3590 | -0.0193 | +0.3257 | +0.2254 | -0.1002 | 63 |
| excess126 | NVDA | 40 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 41 | 2021-05-03 | 2021-07-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 42 | 2021-08-02 | 2021-10-28 | 0.889 | 0.6161 | 0.8227 | +0.2066 | +0.1175 | +0.0838 | -0.0338 | 63 |
| excess126 | NVDA | 43 | 2021-10-29 | 2022-01-28 | 0.000 | — | — | — | -0.3996 | -0.3996 | +0.0000 | 63 |
| excess126 | NVDA | 44 | 2022-01-31 | 2022-04-29 | 0.000 | — | — | — | -0.3868 | -0.3868 | +0.0000 | 63 |
| excess126 | NVDA | 45 | 2022-05-02 | 2022-08-01 | 0.937 | 0.9195 | 0.9131 | -0.0064 | -0.0432 | -0.0452 | -0.0020 | 63 |
| excess126 | NVDA | 46 | 2022-08-02 | 2022-10-28 | 1.000 | — | — | — | +0.7883 | +0.0000 | -0.7883 | 63 |
| excess126 | NVDA | 47 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +0.6499 | +0.0000 | -0.6499 | 63 |
| excess126 | NVDA | 48 | 2023-02-01 | 2023-05-02 | 1.000 | — | — | — | +0.3490 | +0.3822 | +0.0332 | 63 |
| excess126 | NVDA | 49 | 2023-05-03 | 2023-08-02 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 50 | 2023-08-03 | 2023-10-31 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 51 | 2023-11-01 | 2024-02-01 | 1.000 | — | — | — | +0.2263 | +0.0000 | -0.2263 | 63 |
| excess126 | NVDA | 52 | 2024-02-02 | 2024-05-02 | 1.000 | — | — | — | +0.4928 | +0.0000 | -0.4928 | 63 |
| excess126 | NVDA | 53 | 2024-05-03 | 2024-08-02 | 0.270 | 0.6445 | 0.5659 | -0.0786 | +0.2261 | +0.0143 | -0.2117 | 63 |
| excess126 | NVDA | 54 | 2024-08-05 | 2024-10-31 | 0.048 | 0.1583 | 0.1167 | -0.0417 | -0.0429 | -0.0429 | +0.0000 | 63 |
| excess126 | NVDA | 55 | 2024-11-01 | 2025-02-04 | 0.683 | 0.5000 | 0.5000 | +0.0000 | +0.1068 | +0.1068 | +0.0000 | 63 |
| excess126 | NVDA | 56 | 2025-02-05 | 2025-05-06 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | NVDA | 57 | 2025-05-07 | 2025-08-06 | 0.333 | 0.7574 | 0.8912 | +0.1338 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 0 | 2014-07-24 | 2014-10-21 | 0.000 | — | — | — | -0.1849 | -0.1895 | -0.0045 | 63 |
| excess126 | TSLA | 1 | 2014-10-22 | 2015-01-22 | 0.524 | 0.8076 | 0.8035 | -0.0040 | +0.1305 | +0.1305 | +0.0000 | 63 |
| excess126 | TSLA | 2 | 2015-01-23 | 2015-04-23 | 0.730 | 0.8696 | 0.8389 | -0.0307 | +0.1944 | +0.1181 | -0.0763 | 63 |
| excess126 | TSLA | 3 | 2015-04-24 | 2015-07-23 | 0.000 | — | — | — | -0.0005 | +0.0000 | +0.0005 | 63 |
| excess126 | TSLA | 4 | 2015-07-24 | 2015-10-21 | 0.048 | 1.0000 | 0.9833 | -0.0167 | +0.0227 | -0.0082 | -0.0309 | 63 |
| excess126 | TSLA | 5 | 2015-10-22 | 2016-01-22 | 0.127 | 0.7580 | 0.1659 | -0.5920 | +0.0083 | -0.0002 | -0.0086 | 63 |
| excess126 | TSLA | 6 | 2016-01-25 | 2016-04-22 | 0.127 | 0.8648 | 0.8830 | +0.0182 | +0.1136 | +0.1168 | +0.0032 | 63 |
| excess126 | TSLA | 7 | 2016-04-25 | 2016-07-22 | 0.000 | — | — | — | -0.0078 | -0.0104 | -0.0026 | 63 |
| excess126 | TSLA | 8 | 2016-07-25 | 2016-10-20 | 0.603 | 0.9474 | 0.9363 | -0.0111 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 9 | 2016-10-21 | 2017-01-23 | 1.000 | — | — | — | +0.1954 | +0.0319 | -0.1636 | 63 |
| excess126 | TSLA | 10 | 2017-01-24 | 2017-04-24 | 0.762 | 1.0000 | 0.9736 | -0.0264 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 11 | 2017-04-25 | 2017-07-24 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 12 | 2017-07-25 | 2017-10-20 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 13 | 2017-10-23 | 2018-01-23 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 14 | 2018-01-24 | 2018-04-24 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 15 | 2018-04-25 | 2018-07-24 | 0.952 | 0.3556 | 0.4722 | +0.1167 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 16 | 2018-07-25 | 2018-10-22 | 0.794 | 0.3162 | 0.3623 | +0.0462 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 17 | 2018-10-23 | 2019-01-24 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 18 | 2019-01-25 | 2019-04-25 | 0.000 | — | — | — | -0.0740 | -0.0424 | +0.0316 | 63 |
| excess126 | TSLA | 19 | 2019-04-26 | 2019-07-25 | 1.000 | — | — | — | +0.7381 | +0.7338 | -0.0044 | 63 |
| excess126 | TSLA | 20 | 2019-07-26 | 2019-10-23 | 1.000 | — | — | — | +1.5598 | +1.5074 | -0.0524 | 63 |
| excess126 | TSLA | 21 | 2019-10-24 | 2020-01-24 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 22 | 2020-01-27 | 2020-04-24 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 23 | 2020-04-27 | 2020-07-24 | 1.000 | — | — | — | +1.8985 | +0.0262 | -1.8723 | 63 |
| excess126 | TSLA | 24 | 2020-07-27 | 2020-10-22 | 1.000 | — | — | — | +0.8729 | +0.9277 | +0.0548 | 63 |
| excess126 | TSLA | 25 | 2020-10-23 | 2021-01-25 | 0.333 | 0.2823 | 0.1712 | -0.1111 | +0.1185 | +0.1185 | +0.0000 | 63 |
| excess126 | TSLA | 26 | 2021-01-26 | 2021-04-26 | 0.095 | 0.5965 | 0.5307 | -0.0658 | +0.0470 | +0.0470 | +0.0000 | 63 |
| excess126 | TSLA | 27 | 2021-04-27 | 2021-07-26 | 1.000 | — | — | — | +0.6748 | +0.6748 | +0.0000 | 63 |
| excess126 | TSLA | 28 | 2021-07-27 | 2021-10-22 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 29 | 2021-10-25 | 2022-01-24 | 0.333 | 0.5232 | 0.7041 | +0.1808 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 30 | 2022-01-25 | 2022-04-25 | 0.746 | 0.2753 | 0.2739 | -0.0013 | -0.0225 | -0.1013 | -0.0788 | 63 |
| excess126 | TSLA | 31 | 2022-04-26 | 2022-07-26 | 0.048 | 0.1083 | 0.1944 | +0.0861 | -0.3379 | -0.3379 | +0.0000 | 63 |
| excess126 | TSLA | 32 | 2022-07-27 | 2022-10-24 | 0.000 | — | — | — | -0.2013 | -0.3065 | -0.1052 | 63 |
| excess126 | TSLA | 33 | 2022-10-25 | 2023-01-25 | 0.381 | 0.0839 | 0.6752 | +0.5913 | +0.5067 | +0.5067 | +0.0000 | 63 |
| excess126 | TSLA | 34 | 2023-01-26 | 2023-04-26 | 0.381 | 0.9503 | 0.9001 | -0.0502 | +0.2032 | +0.2698 | +0.0665 | 63 |
| excess126 | TSLA | 35 | 2023-04-27 | 2023-07-27 | 0.333 | 0.9297 | 0.9410 | +0.0113 | +0.1046 | +0.0596 | -0.0451 | 63 |
| excess126 | TSLA | 36 | 2023-07-28 | 2023-10-25 | 0.000 | — | — | — | -0.0284 | -0.0063 | +0.0221 | 63 |
| excess126 | TSLA | 37 | 2023-10-26 | 2024-01-26 | 0.016 | 0.8790 | 0.8710 | -0.0081 | -0.0521 | +0.0135 | +0.0656 | 63 |
| excess126 | TSLA | 38 | 2024-01-29 | 2024-04-26 | 0.603 | 0.8074 | 0.9205 | +0.1132 | +0.2772 | +0.2702 | -0.0070 | 63 |
| excess126 | TSLA | 39 | 2024-04-29 | 2024-07-29 | 1.000 | — | — | — | +0.1551 | +0.4454 | +0.2903 | 63 |
| excess126 | TSLA | 40 | 2024-07-30 | 2024-10-25 | 0.968 | 0.8197 | 0.5041 | -0.3156 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 41 | 2024-10-28 | 2025-01-29 | 0.286 | 0.0519 | 0.1420 | +0.0901 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess126 | TSLA | 42 | 2025-01-30 | 2025-04-30 | 0.651 | 0.9928 | 0.9889 | -0.0039 | +0.0000 | +0.0080 | +0.0080 | 63 |
| excess126 | TSLA | 43 | 2025-05-01 | 2025-07-31 | 0.778 | 0.3987 | 0.5569 | +0.1582 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 0 | 2011-07-27 | 2011-10-24 | 1.000 | — | — | — | +0.6879 | +0.6879 | +0.0000 | 63 |
| excess252 | AAPL | 1 | 2011-10-25 | 2012-01-25 | 0.952 | 0.7111 | 0.4083 | -0.3028 | +0.3700 | +0.3700 | +0.0000 | 63 |
| excess252 | AAPL | 2 | 2012-01-26 | 2012-04-25 | 0.000 | — | — | — | -0.1815 | -0.1815 | +0.0000 | 63 |
| excess252 | AAPL | 3 | 2012-04-26 | 2012-07-25 | 0.000 | — | — | — | -0.2360 | -0.2360 | +0.0000 | 63 |
| excess252 | AAPL | 4 | 2012-07-26 | 2012-10-23 | 0.000 | — | — | — | -0.2321 | -0.2321 | +0.0000 | 63 |
| excess252 | AAPL | 5 | 2012-10-24 | 2013-01-28 | 0.000 | — | — | — | +0.0345 | +0.0345 | +0.0000 | 63 |
| excess252 | AAPL | 6 | 2013-01-29 | 2013-04-29 | 0.000 | — | — | — | +0.2432 | +0.2432 | +0.0000 | 63 |
| excess252 | AAPL | 7 | 2013-04-30 | 2013-07-29 | 0.206 | 0.6023 | 0.6631 | +0.0608 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 8 | 2013-07-30 | 2013-10-25 | 0.778 | 0.3593 | 0.4169 | +0.0576 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 9 | 2013-10-28 | 2014-01-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 10 | 2014-01-29 | 2014-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 11 | 2014-04-30 | 2014-07-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 12 | 2014-07-30 | 2014-10-27 | 0.127 | 0.5114 | 0.6875 | +0.1761 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 13 | 2014-10-28 | 2015-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 14 | 2015-01-29 | 2015-04-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 15 | 2015-04-30 | 2015-07-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 16 | 2015-07-30 | 2015-10-27 | 0.000 | — | — | — | +0.0000 | -0.0051 | -0.0051 | 63 |
| excess252 | AAPL | 17 | 2015-10-28 | 2016-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 18 | 2016-01-29 | 2016-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 19 | 2016-04-29 | 2016-07-28 | 0.111 | 0.6811 | 0.7092 | +0.0281 | +0.0000 | +0.0755 | +0.0755 | 63 |
| excess252 | AAPL | 20 | 2016-07-29 | 2016-10-26 | 0.016 | 1.0000 | 0.9839 | -0.0161 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 21 | 2016-10-27 | 2017-01-27 | 0.048 | 0.4361 | 0.6389 | +0.2028 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 22 | 2017-01-30 | 2017-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 23 | 2017-05-01 | 2017-07-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 24 | 2017-07-31 | 2017-10-26 | 0.683 | 0.5000 | 0.4105 | -0.0895 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 25 | 2017-10-27 | 2018-01-29 | 0.349 | 0.5100 | 0.5227 | +0.0127 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 26 | 2018-01-30 | 2018-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 27 | 2018-05-01 | 2018-07-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 28 | 2018-07-31 | 2018-10-26 | 0.921 | 0.3379 | 0.4103 | +0.0724 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 29 | 2018-10-29 | 2019-01-30 | 0.984 | 0.0403 | 0.1290 | +0.0887 | +0.3205 | +0.1460 | -0.1745 | 63 |
| excess252 | AAPL | 30 | 2019-01-31 | 2019-05-01 | 0.778 | 0.6844 | 0.7150 | +0.0306 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 31 | 2019-05-02 | 2019-07-31 | 0.000 | — | — | — | +0.7831 | +0.7831 | +0.0000 | 63 |
| excess252 | AAPL | 32 | 2019-08-01 | 2019-10-29 | 0.000 | — | — | — | +1.1546 | +1.1546 | +0.0000 | 63 |
| excess252 | AAPL | 33 | 2019-10-30 | 2020-01-30 | 0.000 | — | — | — | +0.4238 | +0.0852 | -0.3386 | 63 |
| excess252 | AAPL | 34 | 2020-01-31 | 2020-04-30 | 0.000 | — | — | — | +0.8145 | +0.8322 | +0.0177 | 63 |
| excess252 | AAPL | 35 | 2020-05-01 | 2020-07-30 | 0.000 | — | — | — | +0.5051 | +0.5566 | +0.0514 | 63 |
| excess252 | AAPL | 36 | 2020-07-31 | 2020-10-28 | 0.000 | — | — | — | +0.2781 | +0.2781 | +0.0000 | 63 |
| excess252 | AAPL | 37 | 2020-10-29 | 2021-01-29 | 0.016 | 0.4758 | 0.9677 | +0.4919 | +0.2255 | +0.0657 | -0.1598 | 63 |
| excess252 | AAPL | 38 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.1001 | +0.0828 | -0.0173 | 63 |
| excess252 | AAPL | 39 | 2021-05-03 | 2021-07-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 40 | 2021-08-02 | 2021-10-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 41 | 2021-10-29 | 2022-01-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 42 | 2022-01-31 | 2022-04-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AAPL | 43 | 2022-05-02 | 2022-08-01 | 0.238 | 0.7958 | 0.5597 | -0.2361 | +0.2675 | +0.2675 | +0.0000 | 63 |
| excess252 | AAPL | 44 | 2022-08-02 | 2022-10-28 | 0.000 | — | — | — | +0.1522 | +0.1522 | +0.0000 | 63 |
| excess252 | AAPL | 45 | 2022-10-31 | 2023-01-31 | 0.000 | — | — | — | +0.3617 | +0.3617 | +0.0000 | 63 |
| excess252 | AAPL | 46 | 2023-02-01 | 2023-05-02 | 0.000 | — | — | — | +0.1236 | +0.1236 | +0.0000 | 63 |
| excess252 | AAPL | 47 | 2023-05-03 | 2023-08-02 | 0.000 | — | — | — | +0.1333 | +0.1333 | +0.0000 | 63 |
| excess252 | AAPL | 48 | 2023-08-03 | 2023-10-31 | 0.000 | — | — | — | +0.2808 | +0.2808 | +0.0000 | 63 |
| excess252 | AAPL | 49 | 2023-11-01 | 2024-02-01 | 0.000 | — | — | — | +0.2602 | +0.1020 | -0.1582 | 63 |
| excess252 | AAPL | 50 | 2024-02-02 | 2024-05-02 | 0.730 | 0.5192 | 0.5793 | +0.0601 | +0.2543 | +0.2502 | -0.0041 | 63 |
| excess252 | AAPL | 51 | 2024-05-03 | 2024-08-02 | 0.000 | — | — | — | +0.0019 | +0.0019 | +0.0000 | 63 |
| excess252 | AAPL | 52 | 2024-08-05 | 2024-10-31 | 0.000 | — | — | — | +0.0000 | +0.0022 | +0.0022 | 63 |
| excess252 | AAPL | 53 | 2024-11-01 | 2025-02-04 | 0.032 | 0.9877 | 1.0000 | +0.0123 | +0.0253 | +0.0000 | -0.0253 | 63 |
| excess252 | AMZN | 0 | 2011-07-28 | 2011-10-25 | 0.000 | — | — | — | +0.1410 | +0.1410 | +0.0000 | 63 |
| excess252 | AMZN | 1 | 2011-10-26 | 2012-01-26 | 0.810 | 0.5735 | 0.5000 | -0.0735 | +0.3114 | +0.3114 | +0.0000 | 63 |
| excess252 | AMZN | 2 | 2012-01-27 | 2012-04-26 | 1.000 | — | — | — | +0.4057 | +0.4057 | +0.0000 | 63 |
| excess252 | AMZN | 3 | 2012-04-27 | 2012-07-26 | 0.000 | — | — | — | +0.1119 | +0.0390 | -0.0729 | 63 |
| excess252 | AMZN | 4 | 2012-07-27 | 2012-10-24 | 0.000 | — | — | — | +0.0452 | +0.0371 | -0.0080 | 63 |
| excess252 | AMZN | 5 | 2012-10-25 | 2013-01-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 6 | 2013-01-30 | 2013-04-30 | 0.000 | — | — | — | +0.0320 | +0.0875 | +0.0554 | 63 |
| excess252 | AMZN | 7 | 2013-05-01 | 2013-07-30 | 0.000 | — | — | — | +0.1608 | +0.1608 | +0.0000 | 63 |
| excess252 | AMZN | 8 | 2013-07-31 | 2013-10-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 9 | 2013-10-29 | 2014-01-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 10 | 2014-01-30 | 2014-04-30 | 0.079 | 0.8759 | 0.9155 | +0.0397 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 11 | 2014-05-01 | 2014-07-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 12 | 2014-07-31 | 2014-10-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 13 | 2014-10-29 | 2015-01-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 14 | 2015-01-30 | 2015-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 15 | 2015-05-01 | 2015-07-30 | 0.984 | 0.0484 | 0.0242 | -0.0242 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 16 | 2015-07-31 | 2015-10-28 | 0.984 | 0.6290 | 0.0242 | -0.6048 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 17 | 2015-10-29 | 2016-01-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 18 | 2016-02-01 | 2016-04-29 | 0.127 | 0.7398 | 0.2545 | -0.4852 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 19 | 2016-05-02 | 2016-07-29 | 0.000 | — | — | — | +0.3747 | +0.0254 | -0.3493 | 63 |
| excess252 | AMZN | 20 | 2016-08-01 | 2016-10-27 | 0.000 | — | — | — | +0.2343 | +0.0000 | -0.2343 | 63 |
| excess252 | AMZN | 21 | 2016-10-28 | 2017-01-30 | 0.397 | 0.0937 | 0.1479 | +0.0542 | +0.5425 | +0.4816 | -0.0609 | 63 |
| excess252 | AMZN | 22 | 2017-01-31 | 2017-05-01 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 23 | 2017-05-02 | 2017-07-31 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 24 | 2017-08-01 | 2017-10-27 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 25 | 2017-10-30 | 2018-01-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 26 | 2018-01-31 | 2018-05-01 | 1.000 | — | — | — | +0.0136 | +0.0100 | -0.0036 | 63 |
| excess252 | AMZN | 27 | 2018-05-02 | 2018-07-31 | 1.000 | — | — | — | +0.0988 | +0.1035 | +0.0047 | 63 |
| excess252 | AMZN | 28 | 2018-08-01 | 2018-10-29 | 0.302 | 0.9982 | 0.9785 | -0.0197 | -0.0543 | -0.0543 | +0.0000 | 63 |
| excess252 | AMZN | 29 | 2018-10-30 | 2019-01-31 | 0.000 | — | — | — | +0.1317 | +0.1317 | +0.0000 | 63 |
| excess252 | AMZN | 30 | 2019-02-01 | 2019-05-02 | 0.000 | — | — | — | +0.1779 | +0.1779 | +0.0000 | 63 |
| excess252 | AMZN | 31 | 2019-05-03 | 2019-08-01 | 0.000 | — | — | — | +0.4236 | +0.4236 | +0.0000 | 63 |
| excess252 | AMZN | 32 | 2019-08-02 | 2019-10-30 | 0.000 | — | — | — | +0.8083 | +0.8083 | +0.0000 | 63 |
| excess252 | AMZN | 33 | 2019-10-31 | 2020-01-31 | 0.000 | — | — | — | +0.7537 | +0.7431 | -0.0105 | 63 |
| excess252 | AMZN | 34 | 2020-02-03 | 2020-05-01 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 35 | 2020-05-04 | 2020-07-31 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 36 | 2020-08-03 | 2020-10-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 37 | 2020-10-30 | 2021-02-01 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 38 | 2021-02-02 | 2021-05-03 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 39 | 2021-05-04 | 2021-08-02 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 40 | 2021-08-03 | 2021-10-29 | 0.079 | 0.4569 | 0.5000 | +0.0431 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 41 | 2021-11-01 | 2022-01-31 | 0.016 | 0.5000 | 0.5000 | +0.0000 | -0.4465 | -0.4465 | +0.0000 | 63 |
| excess252 | AMZN | 42 | 2022-02-01 | 2022-05-02 | 0.000 | — | — | — | -0.3452 | -0.3452 | +0.0000 | 63 |
| excess252 | AMZN | 43 | 2022-05-03 | 2022-08-02 | 0.000 | — | — | — | +0.0866 | +0.0866 | +0.0000 | 63 |
| excess252 | AMZN | 44 | 2022-08-03 | 2022-10-31 | 0.000 | — | — | — | +0.0712 | +0.0712 | +0.0000 | 63 |
| excess252 | AMZN | 45 | 2022-11-01 | 2023-02-01 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 46 | 2023-02-02 | 2023-05-03 | 0.381 | 0.5417 | 0.7233 | +0.1816 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 47 | 2023-05-04 | 2023-08-03 | 0.095 | 0.4298 | 0.4357 | +0.0058 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 48 | 2023-08-04 | 2023-11-01 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 49 | 2023-11-02 | 2024-02-02 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 50 | 2024-02-05 | 2024-05-03 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 51 | 2024-05-06 | 2024-08-05 | 0.063 | 0.6017 | 0.4068 | -0.1949 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 52 | 2024-08-06 | 2024-11-01 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | AMZN | 53 | 2024-11-04 | 2025-02-05 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 0 | 2011-07-27 | 2011-10-24 | 0.619 | 0.5000 | 0.4375 | -0.0625 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 1 | 2011-10-25 | 2012-01-25 | 0.444 | 0.5179 | 0.5179 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 2 | 2012-01-26 | 2012-04-25 | 1.000 | — | — | — | +0.1148 | +0.1184 | +0.0036 | 0 |
| excess252 | GOOGL | 3 | 2012-04-26 | 2012-07-25 | 0.381 | 0.5491 | 0.4770 | -0.0721 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 4 | 2012-07-26 | 2012-10-23 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 5 | 2012-10-24 | 2013-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 6 | 2013-01-29 | 2013-04-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 7 | 2013-04-30 | 2013-07-29 | 0.000 | — | — | — | +0.2809 | +0.2785 | -0.0025 | 0 |
| excess252 | GOOGL | 8 | 2013-07-30 | 2013-10-25 | 0.063 | 0.5911 | 0.4492 | -0.1419 | +0.1195 | +0.1347 | +0.0152 | 0 |
| excess252 | GOOGL | 9 | 2013-10-28 | 2014-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 10 | 2014-01-29 | 2014-04-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 11 | 2014-04-30 | 2014-07-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 12 | 2014-07-30 | 2014-10-27 | 0.016 | 0.7903 | 0.2823 | -0.5081 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 13 | 2014-10-28 | 2015-01-28 | 0.810 | 0.3031 | 0.4044 | +0.1013 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 14 | 2015-01-29 | 2015-04-29 | 0.968 | 0.6639 | 0.7377 | +0.0738 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 15 | 2015-04-30 | 2015-07-29 | 0.270 | 0.3574 | 0.4719 | +0.1145 | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 16 | 2015-07-30 | 2015-10-27 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 0 |
| excess252 | GOOGL | 17 | 2015-10-28 | 2016-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 61 |
| excess252 | GOOGL | 18 | 2016-01-29 | 2016-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 19 | 2016-04-29 | 2016-07-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 20 | 2016-07-29 | 2016-10-26 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 21 | 2016-10-27 | 2017-01-27 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 22 | 2017-01-30 | 2017-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 23 | 2017-05-01 | 2017-07-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 24 | 2017-07-31 | 2017-10-26 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 25 | 2017-10-27 | 2018-01-29 | 0.206 | 0.6954 | 0.5000 | -0.1954 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 26 | 2018-01-30 | 2018-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 27 | 2018-05-01 | 2018-07-30 | 0.556 | 0.5000 | 0.5000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 28 | 2018-07-31 | 2018-10-26 | 0.968 | 0.5000 | 0.5000 | +0.0000 | +0.0213 | +0.0213 | +0.0000 | 63 |
| excess252 | GOOGL | 29 | 2018-10-29 | 2019-01-30 | 0.222 | 0.5000 | 0.5000 | +0.0000 | +0.2750 | +0.2750 | +0.0000 | 63 |
| excess252 | GOOGL | 30 | 2019-01-31 | 2019-05-01 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 31 | 2019-05-02 | 2019-07-31 | 0.000 | — | — | — | +0.2782 | +0.2782 | +0.0000 | 63 |
| excess252 | GOOGL | 32 | 2019-08-01 | 2019-10-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 33 | 2019-10-30 | 2020-01-30 | 0.000 | — | — | — | +0.2735 | +0.2063 | -0.0672 | 63 |
| excess252 | GOOGL | 34 | 2020-01-31 | 2020-04-30 | 0.000 | — | — | — | +0.6723 | +0.6723 | +0.0000 | 63 |
| excess252 | GOOGL | 35 | 2020-05-01 | 2020-07-30 | 0.302 | 0.2847 | 0.3391 | +0.0544 | +0.0227 | +0.0000 | -0.0227 | 63 |
| excess252 | GOOGL | 36 | 2020-07-31 | 2020-10-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 37 | 2020-10-29 | 2021-01-29 | 0.921 | 0.6828 | 0.3466 | -0.3362 | +0.0209 | +0.0000 | -0.0209 | 63 |
| excess252 | GOOGL | 38 | 2021-02-01 | 2021-04-30 | 0.683 | 0.5797 | 0.5203 | -0.0593 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 39 | 2021-05-03 | 2021-07-30 | 0.524 | 0.3520 | 0.4076 | +0.0556 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 40 | 2021-08-02 | 2021-10-28 | 0.190 | 0.7868 | 0.6912 | -0.0956 | -0.2369 | -0.1540 | +0.0828 | 63 |
| excess252 | GOOGL | 41 | 2021-10-29 | 2022-01-28 | 1.000 | — | — | — | -0.3473 | -0.2531 | +0.0942 | 63 |
| excess252 | GOOGL | 42 | 2022-01-31 | 2022-04-29 | 0.032 | 0.9713 | 0.9262 | -0.0451 | -0.2452 | -0.1552 | +0.0900 | 63 |
| excess252 | GOOGL | 43 | 2022-05-02 | 2022-08-01 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | GOOGL | 44 | 2022-08-02 | 2022-10-28 | 0.000 | — | — | — | +0.2178 | +0.2247 | +0.0068 | 63 |
| excess252 | GOOGL | 45 | 2022-10-31 | 2023-01-31 | 0.000 | — | — | — | +0.3287 | +0.4756 | +0.1469 | 63 |
| excess252 | GOOGL | 46 | 2023-02-01 | 2023-05-02 | 0.000 | — | — | — | +0.4040 | +0.3917 | -0.0123 | 63 |
| excess252 | GOOGL | 47 | 2023-05-03 | 2023-08-02 | 0.032 | 0.5492 | 0.7910 | +0.2418 | +0.1437 | +0.2468 | +0.1032 | 63 |
| excess252 | GOOGL | 48 | 2023-08-03 | 2023-10-31 | 0.000 | — | — | — | +0.0259 | +0.0213 | -0.0046 | 63 |
| excess252 | GOOGL | 49 | 2023-11-01 | 2024-02-01 | 0.000 | — | — | — | +0.1782 | +0.0046 | -0.1736 | 63 |
| excess252 | GOOGL | 50 | 2024-02-02 | 2024-05-02 | 0.095 | 0.8114 | 0.3611 | -0.4503 | +0.1245 | +0.0397 | -0.0848 | 63 |
| excess252 | GOOGL | 51 | 2024-05-03 | 2024-08-02 | 0.000 | — | — | — | +0.0054 | +0.0000 | -0.0054 | 63 |
| excess252 | GOOGL | 52 | 2024-08-05 | 2024-10-31 | 0.714 | 0.6716 | 0.5302 | -0.1414 | +0.4708 | +0.0100 | -0.4608 | 63 |
| excess252 | GOOGL | 53 | 2024-11-01 | 2025-02-04 | 1.000 | — | — | — | +0.4984 | +0.3387 | -0.1597 | 63 |
| excess252 | META | 0 | 2016-12-13 | 2017-03-15 | 0.079 | 0.4431 | 0.7931 | +0.3500 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 1 | 2017-03-16 | 2017-06-14 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 2 | 2017-06-15 | 2017-09-13 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 3 | 2017-09-14 | 2017-12-12 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 4 | 2017-12-13 | 2018-03-15 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 5 | 2018-03-16 | 2018-06-14 | 0.381 | 0.3178 | 0.4092 | +0.0913 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 6 | 2018-06-15 | 2018-09-13 | 0.635 | 0.9250 | 0.9130 | -0.0120 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 7 | 2018-09-14 | 2018-12-13 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 8 | 2018-12-14 | 2019-03-18 | 0.206 | 0.9808 | 0.9892 | +0.0085 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 9 | 2019-03-19 | 2019-06-17 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 10 | 2019-06-18 | 2019-09-16 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 11 | 2019-09-17 | 2019-12-13 | 0.000 | — | — | — | +0.0083 | +0.0822 | +0.0738 | 63 |
| excess252 | META | 12 | 2019-12-16 | 2020-03-17 | 0.000 | — | — | — | +0.0000 | +0.1280 | +0.1280 | 63 |
| excess252 | META | 13 | 2020-03-18 | 2020-06-16 | 0.000 | — | — | — | +0.1294 | +0.3492 | +0.2198 | 63 |
| excess252 | META | 14 | 2020-06-17 | 2020-09-15 | 0.000 | — | — | — | +0.0718 | +0.0062 | -0.0655 | 63 |
| excess252 | META | 15 | 2020-09-16 | 2020-12-14 | 0.000 | — | — | — | +0.1294 | +0.0135 | -0.1158 | 63 |
| excess252 | META | 16 | 2020-12-15 | 2021-03-17 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 17 | 2021-03-18 | 2021-06-16 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 18 | 2021-06-17 | 2021-09-15 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 19 | 2021-09-16 | 2021-12-14 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 20 | 2021-12-15 | 2022-03-16 | 0.429 | 0.6667 | 0.9624 | +0.2958 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 21 | 2022-03-17 | 2022-06-15 | 1.000 | — | — | — | +0.1751 | +0.1751 | +0.0000 | 63 |
| excess252 | META | 22 | 2022-06-16 | 2022-09-15 | 1.000 | — | — | — | +0.8077 | +0.8077 | +0.0000 | 63 |
| excess252 | META | 23 | 2022-09-16 | 2022-12-14 | 1.000 | — | — | — | +1.6731 | +1.6731 | +0.0000 | 63 |
| excess252 | META | 24 | 2022-12-15 | 2023-03-17 | 1.000 | — | — | — | +1.7609 | +1.7609 | +0.0000 | 63 |
| excess252 | META | 25 | 2023-03-20 | 2023-06-16 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 26 | 2023-06-20 | 2023-09-18 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 27 | 2023-09-19 | 2023-12-15 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 28 | 2023-12-18 | 2024-03-19 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 29 | 2024-03-20 | 2024-06-18 | 0.667 | 0.1859 | 0.0471 | -0.1389 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 30 | 2024-06-20 | 2024-09-18 | 0.984 | 0.4032 | 0.3710 | -0.0323 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 31 | 2024-09-19 | 2024-12-17 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | META | 32 | 2024-12-18 | 2025-03-21 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 0 | 2011-07-27 | 2011-10-24 | 0.079 | 0.5724 | 0.5000 | -0.0724 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 1 | 2011-10-25 | 2012-01-25 | 0.143 | 0.4815 | 0.4722 | -0.0093 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 2 | 2012-01-26 | 2012-04-25 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 3 | 2012-04-26 | 2012-07-25 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 4 | 2012-07-26 | 2012-10-23 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 5 | 2012-10-24 | 2013-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 6 | 2013-01-29 | 2013-04-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 7 | 2013-04-30 | 2013-07-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 8 | 2013-07-30 | 2013-10-25 | 0.603 | 0.7763 | 0.6479 | -0.1284 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 9 | 2013-10-28 | 2014-01-28 | 0.635 | 0.4783 | 0.5043 | +0.0261 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 10 | 2014-01-29 | 2014-04-29 | 0.254 | 0.3351 | 0.4774 | +0.1423 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 11 | 2014-04-30 | 2014-07-29 | 0.016 | 0.4516 | 0.4194 | -0.0323 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 12 | 2014-07-30 | 2014-10-27 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 13 | 2014-10-28 | 2015-01-28 | 0.000 | — | — | — | +0.0182 | +0.0074 | -0.0109 | 63 |
| excess252 | MSFT | 14 | 2015-01-29 | 2015-04-29 | 0.730 | 0.6432 | 0.6458 | +0.0026 | +0.1575 | +0.0000 | -0.1575 | 63 |
| excess252 | MSFT | 15 | 2015-04-30 | 2015-07-29 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 16 | 2015-07-30 | 2015-10-27 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 17 | 2015-10-28 | 2016-01-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 18 | 2016-01-29 | 2016-04-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 19 | 2016-04-29 | 2016-07-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 20 | 2016-07-29 | 2016-10-26 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 21 | 2016-10-27 | 2017-01-27 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 22 | 2017-01-30 | 2017-04-28 | 0.381 | 0.2131 | 0.4407 | +0.2276 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 23 | 2017-05-01 | 2017-07-28 | 0.937 | 0.2669 | 0.5085 | +0.2415 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 24 | 2017-07-31 | 2017-10-26 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 25 | 2017-10-27 | 2018-01-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 26 | 2018-01-30 | 2018-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 27 | 2018-05-01 | 2018-07-30 | 1.000 | — | — | — | +0.3365 | +0.3365 | +0.0000 | 63 |
| excess252 | MSFT | 28 | 2018-07-31 | 2018-10-26 | 1.000 | — | — | — | +0.2718 | +0.2718 | +0.0000 | 63 |
| excess252 | MSFT | 29 | 2018-10-29 | 2019-01-30 | 0.921 | 0.8448 | 0.8776 | +0.0328 | +0.4958 | +0.4958 | +0.0000 | 63 |
| excess252 | MSFT | 30 | 2019-01-31 | 2019-05-01 | 0.460 | 0.3251 | 0.3251 | +0.0000 | +0.4659 | +0.4659 | +0.0000 | 63 |
| excess252 | MSFT | 31 | 2019-05-02 | 2019-07-31 | 0.000 | — | — | — | +0.4865 | +0.4865 | +0.0000 | 63 |
| excess252 | MSFT | 32 | 2019-08-01 | 2019-10-29 | 0.000 | — | — | — | +0.5585 | +0.5585 | +0.0000 | 63 |
| excess252 | MSFT | 33 | 2019-10-30 | 2020-01-30 | 0.000 | — | — | — | +0.4207 | +0.4207 | +0.0000 | 63 |
| excess252 | MSFT | 34 | 2020-01-31 | 2020-04-30 | 0.000 | — | — | — | +0.4854 | +0.4854 | +0.0000 | 63 |
| excess252 | MSFT | 35 | 2020-05-01 | 2020-07-30 | 0.000 | — | — | — | +0.3668 | +0.3668 | +0.0000 | 63 |
| excess252 | MSFT | 36 | 2020-07-31 | 2020-10-28 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 37 | 2020-10-29 | 2021-01-29 | 0.524 | 0.1545 | 0.3985 | +0.2439 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 38 | 2021-02-01 | 2021-04-30 | 0.571 | 0.4167 | 0.3230 | -0.0936 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 39 | 2021-05-03 | 2021-07-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 40 | 2021-08-02 | 2021-10-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 41 | 2021-10-29 | 2022-01-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 42 | 2022-01-31 | 2022-04-29 | 1.000 | — | — | — | -0.0600 | -0.0611 | -0.0012 | 63 |
| excess252 | MSFT | 43 | 2022-05-02 | 2022-08-01 | 0.254 | 0.6057 | 0.2753 | -0.3305 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | MSFT | 44 | 2022-08-02 | 2022-10-28 | 0.000 | — | — | — | +0.0655 | +0.1061 | +0.0407 | 63 |
| excess252 | MSFT | 45 | 2022-10-31 | 2023-01-31 | 0.000 | — | — | — | +0.3549 | +0.5347 | +0.1798 | 63 |
| excess252 | MSFT | 46 | 2023-02-01 | 2023-05-02 | 0.000 | — | — | — | +0.5326 | +0.5326 | +0.0000 | 63 |
| excess252 | MSFT | 47 | 2023-05-03 | 2023-08-02 | 0.000 | — | — | — | +0.3238 | +0.3238 | +0.0000 | 63 |
| excess252 | MSFT | 48 | 2023-08-03 | 2023-10-31 | 0.000 | — | — | — | +0.2940 | +0.2940 | +0.0000 | 63 |
| excess252 | MSFT | 49 | 2023-11-01 | 2024-02-01 | 0.000 | — | — | — | +0.1455 | +0.1455 | +0.0000 | 63 |
| excess252 | MSFT | 50 | 2024-02-02 | 2024-05-02 | 0.000 | — | — | — | -0.0401 | -0.0401 | +0.0000 | 63 |
| excess252 | MSFT | 51 | 2024-05-03 | 2024-08-02 | 0.016 | 0.2581 | 0.0161 | -0.2419 | +0.1246 | +0.1246 | +0.0000 | 63 |
| excess252 | MSFT | 52 | 2024-08-05 | 2024-10-31 | 0.000 | — | — | — | +0.2382 | +0.1188 | -0.1195 | 63 |
| excess252 | MSFT | 53 | 2024-11-01 | 2025-02-04 | 0.000 | — | — | — | +0.0714 | +0.0000 | -0.0714 | 63 |
| excess252 | NVDA | 0 | 2011-07-27 | 2011-10-24 | 0.000 | — | — | — | +0.0376 | +0.0373 | -0.0003 | 63 |
| excess252 | NVDA | 1 | 2011-10-25 | 2012-01-25 | 0.000 | — | — | — | -0.0045 | -0.0134 | -0.0089 | 63 |
| excess252 | NVDA | 2 | 2012-01-26 | 2012-04-25 | 0.000 | — | — | — | -0.0145 | -0.0465 | -0.0320 | 63 |
| excess252 | NVDA | 3 | 2012-04-26 | 2012-07-25 | 0.000 | — | — | — | +0.0952 | +0.0474 | -0.0478 | 63 |
| excess252 | NVDA | 4 | 2012-07-26 | 2012-10-23 | 0.000 | — | — | — | +0.0119 | +0.0548 | +0.0429 | 63 |
| excess252 | NVDA | 5 | 2012-10-24 | 2013-01-28 | 0.000 | — | — | — | +0.0619 | +0.0000 | -0.0619 | 63 |
| excess252 | NVDA | 6 | 2013-01-29 | 2013-04-29 | 0.000 | — | — | — | +0.1326 | +0.0000 | -0.1326 | 63 |
| excess252 | NVDA | 7 | 2013-04-30 | 2013-07-29 | 0.000 | — | — | — | +0.0406 | +0.0000 | -0.0406 | 63 |
| excess252 | NVDA | 8 | 2013-07-30 | 2013-10-25 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 9 | 2013-10-28 | 2014-01-28 | 0.714 | 0.5068 | 0.3204 | -0.1864 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 10 | 2014-01-29 | 2014-04-29 | 0.810 | 0.5000 | 0.5000 | +0.0000 | +0.2456 | +0.2456 | +0.0000 | 63 |
| excess252 | NVDA | 11 | 2014-04-30 | 2014-07-29 | 0.000 | — | — | — | +0.1411 | +0.1411 | +0.0000 | 63 |
| excess252 | NVDA | 12 | 2014-07-30 | 2014-10-27 | 0.905 | 0.5000 | 0.5000 | +0.0000 | +0.3054 | +0.3054 | +0.0000 | 63 |
| excess252 | NVDA | 13 | 2014-10-28 | 2015-01-28 | 1.000 | — | — | — | +0.5613 | +0.5613 | +0.0000 | 63 |
| excess252 | NVDA | 14 | 2015-01-29 | 2015-04-29 | 1.000 | — | — | — | +0.1536 | +0.1184 | -0.0352 | 63 |
| excess252 | NVDA | 15 | 2015-04-30 | 2015-07-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 16 | 2015-07-30 | 2015-10-27 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 17 | 2015-10-28 | 2016-01-28 | 1.000 | — | — | — | +2.0927 | +2.0927 | +0.0000 | 63 |
| excess252 | NVDA | 18 | 2016-01-29 | 2016-04-28 | 1.000 | — | — | — | +2.2989 | +2.2989 | +0.0000 | 63 |
| excess252 | NVDA | 19 | 2016-04-29 | 2016-07-28 | 1.000 | — | — | — | +2.1498 | +2.1498 | +0.0000 | 63 |
| excess252 | NVDA | 20 | 2016-07-29 | 2016-10-26 | 1.000 | — | — | — | +1.7832 | +1.7832 | +0.0000 | 63 |
| excess252 | NVDA | 21 | 2016-10-27 | 2017-01-27 | 1.000 | — | — | — | +1.2762 | +1.2762 | +0.0000 | 63 |
| excess252 | NVDA | 22 | 2017-01-30 | 2017-04-28 | 1.000 | — | — | — | +1.2460 | +1.2460 | +0.0000 | 63 |
| excess252 | NVDA | 23 | 2017-05-01 | 2017-07-28 | 1.000 | — | — | — | +0.7668 | +0.7668 | +0.0000 | 63 |
| excess252 | NVDA | 24 | 2017-07-31 | 2017-10-26 | 0.857 | 0.4630 | 0.4907 | +0.0278 | +0.4890 | +0.4890 | +0.0000 | 63 |
| excess252 | NVDA | 25 | 2017-10-27 | 2018-01-29 | 0.000 | — | — | — | -0.2334 | -0.2334 | +0.0000 | 63 |
| excess252 | NVDA | 26 | 2018-01-30 | 2018-04-30 | 0.000 | — | — | — | -0.2732 | -0.2732 | +0.0000 | 63 |
| excess252 | NVDA | 27 | 2018-05-01 | 2018-07-30 | 0.000 | — | — | — | -0.3606 | -0.3606 | +0.0000 | 63 |
| excess252 | NVDA | 28 | 2018-07-31 | 2018-10-26 | 0.000 | — | — | — | -0.3137 | -0.3137 | +0.0000 | 63 |
| excess252 | NVDA | 29 | 2018-10-29 | 2019-01-30 | 0.746 | 0.8850 | 0.8703 | -0.0146 | +0.4024 | +0.4695 | +0.0671 | 63 |
| excess252 | NVDA | 30 | 2019-01-31 | 2019-05-01 | 0.984 | 0.5968 | 0.6048 | +0.0081 | +0.4469 | +0.4535 | +0.0066 | 63 |
| excess252 | NVDA | 31 | 2019-05-02 | 2019-07-31 | 1.000 | — | — | — | +0.9844 | +1.0746 | +0.0902 | 63 |
| excess252 | NVDA | 32 | 2019-08-01 | 2019-10-29 | 0.857 | 0.4053 | 0.1749 | -0.2305 | +1.6153 | +1.6153 | +0.0000 | 63 |
| excess252 | NVDA | 33 | 2019-10-30 | 2020-01-30 | 0.270 | 0.6554 | 0.5914 | -0.0639 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 34 | 2020-01-31 | 2020-04-30 | 0.254 | 0.1562 | 0.3311 | +0.1749 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 35 | 2020-05-01 | 2020-07-30 | 0.683 | 0.3047 | 0.0483 | -0.2564 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 36 | 2020-07-31 | 2020-10-28 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 37 | 2020-10-29 | 2021-01-29 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 38 | 2021-02-01 | 2021-04-30 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 39 | 2021-05-03 | 2021-07-30 | 0.778 | 0.6421 | 0.3389 | -0.3032 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 40 | 2021-08-02 | 2021-10-28 | 0.079 | 0.6103 | 0.8276 | +0.2172 | -0.3185 | -0.3185 | +0.0000 | 63 |
| excess252 | NVDA | 41 | 2021-10-29 | 2022-01-28 | 0.270 | 0.1023 | 0.1164 | +0.0141 | -0.4271 | -0.4271 | +0.0000 | 63 |
| excess252 | NVDA | 42 | 2022-01-31 | 2022-04-29 | 1.000 | — | — | — | +0.0594 | +0.0594 | +0.0000 | 63 |
| excess252 | NVDA | 43 | 2022-05-02 | 2022-08-01 | 1.000 | — | — | — | +1.3261 | +1.3261 | +0.0000 | 63 |
| excess252 | NVDA | 44 | 2022-08-02 | 2022-10-28 | 1.000 | — | — | — | +2.1392 | +2.1392 | +0.0000 | 63 |
| excess252 | NVDA | 45 | 2022-10-31 | 2023-01-31 | 1.000 | — | — | — | +2.1496 | +2.0457 | -0.1039 | 63 |
| excess252 | NVDA | 46 | 2023-02-01 | 2023-05-02 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | NVDA | 47 | 2023-05-03 | 2023-08-02 | 1.000 | — | — | — | +0.8417 | +0.8117 | -0.0300 | 63 |
| excess252 | NVDA | 48 | 2023-08-03 | 2023-10-31 | 1.000 | — | — | — | +0.4935 | +0.5614 | +0.0679 | 63 |
| excess252 | NVDA | 49 | 2023-11-01 | 2024-02-01 | 1.000 | — | — | — | +0.7221 | +0.6401 | -0.0821 | 63 |
| excess252 | NVDA | 50 | 2024-02-02 | 2024-05-02 | 0.968 | 0.6107 | 0.4713 | -0.1393 | +0.1860 | +0.3234 | +0.1374 | 63 |
| excess252 | NVDA | 51 | 2024-05-03 | 2024-08-02 | 0.746 | 0.4634 | 0.5652 | +0.1017 | +0.2268 | +0.2340 | +0.0072 | 63 |
| excess252 | NVDA | 52 | 2024-08-05 | 2024-10-31 | 0.857 | 0.6358 | 0.9074 | +0.2716 | +0.4926 | +0.4926 | +0.0000 | 63 |
| excess252 | NVDA | 53 | 2024-11-01 | 2025-02-04 | 0.905 | 0.8728 | 0.8874 | +0.0146 | +0.3318 | +0.3431 | +0.0113 | 63 |
| excess252 | TSLA | 0 | 2015-01-23 | 2015-04-23 | 0.000 | — | — | — | +0.0290 | +0.0290 | +0.0000 | 63 |
| excess252 | TSLA | 1 | 2015-04-24 | 2015-07-23 | 0.000 | — | — | — | -0.0703 | -0.0236 | +0.0467 | 63 |
| excess252 | TSLA | 2 | 2015-07-24 | 2015-10-21 | 0.000 | — | — | — | -0.1043 | -0.1309 | -0.0266 | 63 |
| excess252 | TSLA | 3 | 2015-10-22 | 2016-01-22 | 0.000 | — | — | — | -0.0522 | -0.0399 | +0.0122 | 63 |
| excess252 | TSLA | 4 | 2016-01-25 | 2016-04-22 | 0.000 | — | — | — | +0.1813 | +0.2141 | +0.0328 | 63 |
| excess252 | TSLA | 5 | 2016-04-25 | 2016-07-22 | 0.175 | 0.7281 | 0.6906 | -0.0376 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 6 | 2016-07-25 | 2016-10-20 | 0.794 | 0.8215 | 0.4808 | -0.3408 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 7 | 2016-10-21 | 2017-01-23 | 0.524 | 0.7682 | 0.7753 | +0.0071 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 8 | 2017-01-24 | 2017-04-24 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 9 | 2017-04-25 | 2017-07-24 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 10 | 2017-07-25 | 2017-10-20 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 11 | 2017-10-23 | 2018-01-23 | 0.667 | 0.4569 | 0.6474 | +0.1905 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 12 | 2018-01-24 | 2018-04-24 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 13 | 2018-04-25 | 2018-07-24 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 14 | 2018-07-25 | 2018-10-22 | 0.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 15 | 2018-10-23 | 2019-01-24 | 0.079 | 0.8862 | 0.7379 | -0.1483 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 16 | 2019-01-25 | 2019-04-25 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 17 | 2019-04-26 | 2019-07-25 | 1.000 | — | — | — | +0.0565 | +0.0000 | -0.0565 | 63 |
| excess252 | TSLA | 18 | 2019-07-26 | 2019-10-23 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 19 | 2019-10-24 | 2020-01-24 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 20 | 2020-01-27 | 2020-04-24 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 21 | 2020-04-27 | 2020-07-24 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 22 | 2020-07-27 | 2020-10-22 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 23 | 2020-10-23 | 2021-01-25 | 0.698 | 0.2350 | 0.6770 | +0.4420 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 24 | 2021-01-26 | 2021-04-26 | 0.571 | 0.0273 | 0.2191 | +0.1919 | +0.0308 | +0.2995 | +0.2687 | 63 |
| excess252 | TSLA | 25 | 2021-04-27 | 2021-07-26 | 1.000 | — | — | — | +0.1215 | +0.1697 | +0.0482 | 63 |
| excess252 | TSLA | 26 | 2021-07-27 | 2021-10-22 | 0.984 | 0.0806 | 0.2661 | +0.1855 | +0.1115 | +0.1115 | +0.0000 | 63 |
| excess252 | TSLA | 27 | 2021-10-25 | 2022-01-24 | 0.016 | 0.9839 | 0.9597 | -0.0242 | -0.5354 | -0.5354 | +0.0000 | 63 |
| excess252 | TSLA | 28 | 2022-01-25 | 2022-04-25 | 0.000 | — | — | — | -0.2994 | -0.3422 | -0.0428 | 63 |
| excess252 | TSLA | 29 | 2022-04-26 | 2022-07-26 | 0.000 | — | — | — | -0.0683 | -0.0683 | +0.0000 | 63 |
| excess252 | TSLA | 30 | 2022-07-27 | 2022-10-24 | 0.000 | — | — | — | -0.0486 | -0.0815 | -0.0329 | 63 |
| excess252 | TSLA | 31 | 2022-10-25 | 2023-01-25 | 0.079 | 0.8534 | 0.8310 | -0.0224 | +0.4818 | +0.4818 | +0.0000 | 63 |
| excess252 | TSLA | 32 | 2023-01-26 | 2023-04-26 | 0.000 | — | — | — | -0.0509 | -0.0509 | +0.0000 | 63 |
| excess252 | TSLA | 33 | 2023-04-27 | 2023-07-27 | 0.000 | — | — | — | -0.0549 | -0.0846 | -0.0297 | 63 |
| excess252 | TSLA | 34 | 2023-07-28 | 2023-10-25 | 0.000 | — | — | — | -0.0071 | +0.0002 | +0.0073 | 63 |
| excess252 | TSLA | 35 | 2023-10-26 | 2024-01-26 | 0.460 | 0.5390 | 0.4970 | -0.0421 | +0.4804 | +0.3077 | -0.1727 | 63 |
| excess252 | TSLA | 36 | 2024-01-29 | 2024-04-26 | 1.000 | — | — | — | +0.0996 | +0.0000 | -0.0996 | 63 |
| excess252 | TSLA | 37 | 2024-04-29 | 2024-07-29 | 0.984 | 0.5806 | 0.5081 | -0.0726 | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 38 | 2024-07-30 | 2024-10-25 | 1.000 | — | — | — | +0.0000 | +0.0000 | +0.0000 | 63 |
| excess252 | TSLA | 39 | 2024-10-28 | 2025-01-29 | 0.206 | 0.5000 | 0.5000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | 63 |
