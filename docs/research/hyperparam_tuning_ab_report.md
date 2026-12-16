# Walk-forward hyperparameter tuning A/B

> **Experiment only** (no production code touched), real data from `data/interim/features_*_ml_ready.csv`. Same shared fold structure as `reports/walk_forward_canonical.md` (train=500 / test=63 / step=63, embargo=5), reproduced below against the published per-fold table. Per-fold Optuna studies see **only the outer train window** (inner nesting below) - no test leakage. This is a small-sample A/B on a few tickers/folds: read it as directional evidence.

## Question

Does walk-forward (per-fold, causal) hyperparameter tuning of the RandomForest beat the fixed production config `RandomForestClassifier(n_estimators=200, max_depth=5, min_samples_leaf=50, max_features='sqrt', class_weight='balanced')` (`inversion/models/train_model.py::train_rf_model` defaults) out of sample?

## Protocol

- Tickers run: **AAPL, AMZN, GOOGL** (3); folds per ticker capped at **8**; trials per study **20**; inner folds **3**; seed 42; cost 0.0015/side (15 bps).
- Arms, all trained on the identical outer train window and scored on the identical test block: `fixed` = production config; `tuned_causal` = Optuna study per outer fold (TPE seed 42, objective = mean AUC of an inner expanding WF inside the train window) then refit on the full train window with the best params; `tuned_once` = fold 0's best params reused for every later fold of the same ticker.
- Inner nesting (outer train window = 500 rows at `[s, s+500)`, positions relative to `s`): test blocks are the last three contiguous 63-row blocks, each trained from `s` with a 5-row purge before the block - `j=0`: train [0,432) test [437,500); `j=1`: train [0,369) test [374,437); `j=2`: train [0,306) test [311,374). The outer test block starts 5 rows after `s+500`, so no inner row touches it.
- Search space (contains the fixed config; widened from `inversion/tuning/tune_model.py` whose leaf range 1-20 cannot represent the production leaf=50): `n_estimators` 50-250 step 50, `max_depth` 3-12, `min_samples_leaf` 5-60, `max_features` in {sqrt, log2, None}.
- Metrics per fold: AUC, accuracy @0.5, Brier, canonical net strategy return (long when yesterday's prediction is 1, cash otherwise; fold cost = position changes x cost/side). Pooled metrics concatenate all out-of-fold rows; deltas are paired by (ticker, fold). Fold AUCs use only 63 test rows and adjacent folds share 5-day label overlaps, so paired t-stats are optimistic by construction.
- **I18-style adopt gate** (AUC): pooled-fold mean dAUC > 0 AND worst pooled-fold dAUC >= -0.02 AND at least `ceil(4*n_tickers/7)` tickers with mean per-ticker dAUC >= 0 (=4/7 with 7 tickers, 2/3 here). Otherwise `no-lift`; `not-testable` with <3 paired folds. The stricter prior-candidate re-read (mean dAUC >= +0.005, daccuracy >= 0, ticker-mean dAUC >= +0.005, worst >= -0.02) is reported too. Thresholds are stated so raw deltas can be re-read against any gate.

## Reproduction check vs published canonical WF

Canonical pass re-run here with RF(100, `class_weight='balanced'`, seed 42) on the same prepared frames; compared fold-by-fold with the per-fold table of `reports/walk_forward_canonical.md` (published values are rounded to 4 decimals).

| ticker | folds | published folds compared | max abs diff accuracy (4dp) | max abs diff AUC (4dp) | raw max diff acc | raw max diff AUC | max abs diff cost rule |
|---|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 8 | 8 | 0.0000 | 0.0000 | 4.44e-05 | 4.22e-05 | 0.00e+00 |
| AMZN | 8 | 8 | 0.0000 | 0.0000 | 4.44e-05 | 3.46e-05 | 0.00e+00 |
| GOOGL | 8 | 8 | 0.0000 | 0.0000 | 4.92e-05 | 4.79e-05 | 0.00e+00 |

Max |diff| at published precision across tickers: **0.0000** (raw max |diff| 4.92e-05, i.e. exactly the 4-decimal rounding of the published table). The cost rule recomputed from recorded predictions matches the framework's cost column (max |diff| above, floating-point exact). Fold alignment was asserted row-by-row (framework `test_start`/`test_end` == recorded predict index == arithmetic position).

## Headline pooled metrics (all out-of-fold rows)

Pooled rows per arm: **1512** over 3 tickers x up to 8 folds (63-row test blocks).

| arm | pooled AUC | mean fold AUC | dAUC vs fixed (mean folds) | pooled accuracy | daccuracy | pooled Brier | dBrier | net mean/fold | dnet/fold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fixed (production RF) | 0.5801 | 0.5909 | — | 0.6197 | — | 0.2280 | — | 0.0154 | — |
| tuned-causal (per-fold Optuna) | 0.5417 | 0.5585 | -0.0324 | 0.6177 | -0.0020 | 0.2340 | +0.0060 | 0.0306 | +0.0152 |
| tuned-once (fold-0 params reused) | 0.5633 | 0.5639 | -0.0270 | 0.6250 | +0.0053 | 0.2324 | +0.0044 | 0.0389 | +0.0235 |

Note: `dAUC vs fixed (mean folds)` is the mean of paired per-fold AUC deltas (the gate quantity); the difference of pooled AUCs can disagree slightly because pooling changes the row mix each AUC is computed over.

## Paired deltas per arm (arm - fixed, same ticker+fold)

| arm | metric | n pairs | mean | median-ish worst | best | t-stat (optimistic) | win rate |
|---|---|---:|---:|---:|---:|---:|---:|
| tuned_causal | dauc | 24 | -0.0324 | -0.2143 | +0.0679 | -2.77 | 25.0% |
| tuned_causal | daccuracy | 24 | -0.0020 | -0.3333 | +0.1111 | -0.10 | 45.8% |
| tuned_causal | dbrier | 24 | +0.0060 | -0.0252 | +0.0395 | +1.88 | 58.3% |
| tuned_causal | dnet | 24 | +0.0152 | -0.1086 | +0.2245 | +1.08 | 54.2% |
| tuned_once | dauc | 24 | -0.0270 | -0.2727 | +0.1168 | -1.43 | 33.3% |
| tuned_once | daccuracy | 24 | +0.0053 | -0.3333 | +0.2063 | +0.27 | 41.7% |
| tuned_once | dbrier | 24 | +0.0044 | -0.0187 | +0.0468 | +1.06 | 41.7% |
| tuned_once | dnet | 24 | +0.0235 | -0.1079 | +0.2177 | +1.46 | 54.2% |

`tuned-once` minus `tuned-causal` per-fold dAUC: mean +0.0055, t=+0.30, n=24 (positive = reusing fold-0 params is better).

## Per-ticker deltas (arm - fixed)

### tuned-causal (per-fold Optuna)

| ticker | folds | AUC fixed | AUC arm | dAUC | acc fixed | acc arm | dacc | Brier fixed | Brier arm | dBrier | net fixed | net arm | dnet |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 8 | 0.5932 | 0.5524 | -0.0408 | 0.6091 | 0.5794 | -0.0298 | 0.2376 | 0.2524 | +0.0148 | 0.0468 | 0.0361 | -0.0107 |
| AMZN | 8 | 0.6005 | 0.5745 | -0.0260 | 0.5833 | 0.5952 | +0.0119 | 0.2359 | 0.2399 | +0.0040 | -0.0100 | 0.0399 | +0.0499 |
| GOOGL | 8 | 0.5789 | 0.5484 | -0.0305 | 0.6667 | 0.6786 | +0.0119 | 0.2104 | 0.2095 | -0.0009 | 0.0094 | 0.0158 | +0.0064 |

### tuned-once (fold-0 params reused)

| ticker | folds | AUC fixed | AUC arm | dAUC | acc fixed | acc arm | dacc | Brier fixed | Brier arm | dBrier | net fixed | net arm | dnet |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 8 | 0.5932 | 0.5370 | -0.0563 | 0.6091 | 0.5774 | -0.0317 | 0.2376 | 0.2527 | +0.0150 | 0.0468 | 0.0378 | -0.0091 |
| AMZN | 8 | 0.6005 | 0.6139 | +0.0134 | 0.5833 | 0.6448 | +0.0615 | 0.2359 | 0.2302 | -0.0057 | -0.0100 | 0.0751 | +0.0851 |
| GOOGL | 8 | 0.5789 | 0.5409 | -0.0380 | 0.6667 | 0.6528 | -0.0139 | 0.2104 | 0.2142 | +0.0039 | 0.0094 | 0.0039 | -0.0055 |

## Worst and best paired folds by dAUC

| arm | ticker | fold | test_start | dAUC | daccuracy | dnet |
|---|---|---:|---|---:|---:|---:|
| tuned_causal | AAPL | 1 | 2010-11-02 | -0.2143 | -0.3333 | +0.0151 |
| tuned_causal | GOOGL | 1 | 2010-11-02 | -0.1146 | +0.0000 | +0.0000 |
| tuned_causal | AMZN | 6 | 2012-02-03 | -0.0919 | +0.1111 | +0.0164 |
| tuned_causal | AAPL | 2 | 2011-02-02 | +0.0679 | +0.0794 | +0.0492 |
| tuned_once | GOOGL | 2 | 2011-02-02 | -0.2727 | +0.0000 | +0.0000 |
| tuned_once | AAPL | 1 | 2010-11-02 | -0.2608 | -0.3333 | +0.0464 |
| tuned_once | GOOGL | 3 | 2011-05-04 | -0.1104 | -0.0794 | -0.1079 |
| tuned_once | AMZN | 1 | 2010-11-03 | +0.1168 | +0.0476 | +0.0179 |

## Chosen parameters per fold (tuned-causal study)

### AAPL

| fold | n_estimators | max_depth | min_samples_leaf | max_features | inner AUC best | inner AUC fixed | inner dAUC | equals fixed config |
|---:|---:|---:|---:|---|---:|---:|---:|---|
| 0 | 200 | 8 | 5 | log2 | 0.5570 | 0.3928 | +0.1642 | no |
| 1 | 250 | 6 | 5 | log2 | 0.5671 | 0.5024 | +0.0648 | no |
| 2 | 50 | 8 | 60 | sqrt | 0.6740 | 0.5606 | +0.1133 | no |
| 3 | 250 | 8 | 59 | log2 | 0.6707 | 0.6359 | +0.0348 | no |
| 4 | 50 | 12 | 19 | sqrt | 0.6247 | 0.5792 | +0.0455 | no |
| 5 | 50 | 12 | 19 | sqrt | 0.6990 | 0.6285 | +0.0705 | no |
| 6 | 100 | 8 | 58 | all | 0.6652 | 0.6009 | +0.0643 | no |
| 7 | 50 | 12 | 19 | sqrt | 0.6308 | 0.5986 | +0.0322 | no |

### AMZN

| fold | n_estimators | max_depth | min_samples_leaf | max_features | inner AUC best | inner AUC fixed | inner dAUC | equals fixed config |
|---:|---:|---:|---:|---|---:|---:|---:|---|
| 0 | 100 | 8 | 5 | sqrt | 0.5393 | 0.4303 | +0.1090 | no |
| 1 | 100 | 9 | 31 | sqrt | 0.6270 | 0.6279 | -0.0009 | no |
| 2 | 100 | 8 | 5 | sqrt | 0.7381 | 0.6381 | +0.1000 | no |
| 3 | 200 | 10 | 5 | log2 | 0.6741 | 0.6254 | +0.0486 | no |
| 4 | 200 | 6 | 5 | log2 | 0.6431 | 0.5462 | +0.0969 | no |
| 5 | 150 | 5 | 5 | all | 0.5714 | 0.5586 | +0.0128 | no |
| 6 | 50 | 12 | 19 | sqrt | 0.5391 | 0.5222 | +0.0169 | no |
| 7 | 200 | 8 | 51 | log2 | 0.5532 | 0.5442 | +0.0090 | no |

### GOOGL

| fold | n_estimators | max_depth | min_samples_leaf | max_features | inner AUC best | inner AUC fixed | inner dAUC | equals fixed config |
|---:|---:|---:|---:|---|---:|---:|---:|---|
| 0 | 50 | 11 | 38 | all | 0.6645 | 0.6309 | +0.0336 | no |
| 1 | 200 | 8 | 59 | all | 0.6422 | 0.5453 | +0.0969 | no |
| 2 | 50 | 12 | 19 | sqrt | 0.6354 | 0.6027 | +0.0327 | no |
| 3 | 200 | 7 | 60 | log2 | 0.6589 | 0.6434 | +0.0155 | no |
| 4 | 200 | 7 | 60 | sqrt | 0.6593 | 0.6040 | +0.0553 | no |
| 5 | 150 | 4 | 59 | log2 | 0.7709 | 0.7306 | +0.0403 | no |
| 6 | 150 | 4 | 59 | log2 | 0.6765 | 0.6429 | +0.0336 | no |
| 7 | 200 | 8 | 14 | log2 | 0.6109 | 0.5779 | +0.0330 | no |

Mean inner dAUC (study best - fixed on the same inner folds): **+0.0551** over 24 studies; the study improved its own objective in 23/24 folds. This is *in-window* evidence only: it says the search found something better on the inner splits, not that it transfers to the outer test block.

## Parameter stability across folds

| param | folds | distinct values | mode | mode share | min | max | IQR | consecutive changes |
|---|---:|---:|---|---:|---:|---:|---|---:|
| n_estimators | 24 | 5 | 200 | 0.3333 | 50 | 250 | 50-200 | 15 |
| max_depth | 24 | 9 | 8 | 0.3750 | 4 | 12 | 7-10 | 17 |
| min_samples_leaf | 24 | 9 | 5 | 0.2917 | 5 | 60 | 5-59 | 14 |
| max_features | 24 | 3 | log2 | 0.4167 | — | — | — | 13 |

Folds whose chosen params are exactly the fixed config: **0.0%** (0/24). `consecutive changes` counts parameter changes between adjacent folds within a ticker; n_estimators is nearly monotone in the objective, so its movement is expected - depth/leaf/max_features are the structural ones.

## I18-style adopt gate (computed)

### tuned-causal (per-fold Optuna) -> **no-lift**

- paired folds: **24** (needs >= 3)
- pooled-fold mean dAUC > 0: **-0.0324** (fail)
- worst pooled-fold dAUC >= -0.02: **-0.2143** (fail)
- tickers with mean dAUC >= 0: **0/3** (needs 2) (fail)
- failed: mean dAUC -0.0324 <= 0; worst-fold dAUC -0.2143 < -0.02; AUC not worse in 0/3 tickers (< 2)
- stricter prior-candidate re-read (+0.005 materiality): FAIL (mean dAUC -0.0324 < +0.005; mean dacc -0.0020 < 0; ticker-mean dAUC -0.0324 < +0.005; dAUC>0 in 0/3 tickers (< 2); worst-fold dAUC -0.2143 < -0.02)

### tuned-once (fold-0 params reused) -> **no-lift**

- paired folds: **24** (needs >= 3)
- pooled-fold mean dAUC > 0: **-0.0270** (fail)
- worst pooled-fold dAUC >= -0.02: **-0.2727** (fail)
- tickers with mean dAUC >= 0: **1/3** (needs 2) (fail)
- failed: mean dAUC -0.0270 <= 0; worst-fold dAUC -0.2727 < -0.02; AUC not worse in 1/3 tickers (< 2)
- stricter prior-candidate re-read (+0.005 materiality): FAIL (mean dAUC -0.0270 < +0.005; ticker-mean dAUC -0.0270 < +0.005; dAUC>0 in 1/3 tickers (< 2); worst-fold dAUC -0.2727 < -0.02)

## Verdict

`tuned-causal` does **not** pass the I18-style gate: mean dAUC -0.0324 (needs > 0), worst fold -0.2143, 0/3 tickers not worse (needs 2). On this sample, per-fold tuning does not beat the fixed production config in ranking skill. `tuned-once` (fold-0 params reused) is **no-lift** with mean dAUC -0.0270; its paired gap versus per-fold tuning is +0.0055 (t=+0.30, n=24) - within noise, so this A/B gives no reliable parameter-stability signal; the per-fold table shows the chosen values move a lot between folds anyway. The search improved its own inner objective in 23/24 folds by +0.0551 on average, yet the outer dAUC is -0.0324: the inner gain does not transfer out of sample. Economically, mean net/fold changes by +0.0152 for tuned-causal (fixed 0.0154, tuned 0.0306). Net improves even though AUC does not - that is a trade-pattern effect, not better ranking, and should not be read as skill. Overall: treat this as directional evidence from a small A/B, not a promotion decision; the fixed config remains the honest default unless the gate passes with more tickers/folds.

## Execution notes

- Runtime: **247.3s** total, of which **224.3s** is the Optuna studies (72 outer RF fits across the three arms on top). Defaults are sized for < 10 min: 3 tickers x 8 folds x 20 trials x 3 inner folds.
- `n_jobs=1` in every RF fit (single-threaded is faster on ~500-row windows: measured ~0.18s vs ~0.32s), identical setting across arms.
- Known caveats: small sample (a few tickers/folds); 63-row test blocks and overlapping 5-day labels make fold AUCs noisy and their t-stats optimistic; the Optuna objective is itself a noisy 3-fold estimate, so per-fold parameter choices can flip on noise; the fixed arm's production RF is itself a strong prior - tuning must earn its variance.
- Cost per side: 0.0015.

## How to reproduce

```bash
uv run python docs/research/hyperparam_tuning_ab.py
```
