# Candidate features A/B — walk-forward experiment (no production wiring)

> **Experiment only.** These candidate groups exist in `inversion/features/` but are NOT wired into training defaults. This report measures them against the current baseline on identical walk-forward folds. Nothing here changes production code.

## Headline verdicts

| group | verdict | pooled ΔAUC (mean±std, folds) | pooled Δaccuracy | Δnet return/fold | Δposition changes/fold | tickers ΔAUC>0 |
|---|---|---|---|---|---|---|
| (a) mean-reversion + EXPMA slope | **no-lift** | -0.0017±0.1076 | -0.0057 | +0.0003 | -0.8304 | 4/7 |
| (b) temporal-clustering proxies tc_* | **no-lift** | +0.0037±0.0958 | +0.0125 | +0.0065 | +0.2679 | 3/7 |
| (c) co-mention centrality | **not-testable** | —±— | — | — | — | 0/0 |

- **mr_expma**: no-lift — pooled mean delta AUC -0.0017 < +0.005; pooled mean delta accuracy -0.0057 < 0; ticker-mean delta AUC -0.0017 < +0.005.
- **tc**: no-lift — pooled mean delta AUC 0.0037 < +0.005; ticker-mean delta AUC 0.0037 < +0.005; positive delta AUC in only 3/7 tickers (< 4).
- **comention**: not-testable — coverage gate failed: 4 pooled covered folds (>= 6 required) across 3 tickers (>= 3 required); news in data/raw is a recent snapshot with almost no historical depth inside the interim span (see per-ticker coverage above).

## Methodology

- Data: `data/interim/features_<TICKER>_ml_ready.csv` (real rows only). Run: train=500, test=63, step=auto-spread per ticker, max_folds=16, embargo=5 (= horizon 5), cost=15 bps/side, RF(n_estimators=100, class_weight='balanced', seed=42). Elapsed wall time: 90.3s.
- Runner: `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import), which uses `inversion/backtest/walk_forward_framework.walk_forward_validate`.
- Baseline columns per ticker: `available_feature_cols(df)` from `inversion/models/constants.py` (the canonical contract), identical to `scripts/walk_forward_canonical.py`.
- Candidate columns are added post-hoc on the full timestamp-sorted series with the existing `add_*` functions (trailing/past-only), then **common valid rows** are used: rows NaN in baseline or in any tested candidate group are dropped from BOTH arms, so every arm sees identical row positions and identical folds (paired per fold).
- Metrics per fold: accuracy, AUC, strategy return net/gross (long if previous prediction=1, canonical definition), cost, position changes (turnover proxy). Δ = treatment − baseline, paired.
- **adopt-candidate** rule: pooled-fold mean ΔAUC ≥ +0.005 AND pooled mean Δaccuracy ≥ 0 AND ticker-mean-of-means ΔAUC ≥ +0.005 AND ΔAUC mean > 0 in ≥ 4 tickers. Otherwise a tested group is **no-lift**. **not-testable** = gate/coverage failure below. Thresholds are stated so raw deltas can be re-read.
- Out of scope (declared): `neutralize_cross_section` (pooled same-day cross-section; needs a pooled panel model, folds not comparable to per-ticker canonical WF) and TA features from `add_derived_features` (not a named group in this experiment).

## Data inventory per ticker

| ticker | rows (common-valid) | span | baseline cols | candidate cols generated | step used | folds/arm |
|---|---|---|---|---|---|---|
| AAPL | 4439 (4638 raw) | 2007-10-17 → 2026-03-25 | 39 | mr_expma=25; tc=4; comention=3 | 258 | 16 |
| AMZN | 4549 (4638 raw) | 2007-10-17 → 2026-03-25 | 39 | mr_expma=25; tc=4; comention=3 | 265 | 16 |
| GOOGL | 4439 (4638 raw) | 2007-10-17 → 2026-03-25 | 31 | mr_expma=25; tc=4; comention=3 | 258 | 16 |
| META | 3084 (3283 raw) | 2013-03-07 → 2026-03-25 | 39 | mr_expma=25; tc=4; comention=3 | 167 | 16 |
| MSFT | 4439 (4638 raw) | 2007-10-17 → 2026-03-25 | 39 | mr_expma=25; tc=4; comention=3 | 258 | 16 |
| NVDA | 4439 (4638 raw) | 2007-10-17 → 2026-03-25 | 39 | mr_expma=25; tc=4; comention=3 | 258 | 16 |
| TSLA | 3561 (3760 raw) | 2011-04-12 → 2026-03-25 | 39 | mr_expma=25; tc=4; comention=3 | 199 | 16 |

Candidate column details:

- `AAPL` **mr_expma**: 25 columns: mr_residual_20d, mr_distance_to_mean_20d, mr_zscore_20d, mr_ar1_20d, mr_half_life_20d, mr_residual_60d, mr_distance_to_mean_60d, mr_zscore_60d, mr_ar1_60d, mr_half_life_60d, expma_12, expma_slope_12, expma_slope_price_12, expma_slope_std_12, expma_roc_12, expma_26, expma_slope_26, expma_slope_price_26, expma_slope_std_26, expma_roc_26, expma_50, expma_slope_50, expma_slope_price_50, expma_slope_std_50, expma_roc_50
- `AAPL` **tc**: 4 columns: tc_corr_return_oc_range, tc_corr_return_volume, tc_corr_absreturn_hl_range, tc_state_distance
- `AAPL` **comention**: 3 columns: comention_centrality, comention_degree, comention_mention_count
- `AMZN` **mr_expma**: 25 columns: mr_residual_20d, mr_distance_to_mean_20d, mr_zscore_20d, mr_ar1_20d, mr_half_life_20d, mr_residual_60d, mr_distance_to_mean_60d, mr_zscore_60d, mr_ar1_60d, mr_half_life_60d, expma_12, expma_slope_12, expma_slope_price_12, expma_slope_std_12, expma_roc_12, expma_26, expma_slope_26, expma_slope_price_26, expma_slope_std_26, expma_roc_26, expma_50, expma_slope_50, expma_slope_price_50, expma_slope_std_50, expma_roc_50
- `AMZN` **tc**: 4 columns: tc_corr_return_oc_range, tc_corr_return_volume, tc_corr_absreturn_hl_range, tc_state_distance
- `AMZN` **comention**: 3 columns: comention_centrality, comention_degree, comention_mention_count
- `GOOGL` **mr_expma**: 25 columns: mr_residual_20d, mr_distance_to_mean_20d, mr_zscore_20d, mr_ar1_20d, mr_half_life_20d, mr_residual_60d, mr_distance_to_mean_60d, mr_zscore_60d, mr_ar1_60d, mr_half_life_60d, expma_12, expma_slope_12, expma_slope_price_12, expma_slope_std_12, expma_roc_12, expma_26, expma_slope_26, expma_slope_price_26, expma_slope_std_26, expma_roc_26, expma_50, expma_slope_50, expma_slope_price_50, expma_slope_std_50, expma_roc_50
- `GOOGL` **tc**: 4 columns: tc_corr_return_oc_range, tc_corr_return_volume, tc_corr_absreturn_hl_range, tc_state_distance
- `GOOGL` **comention**: 3 columns: comention_centrality, comention_degree, comention_mention_count
- `META` **mr_expma**: 25 columns: mr_residual_20d, mr_distance_to_mean_20d, mr_zscore_20d, mr_ar1_20d, mr_half_life_20d, mr_residual_60d, mr_distance_to_mean_60d, mr_zscore_60d, mr_ar1_60d, mr_half_life_60d, expma_12, expma_slope_12, expma_slope_price_12, expma_slope_std_12, expma_roc_12, expma_26, expma_slope_26, expma_slope_price_26, expma_slope_std_26, expma_roc_26, expma_50, expma_slope_50, expma_slope_price_50, expma_slope_std_50, expma_roc_50
- `META` **tc**: 4 columns: tc_corr_return_oc_range, tc_corr_return_volume, tc_corr_absreturn_hl_range, tc_state_distance
- `META` **comention**: 3 columns: comention_centrality, comention_degree, comention_mention_count
- `MSFT` **mr_expma**: 25 columns: mr_residual_20d, mr_distance_to_mean_20d, mr_zscore_20d, mr_ar1_20d, mr_half_life_20d, mr_residual_60d, mr_distance_to_mean_60d, mr_zscore_60d, mr_ar1_60d, mr_half_life_60d, expma_12, expma_slope_12, expma_slope_price_12, expma_slope_std_12, expma_roc_12, expma_26, expma_slope_26, expma_slope_price_26, expma_slope_std_26, expma_roc_26, expma_50, expma_slope_50, expma_slope_price_50, expma_slope_std_50, expma_roc_50
- `MSFT` **tc**: 4 columns: tc_corr_return_oc_range, tc_corr_return_volume, tc_corr_absreturn_hl_range, tc_state_distance
- `MSFT` **comention**: 3 columns: comention_centrality, comention_degree, comention_mention_count
- `NVDA` **mr_expma**: 25 columns: mr_residual_20d, mr_distance_to_mean_20d, mr_zscore_20d, mr_ar1_20d, mr_half_life_20d, mr_residual_60d, mr_distance_to_mean_60d, mr_zscore_60d, mr_ar1_60d, mr_half_life_60d, expma_12, expma_slope_12, expma_slope_price_12, expma_slope_std_12, expma_roc_12, expma_26, expma_slope_26, expma_slope_price_26, expma_slope_std_26, expma_roc_26, expma_50, expma_slope_50, expma_slope_price_50, expma_slope_std_50, expma_roc_50
- `NVDA` **tc**: 4 columns: tc_corr_return_oc_range, tc_corr_return_volume, tc_corr_absreturn_hl_range, tc_state_distance
- `NVDA` **comention**: 3 columns: comention_centrality, comention_degree, comention_mention_count
- `TSLA` **mr_expma**: 25 columns: mr_residual_20d, mr_distance_to_mean_20d, mr_zscore_20d, mr_ar1_20d, mr_half_life_20d, mr_residual_60d, mr_distance_to_mean_60d, mr_zscore_60d, mr_ar1_60d, mr_half_life_60d, expma_12, expma_slope_12, expma_slope_price_12, expma_slope_std_12, expma_roc_12, expma_26, expma_slope_26, expma_slope_price_26, expma_slope_std_26, expma_roc_26, expma_50, expma_slope_50, expma_slope_price_50, expma_slope_std_50, expma_roc_50
- `TSLA` **tc**: 4 columns: tc_corr_return_oc_range, tc_corr_return_volume, tc_corr_absreturn_hl_range, tc_state_distance
- `TSLA` **comention**: 3 columns: comention_centrality, comention_degree, comention_mention_count

## News / comention diagnostics

| file | ticker | rows | parsed date range | rows in ticker interim span |
|---|---|---|---|---|
| news_AAPL_live.csv | AAPL | 754 | 2014-06-09 → 2026-08-26 | 5 |
| news_AMZN_live.csv | AMZN | 706 | 2014-08-14 → 2026-08-26 | 3 |
| news_GOOGL_live.csv | GOOGL | 427 | 2018-07-24 → 2026-08-26 | 4 |
| news_META_live.csv | META | 311 | 2022-06-02 → 2026-08-26 | 2 |
| news_MSFT_live.csv | MSFT | 774 | 2014-06-09 → 2026-08-26 | 7 |
| news_NVDA_live.csv | NVDA | 729 | 2024-07-21 → 2026-08-26 | 1 |
| news_TSLA_live.csv | TSLA | 602 | 2021-01-01 → 2026-08-26 | 3 |
| news_AAPL_gdelt.csv (gdelt snapshot; counted for diagnostics, not merged into comention input) | AAPL | 47 | — → — | — |
| news_AMZN_gdelt.csv (gdelt snapshot; counted for diagnostics, not merged into comention input) | AMZN | 35 | — → — | — |
| news_TSLA_gdelt.csv (gdelt snapshot; counted for diagnostics, not merged into comention input) | TSLA | 46 | — → — | — |

- `AAPL` comention coverage in common-valid rows: 95/4439 rows with mention_count>0 (2.14%), first 2014-06-09, covered folds (train≥5 & test≥5 nonzero rows): 2/16.
- `AMZN` comention coverage in common-valid rows: 41/4549 rows with mention_count>0 (0.90%), first 2014-08-14, covered folds (train≥5 & test≥5 nonzero rows): 0/16.
- `GOOGL` comention coverage in common-valid rows: 67/4439 rows with mention_count>0 (1.51%), first 2014-08-14, covered folds (train≥5 & test≥5 nonzero rows): 1/16.
- `META` comention coverage in common-valid rows: 26/3084 rows with mention_count>0 (0.84%), first 2022-06-02, covered folds (train≥5 & test≥5 nonzero rows): 1/16.
- `MSFT` comention coverage in common-valid rows: 71/4439 rows with mention_count>0 (1.60%), first 2014-06-09, covered folds (train≥5 & test≥5 nonzero rows): 0/16.
- `NVDA` comention coverage in common-valid rows: 15/4439 rows with mention_count>0 (0.34%), first 2024-07-22, covered folds (train≥5 & test≥5 nonzero rows): 0/16.
- `TSLA` comention coverage in common-valid rows: 38/3561 rows with mention_count>0 (1.07%), first 2021-01-04, covered folds (train≥5 & test≥5 nonzero rows): 0/16.

## Per-ticker paired deltas

### mr_expma — verdict: **no-lift**

| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | base acc | Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean±std | Δcost mean |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | 0.5700 | 0.6094 | +0.0394±0.0894 | 0.5883 | +0.0258±0.0556 | +0.0176±0.0374 | -1.3750±5.8864 | -0.0021 |
| AMZN | 16 | 0.6236 | 0.6088 | -0.0148±0.1249 | 0.6558 | -0.0278±0.1094 | -0.0082±0.0527 | -1.6875±3.2397 | -0.0025 |
| GOOGL | 16 | 0.5437 | 0.5485 | +0.0048±0.1031 | 0.6746 | -0.0129±0.0643 | -0.0098±0.0417 | -0.9375±3.1721 | -0.0014 |
| META | 16 | 0.5646 | 0.5687 | +0.0041±0.1014 | 0.6022 | -0.0188±0.0679 | -0.0102±0.0500 | +0.5625±3.6142 | +0.0008 |
| MSFT | 16 | 0.5567 | 0.5492 | -0.0075±0.1103 | 0.6716 | -0.0198±0.0507 | -0.0074±0.0483 | -1.0000±4.6619 | -0.0015 |
| NVDA | 16 | 0.5684 | 0.5713 | +0.0029±0.0930 | 0.4802 | +0.0169±0.0369 | +0.0260±0.1019 | -1.2500±5.4589 | -0.0019 |
| TSLA | 16 | 0.5819 | 0.5410 | -0.0408±0.1290 | 0.5704 | -0.0030±0.0911 | -0.0059±0.1181 | -0.1250±4.9244 | -0.0002 |
| **POOLED (folds)** | 112 | 0.5727 | 0.5710 | -0.0017±0.1076 | 0.6062 | -0.0057±0.0722 | +0.0003±0.0702 | -0.8304±4.4719 | -0.0012 |

### tc — verdict: **no-lift**

| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | base acc | Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean±std | Δcost mean |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | 0.5700 | 0.5972 | +0.0272±0.1207 | 0.5883 | +0.0208±0.0809 | +0.0144±0.0538 | +0.9375±4.2657 | +0.0014 |
| AMZN | 16 | 0.6236 | 0.6070 | -0.0167±0.0936 | 0.6558 | +0.0089±0.0597 | +0.0107±0.0311 | -0.5625±2.5552 | -0.0008 |
| GOOGL | 16 | 0.5437 | 0.5409 | -0.0028±0.0864 | 0.6746 | +0.0040±0.0536 | -0.0203±0.0464 | -0.6875±2.3585 | -0.0010 |
| META | 16 | 0.5646 | 0.5809 | +0.0164±0.0892 | 0.6022 | +0.0040±0.0569 | -0.0081±0.0288 | +1.3750±2.8954 | +0.0021 |
| MSFT | 16 | 0.5567 | 0.5363 | -0.0204±0.1102 | 0.6716 | +0.0169±0.0526 | +0.0038±0.0490 | -0.7500±4.1069 | -0.0011 |
| NVDA | 16 | 0.5684 | 0.5953 | +0.0269±0.0786 | 0.4802 | +0.0347±0.0519 | +0.0549±0.1179 | +1.5625±4.3046 | +0.0023 |
| TSLA | 16 | 0.5819 | 0.5771 | -0.0047±0.0908 | 0.5704 | -0.0020±0.0728 | -0.0100±0.0937 | +0.0000±4.0661 | +0.0000 |
| **POOLED (folds)** | 112 | 0.5727 | 0.5764 | +0.0037±0.0958 | 0.6062 | +0.0125±0.0615 | +0.0065±0.0696 | +0.2679±3.6217 | +0.0004 |

## Fold-level paired deltas (appendix)

### mr_expma

| ticker | period | test_start | base AUC | treat AUC | ΔAUC | Δacc | Δnet | Δpos.changes |
|---|---|---|---|---|---|---|---|---|
| AAPL | 0 | 2010-08-04 | 0.4607 | 0.4909 | +0.0302 | +0.0000 | +0.0411 | +0.0000 |
| AAPL | 1 | 2011-08-11 | 0.7234 | 0.7659 | +0.0425 | +0.0952 | +0.0449 | +4.0000 |
| AAPL | 2 | 2012-08-20 | 0.5485 | 0.6162 | +0.0677 | +0.0317 | +0.0263 | -5.0000 |
| AAPL | 3 | 2013-08-30 | 0.5305 | 0.5632 | +0.0326 | +0.0317 | -0.0004 | +2.0000 |
| AAPL | 4 | 2014-09-10 | 0.3582 | 0.3533 | -0.0049 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 5 | 2015-09-18 | 0.6181 | 0.5868 | -0.0312 | +0.0000 | -0.0098 | +0.0000 |
| AAPL | 6 | 2016-09-27 | 0.7389 | 0.7208 | -0.0181 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 7 | 2017-10-05 | 0.6983 | 0.7128 | +0.0145 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 8 | 2018-10-15 | 0.5710 | 0.6564 | +0.0854 | +0.1746 | +0.1368 | -22.0000 |
| AAPL | 9 | 2019-10-24 | 0.4564 | 0.5319 | +0.0756 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 10 | 2020-11-02 | 0.4777 | 0.6572 | +0.1795 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 11 | 2021-11-10 | 0.5258 | 0.7916 | +0.2658 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 12 | 2022-11-18 | 0.3209 | 0.3587 | +0.0378 | +0.0476 | +0.0434 | +1.0000 |
| AAPL | 13 | 2023-11-30 | 0.6748 | 0.6678 | -0.0070 | -0.0635 | -0.0204 | -4.0000 |
| AAPL | 14 | 2024-12-10 | 0.6792 | 0.6701 | -0.0090 | +0.0952 | +0.0195 | +2.0000 |
| AAPL | 15 | 2025-12-22 | 0.7377 | 0.6062 | -0.1315 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 0 | 2010-02-26 | 0.5265 | 0.6164 | +0.0899 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 1 | 2011-03-16 | 0.6944 | 0.7837 | +0.0892 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 2 | 2012-04-03 | 0.7431 | 0.6875 | -0.0556 | +0.0635 | +0.0034 | -10.0000 |
| AMZN | 3 | 2013-04-25 | 0.5526 | 0.5418 | -0.0107 | +0.0000 | +0.0187 | +2.0000 |
| AMZN | 4 | 2014-05-14 | 0.7694 | 0.7638 | -0.0056 | -0.0159 | -0.0269 | -7.0000 |
| AMZN | 5 | 2015-06-03 | 0.5099 | 0.5855 | +0.0756 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 6 | 2016-06-21 | 0.7796 | 0.6852 | -0.0944 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 7 | 2017-07-11 | 0.4630 | 0.6154 | +0.1525 | +0.0635 | +0.0011 | -2.0000 |
| AMZN | 8 | 2018-07-30 | 0.5459 | 0.5791 | +0.0331 | -0.0317 | -0.0442 | +0.0000 |
| AMZN | 9 | 2019-08-19 | 0.6111 | 0.6821 | +0.0710 | +0.0159 | +0.0063 | -2.0000 |
| AMZN | 10 | 2020-09-04 | 0.6430 | 0.3756 | -0.2674 | -0.3810 | -0.1859 | -5.0000 |
| AMZN | 11 | 2021-09-24 | 0.7000 | 0.7415 | +0.0415 | +0.0317 | +0.0612 | -4.0000 |
| AMZN | 12 | 2022-10-13 | 0.5831 | 0.4091 | -0.1741 | -0.1905 | +0.0358 | +1.0000 |
| AMZN | 13 | 2023-11-02 | 0.5774 | 0.6716 | +0.0942 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 14 | 2024-11-21 | 0.6721 | 0.4250 | -0.2471 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 15 | 2025-12-15 | 0.6071 | 0.5782 | -0.0289 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 0 | 2010-08-04 | 0.6418 | 0.6735 | +0.0316 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 1 | 2011-08-11 | 0.5401 | 0.7254 | +0.1854 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 2 | 2012-08-20 | 0.5190 | 0.2901 | -0.2289 | +0.0159 | -0.0566 | -9.0000 |
| GOOGL | 3 | 2013-08-30 | 0.5370 | 0.3920 | -0.1451 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 4 | 2014-09-10 | 0.3848 | 0.3724 | -0.0123 | -0.0635 | +0.0045 | +0.0000 |
| GOOGL | 5 | 2015-09-18 | 0.6745 | 0.6402 | -0.0342 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 6 | 2016-09-27 | 0.6569 | 0.6446 | -0.0123 | +0.0159 | +0.0160 | -2.0000 |
| GOOGL | 7 | 2017-10-05 | 0.6043 | 0.5493 | -0.0550 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 8 | 2018-10-15 | 0.6969 | 0.7078 | +0.0109 | -0.0794 | -0.0533 | +4.0000 |
| GOOGL | 9 | 2019-10-24 | 0.4564 | 0.4500 | -0.0064 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 10 | 2020-11-02 | 0.4669 | 0.5756 | +0.1087 | +0.0635 | +0.0090 | -2.0000 |
| GOOGL | 11 | 2021-11-10 | 0.4820 | 0.4269 | -0.0552 | -0.1905 | -0.1263 | +0.0000 |
| GOOGL | 12 | 2022-11-18 | 0.4007 | 0.5508 | +0.1501 | -0.0159 | +0.0123 | -2.0000 |
| GOOGL | 13 | 2023-11-30 | 0.4719 | 0.5130 | +0.0411 | +0.0159 | +0.0533 | +4.0000 |
| GOOGL | 14 | 2024-12-10 | 0.4074 | 0.4913 | +0.0838 | +0.0952 | +0.0250 | -6.0000 |
| GOOGL | 15 | 2025-12-22 | 0.7580 | 0.7733 | +0.0153 | -0.0635 | -0.0405 | -2.0000 |
| META | 0 | 2015-12-21 | 0.5994 | 0.5224 | -0.0769 | -0.0476 | -0.0404 | -2.0000 |
| META | 1 | 2016-08-19 | 0.4425 | 0.6094 | +0.1670 | +0.0000 | +0.0000 | +0.0000 |
| META | 2 | 2017-04-20 | 0.6221 | 0.5541 | -0.0681 | +0.0000 | +0.0000 | +0.0000 |
| META | 3 | 2017-12-15 | 0.7872 | 0.7738 | -0.0134 | -0.0159 | +0.0822 | +0.0000 |
| META | 4 | 2018-08-16 | 0.5809 | 0.5319 | -0.0490 | -0.0159 | +0.0821 | +7.0000 |
| META | 5 | 2019-04-17 | 0.3919 | 0.5088 | +0.1169 | +0.0000 | -0.0328 | +0.0000 |
| META | 6 | 2019-12-13 | 0.3101 | 0.2327 | -0.0774 | +0.0000 | +0.0000 | +0.0000 |
| META | 7 | 2020-08-13 | 0.5903 | 0.4464 | -0.1439 | -0.0476 | -0.0895 | +1.0000 |
| META | 8 | 2021-04-14 | 0.6003 | 0.6927 | +0.0924 | +0.0000 | +0.0000 | +0.0000 |
| META | 9 | 2021-12-09 | 0.5708 | 0.6705 | +0.0997 | +0.1429 | +0.0101 | -3.0000 |
| META | 10 | 2022-08-10 | 0.6323 | 0.5185 | -0.1138 | -0.0159 | -0.0725 | -6.0000 |
| META | 11 | 2023-04-11 | 0.5524 | 0.6667 | +0.1143 | -0.0794 | +0.0022 | +1.0000 |
| META | 12 | 2023-12-07 | 0.5129 | 0.5422 | +0.0293 | -0.0159 | -0.0245 | -2.0000 |
| META | 13 | 2024-08-08 | 0.6081 | 0.7012 | +0.0931 | +0.0000 | +0.0000 | +0.0000 |
| META | 14 | 2025-04-09 | 0.6924 | 0.7233 | +0.0309 | +0.0000 | +0.0140 | +4.0000 |
| META | 15 | 2025-12-08 | 0.5396 | 0.4049 | -0.1347 | -0.2063 | -0.0934 | +9.0000 |
| MSFT | 0 | 2010-08-04 | 0.4864 | 0.4988 | +0.0123 | -0.0159 | -0.0029 | -6.0000 |
| MSFT | 1 | 2011-08-11 | 0.6628 | 0.4372 | -0.2256 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 2 | 2012-08-20 | 0.4959 | 0.7757 | +0.2798 | +0.0000 | -0.0143 | +4.0000 |
| MSFT | 3 | 2013-08-30 | 0.4893 | 0.4824 | -0.0069 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 4 | 2014-09-10 | 0.3132 | 0.2440 | -0.0691 | +0.0317 | +0.0270 | +0.0000 |
| MSFT | 5 | 2015-09-18 | 0.5469 | 0.5877 | +0.0407 | +0.0159 | +0.0005 | +2.0000 |
| MSFT | 6 | 2016-09-27 | 0.7227 | 0.7753 | +0.0525 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 7 | 2017-10-05 | 0.7376 | 0.5627 | -0.1749 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 8 | 2018-10-15 | 0.5329 | 0.4420 | -0.0909 | -0.0476 | -0.1298 | -3.0000 |
| MSFT | 9 | 2019-10-24 | 0.3804 | 0.4314 | +0.0510 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 10 | 2020-11-02 | 0.6757 | 0.7285 | +0.0527 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 11 | 2021-11-10 | 0.4062 | 0.4046 | -0.0015 | +0.0159 | -0.0143 | -15.0000 |
| MSFT | 12 | 2022-11-18 | 0.6014 | 0.5931 | -0.0083 | -0.0635 | -0.0311 | -4.0000 |
| MSFT | 13 | 2023-11-30 | 0.5747 | 0.5765 | +0.0019 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 14 | 2024-12-10 | 0.6101 | 0.5885 | -0.0216 | -0.0794 | +0.1120 | +0.0000 |
| MSFT | 15 | 2025-12-22 | 0.6708 | 0.6594 | -0.0113 | -0.1746 | -0.0660 | +6.0000 |
| NVDA | 0 | 2010-08-04 | 0.8436 | 0.7957 | -0.0478 | +0.0794 | +0.1355 | +4.0000 |
| NVDA | 1 | 2011-08-11 | 0.3184 | 0.2791 | -0.0393 | +0.0159 | -0.0084 | +4.0000 |
| NVDA | 2 | 2012-08-20 | 0.5585 | 0.6569 | +0.0985 | -0.0635 | -0.0323 | -4.0000 |
| NVDA | 3 | 2013-08-30 | 0.5526 | 0.5317 | -0.0209 | +0.0159 | +0.0664 | +2.0000 |
| NVDA | 4 | 2014-09-10 | 0.6185 | 0.7234 | +0.1049 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 5 | 2015-09-18 | 0.6954 | 0.4688 | -0.2266 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 6 | 2016-09-27 | 0.6333 | 0.6040 | -0.0293 | +0.0476 | +0.3174 | -4.0000 |
| NVDA | 7 | 2017-10-05 | 0.4909 | 0.5242 | +0.0333 | +0.0952 | +0.0603 | +2.0000 |
| NVDA | 8 | 2018-10-15 | 0.2874 | 0.2804 | -0.0069 | +0.0000 | -0.1621 | -18.0000 |
| NVDA | 9 | 2019-10-24 | 0.6724 | 0.7213 | +0.0489 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 10 | 2020-11-02 | 0.6406 | 0.6220 | -0.0185 | +0.0159 | -0.0175 | +2.0000 |
| NVDA | 11 | 2021-11-10 | 0.6585 | 0.5903 | -0.0682 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 12 | 2022-11-18 | 0.4754 | 0.5609 | +0.0855 | +0.0476 | +0.0999 | +2.0000 |
| NVDA | 13 | 2023-11-30 | 0.4201 | 0.6081 | +0.1880 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 14 | 2024-12-10 | 0.5422 | 0.5201 | -0.0221 | +0.0159 | -0.0399 | -2.0000 |
| NVDA | 15 | 2025-12-22 | 0.6871 | 0.6536 | -0.0335 | +0.0000 | -0.0038 | -8.0000 |
| TSLA | 0 | 2014-01-30 | 0.6330 | 0.5342 | -0.0988 | -0.0317 | -0.0035 | -4.0000 |
| TSLA | 1 | 2014-11-12 | 0.8049 | 0.7549 | -0.0500 | -0.0159 | +0.0067 | -4.0000 |
| TSLA | 2 | 2015-08-28 | 0.3537 | 0.4557 | +0.1020 | +0.0952 | +0.0070 | -2.0000 |
| TSLA | 3 | 2016-06-14 | 0.3043 | 0.4827 | +0.1784 | +0.1587 | +0.1871 | -1.0000 |
| TSLA | 4 | 2017-03-29 | 0.5136 | 0.5616 | +0.0480 | +0.0000 | +0.0000 | +0.0000 |
| TSLA | 5 | 2018-01-11 | 0.6272 | 0.5995 | -0.0277 | +0.0635 | +0.0807 | -2.0000 |
| TSLA | 6 | 2018-10-25 | 0.7923 | 0.7515 | -0.0408 | +0.0794 | +0.0455 | -1.0000 |
| TSLA | 7 | 2019-08-13 | 0.3755 | 0.5319 | +0.1564 | +0.0794 | +0.0656 | +4.0000 |
| TSLA | 8 | 2020-05-28 | 0.6185 | 0.4240 | -0.1944 | -0.1111 | -0.1100 | -10.0000 |
| TSLA | 9 | 2021-03-12 | 0.6202 | 0.6769 | +0.0567 | +0.0476 | +0.0970 | +2.0000 |
| TSLA | 10 | 2021-12-23 | 0.6043 | 0.5743 | -0.0300 | +0.0317 | +0.1622 | +10.0000 |
| TSLA | 11 | 2022-10-10 | 0.4584 | 0.4770 | +0.0185 | -0.0794 | -0.1398 | -2.0000 |
| TSLA | 12 | 2023-07-27 | 0.6413 | 0.4256 | -0.2157 | -0.1270 | -0.1758 | +3.0000 |
| TSLA | 13 | 2024-05-10 | 0.6821 | 0.5211 | -0.1611 | -0.0952 | -0.1752 | +9.0000 |
| TSLA | 14 | 2025-02-27 | 0.6193 | 0.4162 | -0.2032 | -0.1587 | -0.1773 | -2.0000 |
| TSLA | 15 | 2025-12-11 | 0.6613 | 0.4698 | -0.1915 | +0.0159 | +0.0357 | -2.0000 |

### tc

| ticker | period | test_start | base AUC | treat AUC | ΔAUC | Δacc | Δnet | Δpos.changes |
|---|---|---|---|---|---|---|---|---|
| AAPL | 0 | 2010-08-04 | 0.4607 | 0.5071 | +0.0464 | -0.0317 | +0.0189 | +4.0000 |
| AAPL | 1 | 2011-08-11 | 0.7234 | 0.7466 | +0.0232 | +0.0476 | +0.0947 | +4.0000 |
| AAPL | 2 | 2012-08-20 | 0.5485 | 0.6638 | +0.1154 | +0.1905 | +0.1563 | +2.0000 |
| AAPL | 3 | 2013-08-30 | 0.5305 | 0.6242 | +0.0937 | +0.1429 | +0.0503 | +10.0000 |
| AAPL | 4 | 2014-09-10 | 0.3582 | 0.3679 | +0.0098 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 5 | 2015-09-18 | 0.6181 | 0.5875 | -0.0306 | +0.0317 | +0.0005 | -1.0000 |
| AAPL | 6 | 2016-09-27 | 0.7389 | 0.6833 | -0.0556 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 7 | 2017-10-05 | 0.6983 | 0.4750 | -0.2233 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 8 | 2018-10-15 | 0.5710 | 0.6420 | +0.0710 | -0.1111 | -0.0989 | -9.0000 |
| AAPL | 9 | 2019-10-24 | 0.4564 | 0.6993 | +0.2429 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 10 | 2020-11-02 | 0.4777 | 0.6258 | +0.1481 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 11 | 2021-11-10 | 0.5258 | 0.7274 | +0.2016 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 12 | 2022-11-18 | 0.3209 | 0.3221 | +0.0012 | -0.0159 | +0.0208 | -1.0000 |
| AAPL | 13 | 2023-11-30 | 0.6748 | 0.5927 | -0.0822 | -0.0794 | -0.0152 | -2.0000 |
| AAPL | 14 | 2024-12-10 | 0.6792 | 0.6889 | +0.0097 | +0.1587 | +0.0024 | +8.0000 |
| AAPL | 15 | 2025-12-22 | 0.7377 | 0.6023 | -0.1354 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 0 | 2010-02-26 | 0.5265 | 0.5608 | +0.0343 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 1 | 2011-03-16 | 0.6944 | 0.5962 | -0.0983 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 2 | 2012-04-03 | 0.7431 | 0.8194 | +0.0764 | -0.0159 | +0.0675 | -2.0000 |
| AMZN | 3 | 2013-04-25 | 0.5526 | 0.4837 | -0.0689 | +0.0159 | -0.0182 | -2.0000 |
| AMZN | 4 | 2014-05-14 | 0.7694 | 0.7224 | -0.0469 | +0.0794 | +0.0285 | +2.0000 |
| AMZN | 5 | 2015-06-03 | 0.5099 | 0.2884 | -0.2215 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 6 | 2016-06-21 | 0.7796 | 0.8043 | +0.0247 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 7 | 2017-07-11 | 0.4630 | 0.5370 | +0.0741 | +0.1270 | +0.0482 | +2.0000 |
| AMZN | 8 | 2018-07-30 | 0.5459 | 0.4872 | -0.0587 | +0.0476 | +0.0383 | -8.0000 |
| AMZN | 9 | 2019-08-19 | 0.6111 | 0.7613 | +0.1502 | +0.0317 | +0.0078 | -3.0000 |
| AMZN | 10 | 2020-09-04 | 0.6430 | 0.5814 | -0.0616 | -0.1429 | -0.0335 | +3.0000 |
| AMZN | 11 | 2021-09-24 | 0.7000 | 0.6892 | -0.0108 | -0.0635 | -0.0348 | -2.0000 |
| AMZN | 12 | 2022-10-13 | 0.5831 | 0.6535 | +0.0704 | +0.0635 | +0.0667 | +1.0000 |
| AMZN | 13 | 2023-11-02 | 0.5774 | 0.6226 | +0.0453 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 14 | 2024-11-21 | 0.6721 | 0.5349 | -0.1372 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 15 | 2025-12-15 | 0.6071 | 0.5692 | -0.0380 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 0 | 2010-08-04 | 0.6418 | 0.6388 | -0.0031 | +0.0159 | +0.0199 | +2.0000 |
| GOOGL | 1 | 2011-08-11 | 0.5401 | 0.4733 | -0.0668 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 2 | 2012-08-20 | 0.5190 | 0.4504 | -0.0685 | +0.0159 | -0.0659 | -4.0000 |
| GOOGL | 3 | 2013-08-30 | 0.5370 | 0.5420 | +0.0049 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 4 | 2014-09-10 | 0.3848 | 0.5041 | +0.1193 | +0.0635 | +0.0307 | -3.0000 |
| GOOGL | 5 | 2015-09-18 | 0.6745 | 0.6266 | -0.0478 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 6 | 2016-09-27 | 0.6569 | 0.7010 | +0.0441 | +0.0159 | +0.0160 | -2.0000 |
| GOOGL | 7 | 2017-10-05 | 0.6043 | 0.4144 | -0.1899 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 8 | 2018-10-15 | 0.6969 | 0.5844 | -0.1125 | -0.0794 | -0.1503 | -4.0000 |
| GOOGL | 9 | 2019-10-24 | 0.4564 | 0.4616 | +0.0052 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 10 | 2020-11-02 | 0.4669 | 0.4547 | -0.0122 | +0.0159 | +0.0110 | -4.0000 |
| GOOGL | 11 | 2021-11-10 | 0.4820 | 0.6483 | +0.1662 | +0.1429 | -0.0064 | -2.0000 |
| GOOGL | 12 | 2022-11-18 | 0.4007 | 0.3768 | -0.0239 | -0.0635 | -0.0347 | +4.0000 |
| GOOGL | 13 | 2023-11-30 | 0.4719 | 0.5130 | +0.0411 | -0.0159 | -0.0125 | +2.0000 |
| GOOGL | 14 | 2024-12-10 | 0.4074 | 0.4759 | +0.0685 | +0.0317 | -0.0579 | +1.0000 |
| GOOGL | 15 | 2025-12-22 | 0.7580 | 0.7886 | +0.0306 | -0.0794 | -0.0743 | -1.0000 |
| META | 0 | 2015-12-21 | 0.5994 | 0.4786 | -0.1207 | -0.1270 | -0.0320 | +6.0000 |
| META | 1 | 2016-08-19 | 0.4425 | 0.5330 | +0.0906 | +0.0000 | +0.0000 | +0.0000 |
| META | 2 | 2017-04-20 | 0.6221 | 0.5234 | -0.0988 | +0.0000 | +0.0000 | +0.0000 |
| META | 3 | 2017-12-15 | 0.7872 | 0.7721 | -0.0151 | -0.0635 | -0.0071 | +2.0000 |
| META | 4 | 2018-08-16 | 0.5809 | 0.5417 | -0.0392 | +0.0635 | -0.0054 | +6.0000 |
| META | 5 | 2019-04-17 | 0.3919 | 0.4116 | +0.0198 | +0.0317 | -0.0069 | +0.0000 |
| META | 6 | 2019-12-13 | 0.3101 | 0.5480 | +0.2379 | +0.0000 | +0.0000 | +0.0000 |
| META | 7 | 2020-08-13 | 0.5903 | 0.5117 | -0.0786 | -0.0476 | -0.0292 | +8.0000 |
| META | 8 | 2021-04-14 | 0.6003 | 0.6446 | +0.0442 | +0.0000 | +0.0000 | +0.0000 |
| META | 9 | 2021-12-09 | 0.5708 | 0.6241 | +0.0533 | +0.1270 | +0.0566 | +0.0000 |
| META | 10 | 2022-08-10 | 0.6323 | 0.6069 | -0.0254 | +0.0635 | -0.0842 | -2.0000 |
| META | 11 | 2023-04-11 | 0.5524 | 0.5096 | -0.0427 | +0.0000 | +0.0000 | +0.0000 |
| META | 12 | 2023-12-07 | 0.5129 | 0.6260 | +0.1132 | -0.0159 | -0.0245 | -2.0000 |
| META | 13 | 2024-08-08 | 0.6081 | 0.6663 | +0.0582 | +0.0000 | +0.0000 | +0.0000 |
| META | 14 | 2025-04-09 | 0.6924 | 0.7078 | +0.0154 | +0.0000 | +0.0185 | +2.0000 |
| META | 15 | 2025-12-08 | 0.5396 | 0.5896 | +0.0500 | +0.0317 | -0.0146 | +2.0000 |
| MSFT | 0 | 2010-08-04 | 0.4864 | 0.5086 | +0.0222 | -0.0794 | -0.0592 | -6.0000 |
| MSFT | 1 | 2011-08-11 | 0.6628 | 0.5843 | -0.0785 | +0.0159 | +0.0542 | +6.0000 |
| MSFT | 2 | 2012-08-20 | 0.4959 | 0.4270 | -0.0689 | +0.0317 | +0.0414 | +0.0000 |
| MSFT | 3 | 2013-08-30 | 0.4893 | 0.5251 | +0.0358 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 4 | 2014-09-10 | 0.3132 | 0.2234 | -0.0898 | +0.0952 | -0.0298 | -6.0000 |
| MSFT | 5 | 2015-09-18 | 0.5469 | 0.5099 | -0.0370 | +0.0000 | -0.0032 | +4.0000 |
| MSFT | 6 | 2016-09-27 | 0.7227 | 0.5618 | -0.1609 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 7 | 2017-10-05 | 0.7376 | 0.6669 | -0.0707 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 8 | 2018-10-15 | 0.5329 | 0.4958 | -0.0371 | +0.0476 | +0.0693 | +3.0000 |
| MSFT | 9 | 2019-10-24 | 0.3804 | 0.3906 | +0.0102 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 10 | 2020-11-02 | 0.6757 | 0.7727 | +0.0969 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 11 | 2021-11-10 | 0.4062 | 0.5800 | +0.1738 | +0.1270 | -0.0312 | -9.0000 |
| MSFT | 12 | 2022-11-18 | 0.6014 | 0.5665 | -0.0349 | -0.0317 | -0.0777 | -4.0000 |
| MSFT | 13 | 2023-11-30 | 0.5747 | 0.3660 | -0.2086 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 14 | 2024-12-10 | 0.6101 | 0.8169 | +0.2068 | +0.0952 | +0.1217 | +4.0000 |
| MSFT | 15 | 2025-12-22 | 0.6708 | 0.5849 | -0.0858 | -0.0317 | -0.0248 | -4.0000 |
| NVDA | 0 | 2010-08-04 | 0.8436 | 0.9012 | +0.0577 | +0.0794 | +0.0844 | +2.0000 |
| NVDA | 1 | 2011-08-11 | 0.3184 | 0.3087 | -0.0097 | +0.0794 | +0.2618 | +3.0000 |
| NVDA | 2 | 2012-08-20 | 0.5585 | 0.6023 | +0.0438 | +0.0159 | +0.0359 | -4.0000 |
| NVDA | 3 | 2013-08-30 | 0.5526 | 0.5317 | -0.0209 | -0.0159 | -0.0318 | +2.0000 |
| NVDA | 4 | 2014-09-10 | 0.6185 | 0.5495 | -0.0690 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 5 | 2015-09-18 | 0.6954 | 0.5520 | -0.1435 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 6 | 2016-09-27 | 0.6333 | 0.7076 | +0.0742 | +0.0952 | +0.4097 | +9.0000 |
| NVDA | 7 | 2017-10-05 | 0.4909 | 0.4828 | -0.0081 | +0.1111 | +0.0538 | +5.0000 |
| NVDA | 8 | 2018-10-15 | 0.2874 | 0.5032 | +0.2158 | +0.1111 | -0.0340 | +1.0000 |
| NVDA | 9 | 2019-10-24 | 0.6724 | 0.7399 | +0.0675 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 10 | 2020-11-02 | 0.6406 | 0.6262 | -0.0144 | -0.0159 | +0.0194 | -5.0000 |
| NVDA | 11 | 2021-11-10 | 0.6585 | 0.7566 | +0.0981 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 12 | 2022-11-18 | 0.4754 | 0.4936 | +0.0182 | -0.0159 | -0.0250 | +2.0000 |
| NVDA | 13 | 2023-11-30 | 0.4201 | 0.4437 | +0.0237 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 14 | 2024-12-10 | 0.5422 | 0.6132 | +0.0710 | +0.1111 | +0.0670 | +12.0000 |
| NVDA | 15 | 2025-12-22 | 0.6871 | 0.7124 | +0.0253 | +0.0000 | +0.0370 | -2.0000 |
| TSLA | 0 | 2014-01-30 | 0.6330 | 0.6571 | +0.0240 | +0.0000 | +0.0969 | +0.0000 |
| TSLA | 1 | 2014-11-12 | 0.8049 | 0.7272 | -0.0778 | -0.0635 | -0.0834 | +0.0000 |
| TSLA | 2 | 2015-08-28 | 0.3537 | 0.4363 | +0.0826 | +0.1111 | -0.0671 | +0.0000 |
| TSLA | 3 | 2016-06-14 | 0.3043 | 0.3056 | +0.0013 | +0.0000 | +0.1010 | -6.0000 |
| TSLA | 4 | 2017-03-29 | 0.5136 | 0.5111 | -0.0025 | +0.0000 | +0.0000 | +0.0000 |
| TSLA | 5 | 2018-01-11 | 0.6272 | 0.7179 | +0.0908 | +0.1111 | +0.1039 | +3.0000 |
| TSLA | 6 | 2018-10-25 | 0.7923 | 0.6974 | -0.0949 | +0.0000 | +0.0426 | -2.0000 |
| TSLA | 7 | 2019-08-13 | 0.3755 | 0.5406 | +0.1651 | +0.0317 | +0.0344 | +8.0000 |
| TSLA | 8 | 2020-05-28 | 0.6185 | 0.4921 | -0.1264 | -0.1270 | -0.0475 | -8.0000 |
| TSLA | 9 | 2021-03-12 | 0.6202 | 0.6689 | +0.0488 | -0.0476 | -0.1575 | +3.0000 |
| TSLA | 10 | 2021-12-23 | 0.6043 | 0.5731 | -0.0312 | -0.1270 | -0.1002 | +2.0000 |
| TSLA | 11 | 2022-10-10 | 0.4584 | 0.5205 | +0.0620 | +0.0476 | -0.0336 | -1.0000 |
| TSLA | 12 | 2023-07-27 | 0.6413 | 0.5988 | -0.0424 | -0.0794 | -0.1581 | +2.0000 |
| TSLA | 13 | 2024-05-10 | 0.6821 | 0.6979 | +0.0158 | +0.0159 | -0.0615 | -6.0000 |
| TSLA | 14 | 2025-02-27 | 0.6193 | 0.6301 | +0.0108 | +0.0794 | +0.1439 | +4.0000 |
| TSLA | 15 | 2025-12-11 | 0.6613 | 0.4594 | -0.2019 | +0.0159 | +0.0255 | +1.0000 |

### comention

_No paired folds._

## Execution notes

- News corpus (live files): 4303 rows, 7 tickers, 2014-06-09 → 2026-08-26. GDELT snapshot files, if present, are diagnostics-only (mixed date formats, recent-only).
- AAPL: raw=4638 common-valid=4439 baseline_cols=39 candidates=mr_expma=25, tc=4, comention=3 step=258 folds=16.
- AMZN: raw=4638 common-valid=4549 baseline_cols=39 candidates=mr_expma=25, tc=4, comention=3 step=265 folds=16.
- GOOGL: raw=4638 common-valid=4439 baseline_cols=31 candidates=mr_expma=25, tc=4, comention=3 step=258 folds=16.
- META: raw=3283 common-valid=3084 baseline_cols=39 candidates=mr_expma=25, tc=4, comention=3 step=167 folds=16.
- MSFT: raw=4638 common-valid=4439 baseline_cols=39 candidates=mr_expma=25, tc=4, comention=3 step=258 folds=16.
- NVDA: raw=4638 common-valid=4439 baseline_cols=39 candidates=mr_expma=25, tc=4, comention=3 step=258 folds=16.
- TSLA: raw=3760 common-valid=3561 baseline_cols=39 candidates=mr_expma=25, tc=4, comention=3 step=199 folds=16.

## How to reproduce

```bash
uv run python docs/research/candidate_features_ab.py
```
