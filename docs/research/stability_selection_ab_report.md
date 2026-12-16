# Stability-path feature selection A/B - walk-forward experiment (idea #4, no production wiring)

> **Experiment only.** Three RF fits per fold (baseline all-features, stable-set, unstable-dropped) are compared on identical canonical walk-forward folds (train=500, test=63, step=63, embargo=5, 15 bps/side). Nothing here changes production code; an `adopt-candidate` verdict only means the pre-registered gate below was passed.

## Pre-registration (fixed before looking at results)

- Per-fold selector: top-K = half the contract features by `impurity` importance (free from the fold RF).
- Causal selection: fold k uses ONLY rankings of folds < k; folds with < 3 past folds fall back to all features; an empty stable set also falls back to all features.
- Stable-set arm: keep features selected in >= 60% of past folds. Unstable-dropped arm: drop features selected in < 20% of past folds.
- **adopt-candidate** (I18-style): pooled mean dAUC >= +0.005 AND pooled mean dacc >= 0 AND ticker-mean-of-means dAUC >= +0.005 AND dAUC > 0 in >= 4 tickers AND worst pooled-fold dAUC >= -0.02; `not-testable` = < 3 paired AUC folds.
- Secondary re-read (idea #4's own bar, not the verdict): mean dAUC >= +0.003, worst fold >= -0.02, feature count -30% or more, net/fold >= baseline.

## Headline verdicts (treatment vs baseline, same folds)

| arm | verdict | active folds | AUC pairs | base AUC | treat AUC | dAUC mean±std | worst dAUC | dacc | dnet/fold | tickers dAUC>0 | mean features | reduction |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `stable_set` (features selected in >= 60% of past folds) | **no-lift** | 119 | 119 | 0.5780 | 0.5781 | +0.0002±0.0853 | -0.2602 | -0.0111 | -0.0021 | 4/7 | 17.2 | 52.3% |
| `unstable_dropped` (drop features selected in < 20% of past folds) | **no-lift** | 119 | 119 | 0.5780 | 0.5802 | +0.0022±0.0738 | -0.1750 | -0.0085 | -0.0015 | 4/7 | 23.5 | 34.8% |

- **`stable_set`**: no-lift - failed: pooled mean delta AUC >= +0.005 [pooled dAUC=+0.0002]; pooled mean delta accuracy >= 0 [pooled dacc=-0.0111]; ticker-mean-of-means delta AUC >= +0.005 [ticker-mean dAUC=+0.0002]; worst pooled-fold delta AUC >= -0.02 [worst dAUC=-0.2602].
- **`unstable_dropped`**: no-lift - failed: pooled mean delta AUC >= +0.005 [pooled dAUC=+0.0022]; pooled mean delta accuracy >= 0 [pooled dacc=-0.0085]; ticker-mean-of-means delta AUC >= +0.005 [ticker-mean dAUC=+0.0022]; worst pooled-fold delta AUC >= -0.02 [worst dAUC=-0.1750].

Secondary re-read against idea #4's own expected bar:

- `stable_set`: 1/4 idea-bar checks pass - mean dAUC >= +0.003 [fail: dAUC=+0.0002]; worst-fold dAUC >= -0.02 [fail: worst=-0.2602]; feature count reduction >= 30% [pass: reduction=52.3%]; net/fold >= baseline [fail: dnet=-0.0021].
- `unstable_dropped`: 1/4 idea-bar checks pass - mean dAUC >= +0.003 [fail: dAUC=+0.0022]; worst-fold dAUC >= -0.02 [fail: worst=-0.1750]; feature count reduction >= 30% [pass: reduction=34.8%]; net/fold >= baseline [fail: dnet=-0.0015].

## Methodology

- Rows per ticker after warmup drop: `AAPL` 4439 (20 folds run), `AMZN` 4438 (20 folds run), `GOOGL` 4439 (20 folds run), `META` 3084 (20 folds run), `MSFT` 4439 (20 folds run), `NVDA` 4439 (20 folds run), `TSLA` 3561 (20 folds run); 36 features in the contract.
- Data: `data/interim/features_<TICKER>_ml_ready.csv` (read-only). Train=500, test=63, step=63, embargo=5 (= target horizon 5; `enforce_embargo` imported from the canonical script), cost=15 bps/side, folds/ticker=20.
- Fold geometry mirrors `walk_forward_framework.walk_forward_validate` exactly (train `[start, start+train)`, test `[start+train+embargo, +test)`, `start += step`); the baseline arm reproduces the canonical model. Prepared rows: timestamp sorted/indexed, NaN in the 36-column contract / `target` / `close` dropped (same as `_prepare_frame`).
- RF per fold/arm: `RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1, class_weight='balanced')`; the only difference between arms is the feature subset. Same folds and rows for every arm.
- Metrics per fold: AUC, accuracy, canonical strategy net return (`strategy_return_net` imported from the canonical script; long if previous prediction=1 else cash, 15 bps per position change), cost, position changes. Deltas are paired (treatment - baseline) on the same fold and computed only on folds where the arm is active (selection applied, i.e. not a fallback). AUC is dropped pairwise on single-class test folds.
- **Causality**: the selection frequency used at fold k is computed from the rankings of folds 0..k-1 only; fold k's own ranking is appended after its arms are evaluated. No feature set ever sees its own fold's importance, let alone its test labels.
- Importance choice: impurity importance is the default because it is free from the already-fitted fold RF and keeps the run at 7 tickers x folds x 36 features tractable; it is computed on train data only. Permutation ROC-AUC importance on the test fold (`--importance permutation --n-repeats 1`) is available and arguably more honest about generalization, at the price of being noisier per fold and one extra scoring pass per feature.

## Feature stability per ticker (full-run view)

Selection frequency = fraction of the ticker's folds where the feature ranked in the top-K of the fold RF. **Stable** = >= 60%, **unstable** = < 20% (these are the thresholds the causal arms use on past folds).

| ticker | folds | top-K | stable (>=60%) | unstable (<20%) | in between | stable list | unstable list |
|---|---|---|---|---|---|---|---|
| AAPL | 20 | 18 | 18 | 13 | 5 | `volatility`, `volatility_21`, `rsi`, `momentum_10`, `momentum_21`, `momentum_63`, `ma_50`, `ma_200`, `week_of_year`, `bb_upper`, `bb_lower`, `bb_width`, `atr_14`, `atr_ratio`, `obv`, `rsi_ma`, `vol_5`, `vol_63` | `return`, `hl_range`, `oc_range`, `vwap_ratio`, `lag_1`, `lag_5`, `lag_20`, `day_of_week`, `month`, `quarter`, `volume_ratio`, `rsi_change`, `rolling_max` |
| AMZN | 20 | 18 | 18 | 13 | 5 | `volatility`, `volatility_21`, `rsi`, `momentum_10`, `momentum_21`, `momentum_63`, `ma_50`, `ma_200`, `week_of_year`, `bb_upper`, `bb_lower`, `bb_width`, `atr_14`, `atr_ratio`, `obv`, `rsi_change`, `rsi_ma`, `vol_63` | `return`, `hl_range`, `oc_range`, `log_volume`, `vwap_ratio`, `lag_1`, `lag_5`, `lag_20`, `day_of_week`, `month`, `quarter`, `volume_ratio`, `rolling_max` |
| GOOGL | 20 | 18 | 17 | 11 | 8 | `volatility`, `volatility_21`, `rsi`, `momentum_10`, `momentum_21`, `momentum_63`, `ma_50`, `ma_200`, `bb_upper`, `bb_lower`, `bb_width`, `atr_ratio`, `obv`, `rsi_change`, `rsi_ma`, `vol_63`, `drawdown` | `return`, `oc_range`, `log_volume`, `vwap_ratio`, `lag_1`, `lag_5`, `lag_20`, `day_of_week`, `month`, `quarter`, `volume_ratio` |
| META | 20 | 18 | 20 | 13 | 3 | `volatility`, `volatility_21`, `rsi`, `momentum_10`, `momentum_63`, `ma_50`, `ma_200`, `week_of_year`, `bb_upper`, `bb_lower`, `bb_position`, `bb_width`, `atr_14`, `atr_ratio`, `obv`, `obv_change`, `rsi_change`, `rsi_ma`, `vol_63`, `drawdown` | `return`, `hl_range`, `oc_range`, `log_volume`, `vwap_ratio`, `lag_1`, `lag_5`, `lag_20`, `day_of_week`, `month`, `quarter`, `volume_ratio`, `rolling_max` |
| MSFT | 20 | 18 | 17 | 9 | 10 | `volatility`, `volatility_21`, `momentum_21`, `momentum_63`, `ma_50`, `ma_200`, `bb_upper`, `bb_lower`, `bb_width`, `atr_14`, `atr_ratio`, `obv`, `rsi_change`, `rsi_ma`, `vol_63`, `vol_ratio`, `drawdown` | `return`, `oc_range`, `log_volume`, `lag_20`, `day_of_week`, `month`, `quarter`, `volume_ratio`, `rolling_max` |
| NVDA | 20 | 18 | 18 | 11 | 7 | `volatility`, `volatility_21`, `momentum_10`, `momentum_21`, `momentum_63`, `ma_50`, `ma_200`, `week_of_year`, `bb_upper`, `bb_lower`, `bb_width`, `atr_14`, `atr_ratio`, `obv`, `obv_change`, `rsi_ma`, `vol_63`, `drawdown` | `return`, `hl_range`, `oc_range`, `log_volume`, `vwap_ratio`, `lag_1`, `lag_5`, `lag_20`, `day_of_week`, `month`, `quarter` |
| TSLA | 20 | 18 | 17 | 12 | 7 | `volatility`, `volatility_21`, `momentum_10`, `momentum_21`, `momentum_63`, `ma_50`, `ma_200`, `week_of_year`, `bb_upper`, `bb_lower`, `bb_width`, `atr_14`, `atr_ratio`, `obv`, `rsi_ma`, `vol_63`, `drawdown` | `return`, `hl_range`, `oc_range`, `log_volume`, `vwap_ratio`, `lag_1`, `lag_5`, `lag_20`, `day_of_week`, `month`, `quarter`, `volume_ratio` |

Fallbacks per ticker (causal arms): `AAPL` stable 3/20 folds (empty stable set 0), unstable-dropped 3/20; `AMZN` stable 3/20 folds (empty stable set 0), unstable-dropped 3/20; `GOOGL` stable 3/20 folds (empty stable set 0), unstable-dropped 3/20; `META` stable 3/20 folds (empty stable set 0), unstable-dropped 3/20; `MSFT` stable 3/20 folds (empty stable set 0), unstable-dropped 3/20; `NVDA` stable 3/20 folds (empty stable set 0), unstable-dropped 3/20; `TSLA` stable 3/20 folds (empty stable set 0), unstable-dropped 3/20.

## Cross-ticker stability ranking

### Most stable features (mean selection frequency across tickers)

| rank | feature | mean freq | min ticker | max ticker | in feature_value_audit noise list |
|---|---|---|---|---|---|
| 1 | `ma_200` | 0.964 | 0.850 | 1.000 | no |
| 2 | `obv` | 0.964 | 0.850 | 1.000 | no |
| 3 | `ma_50` | 0.943 | 0.800 | 1.000 | no |
| 4 | `vol_63` | 0.936 | 0.700 | 1.000 | no |
| 5 | `momentum_63` | 0.929 | 0.800 | 1.000 | yes |
| 6 | `bb_lower` | 0.914 | 0.850 | 1.000 | no |
| 7 | `bb_width` | 0.893 | 0.700 | 1.000 | no |
| 8 | `bb_upper` | 0.886 | 0.700 | 1.000 | no |
| 9 | `volatility` | 0.879 | 0.800 | 1.000 | yes |
| 10 | `rsi_ma` | 0.843 | 0.700 | 1.000 | no |
| 11 | `atr_ratio` | 0.836 | 0.650 | 1.000 | no |
| 12 | `volatility_21` | 0.800 | 0.650 | 0.900 | yes |
| 13 | `momentum_21` | 0.786 | 0.550 | 1.000 | no |
| 14 | `atr_14` | 0.721 | 0.550 | 0.950 | no |
| 15 | `momentum_10` | 0.721 | 0.450 | 0.950 | no |

### Least stable features

| rank | feature | mean freq | min ticker | max ticker | in feature_value_audit noise list |
|---|---|---|---|---|---|
| 36 | `quarter` | 0.000 | 0.000 | 0.000 | yes |
| 35 | `day_of_week` | 0.000 | 0.000 | 0.000 | yes |
| 34 | `oc_range` | 0.014 | 0.000 | 0.100 | no |
| 33 | `month` | 0.021 | 0.000 | 0.050 | no |
| 32 | `return` | 0.029 | 0.000 | 0.150 | no |
| 31 | `vwap_ratio` | 0.043 | 0.000 | 0.250 | no |
| 30 | `lag_20` | 0.050 | 0.000 | 0.100 | yes |
| 29 | `lag_5` | 0.057 | 0.000 | 0.200 | no |
| 28 | `lag_1` | 0.071 | 0.000 | 0.350 | yes |
| 27 | `hl_range` | 0.079 | 0.000 | 0.300 | no |
| 26 | `log_volume` | 0.086 | 0.000 | 0.300 | yes |
| 25 | `volume_ratio` | 0.086 | 0.000 | 0.400 | no |
| 24 | `rolling_max` | 0.157 | 0.000 | 0.400 | no |
| 23 | `vol_5` | 0.450 | 0.300 | 0.700 | no |
| 22 | `vol_ratio` | 0.457 | 0.300 | 0.600 | no |

## Overlap with `feature_value_audit.md` noise list

Noise list from the audit (negative mean permutation importance on its time-split test): `volatility_21`, `volatility`, `lag_1`, `volume`, `lag_20`, `vwap`, `momentum_63`, `quarter`, `high`, `log_volume`, `day_of_week`. Features not present in the 36-column contract are ignored.

| ticker | noise features in contract | of those unstable (<20%) | of those stable (>=60%) | mean freq noise | mean freq non-noise |
|---|---|---|---|---|---|
| AAPL | 8 | 4: `lag_1`, `lag_20`, `quarter`, `day_of_week` | 3: `volatility_21`, `volatility`, `momentum_63` | 0.363 | 0.539 |
| AMZN | 8 | 5: `lag_1`, `lag_20`, `quarter`, `log_volume`, `day_of_week` | 3: `volatility_21`, `volatility`, `momentum_63` | 0.319 | 0.552 |
| GOOGL | 8 | 5: `lag_1`, `lag_20`, `quarter`, `log_volume`, `day_of_week` | 3: `volatility_21`, `volatility`, `momentum_63` | 0.350 | 0.543 |
| META | 8 | 5: `lag_1`, `lag_20`, `quarter`, `log_volume`, `day_of_week` | 3: `volatility_21`, `volatility`, `momentum_63` | 0.344 | 0.545 |
| MSFT | 8 | 4: `lag_20`, `quarter`, `log_volume`, `day_of_week` | 3: `volatility_21`, `volatility`, `momentum_63` | 0.394 | 0.530 |
| NVDA | 8 | 5: `lag_1`, `lag_20`, `quarter`, `log_volume`, `day_of_week` | 3: `volatility_21`, `volatility`, `momentum_63` | 0.338 | 0.546 |
| TSLA | 8 | 5: `lag_1`, `lag_20`, `quarter`, `log_volume`, `day_of_week` | 3: `volatility_21`, `volatility`, `momentum_63` | 0.356 | 0.541 |

## Per-ticker paired deltas (active folds only)

### `stable_set` - verdict: **no-lift**

| ticker | active folds | AUC pairs | base AUC | treat AUC | dAUC mean±std | worst dAUC | p (normal approx) | base acc | dacc | dnet/fold mean±std | worst dnet | dpos.changes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 17 | 17 | 0.5531 | 0.5573 | +0.0042±0.0728 | -0.1083 | 0.811 | 0.6022 | -0.0196 | +0.0004±0.0301 | -0.0503 | -2.5294 |
| AMZN | 17 | 17 | 0.5186 | 0.5516 | +0.0330±0.0882 | -0.0911 | 0.123 | 0.6517 | -0.0093 | -0.0030±0.0568 | -0.1245 | +0.4118 |
| GOOGL | 17 | 17 | 0.5499 | 0.5588 | +0.0089±0.0764 | -0.0705 | 0.632 | 0.7003 | -0.0103 | +0.0091±0.0213 | -0.0159 | -0.1176 |
| META | 17 | 17 | 0.6222 | 0.5936 | -0.0286±0.0984 | -0.2602 | 0.231 | 0.6489 | +0.0009 | -0.0083±0.0343 | -0.0825 | -0.7059 |
| MSFT | 17 | 17 | 0.5953 | 0.5815 | -0.0138±0.0801 | -0.1941 | 0.479 | 0.7236 | -0.0243 | +0.0012±0.0227 | -0.0541 | -0.7059 |
| NVDA | 17 | 17 | 0.5958 | 0.6222 | +0.0264±0.0936 | -0.0751 | 0.245 | 0.6499 | +0.0121 | +0.0051±0.0649 | -0.1071 | -0.6471 |
| TSLA | 17 | 17 | 0.6108 | 0.5820 | -0.0288±0.0771 | -0.1455 | 0.123 | 0.6022 | -0.0271 | -0.0194±0.0824 | -0.1545 | -2.0000 |
| **POOLED (folds)** | 119 | 119 | 0.5780 | 0.5781 | +0.0002±0.0853 | -0.2602 | 0.982 | 0.6541 | -0.0111 | -0.0021±0.0492 | -0.1545 | -0.8992 |

### `unstable_dropped` - verdict: **no-lift**

| ticker | active folds | AUC pairs | base AUC | treat AUC | dAUC mean±std | worst dAUC | p (normal approx) | base acc | dacc | dnet/fold mean±std | worst dnet | dpos.changes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 17 | 17 | 0.5531 | 0.5612 | +0.0081±0.0607 | -0.1273 | 0.582 | 0.6022 | -0.0196 | +0.0079±0.0335 | -0.0468 | -1.2353 |
| AMZN | 17 | 17 | 0.5186 | 0.5379 | +0.0193±0.0782 | -0.1430 | 0.309 | 0.6517 | -0.0028 | -0.0000±0.0356 | -0.0872 | +0.7059 |
| GOOGL | 17 | 17 | 0.5499 | 0.5420 | -0.0079±0.0953 | -0.1750 | 0.733 | 0.7003 | -0.0037 | +0.0064±0.0308 | -0.0756 | -0.2941 |
| META | 17 | 17 | 0.6222 | 0.5975 | -0.0248±0.0737 | -0.1241 | 0.166 | 0.6489 | -0.0037 | -0.0090±0.0359 | -0.0674 | +0.3529 |
| MSFT | 17 | 17 | 0.5953 | 0.5961 | +0.0009±0.0787 | -0.0877 | 0.964 | 0.7236 | -0.0112 | +0.0038±0.0154 | -0.0241 | +0.2353 |
| NVDA | 17 | 17 | 0.5958 | 0.6266 | +0.0307±0.0722 | -0.1098 | 0.079 | 0.6499 | -0.0000 | -0.0020±0.0349 | -0.0639 | -1.5294 |
| TSLA | 17 | 17 | 0.6108 | 0.6002 | -0.0107±0.0471 | -0.0900 | 0.35 | 0.6022 | -0.0187 | -0.0177±0.1101 | -0.2783 | -1.6471 |
| **POOLED (folds)** | 119 | 119 | 0.5780 | 0.5802 | +0.0022±0.0738 | -0.1750 | 0.74 | 0.6541 | -0.0085 | -0.0015±0.0504 | -0.2783 | -0.4874 |

## Feature-count trajectory (active folds)

| arm | active folds | mean features kept | mean reduction vs 36 | min kept | max kept |
|---|---|---|---|---|---|
| `stable_set` | 119 | 17.2 | 52.3% | 14 | 21 |
| `unstable_dropped` | 119 | 23.5 | 34.8% | 21 | 27 |

## Baseline consistency with `reports/walk_forward_canonical.md`

_Full-fold run not requested (or canonical report not parseable): consistency check skipped._

## Honest reading

- `stable_set` vs baseline: **no-lift**. dAUC +0.0002 (worst fold -0.2602, p~0.982), dacc -0.0111, dnet/fold -0.0021, mean features kept 17.2.
- `unstable_dropped` vs baseline: **no-lift**. dAUC +0.0022 (worst fold -0.1750, p~0.74), dacc -0.0085, dnet/fold -0.0015, mean features kept 23.5.
- Selection frequencies are correlated across folds (overlapping train windows), so the independence that classical stability selection assumes is optimistic here; the causal past-folds-only rule is what keeps the A/B honest, not the theory.
- Early folds carry little history (min-history fallback), and a small stable set can destabilise the RF: the per-ticker table shows where the arm actually changed the model.
- A weak AUC signal (canonical AUC is ~0.55-0.60) means any single-arm dAUC below ~0.005 is indistinguishable from RF bootstrap noise; the gate was fixed in advance for exactly this reason.

## Execution notes

- AAPL: 20 folds, 36 features, top-K=18, importance={'impurity': 20}.
- AMZN: 20 folds, 36 features, top-K=18, importance={'impurity': 20}.
- GOOGL: 20 folds, 36 features, top-K=18, importance={'impurity': 20}.
- META: 20 folds, 36 features, top-K=18, importance={'impurity': 20}.
- MSFT: 20 folds, 36 features, top-K=18, importance={'impurity': 20}.
- NVDA: 20 folds, 36 features, top-K=18, importance={'impurity': 20}.
- TSLA: 20 folds, 36 features, top-K=18, importance={'impurity': 20}.
- Fold subset requested (--max-folds): baseline consistency check vs the canonical report skipped.

Wall time: 82.2 s. n_estimators=100, seed=42, max_folds=20.

## Appendix A - selection frequency per feature and ticker (full run)

| feature | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | mean | in audit noise list |
|---|---|---|---|---|---|---|---|---|---|
| `obv` | 1.000 | 0.900 | 1.000 | 0.850 | 1.000 | 1.000 | 1.000 | 0.964 | no |
| `ma_200` | 1.000 | 1.000 | 1.000 | 0.950 | 0.950 | 0.850 | 1.000 | 0.964 | no |
| `ma_50` | 0.900 | 0.950 | 1.000 | 0.950 | 0.800 | 1.000 | 1.000 | 0.943 | no |
| `vol_63` | 0.900 | 1.000 | 1.000 | 1.000 | 0.700 | 0.950 | 1.000 | 0.936 | no |
| `momentum_63` | 0.800 | 0.850 | 0.950 | 0.950 | 1.000 | 1.000 | 0.950 | 0.929 | yes |
| `bb_lower` | 1.000 | 0.850 | 0.900 | 0.850 | 0.850 | 0.950 | 1.000 | 0.914 | no |
| `bb_width` | 0.950 | 0.950 | 1.000 | 0.750 | 1.000 | 0.700 | 0.900 | 0.893 | no |
| `bb_upper` | 0.800 | 1.000 | 0.900 | 0.700 | 0.800 | 1.000 | 1.000 | 0.886 | no |
| `volatility` | 1.000 | 0.900 | 0.900 | 0.800 | 0.850 | 0.900 | 0.800 | 0.879 | yes |
| `rsi_ma` | 1.000 | 0.850 | 0.700 | 0.700 | 0.850 | 0.900 | 0.900 | 0.843 | no |
| `atr_ratio` | 0.950 | 0.800 | 0.900 | 0.850 | 1.000 | 0.650 | 0.700 | 0.836 | no |
| `volatility_21` | 0.800 | 0.750 | 0.900 | 0.750 | 0.850 | 0.650 | 0.900 | 0.800 | yes |
| `momentum_21` | 0.850 | 0.800 | 0.950 | 0.550 | 0.650 | 1.000 | 0.700 | 0.786 | no |
| `atr_14` | 0.800 | 0.950 | 0.550 | 0.650 | 0.600 | 0.600 | 0.900 | 0.721 | no |
| `momentum_10` | 0.950 | 0.800 | 0.600 | 0.750 | 0.450 | 0.900 | 0.600 | 0.721 | no |
| `drawdown` | 0.450 | 0.300 | 0.700 | 0.950 | 0.650 | 0.800 | 1.000 | 0.693 | no |
| `rsi` | 0.600 | 1.000 | 0.700 | 0.750 | 0.500 | 0.350 | 0.450 | 0.621 | no |
| `week_of_year` | 0.700 | 0.650 | 0.400 | 0.750 | 0.400 | 0.600 | 0.650 | 0.593 | no |
| `obv_change` | 0.450 | 0.350 | 0.250 | 0.850 | 0.550 | 0.600 | 0.450 | 0.500 | no |
| `bb_position` | 0.350 | 0.450 | 0.350 | 0.850 | 0.450 | 0.550 | 0.450 | 0.493 | no |
| `rsi_change` | 0.100 | 0.750 | 0.650 | 0.700 | 0.600 | 0.350 | 0.250 | 0.486 | no |
| `vol_ratio` | 0.550 | 0.500 | 0.400 | 0.300 | 0.600 | 0.400 | 0.450 | 0.457 | no |
| `vol_5` | 0.700 | 0.550 | 0.500 | 0.350 | 0.400 | 0.300 | 0.350 | 0.450 | no |
| `rolling_max` | 0.000 | 0.000 | 0.200 | 0.100 | 0.050 | 0.400 | 0.350 | 0.157 | no |
| `volume_ratio` | 0.100 | 0.000 | 0.100 | 0.000 | 0.000 | 0.400 | 0.000 | 0.086 | no |
| `log_volume` | 0.300 | 0.000 | 0.050 | 0.050 | 0.000 | 0.100 | 0.100 | 0.086 | yes |
| `hl_range` | 0.000 | 0.000 | 0.300 | 0.000 | 0.250 | 0.000 | 0.000 | 0.079 | no |
| `lag_1` | 0.000 | 0.000 | 0.000 | 0.150 | 0.350 | 0.000 | 0.000 | 0.071 | yes |
| `lag_5` | 0.000 | 0.000 | 0.050 | 0.050 | 0.200 | 0.050 | 0.050 | 0.057 | no |
| `lag_20` | 0.000 | 0.050 | 0.000 | 0.050 | 0.100 | 0.050 | 0.100 | 0.050 | yes |
| `vwap_ratio` | 0.000 | 0.050 | 0.000 | 0.000 | 0.250 | 0.000 | 0.000 | 0.043 | no |
| `return` | 0.000 | 0.000 | 0.050 | 0.000 | 0.150 | 0.000 | 0.000 | 0.029 | no |
| `month` | 0.000 | 0.000 | 0.050 | 0.050 | 0.050 | 0.000 | 0.000 | 0.021 | no |
| `oc_range` | 0.000 | 0.000 | 0.000 | 0.000 | 0.100 | 0.000 | 0.000 | 0.014 | no |
| `quarter` | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | yes |
| `day_of_week` | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | yes |

## Appendix B - fold-level paired deltas

| ticker | fold | history | n stable | n unstable | stable dAUC | unstable dAUC | stable dacc | unstable dacc | stable dnet | unstable dnet |
|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 0 | 0 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 1 | 1 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 2 | 2 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 3 | 3 | 19 | 21 | +0.0326 | +0.0634 | +0.0159 | +0.0317 | -0.0503 | -0.0064 |
| AAPL | 4 | 4 | 16 | 21 | -0.0682 | -0.0560 | -0.0635 | -0.0476 | -0.0031 | -0.0184 |
| AAPL | 5 | 5 | 19 | 22 | +0.0270 | -0.0343 | +0.0159 | +0.0159 | +0.0306 | +0.0052 |
| AAPL | 6 | 6 | 19 | 22 | -0.1020 | -0.0359 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 7 | 7 | 18 | 22 | +0.0203 | +0.0355 | +0.0952 | -0.0476 | +0.0311 | +0.0055 |
| AAPL | 8 | 8 | 19 | 22 | +0.0153 | -0.0166 | +0.0317 | -0.0317 | +0.0340 | +0.0173 |
| AAPL | 9 | 9 | 17 | 22 | -0.0257 | -0.0161 | +0.0000 | -0.0476 | +0.0149 | +0.0723 |
| AAPL | 10 | 10 | 19 | 23 | +0.1145 | +0.0733 | +0.0317 | +0.0317 | +0.0505 | +0.0530 |
| AAPL | 11 | 11 | 19 | 22 | -0.1083 | +0.0663 | -0.3175 | -0.1587 | +0.0254 | +0.0044 |
| AAPL | 12 | 12 | 18 | 22 | -0.0620 | -0.0011 | -0.1111 | -0.0794 | -0.0447 | -0.0335 |
| AAPL | 13 | 13 | 18 | 23 | -0.0062 | -0.0425 | -0.0317 | -0.0159 | +0.0121 | -0.0048 |
| AAPL | 14 | 14 | 18 | 23 | +0.1028 | +0.1236 | +0.0159 | +0.1111 | +0.0038 | +0.0793 |
| AAPL | 15 | 15 | 19 | 23 | -0.0750 | +0.0701 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AAPL | 16 | 16 | 18 | 23 | -0.0405 | -0.1273 | +0.0000 | +0.0159 | +0.0000 | +0.0102 |
| AAPL | 17 | 17 | 18 | 23 | +0.0811 | +0.0056 | +0.0317 | -0.0159 | -0.0254 | +0.0139 |
| AAPL | 18 | 18 | 18 | 23 | +0.0858 | +0.0253 | +0.0000 | +0.0317 | -0.0336 | -0.0174 |
| AAPL | 19 | 19 | 17 | 23 | +0.0802 | +0.0047 | -0.0476 | -0.1270 | -0.0389 | -0.0468 |
| AMZN | 0 | 0 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 1 | 1 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 2 | 2 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 3 | 3 | 19 | 22 | -0.0866 | -0.0919 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 4 | 4 | 16 | 22 | -0.0165 | -0.0134 | -0.0159 | +0.0159 | -0.0043 | +0.0419 |
| AMZN | 5 | 5 | 19 | 22 | +0.0328 | -0.0583 | -0.2222 | +0.0000 | -0.0203 | +0.0694 |
| AMZN | 6 | 6 | 18 | 22 | +0.0041 | -0.0419 | +0.0159 | +0.0000 | +0.0016 | -0.0173 |
| AMZN | 7 | 7 | 16 | 23 | -0.0778 | +0.1994 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 8 | 8 | 19 | 23 | +0.0851 | +0.0638 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 9 | 9 | 17 | 23 | +0.2001 | +0.0722 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 10 | 10 | 19 | 23 | +0.0812 | +0.0507 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 11 | 11 | 18 | 23 | -0.0737 | +0.0538 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 12 | 12 | 18 | 23 | +0.0791 | +0.0203 | +0.0794 | -0.0476 | +0.0244 | -0.0286 |
| AMZN | 13 | 13 | 18 | 23 | -0.0156 | +0.0257 | -0.0159 | -0.0476 | +0.0326 | +0.0320 |
| AMZN | 14 | 14 | 17 | 23 | +0.0279 | -0.1430 | -0.0317 | -0.0476 | -0.1245 | -0.0524 |
| AMZN | 15 | 15 | 19 | 23 | -0.0911 | +0.0016 | -0.0159 | -0.0159 | +0.0072 | +0.0072 |
| AMZN | 16 | 16 | 18 | 23 | +0.0778 | +0.0884 | +0.0000 | +0.0476 | -0.1133 | -0.0872 |
| AMZN | 17 | 17 | 17 | 23 | +0.1265 | +0.0571 | +0.0476 | +0.0476 | +0.1462 | +0.0341 |
| AMZN | 18 | 18 | 19 | 23 | +0.0346 | -0.0133 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| AMZN | 19 | 19 | 18 | 23 | +0.1726 | +0.0569 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 0 | 0 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 1 | 1 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 2 | 2 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 3 | 3 | 19 | 24 | -0.0705 | -0.0711 | -0.2063 | +0.0317 | +0.0044 | +0.0824 |
| GOOGL | 4 | 4 | 16 | 25 | -0.0294 | +0.0127 | +0.0317 | +0.0476 | -0.0159 | +0.0256 |
| GOOGL | 5 | 5 | 19 | 26 | +0.0334 | +0.1956 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 6 | 6 | 18 | 24 | +0.0047 | -0.0818 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 7 | 7 | 16 | 24 | -0.0679 | -0.0580 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 8 | 8 | 17 | 25 | -0.0660 | -0.0753 | +0.0159 | -0.0159 | +0.0741 | -0.0069 |
| GOOGL | 9 | 9 | 16 | 25 | +0.0061 | +0.0117 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 10 | 10 | 16 | 25 | +0.0933 | +0.1005 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 11 | 11 | 16 | 25 | +0.0580 | +0.0216 | -0.0159 | -0.0317 | +0.0128 | +0.0055 |
| GOOGL | 12 | 12 | 15 | 25 | -0.0542 | +0.0153 | +0.0000 | +0.0317 | +0.0000 | +0.0058 |
| GOOGL | 13 | 13 | 16 | 25 | +0.1962 | +0.1185 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 14 | 14 | 14 | 25 | -0.0511 | -0.1750 | +0.0159 | +0.0000 | +0.0167 | +0.0320 |
| GOOGL | 15 | 15 | 16 | 25 | -0.0145 | -0.0291 | +0.0159 | +0.0000 | +0.0465 | +0.0394 |
| GOOGL | 16 | 16 | 16 | 24 | +0.0780 | -0.0481 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| GOOGL | 17 | 17 | 16 | 24 | -0.0681 | -0.1562 | -0.0635 | -0.1111 | -0.0061 | -0.0756 |
| GOOGL | 18 | 18 | 17 | 24 | +0.1084 | +0.0578 | +0.0159 | +0.0000 | +0.0138 | +0.0000 |
| GOOGL | 19 | 19 | 16 | 24 | -0.0056 | +0.0271 | +0.0159 | -0.0159 | +0.0079 | +0.0003 |
| META | 0 | 0 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| META | 1 | 1 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| META | 2 | 2 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| META | 3 | 3 | 18 | 23 | -0.0157 | -0.0787 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| META | 4 | 4 | 17 | 24 | -0.0332 | -0.0723 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| META | 5 | 5 | 19 | 24 | +0.0055 | -0.0266 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| META | 6 | 6 | 17 | 21 | -0.1389 | -0.0420 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| META | 7 | 7 | 16 | 22 | -0.0845 | +0.0364 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| META | 8 | 8 | 19 | 22 | +0.0506 | -0.0785 | -0.0476 | -0.0317 | -0.0783 | -0.0127 |
| META | 9 | 9 | 18 | 22 | -0.0500 | +0.0126 | -0.0159 | +0.0159 | +0.0416 | +0.0641 |
| META | 10 | 10 | 20 | 23 | -0.0703 | -0.1241 | +0.0476 | -0.0635 | -0.0174 | -0.0671 |
| META | 11 | 11 | 20 | 22 | +0.0493 | -0.0201 | +0.0317 | -0.0794 | -0.0201 | -0.0454 |
| META | 12 | 12 | 19 | 24 | +0.0431 | +0.0099 | -0.0159 | +0.0476 | -0.0253 | -0.0674 |
| META | 13 | 13 | 21 | 24 | +0.0655 | -0.0140 | +0.0635 | +0.0317 | -0.0286 | -0.0413 |
| META | 14 | 14 | 20 | 24 | -0.0957 | -0.0964 | +0.0159 | +0.0159 | +0.0302 | +0.0234 |
| META | 15 | 15 | 21 | 24 | -0.1065 | -0.0728 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| META | 16 | 16 | 20 | 23 | -0.2602 | -0.1142 | +0.0159 | +0.0000 | +0.0466 | -0.0491 |
| META | 17 | 17 | 20 | 23 | +0.1288 | +0.1420 | +0.0000 | +0.0159 | +0.0000 | +0.0441 |
| META | 18 | 18 | 20 | 23 | +0.1060 | +0.1085 | +0.0159 | +0.0000 | -0.0825 | +0.0000 |
| META | 19 | 19 | 20 | 23 | -0.0798 | +0.0094 | -0.0952 | -0.0159 | -0.0067 | -0.0015 |
| MSFT | 0 | 0 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 1 | 1 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 2 | 2 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 3 | 3 | 16 | 25 | -0.0669 | -0.0134 | -0.0635 | +0.0000 | +0.0107 | -0.0052 |
| MSFT | 4 | 4 | 14 | 25 | +0.0297 | -0.0064 | -0.0159 | -0.0159 | +0.0091 | +0.0059 |
| MSFT | 5 | 5 | 17 | 25 | -0.0017 | +0.0522 | -0.0159 | +0.0317 | +0.0204 | +0.0247 |
| MSFT | 6 | 6 | 16 | 22 | +0.1423 | +0.0665 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 7 | 7 | 16 | 23 | -0.0708 | +0.0965 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 8 | 8 | 17 | 23 | -0.0140 | -0.0760 | -0.0317 | -0.0794 | -0.0081 | -0.0224 |
| MSFT | 9 | 9 | 17 | 24 | -0.1137 | +0.0000 | -0.0952 | -0.1111 | -0.0273 | -0.0241 |
| MSFT | 10 | 10 | 18 | 24 | +0.0245 | -0.0467 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 11 | 11 | 18 | 23 | +0.0907 | +0.1721 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 12 | 12 | 16 | 24 | +0.0612 | -0.0854 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 13 | 13 | 16 | 24 | -0.0362 | +0.1208 | +0.0000 | +0.0159 | +0.0000 | +0.0201 |
| MSFT | 14 | 14 | 15 | 25 | -0.1941 | -0.0499 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 15 | 15 | 15 | 26 | +0.0519 | -0.0877 | +0.0159 | +0.0000 | +0.0066 | +0.0000 |
| MSFT | 16 | 16 | 15 | 26 | -0.0000 | -0.0551 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| MSFT | 17 | 17 | 14 | 26 | -0.0323 | -0.0673 | -0.0317 | -0.0159 | +0.0625 | +0.0347 |
| MSFT | 18 | 18 | 15 | 27 | -0.0791 | +0.0477 | -0.1746 | -0.0794 | -0.0541 | +0.0056 |
| MSFT | 19 | 19 | 15 | 27 | -0.0253 | -0.0533 | +0.0000 | +0.0635 | +0.0006 | +0.0254 |
| NVDA | 0 | 0 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 1 | 1 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 2 | 2 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 3 | 3 | 17 | 21 | +0.0153 | +0.0875 | -0.0317 | -0.0317 | -0.0344 | -0.0344 |
| NVDA | 4 | 4 | 16 | 21 | -0.0378 | +0.0061 | +0.0952 | -0.0952 | +0.0982 | +0.1014 |
| NVDA | 5 | 5 | 18 | 22 | +0.0995 | +0.1305 | +0.0159 | +0.0476 | -0.0717 | -0.0639 |
| NVDA | 6 | 6 | 18 | 21 | -0.0751 | +0.0010 | -0.0159 | +0.0317 | -0.0641 | -0.0200 |
| NVDA | 7 | 7 | 18 | 23 | -0.0517 | -0.0330 | -0.0952 | -0.0476 | -0.1071 | +0.0136 |
| NVDA | 8 | 8 | 18 | 23 | +0.2646 | +0.0700 | +0.2857 | +0.1270 | +0.1101 | +0.0129 |
| NVDA | 9 | 9 | 16 | 23 | +0.0898 | -0.0233 | -0.0952 | -0.0794 | +0.1545 | +0.0183 |
| NVDA | 10 | 10 | 18 | 23 | +0.0005 | +0.1116 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 11 | 11 | 17 | 23 | +0.0125 | -0.0576 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 12 | 12 | 16 | 24 | +0.1948 | +0.0831 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 13 | 13 | 17 | 25 | -0.0492 | +0.0166 | +0.0000 | +0.0159 | +0.0000 | +0.0002 |
| NVDA | 14 | 14 | 14 | 25 | -0.0365 | +0.1244 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 15 | 15 | 15 | 25 | -0.0288 | +0.0224 | +0.0794 | +0.0952 | +0.0119 | +0.0097 |
| NVDA | 16 | 16 | 15 | 25 | -0.0305 | -0.1098 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 17 | 17 | 15 | 25 | +0.0826 | +0.1079 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| NVDA | 18 | 18 | 16 | 25 | +0.0419 | +0.0443 | +0.0000 | -0.0159 | +0.0000 | -0.0250 |
| NVDA | 19 | 19 | 16 | 25 | -0.0436 | -0.0593 | -0.0317 | -0.0476 | -0.0098 | -0.0467 |
| TSLA | 0 | 0 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| TSLA | 1 | 1 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| TSLA | 2 | 2 | 36 | 36 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| TSLA | 3 | 3 | 18 | 21 | -0.0425 | -0.0040 | -0.0952 | +0.0317 | -0.0658 | +0.0139 |
| TSLA | 4 | 4 | 18 | 23 | -0.0681 | -0.0005 | -0.0476 | +0.0159 | +0.1082 | +0.0292 |
| TSLA | 5 | 5 | 19 | 23 | -0.0319 | +0.0021 | -0.1587 | -0.0635 | -0.0382 | +0.0543 |
| TSLA | 6 | 6 | 16 | 22 | +0.0160 | -0.0222 | -0.0635 | -0.0476 | -0.1114 | -0.0333 |
| TSLA | 7 | 7 | 15 | 22 | +0.0000 | -0.0475 | -0.0317 | +0.0000 | -0.0206 | +0.0000 |
| TSLA | 8 | 8 | 16 | 22 | +0.0806 | +0.0254 | +0.0952 | +0.1111 | -0.0483 | +0.0839 |
| TSLA | 9 | 9 | 15 | 24 | -0.0989 | -0.0653 | -0.1429 | -0.0952 | -0.1545 | -0.1255 |
| TSLA | 10 | 10 | 17 | 24 | -0.1420 | -0.0844 | +0.0000 | -0.1270 | -0.1164 | -0.2166 |
| TSLA | 11 | 11 | 16 | 24 | +0.0499 | +0.0057 | -0.0159 | -0.0317 | -0.0142 | +0.0260 |
| TSLA | 12 | 12 | 15 | 24 | -0.1455 | -0.0198 | -0.0159 | -0.0159 | -0.0226 | -0.0226 |
| TSLA | 13 | 13 | 15 | 24 | -0.0126 | +0.0645 | +0.0000 | +0.0000 | +0.0000 | -0.0762 |
| TSLA | 14 | 14 | 15 | 24 | +0.1226 | +0.0592 | +0.0159 | +0.0000 | +0.0183 | +0.0000 |
| TSLA | 15 | 15 | 16 | 24 | -0.0579 | -0.0900 | +0.0159 | -0.0952 | +0.0849 | +0.0720 |
| TSLA | 16 | 16 | 16 | 24 | -0.0150 | -0.0355 | +0.0159 | -0.0476 | -0.1297 | -0.2783 |
| TSLA | 17 | 17 | 16 | 24 | -0.1040 | -0.0229 | +0.0159 | -0.0159 | +0.0061 | -0.0617 |
| TSLA | 18 | 18 | 17 | 24 | -0.0949 | -0.0138 | -0.0635 | +0.0159 | +0.0382 | +0.0745 |
| TSLA | 19 | 19 | 17 | 24 | +0.0541 | +0.0673 | +0.0159 | +0.0476 | +0.1359 | +0.1598 |

## How to reproduce

```bash
uv run python docs/research/stability_selection_ab.py
```
