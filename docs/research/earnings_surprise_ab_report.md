# Earnings-surprise A/B (EPS surprise -> 5d post-earnings direction)

> **Experiment only.** Script: `docs/research/earnings_surprise_ab.py`. Nothing here is wired into production training and no production file is touched.

## Headline verdict

**LIFT** - primary endpoint (logistic regression, `y_dir`, `+surprise` vs `baseline`): dAUC +0.189 (year-block-bootstrap 95% CI +0.103..+0.245), permutation p = 0.020 (200 shuffles, null mean dAUC +0.044). The surprise model's own AUC is 0.585 (95% CI 0.542..0.623), above chance; the baseline is below chance (AUC 0.396), which inflates the dAUC. Adding pre-earnings sentiment on top of surprise: dAUC +0.011, permutation p = 0.109. With n=147 events (78 up / 69 down) the single-AUC 1-SE is about 0.048 and the year-bootstrap SE of the surprise dAUC is about 0.037, so only large effects are detectable.

Fragility read: per-ticker Spearman(surprise, r5) is positive in 7/7 tickers, the sign-only univariate AUC is 0.552, and the beat/miss mean-return difference has a label-shuffle p of 0.061. Surprise is heavily imbalanced (121 beats / 26 misses), so most of the signal is the miss side.

## Coverage of the surprise data

Fetched from `yf.Ticker(T).earnings_dates` and cached in `data/raw/earnings_surprise.csv` (re-fetch: `--refresh`).

| ticker | rows fetched | past events with EPS estimate + reported |
|---|---|---|
| AAPL | 25 | 21 |
| AMZN | 25 | 21 |
| GOOGL | 25 | 21 |
| META | 25 | 21 |
| MSFT | 25 | 21 |
| NVDA | 25 | 21 |
| TSLA | 25 | 21 |
| **pooled** | **175** | **147** |

`earnings_dates` returns about 25 rows per ticker (roughly 2021 onward). Rows with both EPS values: 147 past events; 168 of 175 rows carry a `Surprise(%)` value. Published vs recomputed surprise `(reported-estimate)/|estimate|*100`: max |difference| = 15.102 pp over 168 rows - the displayed EPS values are rounded to 2 decimals, so the published column (computed upstream from unrounded values) is kept as canonical. Events usable after the price-window filter: 147.

## Sample audit

| ticker | events | with news [-5,-1] | with surprise_z | `r>0` rate | `r>2%` rate |
|---|---|---|---|---|---|
| AAPL | 21 | 21 | 19 | 0.52 | 0.33 |
| AMZN | 21 | 21 | 19 | 0.48 | 0.38 |
| GOOGL | 21 | 21 | 19 | 0.62 | 0.38 |
| META | 21 | 20 | 19 | 0.62 | 0.52 |
| MSFT | 21 | 21 | 19 | 0.52 | 0.48 |
| NVDA | 21 | 21 | 19 | 0.52 | 0.52 |
| TSLA | 21 | 21 | 19 | 0.43 | 0.38 |
| **pooled** | **147** | **146** | **133** | **0.53** | **0.43** |

Years covered: 2021..2026 (6 LOYO blocks). About 21 events per ticker: nothing can be concluded per ticker, so all models pool across tickers.

## Features and leakage guard

For event date `d`, `t` is the first trading session on/after `d`. News dated `>= t` never enters a predictor.

| feature | window | content |
|---|---|---|
| `surprise_pct` | event | yfinance `Surprise(%)` (percent) |
| `surprise_z` | event | surprise / std of that ticker's prior surprises (expanding, shifted) |
| `mom_20` / `vol_20` | [-21,-1] | close momentum and daily-return std |
| `s_mean_5` | trading days [-5,-1] | mean news compound sentiment |

`surprise_z` never sees the current event in its own scale (one-event shift), and the sentiment window ends the session before `t`.

## Models and cross-validation

- Leave-one-year-out CV: one test block per calendar year, every event tested exactly once. With this few events a forward split would starve the first block.
- LR: median impute -> standardise -> logistic (C=1). RF (secondary, `y_dir` only): median impute -> 300 trees, depth 3, leaf 5.
- Feature sets: `baseline` (mom+vol), `+surprise` (baseline + surprise_pct + surprise_z), `+surprise+sentiment` (adds s_mean_5).
- AUC is pooled over out-of-fold predictions; the 95% CI is a year-block bootstrap (2000 resamples of whole years). Accuracy is at threshold 0.5.

## AUC table (pooled, LOYO out-of-fold)

| target | model | features | n | AUC | 95% CI | accuracy | dAUC vs baseline | dAUC 95% CI |
|---|---|---|---|---|---|---|---|---|
| y_dir | LR | baseline | 147 | 0.396 | 0.362..0.472 | 0.503 | +0.000 | +0.000..+0.000 |
| y_dir | LR | +surprise | 147 | 0.585 | 0.542..0.623 | 0.531 | +0.189 | +0.103..+0.245 |
| y_dir | LR | +surprise+sentiment | 147 | 0.596 | 0.568..0.639 | 0.517 | +0.200 | +0.123..+0.260 |
| y_2pct | LR | baseline | 147 | 0.415 | 0.367..0.487 | 0.571 | +0.000 | +0.000..+0.000 |
| y_2pct | LR | +surprise | 147 | 0.555 | 0.495..0.622 | 0.605 | +0.139 | +0.045..+0.205 |
| y_2pct | LR | +surprise+sentiment | 147 | 0.574 | 0.514..0.649 | 0.626 | +0.159 | +0.053..+0.254 |
| y_dir | RF | baseline | 147 | 0.425 | 0.398..0.477 | 0.442 | +0.000 | +0.000..+0.000 |
| y_dir | RF | +surprise | 147 | 0.629 | 0.591..0.688 | 0.585 | +0.205 | +0.145..+0.275 |
| y_dir | RF | +surprise+sentiment | 147 | 0.635 | 0.599..0.678 | 0.578 | +0.210 | +0.151..+0.267 |

## Permutation tests

| test | observed dAUC | null mean dAUC | p (one-sided) |
|---|---|---|---|
| +surprise vs baseline (LR, y_dir) **primary** | +0.189 | +0.044 | 0.020 |
| +surprise+sentiment vs +surprise (LR, y_dir) | +0.011 | -0.015 | 0.109 |

The surprise columns (and only those) are shuffled across events in each of the 200 replicates; the baseline OOF predictions stay fixed.

## How much could this have detected?

- Hanley-McNeil SE of a single AUC at AUC=0.5 with n1=78, n0=69: **0.048** (95% half-width ~0.094).
- Empirical year-bootstrap SE of the primary surprise dAUC: **0.037**.
- Minimum detectable dAUC at 80% power and a two-sided 5% level (~2.8 x SE): **~0.104**. The measured surprise dAUC is +0.189 with CI +0.103..+0.245 (half-width 0.071).

**Honest bar.** With 147 events and a 53% base rate only large effects are detectable. The measured surprise delta clears that bar, but a PEAD-scale effect (a few AUC points) would be invisible here, so the positive result should be read as an upper-bound-sized signal, not a precise estimate.

## Descriptive diagnostics

- Spearman(surprise_pct, r5) = +0.221 (p=0.007).
- Spearman(surprise_z, r5) = +0.248 (p=0.002) [median-imputed z, 133 events with a real z].
- Mean 5d return after positive surprise +0.0152 (n=121) vs non-positive -0.0271 (n=26): difference +0.0423, label-shuffle p = 0.061.
- Descriptive 20d drift (not modelled): positive surprise +0.0264 vs non-positive -0.0396.

## Robustness of the surprise signal

Model-free univariate AUCs for `y_dir` (raw feature, no CV, no baseline):

| feature | univariate AUC |
|---|---|
| `surprise_pct` | 0.630 |
| `surprise_z` | 0.645 |
| `beat/miss sign` | 0.552 |
| `mom_20` | 0.490 |
| `vol_20` | 0.462 |

| ticker | Spearman(surprise_pct, r5) |
|---|---|
| AAPL | +0.061 |
| AMZN | +0.205 |
| GOOGL | +0.505 |
| META | +0.113 |
| MSFT | +0.160 |
| NVDA | +0.248 |
| TSLA | +0.052 |

Per-ticker sign agreement: **7/7** tickers with a positive rank correlation.

Per-year out-of-fold AUC of the primary LR models (does one year do the work?):

| year | n | baseline AUC | +surprise AUC |
|---|---|---|---|
| 2021 | 28 | 0.339 | 0.604 |
| 2022 | 28 | 0.459 | 0.587 |
| 2023 | 28 | 0.606 | 0.622 |
| 2024 | 28 | 0.510 | 0.531 |
| 2025 | 28 | 0.367 | 0.643 |
| 2026 | 7 | 0.600 | 0.500 |

Winsorised surprise (|s| <= 100) instead of the raw value: `+surprise_clip` AUC 0.587 vs baseline 0.396 (dAUC +0.191, 95% CI +0.117..+0.237). Dropping the 4 events with |surprise| > 100 (n=143): `+surprise` AUC 0.620 vs baseline 0.403 (dAUC +0.217, 95% CI +0.133..+0.298).

Market-adjusted check (equal-weight 52-name universe from `data/raw/prices_universe.csv` as the market proxy; the 7 tickers are inside it, so the proxy is slightly endogenous):

| group | n | mean r5 | mean market r5 | mean excess r5 |
|---|---|---|---|---|
| beats (surprise > 0) | 121 | +0.0152 | +0.0055 | +0.0097 |
| misses (surprise <= 0) | 26 | -0.0271 | +0.0032 | -0.0303 |

The two groups' market returns differ by +0.0023 (misses cluster in weaker markets, part of the raw effect is market timing), but the excess returns still differ by +0.0400. Univariate AUC of surprise for `excess > 0`: 0.616; Spearman(surprise, excess r5) = +0.234 (p=0.004).

Leave-one-ticker-out CV (each ticker tested by a model trained on the other 6): baseline AUC 0.408, +surprise AUC 0.557 (dAUC +0.149).

## Verdict and limits

**LIFT, but fragile.** The surprise model is above chance and the delta beats its permutation null, so this is not a null result. The robustness checks above do not explain it away (sign consistent in 7/7 tickers, most years improved, winsorising/trimming extreme surprises holds, and market-adjusted excess returns keep the effect), but it is not a confirmed edge either: the baseline is below chance (inflating the delta), the feature is very imbalanced so the effect lives mostly on the miss side, and the sample is small. It needs an out-of-sample replication before any use.

Limits:

1. **Small n.** 147 events, 78 up; AUC SE ~0.05. Only large effects are detectable and per-ticker claims are impossible.
2. **5-day horizon.** PEAD is documented as a slow drift, so a 5-day window may be too short to capture it even when the sign is right.
3. **Release timing.** `t` is the first session on/after the release date. For after-close releases the immediate move lands on `t+1`; the 5-day window still covers it but dilutes the event-day share.
4. **Surprise scale.** `Surprise(%)` divides by |estimate| and is unstable when the estimate is near zero; `surprise_z` mitigates it but is NaN for the first two events per ticker.
5. **Coverage window.** `earnings_dates` only reaches back to about 2021, so this arm has fewer events than the sentiment study's 2017+ EDGAR-extended set.
6. **RSS sentiment quality.** `s_mean_5` comes from headline/article RSS text, a noisy proxy for the actual information set.
7. **Correlated events.** Same-week events across the 7 tickers are correlated; the year-block bootstrap handles year-level correlation but not that, so the CIs may be slightly optimistic.

Runtime: 52.6s. Generated by `uv run python docs/research/earnings_surprise_ab.py`.
