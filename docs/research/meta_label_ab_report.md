# Meta-labeling A/B on canonical walk-forward OOF probabilities

> **Real data** from `data/interim/features_*_ml_ready.csv`, one shared OOF probability pass per ticker on the canonical folds (train=500, test=63, step=63, embargo=5, `RandomForestClassifier(100, class_weight='balanced')` per fold, seed=42). Meta-models are fit **nestedly** on resolved prior-OOF entries only (protocol below) — no test-fold leakage. Experiment only: no production code was changed.

## Question and pre-stated bar

Does meta-labeling improve net profitability over taking *every* primary entry (`proba >= 0.60`)? Bar, stated before the run: mean net delta per fold **>= +50 bps** AND paired t **>= 2** AND **>= 4/7** tickers with positive mean delta.

## Protocol (exact)

- **Primary signal**: recorded OOF RF probability; entry event when `proba >= 0.60`. Net return per entry from `build_meta_dataset` (entry at next open, exit at close t+5, 15 bps/side charged round trip).
- **Meta features**: `primary_proba, proba_rank, proba_mean, proba_std, dist_high, dist_low, volatility` (context known at entry time). **Label**: 1 if the entry's net 5d return > 0.
- **Nested scheme**: for test fold *k* (starts at row `505+63k`), the meta-model is fit only on the expanding pool of entries from folds < *k* whose labels are resolved before the fold starts (`t <= test_start - 5 - 1`, purging the last 5 rows). Folds are evaluated only when the pool has >= 50 entries; earlier folds are excluded from **all** variants so comparisons are paired. Folds with zero primary entries are excluded.
- **Why not in-sample train predictions**: predicting the fold's own 500-row train window with the fold model gives optimistic probabilities and a meta train/test distribution mismatch. The expanding prior-OOF pool uses only out-of-sample predictions with realized labels.
- **Variants per fold** (each entry = 1 unit; net already net of costs): `all` = every entry at size 1; `filtered` = entries with `size_multiplier(p_meta, min_edge=0.55) > 0` at size 1; `sized` = `net * size_multiplier(...)` with size in {0, 0.5, 1}.

Caveat: entries can overlap (consecutive signals hold the same 5 days), so a fold's `net` is a per-entry proxy sum, not a capital-constrained portfolio. All variants share the same entries, so the paired delta is still an honest A/B; exposure columns make the capital difference visible.

## Reproduction check of the shared OOF pass

| ticker | folds | canonical net mean (this run) | published | diff | B&H mean (this run) | published | prob-band 0.60/0.40 net mean (reference) |
|---|---|---|---|---|---|---|---|
| AAPL | 62 | -0.0011 | -0.0011 | -0.0000 | 0.0644 | 0.0644 | 0.0070 |
| AMZN | 62 | -0.0067 | -0.0067 | 0.0000 | 0.0692 | 0.0692 | -0.0086 |
| GOOGL | 62 | -0.0053 | -0.0053 | 0.0000 | 0.0593 | 0.0593 | 0.0071 |
| META | 40 | 0.0022 | 0.0022 | -0.0000 | 0.0745 | 0.0745 | 0.0195 |
| MSFT | 62 | 0.0057 | 0.0057 | 0.0000 | 0.0537 | 0.0537 | 0.0086 |
| NVDA | 62 | 0.0178 | 0.0178 | 0.0000 | 0.1402 | 0.1402 | 0.0095 |
| TSLA | 48 | 0.0490 | 0.0490 | 0.0000 | 0.1061 | 0.1061 | 0.0406 |

Max |diff| on canonical net mean across tickers: 0.0000. Near zero confirms this OOF pass uses the same folds/model as `reports/walk_forward_canonical.md`.

## Headline (per ticker, evaluated folds)

| ticker | folds | entries/fold | kept/fold | kept % | mean size | hit all | hit kept | hit dropped | Δ filtered | Δ sized | t filtered | t sized |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 19 | 7.1 | 4.9 | 0.696 | 0.493 | 0.4889 | 0.4681 | 0.5366 | -0.0065 | -0.0084 | -0.37 | -0.34 |
| AMZN | 8 | 6.5 | 2.5 | 0.385 | 0.269 | 0.3077 | 0.2000 | 0.3750 | 0.1810 | 0.2297 | 2.02 | 2.00 |
| GOOGL | 12 | 5.6 | 4.3 | 0.776 | 0.657 | 0.6269 | 0.5962 | 0.7333 | -0.0147 | -0.0291 | -1.34 | -2.07 |
| META | 7 | 10.1 | 4.0 | 0.394 | 0.310 | 0.5352 | 0.5714 | 0.5116 | -0.0280 | -0.0213 | -0.66 | -0.45 |
| MSFT | 8 | 9.1 | 7.9 | 0.863 | 0.610 | 0.5068 | 0.4921 | 0.6000 | 0.0013 | -0.0320 | 0.68 | -1.82 |
| NVDA | 26 | 15.9 | 5.8 | 0.362 | 0.242 | 0.5145 | 0.4467 | 0.5530 | -0.0864 | -0.0571 | -1.44 | -0.90 |
| TSLA | 24 | 17.0 | 9.3 | 0.547 | 0.455 | 0.5000 | 0.5022 | 0.4973 | -0.0562 | -0.0696 | -0.75 | -0.87 |

Nets are per-fold sums of the entries' net 5d returns (1 unit per entry; costs included). Δ = variant − all on identical folds; t = mean/(std/sqrt(n)) of the per-fold deltas.

## Net per fold by ticker and variant (mean / std / worst fold)

| ticker | all mean | all std | all worst | filtered mean | filtered std | filtered worst | sized mean | sized std | sized worst |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 0.0143 | 0.1676 | -0.4189 | 0.0078 | 0.1175 | -0.2783 | 0.0059 | 0.0818 | -0.1244 |
| AMZN | -0.3228 | 0.4529 | -1.0068 | -0.1418 | 0.2308 | -0.6001 | -0.0931 | 0.1587 | -0.4368 |
| GOOGL | 0.0503 | 0.1659 | -0.3192 | 0.0356 | 0.1576 | -0.3192 | 0.0212 | 0.1407 | -0.3192 |
| META | 0.0390 | 0.2345 | -0.4672 | 0.0110 | 0.1779 | -0.3740 | 0.0177 | 0.1638 | -0.3211 |
| MSFT | 0.0720 | 0.1645 | -0.1446 | 0.0733 | 0.1638 | -0.1486 | 0.0400 | 0.1221 | -0.1563 |
| NVDA | 0.0232 | 0.4061 | -0.8403 | -0.0632 | 0.2891 | -0.9321 | -0.0339 | 0.1997 | -0.7468 |
| TSLA | 0.0981 | 0.6354 | -2.4157 | 0.0418 | 0.5444 | -1.8694 | 0.0285 | 0.4126 | -1.3748 |

## Pooled across all evaluated folds

| variant | mean net/fold | std | worst fold | total net | mean Δ vs all | paired t | n folds |
|---|---|---|---|---|---|---|---|
| all | 0.0202 | 0.4098 | -2.4157 | 2.0978 | 0.0000 | — | 104 |
| filtered | -0.0051 | 0.3199 | -1.8694 | -0.5335 | -0.0253 | -1.02 | 104 |
| sized | -0.0013 | 0.2380 | -1.3748 | -0.1324 | -0.0214 | -0.79 | 104 |

## Kept vs dropped entries (meta decision, pooled over evaluated folds)

| ticker | kept n | kept hit | kept mean net | dropped n | dropped hit | dropped mean net | all hit |
|---|---|---|---|---|---|---|---|
| AAPL | 94 | 0.4681 | 0.0016 | 41 | 0.5366 | 0.0030 | 0.4889 |
| AMZN | 20 | 0.2000 | -0.0567 | 32 | 0.3750 | -0.0453 | 0.3077 |
| GOOGL | 52 | 0.5962 | 0.0082 | 15 | 0.7333 | 0.0117 | 0.6269 |
| META | 28 | 0.5714 | 0.0027 | 43 | 0.5116 | 0.0046 | 0.5352 |
| MSFT | 63 | 0.4921 | 0.0093 | 10 | 0.6000 | -0.0011 | 0.5068 |
| NVDA | 150 | 0.4467 | -0.0110 | 264 | 0.5530 | 0.0085 | 0.5145 |
| TSLA | 223 | 0.5022 | 0.0045 | 185 | 0.4973 | 0.0073 | 0.5000 |
| **pooled** | 630 | 0.4841 | -0.0008 | 590 | 0.5271 | 0.0045 | 0.5049 |

## Verdict vs the pre-stated bar (computed)

| variant | mean Δ/fold | ≥ +50 bps | paired t | ≥ 2 | tickers Δ>0 | ≥ 4/7 | verdict |
|---|---|---|---|---|---|---|---|
| filtered | -0.0253 | no | -1.02 | no | 2/7 | no | **FAIL** |
| sized | -0.0214 | no | -0.79 | no | 1/7 | no | **FAIL** |

- **Neither variant clears the bar.** On this evidence meta-labeling does not improve net profitability enough to justify itself: it cannot create edge from a weak primary, it can only drop or shrink trades. The filter's ranking value (kept vs dropped hit rates) is reported above; if kept hit rate is not clearly above dropped, the meta-model is not finding anything the primary did not already encode.

## Execution notes

- AAPL: features_AAPL_ml_ready.csv, 36 features.
- AMZN: features_AMZN_ml_ready.csv, 36 features.
- GOOGL: features_GOOGL_ml_ready.csv, 36 features.
- META: features_META_ml_ready.csv, 36 features.
- MSFT: features_MSFT_ml_ready.csv, 36 features.
- NVDA: features_NVDA_ml_ready.csv, 36 features.
- TSLA: features_TSLA_ml_ready.csv, 36 features.
- AAPL: 62 folds, 19 evaluated after nested-pool eligibility.
- AMZN: 62 folds, 8 evaluated after nested-pool eligibility.
- GOOGL: 62 folds, 12 evaluated after nested-pool eligibility.
- META: 40 folds, 7 evaluated after nested-pool eligibility.
- MSFT: 62 folds, 8 evaluated after nested-pool eligibility.
- NVDA: 62 folds, 26 evaluated after nested-pool eligibility.
- TSLA: 48 folds, 24 evaluated after nested-pool eligibility.
- AAPL: 62 folds in the OOF pass, 19 evaluated (9 skipped for pool<50, 34 with no entries); pool at evaluated folds: 61…195 entries; meta constant fallback on 0 fold(s); evaluated entries: 135 (kept 94).
- AMZN: 62 folds in the OOF pass, 8 evaluated (10 skipped for pool<50, 44 with no entries); pool at evaluated folds: 57…106 entries; meta constant fallback on 0 fold(s); evaluated entries: 52 (kept 20).
- GOOGL: 62 folds in the OOF pass, 12 evaluated (4 skipped for pool<50, 46 with no entries); pool at evaluated folds: 53…98 entries; meta constant fallback on 0 fold(s); evaluated entries: 67 (kept 52).
- META: 40 folds in the OOF pass, 7 evaluated (10 skipped for pool<50, 23 with no entries); pool at evaluated folds: 70…137 entries; meta constant fallback on 0 fold(s); evaluated entries: 71 (kept 28).
- MSFT: 62 folds in the OOF pass, 8 evaluated (11 skipped for pool<50, 43 with no entries); pool at evaluated folds: 50…122 entries; meta constant fallback on 0 fold(s); evaluated entries: 73 (kept 63).
- NVDA: 62 folds in the OOF pass, 26 evaluated (8 skipped for pool<50, 28 with no entries); pool at evaluated folds: 57…455 entries; meta constant fallback on 0 fold(s); evaluated entries: 414 (kept 150).
- TSLA: 48 folds in the OOF pass, 24 evaluated (4 skipped for pool<50, 20 with no entries); pool at evaluated folds: 58…464 entries; meta constant fallback on 0 fold(s); evaluated entries: 408 (kept 223).
- Runtime: 82.7s (one OOF pass per ticker; meta fits are cheap on top). n_estimators=100, seed=42, max_folds=None, min_meta_n=50, cost/side=0.0015.
- Limits: per-entry proxy returns (overlapping 5d holds, unconstrained capital); the meta-model sees only prior folds, so early folds have small pools by construction; the 7-ticker sample is small for a 3-condition bar.

## How to reproduce

```bash
uv run python docs/research/meta_label_ab.py
```
