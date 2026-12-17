# Target/label engineering A/B on canonical WF folds

> **Real data** from `data/interim/features_*_ml_ready.csv`, canonical walk-forward folds (train=500, test=63, step=63, embargo=5), RF(100, `class_weight='balanced'`), seed 42. Experiment only: no production code changed, no model promoted.

## Protocol

- Same 36 contract features (`available_feature_cols`) and the same folds as `reports/walk_forward_canonical.md`; `--max-folds` truncation is the canonical one (tail prefix), and fold boundaries are asserted identical across arms.
- Cost per side = 0.0015 (15 bps): 0.1% commission + 0.05% slippage (`inversion/trading/viabilidad.py` convention).
- Labels are endpoint close-to-close returns, the same formula as `inversion/data/make_dataset.py` (`close.shift(-h)/close - 1 > threshold`); the base label was verified to match the interim `target` column exactly.
- Primary money engine: canonical hysteresis band (enter p>=0.60, exit p<=0.40, else hold; state starts flat per fold) on each arm's own OOF probability, turned into non-overlapping 5-day long trades (entry at close t, exit at close t+5, 2 sides per round trip). Every arm trades the same actual forward 5-day returns; the arm's label threshold is never used in the money leg.
- Secondary money engine (robustness): the repo's daily mark-to-market band (decision at close t earns t -> t+1, one side per position change including the initial entry).
- Paired t vs the base arm pairs (ticker, fold) on the same folds; p-value is two-sided (scipy t distribution). AUC is on each arm's own label, so it is not strictly comparable across arms.
- Baselines over the same test spans: buy & hold (`close_last/close_first - 1`) and cash (0).

## Label base rates

| arm | definition | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | pooled | rows/ticker |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | r_5d > +2% (current production label) | 0.3457 | 0.3431 | 0.3187 | 0.3478 | 0.2952 | 0.4136 | 0.4218 | 0.3535 | 4114.9 |
| `thr_1pct_5d` | r_5d > +1% (easier label) | 0.4635 | 0.4480 | 0.4409 | 0.4505 | 0.4339 | 0.4905 | 0.4783 | 0.4577 | 4114.9 |
| `thr_3pct_5d` | r_5d > +3% (harder label) | 0.2445 | 0.2560 | 0.2129 | 0.2540 | 0.1883 | 0.3527 | 0.3675 | 0.2656 | 4114.9 |
| `h_3d` | r_3d > +2% (shorter horizon) | 0.2651 | 0.2852 | 0.2507 | 0.2824 | 0.2137 | 0.3505 | 0.3679 | 0.2858 | 4116.9 |
| `h_10d` | r_10d > +2% (longer horizon; embargo caveat) | 0.4448 | 0.4322 | 0.4066 | 0.4401 | 0.3940 | 0.4791 | 0.4759 | 0.4378 | 4109.9 |
| `cost_aware_5d` | r_5d > +0.3% (still profitable after 2 x 15 bps) | 0.5383 | 0.5256 | 0.5311 | 0.5265 | 0.5268 | 0.5417 | 0.5180 | 0.5302 | 4114.9 |

Base rate = share of positive labels. It moves a lot across arms (a 1% label fires far more often than a 3% one), which changes both what the RF learns and how its `balanced` probabilities map onto the fixed 0.60/0.40 band.

## Reproduction check: base arm vs published canonical report

The published per-fold table is parsed from `reports/walk_forward_canonical.md` and compared fold by fold (up to 16 folds per ticker). These are the same folds, model and data snapshot, so a near-zero max diff is expected.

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

## Headline: money per arm (pooled over all ticker-folds, equal weight per fold)

Folds per arm: 112 (7 tickers x up to 16 folds). Buy & hold reference over the same test spans: mean/fold 0.0607, std 0.1508, worst -0.2654. Cash = 0.

| arm | AUC (own label) | net 5d mean/fold | std | worst fold | median | trades total | trades/fold | cash frac | cost/fold | daily-band net mean | Δ 5d net vs base | paired t | p | win % | tickers better | folds with trades |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | 0.5878 (112) | 0.0137 | 0.0661 | -0.1998 | 0.0000 | 183 | 1.63 | 0.872 | 0.0049 | 0.0161 | — (base) | — | — | — | — | 47/112 |
| `thr_1pct_5d` | 0.5777 (112) | 0.0183 | 0.0792 | -0.2360 | 0.0000 | 416 | 3.71 | 0.712 | 0.0111 | 0.0289 | 0.0046 | 0.66 | 0.5079 | 38.4% | 4/7 | 76/112 |
| `thr_3pct_5d` | 0.5911 (112) | 0.0060 | 0.0255 | -0.0870 | 0.0000 | 62 | 0.55 | 0.958 | 0.0017 | 0.0073 | -0.0077 | -1.37 | 0.1733 | 19.6% | 1/7 | 21/112 |
| `h_3d` | 0.5818 (112) | 0.0009 | 0.0349 | -0.2052 | 0.0000 | 60 | 0.54 | 0.958 | 0.0016 | 0.0023 | -0.0128 | -2.06 | 0.0420 | 17.9% | 1/7 | 18/112 |
| `h_10d` | 0.5883 (112) | 0.0281 | 0.0713 | -0.1908 | 0.0000 | 348 | 3.11 | 0.760 | 0.0093 | 0.0315 | 0.0144 | 2.03 | 0.0450 | 40.2% | 6/7 | 59/112 |
| `cost_aware_5d` | 0.5693 (112) | 0.0229 | 0.1098 | -0.2458 | 0.0200 | 677 | 6.04 | 0.532 | 0.0181 | 0.0344 | 0.0092 | 1.06 | 0.2903 | 53.6% | 5/7 | 96/112 |

Net 5d per fold sums non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash). Trades = round trips; cost/fold = 2 x 15 bps x trades. The daily-band column is the secondary engine.

## Leak sensitivity: `h_10d` with embargo 10

`h_10d` looks 10 rows ahead while the canonical embargo is 5, so its train labels overlap the first 5 test rows of every fold. The framework's own rule is `embargo >= horizon`; re-running only this arm with embargo=10 shifts the test windows 5 rows later (no longer fold-paired with the other arms, so the comparison below is descriptive, not a paired test). If the edge survives, it is not just the leak.

| h_10d variant | pooled net mean/fold | worst fold | trades total | cash frac | vs base arm |
|---|---:|---:|---:|---:|---:|
| canonical folds (embargo 5, leaked) | 0.0281 | -0.1908 | 348 | 0.760 | 0.0144 |
| leak-free (embargo 10) | 0.0248 | -0.2602 | 337 | 0.769 | 0.0110 |

## Per-ticker net 5d mean/fold

| arm | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | pooled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | 0.0223 | 0.0062 | 0.0006 | 0.0178 | 0.0062 | -0.0032 | 0.0461 | 0.0137 |
| `thr_1pct_5d` | 0.0207 | 0.0159 | 0.0149 | 0.0136 | 0.0121 | 0.0153 | 0.0355 | 0.0183 |
| `thr_3pct_5d` | 0.0050 | 0.0051 | 0.0000 | 0.0016 | 0.0000 | 0.0056 | 0.0247 | 0.0060 |
| `h_3d` | 0.0158 | -0.0070 | 0.0014 | -0.0073 | 0.0000 | -0.0071 | 0.0103 | 0.0009 |
| `h_10d` | 0.0404 | 0.0301 | 0.0242 | 0.0096 | 0.0180 | 0.0036 | 0.0708 | 0.0281 |
| `cost_aware_5d` | 0.0238 | 0.0012 | 0.0276 | 0.0099 | 0.0253 | 0.0126 | 0.0600 | 0.0229 |
| buy & hold | 0.0687 | 0.0652 | 0.0563 | 0.0638 | 0.0440 | 0.0707 | 0.0560 | 0.0607 |

## Verdict

- **Best label by net money (measured): `h_10d`** with pooled 0.0281 per fold (worst fold -0.1908, 348 trades, cash fraction 0.760), vs base `base_2pct_5d` at 0.0137 (Δ 0.0144, paired t 2.03, p 0.0450, wins 40.2% of folds, better on 6/7 tickers).
- Base `base_2pct_5d` is beaten by the best arm; B&H mean/fold is 0.0607, so the best arm still trails buy & hold on average.
- Statistical honesty: the best-vs-base delta is significant at |t|>=2 and p<0.05 (t = 2.03, p = 0.0450 on 112 paired folds). The ranking is descriptive, not a promotion claim.
- The secondary daily-band engine ranks `cost_aware_5d` first (different arm than the 5d engine: the ranking is sensitive to how the position is realized, treat with caution).
- Leak check on `h_10d`: with the leak-free embargo 10 it nets 0.0248 per fold (vs 0.0281 on canonical folds; base arm 0.0137): the edge SURVIVES the purged embargo.
- Caveats: (1) `h_10d` has horizon 10 > embargo 5, so its train labels overlap the first 5 test rows -- its numbers are optimistic by construction; (2) the 0.60/0.40 band is not recalibrated per arm, so arms with different base rates are compared under one fixed decision rule (that is the experiment, but it is not a per-arm optimum); (3) AUC is on each arm's own label and is not comparable across arms; (4) one data snapshot, 7 tickers, capped folds -- no regime split.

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
- h_10d leak sensitivity: embargo=10 rerun (folds shift 5 rows, not fold-paired with the canonical run).
- Runtime: 164.7s. RF n_estimators=100, seed=42, max_folds=16, cost/side=0.0015, arms=6.

## How to reproduce

```bash
uv run python docs/research/target_engineering_ab.py
```
