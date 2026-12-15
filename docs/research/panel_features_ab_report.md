# Pooled panel features A/B — walk-forward experiment (no production wiring)

> **Experiment only.** `RRQRFactors`, `rolling_market_embedding` and `neutralize_cross_section` exist in `inversion/features/` but are NOT wired into training defaults. This report measures them on a pooled panel against the frozen 36-col contract baseline on identical chronological-by-date folds. Nothing here changes production code.

## Headline verdicts

| arm | verdict | pooled ΔAUC (mean±std, folds) | pooled Δaccuracy | pooled ΔBrier | worst-fold ΔAUC | tickers AUC not worse (≥0) | tickers ΔAUC>0 |
|---|---|---|---|---|---|---|---|
| (a) +RRQR common factors (train-fit per fold) | **adopt-candidate** | +0.0096±0.0192 (16) | +0.0020 | -0.0022 | -0.0173 | 5/7 | 5/7 |
| (b) +rolling market embedding (window=60, 2 comps) | **no-lift** | -0.0064±0.0241 (16) | +0.0062 | -0.0011 | -0.0500 | 2/7 | 2/7 |
| (c) +same-day neutralization (_neut, addition) | **no-lift** | -0.0051±0.0272 (16) | +0.0084 | -0.0043 | -0.0411 | 4/7 | 4/7 |

- **rrqr**: adopt-candidate — all I18-style criteria met (mean ΔAUC>0, worst-fold >= -0.02, >=4 tickers not worse). stricter prior-candidate bar (>= +0.005 etc.): PASS.
- **embedding**: no-lift — pooled mean ΔAUC -0.0064 ≤ 0; worst pooled-fold ΔAUC -0.0500 < -0.02; AUC not worse (>=0) in only 2/7 tickers (< 4). stricter prior-candidate bar: FAIL (mean ΔAUC -0.0064 < +0.005; ticker-mean ΔAUC -0.0106 < +0.005; ΔAUC>0 in only 2/7 tickers; worst-fold ΔAUC -0.0500 < -0.02).
- **neutralization**: no-lift — pooled mean ΔAUC -0.0051 ≤ 0; worst pooled-fold ΔAUC -0.0411 < -0.02. stricter prior-candidate bar: FAIL (mean ΔAUC -0.0051 < +0.005; ticker-mean ΔAUC 0.0002 < +0.005; worst-fold ΔAUC -0.0411 < -0.02).

_ΔBrier < 0 is an improvement (lower Brier is better); ΔAUC/Δaccuracy > 0 is an improvement._

## Methodology

- Data: `data/interim/features_<TICKER>_ml_ready.csv`, 7 tickers (AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA), timestamp-aligned on the intersection of dates, then complete dates only (every ticker finite in contract features, target and the wide returns panel, finite embedding). Contract cols (36): return, volatility, volatility_21, rsi, momentum_10, momentum_21, momentum_63, ma_50, ma_200, hl_range, oc_range, log_volume, vwap_ratio, lag_1, lag_5, lag_20, day_of_week, month, week_of_year, quarter, bb_upper, bb_lower, bb_position, bb_width, atr_14, atr_ratio, obv, obv_change, volume_ratio, rsi_change, rsi_ma, vol_5, vol_63, vol_ratio, rolling_max, drawdown.
- Folds (identical for all arms, paired): chronological by date over the pooled panel, rolling train=500 trading days, embargo=5 trading days excluded by date (= target horizon 5; every common date carries all tickers, so this is a 5-trading-day embargo per ticker series), test=63 trading days, step=167 days (auto-spread), planned folds=16 (max_folds=16). Model per fold/arm: RandomForestClassifier(n_estimators=100, class_weight='balanced', random_state=42, n_jobs=-1). Elapsed wall time: 16.0s.
- Arms: **baseline** = contract cols only; **rrqr** = contract + RRQR pooled cols (below); **embedding** = contract + `market_emb0/1`; **neutralization** = contract + `<col>_neut` demeaned variants **in addition** to the raw cols (chosen design — pooled model gets both raw and neutralized; not a replacement test).
- RRQR: `RRQRFactors` (module defaults: lags=(0,1,2), rtol=0.05 auto-elbow rank) fit **per fold on the train slice's wide returns panel only**, loadings frozen, then transformed on train+test dates. Pooled row (t,i) receives market-wide `rrqr_factor_{j}` scores plus its own ticker's `rrqr_common__{i}` / `rrqr_residual__{i}` values (named `rrqr_common` / `rrqr_residual` in the pooled frame). Auto rank may vary by fold (see appendix) — that is the module's intended use, and the reason this A/B exists.
- Embedding: `rolling_market_embedding(wide_returns, window=60, n_components=2)` on the full aligned returns panel before folding — past-only by construction (each row's loadings refit on the trailing window ending at that row; warmup rows are NaN and excluded by common-valid filtering).
- Neutralization lookahead check: `neutralize_cross_section(method='demean', group_col='timestamp')` uses only same-day (close t) contract values across tickers — no future rows, no target, no window. At close t every ticker's day-t features are known, so this is not lookahead **provided prediction happens after close t** (the same timing the contract features themselves assume) and provided the inputs are non-leaky (neutralization cannot de-leak an input). On complete dates the cross-section is all tickers.
- Adopt gate (I18-style): pooled-fold mean ΔAUC > 0 AND worst pooled-fold ΔAUC >= -0.02 AND >= 4 tickers with mean per-ticker ΔAUC >= 0. Otherwise **no-lift**; **not-testable** = < 3 paired folds. Δaccuracy / ΔBrier are reported alongside for re-reading against stricter bars (see verdict lines).
- No ticker dummies / no non-comparable-col dropping in any arm (production `inversion/models/pooled.py` does both): arms differ only in candidate columns, so only paired deltas are interpretable, not absolute pooled levels vs production.
- Feature counts per arm (baseline / treatments; RRQR varies by fold rank): baseline=36; rrqr=39–39 by fold (contract 36 + RRQR cols; ranks [1]); embedding=38; neutralization=72.

## Data inventory per ticker

| ticker | raw rows | aligned rows | common-valid rows | raw span | common span |
|---|---|---|---|---|---|
| AAPL | 4638 | 3283 | 3084 | 2007-10-17 → 2026-03-25 | 2013-12-18 → 2026-03-25 |
| AMZN | 4638 | 3283 | 3084 | 2007-10-17 → 2026-03-25 | 2013-12-18 → 2026-03-25 |
| GOOGL | 4638 | 3283 | 3084 | 2007-10-17 → 2026-03-25 | 2013-12-18 → 2026-03-25 |
| META | 3283 | 3283 | 3084 | 2013-03-07 → 2026-03-25 | 2013-12-18 → 2026-03-25 |
| MSFT | 4638 | 3283 | 3084 | 2007-10-17 → 2026-03-25 | 2013-12-18 → 2026-03-25 |
| NVDA | 4638 | 3283 | 3084 | 2007-10-17 → 2026-03-25 | 2013-12-18 → 2026-03-25 |
| TSLA | 3760 | 3283 | 3084 | 2011-04-12 → 2026-03-25 | 2013-12-18 → 2026-03-25 |

## Per-ticker paired ΔAUC (mean of per-fold per-ticker AUC deltas)

### rrqr — verdict: **adopt-candidate**

| ticker | valid folds | base AUC (mean fold) | treat AUC (mean fold) | ΔAUC mean±std | worst-fold ΔAUC |
|---|---|---|---|---|---|
| AAPL | 16 | 0.5743 | 0.5667 | -0.0076±0.0508 | -0.0969 |
| AMZN | 16 | 0.5775 | 0.5916 | +0.0142±0.0731 | -0.0848 |
| GOOGL | 16 | 0.5981 | 0.6210 | +0.0229±0.0550 | -0.1036 |
| META | 16 | 0.5608 | 0.5702 | +0.0093±0.0751 | -0.0845 |
| MSFT | 16 | 0.6011 | 0.5933 | -0.0078±0.0879 | -0.2203 |
| NVDA | 16 | 0.5040 | 0.5548 | +0.0508±0.0701 | -0.0370 |
| TSLA | 16 | 0.5425 | 0.5521 | +0.0096±0.0367 | -0.0439 |
| **POOLED folds (16)** | 16 | 0.5593 | 0.5689 | +0.0096±0.0192 | -0.0173 |
| ticker-mean-of-means ΔAUC | | | | +0.0131 | |

### embedding — verdict: **no-lift**

| ticker | valid folds | base AUC (mean fold) | treat AUC (mean fold) | ΔAUC mean±std | worst-fold ΔAUC |
|---|---|---|---|---|---|
| AAPL | 16 | 0.5743 | 0.5492 | -0.0250±0.0737 | -0.1548 |
| AMZN | 16 | 0.5775 | 0.5933 | +0.0158±0.0436 | -0.0702 |
| GOOGL | 16 | 0.5981 | 0.6008 | +0.0028±0.0479 | -0.0921 |
| META | 16 | 0.5608 | 0.5605 | -0.0003±0.0813 | -0.1287 |
| MSFT | 16 | 0.6011 | 0.5801 | -0.0210±0.0662 | -0.1426 |
| NVDA | 16 | 0.5040 | 0.4767 | -0.0273±0.0753 | -0.1779 |
| TSLA | 16 | 0.5425 | 0.5237 | -0.0188±0.0632 | -0.1281 |
| **POOLED folds (16)** | 16 | 0.5593 | 0.5530 | -0.0064±0.0241 | -0.0500 |
| ticker-mean-of-means ΔAUC | | | | -0.0106 | |

### neutralization — verdict: **no-lift**

| ticker | valid folds | base AUC (mean fold) | treat AUC (mean fold) | ΔAUC mean±std | worst-fold ΔAUC |
|---|---|---|---|---|---|
| AAPL | 16 | 0.5743 | 0.5706 | -0.0037±0.0792 | -0.1370 |
| AMZN | 16 | 0.5775 | 0.5766 | -0.0009±0.0400 | -0.0478 |
| GOOGL | 16 | 0.5981 | 0.6159 | +0.0178±0.0619 | -0.1005 |
| META | 16 | 0.5608 | 0.5678 | +0.0070±0.0763 | -0.1448 |
| MSFT | 16 | 0.6011 | 0.6017 | +0.0006±0.0919 | -0.1694 |
| NVDA | 16 | 0.5040 | 0.5185 | +0.0145±0.1362 | -0.3130 |
| TSLA | 16 | 0.5425 | 0.5088 | -0.0337±0.1176 | -0.2879 |
| **POOLED folds (16)** | 16 | 0.5593 | 0.5542 | -0.0051±0.0272 | -0.0411 |
| ticker-mean-of-means ΔAUC | | | | +0.0002 | |

## Pooled fold-level deltas (appendix)

### rrqr

| fold | test span | n_test | base AUC | treat AUC | ΔAUC | Δaccuracy | ΔBrier |
|---|---|---|---|---|---|---|---|
| 0 | 2015-12-21 → 2016-03-22 | 441 | 0.5763 | 0.6037 | +0.0274 | +0.0023 | -0.0044 |
| 1 | 2016-08-19 → 2016-11-16 | 441 | 0.6274 | 0.6296 | +0.0022 | -0.0068 | -0.0042 |
| 2 | 2017-04-20 → 2017-07-19 | 441 | 0.5927 | 0.6071 | +0.0145 | -0.0136 | -0.0009 |
| 3 | 2017-12-15 → 2018-03-19 | 441 | 0.5453 | 0.5824 | +0.0372 | +0.0000 | -0.0084 |
| 4 | 2018-08-16 → 2018-11-13 | 441 | 0.5335 | 0.5522 | +0.0187 | +0.0023 | -0.0053 |
| 5 | 2019-04-17 → 2019-07-17 | 441 | 0.4991 | 0.5021 | +0.0030 | +0.0023 | -0.0020 |
| 6 | 2019-12-13 → 2020-03-16 | 441 | 0.4498 | 0.4326 | -0.0173 | -0.0227 | +0.0053 |
| 7 | 2020-08-13 → 2020-11-10 | 441 | 0.4949 | 0.5281 | +0.0332 | +0.0181 | -0.0045 |
| 8 | 2021-04-14 → 2021-07-13 | 441 | 0.5106 | 0.5030 | -0.0076 | +0.0000 | +0.0015 |
| 9 | 2021-12-09 → 2022-03-10 | 441 | 0.6033 | 0.6003 | -0.0030 | -0.0023 | -0.0013 |
| 10 | 2022-08-10 → 2022-11-07 | 441 | 0.6269 | 0.6529 | +0.0261 | +0.0068 | -0.0039 |
| 11 | 2023-04-11 → 2023-07-11 | 441 | 0.5619 | 0.6036 | +0.0417 | +0.0023 | -0.0048 |
| 12 | 2023-12-07 → 2024-03-08 | 441 | 0.5523 | 0.5359 | -0.0163 | +0.0023 | -0.0005 |
| 13 | 2024-08-08 → 2024-11-05 | 441 | 0.6025 | 0.6035 | +0.0010 | +0.0045 | +0.0004 |
| 14 | 2025-04-09 → 2025-07-10 | 441 | 0.5758 | 0.5649 | -0.0109 | +0.0113 | +0.0018 |
| 15 | 2025-12-08 → 2026-03-10 | 441 | 0.5970 | 0.6000 | +0.0030 | +0.0249 | -0.0033 |

### embedding

| fold | test span | n_test | base AUC | treat AUC | ΔAUC | Δaccuracy | ΔBrier |
|---|---|---|---|---|---|---|---|
| 0 | 2015-12-21 → 2016-03-22 | 441 | 0.5763 | 0.6083 | +0.0321 | +0.0204 | -0.0068 |
| 1 | 2016-08-19 → 2016-11-16 | 441 | 0.6274 | 0.6122 | -0.0152 | -0.0159 | -0.0009 |
| 2 | 2017-04-20 → 2017-07-19 | 441 | 0.5927 | 0.5711 | -0.0215 | -0.0091 | +0.0049 |
| 3 | 2017-12-15 → 2018-03-19 | 441 | 0.5453 | 0.5729 | +0.0276 | -0.0113 | -0.0040 |
| 4 | 2018-08-16 → 2018-11-13 | 441 | 0.5335 | 0.5320 | -0.0015 | +0.0249 | -0.0058 |
| 5 | 2019-04-17 → 2019-07-17 | 441 | 0.4991 | 0.5024 | +0.0033 | +0.0000 | -0.0013 |
| 6 | 2019-12-13 → 2020-03-16 | 441 | 0.4498 | 0.4574 | +0.0076 | -0.0023 | +0.0019 |
| 7 | 2020-08-13 → 2020-11-10 | 441 | 0.4949 | 0.5046 | +0.0097 | +0.0227 | -0.0019 |
| 8 | 2021-04-14 → 2021-07-13 | 441 | 0.5106 | 0.4883 | -0.0224 | +0.0091 | +0.0003 |
| 9 | 2021-12-09 → 2022-03-10 | 441 | 0.6033 | 0.5933 | -0.0100 | -0.0023 | +0.0021 |
| 10 | 2022-08-10 → 2022-11-07 | 441 | 0.6269 | 0.6305 | +0.0036 | +0.0295 | -0.0093 |
| 11 | 2023-04-11 → 2023-07-11 | 441 | 0.5619 | 0.5670 | +0.0051 | +0.0181 | -0.0064 |
| 12 | 2023-12-07 → 2024-03-08 | 441 | 0.5523 | 0.5126 | -0.0397 | +0.0045 | +0.0006 |
| 13 | 2024-08-08 → 2024-11-05 | 441 | 0.6025 | 0.5595 | -0.0429 | -0.0023 | +0.0049 |
| 14 | 2025-04-09 → 2025-07-10 | 441 | 0.5758 | 0.5259 | -0.0500 | +0.0045 | +0.0065 |
| 15 | 2025-12-08 → 2026-03-10 | 441 | 0.5970 | 0.6092 | +0.0122 | +0.0091 | -0.0026 |

### neutralization

| fold | test span | n_test | base AUC | treat AUC | ΔAUC | Δaccuracy | ΔBrier |
|---|---|---|---|---|---|---|---|
| 0 | 2015-12-21 → 2016-03-22 | 441 | 0.5763 | 0.5637 | -0.0126 | -0.0159 | +0.0045 |
| 1 | 2016-08-19 → 2016-11-16 | 441 | 0.6274 | 0.6681 | +0.0407 | +0.0204 | -0.0164 |
| 2 | 2017-04-20 → 2017-07-19 | 441 | 0.5927 | 0.5713 | -0.0214 | -0.0181 | +0.0004 |
| 3 | 2017-12-15 → 2018-03-19 | 441 | 0.5453 | 0.5152 | -0.0301 | +0.0000 | -0.0010 |
| 4 | 2018-08-16 → 2018-11-13 | 441 | 0.5335 | 0.5442 | +0.0108 | +0.0000 | -0.0049 |
| 5 | 2019-04-17 → 2019-07-17 | 441 | 0.4991 | 0.5248 | +0.0257 | +0.0590 | -0.0200 |
| 6 | 2019-12-13 → 2020-03-16 | 441 | 0.4498 | 0.4326 | -0.0172 | +0.0181 | -0.0048 |
| 7 | 2020-08-13 → 2020-11-10 | 441 | 0.4949 | 0.5196 | +0.0246 | +0.0045 | -0.0083 |
| 8 | 2021-04-14 → 2021-07-13 | 441 | 0.5106 | 0.4862 | -0.0244 | +0.0159 | -0.0039 |
| 9 | 2021-12-09 → 2022-03-10 | 441 | 0.6033 | 0.5853 | -0.0181 | +0.0113 | +0.0013 |
| 10 | 2022-08-10 → 2022-11-07 | 441 | 0.6269 | 0.6403 | +0.0134 | +0.0317 | -0.0169 |
| 11 | 2023-04-11 → 2023-07-11 | 441 | 0.5619 | 0.5373 | -0.0245 | -0.0181 | -0.0044 |
| 12 | 2023-12-07 → 2024-03-08 | 441 | 0.5523 | 0.5111 | -0.0411 | +0.0068 | -0.0009 |
| 13 | 2024-08-08 → 2024-11-05 | 441 | 0.6025 | 0.5660 | -0.0364 | +0.0045 | -0.0020 |
| 14 | 2025-04-09 → 2025-07-10 | 441 | 0.5758 | 0.5633 | -0.0125 | -0.0045 | +0.0046 |
| 15 | 2025-12-08 → 2026-03-10 | 441 | 0.5970 | 0.6388 | +0.0417 | +0.0181 | +0.0033 |

## RRQR per-fold fit info (train-only fits)

| fold | train span | test span | rank_ | factor cols |
|---|---|---|---|---|
| 0 | 2013-12-18 → 2015-12-11 | 2015-12-21 → 2016-03-22 | 1 | 1 |
| 1 | 2014-08-19 → 2016-08-11 | 2016-08-19 → 2016-11-16 | 1 | 1 |
| 2 | 2015-04-20 → 2017-04-11 | 2017-04-20 → 2017-07-19 | 1 | 1 |
| 3 | 2015-12-15 → 2017-12-07 | 2017-12-15 → 2018-03-19 | 1 | 1 |
| 4 | 2016-08-15 → 2018-08-08 | 2018-08-16 → 2018-11-13 | 1 | 1 |
| 5 | 2017-04-13 → 2019-04-09 | 2019-04-17 → 2019-07-17 | 1 | 1 |
| 6 | 2017-12-11 → 2019-12-05 | 2019-12-13 → 2020-03-16 | 1 | 1 |
| 7 | 2018-08-10 → 2020-08-05 | 2020-08-13 → 2020-11-10 | 1 | 1 |
| 8 | 2019-04-11 → 2021-04-06 | 2021-04-14 → 2021-07-13 | 1 | 1 |
| 9 | 2019-12-09 → 2021-12-01 | 2021-12-09 → 2022-03-10 | 1 | 1 |
| 10 | 2020-08-07 → 2022-08-02 | 2022-08-10 → 2022-11-07 | 1 | 1 |
| 11 | 2021-04-08 → 2023-03-31 | 2023-04-11 → 2023-07-11 | 1 | 1 |
| 12 | 2021-12-03 → 2023-11-29 | 2023-12-07 → 2024-03-08 | 1 | 1 |
| 13 | 2022-08-04 → 2024-07-31 | 2024-08-08 → 2024-11-05 | 1 | 1 |
| 14 | 2023-04-04 → 2025-04-01 | 2025-04-09 → 2025-07-10 | 1 | 1 |
| 15 | 2023-12-01 → 2025-11-28 | 2025-12-08 → 2026-03-10 | 1 | 1 |

## Caveats

- Neutralization is same-day cross-sectional (all tickers at close t): not lookahead under after-close prediction timing, but it does use other tickers' day-t features — a pooled-model assumption, not a per-ticker one.
- Embedding loadings refit every row (rolling); sign is normalized per refit but components with similar eigenvalues can swap/rotate between neighboring rows (module-documented limitation).
- RRQR rank is data-chosen per fold (auto elbow, module default); fold-to-fold rank changes mean the treatment feature set is not literally identical across folds — ranks are listed above.
- Absolute pooled AUC levels are not comparable to per-ticker canonical WF (different panel, no ticker dummies, contract cols include price-level columns); only paired deltas are read.

## Execution notes

- Contract = available_feature_cols intersection (36 cols, uniform across tickers).
- Timestamp-aligned dates (intersection across 7 tickers): 3283 (2013-03-07 → 2026-03-25).
- Returns panel: 3283 aligned dates x 7 tickers from interim `return` column; complete-return dates: 3282.
- Rolling embedding on full aligned panel (window=60, n_components=2): 2 cols (market_emb0, market_emb1); NaN rows before common-valid filtering: 60 (warmup window-1=59 plus incomplete-return dates).
- Common-valid panel: 21588 rows = 3084 complete dates x 7 tickers (2013-12-18 → 2026-03-25); dropped vs aligned pooled: 1393 rows (contract warmup / incomplete dates / embedding warmup).
- Fold geometry: 3084 common dates, train=500d test=63d embargo=5d step=167d -> 16 pooled folds.

## How to reproduce

```bash
uv run python docs/research/panel_features_ab.py
```
