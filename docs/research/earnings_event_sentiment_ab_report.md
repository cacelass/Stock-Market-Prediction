# Earnings-event sentiment A/B (pre-earnings sentiment -> 5d post-earnings direction)

> **Experiment only.** Script: `docs/research/earnings_event_sentiment_ab.py`. Nothing here is wired into production training and no production file is touched.

## Headline verdict

**NO DETECTABLE LIFT** - primary endpoint (logistic regression, `y_dir`, `+sentiment` vs `baseline`): dAUC +0.012 (year-block-bootstrap 95% CI -0.058..+0.083), permutation p = 0.353 (200 shuffles, null mean dAUC -0.011). With n=259 events (142 up / 117 down) the single-AUC 1-SE is about 0.036 and the year-bootstrap SE of the dAUC is about 0.035, so only large effects are detectable. The baseline itself is at chance (AUC 0.500), so the A/B is measured against a weak base. Strict fundamentals-only set (n=147): dAUC +0.082.

Surprise could not be tested: `data/raw/fundamentals_<T>.csv` contains 0 EPS-estimate rows and 0 reported-EPS rows for all 7 tickers (0/259 events with surprise). The only EPS datum is a one-shot `info_snapshot.trailingEps` per ticker, which is not point-in-time and cannot be attached to an event.

## Data and event construction

| item | value |
|---|---|
| tickers | AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA |
| news files | 7 daily RSS sentiment files, 2017-01-03..2026-03-26 |
| price files | 7 `features_<T>_ml_ready.csv`; close only |
| event dates after date-range filter | 259 |
| usable events (price window + target) | 259 (147 fundamentals, 112 EDGAR proxy) |
| events with news in [-5,-1] | 254 (98.1%) |
| events with EPS surprise | 0 (0.0%) |
| target base rate `r>0` | 0.548 |
| target base rate `r>2%` | 0.425 |

Event date sources:

- `fundamentals`: unique `announcement_date` from yfinance earnings dates (25 per ticker, 2021-01..2027-02).
- `edgar_proxy`: unique 10-Q/10-K `filed` dates minus 1 day, added only when no fundamentals event is within 30 days. Across the overlap the offset `filed - announcement` is +1 day in 108/164 cases and within +-2 days in 151/164, so the proxy is close but not exact; it exists to cover 2017-2020, where yfinance has no history.

Dedupe: one event per ticker per 30 calendar days. An event is kept only if 20 pre-event sessions and 5 post-event sessions exist in the price file, and the event date is inside the news era.

## Sample size audit

| ticker | events | with news [-5,-1] | with surprise | `r>0` rate | `r>2%` rate |
|---|---|---|---|---|---|
| AAPL | 37 | 35 | 0 | 0.65 | 0.49 |
| AMZN | 37 | 37 | 0 | 0.49 | 0.41 |
| GOOGL | 37 | 37 | 0 | 0.59 | 0.35 |
| META | 37 | 36 | 0 | 0.62 | 0.54 |
| MSFT | 37 | 36 | 0 | 0.59 | 0.46 |
| NVDA | 37 | 37 | 0 | 0.49 | 0.38 |
| TSLA | 37 | 36 | 0 | 0.41 | 0.35 |
| **pooled** | **259** | **254** | **0** | **0.55** | **0.42** |

Pooled n = 259: above the ~100 floor where a logistic model with a handful of predictors is still stable, but far below what would make a small effect detectable. Per ticker (about 35 events each) nothing can be concluded individually, so all models pool across tickers.

## Features and leakage guard

For event date `d`, `t` is the first trading session on/after `d`. News dated `>= t` never enters a predictor.

| feature | window | content |
|---|---|---|
| `s_mean_5` / `s_std_5` / `s_news_5` / `s_posneg_5` | trading days [-5,-1] | mean and std of compound, summed news count, mean (pos ratio - neg ratio) |
| `s_mean_prev` / `s_news_prev` | previous session [-1,0) | same aggregates, 1 day |
| `has_news` | [-5,-1] | 1 if any news day in the window |
| `mom_20` / `vol_20` | [-21,-1] | close momentum and daily-return std |
| `s_mean_react` / `s_news_react` | [t, t+1] | **post-event diagnostic only, never a predictor** |

The requested `[-1,+1]` sentiment window overlaps the announcement, so it was reclassified as the reaction diagnostic; using it as a predictor would leak the event itself.

## Models and cross-validation

- Leave-one-year-out CV (one test block per calendar year, 2017..2026). A forward TimeSeriesSplit would leave the first year with no training data; LOYO is the year-block analogue and keeps every event tested exactly once.
- LR: median impute -> standardise -> logistic (C=1). RF: median impute -> 300 trees, depth 3, leaf 5.
- Feature sets: `baseline` (mom+vol) and `+sentiment` (baseline + the 7 sentiment features). `+surprise` and `+all` are not estimable: the data has no EPS estimate/actual, so no surprise can be built.
- AUC is pooled over out-of-fold predictions; the 95% CI is a year-block bootstrap (2000 resamples of whole years, which respects within-year correlation). Accuracy is at threshold 0.5.

## AUC table (pooled, LOYO out-of-fold)

| target | model | features | n | AUC | 95% CI | accuracy | dAUC vs baseline | dAUC 95% CI |
|---|---|---|---|---|---|---|---|---|
| y_dir | LR | baseline | 259 | 0.500 | 0.463..0.561 | 0.525 | +0.000 | +0.000..+0.000 |
| y_dir | LR | +sentiment | 259 | 0.513 | 0.443..0.605 | 0.521 | +0.012 | -0.058..+0.083 |
| y_2pct | LR | baseline | 259 | 0.413 | 0.375..0.471 | 0.564 | +0.000 | +0.000..+0.000 |
| y_2pct | LR | +sentiment | 259 | 0.421 | 0.365..0.489 | 0.525 | +0.008 | -0.077..+0.093 |
| y_dir | RF | baseline | 259 | 0.439 | 0.395..0.489 | 0.440 | +0.000 | +0.000..+0.000 |
| y_dir | RF | +sentiment | 259 | 0.471 | 0.402..0.546 | 0.521 | +0.032 | -0.046..+0.105 |
| y_2pct | RF | baseline | 259 | 0.381 | 0.315..0.450 | 0.548 | +0.000 | +0.000..+0.000 |
| y_2pct | RF | +sentiment | 259 | 0.439 | 0.385..0.497 | 0.517 | +0.058 | -0.029..+0.134 |

Strict fundamentals-only sensitivity (LR, `y_dir`):

| features | n | AUC | 95% CI | dAUC vs baseline | dAUC 95% CI |
|---|---|---|---|---|---|
| baseline | 147 | 0.396 | 0.362..0.472 | +0.000 | +0.000..+0.000 |
| +sentiment | 147 | 0.478 | 0.416..0.558 | +0.082 | +0.005..+0.186 |

Caveat: the strict baseline AUC is 0.396 (below chance), so the +0.082 sentiment dAUC is largely a recovery toward chance, not a demonstrated edge.

The `y_2pct` target is not rare (base rate 0.425): it separates big up moves from everything else, and its AUC inherits the same small-n uncertainty.

Every configuration is at or below chance out-of-fold (AUCs 0.38-0.51). The dAUC column therefore compares the relative ranking of weak models; it is not evidence that any configuration predicts.

## How much could this have detected?

- Hanley-McNeil SE of a single AUC at AUC=0.5 with n1=142, n0=117: **0.036** (95% half-width ~0.071).
- Empirical year-bootstrap SE of the primary dAUC: **0.035**.
- Minimum detectable dAUC at 80% power and a two-sided 5% level (~2.8 x SE): **~0.098**. The measured dAUC is +0.012 with CI -0.058..+0.083 (half-width 0.070).

**Honest bar.** With 259 events and a 55% base rate the single-AUC SE is ~0.04: only large effects are detectable. A null result here rules out a large sentiment edge, not a small one.

## Descriptive diagnostics

- Spearman(pre-event sentiment, 5d return) = -0.061 (p=0.324).
- Spearman(pre-event sentiment, event-day move) = -0.020 (p=0.751).
- Post-event reaction window mean sentiment (diagnostic, not a predictor): mean s_mean_react = +0.131 over 255 events with news in [t,t+1].

## Verdict and limits

**No detectable lift.** Pre-earnings news sentiment did not improve 5-day post-earnings direction prediction beyond momentum and volatility at this sample size. The point estimate and its interval are in the table; the interval is wide, so a small effect is not ruled out.

Limits:

1. **Small n.** 259 events, 142 up; AUC SE ~0.04. Only large effects are detectable and per-ticker claims are impossible.
2. **No surprise.** EPS estimate/actual were never exposed by the data source, so the classic PEAD control (earnings surprise) is missing; sentiment could be proxying it.
3. **Event-date proxy.** 2017-2020 events use 10-Q/10-K filed-1; the mode offset is +1 day but 10-K cases can be off by a week, which shifts the pre-window.
4. **RSS sentiment quality.** The compound score comes from headline/article RSS text with ~2.8 news items per active day, not from a full news feed; it is a noisy proxy for the actual information set.
5. **Correlated events.** Consecutive quarterly events per ticker are about a quarter apart, so 5-day event returns do not overlap within a ticker. Same-week events across the 7 tickers are correlated; the year-block bootstrap handles year-level correlation but not that, so the CIs may be slightly optimistic.

Runtime: 98.7s. Generated by `uv run python docs/research/earnings_event_sentiment_ab.py`.
