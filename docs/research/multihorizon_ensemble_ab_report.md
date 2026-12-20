# Multihorizon probability ensemble A/B on canonical WF folds

> **Real data** from `data/interim/features_*_ml_ready.csv`, canonical walk-forward folds (train=500, test=63, step=63), RF(100, `class_weight='balanced'`), seed 42. Experiment only: no production code changed, no model promoted.

## Protocol

- Same 36 contract features (`available_feature_cols`) and the same canonical fold geometry as `scripts/walk_forward_canonical.py`; `--max-folds` is the canonical tail truncation (16 folds per ticker here; the full set is 398 folds).
- Components: `p3` = r_3d > +2% (embargo 5, canonical because 5 >= 3), `p5` = r_5d > +2% (production label, embargo 5), `p10` = r_10d > +2% (**embargo 10 = its horizon**, the framework's own `embargo >= horizon` rule), `pcost` = r_5d > +0.3% (cost-aware, embargo 5). Each fold table is checked with `validate_no_lookahead(min_embargo=embargo)`.
- **Ensemble purge rule**: a component contributes its OOF probability at date t only from a fold whose test window contains t, i.e. from a model whose train end is at least `embargo` rows earlier. `p10`'s test windows start 5 rows later than the 5d ones (embargo 10 vs 5); its OOF series is contiguous across folds, so for fold i>0 the first 5 dates come from fold i-1's `p10` model (train end 68+ rows before them). Only fold 0's first 5 dates have no `p10`: the ensemble averages 2 components there and the coverage column reports it (nothing is filled silently).
- All arms are evaluated on the **same canonical base-5d fold spans**, so the paired t vs `base_5d` is fold-paired.
- Cost per side = 0.0015 (15 bps): 0.1% commission + 0.05% slippage (`inversion/trading/viabilidad.py` convention).
- Money engine (identical for every arm): canonical hysteresis band (enter p>=0.60, exit p<=0.40, else hold; state starts flat per fold) on the arm's probability, turned into non-overlapping 5-day long trades (entry at close t, exit at close t+5, 2 sides per round trip). Every arm trades the same realized forward 5-day returns; no arm's label threshold is used in the money leg.
- AUC: every arm scored against the **same canonical 5d label** (r_5d > 2%), so it is comparable across arms. Paired t vs base on (ticker, fold); p is two-sided (scipy t distribution).
- **Pre-stated bar**: an ensemble is a candidate only if net delta >= +50 bps/fold AND paired t >= 2 vs `base_5d`.

## Component labels

| component | definition | embargo | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | pooled |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `p3` | r_3d > +2% (embargo 5, canonical: 5 >= 3) | 5 | 0.2651 | 0.2852 | 0.2507 | 0.2824 | 0.2137 | 0.3505 | 0.3679 | 0.2858 |
| `p5` | r_5d > +2% (production label, embargo 5) | 5 | 0.3457 | 0.3431 | 0.3187 | 0.3478 | 0.2952 | 0.4136 | 0.4218 | 0.3535 |
| `p10` | r_10d > +2% (embargo 10 = horizon, leak-free) | 10 | 0.4448 | 0.4322 | 0.4066 | 0.4401 | 0.3940 | 0.4791 | 0.4759 | 0.4378 |
| `pcost` | r_5d > +0.3% (cost-aware 5d, embargo 5) | 5 | 0.5383 | 0.5256 | 0.5311 | 0.5265 | 0.5268 | 0.5417 | 0.5180 | 0.5302 |

Base rate = share of positive labels. Each component is trained on its own event; the ensemble averages probabilities.

## Fold alignment and component coverage

| ticker | base folds | p10 folds | mean components/date (ens_3_5_10) | mean components/date (ens_5_10) | mean components/date (ens_5_cost) |
|---|---:|---:|---:|---:|---:|
| AAPL | 16 | 16 | 2.995 | 1.995 | 2.000 |
| AMZN | 16 | 16 | 2.995 | 1.995 | 2.000 |
| GOOGL | 16 | 16 | 2.995 | 1.995 | 2.000 |
| META | 16 | 16 | 2.995 | 1.995 | 2.000 |
| MSFT | 16 | 16 | 2.995 | 1.995 | 2.000 |
| NVDA | 16 | 16 | 2.995 | 1.995 | 2.000 |
| TSLA | 16 | 16 | 2.995 | 1.995 | 2.000 |

`p10` runs 5 rows later than the base fold (embargo 10 vs 5); the coverage columns show the ensemble never uses a component outside its purged OOF window.

## Reproduction check: `base_5d` vs published canonical report

The published per-fold table is parsed from `reports/walk_forward_canonical.md` and compared fold by fold. Same folds, model and data snapshot, so a near-zero max diff is expected.

| ticker | folds compared | max \|Δ accuracy\| | max \|Δ AUC\| | max \|Δ canonical net\| | max \|Δ B&H\| |
|---|---:|---:|---:|---:|---:|
| AAPL | 16 | 0.000044 | 0.000050 | 0.000044 | 0.000049 |
| AMZN | 16 | 0.000048 | 0.000048 | 0.000043 | 0.000049 |
| GOOGL | 16 | 0.000049 | 0.000048 | 0.000046 | 0.000049 |
| META | 16 | 0.000048 | 0.000046 | 0.000037 | 0.000050 |
| MSFT | 16 | 0.000049 | 0.000050 | 0.000044 | 0.000044 |
| NVDA | 16 | 0.000049 | 0.000049 | 0.000047 | 0.000049 |
| TSLA | 16 | 0.000048 | 0.000049 | 0.000048 | 0.000050 |

Overall max |Δ canonical net| = 0.000048, max |Δ accuracy| = 0.000049 (published values are rounded to 4 decimals, so <1e-4 is exact reproduction).

## Headline: money per pre-registered arm (pooled over ticker-folds, equal weight per fold)

Folds per arm: 112 (7 tickers x up to 16 folds). Buy & hold reference over the same test spans: mean/fold 0.0607, std 0.1508, worst -0.2654. Cash = 0.

| arm | AUC (5d label) | net 5d mean/fold | std | worst fold | median | trades total | trades/fold | cash frac | cost/fold | Δ net vs base | paired t | p | win % | tickers better | folds with trades |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_5d` | 0.5878 (112) | 0.0137 | 0.0661 | -0.1998 | 0.0000 | 183 | 1.63 | 0.872 | 0.0049 | — (base) | — | — | — | — | 47/112 |
| `ens_3_5_10` | 0.5948 (112) | 0.0103 | 0.0513 | -0.1988 | 0.0000 | 136 | 1.21 | 0.905 | 0.0036 | -0.0034 | -0.60 | 0.5496 | 17.9% | 2/7 | 29/112 |
| `ens_5_10` | 0.5919 (112) | 0.0105 | 0.0545 | -0.2167 | 0.0000 | 214 | 1.91 | 0.853 | 0.0057 | -0.0032 | -0.61 | 0.5424 | 21.4% | 3/7 | 41/112 |
| `ens_5_cost` | 0.5987 (112) | 0.0128 | 0.0749 | -0.2847 | 0.0000 | 343 | 3.06 | 0.763 | 0.0092 | -0.0009 | -0.18 | 0.8585 | 26.8% | 4/7 | 61/112 |

Net 5d per fold sums non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash). Trades = round trips; cost/fold = 2 x 15 bps x trades.

## Descriptive: standalone component models (NOT pre-registered arms)

Each component evaluated alone on the same spans under the same engine, as context for what the ensemble averages. The `p10` row uses its leak-free embargo 10 and its OOF series is shifted 5 rows; `p3`/`p10`/`pcost` here are not part of the bar.

| component | AUC (5d label) | net 5d mean/fold | std | worst fold | trades total | cash frac | Δ net vs base | paired t | p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `p3` | 0.5787 (112) | 0.0009 | 0.0349 | -0.2052 | 60 | 0.958 | -0.0128 | -2.06 | 0.0420 |
| `p10` | 0.5756 (112) | 0.0235 | 0.0731 | -0.2182 | 344 | 0.762 | 0.0098 | 1.33 | 0.1869 |
| `pcost` | 0.5880 (112) | 0.0229 | 0.1098 | -0.2458 | 677 | 0.532 | 0.0092 | 1.06 | 0.2903 |

## Pre-stated bar: does any ensemble clear it?

Bar: net delta >= +50 bps/fold AND paired t >= 2 vs `base_5d` (112 paired folds).

| ensemble | Δ net | paired t | p | Δ >= +50 bps | t >= 2 | clears the bar |
|---|---:|---:|---:|---|---|---|
| `ens_3_5_10` | -0.0034 | -0.60 | 0.5496 | no | no | no |
| `ens_5_10` | -0.0032 | -0.61 | 0.5424 | no | no | no |
| `ens_5_cost` | -0.0009 | -0.18 | 0.8585 | no | no | no |

## Per-ticker net 5d mean/fold

| arm | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | pooled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_5d` | 0.0223 | 0.0062 | 0.0006 | 0.0178 | 0.0062 | -0.0032 | 0.0461 | 0.0137 |
| `ens_3_5_10` | 0.0200 | 0.0140 | 0.0000 | -0.0048 | 0.0010 | 0.0035 | 0.0385 | 0.0103 |
| `ens_5_10` | 0.0137 | 0.0076 | 0.0038 | 0.0081 | 0.0032 | 0.0014 | 0.0358 | 0.0105 |
| `ens_5_cost` | 0.0140 | 0.0196 | 0.0086 | 0.0192 | 0.0105 | -0.0116 | 0.0291 | 0.0128 |
| `p3` | 0.0158 | -0.0070 | 0.0014 | -0.0073 | 0.0000 | -0.0071 | 0.0103 | 0.0009 |
| `p10` | 0.0259 | 0.0260 | 0.0194 | 0.0050 | 0.0099 | 0.0049 | 0.0736 | 0.0235 |
| `pcost` | 0.0238 | 0.0012 | 0.0276 | 0.0099 | 0.0253 | 0.0126 | 0.0600 | 0.0229 |
| buy & hold | 0.0687 | 0.0652 | 0.0563 | 0.0638 | 0.0440 | 0.0707 | 0.0560 | 0.0607 |

## Component probability correlations (mean over tickers, evaluated spans)

| pair | mean Pearson r | tickers |
|---|---:|---:|
| p3 vs p5 | 0.751 | 7 |
| p3 vs p10 | 0.580 | 7 |
| p3 vs pcost | 0.634 | 7 |
| p5 vs p10 | 0.660 | 7 |
| p5 vs pcost | 0.733 | 7 |
| p10 vs pcost | 0.651 | 7 |

High correlation means the ensemble averages nearly the same signal (little variance reduction); low correlation means the components disagree more often (more averaging benefit, but also more dilution).

## Verdict

- **`base_5d` reference**: net 0.0137 per fold (std 0.0661, worst -0.1998, 183 trades, cash fraction 0.872, AUC 0.5878 on the 5d label).
- `ens_3_5_10`: net 0.0103 (Δ -0.0034 vs base, paired t -0.60, p 0.5496, AUC 0.5948) -> does not clear the bar.
- `ens_5_10`: net 0.0105 (Δ -0.0032 vs base, paired t -0.61, p 0.5424, AUC 0.5919) -> does not clear the bar.
- `ens_5_cost`: net 0.0128 (Δ -0.0009 vs base, paired t -0.18, p 0.8585, AUC 0.5987) -> does not clear the bar.
- Best ensemble by net money: `ens_5_cost` at 0.0128 per fold (base 0.0137).
- Variance vs money: `ens_3_5_10` (std 0.0513, net 0.0103), `ens_5_10` (std 0.0545, net 0.0105) have lower fold dispersion than base (std 0.0661, net 0.0137) but none has a higher mean: the variance reduction did not pay.
- AUC vs money: 3/3 ensembles rank the 5d event slightly better than base (AUC up to 0.5987 vs 0.5878) yet none makes more money: a marginally better ranking did not survive the fixed 0.60/0.40 band and its costs.
- **VERDICT: NOT CONFIRMED.** No ensemble clears the pre-stated bar (Δ >= +50 bps/fold AND paired t >= 2) on this capped 16-fold sample, so there is nothing to take to the full fold set. This is 'not established', not 'proven zero': the direction and the per-ticker consistency of the best ensemble are still informative for a future full-fold run.
- **The h_10d lesson applies even to a pass**: with overlapping fold windows, a t just over 2 is marginal, and the full-set check is the honest correction (6 arms were compared in the prior campaign; 4 arms here). A single capped sample is never the result.
- Caveats: (1) the 0.60/0.40 band is not recalibrated per arm, so averaged probabilities with different base rates are compared under one fixed decision rule; (2) the ensemble uses the previous fold's 10d model for the first 5 dates of each fold (purge respected, coverage reported); (3) one data snapshot, 7 tickers, capped folds -- no regime split; (4) 63-day test windows overlap across folds, so the paired t only approximates independence.

## Execution notes

- AAPL: features_AAPL_ml_ready.csv, 36 contract features, 4439 usable rows.
- AMZN: features_AMZN_ml_ready.csv, 36 contract features, 4438 usable rows.
- GOOGL: features_GOOGL_ml_ready.csv, 36 contract features, 4439 usable rows.
- META: features_META_ml_ready.csv, 36 contract features, 3084 usable rows.
- MSFT: features_MSFT_ml_ready.csv, 36 contract features, 4439 usable rows.
- NVDA: features_NVDA_ml_ready.csv, 36 contract features, 4439 usable rows.
- TSLA: features_TSLA_ml_ready.csv, 36 contract features, 3561 usable rows.
- max_folds=16: canonical tail truncation, first 16 folds per ticker.
- Reproduction: 112 (ticker, fold) points compared with the canonical report.
- AAPL: base 5d label vs interim `target` -> 0 mismatches.
- AMZN: base 5d label vs interim `target` -> 0 mismatches.
- GOOGL: base 5d label vs interim `target` -> 0 mismatches.
- META: base 5d label vs interim `target` -> 0 mismatches.
- MSFT: base 5d label vs interim `target` -> 0 mismatches.
- NVDA: base 5d label vs interim `target` -> 0 mismatches.
- TSLA: base 5d label vs interim `target` -> 0 mismatches.
- Runtime: 94.2s. RF n_estimators=100, seed=42, max_folds=16, cost/side=0.0015, components=4, arms=7.

## How to reproduce

```bash
uv run python docs/research/multihorizon_ensemble_ab.py
```
