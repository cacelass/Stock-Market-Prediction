# Risk-adjusted target A/B on canonical WF folds

> **Real data** from `data/interim/features_*_ml_ready.csv`, canonical walk-forward folds (train=500, test=63, step=63, embargo=5), RF(100, `class_weight='balanced'`), seed 42. Experiment only: no production code changed, no model promoted.

## Protocol

- Same 36 contract features (`available_feature_cols`) and the same folds as `reports/walk_forward_canonical.md`; `--max-folds` truncation is the canonical one (tail prefix), and fold boundaries are asserted identical across arms.
- Cost per side = 0.0015 (15 bps): 0.1% commission + 0.05% slippage (`inversion/trading/viabilidad.py` convention).
- Labels are endpoint close-to-close returns, the same formula as `inversion/data/make_dataset.py` (`close.shift(-h)/close - 1`); the base label was verified to match the interim `target` column exactly.
- **Risk-adjusted score**: `score(t) = r_5d(t) / (sigma_20d(t) * sqrt(5))`, where `sigma_20d(t)` is the sample std (ddof=1) of the last 20 daily close-to-close returns ending at t. Daily units, **no annualization**: `sigma_20d * sqrt(5)` is the implied 5-day sigma, so the score is the forward 5-day move in units of its own 5-day volatility. sigma uses only data available at close t (causal).
- Primary money engine: canonical hysteresis band (enter p>=0.60, exit p<=0.40, else hold; state starts flat per fold) on each arm's own OOF probability, turned into non-overlapping 5-day long trades (entry at close t, exit at close t+5, 2 sides per round trip). Every arm trades the same actual forward 5-day returns; the arm's label threshold is never used in the money leg.
- Secondary money engine (robustness): the repo's daily mark-to-market band (decision at close t earns t -> t+1, one side per position change including the initial entry).
- AUC is reported on each arm's **own** label (not comparable across arms) and on the **common** traded label `r_5d > +2%` (comparable: does the model rank the event the money engine trades better?).
- Paired t vs the base arm pairs (ticker, fold) on the same folds; p-value is two-sided (scipy t distribution). Baselines over the same test spans: buy & hold (`close_last/close_first - 1`) and cash (0).

## Label base rates

| arm | definition | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | pooled | rows/ticker |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | r_5d > +2% (current production label) | 0.3457 | 0.3431 | 0.3187 | 0.3478 | 0.2952 | 0.4136 | 0.4218 | 0.3535 | 4114.9 |
| `risk_adj_k05` | r_5d / (sigma_20d * sqrt(5)) > 0.5 (half a sigma) | 0.3811 | 0.3379 | 0.3516 | 0.3391 | 0.3572 | 0.3631 | 0.3397 | 0.3539 | 4114.9 |
| `risk_adj_k10` | r_5d / (sigma_20d * sqrt(5)) > 1.0 (one sigma) | 0.2111 | 0.1875 | 0.1879 | 0.1695 | 0.1800 | 0.1964 | 0.1890 | 0.1897 | 4114.9 |
| `risk_adj_kmatched` | score > k_t: per-ticker k set on the full sample so the arm's base rate equals the base label's (control) | 0.3457 | 0.3431 | 0.3187 | 0.3478 | 0.2952 | 0.4136 | 0.4218 | 0.3535 | 4114.9 |
| `risk_adj_kmatched_causal` | score > k_t: per-ticker k calibrated on fold-1 train window only (causal variant of the control) | 0.4046 | 0.4306 | 0.3627 | 0.3465 | 0.3444 | 0.4614 | 0.4454 | 0.4005 | 4114.9 |

Base rate = share of positive labels over the canonical usable rows. It moves across arms, which changes both what the RF learns and how its `balanced` probabilities map onto the fixed 0.60/0.40 band.

## `kmatched` calibration (control arms)

Two controls with the same idea, matched per ticker: **`risk_adj_kmatched`** sets k on the full usable sample so the arm's marginal base rate equals the base label's exactly (the literal control; k is chosen ex post on the marginal, never on returns); **`risk_adj_kmatched_causal`** calibrates k on the first canonical training window only (500 rows, fold-1 train), so it never sees a test row and its full-sample rate is only approximately matched.

| ticker | k (full match) | rate arm (full) | rate base (full) | k (fold-1 window) | rate arm (window) | rate base (window) | n rows (window) |
|---|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 0.5862 | 0.3457 | 0.3457 | 0.4398 | 0.4260 | 0.4260 | 500 |
| AMZN | 0.4866 | 0.3431 | 0.3431 | 0.2773 | 0.3660 | 0.3660 | 500 |
| GOOGL | 0.5811 | 0.3187 | 0.3187 | 0.4743 | 0.3420 | 0.3420 | 500 |
| META | 0.4796 | 0.3478 | 0.3478 | 0.4832 | 0.3360 | 0.3360 | 500 |
| MSFT | 0.6537 | 0.2952 | 0.2952 | 0.5261 | 0.3420 | 0.3420 | 500 |
| NVDA | 0.3684 | 0.4136 | 0.4136 | 0.2473 | 0.4120 | 0.4120 | 500 |
| TSLA | 0.2861 | 0.4218 | 0.4218 | 0.2300 | 0.4800 | 0.4800 | 500 |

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

Overall max |Δ canonical net| = 0.000048, max |Δ accuracy| = 0.000049 (gate: <= 1e-3 -> PASS; published values are rounded to 4 decimals, so <1e-4 is exact reproduction).

## Headline: money per arm (pooled over all ticker-folds, equal weight per fold)

Folds per arm: 112 (7 tickers x up to 16 folds). Buy & hold reference over the same test spans: mean/fold 0.0607, std 0.1508, worst -0.2654. Cash = 0.

| arm | k | base rate | AUC own label | AUC common label | net 5d mean/fold | std | worst fold | median | trades total | trades/fold | cash frac | cost/fold | daily-band net mean | Δ 5d net vs base | paired t | p | win % | tickers better | folds with trades |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | — | 0.3535 | 0.5878 (112) | 0.5878 (112) | 0.0137 | 0.0661 | -0.1998 | 0.0000 | 183 | 1.63 | 0.872 | 0.0049 | 0.0161 | — (base) | — | — | — | — | 47/112 |
| `risk_adj_k05` | 0.5 | 0.3539 | 0.5802 (112) | 0.5730 (112) | 0.0094 | 0.0412 | -0.1470 | 0.0000 | 186 | 1.66 | 0.870 | 0.0050 | 0.0122 | -0.0043 | -0.73 | 0.4667 | 22.3% | 2/7 | 45/112 |
| `risk_adj_k10` | 1.0 | 0.1897 | 0.6021 (111) | 0.5490 (112) | 0.0045 | 0.0181 | -0.0148 | 0.0000 | 29 | 0.26 | 0.980 | 0.0008 | 0.0025 | -0.0092 | -1.49 | 0.1383 | 17.9% | 2/7 | 14/112 |
| `risk_adj_kmatched` | full-match | 0.3535 | 0.5883 (112) | 0.5759 (112) | 0.0129 | 0.0494 | -0.2182 | 0.0000 | 201 | 1.79 | 0.862 | 0.0054 | 0.0130 | -0.0008 | -0.14 | 0.8888 | 23.2% | 2/7 | 47/112 |
| `risk_adj_kmatched_causal` | window-match | 0.4005 | 0.5853 (112) | 0.5829 (112) | 0.0216 | 0.0657 | -0.2182 | 0.0000 | 272 | 2.43 | 0.813 | 0.0073 | 0.0238 | 0.0079 | 1.33 | 0.1864 | 31.2% | 5/7 | 63/112 |

Net 5d per fold sums non-overlapping trade returns (a fold with no trade is honestly 0, i.e. cash). Trades = round trips; cost/fold = 2 x 15 bps x trades. The daily-band column is the secondary engine. AUC(common) is the comparable ranking metric; AUC(own) is on a different event per arm.

## Per-ticker net 5d mean/fold

| arm | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA | pooled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `base_2pct_5d` | 0.0223 | 0.0062 | 0.0006 | 0.0178 | 0.0062 | -0.0032 | 0.0461 | 0.0137 |
| `risk_adj_k05` | 0.0133 | 0.0050 | -0.0030 | 0.0080 | 0.0066 | 0.0012 | 0.0347 | 0.0094 |
| `risk_adj_k10` | 0.0129 | 0.0066 | 0.0000 | 0.0000 | 0.0003 | 0.0042 | 0.0075 | 0.0045 |
| `risk_adj_kmatched` | 0.0230 | -0.0007 | -0.0057 | 0.0165 | 0.0040 | 0.0173 | 0.0357 | 0.0129 |
| `risk_adj_kmatched_causal` | 0.0424 | -0.0054 | 0.0055 | 0.0249 | 0.0055 | 0.0317 | 0.0468 | 0.0216 |
| buy & hold | 0.0687 | 0.0652 | 0.0563 | 0.0638 | 0.0440 | 0.0707 | 0.0560 | 0.0607 |

## Verdict

- **Best label by net money (measured): `risk_adj_kmatched_causal`** with pooled 0.0216 per fold (worst fold -0.2182, 272 trades, cash fraction 0.813), vs base `base_2pct_5d` at 0.0137 (Δ 0.0079, paired t 1.33, p 0.1864, wins 31.2% of folds, better on 5/7 tickers).
- Statistical honesty: the best-vs-base delta is NOT significant at |t|>=2 and p<0.05 (t = 1.33, p = 0.1864 on 112 paired folds). With this noise level the ranking among close arms is not distinguishable from luck.
- Buy & hold mean/fold is 0.0607: the best arm still trails it on average.
- **Common-label AUC** (comparable across arms, the traded event): base 0.5878, best `base_2pct_5d` at 0.5878. No risk-adjusted arm ranks the traded event better than the base label. `risk_adj_k10` shows the split clearly: own-label AUC 0.6021 vs common-label AUC 0.5490 -- ranking skill on the vol-normalized event does not transfer to the event the money engine trades.
- Base-rate control: at an exactly matched base rate (0.3535), the vol-normalized label nets 0.0129 vs base 0.0137 (Δ -0.0008, t -0.14): the normalization alone changes nothing. The only arm above base is `risk_adj_kmatched_causal` (Δ 0.0079), whose base rate is higher (0.4005 vs 0.3535) and whose common-label AUC is lower (0.5829 vs 0.5878): it trades more, not better.
- Secondary daily-band engine ranks `risk_adj_kmatched_causal` first (same arm as the 5d engine: the conclusion is robust to the money engine).
- Prior context: absolute-threshold/horizon target engineering found `h_10d` best on 16 folds (later not confirmed at t=1.54 on full folds), and no family lifted net over base. Risk-adjusted labels were the last untested target family: this run does not change that conclusion.
- Caveats: (1) the 0.60/0.40 band is not recalibrated per arm, so arms with different base rates are compared under one fixed decision rule (the `kmatched` arm is the base-rate control); (2) sigma_20d is a 20-day sample std and is noisy in calm regimes; (3) AUC(own) is on each arm's own label and is not comparable across arms; (4) one data snapshot, 7 tickers, capped folds -- no regime split.

## Execution notes

- AAPL: features_AAPL_ml_ready.csv, 36 contract features, 4439 usable rows.
- AMZN: features_AMZN_ml_ready.csv, 36 contract features, 4438 usable rows.
- GOOGL: features_GOOGL_ml_ready.csv, 36 contract features, 4439 usable rows.
- META: features_META_ml_ready.csv, 36 contract features, 3084 usable rows.
- MSFT: features_MSFT_ml_ready.csv, 36 contract features, 4439 usable rows.
- NVDA: features_NVDA_ml_ready.csv, 36 contract features, 4439 usable rows.
- TSLA: features_TSLA_ml_ready.csv, 36 contract features, 3561 usable rows.
- max_folds=16: canonical tail truncation, first 16 folds per ticker.
- Base label check vs interim `target`: 0 mismatches over 28804 rows (exact match).
- kmatched k (full match) per ticker: AAPL=0.5862, AMZN=0.4866, GOOGL=0.5811, META=0.4796, MSFT=0.6537, NVDA=0.3684, TSLA=0.2861
- kmatched_causal k (fold-1 train window only) per ticker: AAPL=0.4398, AMZN=0.2773, GOOGL=0.4743, META=0.4832, MSFT=0.5261, NVDA=0.2473, TSLA=0.2300
- Reproduction: 112 (ticker, fold) points compared with the canonical report.
- Runtime: 122.2s. RF n_estimators=100, seed=42, max_folds=16, cost/side=0.0015, arms=5.

## How to reproduce

```bash
uv run python docs/research/risk_adjusted_target_ab.py
```
