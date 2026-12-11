# Feature Value Audit (stock pipeline)

Date: 2026-06-10

## Scope
- Pipeline inspected: `inversion/features/build_features.py` (`add_derived_features`, the stock feature function at EOF), `inversion/data/make_dataset.py`, `inversion/models/constants.py`.
- Data audited (real): `data/interim/features_*_ml_ready.csv` for 7 tickers (AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA).
- Also checked: `data/processed/*_ml_ready.csv` (smaller 20-col schema) and constants-declared features.
- Target (from `make_dataset.build_ml_ready`): `target = 1` if `close[t+5]/close[t] - 1 > 0.02` else 0 (5 trading-day forward return > 2%). Last 5 rows dropped; warmup NaNs dropped.
- Note: `inversion/features/build_features.py` also contains a large football (soccer) feature pipeline (`build_features` + Elo/xG/odds modules) that is unrelated to the stock pipeline; the stock-relevant function in that file is `add_derived_features()`.

## Reproducibility
```bash
uv run python docs/research/feature_value_audit.py
```
Outputs: `docs/research/feature_value_audit.md`, `feature_summary.csv`, `feature_missingness.csv`, `feature_constants.csv`, `feature_corr_target.csv`, `feature_redundant_pairs.csv`, `feature_redundant_groups.csv`, `feature_importance_mi_rf.csv`, `feature_leakage_check.csv`, `feature_audit_meta.json`.

## Dataset snapshot

| ticker | rows | cols | target mean | time range |
|---|---:|---:|---:|---|
| AAPL | 4638 | 47 | 0.3478 | 2007-10-17 -> 2026-03-25 |
| AMZN | 4638 | 47 | 0.3430 | 2007-10-17 -> 2026-03-25 |
| GOOGL | 4638 | 106 | 0.3182 | 2007-10-17 -> 2026-03-25 |
| META | 3283 | 47 | 0.3527 | 2013-03-07 -> 2026-03-25 |
| MSFT | 4638 | 47 | 0.2934 | 2007-10-17 -> 2026-03-25 |
| NVDA | 4638 | 47 | 0.4097 | 2007-10-17 -> 2026-03-25 |
| TSLA | 3760 | 47 | 0.4239 | 2011-04-12 -> 2026-03-25 |

**Schema drift (important):** GOOGL interim has 106 columns (includes macro/VIX/sector/treasury/USD, richer sentiment dynamics, microstructure/entropy/Hurst, rolling-return stats, and `eb_*`/`regime`), while the other 6 tickers have 48 columns. Cross-ticker conclusions are solid only for the 37 common numeric features (+ target/timestamp). GOOGL-only features are audited separately (n=1 ticker, not generalizable).

## Method (quantitative)
- Missingness: % null per feature per ticker.
- Constant/near-constant: nunique/std/min/max per numeric feature per ticker.
- Redundancy: pairwise Pearson |r|>=0.95 (reported when seen in >=5/7 tickers).
- Leakage screen: correlation of each feature with target and with future 1d/5d returns (future returns recomputed from close). Manual code review of target/feature construction.
- Predictive value: Mutual Information (time-split train 80%) + RandomForest (200 trees, max_depth=5, min_samples_leaf=20, class_weight=balanced, random_state=42) Gini importance on train; permutation importance (ROC-AUC, 5 repeats) on time-split test (last 20%). Stability = variation across 7 tickers.
- Split: chronological (first 80% train, last 20% test) per ticker.

## Model sanity (time-split RF, per ticker)

| ticker | test ROC-AUC | test rows | train rows |
|---|---:|---:|---:|
| AAPL | 0.5694 | 928 | 3710 |
| AMZN | 0.5264 | 928 | 3710 |
| GOOGL | 0.5152 | 928 | 3710 |
| META | 0.5029 | 657 | 2626 |
| MSFT | 0.5687 | 928 | 3710 |
| NVDA | 0.5668 | 928 | 3710 |
| TSLA | 0.5690 | 752 | 3008 |

> Note: ROC-AUC is near-random (~0.50-0.58) for this hard target; importance is used comparatively, not as a performance claim. No hyperparameter tuning was done.

## Missingness

| feature | mean missing % | max missing % | tickers present |
|---|---:|---:|---:|
| ma_200 | 4.0738 | 6.0615 | 7 |
| momentum_63 | 1.2897 | 1.9190 | 7 |
| vol_63 | 1.2783 | 1.9190 | 6 |
| vol_ratio | 1.2783 | 1.9190 | 6 |
| rolling_max | 1.2580 | 1.8885 | 6 |
| drawdown | 1.2580 | 1.8885 | 6 |
| ma_50 | 1.0031 | 1.4925 | 7 |
| bb_position | 0.9942 | 1.4925 | 6 |
| bb_width | 0.9942 | 1.4925 | 6 |
| bb_lower | 0.9942 | 1.4925 | 6 |
| bb_upper | 0.9942 | 1.4925 | 6 |
| eb_signal | 0.4528 | 0.4528 | 1 |
| mom10_21 | 0.4528 | 0.4528 | 1 |
| eb_prob_combined | 0.4528 | 0.4528 | 1 |
| rsi_ma | 0.4464 | 0.6701 | 6 |
| vol_vol | 0.4312 | 0.4312 | 1 |
| lag_20 | 0.4299 | 0.6397 | 7 |
| volatility_21 | 0.4299 | 0.6397 | 7 |
| momentum_21 | 0.4299 | 0.6397 | 7 |
| volatility | 0.4094 | 0.6092 | 7 |
| volume_ratio | 0.3855 | 0.5787 | 6 |
| rsi_change | 0.3652 | 0.5483 | 6 |
| rsi_mom10 | 0.2803 | 0.2803 | 1 |
| rsi | 0.2661 | 0.3960 | 7 |
| atr_ratio | 0.2638 | 0.3960 | 6 |

Observations: structural warmup NaNs come from rolling windows (ma_200 worst ~4.07% mean, momentum/vol windows ~0.2-1.3%). `sentiment_score` has ~1.52% mean missing (max 4.31%, present in 6 tickers) / `eb_prob_*` ~0.45% (GOOGL only). No feature is massively missing; missingness is explained by window warmup or sparse sentiment coverage.

## Constant / near-constant

| feature | nunique mean | std mean | constant any ticker | tickers |
|---|---:|---:|---:|---:|
| hurst_20d | 1.00 | 0 | True | 1 |
| news_volume | 2.00 | 0.0293578 | False | 1 |
| news_volume_ma5 | 2.00 | 0.0131065 | False | 1 |
| sentiment_extreme | 2.00 | 0.0924763 | False | 1 |
| sentiment_noticias | 2.00 | 0.0293578 | False | 1 |
| target | 2.00 | 0.476612 | False | 0 |

Key finding: `hurst_20d` is constant (nunique=1, all 0.5) in GOOGL — useless. `news_volume`/`news_volume_ma5`/`sentiment_extreme`/`sentiment_noticias` are near-constant (2 unique values) in GOOGL. Several other GOOGL sentiment-dynamic features have very low cardinality (5-9 unique values) and zero permutation importance.

## Redundant / highly correlated features (|r|>=0.95 in >=5/7 tickers)

| feature 1 | feature 2 | tickers | mean |r| | min |r| | max |r| |
|---|---|---:|---:|---:|---:|
| ma_50 | bb_upper | 6 | 1.0000 | 1.0000 | 1.0000 |
| ma_50 | bb_lower | 6 | 1.0000 | 1.0000 | 1.0000 |
| bb_upper | bb_lower | 6 | 1.0000 | 1.0000 | 1.0000 |
| close | vwap | 7 | 1.0000 | 0.9999 | 1.0000 |
| low | vwap | 7 | 0.9999 | 0.9999 | 1.0000 |
| high | vwap | 7 | 0.9999 | 0.9999 | 1.0000 |
| close | low | 7 | 0.9999 | 0.9997 | 0.9999 |
| high | open | 7 | 0.9999 | 0.9997 | 0.9999 |
| close | high | 7 | 0.9999 | 0.9997 | 0.9999 |
| open | vwap | 7 | 0.9998 | 0.9996 | 0.9999 |
| low | open | 7 | 0.9998 | 0.9996 | 0.9999 |
| high | low | 7 | 0.9998 | 0.9996 | 0.9999 |
| close | open | 7 | 0.9997 | 0.9992 | 0.9998 |
| bb_upper | rolling_max | 6 | 0.9971 | 0.9931 | 0.9992 |
| ma_50 | rolling_max | 6 | 0.9971 | 0.9931 | 0.9992 |
| bb_lower | rolling_max | 6 | 0.9971 | 0.9931 | 0.9992 |
| high | ma_50 | 7 | 0.9930 | 0.9815 | 0.9970 |
| open | ma_50 | 7 | 0.9928 | 0.9814 | 0.9969 |
| ma_50 | vwap | 7 | 0.9927 | 0.9812 | 0.9968 |
| high | bb_lower | 6 | 0.9926 | 0.9815 | 0.9970 |
| high | bb_upper | 6 | 0.9926 | 0.9815 | 0.9970 |
| close | ma_50 | 7 | 0.9926 | 0.9809 | 0.9968 |
| low | ma_50 | 7 | 0.9925 | 0.9809 | 0.9967 |
| open | bb_lower | 6 | 0.9924 | 0.9814 | 0.9969 |
| open | bb_upper | 6 | 0.9924 | 0.9814 | 0.9969 |
| vwap | bb_lower | 6 | 0.9924 | 0.9812 | 0.9968 |
| vwap | bb_upper | 6 | 0.9924 | 0.9812 | 0.9968 |
| close | bb_lower | 6 | 0.9923 | 0.9809 | 0.9968 |
| close | bb_upper | 6 | 0.9923 | 0.9809 | 0.9968 |
| low | bb_lower | 6 | 0.9921 | 0.9809 | 0.9967 |

**Redundancy groups (actionable):**
- **Price-level cluster (near-identical, |r|>0.999):** `close`, `high`, `low`, `open`, `vwap`. Also tightly correlated with `ma_50`/`bb_upper`/`bb_lower` (|r|~0.993) and `rolling_max` (|r|~0.997) and `obv` (price-scale). These are non-stationary levels, not predictive features.
- **Duplicate/degenerate encoding:** `bb_upper` == `ma_50` (|r|=1.0000) and `bb_lower` == `ma_50` (|r|=1.0000) in all 6 tickers where present — construction bug or degenerate bollinger computation (bands equal MA).
- **Return duplicate:** `oc_range` and `return` are almost identical (|r|~0.9997, confirmed in pair file) — both encode close-vs-open/prev-close style return.
- **RSI smoothing duplicate:** `rsi` ↔ `rsi_ma` (|r|~0.97-0.99).
- **Momentum overlap:** `bb_position` ↔ `rsi` (|r|~0.88-0.95, high but below 0.95 threshold in some tickers).

## Leakage / risk screen

**Target construction (code, `make_dataset.build_ml_ready`):** `future_return = close.shift(-TARGET_HORIZON_DAYS)/close - 1`; `target = (future_return > 0.02).astype(int)`; last 5 rows (no known future) dropped; warmup NaNs dropped. Label uses future by design; no feature row survives without known future. No leakage in label construction.

**Feature construction (code, `add_derived_features`):** uses `pct_change()`, `rolling(window)`, `diff()`, `shift(1/5/20)` — past-only. RSI uses rolling mean gain/loss (simple rolling, past window). No negative shifts / no forward windows found.

**Correlation screen (future returns recomputed from close):** max abs mean corr(feature, future 5d return) = 0.0595 (`ret_info_ratio_5d`, GOOGL-only). No feature exceeds 0.10. This is consistent with weak predictive signal / mean-reversion, not leakage.

| feature | mean corr(target) | mean corr(future 1d ret) | mean corr(future 5d ret) | abs mean corr(future 5d) |
|---|---:|---:|---:|---:|
| ret_info_ratio_5d | -0.0858 | -0.0266 | -0.0595 | 0.0595 |
| vwap_dev_5d | -0.0688 | -0.0440 | -0.0595 | 0.0595 |
| sentiment_ma60 | -0.0369 | -0.0253 | -0.0533 | 0.0533 |
| ret_mean_5d | -0.0686 | -0.0373 | -0.0501 | 0.0501 |
| sentiment_ma20 | -0.0272 | -0.0224 | -0.0487 | 0.0487 |
| rsi_change | -0.0348 | -0.0217 | -0.0410 | 0.0484 |
| vwap_ratio | -0.0332 | -0.0772 | -0.0479 | 0.0479 |
| ret_info_ratio_10d | -0.0876 | -0.0240 | -0.0474 | 0.0474 |
| obv | -0.0261 | -0.0128 | -0.0281 | 0.0454 |
| sentiment_crown | -0.0527 | -0.0144 | -0.0451 | 0.0451 |
| vol_clustering | -0.0351 | -0.0256 | -0.0438 | 0.0438 |
| volume | 0.0277 | 0.0007 | -0.0109 | 0.0436 |
| kurt_ret_20d | -0.0651 | -0.0197 | -0.0429 | 0.0429 |
| ret_kurt_20d | -0.0651 | -0.0197 | -0.0429 | 0.0429 |
| momentum_10 | -0.0475 | -0.0254 | -0.0235 | 0.0426 |

**No direct target leakage found.** Risk flags (modeling risk, not leakage):
- `close/high/low/open/vwap/bb_upper/bb_lower/rolling_max/ma_50/ma_200/obv` are absolute price levels (non-stationary). They can memorize eras/regimes and inflate in-sample importance; permutation importance is near-zero/negative for most on time split.
- `bb_upper`/`bb_lower` appear identical to `ma_50` (degenerate). `bb_width`/`bb_position` exist but bb bands themselves are broken/redundant.
- `vwap` is computed as `(high+low+close)/3` (typical price proxy), not true volume-weighted VWAP — misleading name.
- `log_volume` is raw log volume (no adjustment for splits/float changes) — regime-sensitive.
- `sentiment_ma5`/`sentiment_vol` have 0% missing because missing sentiment is neutral-filled (per `sentiment_features.py` design); this can create an artificial 'no news = neutral' regime. Timestamp alignment of news to trading day is not verifiable from CSV alone.
- GOOGL-only `eb_*`/`regime`/microstructure features: provenance unclear from CSV alone; `eb_prob_combined` has high RF importance but only 1 ticker — cannot confirm generalization or leakage without inspecting its builder.

## Predictive value (common features, present in all 7 tickers)

Ranked by permutation importance (ROC-AUC, time-split test). Positive perm_mean = helps generalization on held-out future window; negative = hurts.

### Top 20 common features
| feature | RF imp mean | RF std | MI mean | perm imp mean (AUC) | perm std | missing % | abs corr target |
|---|---:|---:|---:|---:|---:|---:|---:|
| ma_200 | 0.0308 | 0.0089 | 0.1891 | 0.00238 | 0.00177 | 4.074 | 0.0245 |
| sentiment_ma5 | 0.0285 | 0.0190 | 0.0083 | 0.00218 | 0.00235 | 0.000 | 0.0609 |
| momentum_21 | 0.0210 | 0.0095 | 0.0042 | 0.00155 | 0.00150 | 0.430 | 0.0488 |
| ma_50 | 0.0329 | 0.0097 | 0.1243 | 0.00132 | 0.00251 | 1.003 | 0.0283 |
| rsi | 0.0269 | 0.0193 | 0.0065 | 0.00104 | 0.00114 | 0.266 | 0.0643 |
| momentum_10 | 0.0210 | 0.0067 | 0.0077 | 0.00090 | 0.00155 | 0.205 | 0.0529 |
| sentiment_vol | 0.0155 | 0.0094 | 0.0041 | 0.00079 | 0.00084 | 0.000 | 0.0321 |
| sentiment_score | 0.0246 | 0.0210 | 0.0069 | 0.00073 | 0.00234 | 0.226 | 0.0598 |
| open | 0.0313 | 0.0122 | 0.0381 | 0.00050 | 0.00379 | 0.000 | 0.0302 |
| close | 0.0293 | 0.0099 | 0.0449 | 0.00044 | 0.00339 | 0.000 | 0.0306 |
| oc_range | 0.0064 | 0.0032 | 0.0046 | 0.00034 | 0.00052 | 0.000 | 0.0302 |
| low | 0.0251 | 0.0082 | 0.0420 | 0.00033 | 0.00352 | 0.000 | 0.0306 |
| lag_5 | 0.0068 | 0.0020 | 0.0033 | 0.00011 | 0.00052 | 0.123 | 0.0161 |
| vwap_ratio | 0.0071 | 0.0037 | 0.0045 | 0.00008 | 0.00055 | 0.000 | 0.0332 |
| hl_range | 0.0108 | 0.0042 | 0.0085 | 0.00008 | 0.00102 | 0.000 | 0.0655 |
| day_of_week | 0.0009 | 0.0008 | 0.0021 | 0.00001 | 0.00018 | 0.000 | 0.0103 |
| return | 0.0059 | 0.0027 | 0.0020 | 0.00001 | 0.00044 | 0.017 | 0.0234 |
| log_volume | 0.0140 | 0.0125 | 0.0032 | -0.00005 | 0.00095 | 0.000 | 0.0326 |
| high | 0.0274 | 0.0086 | 0.0482 | -0.00016 | 0.00302 | 0.000 | 0.0301 |
| quarter | 0.0047 | 0.0019 | 0.0057 | -0.00016 | 0.00052 | 0.000 | 0.0127 |

### Bottom 15 common features
| feature | RF imp mean | RF std | MI mean | perm imp mean (AUC) | perm std | missing % | abs corr target |
|---|---:|---:|---:|---:|---:|---:|---:|
| lag_5 | 0.0068 | 0.0020 | 0.0033 | 0.00011 | 0.00052 | 0.123 | 0.0161 |
| vwap_ratio | 0.0071 | 0.0037 | 0.0045 | 0.00008 | 0.00055 | 0.000 | 0.0332 |
| hl_range | 0.0108 | 0.0042 | 0.0085 | 0.00008 | 0.00102 | 0.000 | 0.0655 |
| day_of_week | 0.0009 | 0.0008 | 0.0021 | 0.00001 | 0.00018 | 0.000 | 0.0103 |
| return | 0.0059 | 0.0027 | 0.0020 | 0.00001 | 0.00044 | 0.017 | 0.0234 |
| log_volume | 0.0140 | 0.0125 | 0.0032 | -0.00005 | 0.00095 | 0.000 | 0.0326 |
| high | 0.0274 | 0.0086 | 0.0482 | -0.00016 | 0.00302 | 0.000 | 0.0301 |
| quarter | 0.0047 | 0.0019 | 0.0057 | -0.00016 | 0.00052 | 0.000 | 0.0127 |
| momentum_63 | 0.0258 | 0.0088 | 0.0103 | -0.00030 | 0.00174 | 1.290 | 0.0450 |
| vwap | 0.0273 | 0.0073 | 0.0470 | -0.00031 | 0.00320 | 0.000 | 0.0304 |
| lag_20 | 0.0063 | 0.0020 | 0.0030 | -0.00045 | 0.00051 | 0.430 | 0.0133 |
| volume | 0.0128 | 0.0107 | 0.0031 | -0.00047 | 0.00076 | 0.000 | 0.0279 |
| lag_1 | 0.0068 | 0.0032 | 0.0038 | -0.00053 | 0.00078 | 0.041 | 0.0205 |
| volatility | 0.0220 | 0.0098 | 0.0194 | -0.00159 | 0.00130 | 0.409 | 0.0646 |
| volatility_21 | 0.0266 | 0.0116 | 0.0274 | -0.00201 | 0.00146 | 0.430 | 0.0658 |

### GOOGL-only features (not cross-ticker validated)
| feature | RF imp | MI | perm imp mean (AUC) | perm std | abs corr target | note |
|---|---:|---:|---:|---:|---:|---|
| vwap_dev_5d | 0.0082 | 0.0060 | 0.00242 | 0.00070 | 0.0688 | positive on 1 ticker only |
| eb_prob_combined | 0.0293 | 0.0102 | 0.00196 | 0.00176 | 0.0970 | positive on 1 ticker only |
| vwap_dev_20d | 0.0142 | 0.0012 | 0.00186 | 0.00184 | 0.0904 | positive on 1 ticker only |
| ret_info_ratio_5d | 0.0126 | 0.0082 | 0.00144 | 0.00080 | 0.0858 | positive on 1 ticker only |
| sq_ret_mean | 0.0200 | 0.0553 | 0.00118 | 0.00037 | 0.0699 | positive on 1 ticker only |
| vol_vol | 0.0204 | 0.0152 | 0.00099 | 0.00025 | 0.0497 |  |
| vol_price_corr | 0.0145 | 0.0104 | 0.00096 | 0.00078 | 0.0254 |  |
| ret_std_20d | 0.0154 | 0.0132 | 0.00091 | 0.00044 | 0.0487 |  |
| mom10_21 | 0.0080 | 0.0000 | 0.00090 | 0.00037 | 0.0204 |  |
| ret_mean_60d | 0.0162 | 0.0018 | 0.00068 | 0.00036 | 0.0617 |  |
| ret_mean_10d | 0.0191 | 0.0000 | -0.00138 | 0.00239 | 0.0729 | hurts test AUC |
| ret_std_5d | 0.0215 | 0.0136 | -0.00156 | 0.00082 | 0.0598 | hurts test AUC |
| ret_kurt_60d | 0.0105 | 0.0284 | -0.00159 | 0.00045 | 0.0176 | hurts test AUC |
| ret_kurt_20d | 0.0290 | 0.0180 | -0.00170 | 0.00090 | 0.0651 | hurts test AUC |
| ret_info_ratio_10d | 0.0171 | 0.0000 | -0.00170 | 0.00210 | 0.0876 | hurts test AUC |
| vol_entropy_60d | 0.0221 | 0.0494 | -0.00204 | 0.00113 | 0.0045 | hurts test AUC |

GOOGL-only features with positive permutation importance (`vwap_dev_5d`, `eb_prob_combined`, `vwap_dev_20d`, `ret_info_ratio_5d`, `sq_ret_mean`) are candidates for promotion to all tickers, but require (a) building them for all 7 tickers, (b) confirming no look-ahead in `eb_*` construction, and (c) cross-ticker ablation.

## Stability across tickers (RF importance, common features with RF mean>=0.02)

| feature | RF mean | RF std | CV (std/mean) | perm mean |
|---|---:|---:|---:|---:|
| sentiment_score | 0.0246 | 0.0210 | 0.851 | 0.00073 |
| rsi | 0.0269 | 0.0193 | 0.718 | 0.00104 |
| sentiment_ma5 | 0.0285 | 0.0190 | 0.666 | 0.00218 |
| momentum_21 | 0.0210 | 0.0095 | 0.451 | 0.00155 |
| volatility | 0.0220 | 0.0098 | 0.444 | -0.00159 |
| volatility_21 | 0.0266 | 0.0116 | 0.435 | -0.00201 |
| open | 0.0313 | 0.0122 | 0.389 | 0.00050 |
| momentum_63 | 0.0258 | 0.0088 | 0.341 | -0.00030 |
| close | 0.0293 | 0.0099 | 0.338 | 0.00044 |
| low | 0.0251 | 0.0082 | 0.327 | 0.00033 |
| momentum_10 | 0.0210 | 0.0067 | 0.318 | 0.00090 |
| high | 0.0274 | 0.0086 | 0.312 | -0.00016 |

Most unstable high-RF features: `sentiment_score` (CV 0.85, also missingness/coverage varies), `rsi` (0.72), `sentiment_ma5` (0.67). Price-level MAs/rolling_max have moderate CV but are conceptually non-stationary.

## Declared-but-missing / schema drift

`inversion/models/constants.py` declares FEATURE_COLS including macro/VIX/sector/treasury/USD and sentiment cols, but the actual interim CSVs are inconsistent across tickers.

- Declared in constants but MISSING in AAPL/AMZN/META/MSFT/NVDA/TSLA interim (10): `vix_level, vix_ma20, vix_change, sector_xlk, sector_xlf, sector_xle, treasury_yield, treasury_change, usd_index, usd_change`.
- Those 10 ARE present in GOOGL interim (schema drift across tickers).
- Present in common interim but NOT in constants (8): `bb_upper, atr_14, vol_63, obv, bb_lower, month, rolling_max, vol_5`.
- GOOGL-only extras not in constants: many (`sentiment_noticias`, `sentiment_ma20/60`, `sentiment_zscore`, `sentiment_trend`, `sentiment_rsi`, `sentiment_vol_ratio`, `sentiment_crown`, `news_volume*`, `sentiment_extreme/change*`, macro block, `regime`, microstructure/entropy/hurst/roll/amihud/impact/vwap_dev/ofi/rv/skew/kurt/ret_* stats, `eb_*`).

**Implication:** `available_feature_cols()` will silently select only the intersection. It misses potentially useful interim features (`atr_14`, `vol_5/63`, `month`) and expects macro features that only exist for GOOGL. Training/prediction behavior depends on which CSV schema is used — a material contract risk.

## Feature classification (evidence-based)

### Valuable (keep / prioritize for ablation)
Cross-ticker, positive permutation importance on time-split test:
- `ma_200` (perm +0.00238) — but price-level/non-stationary; prefer distance-to-MA transform.
- `sentiment_ma5` (+0.00218), `sentiment_score` (+0.00073), `sentiment_vol` (+0.00079) — sentiment signal present but unstable and coverage-dependent; keep only with timestamp/coverage validation.
- `momentum_21` (+0.00155), `momentum_10` (+0.00090), `rsi` (+0.00104) — momentum/mean-reversion, stationary-ish.
- `lag_5` (+0.00011), `hl_range` (+0.00008), `vwap_ratio` (+0.00008), `return` (+0.00001), `day_of_week` (+0.00001) — small/near-zero but not harmful on average.

### Redundant (drop or consolidate)
- Price-level cluster: `close, high, low, open, vwap, bb_upper, bb_lower, rolling_max, ma_50, ma_200, obv`. Keep normalized forms only (e.g. `close/ma_200 - 1`, `ma50/ma200`, drawdown already exists).
- `bb_upper`/`bb_lower` are degenerate (== `ma_50`, |r|=1.0000) — construction bug; drop or fix.
- `oc_range` ~ `return` (|r|~0.9997): keep one.
- `rsi_ma` ~ `rsi` (|r|~0.97-0.99): keep `rsi`.
- `volatility` / `volatility_21` / `vol_5` / `vol_63` overlap: keep one or two with clear horizons; `vol_63` has high RF but also price-regime risk.
- `atr_14` / `hl_range` / `atr_ratio`: overlapping range-volatility family.

### Noise / low-value candidates (common features)
Negative permutation importance on average (hurt held-out ROC-AUC): `volatility_21` (-0.00201), `volatility` (-0.00159), `lag_1` (-0.00053), `volume` (-0.00047), `lag_20` (-0.00045), `vwap` (-0.00031), `momentum_63` (-0.00030), `quarter` (-0.00017), `high` (-0.00016), `log_volume` (-0.00005). Also `day_of_week` is near-zero.

Caveat: negative perm importance can reflect small sample/weak signal regime; confirm by ablation before hard-dropping. But none show strong positive evidence.

### Risky / leaky-prone
- No direct target leakage found in code or correlation screen.
- Price-level non-stationary features (regime/memorization risk): `close, high, low, open, vwap, bb_upper, bb_lower, rolling_max, ma_50, ma_200, obv`.
- Degenerate Bollinger bands (`bb_upper==bb_lower==ma_50`).
- Misnamed `vwap` (typical price, not VWAP).
- `log_volume` raw (split/float-unadjusted).
- Sentiment neutral-fill creates artificial constant regime when news missing; timestamp alignment unverified.
- GOOGL-only `eb_*` features: positive signal on one ticker but provenance/leakage not auditable from CSV alone.

### Missing but declared (contract gap)
Declared in `constants.py` but missing in 6/7 interim files: `vix_level, vix_ma20, vix_change, sector_xlk, sector_xlf, sector_xle, treasury_yield, treasury_change, usd_index, usd_change`. Present only in GOOGL interim.

Present in interim but not in constants: `bb_upper, atr_14, vol_63, obv, bb_lower, month, rolling_max, vol_5` (plus many GOOGL-only).

## Recommended actions (prioritized)
1. **Fix schema contract:** make `constants.FEATURE_COLS`/`available_feature_cols()` match the actual feature set produced for *all* tickers. Decide whether macro features are required; if yes, build them for every ticker.
2. **Fix degenerate Bollinger features:** `bb_upper`/`bb_lower` == `ma_50` (identical). Recompute or drop; keep `bb_width`/`bb_position` only if correctly built.
3. **Remove price-level raw features** from model input (`close/high/low/open/vwap/bb_upper/bb_lower/rolling_max/ma_50/ma_200/obv`) or transform to stationary ratios/distances (`price_vs_ma200`, `ma50_ma200_ratio`, etc.).
4. **Deduplicate:** keep `return` (drop `oc_range`), keep `rsi` (drop `rsi_ma`), consolidate volatility family (`volatility_21` vs `vol_63` vs `atr_ratio`).
5. **Validate sentiment pipeline:** confirm news timestamp alignment (no same-day-after-close leakage), coverage per ticker, and neutral-fill policy; then ablate `sentiment_*`.
6. **Promote/test GOOGL-only candidates carefully:** `vwap_dev_5d/20d`, `ret_info_ratio_5d` show positive perm importance on GOOGL but n=1 ticker; build for all tickers and ablate before using.
7. **Run ablation with time-series CV:** baseline vs cleaned/stationary feature set; report ROC-AUC/PR-AUC and also decision-quality metrics for the >2%/5d target.
8. **Clean template residue:** isolate stock feature code from the football pipeline in `build_features.py` to reduce confusion/maintenance risk.

## Evidence artifacts
- Script: `docs/research/feature_value_audit.py`
- Report: `docs/research/feature_value_audit.md`
- CSVs: `feature_summary.csv`, `feature_importance_mi_rf.csv`, `feature_missingness.csv`, `feature_constants.csv`, `feature_corr_target.csv`, `feature_redundant_pairs.csv`, `feature_redundant_groups.csv`, `feature_leakage_check.csv`, `feature_audit_meta.json`