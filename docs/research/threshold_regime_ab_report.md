# Threshold / regime decision-layer A/B on canonical WF folds

> **Real data**, one shared OOF probability pass per ticker on the canonical folds of `reports/walk_forward_canonical.md` (train=500, test=63, step=63, embargo=5, RF(100, `class_weight='balanced')` per fold, seed=42). Experiment only: no production code was changed.

## Variants (pre-registered definitions)

Decision at close of day t from OOF probability p_t earns the t->t+1 return; each fold starts flat; each position change costs 0.0015 (15 bps) times the traded notional (`|Δposition|`, i.e. one full side for binary switches, half a side for a 1.0 -> 0.5 exposure change); no fold-end liquidation cost. Net/fold = gross - cost.

| variant | rule |
|---|---|
| `base` (baseline) | fixed band: enter p>=0.60, exit p<=0.40, else hold; daily |
| `thr` | entry threshold from {0.50, 0.525, ..., 0.75} maximizing NET on the expanding prior OOF folds (exit fixed 0.40), then applied to the test fold |
| `reg` | band position x volatility-phase factor: low vol 1.0, mid 0.75, high 0.5; tercile cut points from the fold's TRAIN window only, 21d causal vol |
| `combo` | `thr` selection re-run on the regime-scaled net of prior OOF folds, then regime scaling applied to the test fold |

## Threshold-selection protocol (no test leakage)

- For test fold k, the selection window is the concatenation of the OOF predictions of folds 0..k-1 (each prior test block is 63 days, immediately preceding the current test block in time; no current-test information is used). Selection needs >= 2 prior folds; before that the baseline 0.60 is used.
- Objective: total NET return over the prior folds (each fold starts flat, 0.0015/side). - Constraint: >= 0.5 trades per prior fold on average (max(1, ceil(0.5 x n_prior)) total). If no grid point qualifies, fall back to 0.60.
- Tie-break: closest to 0.60, then smaller threshold (deterministic).

## Reproduction check vs the current canonical WF report

Reference parsed from `reports/walk_forward_canonical.md` (refreshed on the frozen interim schema). The earlier holding/smoothing report predates that schema freeze, so its hardcoded reference constants are stale and are not used here.

| ticker | folds run | folds published | canonical net mean (this run) | published | diff | B&H mean (this run) | published |
|---|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 62 | 62 | -0.0011 | -0.0011 | -0.0000 | 0.0644 | 0.0644 |
| AMZN | 62 | 62 | -0.0067 | -0.0067 | 0.0000 | 0.0692 | 0.0692 |
| GOOGL | 62 | 62 | -0.0053 | -0.0053 | 0.0000 | 0.0593 | 0.0593 |
| META | 40 | 40 | 0.0022 | 0.0022 | -0.0000 | 0.0745 | 0.0745 |
| MSFT | 62 | 62 | 0.0057 | 0.0057 | 0.0000 | 0.0537 | 0.0537 |
| NVDA | 62 | 62 | 0.0178 | 0.0178 | 0.0000 | 0.1402 | 0.1402 |
| TSLA | 48 | 48 | 0.0490 | 0.0490 | 0.0000 | 0.1061 | 0.1061 |

Max |diff| on canonical net mean across tickers: 0.0000. A near-zero max diff confirms this OOF pass uses the identical folds/model as the canonical report.

## Threshold stability over folds

Selected entry threshold per ticker over its test folds (`thr` variant; 0.600 means the baseline was used, either as fallback or by choice). `% edge` = share of folds at the grid boundary 0.50 or 0.75; `mean |Δτ|` = mean absolute change between consecutive folds.

| ticker | folds | optimized folds | τ mean | τ std | τ min | τ max | τ last | % at 0.50 | % at 0.75 | % = 0.60 | mean \|Δτ\| |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 62 | 60 | 0.616 | 0.042 | 0.525 | 0.650 | 0.525 | 0.0% | 0.0% | 21.0% | 0.007 |
| AMZN | 62 | 60 | 0.508 | 0.032 | 0.500 | 0.650 | 0.500 | 93.5% | 0.0% | 3.2% | 0.007 |
| GOOGL | 62 | 60 | 0.526 | 0.044 | 0.500 | 0.600 | 0.600 | 74.2% | 0.0% | 25.8% | 0.003 |
| META | 40 | 38 | 0.522 | 0.029 | 0.500 | 0.600 | 0.600 | 40.0% | 0.0% | 10.0% | 0.005 |
| MSFT | 62 | 60 | 0.513 | 0.028 | 0.500 | 0.650 | 0.525 | 72.6% | 0.0% | 3.2% | 0.007 |
| NVDA | 62 | 60 | 0.522 | 0.018 | 0.500 | 0.600 | 0.500 | 22.6% | 0.0% | 3.2% | 0.002 |
| TSLA | 48 | 46 | 0.517 | 0.046 | 0.500 | 0.700 | 0.500 | 85.4% | 0.0% | 4.2% | 0.016 |

Full per-fold series (fold:τ, 12 per line):

**AAPL**

```
0:0.600 1:0.600 2:0.550 3:0.550 4:0.575 5:0.550 6:0.550 7:0.550 8:0.550 9:0.550 10:0.550 11:0.550
12:0.600 13:0.600 14:0.600 15:0.600 16:0.600 17:0.600 18:0.600 19:0.600 20:0.600 21:0.650 22:0.650 23:0.650
24:0.650 25:0.650 26:0.650 27:0.650 28:0.650 29:0.650 30:0.650 31:0.650 32:0.650 33:0.650 34:0.650 35:0.650
36:0.650 37:0.650 38:0.650 39:0.650 40:0.650 41:0.650 42:0.650 43:0.650 44:0.650 45:0.650 46:0.650 47:0.650
48:0.600 49:0.600 50:0.625 51:0.650 52:0.650 53:0.650 54:0.650 55:0.625 56:0.625 57:0.625 58:0.625 59:0.525
60:0.525 61:0.525
```

**AMZN**

```
0:0.600 1:0.600 2:0.500 3:0.500 4:0.500 5:0.500 6:0.500 7:0.500 8:0.500 9:0.500 10:0.500 11:0.500
12:0.500 13:0.500 14:0.500 15:0.500 16:0.500 17:0.500 18:0.500 19:0.500 20:0.500 21:0.500 22:0.500 23:0.500
24:0.500 25:0.500 26:0.500 27:0.500 28:0.500 29:0.650 30:0.650 31:0.500 32:0.500 33:0.500 34:0.500 35:0.500
36:0.500 37:0.500 38:0.500 39:0.500 40:0.500 41:0.500 42:0.500 43:0.500 44:0.500 45:0.500 46:0.500 47:0.500
48:0.500 49:0.500 50:0.500 51:0.500 52:0.500 53:0.500 54:0.500 55:0.500 56:0.500 57:0.500 58:0.500 59:0.500
60:0.500 61:0.500
```

**GOOGL**

```
0:0.600 1:0.600 2:0.500 3:0.500 4:0.500 5:0.500 6:0.500 7:0.500 8:0.500 9:0.500 10:0.500 11:0.500
12:0.500 13:0.500 14:0.500 15:0.500 16:0.500 17:0.500 18:0.500 19:0.500 20:0.500 21:0.500 22:0.500 23:0.500
24:0.500 25:0.500 26:0.500 27:0.500 28:0.500 29:0.500 30:0.500 31:0.500 32:0.500 33:0.500 34:0.500 35:0.500
36:0.500 37:0.500 38:0.500 39:0.500 40:0.500 41:0.500 42:0.500 43:0.500 44:0.500 45:0.500 46:0.500 47:0.500
48:0.600 49:0.600 50:0.600 51:0.600 52:0.600 53:0.600 54:0.600 55:0.600 56:0.600 57:0.600 58:0.600 59:0.600
60:0.600 61:0.600
```

**META**

```
0:0.600 1:0.600 2:0.525 3:0.525 4:0.525 5:0.525 6:0.525 7:0.525 8:0.525 9:0.500 10:0.500 11:0.500
12:0.500 13:0.500 14:0.500 15:0.500 16:0.500 17:0.500 18:0.500 19:0.500 20:0.500 21:0.500 22:0.500 23:0.500
24:0.500 25:0.525 26:0.525 27:0.525 28:0.525 29:0.525 30:0.525 31:0.525 32:0.525 33:0.525 34:0.525 35:0.525
36:0.525 37:0.525 38:0.600 39:0.600
```

**MSFT**

```
0:0.600 1:0.600 2:0.650 3:0.500 4:0.500 5:0.500 6:0.500 7:0.500 8:0.500 9:0.500 10:0.500 11:0.500
12:0.500 13:0.500 14:0.500 15:0.500 16:0.500 17:0.500 18:0.500 19:0.550 20:0.500 21:0.500 22:0.500 23:0.500
24:0.500 25:0.500 26:0.500 27:0.500 28:0.500 29:0.500 30:0.500 31:0.500 32:0.500 33:0.500 34:0.500 35:0.500
36:0.500 37:0.500 38:0.500 39:0.500 40:0.500 41:0.525 42:0.525 43:0.525 44:0.525 45:0.525 46:0.525 47:0.525
48:0.550 49:0.550 50:0.550 51:0.500 52:0.500 53:0.500 54:0.500 55:0.500 56:0.500 57:0.500 58:0.500 59:0.525
60:0.525 61:0.525
```

**NVDA**

```
0:0.600 1:0.600 2:0.525 3:0.525 4:0.525 5:0.525 6:0.525 7:0.525 8:0.525 9:0.525 10:0.525 11:0.525
12:0.525 13:0.525 14:0.525 15:0.525 16:0.525 17:0.525 18:0.525 19:0.525 20:0.525 21:0.525 22:0.525 23:0.525
24:0.525 25:0.525 26:0.525 27:0.525 28:0.525 29:0.525 30:0.525 31:0.525 32:0.525 33:0.525 34:0.525 35:0.525
36:0.525 37:0.525 38:0.525 39:0.525 40:0.525 41:0.525 42:0.525 43:0.525 44:0.525 45:0.525 46:0.525 47:0.525
48:0.500 49:0.500 50:0.500 51:0.500 52:0.500 53:0.500 54:0.500 55:0.500 56:0.500 57:0.500 58:0.500 59:0.500
60:0.500 61:0.500
```

**TSLA**

```
0:0.600 1:0.600 2:0.500 3:0.500 4:0.700 5:0.700 6:0.500 7:0.575 8:0.575 9:0.500 10:0.500 11:0.500
12:0.500 13:0.500 14:0.500 15:0.500 16:0.500 17:0.500 18:0.500 19:0.550 20:0.500 21:0.500 22:0.500 23:0.500
24:0.500 25:0.500 26:0.500 27:0.500 28:0.500 29:0.500 30:0.500 31:0.500 32:0.500 33:0.500 34:0.500 35:0.500
36:0.500 37:0.500 38:0.500 39:0.500 40:0.500 41:0.500 42:0.500 43:0.500 44:0.500 45:0.500 46:0.500 47:0.500
```

## Per-ticker results (net return per fold)

Each cell: mean / std / worst of per-fold net. Turnover = mean traded notional (`Σ|Δpos|`) per fold; trades = total number of position-change events; cash = mean fraction of decision days flat; exposure = mean position.

### AAPL (36 features, 4439 rows, 62 folds)

| variant | net mean | net std | net worst | gross mean | cost mean | turnover/fold | trades total | cash frac | exposure | gap vs B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 0.0070 | 0.0431 | -0.1662 | 0.0090 | 0.0020 | 1.35 | 84 | 0.862 | 0.138 | -0.0574 |
| thr | 0.0040 | 0.0360 | -0.1662 | 0.0060 | 0.0021 | 1.37 | 85 | 0.876 | 0.124 | -0.0605 |
| reg | 0.0059 | 0.0320 | -0.0831 | 0.0075 | 0.0016 | 1.06 | 112 | 0.862 | 0.097 | -0.0585 |
| combo | 0.0042 | 0.0252 | -0.0831 | 0.0056 | 0.0014 | 0.95 | 94 | 0.887 | 0.083 | -0.0602 |

### AMZN (36 features, 4438 rows, 62 folds)

| variant | net mean | net std | net worst | gross mean | cost mean | turnover/fold | trades total | cash frac | exposure | gap vs B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | -0.0086 | 0.0704 | -0.3567 | -0.0074 | 0.0012 | 0.79 | 49 | 0.935 | 0.065 | -0.0778 |
| thr | -0.0002 | 0.1018 | -0.4801 | 0.0041 | 0.0043 | 2.84 | 176 | 0.844 | 0.156 | -0.0694 |
| reg | -0.0041 | 0.0422 | -0.1905 | -0.0031 | 0.0010 | 0.64 | 62 | 0.935 | 0.045 | -0.0733 |
| combo | -0.0008 | 0.0586 | -0.2646 | 0.0024 | 0.0032 | 2.12 | 202 | 0.846 | 0.106 | -0.0699 |

### GOOGL (36 features, 4439 rows, 62 folds)

| variant | net mean | net std | net worst | gross mean | cost mean | turnover/fold | trades total | cash frac | exposure | gap vs B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 0.0071 | 0.0293 | -0.0554 | 0.0084 | 0.0013 | 0.87 | 54 | 0.918 | 0.082 | -0.0523 |
| thr | 0.0055 | 0.0387 | -0.1105 | 0.0090 | 0.0034 | 2.29 | 142 | 0.861 | 0.139 | -0.0538 |
| reg | 0.0044 | 0.0197 | -0.0413 | 0.0053 | 0.0010 | 0.64 | 65 | 0.918 | 0.056 | -0.0550 |
| combo | 0.0021 | 0.0277 | -0.0816 | 0.0046 | 0.0025 | 1.65 | 157 | 0.867 | 0.097 | -0.0572 |

### META (36 features, 3084 rows, 40 folds)

| variant | net mean | net std | net worst | gross mean | cost mean | turnover/fold | trades total | cash frac | exposure | gap vs B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 0.0195 | 0.0568 | -0.1260 | 0.0213 | 0.0018 | 1.20 | 48 | 0.900 | 0.100 | -0.0550 |
| thr | 0.0170 | 0.0822 | -0.1555 | 0.0207 | 0.0037 | 2.45 | 98 | 0.854 | 0.146 | -0.0574 |
| reg | 0.0118 | 0.0381 | -0.0747 | 0.0131 | 0.0013 | 0.89 | 58 | 0.900 | 0.068 | -0.0627 |
| combo | 0.0101 | 0.0508 | -0.0943 | 0.0126 | 0.0025 | 1.68 | 109 | 0.858 | 0.095 | -0.0644 |

### MSFT (36 features, 4439 rows, 62 folds)

| variant | net mean | net std | net worst | gross mean | cost mean | turnover/fold | trades total | cash frac | exposure | gap vs B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 0.0086 | 0.0330 | -0.0846 | 0.0099 | 0.0013 | 0.87 | 54 | 0.917 | 0.083 | -0.0451 |
| thr | 0.0139 | 0.0452 | -0.0846 | 0.0171 | 0.0032 | 2.13 | 132 | 0.869 | 0.131 | -0.0398 |
| reg | 0.0047 | 0.0218 | -0.0699 | 0.0056 | 0.0009 | 0.62 | 68 | 0.917 | 0.062 | -0.0490 |
| combo | 0.0077 | 0.0270 | -0.0699 | 0.0099 | 0.0022 | 1.50 | 162 | 0.866 | 0.094 | -0.0461 |

### NVDA (36 features, 4439 rows, 62 folds)

| variant | net mean | net std | net worst | gross mean | cost mean | turnover/fold | trades total | cash frac | exposure | gap vs B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 0.0095 | 0.0989 | -0.3080 | 0.0120 | 0.0025 | 1.66 | 103 | 0.775 | 0.225 | -0.1307 |
| thr | 0.0282 | 0.1031 | -0.2736 | 0.0328 | 0.0045 | 3.02 | 187 | 0.705 | 0.295 | -0.1120 |
| reg | 0.0087 | 0.0636 | -0.1540 | 0.0110 | 0.0022 | 1.49 | 155 | 0.775 | 0.158 | -0.1315 |
| combo | 0.0203 | 0.0638 | -0.1368 | 0.0239 | 0.0036 | 2.41 | 239 | 0.708 | 0.205 | -0.1200 |

### TSLA (36 features, 3561 rows, 48 folds)

| variant | net mean | net std | net worst | gross mean | cost mean | turnover/fold | trades total | cash frac | exposure | gap vs B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 0.0406 | 0.1004 | -0.1689 | 0.0428 | 0.0022 | 1.46 | 70 | 0.705 | 0.295 | -0.0654 |
| thr | 0.0521 | 0.1131 | -0.2420 | 0.0571 | 0.0050 | 3.35 | 161 | 0.601 | 0.399 | -0.0540 |
| reg | 0.0245 | 0.0825 | -0.2317 | 0.0266 | 0.0021 | 1.38 | 124 | 0.705 | 0.211 | -0.0816 |
| combo | 0.0327 | 0.1038 | -0.2528 | 0.0372 | 0.0045 | 3.03 | 236 | 0.599 | 0.300 | -0.0734 |

## Pooled comparison (all folds, equal weight per fold)

Folds pooled: 398 | B&H mean/std/worst: 0.0805 / 0.1943 / -0.3655

| variant | net mean | net std | worst fold | gross mean | cost mean | turnover/fold | trades total | cash frac | exposure | gap vs B&H | paired Δ vs base (mean, t, win%) | tickers beating base | tickers beating B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| base | 0.0105 | 0.0674 | -0.3567 | 0.0123 | 0.0017 | 1.16 | 462 | 0.862 | 0.138 | -0.0700 | — (baseline) | — | 0 |
| thr | 0.0160 | 0.0801 | -0.4801 | 0.0197 | 0.0037 | 2.46 | 981 | 0.806 | 0.194 | -0.0645 | 0.0055 (t=2.10, 27.1%) | 4 | 0 |
| reg | 0.0072 | 0.0468 | -0.2317 | 0.0086 | 0.0014 | 0.95 | 644 | 0.862 | 0.097 | -0.0734 | -0.0033 (t=-2.43, 12.1%) | 1 | 0 |
| combo | 0.0102 | 0.0559 | -0.2646 | 0.0130 | 0.0028 | 1.88 | 1199 | 0.809 | 0.137 | -0.0704 | -0.0004 (t=-0.16, 28.1%) | 2 | 0 |

Per-ticker paired Δ vs `base` (mean net delta per fold and its t):

| variant | AAPL Δ (t) | AMZN Δ (t) | GOOGL Δ (t) | META Δ (t) | MSFT Δ (t) | NVDA Δ (t) | TSLA Δ (t) |
|---|---|---|---|---|---|---|---|
| thr | -0.0031 (-1.2) | 0.0084 (1.0) | -0.0015 (-0.4) | -0.0024 (-0.3) | 0.0053 (1.1) | 0.0187 (2.9) | 0.0114 (1.0) |
| reg | -0.0011 (-0.6) | 0.0045 (1.1) | -0.0027 (-1.7) | -0.0077 (-2.1) | -0.0039 (-2.5) | -0.0008 (-0.1) | -0.0161 (-3.1) |
| combo | -0.0028 (-0.9) | 0.0079 (1.3) | -0.0049 (-1.5) | -0.0094 (-1.5) | -0.0010 (-0.3) | 0.0107 (1.5) | -0.0080 (-0.6) |

## Verdict

Pre-stated materiality bar (same as the holding experiment): pooled mean Δ vs `base` >= +0.005/fold, paired t >= 2, and better mean net than `base` on >= 4/7 tickers.

- `thr` vs `base`: pooled Δmean 0.0055 (t=2.10, win 27.1% of folds), beats base on 4/7 tickers -> MATERIALLY BETTER by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers).
- `reg` vs `base`: pooled Δmean -0.0033 (t=-2.43, win 12.1% of folds), beats base on 1/7 tickers -> not materially better by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers).
- `combo` vs `base`: pooled Δmean -0.0004 (t=-0.16, win 28.1% of folds), beats base on 2/7 tickers -> not materially better by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers).

### Honest reading

- The best variant by pooled Δ is `thr` (+0.0055/fold vs baseline); see the verdict lines above for whether it clears the full bar.
- Fragility of that pass: median fold Δ 0.0000, win rate 27.1% of folds, turnover/fold 1.16 -> 2.46. The two best tickers (NVDA, TSLA) contribute 68.7% of the total positive Δ and 1/7 tickers reach a paired t >= 2 on their own. A mean carried by a minority of folds is a much weaker result than the mean alone suggests.
- Threshold stability: across 398 folds the selected τ has mean 0.533, std 0.050, and 55.3% at a grid boundary. The optimizer is unstable, which is itself evidence against trusting a per-fold threshold.
- Regime scaling: cash fraction 0.862 -> 0.862, exposure 0.138 -> 0.097, net std 0.0674 -> 0.0468, worst fold -0.3567 -> -0.2317 (Δ -0.0033, t=-2.43). It damped the tails but gave up more mean than it saved: the factor shrank a positive-exposure stream instead of avoiding crashes.
- B&H context: pooled B&H is 0.0805/fold. No variant beats B&H on any ticker, so nothing here changes the 'no evidenced OOS edge over buy & hold' state.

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
- Runtime (single OOF pass, all decision layers analytic): 83.4s. n_estimators=100, seed=42, max_folds=None, cost/side=0.0015.

## How to reproduce

```bash
uv run python docs/research/threshold_regime_ab.py
```
