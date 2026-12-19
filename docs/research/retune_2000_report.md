# RF re-tune on purged folds (Dec 2026)

Re-run of the Optuna tuning after `inversion/tuning/tune_model.py` was fixed to
purge `TARGET_HORIZON_DAYS` (5) sessions between train and validation in every
walk-forward fold (commit `d482710`, P0-3). The previous `best_params_*.json`
were selected under leaky folds, so their values were optimistically biased
(`promotion_decisions.md`). This report documents the re-tune and the retrain
that consumed it.

No `.py` source was edited. `data/interim` was not touched.

## Trials actually run: 750 per ticker (not 2000)

The user authorized up to 2000 trials. The 3-hour practical cap applied:

- **Smoke**: 20 trials on AAPL took **43.8 s** → **2.19 s/trial**.
- **Extrapolation at 2000**: 2000 × 2.19 s ≈ 73 min per ticker × 7 tickers ≈ **8 h** > 3 h cap.
- **Largest budget finishing in ~3 h**: **750 trials/ticker** (750 × ~14 s of aggregate
  per-trial cost across the 7 tickers ≈ 3 h). Used: `tune_all(n_trials=750)`,
  5250 trials total.

**Honest post-hoc note**: the realized cost was ~1 s/trial, about half the smoke's
estimate (the smoke ran under heavier machine load — this box is shared by several
agents). At the realized rate, ~1500 trials/ticker would have fit in ~3 h. 750 was
chosen from the only measurement available at decision time; TPE at 750 trials per
~4.6k rows is already deep into diminishing returns, but the budget is documented
here as conservative rather than maximal.

## Runtime

| Segment | Wall time | Tickers |
|---|---|---|
| Run 1 (Dec 17 23:16:42 → killed by server restart) | ~52+ min | AAPL (18m), AMZN (7m), GOOGL (19m), META (7m) |
| Run 2 (Dec 19 18:10:47 → 18:47:15) | 36m28s | MSFT (12m), NVDA (12m), TSLA (13m) |

The restart killed the first process (exit 137) after 4 of 7 tickers; the
remaining 3 were re-run with the same 750 trials. Per-ticker times vary 7–19 min
on identical data sizes because of machine load, not algorithm.

## Old vs new hyperparameters

Old = leaky folds (from `git show HEAD:` before this change). New = purged
folds, 750 trials. `n/d/l/f` = n_estimators / max_depth / min_samples_leaf / max_features.

| Ticker | Old n/d/l/f | New n/d/l/f | Old WF AUC | New WF AUC |
|---|---|---|---|---|
| AAPL | 300/4/16/log2 | 50/14/2/None | 0.5271 | 0.5494 |
| AMZN | 150/10/10/log2 | 50/12/14/log2 | 0.5674 | 0.5753 |
| GOOGL | 100/15/2/None | 200/9/5/log2 | 0.6300 | 0.6063 |
| META | 400/13/1/None | 50/8/6/sqrt | 0.5921 | 0.5825 |
| MSFT | 150/20/15/sqrt | 150/16/20/sqrt | 0.5713 | 0.5825 |
| NVDA | 400/11/1/sqrt | 150/11/8/log2 | 0.5177 | 0.5115 |
| TSLA | 300/7/17/None | 150/6/2/log2 | 0.5806 | 0.5956 |

Every ticker moved. The AUC columns are **not comparable across rows**: the old
values were computed on leaky folds, the new ones on purged folds. They are shown
only to document what changed, not as an improvement claim.

## Retrain

`.venv/bin/python inversion/models/train_model.py` (the Makefile `train` recipe
body) → exit 0, ~8 s. The log confirms each model consumed the new params
(`usando hiperparámetros de Optuna: {...}` matches the JSONs exactly). Held-out
80/20 metrics from that run:

| Ticker | accuracy | AUC |
|---|---|---|
| AAPL | 0.670 | 0.559 |
| AMZN | 0.593 | 0.549 |
| GOOGL | 0.591 | 0.557 |
| META | 0.634 | 0.571 |
| MSFT | 0.679 | 0.575 |
| NVDA | 0.538 | 0.561 |
| TSLA | 0.617 | 0.578 |

## Artifacts changed

- `models/artifacts/best_params_<T>.json` (7, tracked in git) — regenerated.
- `reports/tuning_results.csv` — regenerated from the new artifacts (the killed
  `tune_all` never wrote it; a stale copy from the leaky era would have been misleading).
- `reports/resultados_<T>.csv` (7) — rewritten by `train_model.py`.
- Model binaries under `models/` (gitignored) — retrained.

## Caveat

**These parameters were re-tuned on purged folds but they have not been
validated out-of-sample.** The AUC the study maximises is a mean over 3
expanding-window folds used for selection, and the post-retrain numbers above are
a single 80/20 split that does not purge between train and test. Before
trusting any metric from these models, run a fresh out-of-sample report
(`scripts/walk_forward_canonical.py` or a new holdout) with the new params and
compare against the mandate's gate (`promotion_decisions.md`, D5). Nothing here
promotes the system: the research/decision-support stance is unchanged.
