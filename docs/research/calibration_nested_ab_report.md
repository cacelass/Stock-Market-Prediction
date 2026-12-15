# Nested calibration A/B inside canonical WF folds (W2 experiment)

> **Real data**, one shared OOF probability pass per ticker on the canonical folds of `reports/walk_forward_canonical.md` (train=500, test=63, step=63, embargo=5, RF(100, `class_weight='balanced')` per fold, seed=42). Calibrators are fit **nestedly** on resolved prior-OOF predictions only (precise protocol below) — no test-fold leakage. Experiment only: no production code was changed.

## Why this experiment (production context, read-only)

- Stored evidence: overall calibration slope **0.162** (95% CI −0.009…0.329, slope≠1 significant, n=11 619; `reports/calibration_by_regime.csv`, regime slopes 0.077–0.139) — probabilities are badly overconfident (`docs/research/improvements_audit_dec2026.md` W2; `fund_mandate.md` §2.1/§4.4: slope outside [0.7, 1.3] ⇒ Kelly=0).
- Production `inversion/models/train_model.py`: `train_calibrated_rf` wraps the RF in `CalibratedClassifierCV(method='isotonic', cv=5)` fitted on the training block handed to it (lines 130–131); the explicit validation block built by `train_ticker(calibrated=True)` (last 20% of the 80% train block, lines 193–204) is passed but **not used** for calibration, and `cv=5` uses sklearn's non-temporal stratified folds (no purge/embargo). The canonical WF uses raw RF probabilities. Neither is walk-forward nested — this experiment measures the nested version.

## Nested protocol (exact)

- Per ticker, expanding calibration pool for test fold *k* = all OOF rows from folds < *k* with position ≤ test_start − 5 − 1 (5d label of day *t* known at *t*+5; the last 5 rows of fold *k*−1 are purged). Folds are evaluated only when the pool has ≥100 resolved rows (first evaluated fold is *k*=2, pool=121); earlier folds are excluded from **all** strategies so rows are identical across strategies.
| strategy | definition (fit on pool only, applied to fold *k*) |
|---|---|
| `raw` | recorded RF probability, uncalibrated |
| `isotonic` | global `IsotonicRegression(increasing, out_of_bounds='clip')` on pool (p_raw→y) |
| `platt` | logistic `y ~ logit(p_raw)` (C=1e6, unconstrained) on pool |
| `isotonic_regime` | separate isotonic per volatility phase: phase = `volatility_21` vs the median of this fold's 500-row train window. Phases with <50 pool rows or one class fall back to the global isotonic (rate in execution notes) |

- Metrics: slope/intercept from logistic recalibration `logit P(y=1)=a+b·logit(p)` (perfect: b=1, a=0; 95% CI cluster-robust by (ticker, fold)); Brier; log-loss (clip 1e-15); ECE (10 equal-width bins); AUC; accuracy at 0.5. Probabilities clipped to [1e-6, 1−1e-6] inside logits.
- Trading: decision at close *t* from the strategy's probability *p_t* earns the *t→t+1* return; fold starts flat; enter p≥0.60, exit p≤0.40, else hold; every in-fold position change (incl. initial entry) costs 0.0015 (15 bps/side); no fold-end liquidation cost. Net/fold = gross − cost.
- Promotion bar (audit W2): pooled slope ∈ [0.7, 1.3] on ≥500 resolved **and** Brier ≤ raw **and** pooled mean net ≥ raw.

## Reproduction check vs published canonical WF (all folds, raw rule)

| ticker | folds | canonical net mean (this run) | published | diff | B&H mean (this run) | published |
|---|---|---|---|---|---|---|
| AAPL | 62 | -0.0010 | -0.0010 | -0.0000 | 0.0644 | 0.0644 |
| AMZN | 65 | 0.0004 | 0.0004 | 0.0000 | 0.0714 | 0.0714 |
| GOOGL | 62 | 0.0059 | 0.0059 | 0.0000 | 0.0593 | 0.0593 |
| META | 40 | 0.0037 | 0.0037 | -0.0000 | 0.0745 | 0.0745 |
| MSFT | 62 | 0.0073 | 0.0073 | -0.0000 | 0.0537 | 0.0537 |
| NVDA | 62 | 0.0152 | 0.0152 | -0.0000 | 0.1402 | 0.1402 |
| TSLA | 48 | 0.0363 | 0.0363 | -0.0000 | 0.1061 | 0.1061 |

Max |diff| on canonical net mean across tickers: 0.0000. A near-zero value confirms this OOF pass uses identical folds/model to the canonical report.

## Headline pooled calibration (evaluated rows only, all strategies on identical rows)

Evaluated rows pooled: **24381** resolved predictions over 387 folds (≥500 required by the bar: yes). Base rate P(y=1) = 0.3490.

| strategy | n | slope | intercept | slope 95% CI (cluster) | Brier | log-loss | ECE | AUC | acc@0.5 | mean p | frac p≥0.60 | frac p=0 |
|---|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| raw | 24381 | 0.1607 | -0.5117 | [0.1058, 0.2156] | 0.2435 | 0.6907 | 0.1042 | 0.5367 | 0.6053 | 0.3493 | 0.079 | 0.000 |
| isotonic | 24381 | 0.0362 | -0.6002 | [0.0061, 0.0662] | 0.2319 | 0.8529 | 0.0345 | 0.5487 | 0.6418 | 0.3450 | 0.016 | 0.006 |
| platt | 24381 | 0.4369 | -0.3370 | [0.2681, 0.6057] | 0.2278 | 0.6484 | 0.0232 | 0.5518 | 0.6445 | 0.3434 | 0.010 | 0.000 |
| isotonic_regime | 24381 | 0.0438 | -0.5959 | [0.0200, 0.0677] | 0.2343 | 0.9601 | 0.0475 | 0.5524 | 0.6373 | 0.3497 | 0.029 | 0.012 |

- AUC check: max |ΔAUC| vs raw (pooled) = 0.0158 across calibrated strategies. Isotonic/Platt are monotonic *within* a fold, so per-fold ranking is preserved (up to isotonic ties); pooling folds with fold-specific maps can move pooled AUC slightly. A large deviation would signal a sign-flipped Platt fold (see execution notes) rather than new ranking skill. Pooled AUC here is over all evaluated rows pooled (not the mean of per-fold AUCs in the canonical report).
- Extreme outputs `isotonic`: p=0 on 0.6% of evaluated rows, with freq(y=1)=0.2877 among them (146 rows). Exact zeros sit at logit=−13.8 under the repo's 1e-6 clip convention (`inversion/calibration/regime_calibration.py::_logit`, same convention that produced the stored slope 0.162 — our raw pooled slope 0.1607 replicates it), so the logit-slope and the 1e-15-clipped log-loss punish isotonic zeros far more than Brier/ECE do. Read isotonic's slope/log-loss together with that share, not alone.
- Extreme outputs `isotonic_regime`: p=0 on 1.2% of evaluated rows, with freq(y=1)=0.2650 among them (283 rows). Exact zeros sit at logit=−13.8 under the repo's 1e-6 clip convention (`inversion/calibration/regime_calibration.py::_logit`, same convention that produced the stored slope 0.162 — our raw pooled slope 0.1607 replicates it), so the logit-slope and the 1e-15-clipped log-loss punish isotonic zeros far more than Brier/ECE do. Read isotonic's slope/log-loss together with that share, not alone.

## Pooled trading at fixed 0.60/0.40 thresholds (15 bps/side)

Folds pooled (evaluated): 387 | B&H mean/std/min: 0.0769 / 0.1904 / -0.3540

| strategy | net mean | net std | net min | gross mean | cost mean | trades/fold | cash frac | gap vs B&H | paired Δ vs raw (mean, t, win%) | tickers beating raw | tickers beating B&H |
|---|---|---|---|---|---|---|---|---|---|---|---|
| raw | 0.0142 | 0.0724 | -0.2566 | 0.0160 | 0.0019 | 1.25 | 0.839 | -0.0627 | — (baseline) | — | 0 |
| isotonic | 0.0025 | 0.0367 | -0.2772 | 0.0031 | 0.0006 | 0.37 | 0.973 | -0.0743 | -0.0116 (t=-3.47, 16.8%) | 1 | 0 |
| platt | -0.0003 | 0.0294 | -0.2772 | -0.0003 | 0.0001 | 0.05 | 0.985 | -0.0772 | -0.0145 (t=-3.98, 15.8%) | 0 | 0 |
| isotonic_regime | 0.0043 | 0.0449 | -0.2763 | 0.0053 | 0.0010 | 0.67 | 0.955 | -0.0725 | -0.0098 (t=-2.97, 18.9%) | 2 | 0 |

Reading the thresholds: calibrated probabilities shrink toward the base rate, so the fixed 0.60 entry will fire far less often on calibrated scales (see `frac p≥0.60` above). That is a *decision* effect of calibration under fixed thresholds, not extra ranking skill — compare net **and** cash fraction/trades.

## Pooled reliability by raw-probability bin (10 equal-width bins on p_raw)

| bin (p_raw) | n | freq y=1 | mean p_raw | mean p_isotonic | mean p_platt | mean p_isotonic_regime |
|---|---:|---:|---:|---:|---:|---:|
| [0.0,0.1) | 658 | 0.2553 | 0.0689 | 0.1815 | 0.2364 | 0.1458 |
| [0.1,0.2) | 3728 | 0.3082 | 0.1518 | 0.2581 | 0.2843 | 0.2509 |
| [0.2,0.3) | 5706 | 0.3325 | 0.2465 | 0.3088 | 0.3182 | 0.3065 |
| [0.3,0.4) | 5383 | 0.3567 | 0.3434 | 0.3473 | 0.3402 | 0.3495 |
| [0.4,0.5) | 4159 | 0.3748 | 0.4427 | 0.3803 | 0.3677 | 0.3891 |
| [0.5,0.6) | 2825 | 0.3791 | 0.5407 | 0.4193 | 0.3988 | 0.4374 |
| [0.6,0.7) | 1437 | 0.3876 | 0.6391 | 0.4538 | 0.4288 | 0.4952 |
| [0.7,0.8) | 415 | 0.3928 | 0.7330 | 0.5495 | 0.4800 | 0.5903 |
| [0.8,0.9) | 63 | 0.3810 | 0.8168 | 0.7394 | 0.5569 | 0.7809 |
| [0.9,1.0] | 7 | 0.2857 | 0.9257 | 0.6471 | 0.5218 | 0.6044 |

## Per-ticker calibration (evaluated rows)

| ticker | strategy | n | slope | intercept | Brier | log-loss | ECE | AUC | acc@0.5 |
|---|---|---:|---|---|---:|---:|---:|---:|---:|
| AAPL | raw | 3780 | 0.0676 | -0.6370 | 0.2424 | 0.6972 | 0.1149 | 0.5182 | 0.6132 |
| AAPL | isotonic | 3780 | 0.0080 | -0.6816 | 0.2270 | 0.7831 | 0.0288 | 0.5002 | 0.6606 |
| AAPL | platt | 3780 | -0.3663 | -0.9332 | 0.2245 | 0.6413 | 0.0180 | 0.4974 | 0.6601 |
| AAPL | isotonic_regime | 3780 | 0.0241 | -0.6675 | 0.2297 | 1.0331 | 0.0377 | 0.5195 | 0.6550 |
| AMZN | raw | 3969 | 0.1574 | -0.5500 | 0.2403 | 0.6818 | 0.1044 | 0.5341 | 0.6150 |
| AMZN | isotonic | 3969 | -0.0058 | -0.6668 | 0.2330 | 0.9202 | 0.0322 | 0.5192 | 0.6503 |
| AMZN | platt | 3969 | 0.3304 | -0.4667 | 0.2260 | 0.6442 | 0.0213 | 0.5278 | 0.6500 |
| AMZN | isotonic_regime | 3969 | -0.0093 | -0.6688 | 0.2362 | 1.0805 | 0.0526 | 0.5246 | 0.6405 |
| GOOGL | raw | 3780 | 0.1453 | -0.6600 | 0.2310 | 0.6616 | 0.0970 | 0.5279 | 0.6347 |
| GOOGL | isotonic | 3780 | 0.0429 | -0.7407 | 0.2214 | 0.7970 | 0.0321 | 0.5109 | 0.6788 |
| GOOGL | platt | 3780 | 0.3280 | -0.4958 | 0.2167 | 0.6252 | 0.0268 | 0.5142 | 0.6841 |
| GOOGL | isotonic_regime | 3780 | 0.0380 | -0.7431 | 0.2228 | 0.9260 | 0.0389 | 0.5286 | 0.6759 |
| META | raw | 2394 | 0.1508 | -0.4505 | 0.2471 | 0.7035 | 0.1094 | 0.5355 | 0.6153 |
| META | isotonic | 2394 | 0.1990 | -0.4296 | 0.2336 | 0.6882 | 0.0604 | 0.5423 | 0.6257 |
| META | platt | 2394 | 0.4233 | -0.2703 | 0.2312 | 0.6563 | 0.0444 | 0.5398 | 0.6404 |
| META | isotonic_regime | 2394 | 0.1072 | -0.5040 | 0.2371 | 0.7499 | 0.0629 | 0.5443 | 0.6274 |
| MSFT | raw | 3780 | 0.1883 | -0.7233 | 0.2183 | 0.6355 | 0.0934 | 0.5392 | 0.6772 |
| MSFT | isotonic | 3780 | -0.0070 | -0.8960 | 0.2084 | 0.7520 | 0.0287 | 0.5249 | 0.7085 |
| MSFT | platt | 3780 | 0.4496 | -0.4435 | 0.2068 | 0.6047 | 0.0196 | 0.5311 | 0.7085 |
| MSFT | isotonic_regime | 3780 | 0.0259 | -0.8573 | 0.2086 | 0.7438 | 0.0410 | 0.5383 | 0.7074 |
| NVDA | raw | 3780 | 0.0360 | -0.3574 | 0.2691 | 0.7437 | 0.1406 | 0.5087 | 0.5317 |
| NVDA | isotonic | 3780 | -0.0280 | -0.3857 | 0.2527 | 1.0168 | 0.0444 | 0.5035 | 0.5780 |
| NVDA | platt | 3780 | -0.1743 | -0.4487 | 0.2488 | 0.6925 | 0.0413 | 0.5008 | 0.5775 |
| NVDA | isotonic_regime | 3780 | 0.0159 | -0.3717 | 0.2560 | 1.0008 | 0.0665 | 0.5264 | 0.5749 |
| TSLA | raw | 2898 | 0.1333 | -0.2941 | 0.2618 | 0.7248 | 0.1141 | 0.5291 | 0.5373 |
| TSLA | isotonic | 2898 | 0.0452 | -0.3339 | 0.2526 | 0.9780 | 0.0507 | 0.5072 | 0.5666 |
| TSLA | platt | 2898 | 0.2404 | -0.2628 | 0.2465 | 0.6867 | 0.0355 | 0.5170 | 0.5721 |
| TSLA | isotonic_regime | 2898 | 0.0568 | -0.3421 | 0.2552 | 1.1473 | 0.0787 | 0.5243 | 0.5573 |

## Per-ticker trading (mean net per evaluated fold, 0.60/0.40 @15bps)

| ticker | folds(eval) | B&H mean | raw net | raw cash | isotonic net | isotonic cash | platt net | platt cash | isotonic_regime net | isotonic_regime cash |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 60 | 0.0620 | 0.0031 | 0.852 | 0.0003 | 0.996 | -0.0011 | 0.999 | 0.0063 | 0.969 |
| AMZN | 63 | 0.0658 | 0.0067 | 0.846 | 0.0037 | 0.972 | 0.0032 | 0.975 | 0.0013 | 0.969 |
| GOOGL | 60 | 0.0578 | 0.0016 | 0.894 | 0.0019 | 0.985 | 0.0000 | 1.000 | 0.0024 | 0.985 |
| META | 38 | 0.0761 | 0.0188 | 0.901 | 0.0072 | 0.977 | 0.0000 | 1.000 | 0.0034 | 0.912 |
| MSFT | 60 | 0.0541 | 0.0089 | 0.919 | 0.0000 | 1.000 | 0.0000 | 1.000 | 0.0000 | 1.000 |
| NVDA | 60 | 0.1235 | 0.0139 | 0.755 | -0.0065 | 0.948 | -0.0092 | 0.967 | -0.0023 | 0.923 |
| TSLA | 46 | 0.1055 | 0.0584 | 0.691 | 0.0156 | 0.919 | 0.0060 | 0.954 | 0.0232 | 0.894 |

## Verdict vs promotion bar (computed from the numbers above)

Bar (audit W2): pooled slope ∈ [0.7, 1.3] on ≥500 resolved **and** Brier ≤ raw **and** pooled mean net ≥ raw. `raw` is the baseline and cannot pass against itself.

- `raw`: slope 0.1607 (in [0.7,1.3]: **no**), n=24381, Brier 0.2435 (baseline), net mean 0.0142 (baseline) -> baseline; its own slope is the quantity under repair.
- `isotonic`: slope 0.0362 in [0.7,1.3]: **no**; n=24381 ≥500: **yes**; Brier 0.2319 ≤ raw 0.2435: **yes**; net mean 0.0025 ≥ raw 0.0142: **no** -> **does NOT pass**.
  - slope 95% CI (cluster-robust) [0.0061, 0.0662] excludes 1 (fund_mandate §4.4 additionally asks the CI not to exclude 1; the bar above is the task-stated point-slope version).
- `platt`: slope 0.4369 in [0.7,1.3]: **no**; n=24381 ≥500: **yes**; Brier 0.2278 ≤ raw 0.2435: **yes**; net mean -0.0003 ≥ raw 0.0142: **no** -> **does NOT pass**.
  - slope 95% CI (cluster-robust) [0.2681, 0.6057] excludes 1 (fund_mandate §4.4 additionally asks the CI not to exclude 1; the bar above is the task-stated point-slope version).
- `isotonic_regime`: slope 0.0438 in [0.7,1.3]: **no**; n=24381 ≥500: **yes**; Brier 0.2343 ≤ raw 0.2435: **yes**; net mean 0.0043 ≥ raw 0.0142: **no** -> **does NOT pass**.
  - slope 95% CI (cluster-robust) [0.0200, 0.0677] excludes 1 (fund_mandate §4.4 additionally asks the CI not to exclude 1; the bar above is the task-stated point-slope version).

- **No calibrated strategy passes the stated bar.** Nested recalibration as implemented here does not, on this evidence, make the probabilities usable for sizing (mandate §2.1/§4.4 halt stands) — recalibration cannot create ranking skill at AUC≈0.55–0.60; at best it reprices the same ranking.
- Closest calibrated slope to [0.7, 1.3] is `platt` at 0.4369 (distance 0.2631); even the closest remains far outside the band on pooled data.
- Caveat on pooled slope: it averages over tickers/folds/eras with fold-specific maps. Per-ticker slopes above are the honest granularity; a pooled pass with per-ticker slopes outside [0.7,1.3] should not be read as per-ticker calibration.

## Execution notes

- AAPL: features_AAPL_ml_ready.csv, 39 features, 4439 usable rows.
- AMZN: features_AMZN_ml_ready.csv, 39 features, 4638 usable rows.
- GOOGL: features_GOOGL_ml_ready.csv, 31 features, 4439 usable rows.
- META: features_META_ml_ready.csv, 39 features, 3084 usable rows.
- MSFT: features_MSFT_ml_ready.csv, 39 features, 4439 usable rows.
- NVDA: features_NVDA_ml_ready.csv, 39 features, 4439 usable rows.
- TSLA: features_TSLA_ml_ready.csv, 39 features, 3561 usable rows.
- AAPL: 62 folds through the shared OOF pass, 60 evaluated after nested-pool eligibility.
- AMZN: 65 folds through the shared OOF pass, 63 evaluated after nested-pool eligibility.
- GOOGL: 62 folds through the shared OOF pass, 60 evaluated after nested-pool eligibility.
- META: 40 folds through the shared OOF pass, 38 evaluated after nested-pool eligibility.
- MSFT: 62 folds through the shared OOF pass, 60 evaluated after nested-pool eligibility.
- NVDA: 62 folds through the shared OOF pass, 60 evaluated after nested-pool eligibility.
- TSLA: 48 folds through the shared OOF pass, 46 evaluated after nested-pool eligibility.
- AAPL: 62 folds in OOF pass, 60 evaluated (2 early folds excluded, pool<100); calibration pool at evaluated folds: 121…3838 rows; Platt coef≤0 on 1 evaluated fold(s); regime fallback 21/3780 evaluated rows (0.6%).
- AMZN: 65 folds in OOF pass, 63 evaluated (2 early folds excluded, pool<100); calibration pool at evaluated folds: 121…4027 rows; Platt coef≤0 on 0 evaluated fold(s); regime fallback 3/3969 evaluated rows (0.1%).
- GOOGL: 62 folds in OOF pass, 60 evaluated (2 early folds excluded, pool<100); calibration pool at evaluated folds: 121…3838 rows; Platt coef≤0 on 0 evaluated fold(s); regime fallback 12/3780 evaluated rows (0.3%).
- META: 40 folds in OOF pass, 38 evaluated (2 early folds excluded, pool<100); calibration pool at evaluated folds: 121…2452 rows; Platt coef≤0 on 0 evaluated fold(s); regime fallback 0/2394 evaluated rows (0.0%).
- MSFT: 62 folds in OOF pass, 60 evaluated (2 early folds excluded, pool<100); calibration pool at evaluated folds: 121…3838 rows; Platt coef≤0 on 0 evaluated fold(s); regime fallback 2/3780 evaluated rows (0.1%).
- NVDA: 62 folds in OOF pass, 60 evaluated (2 early folds excluded, pool<100); calibration pool at evaluated folds: 121…3838 rows; Platt coef≤0 on 1 evaluated fold(s); regime fallback 51/3780 evaluated rows (1.3%).
- TSLA: 48 folds in OOF pass, 46 evaluated (2 early folds excluded, pool<100); calibration pool at evaluated folds: 121…2956 rows; Platt coef≤0 on 0 evaluated fold(s); regime fallback 0/2898 evaluated rows (0.0%).
- Runtime (single OOF pass; calibration analytic on top): 87.7s. n_estimators=100, seed=42, max_folds=None.
- Cost per side: 0.0015.
- Pooling/caveats: (i) pool probabilities come from earlier fold models (expanding walk-forward recalibration), not from the current fold's model refit on an inner split — the mapping transfers across adjacent retrains; (ii) early evaluated folds have small pools (≈121 rows) so their maps are noisy, by construction; (iii) slope CIs are cluster-robust by (ticker, fold) but regimes/eras are still pooled; (iv) isotonic ties can move pooled AUC slightly despite within-fold monotonicity.

## How to reproduce

```bash
uv run python docs/research/calibration_nested_ab.py
```
