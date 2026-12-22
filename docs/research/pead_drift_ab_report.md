# PEAD drift A/B: is there executable drift after the announcement reaction?

> **Experiment only.** Script: `docs/research/pead_drift_ab.py`. Nothing here is wired into production and no production file is touched.

## Headline verdict

**SUGGESTIVE BUT NOT DETECTABLE** - the reaction carries a nominal continuation signal but no executable drift is distinguishable from zero. Spearman(post5, reaction) = +0.180 (n=147, p=0.029); controlling for surprise it is +0.159 (n=133, p=0.069). The classic PEAD cell (positive surprise + positive reaction) averages +1.23% over five executable sessions (n=59, 95% CI -0.15%..+2.68%) - +0.93% net of 30 bps round trip - but the MDE with this sample is 1.96% per trade, so the observed +1.23% is only 0.63 of what the sample could resolve at 80% power. The long-short surprise portfolio grosses +0.41% per event (n=147, 95% CI -0.55%..+1.38%, one-sided p=0.19 vs 0, p=0.58 vs random windows), i.e. -0.19% net when both legs pay 30 bps.

## Data and design

Same event set as E19/E20: `data/raw/earnings_surprise.csv` filtered to past events with both EPS values, one per ticker per 30 calendar days, with a full price window. **147 events**, 7 tickers, 2021..2026, prices from `data/interim/features_<T>_ml_ready.csv` (close only). `surprise_z` is defined for 133 events and the SUE-like z for 132 (the first two events of each ticker have no prior history; one more is lost where the prior forecast errors had zero dispersion).

| item | definition |
|---|---|
| event session `t` | first trading session on/after the EPS release date |
| reaction | `r1 = close(t+1)/close(t) - 1`: the announcement move |
| post window | `post5 = close(t+6)/close(t+1) - 1`: the five sessions `t+2..t+6`, entered at the `t+1` close right after the reaction |
| costs | 30 bps round trip per leg |
| allocation | 1 unit per event, equal weight; long-short = 1 unit long + 1 unit short |
| bootstrap | 2000 resamples, event or ticker-block |
| random null | same side, 5-session entry within +/-30 calendar days of the real entry, 1000 draws |
| market proxy | equal-weight 52-name universe (`prices_universe.csv`) over the same dates |

The primary return is measured from the close of `t+1`, so the reaction is known before entry and the whole post window is executable with daily data. The market proxy is slightly endogenous (the 7 tickers are inside the 52-name universe).

## (a) Does the reaction carry information beyond the surprise?

| pair | n | Spearman | p |
|---|---|---|---|
| post5 vs surprise_pct | 147 | +0.054 | 0.516 |
| post5 vs surprise_z | 133 | +0.072 | 0.408 |
| post5 vs SUE-like z | 132 | +0.045 | 0.610 |
| post5 vs reaction r1 | 147 | +0.180 | 0.029 |
| excess5 vs reaction r1 | 147 | +0.192 | 0.020 |
| post5 vs market | 147 | +0.647 | 0.000 |
| post5 vs reaction | surprise_z | 133 | +0.159 | 0.069 |
| post5 vs surprise_z | reaction | 133 | +0.030 | 0.734 |
| post5 vs reaction | SUE-like z | 132 | +0.160 | 0.067 |
| post5 vs reaction | surprise_pct | 147 | +0.173 | 0.037 |

Partial Spearman is the rank correlation of the residuals after regressing both ranks on the control's rank (t-test p with n-3 dof).

OLS on the events with a defined `surprise_z`; `reaction_pp` is the reaction in percentage points. Coefficients are in return units, displayed in percent (post5 per 1 z of surprise / per +1 pp of reaction). sd(surprise_z) = 1.28, sd(reaction) = 8.03%.

| model | n | R2 | focus term | coef | SE | t | p | 95% CI (event boot) | 95% CI (ticker block) |
|---|---|---|---|---|---|---|---|---|---|
| M1: post5 ~ surprise_z | 133 | 0.000 | `surprise_z` | +0.09% | 0.41% | +0.21 | 0.834 | -0.53%..+1.66% | -0.77%..+1.62% |
| M2: post5 ~ reaction_pp | 147 | 0.025 | `reaction_pp` | +0.12% | 0.06% | +1.93 | 0.056 | +0.01%..+0.23% | +0.04%..+0.25% |
| M3: post5 ~ surprise_z + reaction_pp | 133 | 0.025 | `reaction_pp` | +0.12% | 0.06% | +1.82 | 0.071 | -0.01%..+0.25% | +0.02%..+0.27% |

The reaction alone explains R2 = 0.025 of post5; adding it to the surprise model moves R2 from 0.000 (M1) to 0.025 (M3). The surprise adds almost nothing once the reaction is in the model (partial Spearman +0.030, p=0.734), while the reaction coefficient in M3 is +0.12% per +1 pp of reaction (p=0.071).

## (b) Post-window return by surprise sign x reaction sign

`S+` = `surprise_pct > 0` (beat), `R+` = `r1 > 0` (positive reaction). `mean market` is the equal-weight universe return over the same entry/exit dates; `mean excess` subtracts it. Ticker-block CIs resample the 7 tickers (only the ones present in the cell) and are discrete and coarse by construction.

| cell | n | mean post5 | mean market | mean excess | median | hit | 95% CI post5 (event) | 95% CI post5 (ticker block) |
|---|---|---|---|---|---|---|---|---|
| `S+R+` | 59 | +1.23% | +0.61% | +0.62% | +1.16% | 0.61 | -0.11%..+2.69% | +0.20%..+2.58% |
| `S+R-` | 62 | -0.51% | +0.56% | -1.07% | -0.39% | 0.47 | -1.82%..+0.79% | -1.84%..+0.81% |
| `S-R+` | 10 | -0.11% | +0.16% | -0.27% | +1.18% | 0.50 | -6.35%..+5.44% | -8.77%..+3.79% |
| `S-R-` | 16 | -1.13% | +0.44% | -1.58% | -0.37% | 0.50 | -4.09%..+1.91% | -3.15%..+0.65% |
| **all** | 147 | +0.15% | +0.54% | -0.39% | +0.20% | 0.53 | -0.77%..+1.11% | -0.64%..+1.15% |

| contrast | n (groups) | difference | permutation p (one-sided) |
|---|---|---|---|
| (S+R+) - (S+R-): reaction adds within beats | 121 (59 vs 62) | +1.74% | 0.037 |
| (S-R-) - (S-R+): reaction adds within misses | 26 (16 vs 10) | +1.02% | 0.364 |
| interaction (diff of diffs) | 147 | +0.72% | 0.409 |

The permutation shuffles the reaction sign inside each surprise-sign group (interaction: independently in both groups), keeping group sizes fixed.

## (c) Long-short event portfolio (equal weight per event)

`gross` = mean of side x post5 with side = +1 for positive surprise, -1 for negative. `net30` charges 30 bps round trip on the pair, `net60` charges 30 bps on each leg (the realistic reading when both legs are 1 unit). `excess` uses market-adjusted returns. `p vs 0` is the one-sided event-bootstrap p, `p vs random` the one-sided p against same-side random windows, `p vs shuffle` the two-sided p against shuffled signs.

| portfolio | n long / short | gross | net30 | net60 | sd | 95% CI (event) | 95% CI (ticker) | p vs 0 | p vs random | p vs shuffle |
|---|---|---|---|---|---|---|---|---|---|---|
| LS surprise (pct sign) | 121 / 26 | +0.41% | +0.11% | -0.19% | 5.86% | -0.55%..+1.38% | +0.11%..+0.71% | 0.191 | 0.575 | 0.760 |
| LS surprise (pct sign), excess | 121 / 26 | -0.01% | -0.31% | -0.61% | 4.93% | -0.78%..+0.76% | -0.34%..+0.35% | 0.523 | 0.717 | 0.994 |
| LS surprise_z sign | 108 / 25 | +0.53% | +0.23% | -0.07% | 5.95% | -0.42%..+1.57% | +0.17%..+0.89% | 0.144 | 0.549 | 0.718 |
| LS reaction (diagnostic) | 69 / 78 | +0.82% | +0.52% | +0.22% | 5.81% | -0.08%..+1.73% | -0.04%..+1.63% | 0.038 | 0.711 | 0.399 |
| LS reaction within S+ | 59 / 62 | +0.86% | +0.56% | +0.26% | 5.35% | -0.08%..+1.83% | -0.16%..+1.89% | 0.037 | 0.738 | 0.386 |

The surprise long-short is not dollar-neutral: 121 long events against 26 short ones means the equal-weight book is net long. The long leg averages +0.34% (n=121), the short leg -0.74% (n=26), so the dollar-neutral spread (long minus short) is +1.08% while the equal-weight-per-event mean is +0.41%: the gap is the net-long tilt. The `surprise_z` rule gives legs +0.46% / -0.84% (n=108 / 25), spread +1.30%, per-event +0.53%. Over the same windows the long side saw +0.59% of average market return versus +0.33% for the short side, so part of the gross spread is market timing: the market-adjusted per-event mean is -0.01%. The two reaction-conditioned rows show the recurring pattern of this arm: a nominal one-sided p of about 0.04 against zero, but p around 0.7 against random windows and 0.4 against shuffled signs, so the nominal signal does not survive a proper null.

## (d) Long-only classic PEAD setup (S+ and R+)

| group | n | mean post5 | mean excess | median | hit | sd | 95% CI (event) | 95% CI (ticker) | 95% CI excess | net of 30 bps | p vs 0 | p vs random | MDE80 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S+R+ | 59 | +1.23% | +0.62% | +1.16% | 0.61 | 5.38% | -0.15%..+2.68% | +0.00%..+2.58% | -0.57%..+1.82% | +0.93% | 0.036 | 0.625 | 1.96% |

Entering at the `t+1` close after a positive surprise and a positive reaction is the textbook PEAD configuration. It averages +1.23% gross and +0.93% net over the next five sessions, with a bootstrap 95% CI of -0.15%..+2.68%: zero is inside. The same-side random windows average +1.41%, so the event window does not beat random nearby windows either (p=0.63); market-adjusted, the excess is +0.62% (95% CI -0.57%..+1.82%, p=0.83 vs random excess windows). The ticker-block CI +0.00%..+2.58% is tighter but discrete with 7 blocks and should not be read as a significant result.

## How much could this have detected? (MDE)

Normal approximation, two-sided 5% level, 80% power: MDE ~ 2.8 x SE, SE = sd/sqrt(n). `|obs|/MDE` below 1 means the observed effect is smaller than the sample can resolve.

| group | n | sd/trade | SE | MDE80 | observed mean | |obs|/MDE |
|---|---|---|---|---|---|---|
| post5, all events | 147 | 5.87% | 0.48% | 1.36% | +0.15% | 0.11 |
| post5, S+R+ (classic) | 59 | 5.38% | 0.70% | 1.96% | +1.23% | 0.63 |
| post5, S-R- | 16 | 6.18% | 1.54% | 4.32% | -1.13% | 0.26 |
| LS surprise, gross | 147 | 5.86% | 0.48% | 1.35% | +0.41% | 0.30 |
| LS reaction, gross | 147 | 5.81% | 0.48% | 1.34% | +0.82% | 0.61 |

With 147 events and a per-trade sd of about 5.87%, a 5-day drift of roughly 1.35% per event is the smallest effect the long-short could detect. The observed gross spread is +0.41%. A real PEAD of a few tenths of a percent per event would be invisible at this power, so the null rules out large drift, not small drift.

## Robustness: window definition and horizon

| variant | n | Spearman(post, reaction) | p | LS surprise gross | classic cell mean | n classic |
|---|---|---|---|---|---|---|
| primary: t+1 -> t+6 (5 sessions) | 147 | +0.180 | 0.029 | +0.41% | +1.23% | 59 |
| late entry: t+2 -> t+6 (4 sessions) | 147 | +0.088 | 0.288 | +0.36% | +0.76% | 59 |
| long horizon: t+1 -> t+11 (10 sessions) | 147 | +0.128 | 0.123 | +1.35% | +2.35% | 59 |

Per-ticker Spearman(post5, reaction):

| ticker | n | Spearman | p | mean post5 |
|---|---|---|---|---|
| AAPL | 21 | -0.060 | 0.797 | +0.38% |
| AMZN | 21 | +0.381 | 0.089 | -0.28% |
| GOOGL | 21 | +0.055 | 0.814 | -0.82% |
| META | 21 | -0.125 | 0.590 | -0.34% |
| MSFT | 21 | +0.495 | 0.023 | +0.47% |
| NVDA | 21 | +0.444 | 0.044 | -1.16% |
| TSLA | 21 | +0.178 | 0.440 | +2.81% |

Sign agreement across tickers: **5/7** positive. With 21 events per ticker a single rank correlation has an SE near 0.23, so this is a weak consistency check, not a per-ticker result.

## Verdict and limits

**SUGGESTIVE BUT NOT DETECTABLE.** The reaction correlates with the following five sessions (Spearman +0.180, partial +0.159 given surprise), but no executable drift is distinguishable: the classic S+R+ cell's five-session return is +1.23% with a 95% CI spanning zero and p=0.63 against random windows, the long-short surprise spread is +0.41% gross (-0.19% net of 30 bps per leg), and no cell or portfolio clears the MDE bar. This is a null on a small sample, not proof of no PEAD: the sample can only rule out effects of roughly 1.35% or larger per event.

Limits:

1. **Small n.** 147 events, 26 negative surprises, cells of 10-62. Bootstrap CIs are wide and per-ticker claims are impossible.
2. **Five-session window.** PEAD is documented as a slow drift; five sessions may be too short. The 10-session robustness row is the only check of that here, and it inherits the same power problem.
3. **Release timing.** `t` is the first session on/after the release date. For a before-open release the reaction lands on `t` itself, so `r1` mixes it with one more session and the post window starts a day late; for an after-close release the reaction is exactly `t+1`. Release time of day is not in the cached data, so the two cannot be separated.
4. **Costs and shorting.** 30 bps per leg is an assumption for liquid mega-caps; the short leg ignores borrow and squeeze risk, so the long-short numbers are an upper bound.
5. **Market proxy.** The equal-weight universe is endogenous (the 7 tickers are in it) and the excess return is a diagnostic, not a tradable hedge.
6. **One sample.** 7 mega-cap tech names, 2021-2026, one bull-heavy span. Same-week events across tickers are correlated; the ticker-block bootstrap has only 7 blocks and may still be optimistic.
7. **Multiple tests.** Many cells and diagnostics are compared without a multiple-testing correction; the p-values are descriptive.

## Reproducibility

```bash
uv run python docs/research/pead_drift_ab.py
```

Runtime: 2.7s. Generated by the script above; all seeds fixed.
