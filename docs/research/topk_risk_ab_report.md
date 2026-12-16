# Risk overlays on the top-k weekly allocation (experiment on idea #2)

> **Real data**, one shared OOF probability pass per ticker on the canonical folds (train=500, test=63, step=63, embargo=5, RF(100, `class_weight='balanced')` per fold, seed=42), then every overlay applied analytically to the same probabilities. Experiment only: no production code was changed.

## Question and pre-stated design

The top-k experiment got `top2_weekly` within 2 pts of equal-weight buy & hold in the mean (0.0860 vs 0.0940/fold, 90.6 % of the gap closed) but its worst fold was -0.4659 vs B&H -0.2321, and the ranking does not clear the random-rotation control. This experiment takes the two best top-k variants and adds risk overlays - inverse-vol sizing inside the selection, volatility targeting, a drawdown stop, and combinations - and asks the pre-stated question:

> Does an overlay **keep >= 80 % of the gap closure** (absolute gap closed >= 0.80) **while its worst fold beats B&H EW's worst fold**?

- Portfolio timeline: intersection of the 7 tickers' OOF test dates = 2015-12-21 .. 2025-12-29 (2520 common dates), cut into 39 non-overlapping 63-trading-day portfolio folds starting at the first common date; 62 trailing decision days are not scored. Each fold starts flat.
- Accounting: a decision at close t sets weights w_t earning the t -> t+1 return; every weight change costs 0.0015 x |dw| (15 bps/side); no fold-end liquidation. Net/fold = gross - cost.
- Causal discipline: the only in-fold estimates are trailing 20-day windows ending at the decision date. The vol target and the drawdown threshold are calibrated on the trailing 500-day OOF history before each fold (the canonical train length), never on the evaluated fold. Folds with < 40 history days run the overlay inactive (exposure 1, no stop).
- Benchmarks on the same folds: equal-weight buy & hold of the 7 names (primary = daily-rebalanced compounded), the current band baseline, and `ew_all` (always equal weight, paying entry cost).

## Overlay definitions

| variant | rule |
|---|---|
| `top2_weekly` | starting point of the top-k experiment: top-k by p, re-ranked every 5 days, equal weight 1/k |
| `top3_weekly` | starting point of the top-k experiment: top-k by p, re-ranked every 5 days, equal weight 1/k |
| `_invvol` | inside the selection, at each rebalance w_i ~ 1/sigma_i (trailing 20d realized vol, normalized); equal in between |
| `_voltarget` | exposure e_t = clip(target_vol / trailing 20d portfolio vol, 0.25, 1.0); target_vol = median 20d vol of the base strategy on the trailing 500-day OOF history before the fold |
| `_ddstop` | exposure 0 while base top-k drawdown from running peak > theta (95th pct of daily drawdowns on the same trailing history), re-enter above theta/2 |
| `_combo` | inv-vol weights x vol-target exposure |
| _combo_dd | inv-vol weights x vol-target exposure x drawdown stop |

## Reproduction check

`shipped` = `scripts/walk_forward_canonical.py` on the current snapshot (net mean per ticker); `canonical` = the per-ticker B&H mean published in `reports/walk_forward_canonical.md`.

| ticker | folds | net (this run) | net (shipped) | diff | B&H (this run) | B&H (canonical) |
|---|---:|---:|---:|---:|---:|---:|
| AAPL | 62 | -0.0011 | -0.0011 | -0.0000 | 0.0644 | 0.0644 |
| AMZN | 62 | -0.0067 | -0.0067 | 0.0000 | 0.0692 | 0.0692 |
| GOOGL | 62 | -0.0053 | -0.0053 | 0.0000 | 0.0593 | 0.0593 |
| META | 40 | 0.0022 | 0.0022 | -0.0000 | 0.0745 | 0.0745 |
| MSFT | 62 | 0.0057 | 0.0057 | 0.0000 | 0.0537 | 0.0537 |
| NVDA | 62 | 0.0178 | 0.0178 | 0.0000 | 0.1402 | 0.1402 |
| TSLA | 48 | 0.0490 | 0.0490 | 0.0000 | 0.1061 | 0.1061 |

Max |diff| vs shipped script: 0.0000; per-ticker B&H vs canonical: 0.0000. The OOF pass reproduces the shipped canonical script exactly on this snapshot, so folds, model and accounting are the canonical ones.

## Portfolio results (pooled over folds)

Folds: 39 | B&H EW (compounded) mean/std/min: 0.0940 / 0.1565 / -0.2321 (top-k reference: 0.0940 / 0.1565 / -0.2321) | B&H EW arithmetic mean: 0.0902 | B&H EW no-rebalance mean: 0.0951

Turnover = mean |dw| sides per fold; exposure = mean invested fraction; Sharpe proxy = mean/std (per fold, not annualized); gap closed = (variant - baseline) / (B&H - baseline); retention = (variant - baseline) / (top{k}_weekly - baseline) for the same k.

### Risk / return

| variant | net mean | net std | worst fold | Sharpe proxy | gross mean | cost mean | turnover/fold | exposure |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline_band | 0.0093 | 0.0365 | -0.0796 | 0.25 | 0.0112 | 0.0019 | 1.27 | 0.145 |
| ew_all | 0.0887 | 0.1447 | -0.2414 | 0.61 | 0.0902 | 0.0015 | 1.00 | 1.000 |
| top2_weekly | 0.0860 | 0.1940 | -0.4659 | 0.44 | 0.1020 | 0.0160 | 10.67 | 1.000 |
| top2_weekly_invvol | 0.0774 | 0.1899 | -0.4749 | 0.41 | 0.0961 | 0.0186 | 12.42 | 1.000 |
| top2_weekly_voltarget | 0.0743 | 0.1511 | -0.2874 | 0.49 | 0.0899 | 0.0156 | 10.41 | 0.867 |
| top2_weekly_ddstop | 0.0787 | 0.1788 | -0.3323 | 0.44 | 0.0946 | 0.0159 | 10.62 | 0.938 |
| top2_weekly_combo | 0.0699 | 0.1533 | -0.3066 | 0.46 | 0.0875 | 0.0177 | 11.77 | 0.900 |
| top2_weekly_combo_dd | 0.0675 | 0.1438 | -0.2610 | 0.47 | 0.0849 | 0.0173 | 11.55 | 0.862 |
| top3_weekly | 0.0781 | 0.1640 | -0.3520 | 0.48 | 0.0910 | 0.0129 | 8.61 | 1.000 |
| top3_weekly_invvol | 0.0680 | 0.1552 | -0.3216 | 0.44 | 0.0836 | 0.0155 | 10.36 | 1.000 |
| top3_weekly_voltarget | 0.0677 | 0.1351 | -0.2840 | 0.50 | 0.0805 | 0.0128 | 8.52 | 0.868 |
| top3_weekly_ddstop | 0.0711 | 0.1552 | -0.3191 | 0.46 | 0.0838 | 0.0127 | 8.48 | 0.929 |
| top3_weekly_combo | 0.0597 | 0.1320 | -0.2616 | 0.45 | 0.0745 | 0.0148 | 9.88 | 0.903 |
| top3_weekly_combo_dd | 0.0583 | 0.1272 | -0.2616 | 0.46 | 0.0727 | 0.0144 | 9.62 | 0.857 |

### Relative to the base variants, EW and B&H

| variant | gap vs B&H | gap closed | retention | Δ vs base (mean, t, win%) | Δ vs top2_weekly (mean, t) | Δ vs ew_all (mean, t) | Δ vs B&H (mean, t) |
|---|---:|---:|---:|---|---|---|---|
| ew_all | -0.0053 | 93.7% | 115.3% | 0.0106 (t=0.98, 41.0%) | 0.0026 (t=0.18) | 0.0000 (t=—) | -0.0053 (t=-1.81) |
| top2_weekly | -0.0080 | 90.6% | — | — (base) | — (ref) | -0.0026 (t=-0.18) | -0.0080 (t=-0.54) |
| top2_weekly_invvol | -0.0166 | 80.5% | 88.8% | -0.0086 (t=-1.81, 38.5%) | -0.0086 (t=-1.81) | -0.0112 (t=-0.75) | -0.0166 (t=-1.08) |
| top2_weekly_voltarget | -0.0197 | 76.8% | 84.7% | -0.0117 (t=-1.20, 28.2%) | -0.0117 (t=-1.20) | -0.0143 (t=-1.18) | -0.0197 (t=-1.52) |
| top2_weekly_ddstop | -0.0153 | 82.0% | 90.5% | -0.0073 (t=-0.53, 7.7%) | -0.0073 (t=-0.53) | -0.0099 (t=-0.64) | -0.0153 (t=-1.04) |
| top2_weekly_combo | -0.0242 | 71.5% | 78.9% | -0.0162 (t=-1.74, 33.3%) | -0.0162 (t=-1.74) | -0.0188 (t=-1.52) | -0.0242 (t=-1.81) |
| top2_weekly_combo_dd | -0.0265 | 68.8% | 75.9% | -0.0185 (t=-1.15, 30.8%) | -0.0185 (t=-1.15) | -0.0211 (t=-1.45) | -0.0265 (t=-1.76) |
| top3_weekly | -0.0159 | 81.2% | — | — (base) | -0.0079 (t=-0.94) | -0.0106 (t=-0.98) | -0.0159 (t=-1.38) |
| top3_weekly_invvol | -0.0260 | 69.4% | 85.4% | -0.0101 (t=-2.66, 38.5%) | -0.0180 (t=-1.75) | -0.0206 (t=-1.99) | -0.0260 (t=-2.27) |
| top3_weekly_voltarget | -0.0263 | 68.9% | 84.9% | -0.0104 (t=-1.31, 28.2%) | -0.0184 (t=-1.26) | -0.0210 (t=-1.75) | -0.0263 (t=-1.99) |
| top3_weekly_ddstop | -0.0229 | 72.9% | 89.8% | -0.0070 (t=-0.64, 7.7%) | -0.0150 (t=-0.98) | -0.0176 (t=-1.31) | -0.0229 (t=-1.71) |
| top3_weekly_combo | -0.0343 | 59.5% | 73.2% | -0.0184 (t=-2.31, 28.2%) | -0.0264 (t=-1.83) | -0.0290 (t=-2.53) | -0.0343 (t=-2.67) |
| top3_weekly_combo_dd | -0.0358 | 57.8% | 71.2% | -0.0198 (t=-1.57, 25.6%) | -0.0278 (t=-1.51) | -0.0304 (t=-2.20) | -0.0358 (t=-2.43) |

### Headline test: keeps >= 80 % of the gap while fixing the worst fold?

| variant | gap closed | keeps >=80%? | worst fold | worst > B&H worst? | both? | verdict |
|---|---:|---|---:|---|---|---|
| top2_weekly_invvol | 80.5% | yes | -0.4749 | no | no | returns kept, tail not better than B&H |
| top2_weekly_voltarget | 76.8% | no | -0.2874 | no | no | neither |
| top2_weekly_ddstop | 82.0% | yes | -0.3323 | no | no | returns kept, tail not better than B&H |
| top2_weekly_combo | 71.5% | no | -0.3066 | no | no | neither |
| top2_weekly_combo_dd | 68.8% | no | -0.2610 | no | no | neither |
| top3_weekly_invvol | 69.4% | no | -0.3216 | no | no | neither |
| top3_weekly_voltarget | 68.9% | no | -0.2840 | no | no | neither |
| top3_weekly_ddstop | 72.9% | no | -0.3191 | no | no | neither |
| top3_weekly_combo | 59.5% | no | -0.2616 | no | no | neither |
| top3_weekly_combo_dd | 57.8% | no | -0.2616 | no | no | neither |

## Random top-k control (does the ranking select anything?)

Monte Carlo over 200 random draws of a k-name weekly rotation (same 5-day schedule and costs). The overlays do not change the selection, so this control applies to them all: if the real ranking sat inside this distribution, no overlay can turn concentration beta into skill.

| k | random net mean (MC) | p5 | p50 | p95 | real top-k weekly | P(random >= real) |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.0629 | 0.0409 | 0.0619 | 0.0877 | 0.0860 | 0.070 |
| 3 | 0.0670 | 0.0501 | 0.0671 | 0.0833 | 0.0781 | 0.135 |

## Verdicts

Pre-stated bar: keeps >= 80% of the gap (absolute gap closed) AND worst fold better than B&H EW's (-0.2321).

- `top2_weekly`: net 0.0860 (Sharpe proxy 0.44), worst fold -0.4659, gap closed 90.6%, MC p-value 0.070.
- `top2_weekly_invvol`: net 0.0774 (-10.0% vs base), worst fold -0.4749 (base -0.4659), gap closed 80.5%, retention 88.8%, mean exposure 1.00, gross/exposure ratio vs base 0.94.
- `top2_weekly_voltarget`: net 0.0743 (-13.6% vs base), worst fold -0.2874 (base -0.4659), gap closed 76.8%, retention 84.7%, mean exposure 0.87, gross/exposure ratio vs base 1.02.
- `top2_weekly_ddstop`: net 0.0787 (-8.5% vs base), worst fold -0.3323 (base -0.4659), gap closed 82.0%, retention 90.5%, mean exposure 0.94, gross/exposure ratio vs base 0.99.
- `top2_weekly_combo`: net 0.0699 (-18.8% vs base), worst fold -0.3066 (base -0.4659), gap closed 71.5%, retention 78.9%, mean exposure 0.90, gross/exposure ratio vs base 0.95.
- `top2_weekly_combo_dd`: net 0.0675 (-21.5% vs base), worst fold -0.2610 (base -0.4659), gap closed 68.8%, retention 75.9%, mean exposure 0.86, gross/exposure ratio vs base 0.97.
- `top3_weekly`: net 0.0781 (Sharpe proxy 0.48), worst fold -0.3520, gap closed 81.2%, MC p-value 0.135.
- `top3_weekly_invvol`: net 0.0680 (-12.9% vs base), worst fold -0.3216 (base -0.3520), gap closed 69.4%, retention 85.4%, mean exposure 1.00, gross/exposure ratio vs base 0.92.
- `top3_weekly_voltarget`: net 0.0677 (-13.3% vs base), worst fold -0.2840 (base -0.3520), gap closed 68.9%, retention 84.9%, mean exposure 0.87, gross/exposure ratio vs base 1.02.
- `top3_weekly_ddstop`: net 0.0711 (-9.0% vs base), worst fold -0.3191 (base -0.3520), gap closed 72.9%, retention 89.8%, mean exposure 0.93, gross/exposure ratio vs base 0.99.
- `top3_weekly_combo`: net 0.0597 (-23.6% vs base), worst fold -0.2616 (base -0.3520), gap closed 59.5%, retention 73.2%, mean exposure 0.90, gross/exposure ratio vs base 0.91.
- `top3_weekly_combo_dd`: net 0.0583 (-25.4% vs base), worst fold -0.2616 (base -0.3520), gap closed 57.8%, retention 71.2%, mean exposure 0.86, gross/exposure ratio vs base 0.93.

- Best overlay by net mean/fold: `top2_weekly_ddstop` at 0.0787 vs its base 0.0860, B&H EW 0.0940. Overlays passing the headline test: none.
- Tail vs return: B&H EW worst fold is -0.2321; the best overlay's is -0.3323. The overlays do not fix the tail relative to B&H.
- Worst folds: B&H EW fold 25 (2022-03-24), `top2_weekly` fold 25 (2022-03-24), `top3_weekly` fold 25 (2022-03-24), best overlay `top2_weekly_ddstop` fold 27 (2022-09-23).
- EW context: `ew_all` (no selection at all, entry cost only) nets 0.0887 with worst fold -0.2414 - higher mean than every top-k variant and every overlay, and a better worst fold than all of them. The selection and its overlays do not beat simply holding the 7 names.
- Sharpe proxy: B&H EW 0.60, `ew_all` 0.61, base `top2_weekly` 0.44 / `top3_weekly` 0.48; best overlay 0.50. The overlays lift the base's Sharpe proxy, mostly by cutting std, but stay below plain equal weight.
- Trade-off: the best worst fold any overlay reaches is -0.2610 (`top2_weekly_combo_dd`, gap closed 68.8%); the tail-improving overlay that keeps the most mean is `top2_weekly_ddstop` (gap closed 82.0%, worst -0.3323). Neither reaches B&H's worst fold (-0.2321): every point of tail improvement is paid with mean.
- Proportionality check (vol target): gross ratio / mean exposure = `top2_weekly_voltarget` 1.02 (exposure 0.87), `top3_weekly_voltarget` 1.02 (exposure 0.87). A value near 1 means the overlay mostly scales the base down with exposure; below 1 means it also improves the return per unit of exposure (risk timing), above 1 the opposite.
- Honest read: an overlay that beats B&H's worst fold by simply holding less is de-risking, not robustness - the gap-closure retention column is what separates the two. And the control still applies: the selection itself is not distinguishable from a random top-k rotation, so an overlay can only help the risk side, not create ranking skill.

## Execution notes

- AAPL: features_AAPL_ml_ready.csv, 36 features, 4439 usable rows.
- AMZN: features_AMZN_ml_ready.csv, 36 features, 4438 usable rows.
- GOOGL: features_GOOGL_ml_ready.csv, 36 features, 4439 usable rows.
- META: features_META_ml_ready.csv, 36 features, 3084 usable rows.
- MSFT: features_MSFT_ml_ready.csv, 36 features, 4439 usable rows.
- NVDA: features_NVDA_ml_ready.csv, 36 features, 4439 usable rows.
- TSLA: features_TSLA_ml_ready.csv, 36 features, 3561 usable rows.
- AAPL: 62 folds through the shared OOF pass.
- AMZN: 62 folds through the shared OOF pass.
- GOOGL: 62 folds through the shared OOF pass.
- META: 40 folds through the shared OOF pass.
- MSFT: 62 folds through the shared OOF pass.
- NVDA: 62 folds through the shared OOF pass.
- TSLA: 48 folds through the shared OOF pass.
- Train-window calibration (mean over folds): target vol 0.0190 (daily), drawdown threshold 0.2635, stop days 6.7%, vol-target exposure 0.87, combo exposure 0.90.
- Overlay inactive folds (< 40 history days): 2 of 78 fold-k cells.
- Runtime (single OOF pass per ticker, all variants analytic): 84.0s. n_estimators=100, seed=42, max_folds=None.
- Cost per side: 0.0015. Tickers: AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA.

## How to reproduce

```bash
uv run python docs/research/topk_risk_ab.py
```
