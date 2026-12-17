# h_10d validation on the FULL canonical fold set

> **Real data** from `data/interim/features_*_ml_ready.csv`, the full canonical walk-forward folds (train=500, test=63, step=63; 62/62/62/40/62/62/48 = 398 folds per arm), RF(100, `class_weight='balanced'`), seed 42. Experiment only: no production code changed, no model promoted.

## Protocol

- **Same folds as `reports/walk_forward_canonical.md`, not truncated**: every fold that fits the canonical windows is evaluated (62/62/62/40/62/62/48; the base arm is parsed fold-by-fold against the published report).
- **Two arms**: `base_2pct_5d` (r_5d > +2%, canonical embargo 5) and `h_10d` (r_10d > +2%, embargo 10 = its label horizon: the framework's own rule `embargo >= horizon`, i.e. the leak-free setting).
- **Consequence of the embargo change, stated up front**: with embargo 10 the h_10d test window of fold i starts 5 rows later than the base one (58/63 test rows overlap). Folds are paired by (ticker, fold) index; this is the same protocol the prior report used for its embargo-10 sensitivity, now as the primary h_10d arm.
- Cost per side = 0.0015 (15 bps): 0.1% commission + 0.05% slippage (`inversion/trading/viabilidad.py` convention), 2 sides per round trip.
- Labels are endpoint close-to-close returns, the same formula as `inversion/data/make_dataset.py` (`close.shift(-h)/close - 1 > threshold`); the base label is checked against the interim `target` column.
- Money engine (a) **5-day non-overlapping trades**: canonical hysteresis band (enter p>=0.60, exit p<=0.40, else hold; state starts flat per fold) on the arm's own OOF probability, a trade opens at close t when the band is long and no trade is open, exits at close t+5, earning the actual forward 5-day return minus 2 sides. This is the prior experiment's engine, so h_10d vs base is apples-to-apples.
- Money engine (b) **matched 10-day holding**: same band, but each trade is held exactly 10 trading days (h_10d's own horizon) and earns the actual forward 10-day return minus 2 sides. Both arms are evaluated under both engines; the arm's label threshold is never used in the money leg.
- Paired t vs the base arm pairs (ticker, fold); p is two-sided (scipy t). AUC is on each arm's own label, so it is not comparable across arms. Baselines on the same spans: buy & hold (`close_last/close_first - 1`) and cash (0).

## Fold coverage and base-arm reproduction

The published per-fold table is parsed from `reports/walk_forward_canonical.md` and compared fold by fold. These are the same folds, model and data snapshot, so a near-zero max diff is expected (< 1e-3 required).

| ticker | base folds | h_10d folds | canonical folds | max \|Δ accuracy\| | max \|Δ AUC\| | max \|Δ canonical net\| | max \|Δ B&H\| |
|---|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 62 | 62 | 62 | 0.000049 | 0.000050 | 0.000050 | 0.000050 |
| AMZN | 62 | 62 | 62 | 0.000048 | 0.000048 | 0.000050 | 0.000050 |
| GOOGL | 62 | 62 | 62 | 0.000049 | 0.000049 | 0.000049 | 0.000049 |
| META | 40 | 40 | 40 | 0.000048 | 0.000048 | 0.000049 | 0.000050 |
| MSFT | 62 | 62 | 62 | 0.000049 | 0.000050 | 0.000050 | 0.000050 |
| NVDA | 62 | 62 | 62 | 0.000049 | 0.000049 | 0.000050 | 0.000049 |
| TSLA | 48 | 48 | 48 | 0.000048 | 0.000049 | 0.000050 | 0.000050 |

Overall max |Δ canonical net| = 0.000050, max |Δ accuracy| = 0.000049, max |Δ AUC| = 0.000050, max |Δ B&H| = 0.000050. Reproduction **PASSED** (< 1e-3; published values are rounded to 4 decimals).
Window shift h_10d vs base: 5 rows on every paired fold (398/398 pairs); fold counts identical across arms.

## Label base rates and AUC per arm

| arm | definition | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | pooled | rows/ticker | AUC mean (folds) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | r_5d > +2% (production label), embargo 5 | 0.3457 | 0.3431 | 0.3187 | 0.3478 | 0.2952 | 0.4136 | 0.4218 | 0.3535 | 4114.9 | 0.5772 (398) |
| `h_10d` | r_10d > +2%, embargo 10 = horizon (leak-free) | 0.4448 | 0.4322 | 0.4066 | 0.4401 | 0.3940 | 0.4791 | 0.4759 | 0.4378 | 4109.9 | 0.5852 (398) |

Base rate = share of positive labels over each arm's usable rows. AUC is the mean over folds with both classes in test, on each arm's own label (not comparable across arms: the events differ).

## Money engine (a): 5-day non-overlapping trades

The prior experiment's engine, run on the full folds. Both arms trade the same realized forward 5-day returns at the same fold index (h_10d's test window is shifted 5 rows by its embargo).

| arm | net mean/fold | std | worst fold | median | trades | trades/fold | cash frac | cost/fold | folds w/ trades | B&H mean/fold | Δ vs B&H | t vs B&H | Δ vs base | paired t | p | win % | +/−/0 folds | tickers better | ticker-level t (7) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | 0.0082 | 0.0711 | -0.3940 | 0.0000 | 803 | 2.02 | 0.844 | 0.0061 | 163/398 | 0.0805 | -0.0723 | -7.70 | — (base) | — | — | — | — | — | — |
| `h_10d` | 0.0152 | 0.1029 | -0.4069 | 0.0000 | 1577 | 3.96 | 0.696 | 0.0119 | 219/398 | 0.0806 | -0.0654 | -7.77 | 0.0069 | 1.54 | 0.1238 | 30.2% | 120/115/163 | 5/7 | 1.15 |

Net per fold sums non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash). Trades = round trips; cost/fold = 2 x 15 bps x trades. Paired stats use all 398 (ticker, fold) pairs with h_10d - base; the ticker-level t is the weak 7-point check on per-ticker means.

## Money engine (b): matched 10-day holding

h_10d's own horizon: each trade is held 10 trading days and earns the realized forward 10-day return, 2 x 15 bps. The base arm is evaluated under the identical 10-day convention so the paired t compares like with like.

| arm | net mean/fold | std | worst fold | median | trades | trades/fold | cash frac | cost/fold | folds w/ trades | B&H mean/fold | Δ vs B&H | t vs B&H | Δ vs base | paired t | p | win % | +/−/0 folds | tickers better | ticker-level t (7) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | 0.0143 | 0.0797 | -0.3258 | 0.0000 | 475 | 1.19 | 0.825 | 0.0036 | 163/398 | 0.0805 | -0.0662 | -6.93 | — (base) | — | — | — | — | — | — |
| `h_10d` | 0.0220 | 0.1126 | -0.4199 | 0.0000 | 873 | 2.19 | 0.677 | 0.0066 | 219/398 | 0.0806 | -0.0586 | -6.85 | 0.0076 | 1.63 | 0.1046 | 31.2% | 124/107/167 | 5/7 | 1.79 |

Net per fold sums non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash). Trades = round trips; cost/fold = 2 x 15 bps x trades. Paired stats use all 398 (ticker, fold) pairs with h_10d - base; the ticker-level t is the weak 7-point check on per-ticker means.

## Paired detail and where the edge lives

h_10d - base paired deltas. The first 16 folds per ticker are exactly the sample of the capped experiment (7 x 16 = 112 pairs); the remaining folds are new on the full set.

| engine | subset | n pairs | Δ mean | Δ std | t | p | win % | +/−/0 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 5d | first 16 folds/ticker (the capped sample) | 112 | 0.0110 | 0.0808 | 1.45 | 0.1512 | 35.7% | 40/21/51 |
| 5d | folds 16+ (new on the full set) | 286 | 0.0053 | 0.0931 | 0.97 | 0.3336 | 28.0% | 80/94/112 |
| 5d | all folds | 398 | 0.0069 | 0.0897 | 1.54 | 0.1238 | 30.2% | 120/115/163 |
| 10d | first 16 folds/ticker (the capped sample) | 112 | 0.0058 | 0.0843 | 0.73 | 0.4672 | 29.5% | 33/25/54 |
| 10d | folds 16+ (new on the full set) | 286 | 0.0083 | 0.0968 | 1.45 | 0.1474 | 31.8% | 91/82/113 |
| 10d | all folds | 398 | 0.0076 | 0.0934 | 1.63 | 0.1046 | 31.2% | 124/107/167 |

## Per-ticker net 5d mean/fold

| arm | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | pooled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | 0.0046 | -0.0092 | 0.0076 | 0.0101 | 0.0065 | 0.0089 | 0.0358 | 0.0082 |
| `h_10d` | 0.0080 | -0.0019 | 0.0068 | -0.0048 | 0.0089 | 0.0392 | 0.0510 | 0.0152 |
| `buy & hold (base_2pct_5d folds)` | 0.0644 | 0.0692 | 0.0593 | 0.0745 | 0.0537 | 0.1402 | 0.1061 | 0.0805 |
| `buy & hold (h_10d folds)` | 0.0666 | 0.0663 | 0.0584 | 0.0650 | 0.0554 | 0.1337 | 0.1228 | 0.0806 |

## Per-ticker net 10d mean/fold

| arm | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | pooled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | 0.0109 | -0.0037 | 0.0068 | 0.0072 | 0.0052 | 0.0216 | 0.0603 | 0.0143 |
| `h_10d` | 0.0138 | 0.0056 | 0.0129 | 0.0032 | 0.0119 | 0.0485 | 0.0598 | 0.0220 |
| `buy & hold (base_2pct_5d folds)` | 0.0644 | 0.0692 | 0.0593 | 0.0745 | 0.0537 | 0.1402 | 0.1061 | 0.0805 |
| `buy & hold (h_10d folds)` | 0.0666 | 0.0663 | 0.0584 | 0.0650 | 0.0554 | 0.1337 | 0.1228 | 0.0806 |

## Verdict

- **Full folds, 5-day engine: `h_10d` nets 0.0152 per fold vs 0.0082 for the base arm** (Δ 0.0069, paired t 1.54, p 0.1238, wins 30.2% of folds, better on 5/7 tickers, ticker-level t 1.15).
- **Full folds, matched 10-day holding: `h_10d` nets 0.0220 vs 0.0143 base** (Δ 0.0076, paired t 1.63, p 0.1046, wins 31.2%, better on 5/7 tickers).
- **Does the capped-16 claim hold?** Prior claim (112 folds, embargo 5, not re-run here): Δ 0.0144, t 2.03, p 0.045, wins 40.2%, 6/7 tickers. On the full set with the leak-free embargo: t 1.54 (p 0.1238) -- **does NOT hold** in the 5-day engine, **does NOT hold** in the 10-day engine.
- **Two reasons the lead shrank**: (i) on the same first-16 subset but with embargo 10, the delta is 0.0110 (t 1.45) instead of 0.0144 (t 2.03): the leaky embargo flattered the 10-day label; (ii) the absolute nets of BOTH arms shrink on the full set -- base 0.0082/fold and h_10d 0.0152/fold in the 5-day engine, vs 0.0137 / 0.0281 on the capped sample -- so the capped folds were also a favorable sample.
- **Capped sample vs the rest**: first 16 folds/ticker Δ 0.0110 (t 1.45, p 0.1512) vs folds 16+ Δ 0.0053 (t 0.97, p 0.3336) in the 5-day engine; 10-day engine: early Δ 0.0058 (t 0.73) vs late Δ 0.0083 (t 1.45).
- **Verdict: NOT CONFIRMED.** the full-set paired t does not reach |t|>=2 with p<0.05 in the 5-day engine, and even the first-16 subset is not significant under the leak-free embargo (t 1.45, p 0.1512): the prior t=2.03 was marginal and does not reproduce on the full fold set. The direction is consistent (positive delta in both eras and both money engines, 5/7 tickers better), so this is 'not established', not 'proven zero'.
- vs buy & hold: h_10d's net mean/fold is 0.0152 against B&H 0.0806 (Δ -0.0654, t -7.77) in the 5-day engine; 0.0220 vs 0.0806 (Δ -0.0586, t -6.85) in the 10-day engine.
- Caveats: (1) the h_10d embargo-10 test window is shifted 5 rows, so the paired comparison is by fold index, not identical test spans; (2) the 0.60/0.40 band is not recalibrated per arm; (3) AUC is on each arm's own label; (4) 6 arms were compared in the prior experiment, so a single p just below 0.05 is weak evidence and this full-set check is the honest correction; (5) one data snapshot, 7 tickers, overlapping 63-day test windows across folds -- the paired t assumes fold independence that the rolling windows only approximate.

## Execution notes

- AAPL: features_AAPL_ml_ready.csv, 36 contract features, 4439 usable rows.
- AAPL: base label vs interim `target` -> 0 mismatches on 4633 comparable rows.
- AMZN: features_AMZN_ml_ready.csv, 36 contract features, 4438 usable rows.
- AMZN: base label vs interim `target` -> 0 mismatches on 4633 comparable rows.
- GOOGL: features_GOOGL_ml_ready.csv, 36 contract features, 4439 usable rows.
- GOOGL: base label vs interim `target` -> 0 mismatches on 4633 comparable rows.
- META: features_META_ml_ready.csv, 36 contract features, 3084 usable rows.
- META: base label vs interim `target` -> 0 mismatches on 3278 comparable rows.
- MSFT: features_MSFT_ml_ready.csv, 36 contract features, 4439 usable rows.
- MSFT: base label vs interim `target` -> 0 mismatches on 4633 comparable rows.
- NVDA: features_NVDA_ml_ready.csv, 36 contract features, 4439 usable rows.
- NVDA: base label vs interim `target` -> 0 mismatches on 4633 comparable rows.
- TSLA: features_TSLA_ml_ready.csv, 36 contract features, 3561 usable rows.
- TSLA: base label vs interim `target` -> 0 mismatches on 3755 comparable rows.
- Full fold set: max_folds=all, embargo base=5 / h_10d=10.
- h_10d embargo 10 shifts every test window by 5 rows (pairing by (ticker, fold), 58/63 overlapping test rows).
- Reproduction: 398 (ticker, fold) points compared with the canonical report; max |Δ canonical net| = 5.00e-05 < 1e-3.
- Runtime: 166.1s total (base_2pct_5d 82.6s, h_10d 83.1s). RF n_estimators=100, seed=42, cost/side=0.0015, arms=2, folds/arm=398.

## How to reproduce

```bash
uv run python docs/research/h10d_validation.py
```
