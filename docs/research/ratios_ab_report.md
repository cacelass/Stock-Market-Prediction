# Ratio-substitution A/B (W3 follow-up) — stationary RATIOS added instead of dropping levels

> **Experiment only.** Three arms are compared on identical walk-forward folds: the frozen 36-column contract, the contract + non-redundant ratio columns, and ratios + 6 level columns removed. Nothing here changes production code or the contract; an `adopt-candidate` verdict only means the arm passes the pre-registered gate below.

## Headline verdicts

| arm | verdict | folds paired | base AUC (pooled) | treat AUC (pooled) | ΔAUC mean±std | worst ΔAUC | Δaccuracy | Δnet/fold | Δpos.changes/fold | tickers ΔAUC>0 |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline (36-col contract, reference) | — | 112 | 0.5729 | — | — | — | — | — | — | — |
| ratios (baseline + non-redundant price/MA ratios) (`ratios`) | **no-lift** | 112 | 0.5729 | 0.5781 | +0.0052±0.0888 | -0.2646 | -0.0075 | +0.0128 | -0.5357 | 4/7 |
| ratios_drop_levels (ratios added, 6 level cols removed) (`ratios_drop_levels`) | **no-lift** | 112 | 0.5729 | 0.5566 | -0.0164±0.1050 | -0.3207 | -0.0188 | +0.0014 | +0.9643 | 1/7 |

- **ratios**: no-lift — failed: pooled mean delta accuracy >= 0 [pooled Δacc=-0.0075]; worst pooled-fold delta AUC >= -0.02 [worst ΔAUC=-0.2646].
- **ratios_drop_levels**: no-lift — failed: pooled mean delta AUC >= +0.005 [pooled ΔAUC=-0.0164]; pooled mean delta accuracy >= 0 [pooled Δacc=-0.0188]; ticker-mean-of-means delta AUC >= +0.005 [ticker-mean ΔAUC=-0.0164]; delta AUC mean > 0 in >= 4 tickers [1/7 tickers > 0]; worst pooled-fold delta AUC >= -0.02 [worst ΔAUC=-0.3207].

## Cross-run reading vs the prior W3 ablation

The prior ablation (`docs/research/stationary_ablation_ab_report.md`) ran the same data/folds/seed and measured `drop_levels` at ΔAUC=-0.0217 (Δacc=-0.0164) and `stationary_only` at ΔAUC=-0.0349. This run's per-ticker baseline AUCs match that report exactly, so the deltas are comparable across runs:

| question | prior ΔAUC | this run ΔAUC | change |
|---|---|---|---|
| does ratio substitution recover the drop-levels loss? (`drop_levels` → `ratios_drop_levels`) | -0.0217 | -0.0164 | +0.0053 |
| what do the ratios add on top of the intact contract? (`baseline` → `ratios`) | +0.0000 (reference) | +0.0052 | +0.0052 |

Reading: in this run ratio substitution recovers only part of the drop-levels loss and the combined arm still trails the intact baseline; adding the ratios while keeping the levels is the only arm with a non-negative pooled ΔAUC. With 112 folds and a ΔAUC std of ~0.09 across arms, these differences are within fold noise, and every arm fails the worst-fold floor. The ratios do not replace the levels.

## Ratio candidate audit (what is added and why)

Candidates are pre-registered in the script and only added when they are not already represented in the contract: skipped if exactly equal to a contract column (max |diff| < 1e-09) or rank-equivalent for a tree (|corr| >= 0.999). Correlation/duplicate checks run per ticker on the common-valid rows; the table shows the worst ticker.

| candidate | formula | source cols | decision | evidence |
|---|---|---|---|---|
| `ret_ma20` | close / ma_20 - 1 | close, ma_20 | **unavailable** | unavailable: source column(s) absent from the frozen CSVs |
| `ret_ma50` | close / ma_50 - 1 | close, ma_50 | **added** | new: max |corr| vs contract = 0.8933 (`momentum_21`) |
| `ret_ma200` | close / ma_200 - 1 | close, ma_200 | **added** | new: max |corr| vs contract = 0.8677 (`momentum_63`) |
| `ma50_ma200` | ma_50 / ma_200 - 1 | ma_50, ma_200 | **added** | new: max |corr| vs contract = 0.6723 (`momentum_63`) |
| `price_bb_upper` | close / bb_upper - 1 | close, bb_upper | **added** | new: max |corr| vs contract = 0.7818 (`bb_position`) |
| `price_bb_lower` | close / bb_lower - 1 | close, bb_lower | **added** | new: max |corr| vs contract = 0.7776 (`bb_width`) |
| `price_rolling_max` | close / rolling_max - 1 | close, rolling_max | **skipped_exact_duplicate** | skipped: exact duplicate of `drawdown` |
| `ret_vwap` | close / vwap - 1 | close, vwap | **skipped_redundant** | skipped: rank-equivalent to `vwap_ratio` (|corr|=1.0000) |

- **Added to the `ratios` arm (5):** `ret_ma50`, `ret_ma200`, `ma50_ma200`, `price_bb_upper`, `price_bb_lower`.
- `ma_20` does not exist in the frozen CSVs nor in the contract, so `ret_ma20` is unavailable; the ret_ma family uses the available `ma_50` / `ma_200`.
- `price_rolling_max` is not new: `close/rolling_max - 1` is exactly the contract's `drawdown`. `ret_vwap` is not new either: it is `vwap_ratio - 1`, a monotone transform a tree cannot exploit differently (`vwap` is also not in the contract).
- `bb_position` / `bb_width` already exist as band ratios, but `close/bb_upper - 1` and `close/bb_lower - 1` are different transforms (max |corr| ~0.75 with `bb_position`), so they are added as new information rather than duplicates.

## Methodology

- Data: `data/interim/features_<TICKER>_ml_ready.csv` (frozen interim, 94-column CSVs; real rows only). Run: train=500, test=63, step=auto-spread per ticker, max_folds=16, embargo=5 (= horizon 5), cost=15 bps/side, RF(n_estimators=100, class_weight='balanced', seed=42). Elapsed wall time: 79.3s.
- Runner: `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import), which uses `inversion/backtest/walk_forward_framework.walk_forward_validate`.
- Baseline columns per ticker: `available_feature_cols(df)` from `inversion/models/constants.py` (the canonical contract), identical to `scripts/walk_forward_canonical.py`.
- Ratios are built point-wise / trailing from CSV columns before any row dropping (no look-ahead). **Common valid rows (one frame per ticker, all arms):** rows NaN in the full baseline contract are dropped once before any arm is fitted; the ratios are functions of contract columns so they add no NaN (asserted per ticker). All arms see identical row positions and identical folds; deltas are paired per fold (merge on ticker/period/test_start/test_end, inner).
- Metrics per fold: accuracy, AUC, strategy return net/gross (long if previous prediction=1, canonical definition), cost, position changes. Δ = arm − baseline, paired. AUC is NaN on single-class test folds and excluded pairwise (counts shown as n in the appendix).
- **adopt-candidate** rule (I18-style, pre-registered in the script docstring): pooled-fold mean ΔAUC ≥ +0.005 AND pooled mean Δaccuracy ≥ 0 AND ticker-mean-of-means ΔAUC ≥ +0.005 AND ΔAUC mean > 0 in ≥ 4 tickers AND worst pooled-fold ΔAUC ≥ −0.02. Otherwise a tested arm is **no-lift**; **not-testable** = <3 paired folds or the arm changes nothing. Thresholds are stated so raw deltas can be re-read against any other gate.

## Arm definitions (explicit column lists)

### baseline — 36 kept, 0 added, 0 removed

- kept (36): `return`, `volatility`, `volatility_21`, `rsi`, `momentum_10`, `momentum_21`, `momentum_63`, `ma_50`, `ma_200`, `hl_range`, `oc_range`, `log_volume`, `vwap_ratio`, `lag_1`, `lag_5`, `lag_20`, `day_of_week`, `month`, `week_of_year`, `quarter`, `bb_upper`, `bb_lower`, `bb_position`, `bb_width`, `atr_14`, `atr_ratio`, `obv`, `obv_change`, `volume_ratio`, `rsi_change`, `rsi_ma`, `vol_5`, `vol_63`, `vol_ratio`, `rolling_max`, `drawdown`
- added (0): —
- removed (0): —

### ratios — 41 kept, 5 added, 0 removed

- kept (41): `return`, `volatility`, `volatility_21`, `rsi`, `momentum_10`, `momentum_21`, `momentum_63`, `ma_50`, `ma_200`, `hl_range`, `oc_range`, `log_volume`, `vwap_ratio`, `lag_1`, `lag_5`, `lag_20`, `day_of_week`, `month`, `week_of_year`, `quarter`, `bb_upper`, `bb_lower`, `bb_position`, `bb_width`, `atr_14`, `atr_ratio`, `obv`, `obv_change`, `volume_ratio`, `rsi_change`, `rsi_ma`, `vol_5`, `vol_63`, `vol_ratio`, `rolling_max`, `drawdown`, `ret_ma50`, `ret_ma200`, `ma50_ma200`, `price_bb_upper`, `price_bb_lower`
- added (5): `ret_ma50`, `ret_ma200`, `ma50_ma200`, `price_bb_upper`, `price_bb_lower`
- removed (0): —

### ratios_drop_levels — 35 kept, 5 added, 6 removed

- kept (35): `return`, `volatility`, `volatility_21`, `rsi`, `momentum_10`, `momentum_21`, `momentum_63`, `hl_range`, `oc_range`, `log_volume`, `vwap_ratio`, `lag_1`, `lag_5`, `lag_20`, `day_of_week`, `month`, `week_of_year`, `quarter`, `bb_position`, `bb_width`, `atr_14`, `atr_ratio`, `obv_change`, `volume_ratio`, `rsi_change`, `rsi_ma`, `vol_5`, `vol_63`, `vol_ratio`, `drawdown`, `ret_ma50`, `ret_ma200`, `ma50_ma200`, `price_bb_upper`, `price_bb_lower`
- added (5): `ret_ma50`, `ret_ma200`, `ma50_ma200`, `price_bb_upper`, `price_bb_lower`
- removed (6): `ma_50`, `ma_200`, `bb_upper`, `bb_lower`, `obv`, `rolling_max`

## Data inventory per ticker

| ticker | rows (common-valid / raw) | span | baseline cols | ratios | ratios_drop_levels | step | folds/arm | ratio NaN added by common-valid |
|---|---|---|---|---|---|---|---|---|
| AAPL | 4439 / 4638 | 2007-10-17 → 2026-03-25 | 36 | 41 | 35 | 258 | 16 | 0 |
| AMZN | 4438 / 4638 | 2007-10-17 → 2026-03-25 | 36 | 41 | 35 | 258 | 16 | 0 |
| GOOGL | 4439 / 4638 | 2007-10-17 → 2026-03-25 | 36 | 41 | 35 | 258 | 16 | 0 |
| META | 3084 / 3283 | 2013-03-07 → 2026-03-25 | 36 | 41 | 35 | 167 | 16 | 0 |
| MSFT | 4439 / 4638 | 2007-10-17 → 2026-03-25 | 36 | 41 | 35 | 258 | 16 | 0 |
| NVDA | 4439 / 4638 | 2007-10-17 → 2026-03-25 | 36 | 41 | 35 | 258 | 16 | 0 |
| TSLA | 3561 / 3760 | 2011-04-12 → 2026-03-25 | 36 | 41 | 35 | 199 | 16 | 0 |

## Adoption-gate sub-checks (per treatment arm)

### ratios — **no-lift**

| check | passed | detail |
|---|---|---|
| paired folds >= 3 and arm changes >= 1 column | yes | n_paired=112, changes_columns=True |
| pooled mean delta AUC >= +0.005 | yes | pooled ΔAUC=0.0052 |
| pooled mean delta accuracy >= 0 | **no** | pooled Δacc=-0.0075 |
| ticker-mean-of-means delta AUC >= +0.005 | yes | ticker-mean ΔAUC=0.0052 |
| delta AUC mean > 0 in >= 4 tickers | yes | 4/7 tickers > 0 |
| worst pooled-fold delta AUC >= -0.02 | **no** | worst ΔAUC=-0.2646 |

### ratios_drop_levels — **no-lift**

| check | passed | detail |
|---|---|---|
| paired folds >= 3 and arm changes >= 1 column | yes | n_paired=112, changes_columns=True |
| pooled mean delta AUC >= +0.005 | **no** | pooled ΔAUC=-0.0164 |
| pooled mean delta accuracy >= 0 | **no** | pooled Δacc=-0.0188 |
| ticker-mean-of-means delta AUC >= +0.005 | **no** | ticker-mean ΔAUC=-0.0164 |
| delta AUC mean > 0 in >= 4 tickers | **no** | 1/7 tickers > 0 |
| worst pooled-fold delta AUC >= -0.02 | **no** | worst ΔAUC=-0.3207 |

## Per-ticker paired deltas

Treat AUC < 0.55 on a ticker is flagged (◦) — the W3 sketch's secondary floor ('no ticker mean AUC < 0.55 after the change'); it is reported, not part of the adopt gate above.

### ratios — verdict: **no-lift**

| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | worst ΔAUC | base acc | Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean±std | Δcost mean |
|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | 0.6047 | 0.6053 | +0.0006±0.0787 | -0.1321 | 0.6181 | +0.0109±0.0316 | +0.0118±0.0398 | -1.0625±3.3560 | -0.0016 |
| AMZN | 16 | 0.6122 | 0.5956 | -0.0166±0.1113 | -0.2151 | 0.6220 | +0.0010±0.0639 | +0.0132±0.0544 | -0.6875±2.7741 | -0.0010 |
| GOOGL | 16 | 0.5449 | 0.5597 | +0.0148±0.0870 | -0.1576 | 0.6726 | -0.0238±0.0485 | -0.0007±0.0336 | +0.6250±5.1881 | +0.0009 |
| META ◦ | 16 | 0.5370 | 0.5490 | +0.0120±0.1138 | -0.2646 | 0.6042 | -0.0198±0.0748 | +0.0106±0.0433 | +0.2500±2.2061 | +0.0004 |
| MSFT | 16 | 0.5763 | 0.5762 | -0.0001±0.0780 | -0.1392 | 0.6766 | +0.0010±0.0249 | -0.0017±0.0191 | -0.3750±2.3629 | -0.0006 |
| NVDA | 16 | 0.5618 | 0.6008 | +0.0390±0.0636 | -0.0429 | 0.4990 | -0.0099±0.0877 | +0.0105±0.0527 | -2.8125±6.0357 | -0.0042 |
| TSLA | 16 | 0.5736 | 0.5602 | -0.0133±0.0825 | -0.1979 | 0.5615 | -0.0119±0.0612 | +0.0459±0.1109 | +0.3125±4.1748 | +0.0005 |
| **POOLED (folds)** | 112 | 0.5729 | 0.5781 | +0.0052±0.0888 | -0.2646 | 0.6077 | -0.0075±0.0594 | +0.0128±0.0576 | -0.5357±4.0088 | -0.0008 |

### ratios_drop_levels — verdict: **no-lift**

| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | worst ΔAUC | base acc | Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean±std | Δcost mean |
|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | 0.6047 | 0.5662 | -0.0385±0.0868 | -0.2118 | 0.6181 | -0.0089±0.0760 | -0.0120±0.0367 | -0.3125±5.3879 | -0.0005 |
| AMZN | 16 | 0.6122 | 0.6090 | -0.0032±0.1046 | -0.2075 | 0.6220 | +0.0010±0.0677 | +0.0175±0.0667 | +1.0625±5.1442 | +0.0016 |
| GOOGL ◦ | 16 | 0.5449 | 0.5360 | -0.0089±0.1213 | -0.2305 | 0.6726 | -0.0238±0.0738 | -0.0080±0.0370 | +3.1875±6.6153 | +0.0048 |
| META ◦ | 16 | 0.5370 | 0.5455 | +0.0084±0.0982 | -0.2208 | 0.6042 | -0.0427±0.0707 | -0.0345±0.0475 | +1.3750±4.0476 | +0.0021 |
| MSFT | 16 | 0.5763 | 0.5551 | -0.0212±0.1087 | -0.2128 | 0.6766 | -0.0238±0.0909 | +0.0101±0.0337 | +1.4375±6.3767 | +0.0022 |
| NVDA | 16 | 0.5618 | 0.5530 | -0.0088±0.1224 | -0.3207 | 0.4990 | -0.0109±0.1885 | +0.0120±0.0680 | -1.5625±6.8407 | -0.0023 |
| TSLA ◦ | 16 | 0.5736 | 0.5312 | -0.0424±0.0986 | -0.2563 | 0.5615 | -0.0228±0.0865 | +0.0246±0.0934 | +1.5625±5.0592 | +0.0023 |
| **POOLED (folds)** | 112 | 0.5729 | 0.5566 | -0.0164±0.1050 | -0.3207 | 0.6077 | -0.0188±0.0996 | +0.0014±0.0600 | +0.9643±5.7342 | +0.0014 |

## Fold-level paired deltas (appendix)

### ratios

| ticker | period | test_start | base AUC | treat AUC | ΔAUC | Δacc | Δnet | Δpos.changes |
|---|---|---|---|---|---|---|---|---|
| AAPL | 0 | 2010-08-04 | 0.4672 | 0.5423 | +0.0751 | +0.0476 | -0.0005 | -2.0000 |
| AAPL | 1 | 2011-08-11 | 0.7381 | 0.7381 | +0.0000 | +0.0476 | +0.0395 | +0.0000 |
| AAPL | 2 | 2012-08-20 | 0.5985 | 0.6238 | +0.0254 | +0.0000 | +0.0533 | +5.0000 |
| AAPL | 3 | 2013-08-30 | 0.5005 | 0.4758 | -0.0247 | +0.0159 | +0.0295 | -8.0000 |
| AAPL | 4 | 2014-09-10 | 0.3342 | 0.3772 | +0.0429 | -0.0159 | -0.0116 | -2.0000 |
| AAPL | 5 | 2015-09-18 | 0.5958 | 0.5750 | -0.0208 | -0.0476 | -0.0190 | +1.0000 |
| AAPL | 6 | 2016-09-27 | 0.4951 | 0.5243 | +0.0292 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 7 | 2017-10-05 | 0.7000 | 0.7645 | +0.0645 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 8 | 2018-10-15 | 0.6060 | 0.6193 | +0.0134 | +0.0952 | +0.1280 | -7.0000 |
| AAPL | 9 | 2019-10-24 | 0.6242 | 0.4954 | -0.1288 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 10 | 2020-11-02 | 0.5735 | 0.7647 | +0.1912 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 11 | 2021-11-10 | 0.7600 | 0.6279 | -0.1321 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 12 | 2022-11-18 | 0.4419 | 0.4506 | +0.0087 | +0.0159 | +0.0378 | +2.0000 |
| AAPL | 13 | 2023-11-30 | 0.7334 | 0.6538 | -0.0795 | +0.0000 | -0.0308 | +0.0000 |
| AAPL | 14 | 2024-12-10 | 0.7278 | 0.6979 | -0.0299 | +0.0159 | -0.0375 | -6.0000 |
| AAPL | 15 | 2025-12-22 | 0.7792 | 0.7538 | -0.0254 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 0 | 2010-08-05 | 0.5309 | 0.5172 | -0.0137 | +0.0000 | -0.0147 | -2.0000 |
| AMZN | 1 | 2011-08-12 | 0.6169 | 0.6881 | +0.0712 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 2 | 2012-08-21 | 0.6336 | 0.5134 | -0.1202 | +0.0000 | +0.0197 | +3.0000 |
| AMZN | 3 | 2013-09-03 | 0.6106 | 0.6253 | +0.0146 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 4 | 2014-09-11 | 0.5877 | 0.5432 | -0.0444 | -0.0476 | -0.0989 | -6.0000 |
| AMZN | 5 | 2015-09-21 | 0.6515 | 0.6061 | -0.0454 | +0.0317 | +0.0398 | +4.0000 |
| AMZN | 6 | 2016-09-28 | 0.6019 | 0.4245 | -0.1774 | -0.1905 | +0.0262 | -3.0000 |
| AMZN | 7 | 2017-10-06 | 0.8215 | 0.6064 | -0.2151 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 8 | 2018-10-16 | 0.5471 | 0.5867 | +0.0397 | +0.0476 | -0.0310 | +0.0000 |
| AMZN | 9 | 2019-10-25 | 0.6629 | 0.7181 | +0.0552 | +0.0317 | -0.0042 | +0.0000 |
| AMZN | 10 | 2020-11-03 | 0.6128 | 0.4983 | -0.1145 | +0.0000 | -0.0192 | -4.0000 |
| AMZN | 11 | 2021-11-11 | 0.7206 | 0.7851 | +0.0645 | +0.0159 | +0.0906 | -3.0000 |
| AMZN | 12 | 2022-11-21 | 0.5185 | 0.7183 | +0.1998 | +0.1270 | +0.1396 | +2.0000 |
| AMZN | 13 | 2023-12-01 | 0.5924 | 0.6661 | +0.0737 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 14 | 2024-12-11 | 0.6693 | 0.5432 | -0.1261 | +0.0317 | +0.0730 | +2.0000 |
| AMZN | 15 | 2025-12-23 | 0.4169 | 0.4900 | +0.0731 | -0.0317 | -0.0098 | -4.0000 |
| GOOGL | 0 | 2010-08-04 | 0.6459 | 0.5689 | -0.0770 | -0.0159 | -0.0647 | -8.0000 |
| GOOGL | 1 | 2011-08-11 | 0.6656 | 0.6554 | -0.0101 | -0.0159 | -0.0415 | +0.0000 |
| GOOGL | 2 | 2012-08-20 | 0.4315 | 0.3827 | -0.0488 | -0.0476 | -0.0124 | +1.0000 |
| GOOGL | 3 | 2013-08-30 | 0.5154 | 0.5951 | +0.0796 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 4 | 2014-09-10 | 0.5175 | 0.5031 | -0.0144 | -0.0317 | +0.0012 | +0.0000 |
| GOOGL | 5 | 2015-09-18 | 0.6130 | 0.6891 | +0.0761 | -0.0317 | -0.0197 | -2.0000 |
| GOOGL | 6 | 2016-09-27 | 0.6275 | 0.5907 | -0.0368 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 7 | 2017-10-05 | 0.6712 | 0.7653 | +0.0941 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 8 | 2018-10-15 | 0.5473 | 0.5288 | -0.0185 | -0.0159 | +0.0289 | +0.0000 |
| GOOGL | 9 | 2019-10-24 | 0.5878 | 0.6186 | +0.0308 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 10 | 2020-11-02 | 0.3773 | 0.5227 | +0.1453 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 11 | 2021-11-10 | 0.5798 | 0.4222 | -0.1576 | -0.1905 | -0.0092 | +17.0000 |
| GOOGL | 12 | 2022-11-18 | 0.3876 | 0.3606 | -0.0269 | +0.0317 | +0.0871 | -4.0000 |
| GOOGL | 13 | 2023-11-30 | 0.5291 | 0.5712 | +0.0421 | -0.0317 | +0.0074 | -2.0000 |
| GOOGL | 14 | 2024-12-10 | 0.5663 | 0.5372 | -0.0292 | -0.0317 | +0.0361 | +4.0000 |
| GOOGL | 15 | 2025-12-22 | 0.4555 | 0.6436 | +0.1880 | +0.0000 | -0.0245 | +4.0000 |
| META | 0 | 2015-12-21 | 0.6394 | 0.6325 | -0.0069 | -0.0159 | +0.0869 | +2.0000 |
| META | 1 | 2016-08-19 | 0.4340 | 0.5509 | +0.1170 | +0.0000 | +0.0000 | +0.0000 |
| META | 2 | 2017-04-20 | 0.5026 | 0.5878 | +0.0852 | +0.0000 | +0.0000 | +0.0000 |
| META | 3 | 2017-12-15 | 0.7953 | 0.7581 | -0.0372 | +0.0635 | +0.0663 | +4.0000 |
| META | 4 | 2018-08-16 | 0.5686 | 0.5229 | -0.0458 | -0.1587 | +0.0075 | -3.0000 |
| META | 5 | 2019-04-17 | 0.4283 | 0.5307 | +0.1024 | +0.0794 | +0.0195 | -4.0000 |
| META | 6 | 2019-12-13 | 0.2717 | 0.3900 | +0.1183 | -0.0476 | +0.1090 | +0.0000 |
| META | 7 | 2020-08-13 | 0.4673 | 0.4633 | -0.0041 | +0.0000 | -0.0392 | +0.0000 |
| META | 8 | 2021-04-14 | 0.5385 | 0.6310 | +0.0924 | +0.0000 | +0.0000 | +0.0000 |
| META | 9 | 2021-12-09 | 0.5970 | 0.6372 | +0.0402 | +0.0476 | -0.0128 | -2.0000 |
| META | 10 | 2022-08-10 | 0.5492 | 0.5292 | -0.0200 | -0.0159 | -0.0052 | +2.0000 |
| META | 11 | 2023-04-11 | 0.5652 | 0.5775 | +0.0123 | +0.0159 | +0.0074 | -2.0000 |
| META | 12 | 2023-12-07 | 0.4192 | 0.5797 | +0.1605 | +0.0159 | +0.0245 | +2.0000 |
| META | 13 | 2024-08-08 | 0.6630 | 0.4645 | -0.1984 | -0.0794 | -0.0168 | +0.0000 |
| META | 14 | 2025-04-09 | 0.6698 | 0.7099 | +0.0401 | -0.0159 | -0.0404 | +2.0000 |
| META | 15 | 2025-12-08 | 0.4833 | 0.2188 | -0.2646 | -0.2063 | -0.0367 | +3.0000 |
| MSFT | 0 | 2010-08-04 | 0.4593 | 0.5148 | +0.0556 | -0.0159 | +0.0399 | +4.0000 |
| MSFT | 1 | 2011-08-11 | 0.7965 | 0.6948 | -0.1017 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 2 | 2012-08-20 | 0.5576 | 0.6399 | +0.0823 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 3 | 2013-08-30 | 0.5288 | 0.5406 | +0.0118 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 4 | 2014-09-10 | 0.3039 | 0.3338 | +0.0299 | +0.0635 | +0.0248 | +0.0000 |
| MSFT | 5 | 2015-09-18 | 0.6000 | 0.7148 | +0.1148 | +0.0159 | +0.0037 | -2.0000 |
| MSFT | 6 | 2016-09-27 | 0.6656 | 0.7387 | +0.0731 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 7 | 2017-10-05 | 0.6217 | 0.5284 | -0.0933 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 8 | 2018-10-15 | 0.4886 | 0.5622 | +0.0736 | +0.0159 | -0.0033 | -3.0000 |
| MSFT | 9 | 2019-10-24 | 0.3651 | 0.3793 | +0.0142 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 10 | 2020-11-02 | 0.8577 | 0.7693 | -0.0884 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 11 | 2021-11-10 | 0.6085 | 0.4692 | -0.1392 | -0.0317 | +0.0061 | -5.0000 |
| MSFT | 12 | 2022-11-18 | 0.5554 | 0.6136 | +0.0582 | +0.0317 | -0.0308 | -4.0000 |
| MSFT | 13 | 2023-11-30 | 0.6253 | 0.5969 | -0.0284 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 14 | 2024-12-10 | 0.5977 | 0.5226 | -0.0751 | -0.0159 | -0.0332 | +0.0000 |
| MSFT | 15 | 2025-12-22 | 0.5896 | 0.6009 | +0.0113 | -0.0476 | -0.0351 | +4.0000 |
| NVDA | 0 | 2010-08-04 | 0.7698 | 0.7703 | +0.0005 | -0.1270 | -0.1013 | -12.0000 |
| NVDA | 1 | 2011-08-11 | 0.3337 | 0.3189 | -0.0148 | +0.2063 | +0.0848 | -6.0000 |
| NVDA | 2 | 2012-08-20 | 0.5169 | 0.6192 | +0.1023 | +0.1111 | -0.0307 | +8.0000 |
| NVDA | 3 | 2013-08-30 | 0.4719 | 0.6017 | +0.1298 | +0.0159 | -0.0516 | +4.0000 |
| NVDA | 4 | 2014-09-10 | 0.6000 | 0.6168 | +0.0168 | +0.0159 | +0.0622 | -2.0000 |
| NVDA | 5 | 2015-09-18 | 0.5930 | 0.5915 | -0.0016 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 6 | 2016-09-27 | 0.6682 | 0.6253 | -0.0429 | +0.0000 | +0.0004 | +0.0000 |
| NVDA | 7 | 2017-10-05 | 0.5136 | 0.5192 | +0.0056 | -0.0476 | +0.0620 | -2.0000 |
| NVDA | 8 | 2018-10-15 | 0.4274 | 0.6330 | +0.2057 | -0.1429 | +0.0617 | -17.0000 |
| NVDA | 9 | 2019-10-24 | 0.7586 | 0.8145 | +0.0559 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 10 | 2020-11-02 | 0.5813 | 0.6489 | +0.0676 | -0.0317 | -0.0595 | -4.0000 |
| NVDA | 11 | 2021-11-10 | 0.7010 | 0.7488 | +0.0478 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 12 | 2022-11-18 | 0.5059 | 0.5134 | +0.0075 | +0.0159 | +0.0250 | -6.0000 |
| NVDA | 13 | 2023-11-30 | 0.3932 | 0.3836 | -0.0096 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 14 | 2024-12-10 | 0.4979 | 0.4985 | +0.0005 | -0.1429 | +0.0580 | -8.0000 |
| NVDA | 15 | 2025-12-22 | 0.6560 | 0.7092 | +0.0531 | -0.0317 | +0.0574 | +0.0000 |
| TSLA | 0 | 2014-01-30 | 0.7212 | 0.6373 | -0.0839 | +0.0000 | +0.0000 | +0.0000 |
| TSLA | 1 | 2014-11-12 | 0.7926 | 0.7469 | -0.0457 | -0.1905 | -0.0865 | -6.0000 |
| TSLA | 2 | 2015-08-28 | 0.3864 | 0.4074 | +0.0211 | +0.0159 | +0.1461 | +0.0000 |
| TSLA | 3 | 2016-06-14 | 0.3075 | 0.3824 | +0.0748 | -0.0159 | -0.0032 | -5.0000 |
| TSLA | 4 | 2017-03-29 | 0.5394 | 0.5929 | +0.0535 | +0.0000 | +0.0000 | +0.0000 |
| TSLA | 5 | 2018-01-11 | 0.5326 | 0.5674 | +0.0348 | +0.0794 | -0.0196 | -2.0000 |
| TSLA | 6 | 2018-10-25 | 0.7663 | 0.7862 | +0.0199 | -0.0476 | -0.0549 | +0.0000 |
| TSLA | 7 | 2019-08-13 | 0.3138 | 0.3940 | +0.0802 | +0.0317 | +0.0068 | +2.0000 |
| TSLA | 8 | 2020-05-28 | 0.4461 | 0.4841 | +0.0380 | -0.0317 | +0.1241 | +0.0000 |
| TSLA | 9 | 2021-03-12 | 0.6678 | 0.6559 | -0.0119 | -0.0635 | +0.2449 | +8.0000 |
| TSLA | 10 | 2021-12-23 | 0.6440 | 0.7046 | +0.0607 | +0.0635 | +0.0672 | +4.0000 |
| TSLA | 11 | 2022-10-10 | 0.5416 | 0.3817 | -0.1598 | +0.0159 | -0.0082 | -6.0000 |
| TSLA | 12 | 2023-07-27 | 0.6198 | 0.6390 | +0.0192 | -0.0159 | -0.0572 | +7.0000 |
| TSLA | 13 | 2024-05-10 | 0.7295 | 0.5316 | -0.1979 | -0.0476 | +0.3176 | +4.0000 |
| TSLA | 14 | 2025-02-27 | 0.6183 | 0.5895 | -0.0288 | +0.0159 | +0.0155 | +2.0000 |
| TSLA | 15 | 2025-12-11 | 0.5500 | 0.4623 | -0.0877 | +0.0000 | +0.0412 | -3.0000 |

### ratios_drop_levels

| ticker | period | test_start | base AUC | treat AUC | ΔAUC | Δacc | Δnet | Δpos.changes |
|---|---|---|---|---|---|---|---|---|
| AAPL | 0 | 2010-08-04 | 0.4672 | 0.4219 | -0.0454 | -0.0794 | -0.0778 | +4.0000 |
| AAPL | 1 | 2011-08-11 | 0.7381 | 0.8305 | +0.0924 | +0.0476 | +0.0162 | +0.0000 |
| AAPL | 2 | 2012-08-20 | 0.5985 | 0.6262 | +0.0277 | -0.0952 | -0.0818 | -8.0000 |
| AAPL | 3 | 2013-08-30 | 0.5005 | 0.5379 | +0.0374 | +0.0159 | -0.0135 | -1.0000 |
| AAPL | 4 | 2014-09-10 | 0.3342 | 0.4288 | +0.0946 | -0.0159 | -0.0116 | -2.0000 |
| AAPL | 5 | 2015-09-18 | 0.5958 | 0.5493 | -0.0465 | -0.0159 | -0.0209 | -2.0000 |
| AAPL | 6 | 2016-09-27 | 0.4951 | 0.2833 | -0.2118 | +0.0159 | +0.0029 | +2.0000 |
| AAPL | 7 | 2017-10-05 | 0.7000 | 0.6785 | -0.0215 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 8 | 2018-10-15 | 0.6060 | 0.4733 | -0.1327 | -0.0635 | +0.0032 | -9.0000 |
| AAPL | 9 | 2019-10-24 | 0.6242 | 0.4985 | -0.1258 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 10 | 2020-11-02 | 0.5735 | 0.6440 | +0.0705 | +0.0794 | +0.0650 | +9.0000 |
| AAPL | 11 | 2021-11-10 | 0.7600 | 0.6847 | -0.0753 | +0.0635 | +0.0091 | +4.0000 |
| AAPL | 12 | 2022-11-18 | 0.4419 | 0.4163 | -0.0256 | +0.0000 | +0.0015 | -2.0000 |
| AAPL | 13 | 2023-11-30 | 0.7334 | 0.6364 | -0.0970 | -0.2063 | -0.0628 | +9.0000 |
| AAPL | 14 | 2024-12-10 | 0.7278 | 0.6271 | -0.1007 | +0.1111 | -0.0208 | -9.0000 |
| AAPL | 15 | 2025-12-22 | 0.7792 | 0.7223 | -0.0569 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 0 | 2010-08-05 | 0.5309 | 0.5056 | -0.0254 | +0.0159 | -0.0017 | +2.0000 |
| AMZN | 1 | 2011-08-12 | 0.6169 | 0.6466 | +0.0296 | +0.1429 | +0.2205 | +6.0000 |
| AMZN | 2 | 2012-08-21 | 0.6336 | 0.6701 | +0.0364 | +0.0159 | -0.0015 | +1.0000 |
| AMZN | 3 | 2013-09-03 | 0.6106 | 0.6737 | +0.0631 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 4 | 2014-09-11 | 0.5877 | 0.4790 | -0.1086 | -0.1270 | -0.0193 | -3.0000 |
| AMZN | 5 | 2015-09-21 | 0.6515 | 0.6163 | -0.0352 | +0.0476 | +0.0881 | +6.0000 |
| AMZN | 6 | 2016-09-28 | 0.6019 | 0.6094 | +0.0075 | +0.0794 | -0.0586 | -10.0000 |
| AMZN | 7 | 2017-10-06 | 0.8215 | 0.6192 | -0.2023 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 8 | 2018-10-16 | 0.5471 | 0.5737 | +0.0266 | -0.0952 | -0.0449 | -7.0000 |
| AMZN | 9 | 2019-10-25 | 0.6629 | 0.6070 | -0.0559 | -0.0317 | -0.0319 | +2.0000 |
| AMZN | 10 | 2020-11-03 | 0.6128 | 0.4053 | -0.2075 | -0.0159 | -0.0220 | +2.0000 |
| AMZN | 11 | 2021-11-11 | 0.7206 | 0.7614 | +0.0408 | -0.0476 | +0.0249 | +8.0000 |
| AMZN | 12 | 2022-11-21 | 0.5185 | 0.7273 | +0.2087 | +0.0952 | +0.0722 | -2.0000 |
| AMZN | 13 | 2023-12-01 | 0.5924 | 0.6239 | +0.0315 | -0.0317 | -0.0044 | +6.0000 |
| AMZN | 14 | 2024-12-11 | 0.6693 | 0.7545 | +0.0852 | -0.0159 | +0.0159 | -2.0000 |
| AMZN | 15 | 2025-12-23 | 0.4169 | 0.4714 | +0.0545 | -0.0159 | +0.0430 | +8.0000 |
| GOOGL | 0 | 2010-08-04 | 0.6459 | 0.5668 | -0.0791 | -0.0159 | +0.0268 | -6.0000 |
| GOOGL | 1 | 2011-08-11 | 0.6656 | 0.6245 | -0.0411 | -0.0476 | +0.0199 | +8.0000 |
| GOOGL | 2 | 2012-08-20 | 0.4315 | 0.4103 | -0.0211 | +0.0317 | -0.0649 | +1.0000 |
| GOOGL | 3 | 2013-08-30 | 0.5154 | 0.5889 | +0.0735 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 4 | 2014-09-10 | 0.5175 | 0.2870 | -0.2305 | -0.1270 | -0.0018 | +4.0000 |
| GOOGL | 5 | 2015-09-18 | 0.6130 | 0.5777 | -0.0353 | -0.0159 | +0.0026 | +0.0000 |
| GOOGL | 6 | 2016-09-27 | 0.6275 | 0.6381 | +0.0106 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 7 | 2017-10-05 | 0.6712 | 0.5924 | -0.0788 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 8 | 2018-10-15 | 0.5473 | 0.7244 | +0.1771 | +0.1111 | +0.0142 | +1.0000 |
| GOOGL | 9 | 2019-10-24 | 0.5878 | 0.5913 | +0.0035 | -0.0317 | +0.0325 | +8.0000 |
| GOOGL | 10 | 2020-11-02 | 0.3773 | 0.5401 | +0.1628 | +0.0317 | -0.0067 | +2.0000 |
| GOOGL | 11 | 2021-11-10 | 0.5798 | 0.4009 | -0.1789 | -0.1746 | -0.1114 | +10.0000 |
| GOOGL | 12 | 2022-11-18 | 0.3876 | 0.2967 | -0.0909 | +0.0794 | +0.0167 | -6.0000 |
| GOOGL | 13 | 2023-11-30 | 0.5291 | 0.4459 | -0.0832 | -0.0317 | +0.0074 | -2.0000 |
| GOOGL | 14 | 2024-12-10 | 0.5663 | 0.6436 | +0.0773 | -0.1111 | -0.0410 | +13.0000 |
| GOOGL | 15 | 2025-12-22 | 0.4555 | 0.6465 | +0.1910 | -0.0794 | -0.0221 | +18.0000 |
| META | 0 | 2015-12-21 | 0.6394 | 0.5331 | -0.1063 | -0.1111 | -0.1013 | +10.0000 |
| META | 1 | 2016-08-19 | 0.4340 | 0.5255 | +0.0915 | +0.0000 | -0.0297 | +3.0000 |
| META | 2 | 2017-04-20 | 0.5026 | 0.5930 | +0.0904 | +0.0000 | +0.0000 | +0.0000 |
| META | 3 | 2017-12-15 | 0.7953 | 0.7128 | -0.0826 | -0.0317 | -0.0149 | +4.0000 |
| META | 4 | 2018-08-16 | 0.5686 | 0.6258 | +0.0572 | +0.0000 | +0.0367 | +1.0000 |
| META | 5 | 2019-04-17 | 0.4283 | 0.5541 | +0.1258 | +0.0159 | -0.0655 | -2.0000 |
| META | 6 | 2019-12-13 | 0.2717 | 0.3766 | +0.1049 | -0.1587 | -0.0157 | +4.0000 |
| META | 7 | 2020-08-13 | 0.4673 | 0.4372 | -0.0301 | +0.0000 | -0.0586 | -2.0000 |
| META | 8 | 2021-04-14 | 0.5385 | 0.5663 | +0.0278 | +0.0000 | +0.0000 | +0.0000 |
| META | 9 | 2021-12-09 | 0.5970 | 0.6189 | +0.0219 | -0.0635 | -0.0975 | +4.0000 |
| META | 10 | 2022-08-10 | 0.5492 | 0.5762 | +0.0269 | -0.0476 | -0.0620 | -8.0000 |
| META | 11 | 2023-04-11 | 0.5652 | 0.4653 | -0.0999 | +0.0000 | +0.0083 | -2.0000 |
| META | 12 | 2023-12-07 | 0.4192 | 0.5386 | +0.1193 | +0.0000 | +0.0230 | +3.0000 |
| META | 13 | 2024-08-08 | 0.6630 | 0.7184 | +0.0554 | +0.0000 | +0.0013 | +4.0000 |
| META | 14 | 2025-04-09 | 0.6698 | 0.6235 | -0.0463 | -0.0476 | -0.1256 | -1.0000 |
| META | 15 | 2025-12-08 | 0.4833 | 0.2625 | -0.2208 | -0.2381 | -0.0502 | +4.0000 |
| MSFT | 0 | 2010-08-04 | 0.4593 | 0.4191 | -0.0401 | +0.0000 | -0.0048 | +4.0000 |
| MSFT | 1 | 2011-08-11 | 0.7965 | 0.5837 | -0.2128 | -0.1111 | +0.0555 | +7.0000 |
| MSFT | 2 | 2012-08-20 | 0.5576 | 0.6409 | +0.0833 | -0.0159 | -0.0012 | +2.0000 |
| MSFT | 3 | 2013-08-30 | 0.5288 | 0.4701 | -0.0588 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 4 | 2014-09-10 | 0.3039 | 0.3584 | +0.0545 | +0.1270 | -0.0046 | -8.0000 |
| MSFT | 5 | 2015-09-18 | 0.6000 | 0.8123 | +0.2123 | +0.0000 | +0.0032 | -4.0000 |
| MSFT | 6 | 2016-09-27 | 0.6656 | 0.5366 | -0.1290 | +0.0159 | +0.0167 | +2.0000 |
| MSFT | 7 | 2017-10-05 | 0.6217 | 0.4789 | -0.1429 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 8 | 2018-10-15 | 0.4886 | 0.5024 | +0.0138 | +0.0476 | -0.0004 | -4.0000 |
| MSFT | 9 | 2019-10-24 | 0.3651 | 0.4507 | +0.0856 | -0.1111 | +0.0284 | +12.0000 |
| MSFT | 10 | 2020-11-02 | 0.8577 | 0.7653 | -0.0924 | +0.0952 | +0.0950 | +7.0000 |
| MSFT | 11 | 2021-11-10 | 0.6085 | 0.4762 | -0.1323 | -0.1905 | -0.0384 | -7.0000 |
| MSFT | 12 | 2022-11-18 | 0.5554 | 0.5050 | -0.0504 | +0.0317 | +0.0183 | -8.0000 |
| MSFT | 13 | 2023-11-30 | 0.6253 | 0.6549 | +0.0296 | +0.0159 | -0.0050 | +2.0000 |
| MSFT | 14 | 2024-12-10 | 0.5977 | 0.6646 | +0.0669 | -0.1111 | +0.0419 | +10.0000 |
| MSFT | 15 | 2025-12-22 | 0.5896 | 0.5632 | -0.0264 | -0.1746 | -0.0426 | +8.0000 |
| NVDA | 0 | 2010-08-04 | 0.7698 | 0.6523 | -0.1175 | -0.1746 | -0.1322 | -10.0000 |
| NVDA | 1 | 2011-08-11 | 0.3337 | 0.3556 | +0.0219 | +0.0794 | -0.0323 | -3.0000 |
| NVDA | 2 | 2012-08-20 | 0.5169 | 0.7115 | +0.1946 | +0.5238 | +0.1548 | +1.0000 |
| NVDA | 3 | 2013-08-30 | 0.4719 | 0.6053 | +0.1334 | +0.0000 | +0.0122 | +6.0000 |
| NVDA | 4 | 2014-09-10 | 0.6000 | 0.2793 | -0.3207 | -0.0794 | -0.0352 | +6.0000 |
| NVDA | 5 | 2015-09-18 | 0.5930 | 0.6065 | +0.0135 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 6 | 2016-09-27 | 0.6682 | 0.7217 | +0.0535 | -0.0159 | -0.0171 | -2.0000 |
| NVDA | 7 | 2017-10-05 | 0.5136 | 0.5636 | +0.0500 | -0.0794 | -0.0042 | -1.0000 |
| NVDA | 8 | 2018-10-15 | 0.4274 | 0.3355 | -0.0919 | -0.1429 | +0.0955 | -17.0000 |
| NVDA | 9 | 2019-10-24 | 0.7586 | 0.6663 | -0.0922 | +0.0159 | +0.0012 | +2.0000 |
| NVDA | 10 | 2020-11-02 | 0.5813 | 0.6268 | +0.0455 | -0.3175 | -0.0187 | -6.0000 |
| NVDA | 11 | 2021-11-10 | 0.7010 | 0.6094 | -0.0915 | +0.2540 | +0.0879 | +11.0000 |
| NVDA | 12 | 2022-11-18 | 0.5059 | 0.4092 | -0.0967 | -0.0159 | -0.0445 | -6.0000 |
| NVDA | 13 | 2023-11-30 | 0.3932 | 0.4591 | +0.0659 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 14 | 2024-12-10 | 0.4979 | 0.5072 | +0.0093 | -0.1111 | +0.0766 | -8.0000 |
| NVDA | 15 | 2025-12-22 | 0.6560 | 0.7377 | +0.0817 | -0.1111 | +0.0483 | +2.0000 |
| TSLA | 0 | 2014-01-30 | 0.7212 | 0.5363 | -0.1848 | -0.1111 | +0.2585 | +7.0000 |
| TSLA | 1 | 2014-11-12 | 0.7926 | 0.6722 | -0.1204 | -0.1746 | -0.0493 | -4.0000 |
| TSLA | 2 | 2015-08-28 | 0.3864 | 0.3365 | -0.0499 | -0.0317 | +0.0304 | +0.0000 |
| TSLA | 3 | 2016-06-14 | 0.3075 | 0.3996 | +0.0921 | +0.0635 | +0.1174 | +2.0000 |
| TSLA | 4 | 2017-03-29 | 0.5394 | 0.5434 | +0.0040 | +0.0000 | +0.0000 | +0.0000 |
| TSLA | 5 | 2018-01-11 | 0.5326 | 0.5576 | +0.0250 | +0.1111 | -0.0492 | -6.0000 |
| TSLA | 6 | 2018-10-25 | 0.7663 | 0.7173 | -0.0490 | -0.0159 | -0.0512 | +0.0000 |
| TSLA | 7 | 2019-08-13 | 0.3138 | 0.4403 | +0.1265 | +0.0159 | -0.0633 | +12.0000 |
| TSLA | 8 | 2020-05-28 | 0.4461 | 0.4824 | +0.0363 | -0.0794 | +0.0585 | +4.0000 |
| TSLA | 9 | 2021-03-12 | 0.6678 | 0.5567 | -0.1111 | -0.1270 | +0.1026 | +6.0000 |
| TSLA | 10 | 2021-12-23 | 0.6440 | 0.6695 | +0.0255 | +0.0952 | +0.1453 | +4.0000 |
| TSLA | 11 | 2022-10-10 | 0.5416 | 0.4610 | -0.0806 | +0.0159 | -0.0064 | -8.0000 |
| TSLA | 12 | 2023-07-27 | 0.6198 | 0.5517 | -0.0680 | +0.0317 | -0.0160 | +1.0000 |
| TSLA | 13 | 2024-05-10 | 0.7295 | 0.4732 | -0.2563 | -0.1587 | -0.1036 | +6.0000 |
| TSLA | 14 | 2025-02-27 | 0.6183 | 0.6209 | +0.0026 | +0.0317 | +0.0347 | +2.0000 |
| TSLA | 15 | 2025-12-11 | 0.5500 | 0.4802 | -0.0698 | -0.0317 | -0.0156 | -1.0000 |

## Execution notes

- AAPL: raw=4638 common-valid=4439 contract=36 cols; arms=baseline=36, ratios=41, ratios_drop_levels=35 (added 5, removed 6 in ratios_drop_levels) step=258 folds=16.
- AMZN: raw=4638 common-valid=4438 contract=36 cols; arms=baseline=36, ratios=41, ratios_drop_levels=35 (added 5, removed 6 in ratios_drop_levels) step=258 folds=16.
- GOOGL: raw=4638 common-valid=4439 contract=36 cols; arms=baseline=36, ratios=41, ratios_drop_levels=35 (added 5, removed 6 in ratios_drop_levels) step=258 folds=16.
- META: raw=3283 common-valid=3084 contract=36 cols; arms=baseline=36, ratios=41, ratios_drop_levels=35 (added 5, removed 6 in ratios_drop_levels) step=167 folds=16.
- MSFT: raw=4638 common-valid=4439 contract=36 cols; arms=baseline=36, ratios=41, ratios_drop_levels=35 (added 5, removed 6 in ratios_drop_levels) step=258 folds=16.
- NVDA: raw=4638 common-valid=4439 contract=36 cols; arms=baseline=36, ratios=41, ratios_drop_levels=35 (added 5, removed 6 in ratios_drop_levels) step=258 folds=16.
- TSLA: raw=3760 common-valid=3561 contract=36 cols; arms=baseline=36, ratios=41, ratios_drop_levels=35 (added 5, removed 6 in ratios_drop_levels) step=199 folds=16.
- Contract uniform across 7 tickers (36 cols): return, volatility, volatility_21, rsi, momentum_10, momentum_21, momentum_63, ma_50, ma_200, hl_range, oc_range, log_volume, vwap_ratio, lag_1, lag_5, lag_20, day_of_week, month, week_of_year, quarter, bb_upper, bb_lower, bb_position, bb_width, atr_14, atr_ratio, obv, obv_change, volume_ratio, rsi_change, rsi_ma, vol_5, vol_63, vol_ratio, rolling_max, drawdown.

## How to reproduce

```bash
uv run python docs/research/ratios_ab.py
```
