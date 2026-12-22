# Triple-barrier labeling A/B on the canonical walk-forward

> Experiment only. The current label is `r_5d > +2%` (endpoint, no stop, no path awareness); triple-barrier labeling (Lopez de Prado) had never been tested here. This report compares four label arms on identical folds with a shared money engine, plus the barrier exit policy itself. No production code was changed.

## Question and pre-stated bar

Does a path-aware (triple-barrier) label make more money than the endpoint label under the same 0.6/0.4 probability band, and does the barrier exit beat the time exit? Bar, stated before the run: a TB variant is a candidate only if its net per fold beats `base` band by **>= +50 bps AND paired t >= 2 AND >= 4/7 tickers with positive mean delta**.

Five TB comparisons are run (3 labels x band + 2 barrier policies), so a single `t >= 2` is weak evidence under multiple testing; the ticker count is the stricter read.

## Method (exact)

- Data: `data/interim/features_*_ml_ready.csv`, 36 contract features (`inversion.models.constants.available_feature_cols`).
- Folds: rolling train=500, test=63, step=63, **embargo=5** (>= 5-day label horizon), capped at **16 folds per ticker**. One split loop, four models per fold, so the folds are identical across arms by construction.
- Folds run: AAPL 16, AMZN 16, GOOGL 16, META 16, MSFT 16, NVDA 16, TSLA 16.
- Model per arm and fold: `RandomForestClassifier(100, class_weight='balanced')`, seed 42, refit from scratch. Features are raw (trees are scale-invariant).
- Entry price = close t; path = high/low of rows t+1..t+5. Tie-break when both barriers touch in the same bar: **the lower (stop) wins** (conservative, applied to both TB arms). Barrier fills are at the barrier price: no gap slippage beyond the 15 bps cost, which is optimistic on gap-downs.

### Label arms

| arm | label rule |
|---|---|
| `base` | r_5d > +2% (endpoint, current label) |
| `tb_sym` | +2% upper / -2% lower / 5d time |
| `tb_asym` | +2% upper / -1% lower / 5d time |
| `tb_time_only` | r_5d > 0 at the 5d time barrier |

### Money engines (same for every arm)

1. **band** (all arms): daily hysteresis band on the arm's own OOF probability (enter p >= 0.60, exit p <= 0.40, else hold; flat at fold start), converted into non-overlapping 5-day long trades (a trade opens at close t when the band is long and no trade is open, exits at close t+5), **2 sides per round trip at 15 bps/side**. Same convention as `target_engineering_ab.simulate_trades_5d`. The label threshold is never used in the money leg: every arm trades the same real forward returns.
2. **barrier** (TB arms with a stop/target): exactly the same entries (same band, same 5-day slots), but the exit is the arm's own barrier -- first stop/target touch within 5 rows, otherwise the time exit. Entries are identical to the band engine, so this isolates the exit rule.

## Label base rates and path composition

| ticker | rows | P(base) | P(tb_sym) | P(tb_asym) | P(tb_time_only) |
|---|---|---|---|---|---|
| AAPL | 4434 | 0.346 | 0.480 | 0.373 | 0.571 |
| AMZN | 4433 | 0.343 | 0.478 | 0.360 | 0.555 |
| GOOGL | 4434 | 0.319 | 0.462 | 0.360 | 0.567 |
| META | 3079 | 0.348 | 0.480 | 0.358 | 0.563 |
| MSFT | 4434 | 0.295 | 0.465 | 0.355 | 0.574 |
| NVDA | 4434 | 0.414 | 0.490 | 0.355 | 0.567 |
| TSLA | 3556 | 0.422 | 0.489 | 0.343 | 0.538 |
| **pooled** | 28804 | 0.353 | 0.477 | 0.358 | 0.563 |

Base rates differ by construction -- `tb_sym` maps every timeout to 0 and `tb_asym` has a tighter stop -- so the balanced RF probabilities live on different scales and the fixed 0.6/0.4 band fires differently per arm. That is part of what is measured, not a bug hidden: cash fraction is reported.

| arm | upper first | lower (stop) | timeout | mean hold (days) | AUC mean | AUC folds |
|---|---|---|---|---|---|---|
| `base` | — | — | — | 5.00 (time) | 0.5878 | 112 |
| `tb_sym` | 0.478 | 0.441 | 0.081 | 2.12 | 0.5623 | 112 |
| `tb_asym` | 0.358 | 0.615 | 0.028 | 1.60 | 0.5279 | 112 |
| `tb_time_only` | — | — | — | 5.00 (time) | 0.5781 | 112 |

AUC is on each arm's **own** label, so it measures how learnable that label is -- it is not comparable across arms (different events). Money is the verdict metric.

## Reproduction of the canonical base arm

The base arm (same data prep, folds, RF and target) is compared fold by fold against `scripts/walk_forward_canonical.run_walk_forward_for_frame` on the same ticker and fold cap.

| check | max abs diff | folds | verdict |
|---|---|---|---|
| test span (start/end index) | 0.000000 | 7 | OK |
| accuracy | 0.000000 | 112 | OK |
| AUC | 0.000000 | 112 | OK |
| strategy net | 0.000000 | 112 | OK |
| cost | 0.000000 | 112 | OK |
| position changes | 0.000000 | 112 | OK |

Fold spans, accuracy, AUC, canonical net, cost and position changes must all match exactly; `test span` is checked as equality of the start/end timestamps.

## Headline: band engine and barrier policy (pooled over folds)

| variant | net mean/fold | std | worst fold | median | Δ vs base | paired t (p) | tickers Δ>0 | trades/fold | cash frac | avg hold |
|---|---|---|---|---|---|---|---|---|---|---|
| `base_band` | 0.0137 | 0.0661 | -0.1998 | 0.0000 | — | — | — | 1.63 | 0.872 | 5.00 |
| `tb_sym_band` | 0.0273 | 0.0960 | -0.2182 | 0.0039 | +135 bps | 1.61 (0.1108) | 5/7 | 4.88 | 0.624 | 5.00 |
| `tb_asym_band` | 0.0090 | 0.0339 | -0.0785 | 0.0000 | -47 bps | -0.80 (0.4258) | 4/7 | 1.12 | 0.912 | 5.00 |
| `tb_time_only_band` | 0.0263 | 0.1066 | -0.2680 | 0.0397 | +126 bps | 1.36 (0.1759) | 5/7 | 7.24 | 0.442 | 5.00 |
| `tb_sym_barrier` | -0.0082 | 0.0412 | -0.1330 | 0.0000 | -219 bps | -3.11 (0.0023) | 1/7 | 4.88 | 0.833 | 2.22 |
| `tb_asym_barrier` | -0.0001 | 0.0119 | -0.0440 | 0.0000 | -138 bps | -2.24 (0.0273) | 1/7 | 1.12 | 0.972 | 1.47 |

Net per fold sums the non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash), 2 x 15 bps per round trip. Δ is the mean paired per-fold difference (variant − base band) on the same folds; the paired t treats folds as independent, but folds overlap in time across tickers and the 5-day labels overlap, so it is optimistic. The ticker count is stricter.

Note that `tickers Δ>0` can disagree in sign with the pooled Δ: the pooled mean is dominated by the largest per-fold moves (a handful of volatile tickers), while the ticker count weights each ticker once.

## Per-ticker net mean per fold

| ticker | base_band | tb_sym_band | tb_asym_band | tb_time_only_band | tb_sym_barrier | tb_asym_barrier |
|---|---|---|---|---|---|---|
| AAPL | 0.0223 | 0.0210 | 0.0128 | 0.0155 | -0.0175 | 0.0028 |
| AMZN | 0.0062 | 0.0466 | 0.0065 | 0.0087 | -0.0019 | -0.0006 |
| GOOGL | 0.0006 | 0.0167 | 0.0054 | 0.0381 | 0.0020 | -0.0006 |
| META | 0.0178 | 0.0247 | 0.0212 | 0.0168 | -0.0053 | 0.0015 |
| MSFT | 0.0062 | 0.0149 | 0.0085 | 0.0212 | -0.0010 | 0.0002 |
| NVDA | -0.0032 | 0.0360 | -0.0059 | 0.0238 | -0.0270 | -0.0001 |
| TSLA | 0.0461 | 0.0309 | 0.0144 | 0.0600 | -0.0067 | -0.0039 |

## Exit rule: barrier vs time exit (same label, same entries)

| arm | band net mean | barrier net mean | Δ (barrier − band) | paired t | tickers Δ>0 | band hold | barrier hold |
|---|---|---|---|---|---|---|---|
| `tb_sym` | 0.0273 | -0.0082 | -355 bps | -4.17 | 0/7 | 5.00 | 2.22 |
| `tb_asym` | 0.0090 | -0.0001 | -91 bps | -2.81 | 1/7 | 5.00 | 1.47 |

## Verdict vs the pre-stated bar

| comparison | Δ/fold | >= +50 bps | paired t | >= 2 | tickers Δ>0 | >= 4/7 | verdict |
|---|---|---|---|---|---|---|---|
| `tb_sym_band` | +135 bps | yes | 1.61 | no | 5/7 | yes | **FAIL** |
| `tb_asym_band` | -47 bps | no | -0.80 | no | 4/7 | yes | **FAIL** |
| `tb_time_only_band` | +126 bps | yes | 1.36 | no | 5/7 | yes | **FAIL** |
| `tb_sym_barrier` | -219 bps | no | -3.11 | no | 1/7 | no | **FAIL** |
| `tb_asym_barrier` | -138 bps | no | -2.24 | no | 1/7 | no | **FAIL** |

- Best TB variant by mean delta: `tb_sym_band` at +135 bps/fold (t = 1.61, 5/7 tickers positive). Base band is 0.0137/fold.
- Exit rule on `tb_sym`: barrier − band = -355 bps/fold (paired t = -4.17).
- Exit rule on `tb_asym`: barrier − band = -91 bps/fold (paired t = -2.81).

**No TB variant clears the pre-stated bar.** On this evidence, replacing the endpoint label with a triple-barrier label is not justified by the money it makes under the same band, and the barrier exit does not pay for itself either. This does not prove TB labeling is useless -- it proves that on these 7 tickers, 16 folds and this fixed band, it did not beat the base label by the bar set before the run -- and no threshold or variant is promoted post hoc from the grid.

- The clearest result is the **exit policy**: on both TB arms the barrier exit loses to the plain time exit with a paired t below -2 and at most 1/7 tickers positive. Capping the upside at +2% while taking the full stop (and paying 2 sides either way) is worse than holding the 5-day horizon on this signal -- the stop realizes losses that the 5-day drift often absorbs.
- **Exposure vs ranking**: the TB band arms do not rank better -- their own-label AUC is 0.5623 / 0.5279 / 0.5781 vs base 0.5878 -- but they trade differently: cash fraction 0.8723 (base) vs 0.6243 / 0.9117 / 0.4419. Part of any net difference is how often the fixed band fires, not label quality.
- Honest read: the best band arms are `tb_sym_band` (+135 bps/fold, t = 1.61, 5/7 tickers positive) and `tb_time_only_band` (+126 bps/fold, t = 1.36, 5/7). That is *suggestive*, not proven: both miss the pre-stated t >= 2 bar, and the best arm's std / worst fold (0.0960 / -0.2182) are not better than base (0.0661 / -0.1998). Nothing here is promoted.

## Runtime and limits

- 115.1s for 112 ticker-folds x 4 arms (+1 canonical reproduction pass), RF100 on 36 features, seed 42, max_folds=16.
- Limits: 7 tickers / 16 folds is a small sample; folds overlap in time across tickers; 5-day labels overlap; barrier fills at the barrier price ignore gap slippage; the band is not recalibrated per arm; and the prepared frame drops the last 5 rows (future unknown), which the fold cap never reaches.

## Reproduce

```bash
uv run python docs/research/triple_barrier_ab.py
```
