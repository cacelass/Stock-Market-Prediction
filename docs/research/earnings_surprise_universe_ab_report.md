# Earnings-surprise / PEAD at universe scale (52 names): does the only real effect replicate?

> **Experiment only.** Script: `docs/research/earnings_surprise_universe_ab.py`. Nothing here is wired into production and no production file is touched.

## Headline verdict

**SURPRISE ATTENUATED (E19 WINDOW ONLY); NO EXECUTABLE DRIFT**. 1207 events over 52 tickers (2021..2026), about 8.2x the 147 of the original 7-ticker arm. Univariate surprise AUC for the executable 5-day direction is 0.491 (ticker-block 95% CI 0.457..0.527, permutation p=0.702); for the E19 window (t->t+5, contains the reaction) it is 0.533 (95% CI 0.496..0.571, p=0.022); market-relative it is 0.508 (95% CI 0.476..0.538, p=0.304). Model dAUC (+surprise over mom/vol, LOYO) on the executable target is -0.002 (95% CI -0.018..0.015, permutation p=0.488, MDE 0.024). The classic S+R+ cell averages +0.75% over five executable sessions (n=549, 95% CI +0.36%..+1.14%, p=0.855 vs random windows) and the long-short surprise portfolio grosses +0.48% per event (n=1207, 95% CI +0.22%..+0.76%, p=0.612 vs random windows, -0.12% net of 30 bps per leg).

## SURVIVORSHIP BIAS - read this before any number below

`data/raw/prices_universe.csv` holds the **52 names that are constituents today** (2026). Companies that were delisted, acquired or went bankrupt between 2010 and 2026 are simply absent, and the earnings sample inherits that: every event is conditioned on the ticker having survived to 2026. Two consequences:

1. **Return levels are biased upward** (the losers of the period are missing), so the mean post-earnings returns, the long-short spread and the classic cell are optimistic in level, not necessarily in sign.
2. **The surprise -> direction AUC is conditioned on survival too.** A miss that nearly killed a company is less likely to appear as a large negative drift, which can compress the miss side and bias the AUC either way - it is not a clean population estimate.

This is a replication on a *survivor* universe, not an unbiased test of PEAD. The 7-ticker arm is even more concentrated (7 mega-caps that all survived), so the comparison cannot fix the bias - it only shows whether the effect is consistent.

## Data and coverage

Fetched from `yf.Ticker(T).earnings_dates` for all 52 universe tickers and cached in `data/raw/earnings_surprise_universe.csv` (re-fetch: `--refresh`, needs `uv run --with lxml`). Declared fetch failures/empties: **0** (none).

| ticker | rows fetched | past events with EPS estimate + reported | usable events |
|---|---|---|---|
| AAPL | 25 | 24 | 24 |
| C | 25 | 24 | 24 |
| GILD | 25 | 24 | 24 |
| MDLZ | 25 | 24 | 24 |
| QCOM | 25 | 24 | 24 |
| XOM | 25 | 24 | 24 |
| ABT | 25 | 24 | 24 |
| ADBE | 25 | 24 | 24 |
| AMD | 25 | 24 | 24 |
| AMT | 25 | 24 | 24 |
| ANET | 25 | 24 | 24 |
| AXP | 25 | 24 | 24 |
| BAC | 25 | 24 | 24 |
| BLK | 25 | 24 | 18 |
| BNY | 25 | 24 | 24 |
| CMCSA | 25 | 24 | 24 |
| COP | 25 | 24 | 24 |
| CSCO | 25 | 24 | 24 |
| CVX | 25 | 24 | 24 |
| DELL | 25 | 24 | 24 |
| DIS | 25 | 24 | 24 |
| EMR | 25 | 24 | 24 |
| GD | 25 | 24 | 24 |
| GEV | 12 | 11 | 10 |
| GM | 25 | 24 | 24 |
| GOOGL | 25 | 24 | 24 |
| HD | 25 | 23 | 23 |
| INTC | 25 | 23 | 23 |
| ISRG | 25 | 24 | 24 |
| JPM | 25 | 24 | 24 |
| LIN | 25 | 24 | 24 |
| LMT | 25 | 24 | 24 |
| LRCX | 25 | 24 | 24 |
| MCD | 25 | 24 | 24 |
| MDT | 25 | 24 | 24 |
| MMM | 25 | 24 | 24 |
| MRK | 25 | 24 | 24 |
| MSFT | 25 | 24 | 24 |
| NEE | 25 | 24 | 24 |
| NOW | 25 | 24 | 24 |
| ORCL | 25 | 24 | 23 |
| PFE | 25 | 24 | 24 |
| PLTR | 25 | 24 | 24 |
| SBUX | 25 | 24 | 24 |
| SNDK | 8 | 6 | 6 |
| T | 25 | 24 | 24 |
| TMUS | 25 | 24 | 24 |
| TXN | 25 | 24 | 24 |
| UNH | 25 | 24 | 24 |
| UPS | 25 | 24 | 24 |
| V | 25 | 24 | 24 |
| WFC | 25 | 24 | 24 |
| **pooled** | **1270** | **1215** | **1207** |

`earnings_dates` returns about 25 rows per ticker (roughly 2021 onward), so the events are 2021-2026 even though prices start in 2010. Rows with both EPS values and a date on/before the last price (2026-12-21): 1215; `Surprise(%)` present on 1217 of 1270 rows. Published vs recomputed surprise `(reported-estimate)/|estimate|*100`: median |difference| = 0.152 pp, max = 962.4 pp over 1215 rows - the displayed EPS values are rounded to 2 decimals and the max is one estimate near zero, so the published column (computed upstream from unrounded values) is kept as canonical. Usable events after the price-window filter: **1207** (23.2 per ticker; one event per ticker per 30 calendar days, 20 sessions of history, full t+1..t+6 window). `surprise_z` is defined for 1107 events.

## Event dataset and targets

| item | definition |
|---|---|
| event session `t` | first trading session on/after the EPS release date |
| reaction `r1` | `close(t+1)/close(t) - 1`: the announcement move, not capturable at the t+1 close |
| executable `post5` | `close(t+6)/close(t+1) - 1`: the five sessions t+2..t+6 |
| E19 window `r5` | `close(t+5)/close(t) - 1`: comparability only, contains the reaction |
| target 1 | `post5 > 0` (primary, executable) |
| target 2 | `excess5 > 0`, post5 minus the equal-weight 52-name market over the same dates |
| target 3 | `r5 > 0` (the E19 target) |
| surprise | yfinance `Surprise(%)`; `surprise_z` = surprise / expanding std of the ticker's PRIOR surprises |
| costs | 30 bps round trip per leg |
| bootstrap | 2000 resamples, event or ticker block (52 blocks in the universe arm) |
| random null | same-side 5-session entry within +/-30 calendar days of the real entry, 1000 draws |

Base rates in the universe arm: post5>0 0.560, excess5>0 0.489, r5>0 0.540.

## (a) Univariate surprise AUC for 5-day direction

Model-free AUC of the raw feature (no CV, no baseline). The 95% CI is a ticker-block bootstrap (52 blocks) and the p is one-sided against a feature-permutation null (2000 shuffles). MDE80 = 2.8 x Hanley-McNeil SE at AUC 0.5, i.e. the smallest AUC above 0.5 this sample could detect at 80% power.

| target | feature | n (up/down) | AUC | 95% CI (ticker block) | perm p | null mean | MDE80 |
|---|---|---|---|---|---|---|---|
| post5>0 (executable) | `surprise_pct` | 1207 (676/531) | 0.491 | 0.457..0.527 | 0.702 | 0.500 | 0.047 |
| post5>0 (executable) | `surprise_z` | 1107 (621/486) | 0.477 | 0.443..0.512 | 0.899 | 0.500 | 0.049 |
| post5>0 (executable) | `beat sign` | 1207 (676/531) | 0.500 | 0.483..0.518 | 0.520 | 0.500 | 0.047 |
| excess5>0 (vs market) | `surprise_pct` | 1207 (590/617) | 0.508 | 0.476..0.538 | 0.304 | 0.500 | 0.047 |
| excess5>0 (vs market) | `surprise_z` | 1107 (541/566) | 0.496 | 0.461..0.529 | 0.598 | 0.500 | 0.049 |
| excess5>0 (vs market) | `beat sign` | 1207 (590/617) | 0.500 | 0.483..0.520 | 0.499 | 0.500 | 0.047 |
| r5>0 (E19 window) | `surprise_pct` | 1207 (652/555) | 0.533 | 0.496..0.571 | 0.022 | 0.500 | 0.047 |
| r5>0 (E19 window) | `surprise_z` | 1107 (605/502) | 0.531 | 0.495..0.567 | 0.040 | 0.500 | 0.049 |
| r5>0 (E19 window) | `beat sign` | 1207 (652/555) | 0.504 | 0.484..0.526 | 0.373 | 0.500 | 0.047 |
| r1>0 (reaction, diagnostic) | `surprise_pct` | 1207 (615/592) | 0.564 | 0.525..0.603 | <0.001 | 0.500 | 0.047 |
| r1>0 (reaction, diagnostic) | `surprise_z` | 1107 (566/541) | 0.565 | 0.523..0.604 | <0.001 | 0.500 | 0.049 |
| r1>0 (reaction, diagnostic) | `beat sign` | 1207 (615/592) | 0.521 | 0.497..0.544 | 0.017 | 0.500 | 0.047 |
| excess5>0 (LOO market) | `surprise_pct` | 1207 (590/617) | 0.508 | 0.476..0.540 | 0.306 | 0.500 | 0.047 |

The same table for the 7-ticker subset is in the consistency section. The executable target is the honest one: it enters at the t+1 close, after the reaction. The E19 window AUC is bound to be higher because it contains the announcement move the surprise predicts almost mechanically, and the `r1>0` row is the diagnostic that shows where the signal actually lives. If surprise predicts `r1>0` but not `post5>0`, the effect is an announcement-day effect, not a drift.

### Model dAUC (logistic regression, leave-one-year-out OOF)

`baseline` = mom_20 + vol_20; `+surprise` adds surprise_pct + surprise_z. dAUC = AUC(+surprise) - AUC(baseline) on the same OOF pool. The 95% CI is a ticker-block bootstrap of the paired delta and the p is one-sided against 200 shuffles of the surprise columns (the baseline predictions stay fixed).

| target | model | n | AUC baseline | AUC +surprise | dAUC | 95% CI (ticker) | perm p | null mean dAUC | MDE80 dAUC |
|---|---|---|---|---|---|---|---|---|---|
| post5>0 (executable) | LR | 1207 | 0.507 | 0.505 | -0.002 | -0.018..0.015 | 0.488 | -0.001 | 0.024 |
| r5>0 (E19 window) | LR | 1207 | 0.441 | 0.464 | 0.023 | 0.004..0.043 | 0.194 | 0.010 | 0.029 |

Compare with E19 (7 tickers): baseline AUC 0.396, +surprise 0.585, dAUC +0.189 (year-block CI +0.103..+0.245), permutation p=0.020, MDE dAUC ~0.104. In the universe arm the baseline is 0.441 and the +surprise model 0.464 - both still below chance, so the dAUC is again a difference of two weak models and should be read as such, not as a usable classifier.

## (b) PEAD: reaction -> continuation

| pair | n | Spearman | p |
|---|---|---|---|
| post5 vs reaction r1 | 1207 | +0.033 | 0.252 |
| post5 vs surprise_pct | 1207 | -0.012 | 0.677 |
| post5 vs reaction r1, given surprise_z | 1107 | +0.037 | 0.223 |

The prior 7-ticker arm found Spearman(post5, r1) = +0.180 (n=147, p=0.029).

Cells: `S+` = surprise > 0, `R+` = reaction > 0. Event and ticker-block bootstrap 95% CIs. `excess` subtracts the equal-weight market over the same entry/exit dates. The S+R+ row is the textbook long-only PEAD setup.

| cell | n | mean post5 | mean excess | median | hit | 95% CI (event) | 95% CI (ticker) |
|---|---|---|---|---|---|---|---|
| `S+R+` | 549 | +0.75% | +0.24% | +0.33% | 0.56 | +0.37%..+1.12% | +0.35%..+1.19% |
| `S+R-` | 504 | +0.55% | +0.12% | +0.37% | 0.56 | +0.16%..+0.94% | +0.15%..+0.91% |
| `S-R+` | 66 | +0.80% | +0.02% | +1.11% | 0.59 | -0.37%..+1.92% | -0.52%..+2.30% |
| `S-R-` | 88 | +0.61% | +0.03% | +0.45% | 0.53 | -0.45%..+1.69% | -0.37%..+1.59% |
| **all** | 1207 | +0.66% | +0.16% | +0.37% | 0.56 | +0.41%..+0.92% | +0.41%..+0.96% |

| S+R+ check | n | mean | excess | hit | p vs 0 (1-sided) | p vs random windows | random mean | MDE80 | |obs|/MDE |
|---|---|---|---|---|---|---|---|---|---|
| classic PEAD | 549 | +0.75% | +0.24% | 0.56 | <0.001 | 0.855 | +0.97% | 0.57% | 1.32 |

The random-window null draws, for each event, a same-ticker 5-session window within +/-30 calendar days of the real entry (1000 draws). Prior arm: S+R+ +1.23% (n=59), p=0.63 vs random windows, MDE 1.96%.

## (c) Long-short event portfolio (equal weight per event)

`gross` = mean of side x post5 with side = +1 for positive surprise, -1 for negative. `net30` charges 30 bps round trip on the pair, `net60` charges 30 bps on each leg. p vs 0 is the one-sided event-bootstrap p, p vs random the one-sided p against same-side random windows, p vs shuffle the two-sided p against shuffled signs.

| portfolio | n long/short | gross | net30 | net60 | sd | 95% CI (event) | 95% CI (ticker) | p vs 0 | p vs random | p vs shuffle | MDE80 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| LS surprise (pct sign) | 1053/154 | +0.48% | +0.18% | -0.12% | 4.72% | +0.22%..+0.76% | +0.27%..+0.72% | <0.001 | 0.612 | 0.222 | 0.38% |
| LS surprise (pct sign), excess | 1053/154 | +0.16% | -0.14% | -0.44% | 4.19% | -0.07%..+0.38% | -0.05%..+0.36% | 0.084 | 0.807 | 0.660 | 0.34% |
| LS surprise_z sign | 963/144 | +0.51% | +0.21% | -0.09% | 4.77% | +0.24%..+0.78% | +0.30%..+0.73% | 0.001 | 0.599 | 0.235 | 0.40% |

The book is not dollar-neutral (1053 long vs 154 short): the long leg averages +0.66%, the short leg +0.69%, dollar-neutral spread -0.03% vs the per-event mean +0.48%. The equal-weight market over the same windows averaged +0.47% on the long side and +0.67% on the short side, so part of the gross spread is market timing - the market-adjusted row is the honest one. Prior arm: LS gross +0.41% (n=147), p vs random 0.575.

## (d) MDE before vs after: what the larger sample buys

Normal approximation, two-sided 5% level, 80% power: MDE ~ 2.8 x SE, SE = sd/sqrt(n). `before` is the 7-ticker arm (n=147, 59 in the classic cell; per-trade sd from the prior report); `after` is this universe arm.

| quantity | n before | MDE before | n after | MDE after | shrink factor | observed after | |obs|/MDE after |
|---|---|---|---|---|---|---|---|
| post5, all events | 147 | 1.36% | 1207 | 0.38% | 3.58x | +0.66% | 1.74 |
| post5, S+R+ (classic) | 59 | 1.96% | 549 | 0.57% | 3.43x | +0.75% | 1.32 |
| LS surprise, gross | 147 | 1.35% | 1207 | 0.38% | 3.56x | +0.48% | 1.27 |
| LS surprise, excess | 147 | n/a | 1207 | 0.34% | n/a | +0.16% | 0.47 |

`n before` is the prior arm's own sample for that quantity (147 events, 59 in the classic cell). The excess long-short sd was not documented in the prior report, so its MDE before is n/a. The per-trade sd is assumed unchanged between arms (documented sd for the before column, this arm's sd for after).

Univariate AUC: MDE80 is 0.047 for the executable target (n=1207) vs 0.134 in the 7-ticker arm (Hanley-McNeil SE 0.048 at n=147). The 8.2x sample shrinks the AUC MDE by about 2.87x.

## (e) Consistency check: 7-ticker subset vs full universe

The subset arm re-runs exactly the original pipeline (same 7 tickers, same `data/interim/features_<T>_ml_ready.csv` closes, same event filter) so that its numbers can be compared with the published reports. It is a code-reproduction check, not an independent sample: 4 of the 7 (AMZN, META, NVDA, TSLA) are not constituents of the 52-name universe.

| metric | prior report | 7-ticker subset (this run) | 52-name universe |
|---|---|---|---|
| univariate AUC, r5>0 (E19) | 0.630 | 0.630 (n=147) | 0.533 (n=1207) |
| Spearman(post5, r1) | +0.180 | +0.180 (n=147) | +0.033 (n=1207) |
| classic S+R+ mean | +1.23% | +1.23% (n=59) | +0.75% (n=549) |
| LS surprise gross | +0.41% | +0.41% (n=147) | +0.48% (n=1207) |

The prior-report column is what the E19/E20 documents state; the subset column is this script's reproduction. Agreement to the third decimal means the estimators are the same, so the universe column differs only by sample.

Per-ticker Spearman(surprise_pct, post5) in the subset arm, with the same ticker's value in the universe arm where it exists:

| ticker | subset n | subset rho | in 52 universe? | universe n | universe rho |
|---|---|---|---|---|---|
| AAPL | 21 | +0.284 | yes | 24 | 0.270 |
| AMZN | 21 | -0.108 | no | 0 | n/a |
| GOOGL | 21 | +0.103 | yes | 24 | 0.247 |
| META | 21 | +0.322 | no | 0 | n/a |
| MSFT | 21 | -0.047 | yes | 24 | 0.037 |
| NVDA | 21 | +0.240 | no | 0 | n/a |
| TSLA | 21 | -0.119 | no | 0 | n/a |

Sign agreement: subset 4/7 tickers positive, universe 26/52.

## Robustness: window definition and horizon

| variant | n | Spearman(post, r1) | p | LS surprise gross | classic cell mean | n classic |
|---|---|---|---|---|---|---|
| primary: t+1 -> t+6 (5 sessions) | 1207 | +0.033 | 0.252 | +0.48% | +0.75% | 549 |
| late entry: t+2 -> t+6 (4 sessions) | 1207 | +0.040 | 0.166 | +0.37% | +0.71% | 549 |
| long horizon: t+1 -> t+11 (10 sessions) | 1206 | +0.032 | 0.274 | +0.82% | +1.14% | 549 |

The 10-session row is the PEAD horizon check: if the drift is slow, a longer window should show it more clearly than the 5-session one. The late-entry row drops one more session from the executable window.

## Verdict and limits

**SURPRISE ATTENUATED (E19 WINDOW ONLY); NO EXECUTABLE DRIFT.** Does the surprise effect confirm with ~8x events? The executable-target AUC is 0.491 (p=0.702), the E19-window AUC is 0.533 (p=0.022) and the model dAUC is -0.002 (p=0.488). Does any executable drift appear? The classic cell is +0.75% (p=0.855 vs random windows, MDE 0.57%) and the long-short is +0.48% gross / -0.12% net (p=0.612 vs random windows, MDE 0.38%).

Honest reading: a larger sample makes the *reaction* effect easier to confirm but does not turn the executable window into an edge. The surprise effect is only nominally present in the E19 window (which contains the announcement move), and even there it is much smaller than originally reported: the 7-ticker AUC was 0.630 with SE 0.048, the universe estimate is 0.533 with SE 0.017. The well-powered estimate is the second one: the original was either an upward fluctuation or a mega-cap-tech specific effect, and in neither case does it replicate at its reported size. In the executable window the surprise adds nothing (AUC below 0.5, model dAUC -0.002, both p > 0.4).

Limits:

1. **Survivorship bias (dominant).** The universe is today's constituents; delisted and acquired names are missing. Levels are optimistic and the event sample is conditioned on survival.
2. **Earnings coverage window.** `earnings_dates` only reaches back to about 2021, so despite 2010+ prices all events are 2021-2026 - one bull-heavy span with clustered earnings seasons.
3. **Release timing.** `t` is the first session on/after the release date; release time of day is not in the data, so for before-open releases the reaction partly lands on `t` and the post window starts a day late. The T+1 entry is deliberately conservative.
4. **Five-session window.** PEAD is a slow drift; the 10-session robustness row is the only horizon check.
5. **Correlated events.** Same-season events across 52 tickers are strongly cross-correlated (common market shocks). The ticker-block bootstrap handles between-ticker correlation but not common-time shocks, so the CIs can still be optimistic.
6. **Costs and shorting.** 30 bps per leg is an assumption; the short leg ignores borrow and squeeze risk, so the long-short numbers are an upper bound.
7. **Market proxy.** The equal-weight universe is endogenous (the event ticker is 1/52 of it in the universe arm); the market-relative results are a diagnostic, and the leave-one-out market is reported as a robustness row.
8. **Surprise scale.** `Surprise(%)` divides by |estimate| and is unstable near zero; `surprise_z` mitigates it but is undefined for the first two events per ticker.
9. **Multiple tests.** Many targets, cells and portfolios are compared without a multiple-testing correction; p-values are descriptive.

## Reproducibility

```bash
uv run --with lxml python docs/research/earnings_surprise_universe_ab.py
# cached rerun (no network, no lxml):
uv run python docs/research/earnings_surprise_universe_ab.py
```

Runtime: 180.2s. All seeds fixed (SEED=42).
