# Universe excess (market-neutral) long-horizon fundamentals A/B (excess126 / excess252)

> **Experiment only.** The excess arms of the long-horizon value test on the expanded S&P 100 panel. Nothing here is wired into production training.

> **SURVIVORSHIP BIAS.** Same universe as `universe_expansion_ab_report.md`: current S&P 100 membership, so failed/acquired/dropped firms are absent. The excess target removes the market factor but not this selection bias; the paired A/B delta is within survivors. Treat positive results as an upper bound, never a strategy return.

## Headline verdict (pre-stated bar: dAUC >= +0.005 AND one-sided p < 0.10)

- **excess126** (126d): row-block dAUC -0.0005 (p=0.502, 90% CI [-0.0118, +0.0113], MDE 0.0119); dNet +0.0074 (p=0.002); dAlpha +0.0014 (p=0.064). **DOES NOT clear the pre-stated bar**.
- **excess252** (252d): row-block dAUC -0.0107 (p=0.900, 90% CI [-0.0220, +0.0040], MDE 0.0129); dNet +0.0021 (p=0.208); dAlpha +0.0013 (p=0.002). **DOES NOT clear the pre-stated bar**.

Two arms are tested; a single p<0.10 among them is weak evidence and the bar was pre-stated, not chosen after the numbers. A null here is absence of evidence whenever the MDE is above +0.005.

## Why the excess target

`target_h = 1[forward h-day return - equal-weight cross-sectional mean of the same date > 0]`. The absolute target is dominated by market drift (base rate 0.68-0.74 in the prior report), so a model can score well by learning 'up'. Subtracting the cross-sectional mean isolates selection skill: does the model rank a stock above/below its peers over the same window? That is the correct test for value/ranking, and it is what the 7-ticker excess arms measured before the universe was widened.

The mean is taken over the 50-ticker panel per date, requiring at least 3 tickers with a forward return (same floor as the 7-ticker excess experiment). The label is contemporaneous with the horizon by construction - it is the target, never a feature - so nothing enters the feature matrix before it is knowable.

## Base reproduction check (absolute 126d arm, AAPL, all folds)

Before the excess run, the ABSOLUTE 126d arm on AAPL was re-run through the original module's own `analyse_ticker` and compared with the committed universe-expansion appendix. This checks the data and the reused machinery, since the excess run changes only the target.

| quantity | this run | prior report | match |
|---|---|---|---|
| AAPL/126 per-fold dAUC mean | +0.0670 | +0.0670 | yes |
| AAPL/126 per-fold dNet mean | +0.0147 | +0.0147 | yes |

The absolute arm reproduces the committed per-ticker numbers, so the panel and the imported walk-forward/bootstraps are the same machinery the prior report used.

## Protocol

- **Universe:** the exact 50 tickers of the universe-expansion report (pinned list), S&P 100 membership capped at 50; 48 usable per arm after the too-short tickers are skipped.
- **Frames:** imported from `universe_expansion_ab.load_ticker_frame` - daily closes -> 11 reduced technical features -> PIT EDGAR fundamentals (`effective = filed + 1 day`, `merge_asof(backward)`).
- **Feature arms:** `tech` = 11 reduced technicals; `tech+fund` = the same + `fund_earnings_yield`, `fund_book_to_price`, `fund_debt_ratio`, `fund_net_margin`, `fund_revenue_growth_yoy`, `fund_available` (unchanged).
- **Target:** excess h-day forward return > 0 (see above), h in {126, 252}.
- **Folds:** identical geometry, reused from the module: train=500 / test=63 / step=63 rows, embargo = horizon, all folds that fit, RF(100, balanced, seed=42) refit per fold.
- **Money:** each test-row signal earns that row's EXCESS h-day return; 15 bps round-trip on 0->1 entries. `net` is the per-signal mean (labels overlap, no compounding). `alpha` = `(position - fold exposure) * excess return - cost`.
- **Significance:** circular block bootstrap over concatenated OOS rows (block = horizon, primary) and over folds (block = horizon/step; conservative block = max(horizon, train)/step). Naive paired t is a reference only.

## Results per arm

### excess126 (126d excess, 48 tickers, 2349 paired folds, 147987 OOS rows)

| unit | metric | pooled mean | naive t p | p one-sided | p two-sided | 90% CI | MDE |
|---|---|---|---|---|---|---|---|
| row (block=h) | auc | -0.0005 | — | 0.502 | 0.996 | [-0.0118, +0.0113] | 0.0119 |
| row (block=h) | strategy_return_net | +0.0074 | — | 0.002 | 0.004 | [+0.0029, +0.0122] | 0.0050 |
| row (block=h) | timing_alpha | +0.0014 | — | 0.064 | 0.128 | [-0.0001, +0.0032] | 0.0017 |
| fold (block=h/step) | auc | +0.0469 | <0.001 | <0.001 | <0.001 | [+0.0345, +0.0595] | 0.0125 |
| fold (block=h/step) | strategy_return_net | +0.0074 | 0.066 | 0.002 | 0.003 | [+0.0029, +0.0122] | 0.0047 |
| fold (block=h/step) | timing_alpha | +0.0014 | 0.014 | 0.004 | 0.009 | [+0.0005, +0.0025] | 0.0010 |
| fold (block=max(h,train)/step) | auc | +0.0469 | <0.001 | <0.001 | <0.001 | [+0.0369, +0.0570] | 0.0101 |
| fold (block=max(h,train)/step) | strategy_return_net | +0.0074 | 0.066 | <0.001 | <0.001 | [+0.0044, +0.0101] | 0.0029 |
| fold (block=max(h,train)/step) | timing_alpha | +0.0014 | 0.014 | <0.001 | <0.001 | [+0.0010, +0.0018] | 0.0004 |

Per-ticker pooled-OOS dAUC: mean -0.0005 (positive in 23/48). Per-fold dAUC: mean±std +0.0431±0.2583 (finite-AUC folds 1284/2349); per-fold dNet mean±std +0.0030±0.0789. Base rate 0.438 (below 0.5 because the excess-return distribution is right-skewed: mean > median, so most stock-dates sit below the mean); mean excess h-day return over the test rows -0.0113; mean market h-day return removed over the same rows +0.1030.

The two units disagree and both are shown: per-fold AUC is measured inside a 63-row span of a separately fitted model, while the row-pooled AUC concatenates folds whose probability scales differ, which can dilute the paired delta. The fold test asks whether the fundamental block improves within-fold ranking; the row test asks whether it improves the pooled ranking. The pre-stated bar is assessed on the row-pooled metric (the prior reports' primary), so a positive fold-level result alone does not clear it.

Verdict: **inconclusive (absence of evidence)** - dAUC -0.0005 with 90% CI [-0.0118, +0.0113], p=0.502: the CI still covers effects above the +0.005 bar. With MDE 0.0119 the design cannot resolve smaller effects.

### excess252 (252d excess, 48 tickers, 2157 paired folds, 135891 OOS rows)

| unit | metric | pooled mean | naive t p | p one-sided | p two-sided | 90% CI | MDE |
|---|---|---|---|---|---|---|---|
| row (block=h) | auc | -0.0107 | — | 0.900 | 0.200 | [-0.0220, +0.0040] | 0.0129 |
| row (block=h) | strategy_return_net | +0.0021 | — | 0.208 | 0.416 | [-0.0021, +0.0060] | 0.0043 |
| row (block=h) | timing_alpha | +0.0013 | — | 0.002 | 0.004 | [+0.0006, +0.0021] | 0.0007 |
| fold (block=h/step) | auc | +0.0317 | <0.001 | <0.001 | <0.001 | [+0.0193, +0.0441] | 0.0123 |
| fold (block=h/step) | strategy_return_net | +0.0021 | 0.801 | 0.194 | 0.387 | [-0.0021, +0.0065] | 0.0043 |
| fold (block=h/step) | timing_alpha | +0.0013 | 0.066 | <0.001 | <0.001 | [+0.0008, +0.0018] | 0.0005 |
| fold (block=max(h,train)/step) | auc | +0.0317 | <0.001 | <0.001 | <0.001 | [+0.0209, +0.0425] | 0.0107 |
| fold (block=max(h,train)/step) | strategy_return_net | +0.0021 | 0.801 | 0.207 | 0.414 | [-0.0021, +0.0062] | 0.0042 |
| fold (block=max(h,train)/step) | timing_alpha | +0.0013 | 0.066 | <0.001 | <0.001 | [+0.0008, +0.0018] | 0.0005 |

Per-ticker pooled-OOS dAUC: mean -0.0107 (positive in 19/48). Per-fold dAUC: mean±std +0.0320±0.2463 (finite-AUC folds 826/2157); per-fold dNet mean±std -0.0005±0.0998. Base rate 0.404 (below 0.5 because the excess-return distribution is right-skewed: mean > median, so most stock-dates sit below the mean); mean excess h-day return over the test rows -0.0443; mean market h-day return removed over the same rows +0.2284.

The two units disagree and both are shown: per-fold AUC is measured inside a 63-row span of a separately fitted model, while the row-pooled AUC concatenates folds whose probability scales differ, which can dilute the paired delta. The fold test asks whether the fundamental block improves within-fold ranking; the row test asks whether it improves the pooled ranking. The pre-stated bar is assessed on the row-pooled metric (the prior reports' primary), so a positive fold-level result alone does not clear it.

Verdict: **no support at the bar (weak absence)** - 90% CI [-0.0220, +0.0040] lies entirely below +0.005: no support for a bar-sized value effect. But with MDE 0.0129 above the bar the design cannot reliably detect one, so this is weak evidence of absence, not a strong exclusion.

## Comparison with the prior runs

| arm | design | dAUC | p one-sided | MDE | verdict |
|---|---|---|---|---|---|
| excess126 | 48 tickers, excess (this run) | -0.0005 | 0.502 | 0.0119 | inconclusive (absence of evidence) |
| 126 | 48 tickers, absolute (universe report) | +0.0042 | 0.232 | 0.0115 | inconclusive |
| excess126 | 7 tickers, excess (long-horizon report) | -0.0076 | 0.782 | - | inconclusive |
| excess252 | 48 tickers, excess (this run) | -0.0107 | 0.900 | 0.0129 | no support at the bar (weak absence) |
| 252 | 48 tickers, absolute (universe report) | +0.0028 | 0.344 | 0.0127 | inconclusive |
| excess252 | 7 tickers, excess (long-horizon report) | +0.0129 | 0.264 | - | inconclusive |

The absolute arm asks 'will it go up'; the excess arm asks 'will it beat its peers'. They are different questions, so the two dAUCs are not a like-for-like pair - the comparison shows whether widening the universe plus neutralizing the market changes the picture, not whether one target is better.

## Power limits (what this run can and cannot resolve)

- **excess126:** MDE 0.0119 vs the +0.005 bar. The MDE is above the bar: the design cannot reliably detect a bar-sized effect, so a non-significant result is absence of evidence. Where the CI upper bound falls below the bar, that exclusion is correspondingly fragile.
- **excess252:** MDE 0.0129 vs the +0.005 bar. The MDE is above the bar: the design cannot reliably detect a bar-sized effect, so a non-significant result is absence of evidence. Where the CI upper bound falls below the bar, that exclusion is correspondingly fragile.
- Effective sample: 48 tickers share market-wide shocks even after the cross-section is removed (sector and style factors remain), so the bootstrap MDE is the honest yardstick, not rows x tickers.
- Only 2 (126d) / 4 (252d) non-overlapping label windows per fold block: the block bootstrap mitigates overlap but cannot remove it, and consecutive folds share 437/500 training rows.

## Limitations (honest)

- **Survivorship bias**: current index membership; levels are biased upward. The excess target removes the market factor, not this.
- The excess mean is equal-weight over this panel, so the target is relative to the S&P 100 survivors, not to the investable universe - a stock 'beating' peers that later dropped out is not measured.
- Cross-sectional mean subtraction turns the label into a relative one; the base rate is 0.40-0.44 rather than 0.5 because the excess-return distribution is right-skewed (mean > median). AUC on it is a ranking statistic, not a profit forecast.
- `net` on excess returns is a per-row long-short-like accounting, not a dollar-neutral portfolio: positions are 0/1 per ticker row, not weights normalized to zero exposure.
- Long-horizon labels overlap; train windows overlap more; the block bootstrap reflects this only partially.
- A 500-row train window holds ~2 annual filings, so the fundamental block is nearly constant inside a fold and trees cannot extrapolate ratios outside the train range.
- EDGAR per-share values are split-adjusted; price series are dividend-adjusted, so a slow dividend residual remains in price-denominated ratios.
- Two arms at a pre-stated p<0.10 screening bar; any hit would need replication on another universe/seed.

## Execution notes

- Total wall clock: 294.6s; workers=6; seed=42; n_estimators=100; bootstrap draws=2000 (row bootstrap 500); max_folds=all; max_tickers=50.
- Prices and EDGAR facts are read from the existing `data/raw/` cache; nothing is fetched and no other file is written.
- Declared skips/failures: AAPL/126 reproduction: dAUC +0.0670 vs report +0.0670 (match); GEV/excess126: skipped (too_short, 310 usable rows); GEV/excess252: skipped (too_short, 184 usable rows); SNDK/excess126: skipped (too_short, 89 usable rows); SNDK/excess252: skipped (too_short, 0 usable rows)

## How to reproduce

```bash
uv run python docs/research/universe_excess_ab.py
uv run python docs/research/universe_excess_ab.py --arms excess126 --max-tickers 12 --workers 4   # capped run
```

## Appendix: per-ticker summary

| arm | ticker | usable rows | folds | base rate | dAUC mean | dNet mean | test rows with fundamentals | covered share |
|---|---|---|---|---|---|---|---|---|
| excess126 | AAPL | 3891 | 51 | 0.582 | +0.0919 | +0.0059 | 3213/3213 | 1.000 |
| excess126 | ABT | 3891 | 51 | 0.432 | -0.0094 | +0.0047 | 3213/3213 | 1.000 |
| excess126 | ADBE | 3891 | 51 | 0.538 | +0.2456 | +0.0009 | 3213/3213 | 1.000 |
| excess126 | AMD | 3891 | 51 | 0.540 | +0.1888 | +0.0244 | 3213/3213 | 1.000 |
| excess126 | AMT | 3891 | 51 | 0.461 | +0.0252 | -0.0060 | 3213/3213 | 1.000 |
| excess126 | ANET | 2778 | 34 | 0.656 | -0.0045 | -0.0124 | 2142/2142 | 1.000 |
| excess126 | AXP | 3891 | 51 | 0.467 | +0.0446 | -0.0011 | 3213/3213 | 1.000 |
| excess126 | BAC | 3891 | 51 | 0.444 | +0.0737 | +0.0137 | 3213/3213 | 1.000 |
| excess126 | BLK | 3890 | 51 | 0.461 | +0.0284 | +0.0013 | 354/3213 | 0.110 |
| excess126 | BNY | 3888 | 51 | 0.462 | +0.0153 | +0.0049 | 3213/3213 | 1.000 |
| excess126 | C | 3891 | 51 | 0.371 | +0.0180 | +0.0101 | 3213/3213 | 1.000 |
| excess126 | CMCSA | 3891 | 51 | 0.383 | -0.0246 | +0.0083 | 3213/3213 | 1.000 |
| excess126 | COP | 3890 | 51 | 0.350 | +0.0608 | -0.0028 | 3213/3213 | 1.000 |
| excess126 | CSCO | 3891 | 51 | 0.505 | +0.0526 | -0.0073 | 3213/3213 | 1.000 |
| excess126 | CVX | 3891 | 51 | 0.281 | +0.0489 | +0.0082 | 3213/3213 | 1.000 |
| excess126 | DELL | 2224 | 25 | 0.572 | +0.0994 | +0.0871 | 1575/1575 | 1.000 |
| excess126 | DIS | 3891 | 51 | 0.389 | -0.0233 | -0.0103 | 1738/3213 | 0.541 |
| excess126 | EMR | 3891 | 51 | 0.342 | +0.0418 | +0.0039 | 3213/3213 | 1.000 |
| excess126 | GD | 3891 | 51 | 0.417 | +0.0617 | +0.0063 | 3213/3213 | 1.000 |
| excess126 | GM | 3669 | 48 | 0.398 | +0.0331 | +0.0053 | 3024/3024 | 1.000 |
| excess126 | GOOGL | 3891 | 51 | 0.503 | +0.0441 | -0.0018 | 2623/3213 | 0.816 |
| excess126 | HD | 3891 | 51 | 0.510 | -0.0094 | +0.0009 | 3213/3213 | 1.000 |
| excess126 | INTC | 3891 | 51 | 0.445 | +0.0971 | -0.0162 | 3213/3213 | 1.000 |
| excess126 | ISRG | 3891 | 51 | 0.560 | +0.1321 | +0.0259 | 3213/3213 | 1.000 |
| excess126 | JPM | 3891 | 51 | 0.459 | +0.0640 | -0.0096 | 3213/3213 | 1.000 |
| excess126 | LIN | 3891 | 51 | 0.383 | +0.0126 | +0.0074 | 2119/3213 | 0.660 |
| excess126 | LMT | 3890 | 51 | 0.499 | +0.1424 | -0.0020 | 3213/3213 | 1.000 |
| excess126 | LRCX | 3890 | 51 | 0.599 | +0.0556 | -0.0204 | 3213/3213 | 1.000 |
| excess126 | MCD | 3891 | 51 | 0.362 | -0.0100 | -0.0035 | 3213/3213 | 1.000 |
| excess126 | MDT | 3891 | 51 | 0.339 | +0.0258 | -0.0001 | 2793/3213 | 0.869 |
| excess126 | MMM | 3891 | 51 | 0.347 | -0.0104 | +0.0051 | 3213/3213 | 1.000 |
| excess126 | MRK | 3891 | 51 | 0.425 | +0.1012 | +0.0031 | 3213/3213 | 1.000 |
| excess126 | MSFT | 3891 | 51 | 0.613 | -0.0092 | -0.0109 | 3213/3213 | 1.000 |
| excess126 | NEE | 3891 | 51 | 0.491 | +0.1006 | +0.0007 | 3213/3213 | 1.000 |
| excess126 | NOW | 3258 | 41 | 0.572 | +0.0379 | -0.0131 | 2583/2583 | 1.000 |
| excess126 | ORCL | 3891 | 51 | 0.424 | -0.0185 | -0.0115 | 3213/3213 | 1.000 |
| excess126 | PFE | 3891 | 51 | 0.347 | +0.0253 | -0.0081 | 3213/3213 | 1.000 |
| excess126 | PLTR | 1187 | 8 | 0.611 | +0.1382 | +0.2106 | 504/504 | 1.000 |
| excess126 | QCOM | 3891 | 51 | 0.387 | +0.0315 | +0.0090 | 3213/3213 | 1.000 |
| excess126 | SBUX | 3891 | 51 | 0.408 | +0.0541 | -0.0016 | 3213/3213 | 1.000 |
| excess126 | T | 3891 | 51 | 0.339 | +0.0034 | +0.0093 | 3213/3213 | 1.000 |
| excess126 | TMUS | 3891 | 51 | 0.473 | +0.1018 | +0.0015 | 3213/3213 | 1.000 |
| excess126 | TXN | 3891 | 51 | 0.524 | +0.0238 | -0.0096 | 3213/3213 | 1.000 |
| excess126 | UNH | 3891 | 51 | 0.561 | +0.0335 | +0.0077 | 3213/3213 | 1.000 |
| excess126 | UPS | 3891 | 51 | 0.307 | -0.0326 | +0.0214 | 3213/3213 | 1.000 |
| excess126 | V | 3891 | 51 | 0.590 | +0.0938 | +0.0044 | 3213/3213 | 1.000 |
| excess126 | WFC | 3891 | 51 | 0.421 | -0.0261 | +0.0090 | 3213/3213 | 1.000 |
| excess126 | XOM | 3891 | 51 | 0.275 | -0.0179 | +0.0006 | 0/3213 | 0.000 |
| excess252 | AAPL | 3765 | 47 | 0.551 | +0.1294 | +0.0169 | 2961/2961 | 1.000 |
| excess252 | ABT | 3765 | 47 | 0.409 | +0.0771 | +0.0066 | 2961/2961 | 1.000 |
| excess252 | ADBE | 3765 | 47 | 0.592 | +0.0901 | -0.0170 | 2961/2961 | 1.000 |
| excess252 | AMD | 3765 | 47 | 0.567 | +0.0792 | -0.0255 | 2961/2961 | 1.000 |
| excess252 | AMT | 3765 | 47 | 0.379 | -0.0519 | +0.0030 | 2961/2961 | 1.000 |
| excess252 | ANET | 2652 | 30 | 0.679 | +0.0256 | -0.0177 | 1890/1890 | 1.000 |
| excess252 | AXP | 3765 | 47 | 0.484 | +0.0187 | +0.0093 | 2961/2961 | 1.000 |
| excess252 | BAC | 3765 | 47 | 0.420 | -0.0000 | +0.0145 | 2961/2961 | 1.000 |
| excess252 | BLK | 3764 | 47 | 0.425 | +0.0358 | -0.0012 | 228/2961 | 0.077 |
| excess252 | BNY | 3762 | 47 | 0.389 | +0.0576 | -0.0076 | 2961/2961 | 1.000 |
| excess252 | C | 3765 | 47 | 0.338 | +0.0613 | +0.0039 | 2961/2961 | 1.000 |
| excess252 | CMCSA | 3765 | 47 | 0.347 | -0.0222 | +0.0113 | 2961/2961 | 1.000 |
| excess252 | COP | 3764 | 47 | 0.279 | +0.0189 | +0.0072 | 2961/2961 | 1.000 |
| excess252 | CSCO | 3765 | 47 | 0.416 | +0.1071 | -0.0097 | 2961/2961 | 1.000 |
| excess252 | CVX | 3765 | 47 | 0.209 | +0.0993 | +0.0328 | 2961/2961 | 1.000 |
| excess252 | DELL | 2098 | 21 | 0.602 | +0.0716 | +0.0302 | 1323/1323 | 1.000 |
| excess252 | DIS | 3765 | 47 | 0.364 | +0.0210 | +0.0005 | 1612/2961 | 0.544 |
| excess252 | EMR | 3765 | 47 | 0.222 | +0.0331 | +0.0013 | 2961/2961 | 1.000 |
| excess252 | GD | 3765 | 47 | 0.378 | +0.0671 | +0.0232 | 2961/2961 | 1.000 |
| excess252 | GM | 3543 | 44 | 0.291 | +0.0559 | +0.0198 | 2772/2772 | 1.000 |
| excess252 | GOOGL | 3765 | 47 | 0.578 | +0.0152 | +0.0255 | 2497/2961 | 0.843 |
| excess252 | HD | 3765 | 47 | 0.464 | +0.0510 | -0.0194 | 2961/2961 | 1.000 |
| excess252 | INTC | 3765 | 47 | 0.377 | +0.0467 | -0.0244 | 2961/2961 | 1.000 |
| excess252 | ISRG | 3765 | 47 | 0.562 | +0.0989 | +0.0228 | 2961/2961 | 1.000 |
| excess252 | JPM | 3765 | 47 | 0.527 | -0.0226 | -0.0043 | 2961/2961 | 1.000 |
| excess252 | LIN | 3765 | 47 | 0.363 | -0.0006 | +0.0330 | 1993/2961 | 0.673 |
| excess252 | LMT | 3764 | 47 | 0.511 | +0.0098 | -0.0249 | 2961/2961 | 1.000 |
| excess252 | LRCX | 3764 | 47 | 0.608 | -0.1180 | -0.0483 | 2961/2961 | 1.000 |
| excess252 | MCD | 3765 | 47 | 0.332 | -0.0152 | -0.0071 | 2961/2961 | 1.000 |
| excess252 | MDT | 3765 | 47 | 0.327 | +0.0335 | +0.0029 | 2667/2961 | 0.901 |
| excess252 | MMM | 3765 | 47 | 0.316 | +0.0640 | +0.0021 | 2961/2961 | 1.000 |
| excess252 | MRK | 3765 | 47 | 0.361 | +0.0479 | +0.0139 | 2961/2961 | 1.000 |
| excess252 | MSFT | 3765 | 47 | 0.625 | -0.0424 | -0.0061 | 2961/2961 | 1.000 |
| excess252 | NEE | 3765 | 47 | 0.482 | +0.0678 | +0.0031 | 2961/2961 | 1.000 |
| excess252 | NOW | 3132 | 37 | 0.605 | +0.0479 | -0.0069 | 2331/2331 | 1.000 |
| excess252 | ORCL | 3765 | 47 | 0.334 | -0.0019 | -0.0025 | 2961/2961 | 1.000 |
| excess252 | PFE | 3765 | 47 | 0.288 | -0.0357 | -0.0036 | 2961/2961 | 1.000 |
| excess252 | PLTR | 1061 | 4 | 0.679 | +0.0335 | +0.1265 | 252/252 | 1.000 |
| excess252 | QCOM | 3765 | 47 | 0.327 | +0.0668 | -0.0126 | 2961/2961 | 1.000 |
| excess252 | SBUX | 3765 | 47 | 0.399 | +0.0537 | +0.0330 | 2961/2961 | 1.000 |
| excess252 | T | 3765 | 47 | 0.354 | +0.0595 | -0.0011 | 2961/2961 | 1.000 |
| excess252 | TMUS | 3765 | 47 | 0.519 | -0.0177 | -0.0625 | 2961/2961 | 1.000 |
| excess252 | TXN | 3765 | 47 | 0.486 | -0.0116 | +0.0005 | 2961/2961 | 1.000 |
| excess252 | UNH | 3765 | 47 | 0.536 | -0.0620 | -0.0414 | 2961/2961 | 1.000 |
| excess252 | UPS | 3765 | 47 | 0.222 | +0.0518 | +0.0158 | 2961/2961 | 1.000 |
| excess252 | V | 3765 | 47 | 0.585 | +0.0595 | -0.0264 | 2961/2961 | 1.000 |
| excess252 | WFC | 3765 | 47 | 0.391 | +0.0601 | +0.0123 | 2961/2961 | 1.000 |
| excess252 | XOM | 3765 | 47 | 0.218 | +0.0090 | -0.0008 | 0/2961 | 0.000 |
