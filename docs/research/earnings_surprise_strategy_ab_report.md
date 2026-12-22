# Earnings-surprise strategy A/B: can the EPS-surprise signal be monetised?

> **Experiment only.** Script: `docs/research/earnings_surprise_strategy_ab.py`. Nothing here is wired into production and no production file is touched.

## Headline verdict

**NO DETECTABLE TRADEABLE EDGE** - long/cash on the EPS-surprise signal, entered at the close of `t+1` and held five sessions with 30 bps round-trip costs, is not distinguishable from random entries. The best rule (`Z>0`) nets +0.16% per trade (95% CI -0.85%..+1.18%), while random 5-session entries near the same dates average +0.40% (one-sided p = 0.70). The surprise *signal* is real in the E19 sense - it predicts the announcement reaction: Spearman(surprise, `t->t+1`) = +0.247 and mean `t->t+1` return is +1.29% after positive `surprise_z` vs -2.90% after negative - but that reaction happens before a T+1 close entry can act. Entering at the close of `t` itself (not executable without release-time-of-day data) gives +1.59% net for `Z>0` vs +0.16% executable. With 147 events the minimum detectable edge is about +1.36% per trade, several times any observed net mean.

## Data and design

Same event set as E19: `data/raw/earnings_surprise.csv` filtered to past events with both EPS values, one per ticker per 30 calendar days, with a full price window. **147 events**, 7 tickers, 2021..2026 (6 LOYO blocks), prices from `data/interim/features_<T>_ml_ready.csv` (close only).

| item | choice |
|---|---|
| event session `t` | first trading session on/after the EPS release date |
| entry | close of `t+1` (T+1: release time of day is unknown, so `t` close could be look-ahead) |
| exit | close of `t+6`: exactly 5 full sessions held (`t+2..t+6`) |
| costs | 15 bps per side = 30 bps round trip, subtracted per trade |
| allocation | 1 unit per event, cash otherwise (equal capital per event) |
| model rule | E19 LR (mom_20, vol_20, surprise_pct, surprise_z), LOYO OOF, p > 0.55 |
| random null | same ticker, +/-30 calendar days around each real entry, matched count, 1000 draws |
| bootstrap | 2000 event resamples; ticker-block resample as a robustness check |

News sentiment is not used here: the model rule is exactly the E19 LR on price + surprise features. The OOF probability reproduces E19's `+surprise` AUC: **0.585** (E19 reported 0.585).

| rule | trades | share | definition |
|---|---|---|---|
| `ALL` | 147 | 100% | long every earnings event |
| `Z>0` | 108 | 73% | long when standardised surprise > 0 (needs 2 prior surprises) |
| `Z>0.5` | 58 | 39% | long when standardised surprise > +0.5 |
| `P>0.55` | 58 | 39% | long when the E19 LR OOF probability > 0.55 |

`surprise_z` is undefined for the first two events of each ticker (14 events); those events are cash under the z-rules and get a median-imputed feature in the model rule.

## Headline strategy table (executable: close t+1 -> close t+6, net of 30 bps)

| rule | n | hit | gross/trade | **net/trade** | net 95% CI (event boot) | net 95% CI (ticker block) | ann. net (deployed) | Sharpe-ish | worst | total net |
|---|---|---|---|---|---|---|---|---|---|---|
| `ALL` | 147 | 0.48 | +0.15% | **-0.15%** | -1.08%..+0.79% | -0.92%..+0.83% | -7.5% | -0.18 | -22.5% | -21.9% |
| `Z>0` | 108 | 0.49 | +0.46% | **+0.16%** | -0.85%..+1.18% | -0.57%..+1.23% | +8.0% | 0.21 | -13.3% | +17.1% |
| `Z>0.5` | 58 | 0.52 | +0.22% | **-0.08%** | -1.39%..+1.19% | -0.90%..+1.13% | -4.1% | -0.11 | -13.3% | -4.7% |
| `P>0.55` | 58 | 0.53 | +0.26% | **-0.04%** | -1.49%..+1.32% | -1.02%..+1.00% | -2.1% | -0.05 | -13.3% | -2.4% |

`ann. net (deployed)` = mean net per trade x 252/5, i.e. the return on capital *while it is deployed*, assuming continuous redeployment. It is not a portfolio return: events are sparse. `Sharpe-ish` = mean/sd x sqrt(252/5) per trade. `total net` sums equal-capital trades (1 unit each).

## Is it better than random entries?

Each real trade is replaced by a random 5-session entry on the same ticker within +/-30 calendar days, keeping the count (and the cost). One-sided p tests whether the strategy mean exceeds the random mean; the two-sided p is centred on the null mean. The last column draws random subsets of the same size from all 147 event trades.

| rule | observed net | random null mean | null sd | p (one-sided) | p (two-sided) | p vs all-event subsets |
|---|---|---|---|---|---|---|
| `ALL` | -0.15% | +0.24% | 0.45% | 0.810 | 0.398 | 0.998 |
| `Z>0` | +0.16% | +0.40% | 0.48% | 0.701 | 0.601 | 0.145 |
| `Z>0.5` | -0.08% | +0.63% | 0.68% | 0.851 | 0.303 | 0.448 |
| `P>0.55` | -0.04% | +0.45% | 0.74% | 0.743 | 0.510 | 0.436 |

None of the rules clears p < 0.10 against random entries; the random null is even *higher* than the observed net for every rule, i.e. these 5-day post-event windows were slightly worse than random nearby windows in this sample. No multiple-testing correction is applied, so even a nominal p would have to be read with care.

## Per year (n trades / mean net per trade)

| year | `ALL` | `Z>0` | `Z>0.5` | `P>0.55` |
|---|---|---|---|---|
| 2021 | 28 / +1.51% | 13 / +3.75% | 10 / +2.42% | 14 / +1.26% |
| 2022 | 28 / -1.49% | 17 / -1.04% | 8 / -1.09% | 12 / -0.38% |
| 2023 | 28 / +0.11% | 22 / +1.65% | 10 / +0.43% | 7 / +1.87% |
| 2024 | 28 / +0.78% | 25 / +0.03% | 12 / -0.47% | 9 / -0.93% |
| 2025 | 28 / -0.57% | 24 / -0.83% | 13 / -0.05% | 13 / +0.00% |
| 2026 | 7 / -4.43% | 7 / -4.43% | 5 / -3.64% | 3 / -6.72% |
| **pooled** | **147 / -0.15%** | **108 / +0.16%** | **58 / -0.08%** | **58 / -0.04%** |

2026 is a partial year (7 events, all early 2026): the price data ends 2026-03-25, so later 2026 releases are excluded by the price filter.

## Buy & hold comparison

Buy and hold each ticker over its own event span (first entry to last exit):

| ticker | span | total | CAGR |
|---|---|---|---|
| AAPL | 2021-01-28..2026-02-06 | +108.41% | +15.79% |
| AMZN | 2021-02-03..2026-02-13 | +20.02% | +3.71% |
| GOOGL | 2021-02-03..2026-02-12 | +202.43% | +24.73% |
| META | 2021-01-28..2026-02-05 | +154.68% | +20.54% |
| MSFT | 2021-01-27..2026-02-05 | +76.16% | +11.97% |
| NVDA | 2021-02-25..2026-03-05 | +1281.59% | +69.00% |
| TSLA | 2021-01-28..2026-02-05 | +42.64% | +7.35% |
| **equal-weight pooled** | | **+269.42%** | **+29.82%** |

Calendar-time portfolio over the same span (2021-01-27..2026-03-05), equal-weight and daily rebalanced, 7 sleeves of 1/7 capital each, cash when a sleeve has no event:

| portfolio | exposure | CAGR | ann vol | Sharpe | max DD | total |
|---|---|---|---|---|---|---|
| `ALL` | 8% | -0.79% | 5.85% | -0.11 | -12.2% | -3.94% |
| `Z>0` | 6% | +0.39% | 4.36% | 0.11 | -10.1% | +2.02% |
| `Z>0.5` | 3% | -0.15% | 2.80% | -0.04 | -5.7% | -0.77% |
| `P>0.55` | 3% | -0.09% | 2.96% | -0.02 | -6.2% | -0.47% |
| buy & hold | 100% | +24.71% | 29.97% | 0.89 | -49.4% | +207.52% |

The strategy sleeves are in the market only a few percent of the time each, so the calendar-time returns are tiny next to buy & hold: the per-trade edge (if any) would have to be enormous to compensate for the idle capital.

## Where the edge actually is: entry timing

Mean returns by group over the same events, decomposing the E19 window:

| group | n | `t -> t+1` (reaction) | `t+1 -> t+6` (executable) | `t -> t+5` (E19 window) |
|---|---|---|---|---|
| ALL | 147 | +0.38% | +0.15% | +0.77% |
| Z>0 | 108 | +1.29% | +0.46% | +1.89% |
| Z>0.5 | 58 | +2.19% | +0.22% | +2.63% |
| P>0.55 | 58 | +2.17% | +0.26% | +2.77% |
| Z<0 | 25 | -2.90% | -0.84% | -2.78% |
| MISS (surprise <= 0) | 26 | -2.92% | -0.74% | -2.71% |

Spearman(surprise_pct, `t->t+1`) = **+0.247**, Spearman(surprise_pct, `t+1->t+6`) = +0.054, Spearman(surprise_pct, `t->t+5`) = +0.221. The surprise predicts the announcement reaction almost entirely; the post-entry drift it also predicts (E19) is small relative to costs.

Same rules, two entry timings (close of `t` is **not executable** without knowing whether the release was before open or after close):

| rule | n | net at close `t` (not executable) | net at close `t+1` (executable) | gap |
|---|---|---|---|---|
| `ALL` | 147 | +0.47% | -0.15% | +0.62% |
| `Z>0` | 108 | +1.59% | +0.16% | +1.43% |
| `Z>0.5` | 58 | +2.33% | -0.08% | +2.41% |
| `P>0.55` | 58 | +2.47% | -0.04% | +2.51% |

The gap is the announcement-day move the T+1 discipline deliberately gives up to avoid look-ahead. It is larger than any plausible edge, which is the whole result of this arm.

## Reverse diagnostic: short/cash after negative surprise

Not a strategy (no borrow costs, no short modelling): it quantifies what the long-only asymmetry leaves on the table. `long net` is the executable 5-session long return; `short net` is its mirror minus the same round-trip cost.

| group | n | mean 5d gross | long net | short net | short hit | worst long |
|---|---|---|---|---|---|---|
| Z>0 | 108 | +0.46% | +0.16% | -0.76% | 0.41 | -13.3% |
| Z<0 | 25 | -0.84% | -1.14% | +0.54% | 0.52 | -22.5% |
| ALL | 147 | +0.15% | -0.15% | -0.45% | 0.44 | -22.5% |
| MISS (surprise <= 0) | 26 | -0.74% | -1.04% | +0.44% | 0.50 | -22.5% |

Negative surprises drift -0.84% over the five sessions after T+1 entry (n=25), so the short leg would have averaged +0.54% net versus +0.16% for the long leg. The asymmetry is real in sign but rests on ~25 events and the same announcement-day confound; it does not make the long-only rules profitable.

## What could this have detected? (MDE)

Normal approximation, two-sided 5% level, 80% power: MDE ~ 2.8 x SE, SE = sd/sqrt(n) of the per-trade net return. `|obs|/MDE` < 1 means the observed effect is below what the sample can resolve.

| rule | n | sd/trade | SE | MDE80/trade | MDE80 annualised | observed net | |obs|/MDE |
|---|---|---|---|---|---|---|---|
| `ALL` | 147 | 5.87% | 0.48% | 1.36% | 68% | -0.15% | 0.11 |
| `Z>0` | 108 | 5.45% | 0.52% | 1.47% | 74% | +0.16% | 0.11 |
| `Z>0.5` | 58 | 5.28% | 0.69% | 1.94% | 98% | -0.08% | 0.04 |
| `P>0.55` | 58 | 5.59% | 0.73% | 2.05% | 104% | -0.04% | 0.02 |

With 147 events and a per-trade sd of about 5.87%, only an edge of roughly 1.36% per trade (about 68% annualised on deployed capital) would be detectable. A PEAD-scale edge of a few tenths of a percent per trade is far below that bar, so a null here cannot rule out a small edge - it only rules out a large one. The brief anticipated ~73 longs; the actual rules select 108 (`Z>0`), 58 (`Z>0.5`) and 58 (`P>0.55`) trades because EPS surprises are heavily skewed positive and the model inherits that skew.

## Verdict and limits

**NO DETECTABLE TRADEABLE EDGE.** The EPS surprise predicts the *announcement reaction* (`t->t+1`, Spearman +0.247) and, weakly, the following five days in the E19 window, but a long/cash strategy that can only act at the close of `t+1` and pays 30 bps round trip does not beat random entries. Zero sits inside every rule's bootstrap CI of the net mean and every rule is below its random-entry null. The optimistic close-`t` entry would look profitable, which is exactly the look-ahead risk the T+1 discipline removes.

Limits:

1. **Small n.** 147 events, 25-108 trades per rule. Per-trade sd ~5.9% gives an MDE of several percent per trade: only a very large edge is detectable.
2. **Entry timing is the binding constraint.** Release time of day is not in the cached data; a before-open release would allow part of the reaction. The close-`t` row is an upper bound, not an implementable result.
3. **Model/strategy mismatch.** The E19 LR is trained on `t -> t+5` direction, while the trade is `t+1 -> t+6`: the target includes the reaction day the trade cannot capture. That is deliberate (it is the E19 signal), but it flatters the signal relative to the trade.
4. **Costs.** 30 bps round trip is an assumption for liquid mega-caps; slippage around earnings can be worse. Shorting is not modelled (borrow, squeeze risk) - the reverse diagnostic is descriptive only.
5. **One sample.** 7 mega-cap tech names, 2021-2026, one bull-heavy span. Same-week events across tickers are correlated; the ticker-block bootstrap is coarse with 7 blocks and may still be optimistic.
6. **Surprise scale.** yfinance `Surprise(%)` divides by |estimate| and is unstable near zero; `surprise_z` mitigates it but is undefined for the first two events per ticker.
7. **Multiple rules.** Four rules plus diagnostics were compared without a multiple-testing correction; the p-values are descriptive.

## Reproducibility

```bash
uv run python docs/research/earnings_surprise_strategy_ab.py
```

Runtime: 0.8s. Generated by the script above; all seeds fixed.
