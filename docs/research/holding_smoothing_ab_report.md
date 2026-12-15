# Holding-period / smoothing A/B on canonical WF folds (W1 experiment)

> **Real data**, one shared OOF probability pass per ticker on the canonical folds of `reports/walk_forward_canonical.md` (train=500, test=63, step=63, embargo=5, RF(100, `class_weight='balanced')` per fold, seed=42). Experiment only: no production code was changed.

## Variants (precise definitions)

Decision at close of day t from OOF probability p_t earns the t->t+1 return; each fold starts flat; every in-fold position change (including initial entry) costs 0.0015 (15 bps/side); no fold-end liquidation cost. Net/fold = gross - cost.

| variant | rule |
|---|---|
| `daily` (baseline) | enter p>=0.60, exit p<=0.40, else hold; checked daily |
| `min_hold_5d` | enter p>=0.60; exit p<=0.40 only after >=5 earned holding days; kill-switch exit at p<=0.20 regardless of holding time |
| `hysteresis_wide` | enter p>=0.65, exit p<=0.35, else hold; checked daily |
| `smoothed_5d` | 5d rolling mean of p within fold (min_periods=1), then daily 0.60/0.40 rule |

Note on the baseline label: the published canonical rule is long iff the previous day's RF *prediction* is 1 (p>0.5), not a 0.60/0.40 band. `daily` above is the probability-band daily-churn rule specified for this experiment; the exact canonical rule is reproduced separately below as a check.

## Reproduction check vs published canonical WF

| ticker | folds | canonical net mean (this run) | published | diff | B&H mean (this run) | published |
|---|---:|---:|---:|---:|---:|---:|
| AAPL | 62 | -0.0010 | -0.0010 | -0.0000 | 0.0644 | 0.0644 |
| AMZN | 65 | 0.0004 | 0.0004 | 0.0000 | 0.0714 | 0.0714 |
| GOOGL | 62 | 0.0059 | 0.0059 | 0.0000 | 0.0593 | 0.0593 |
| META | 40 | 0.0037 | 0.0037 | -0.0000 | 0.0745 | 0.0745 |
| MSFT | 62 | 0.0073 | 0.0073 | -0.0000 | 0.0537 | 0.0537 |
| NVDA | 62 | 0.0152 | 0.0152 | -0.0000 | 0.1402 | 0.1402 |
| TSLA | 48 | 0.0363 | 0.0363 | -0.0000 | 0.1061 | 0.1061 |

Max |diff| on canonical net mean across tickers: 0.0000. A near-zero max diff confirms this OOF pass uses the identical folds/model as the canonical report.

## Per-ticker results (net return per fold)

Each cell: mean / std / min of per-fold net. Turnover = position-change sides per fold (mean); trades = total sides over the ticker's folds; cash = mean fraction of decision days flat.

### AAPL (39 features, 4439 rows, 62 folds)

| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | cash frac | vs B&H mean gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| daily | 0.0048 | 0.0496 | -0.1616 | 0.0067 | 0.0019 | 1.27 | 79 | 0.845 | -0.0596 |
| min_hold_5d | 0.0025 | 0.0476 | -0.1616 | 0.0044 | 0.0018 | 1.23 | 76 | 0.842 | -0.0619 |
| hysteresis_wide | 0.0092 | 0.0397 | -0.0811 | 0.0102 | 0.0010 | 0.66 | 41 | 0.884 | -0.0552 |
| smoothed_5d | 0.0116 | 0.0378 | -0.1145 | 0.0125 | 0.0008 | 0.56 | 35 | 0.866 | -0.0528 |

### AMZN (39 features, 4638 rows, 65 folds)

| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | cash frac | vs B&H mean gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| daily | 0.0065 | 0.0696 | -0.2566 | 0.0083 | 0.0018 | 1.20 | 78 | 0.851 | -0.0649 |
| min_hold_5d | 0.0043 | 0.0690 | -0.2566 | 0.0060 | 0.0016 | 1.09 | 71 | 0.843 | -0.0670 |
| hysteresis_wide | 0.0040 | 0.0495 | -0.1602 | 0.0049 | 0.0009 | 0.57 | 37 | 0.880 | -0.0673 |
| smoothed_5d | 0.0065 | 0.0420 | -0.1372 | 0.0072 | 0.0007 | 0.45 | 29 | 0.892 | -0.0649 |

### GOOGL (31 features, 4439 rows, 62 folds)

| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | cash frac | vs B&H mean gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| daily | 0.0016 | 0.0286 | -0.0888 | 0.0031 | 0.0015 | 1.00 | 62 | 0.897 | -0.0578 |
| min_hold_5d | 0.0008 | 0.0328 | -0.0963 | 0.0021 | 0.0014 | 0.90 | 56 | 0.887 | -0.0586 |
| hysteresis_wide | 0.0018 | 0.0198 | -0.0736 | 0.0025 | 0.0007 | 0.45 | 28 | 0.924 | -0.0575 |
| smoothed_5d | 0.0032 | 0.0170 | -0.0431 | 0.0036 | 0.0004 | 0.27 | 17 | 0.930 | -0.0561 |

### META (39 features, 3084 rows, 40 folds)

| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | cash frac | vs B&H mean gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| daily | 0.0178 | 0.0566 | -0.1442 | 0.0194 | 0.0016 | 1.07 | 43 | 0.906 | -0.0567 |
| min_hold_5d | 0.0206 | 0.0592 | -0.1442 | 0.0222 | 0.0016 | 1.07 | 43 | 0.898 | -0.0539 |
| hysteresis_wide | 0.0135 | 0.0525 | -0.1442 | 0.0144 | 0.0010 | 0.65 | 26 | 0.918 | -0.0610 |
| smoothed_5d | 0.0029 | 0.0704 | -0.3324 | 0.0038 | 0.0009 | 0.60 | 24 | 0.915 | -0.0716 |

### MSFT (39 features, 4439 rows, 62 folds)

| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | cash frac | vs B&H mean gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| daily | 0.0097 | 0.0353 | -0.1131 | 0.0111 | 0.0014 | 0.90 | 56 | 0.911 | -0.0440 |
| min_hold_5d | 0.0096 | 0.0350 | -0.1131 | 0.0109 | 0.0013 | 0.84 | 52 | 0.906 | -0.0441 |
| hysteresis_wide | 0.0022 | 0.0363 | -0.1590 | 0.0029 | 0.0007 | 0.47 | 29 | 0.917 | -0.0515 |
| smoothed_5d | 0.0014 | 0.0240 | -0.0889 | 0.0018 | 0.0004 | 0.29 | 18 | 0.916 | -0.0523 |

### NVDA (39 features, 4439 rows, 62 folds)

| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | cash frac | vs B&H mean gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| daily | 0.0160 | 0.0880 | -0.2335 | 0.0186 | 0.0026 | 1.73 | 107 | 0.760 | -0.1243 |
| min_hold_5d | 0.0208 | 0.0899 | -0.2335 | 0.0232 | 0.0024 | 1.58 | 98 | 0.747 | -0.1194 |
| hysteresis_wide | 0.0149 | 0.0900 | -0.2584 | 0.0162 | 0.0012 | 0.82 | 51 | 0.769 | -0.1253 |
| smoothed_5d | 0.0092 | 0.0943 | -0.2584 | 0.0103 | 0.0011 | 0.73 | 45 | 0.776 | -0.1310 |

### TSLA (39 features, 3561 rows, 48 folds)

| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | cash frac | vs B&H mean gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| daily | 0.0582 | 0.1265 | -0.1805 | 0.0605 | 0.0023 | 1.54 | 74 | 0.702 | -0.0479 |
| min_hold_5d | 0.0597 | 0.1258 | -0.1805 | 0.0620 | 0.0023 | 1.54 | 74 | 0.697 | -0.0464 |
| hysteresis_wide | 0.0373 | 0.1048 | -0.2730 | 0.0387 | 0.0014 | 0.92 | 44 | 0.707 | -0.0688 |
| smoothed_5d | 0.0415 | 0.1096 | -0.2730 | 0.0428 | 0.0013 | 0.88 | 42 | 0.725 | -0.0646 |

## Pooled comparison (all folds, equal weight per fold)

Folds pooled: 401 | B&H mean/std/min: 0.0808 / 0.1936 / -0.3540

| variant | net mean | net std | net min | gross mean | cost mean | turnover/fold | trades total | cash frac | gap vs B&H | paired Δ vs daily (mean, t, win%) | tickers beating daily | tickers beating B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| daily | 0.0147 | 0.0716 | -0.2566 | 0.0166 | 0.0019 | 1.24 | 499 | 0.840 | -0.0661 | — (baseline) | — | 0 |
| min_hold_5d | 0.0151 | 0.0723 | -0.2566 | 0.0169 | 0.0018 | 1.17 | 470 | 0.832 | -0.0657 | 0.0004 (t=0.50, 8.0%) | 3 | 0 |
| hysteresis_wide | 0.0108 | 0.0617 | -0.2730 | 0.0118 | 0.0010 | 0.64 | 256 | 0.859 | -0.0700 | -0.0039 (t=-1.60, 19.0%) | 2 | 0 |
| smoothed_5d | 0.0102 | 0.0635 | -0.3324 | 0.0110 | 0.0008 | 0.52 | 210 | 0.862 | -0.0706 | -0.0045 (t=-1.58, 20.0%) | 2 | 0 |

## Verdict

Pre-stated materiality bar: pooled mean Δ vs `daily` >= +0.005/fold, paired t >= 2, and better mean net than `daily` on >=4/7 tickers.

- `min_hold_5d` vs `daily`: pooled Δmean 0.0004 (t=0.50, win 8.0% of folds), beats daily on 3/7 tickers, beats B&H on 0/7 tickers -> not materially better than churn by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers).
- `hysteresis_wide` vs `daily`: pooled Δmean -0.0039 (t=-1.60, win 19.0% of folds), beats daily on 2/7 tickers, beats B&H on 0/7 tickers -> not materially better than churn by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers).
- `smoothed_5d` vs `daily`: pooled Δmean -0.0045 (t=-1.58, win 20.0% of folds), beats daily on 2/7 tickers, beats B&H on 0/7 tickers -> not materially better than churn by the pre-stated bar (Δ>=+50bps/fold, t>=2, >=4/7 tickers).
- Closest variant to pooled B&H (0.0808 mean/fold): `min_hold_5d` at 0.0151 (gap -0.0657). None of the variants is judged 'approaching B&H' unless its pooled gap is small relative to the daily baseline's gap and it beats B&H on a majority of tickers; see the pooled table.
- Cost side: compare `cost mean` and `turnover/fold` across variants in the pooled table — a variant that only cuts cost/gross share but still trails B&H is a cheaper failure, not an improvement (audit W1 criterion).

## Execution notes

- AAPL: features_AAPL_ml_ready.csv, 39 features, 4439 usable rows.
- AMZN: features_AMZN_ml_ready.csv, 39 features, 4638 usable rows.
- GOOGL: features_GOOGL_ml_ready.csv, 31 features, 4439 usable rows.
- META: features_META_ml_ready.csv, 39 features, 3084 usable rows.
- MSFT: features_MSFT_ml_ready.csv, 39 features, 4439 usable rows.
- NVDA: features_NVDA_ml_ready.csv, 39 features, 4439 usable rows.
- TSLA: features_TSLA_ml_ready.csv, 39 features, 3561 usable rows.
- AAPL: 62 folds through the shared OOF pass.
- AMZN: 65 folds through the shared OOF pass.
- GOOGL: 62 folds through the shared OOF pass.
- META: 40 folds through the shared OOF pass.
- MSFT: 62 folds through the shared OOF pass.
- NVDA: 62 folds through the shared OOF pass.
- TSLA: 48 folds through the shared OOF pass.
- Runtime (single OOF pass, all variants analytic): 93.4s. n_estimators=100, seed=42, max_folds=None.
- Cost per side: 0.0015.

## How to reproduce

```bash
uv run python docs/research/holding_smoothing_ab.py
```
