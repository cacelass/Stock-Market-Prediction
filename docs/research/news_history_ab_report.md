# News-sentiment history A/B (GDELT DOC API blocked → Google News RSS fallback) — paired per-ticker walk-forward

> **Experiment only.** Real news history scored by the existing sentiment pipeline, merged on the fly into the frozen interim contract. Nothing here changes production code or regenerates the interim files.

## Headline verdict

| treatment | verdict | pooled ΔAUC (mean±std, folds) | pooled Δaccuracy | Δnet return/fold | worst-fold ΔAUC | tickers AUC not worse (≥0) | tickers ΔAUC>0 |
|---|---|---|---|---|---|---|---|
| +sentiment (15 cols: pipeline daily + legacy aliases) | **no-lift** | -0.0037±0.0699 (112 folds) | +0.0041 | -0.0103 | -0.1732 | 4/7 | 4/7 |

- **Verdict**: `no-lift` — pooled mean dAUC > 0 (-0.0037); worst pooled-fold dAUC >= -0.02 (-0.1732).
- stricter prior-candidate bar: FAIL (mean dAUC >= +0.005 (-0.0037); ticker-mean dAUC >= +0.005 (-0.0037); worst-fold dAUC >= -0.02 (-0.1732)).
- Direction convention: ΔAUC / Δaccuracy / Δnet > 0 and Δcost < 0 are improvements. Only the paired deltas are interpretable, not the absolute levels.

## Methodology

- Data: `data/interim/features_<TICKER>_ml_ready.csv` (W5 frozen interim, 36-col contract via `available_feature_cols`) + `data/raw/news_<TICKER>_daily_sentiment.csv` (pipeline VADER+LM). 7 tickers with usable history. News source: **Google News RSS with after:/before: windows (GDELT DOC API returned HTTP 429)**.
- Treatment columns (15): sentiment_compound, sentiment_pos, sentiment_neg, sentiment_neu, sentiment_std, sentiment_news_count, sentiment_pos_ratio, sentiment_neg_ratio, sentiment_neutral_ratio, sentiment_lm_polarity, sentiment_lm_uncertainty, sentiment_lm_net_tone, sentiment_score, sentiment_ma5, sentiment_vol. The daily columns are merged with `enrich_dataset_with_sentiment` (left join on effective trading date, neutral 0 fill); the three legacy aliases are the past-only ones from `build_interim_features::_apply_sentiment` (`sentiment_score = compound`, `sentiment_ma5 = shift(1).rolling(5)`, `sentiment_vol = shift(1).rolling(7).std()`).
- Runner: `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import): rolling train=500, test=63, embargo=5 (= target horizon 5), cost=15 bps/side, RF(n_estimators=100, class_weight='balanced', seed=42); step auto-spread per ticker so 16 folds cover the whole history.
- Rows are restricted to the span covered by the sentiment history and then rows NaN in the baseline OR in any treatment column are dropped from **both** arms: identical row positions and identical folds for the pairing.
- Baseline reproduction: the baseline arm is also run on the FULL frame with the canonical step=63 and a single fold, and compared with fold 0 of `reports/walk_forward_canonical.md` (same seed/model/geometry).
- **Adopt gate (I18-style, pre-registered)**: pooled mean ΔAUC > 0 AND worst pooled-fold ΔAUC >= -0.02 AND >= 4 tickers with mean ΔAUC >= 0. `not-testable` = < 3 paired folds. A `no-lift` verdict with real data is a valid outcome.
- Elapsed wall time of the A/B stage: 52.8s.

## Sentiment history inventory

| ticker | daily rows (days with news) | total articles | first | last |
|---|---|---|---|---|
| AAPL | 1823 (1823) | 5143 | 2017-01-03 | 2026-03-26 |
| MSFT | 1864 (1864) | 5011 | 2017-01-03 | 2026-03-26 |
| GOOGL | 1880 (1880) | 5143 | 2017-01-04 | 2026-03-26 |
| AMZN | 1912 (1912) | 5588 | 2017-01-03 | 2026-03-26 |
| META | 1842 (1842) | 4917 | 2017-01-04 | 2026-03-26 |
| TSLA | 1883 (1883) | 6546 | 2017-01-04 | 2026-03-26 |
| NVDA | 1934 (1934) | 5855 | 2017-01-03 | 2026-03-26 |

## Coverage after the on-the-fly merge

| ticker | raw interim rows | rows in history span | common-valid rows | survived (% raw) | rows with news (%) | non-neutral rows (%) | span |
|---|---|---|---|---|---|---|---|
| AAPL | 4638 | 2319 | 2319 | 50.0% | 78.5% | 64.9% | 2017-01-03 → 2026-03-26 |
| MSFT | 4638 | 2319 | 2319 | 50.0% | 80.3% | 68.2% | 2017-01-03 → 2026-03-26 |
| GOOGL | 4638 | 2318 | 2318 | 50.0% | 81.0% | 65.8% | 2017-01-04 → 2026-03-26 |
| AMZN | 4638 | 2319 | 2319 | 50.0% | 82.4% | 78.9% | 2017-01-03 → 2026-03-26 |
| META | 3283 | 2318 | 2318 | 70.6% | 79.3% | 64.9% | 2017-01-04 → 2026-03-26 |
| TSLA | 3760 | 2318 | 2318 | 61.6% | 81.1% | 67.5% | 2017-01-04 → 2026-03-26 |
| NVDA | 4638 | 2319 | 2319 | 50.0% | 83.3% | 68.3% | 2017-01-03 → 2026-03-26 |

## Baseline reproduction (canonical fold 0)

| ticker | reference test_start | ref AUC | reproduced AUC | ΔAUC | ref accuracy | reproduced accuracy |
|---|---|---|---|---|---|---|
| AAPL | 2010-08-04 | 0.4672 | 0.4672 | +0.0000 | 0.5079 | 0.5079 |
| MSFT | 2010-08-04 | 0.4593 | 0.4593 | -0.0000 | 0.4762 | 0.4762 |
| GOOGL | 2010-08-04 | 0.6459 | 0.6459 | +0.0000 | 0.5714 | 0.5714 |
| AMZN | 2010-08-05 | 0.5309 | 0.5309 | +0.0000 | 0.4444 | 0.4444 |
| META | 2015-12-21 | 0.6394 | 0.6394 | +0.0000 | 0.6190 | 0.6190 |
| TSLA | 2014-01-30 | 0.7212 | 0.7212 | -0.0000 | 0.6190 | 0.6190 |
| NVDA | 2010-08-04 | 0.7698 | 0.7698 | -0.0000 | 0.6349 | 0.6349 |

## I18-style gate (computed)

| check | result | value |
|---|---|---|
| pooled mean dAUC > 0 | FAIL | -0.0037 |
| worst pooled-fold dAUC >= -0.02 | FAIL | -0.1732 |
| tickers with mean dAUC >= 0 >= 4 | PASS | 4/7 |
| mean dAUC >= +0.005 | FAIL | -0.0037 |
| mean daccuracy >= 0 | PASS | +0.0041 |
| ticker-mean dAUC >= +0.005 | FAIL | -0.0037 |
| tickers with dAUC > 0 >= 4 | PASS | 4/7 |
| worst-fold dAUC >= -0.02 | FAIL | -0.1732 |

## Per-ticker paired deltas

| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | worst-fold ΔAUC | base acc | Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean | Δcost mean |
|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | 0.5580 | 0.5406 | -0.0174±0.0743 | -0.1646 | 0.5804 | +0.0169±0.0631 | +0.0063±0.0229 | +0.7500 | +0.0011 |
| AMZN | 16 | 0.6385 | 0.6272 | -0.0113±0.0630 | -0.1423 | 0.6369 | -0.0040±0.0526 | +0.0024±0.0382 | -0.4375 | -0.0007 |
| GOOGL | 16 | 0.6368 | 0.6033 | -0.0335±0.0727 | -0.1732 | 0.6210 | -0.0119±0.0391 | -0.0231±0.0490 | +2.3750 | +0.0036 |
| META | 16 | 0.5405 | 0.5440 | +0.0035±0.0745 | -0.1286 | 0.5764 | +0.0179±0.0437 | -0.0058±0.0650 | +0.7500 | +0.0011 |
| MSFT | 16 | 0.5689 | 0.5899 | +0.0211±0.0701 | -0.0883 | 0.6726 | +0.0050±0.0326 | -0.0009±0.0284 | +0.3750 | +0.0006 |
| NVDA | 16 | 0.5420 | 0.5456 | +0.0036±0.0628 | -0.0895 | 0.5020 | +0.0119±0.0315 | -0.0326±0.1040 | +0.6250 | +0.0009 |
| TSLA | 16 | 0.5684 | 0.5763 | +0.0079±0.0698 | -0.1121 | 0.5258 | -0.0069±0.0666 | -0.0181±0.0745 | +1.9375 | +0.0029 |
| **POOLED (folds)** | 112 | 0.5790 | 0.5753 | -0.0037±0.0699 | -0.1732 | 0.5879 | +0.0041±0.0488 | -0.0103±0.0606 | +0.9107 | +0.0014 |

## Fold-level paired deltas (appendix)

| ticker | fold | test_start | test_end | base AUC | treat AUC | ΔAUC | Δacc | Δnet |
|---|---|---|---|---|---|---|---|---|
| AAPL | 0 | 2019-01-07 | 2019-04-05 | 0.4136 | 0.3976 | -0.0159 | +0.0000 | +0.0000 |
| AAPL | 1 | 2019-06-24 | 2019-09-20 | 0.4805 | 0.5500 | +0.0695 | +0.0000 | +0.0104 |
| AAPL | 2 | 2019-12-06 | 2020-03-09 | 0.3668 | 0.2500 | -0.1168 | +0.0000 | +0.0000 |
| AAPL | 3 | 2020-05-26 | 2020-08-21 | 0.5384 | 0.5733 | +0.0349 | -0.0159 | +0.0022 |
| AAPL | 4 | 2020-11-06 | 2021-02-08 | 0.6081 | 0.6398 | +0.0317 | +0.0000 | +0.0000 |
| AAPL | 5 | 2021-04-27 | 2021-07-26 | 0.4569 | 0.4830 | +0.0261 | +0.1429 | +0.0757 |
| AAPL | 6 | 2021-10-11 | 2022-01-07 | 0.5426 | 0.4449 | -0.0977 | -0.0159 | +0.0220 |
| AAPL | 7 | 2022-03-28 | 2022-06-27 | 0.8558 | 0.7614 | -0.0944 | +0.0476 | +0.0146 |
| AAPL | 8 | 2022-09-13 | 2022-12-09 | 0.6208 | 0.6319 | +0.0111 | +0.0635 | +0.0185 |
| AAPL | 9 | 2023-03-01 | 2023-05-30 | 0.5800 | 0.5676 | -0.0125 | +0.0000 | +0.0000 |
| AAPL | 10 | 2023-08-16 | 2023-11-13 | 0.4974 | 0.5572 | +0.0598 | +0.0000 | +0.0000 |
| AAPL | 11 | 2024-02-01 | 2024-05-01 | 0.4853 | 0.5817 | +0.0964 | +0.1746 | -0.0179 |
| AAPL | 12 | 2024-07-19 | 2024-10-16 | 0.5496 | 0.4952 | -0.0544 | -0.0635 | -0.0025 |
| AAPL | 13 | 2025-01-03 | 2025-04-04 | 0.6816 | 0.6950 | +0.0134 | -0.0159 | +0.0114 |
| AAPL | 14 | 2025-06-24 | 2025-09-22 | 0.4794 | 0.4141 | -0.0653 | +0.0000 | +0.0000 |
| AAPL | 15 | 2025-12-08 | 2026-03-10 | 0.7708 | 0.6062 | -0.1646 | -0.0476 | -0.0338 |
| AMZN | 0 | 2019-01-07 | 2019-04-05 | 0.4402 | 0.4587 | +0.0185 | +0.0476 | -0.0307 |
| AMZN | 1 | 2019-06-24 | 2019-09-20 | 0.6944 | 0.6625 | -0.0319 | -0.1111 | -0.0118 |
| AMZN | 2 | 2019-12-06 | 2020-03-09 | 0.5385 | 0.5147 | -0.0238 | -0.0159 | -0.0015 |
| AMZN | 3 | 2020-05-26 | 2020-08-21 | 0.5795 | 0.6253 | +0.0457 | +0.0000 | +0.0000 |
| AMZN | 4 | 2020-11-06 | 2021-02-08 | 0.7256 | 0.5833 | -0.1423 | -0.0317 | -0.0617 |
| AMZN | 5 | 2021-04-27 | 2021-07-26 | 0.6927 | 0.7166 | +0.0238 | +0.0000 | +0.0000 |
| AMZN | 6 | 2021-10-11 | 2022-01-07 | 0.7320 | 0.7002 | -0.0319 | +0.0000 | +0.0000 |
| AMZN | 7 | 2022-03-28 | 2022-06-27 | 0.6310 | 0.6037 | -0.0273 | -0.0952 | +0.1163 |
| AMZN | 8 | 2022-09-13 | 2022-12-09 | 0.6828 | 0.8291 | +0.1463 | +0.1270 | +0.0544 |
| AMZN | 9 | 2023-03-01 | 2023-05-30 | 0.4712 | 0.4081 | -0.0631 | +0.0000 | +0.0000 |
| AMZN | 10 | 2023-08-16 | 2023-11-13 | 0.5168 | 0.5484 | +0.0316 | +0.0159 | -0.0060 |
| AMZN | 11 | 2024-02-01 | 2024-05-01 | 0.6785 | 0.7064 | +0.0279 | +0.0159 | -0.0031 |
| AMZN | 12 | 2024-07-19 | 2024-10-16 | 0.6826 | 0.6266 | -0.0560 | -0.0159 | -0.0231 |
| AMZN | 13 | 2025-01-03 | 2025-04-04 | 0.7214 | 0.6887 | -0.0327 | +0.0000 | +0.0051 |
| AMZN | 14 | 2025-06-24 | 2025-09-22 | 0.7799 | 0.7195 | -0.0604 | +0.0000 | +0.0000 |
| AMZN | 15 | 2025-12-08 | 2026-03-10 | 0.6491 | 0.6440 | -0.0051 | +0.0000 | +0.0000 |
| GOOGL | 0 | 2019-01-08 | 2019-04-08 | 0.7212 | 0.6351 | -0.0860 | +0.0000 | -0.0072 |
| GOOGL | 1 | 2019-06-25 | 2019-09-23 | 0.7103 | 0.6951 | -0.0152 | -0.0317 | -0.0008 |
| GOOGL | 2 | 2019-12-09 | 2020-03-10 | 0.5413 | 0.5742 | +0.0329 | +0.0000 | +0.0304 |
| GOOGL | 3 | 2020-05-27 | 2020-08-24 | 0.3675 | 0.4451 | +0.0776 | -0.0476 | +0.0178 |
| GOOGL | 4 | 2020-11-09 | 2021-02-09 | 0.5275 | 0.6220 | +0.0945 | -0.0159 | -0.0267 |
| GOOGL | 5 | 2021-04-28 | 2021-07-27 | 0.7057 | 0.5831 | -0.1226 | -0.0476 | -0.0694 |
| GOOGL | 6 | 2021-10-12 | 2022-01-10 | 0.8111 | 0.7907 | -0.0204 | +0.0476 | -0.0001 |
| GOOGL | 7 | 2022-03-29 | 2022-06-28 | 0.8167 | 0.7076 | -0.1090 | -0.0159 | -0.1795 |
| GOOGL | 8 | 2022-09-14 | 2022-12-12 | 0.5676 | 0.5353 | -0.0323 | -0.0635 | -0.0117 |
| GOOGL | 9 | 2023-03-02 | 2023-05-31 | 0.6626 | 0.5847 | -0.0779 | -0.0159 | -0.0069 |
| GOOGL | 10 | 2023-08-17 | 2023-11-14 | 0.5938 | 0.6151 | +0.0213 | +0.0000 | +0.0000 |
| GOOGL | 11 | 2024-02-02 | 2024-05-02 | 0.6288 | 0.5659 | -0.0629 | +0.0000 | +0.0000 |
| GOOGL | 12 | 2024-07-22 | 2024-10-17 | 0.6528 | 0.5847 | -0.0681 | +0.0952 | -0.0248 |
| GOOGL | 13 | 2025-01-06 | 2025-04-07 | 0.7704 | 0.5972 | -0.1732 | -0.0476 | -0.0145 |
| GOOGL | 14 | 2025-06-25 | 2025-09-23 | 0.5047 | 0.5011 | -0.0037 | -0.0317 | -0.0669 |
| GOOGL | 15 | 2025-12-09 | 2026-03-11 | 0.6068 | 0.6160 | +0.0093 | -0.0159 | -0.0095 |
| META | 0 | 2019-01-08 | 2019-04-08 | 0.7276 | 0.6667 | -0.0609 | -0.0159 | -0.0039 |
| META | 1 | 2019-06-25 | 2019-09-23 | 0.5146 | 0.5186 | +0.0040 | +0.0635 | +0.0609 |
| META | 2 | 2019-12-09 | 2020-03-10 | 0.4765 | 0.5025 | +0.0259 | +0.0159 | -0.0015 |
| META | 3 | 2020-05-27 | 2020-08-24 | 0.4042 | 0.3417 | -0.0625 | +0.0159 | +0.0144 |
| META | 4 | 2020-11-09 | 2021-02-09 | 0.5025 | 0.6005 | +0.0980 | -0.0317 | +0.1034 |
| META | 5 | 2021-04-28 | 2021-07-27 | 0.7012 | 0.5726 | -0.1286 | +0.0000 | +0.0000 |
| META | 6 | 2021-10-12 | 2022-01-10 | 0.6704 | 0.6405 | -0.0299 | +0.0000 | -0.0370 |
| META | 7 | 2022-03-29 | 2022-06-28 | 0.3178 | 0.3739 | +0.0561 | +0.1111 | -0.0307 |
| META | 8 | 2022-09-14 | 2022-12-12 | 0.4506 | 0.4407 | -0.0099 | +0.0000 | +0.0000 |
| META | 9 | 2023-03-02 | 2023-05-31 | 0.6100 | 0.6242 | +0.0142 | -0.0317 | -0.1388 |
| META | 10 | 2023-08-17 | 2023-11-14 | 0.7126 | 0.7401 | +0.0275 | +0.0000 | +0.0000 |
| META | 11 | 2024-02-02 | 2024-05-02 | 0.4295 | 0.5123 | +0.0828 | -0.0159 | -0.1051 |
| META | 12 | 2024-07-22 | 2024-10-17 | 0.6230 | 0.6010 | -0.0219 | +0.0317 | -0.0003 |
| META | 13 | 2025-01-06 | 2025-04-07 | 0.3642 | 0.2932 | -0.0711 | +0.0317 | -0.0648 |
| META | 14 | 2025-06-25 | 2025-09-23 | 0.7289 | 0.6880 | -0.0408 | +0.0000 | +0.0000 |
| META | 15 | 2025-12-09 | 2026-03-11 | 0.4153 | 0.5882 | +0.1729 | +0.1111 | +0.1114 |
| MSFT | 0 | 2019-01-07 | 2019-04-05 | 0.6576 | 0.6951 | +0.0375 | +0.0000 | +0.0000 |
| MSFT | 1 | 2019-06-24 | 2019-09-20 | 0.5685 | 0.6237 | +0.0552 | +0.0794 | +0.0538 |
| MSFT | 2 | 2019-12-06 | 2020-03-09 | 0.4429 | 0.5155 | +0.0726 | +0.0000 | +0.0000 |
| MSFT | 3 | 2020-05-26 | 2020-08-21 | 0.5066 | 0.4640 | -0.0426 | +0.0000 | +0.0000 |
| MSFT | 4 | 2020-11-06 | 2021-02-08 | 0.6752 | 0.6388 | -0.0365 | -0.0159 | -0.0132 |
| MSFT | 5 | 2021-04-27 | 2021-07-26 | 0.4989 | 0.5283 | +0.0294 | -0.0317 | -0.0052 |
| MSFT | 6 | 2021-10-11 | 2022-01-07 | 0.5573 | 0.5539 | -0.0034 | +0.0000 | +0.0000 |
| MSFT | 7 | 2022-03-28 | 2022-06-27 | 0.8326 | 0.8368 | +0.0042 | +0.0317 | -0.0431 |
| MSFT | 8 | 2022-09-13 | 2022-12-09 | 0.5239 | 0.5228 | -0.0011 | +0.0794 | +0.0465 |
| MSFT | 9 | 2023-03-01 | 2023-05-30 | 0.4975 | 0.5808 | +0.0833 | +0.0000 | +0.0000 |
| MSFT | 10 | 2023-08-16 | 2023-11-13 | 0.3632 | 0.5747 | +0.2116 | +0.0000 | +0.0000 |
| MSFT | 11 | 2024-02-01 | 2024-05-01 | 0.4563 | 0.5284 | +0.0722 | -0.0159 | -0.0661 |
| MSFT | 12 | 2024-07-19 | 2024-10-16 | 0.6642 | 0.6642 | +0.0000 | -0.0317 | -0.0072 |
| MSFT | 13 | 2025-01-03 | 2025-04-04 | 0.6479 | 0.5997 | -0.0482 | -0.0159 | -0.0033 |
| MSFT | 14 | 2025-06-24 | 2025-09-22 | 0.5830 | 0.4948 | -0.0883 | +0.0000 | +0.0000 |
| MSFT | 15 | 2025-12-08 | 2026-03-10 | 0.6262 | 0.6177 | -0.0085 | +0.0000 | +0.0235 |
| NVDA | 0 | 2019-01-07 | 2019-04-05 | 0.5219 | 0.5454 | +0.0235 | -0.0159 | -0.0456 |
| NVDA | 1 | 2019-06-24 | 2019-09-20 | 0.6714 | 0.7281 | +0.0566 | -0.0476 | -0.0737 |
| NVDA | 2 | 2019-12-06 | 2020-03-09 | 0.5025 | 0.6396 | +0.1371 | +0.0476 | -0.0086 |
| NVDA | 3 | 2020-05-26 | 2020-08-21 | 0.5111 | 0.4216 | -0.0895 | +0.0317 | -0.0436 |
| NVDA | 4 | 2020-11-06 | 2021-02-08 | 0.5992 | 0.6203 | +0.0211 | +0.0000 | -0.1594 |
| NVDA | 5 | 2021-04-27 | 2021-07-26 | 0.5077 | 0.4527 | -0.0550 | +0.0317 | +0.0375 |
| NVDA | 6 | 2021-10-11 | 2022-01-07 | 0.2141 | 0.2384 | +0.0242 | -0.0159 | +0.0236 |
| NVDA | 7 | 2022-03-28 | 2022-06-27 | 0.7770 | 0.7558 | -0.0211 | +0.0317 | +0.1221 |
| NVDA | 8 | 2022-09-13 | 2022-12-09 | 0.4717 | 0.4563 | -0.0154 | +0.0159 | -0.3088 |
| NVDA | 9 | 2023-03-01 | 2023-05-30 | 0.4417 | 0.3737 | -0.0680 | +0.0000 | -0.0170 |
| NVDA | 10 | 2023-08-16 | 2023-11-13 | 0.4970 | 0.4354 | -0.0616 | +0.0000 | +0.0000 |
| NVDA | 11 | 2024-02-01 | 2024-05-01 | 0.5041 | 0.5578 | +0.0538 | +0.0794 | +0.0614 |
| NVDA | 12 | 2024-07-19 | 2024-10-16 | 0.5318 | 0.5706 | +0.0388 | -0.0159 | +0.0921 |
| NVDA | 13 | 2025-01-03 | 2025-04-04 | 0.6478 | 0.7158 | +0.0679 | +0.0000 | -0.0938 |
| NVDA | 14 | 2025-06-24 | 2025-09-22 | 0.4842 | 0.5071 | +0.0230 | +0.0476 | -0.0028 |
| NVDA | 15 | 2025-12-08 | 2026-03-10 | 0.7889 | 0.7105 | -0.0784 | +0.0000 | -0.1042 |
| TSLA | 0 | 2019-01-08 | 2019-04-08 | 0.5652 | 0.6100 | +0.0448 | +0.0000 | -0.1360 |
| TSLA | 1 | 2019-06-25 | 2019-09-23 | 0.5719 | 0.6260 | +0.0541 | +0.0317 | +0.0799 |
| TSLA | 2 | 2019-12-09 | 2020-03-10 | 0.2599 | 0.3481 | +0.0883 | +0.0159 | +0.0294 |
| TSLA | 3 | 2020-05-27 | 2020-08-24 | 0.5006 | 0.5227 | +0.0221 | +0.0000 | -0.0851 |
| TSLA | 4 | 2020-11-09 | 2021-02-09 | 0.5542 | 0.5879 | +0.0337 | +0.0000 | -0.0794 |
| TSLA | 5 | 2021-04-28 | 2021-07-27 | 0.8492 | 0.7534 | -0.0958 | -0.2222 | -0.0981 |
| TSLA | 6 | 2021-10-12 | 2022-01-10 | 0.2911 | 0.4498 | +0.1587 | +0.0635 | -0.0178 |
| TSLA | 7 | 2022-03-29 | 2022-06-28 | 0.7288 | 0.7149 | -0.0139 | -0.0317 | -0.0959 |
| TSLA | 8 | 2022-09-14 | 2022-12-12 | 0.6792 | 0.6337 | -0.0455 | +0.0000 | -0.0040 |
| TSLA | 9 | 2023-03-02 | 2023-05-31 | 0.8051 | 0.7848 | -0.0202 | -0.0635 | +0.0949 |
| TSLA | 10 | 2023-08-17 | 2023-11-14 | 0.5222 | 0.5535 | +0.0313 | -0.0317 | -0.0246 |
| TSLA | 11 | 2024-02-02 | 2024-05-02 | 0.6009 | 0.5933 | -0.0076 | +0.0476 | -0.0126 |
| TSLA | 12 | 2024-07-22 | 2024-10-17 | 0.6319 | 0.5646 | -0.0673 | +0.0000 | +0.0000 |
| TSLA | 13 | 2025-01-06 | 2025-04-07 | 0.5605 | 0.6277 | +0.0672 | +0.0000 | -0.0726 |
| TSLA | 14 | 2025-06-25 | 2025-09-23 | 0.4214 | 0.3093 | -0.1121 | +0.0159 | +0.0102 |
| TSLA | 15 | 2025-12-09 | 2026-03-11 | 0.5523 | 0.5417 | -0.0106 | +0.0635 | +0.1218 |

## Data honesty / parse notes

- Google News RSS `pubDate` carries a UTC timestamp (Google often stamps a placeholder hour), so the pipeline converts it to New York time and applies the 16:00 ET cutoff: only post-close items roll to the next trading day.
- Google News RSS returns at most ~100 items per query; many months hit exactly 100 (e.g. NVDA 2024-2025), so those months are the top-100 sample, not the full month.
- Old snapshots in `data/raw/news_<T>_gdelt.csv` contained truncated dates such as `20251230T2` (unparseable by `pd.to_datetime`, 0/47 rows in the AAPL file). The score stage counts and drops unparseable rows; the GDELT files were left untouched because the DOC API was blocked in this run.
- The GDELT DOC API caps ArtList at 250 records per request, so each 90-day chunk is a sample, not the full press corpus. Query is `"<TICKER>" AND sourcecountry:US` and the fetch keeps only rows whose title/body mentions the ticker, so a company covered by name but not by symbol is missed.
- **Source of this run**: the GDELT DOC API was tried first with the pipeline's `fetch_historical_gdelt`; every request returned HTTP 429 (`Please limit requests to one every 5 seconds`), 5 retries / 401 s on the first 90-day chunk, so no GDELT window could be downloaded. The declared fallback is Google News RSS with `after:`/`before:` month windows (free, no key, the other source the pipeline supports via `--source rss`), scored by the same VADER+LM pipeline. The raw RSS corpus lives in `/tmp/opencode/rss_news/` and is regenerated by `--fetch-rss`.

## How to reproduce

```bash
uv run python docs/research/news_history_ab.py --fetch        # GDELT -> data/raw/news_<T>_gdelt.csv
uv run python docs/research/news_history_ab.py --fetch-rss    # fallback RSS -> /tmp/opencode/rss_news/
uv run python docs/research/news_history_ab.py --score --news-source rss   # daily sentiment CSVs
uv run python docs/research/news_history_ab.py --news-source rss           # this report
```
