# SAMTE Validation — Sentiment-Adaptive Markov Transition Engine

## Verdict

**REJECTED / IMPLEMENTED_NOT_VALIDATED**

**Does sentiment improve transition prediction?** **No — not testable with this project's data, and no measurable improvement observed.** The available daily sentiment is so sparse/misaligned (0.00–0.09% of transitions per ticker; 0–5 days total coverage) that the sentiment-conditioned model (M1) collapses to the baseline Markov transition matrix (M0) by construction. On walk-forward evaluation across 7 tickers / 109 folds / 26,716 test transitions, M1 shows zero material delta vs M0 (dLogLoss=+0.000000, dBrier=+0.000000). This is a data-sufficiency rejection, not a claim that sentiment is universally uninformative.

## What was tested

A minimal, honest implementation of the requested SAMTE idea:

- **M0 (baseline):** conventional Markov transition matrix over discretized return states, estimated on TRAIN only with Laplace smoothing (`alpha=1`).
- **M1 (sentiment-adaptive):** same matrix conditioned on sentiment at time *t*:
  `P(i,j | S_t) = softmax_j(log(P0(i,j)+eps) + beta_i * S_t * direction_j)`
  where `direction_j = [-2,-1,0,1,2]` for the 5 ordered states and `beta_i` is one learned scalar per origin state (5 params total, small/identifiable).
- **Beta fitting:** gradient descent minimizing TRAIN log loss + L2 (`l2=1.0`, 500 iters, lr=0.1). TRAIN only. No test tuning.

## Data used

Real project data (7 tickers), from `data/processed/`:

| Ticker | Price rows | Transitions | Sentiment nonzero days | Coverage |
|---|---:|---:|---:|---:|
| AAPL | 4638 | 4637 | 4 | 0.09% |
| AMZN | 4638 | 4637 | 2 | 0.04% |
| GOOGL | 4638 | 4637 | 4 | 0.09% |
| META | 3283 | 3282 | 2 | 0.06% |
| MSFT | 4638 | 4637 | 4 | 0.09% |
| NVDA | 4638 | 4637 | 0 | 0.00% |
| TSLA | 3760 | 3759 | 2 | 0.05% |

Sources inspected: `*_ml_ready.csv` (prices/returns, 2007-10-17 to 2026-03-25 for most tickers) and `sentimiento_diario_*.csv` (daily VADER sentiment). Also inspected `noticias_puntuadas_*.csv` / raw GDELT/live news: scored news exist but dates are mostly misaligned/future-dated (750/754 AAPL rows dated 2026-08, only 5 rows overlap the price range), so the daily sentiment aggregates are effectively unusable for historical alignment. This is the blocking data-quality finding.

## State definition (fixed, a priori)

5 return states from same-day `return` (no lookahead, no learned thresholds):

| State | Rule |
|---|---|
| STRONG_BEARISH | `r < -2%` |
| BEARISH | `-2% <= r < -0.5%` |
| NEUTRAL | `-0.5% <= r < 0.5%` |
| BULLISH | `0.5% <= r < 2%` |
| STRONG_BULLISH | `r >= 2%` |

Transition predicted: `state_t -> state_{t+1}` (next-day return bucket). Sentiment used for conditioning: `S_t` (day-t sentiment, clipped to [-1,1], missing=0).

Sanity check (M0, AAPL, first 500-row train window, Laplace-smoothed):

```
from\to       STRONG  BEARIS  NEUTRA  BULLIS  STRONG
STRONG_BEAR   0.237   0.158   0.079   0.272   0.254
BEARISH       0.227   0.175   0.186   0.196   0.216
NEUTRAL       0.160   0.222   0.185   0.210   0.222
BULLISH       0.168   0.274   0.168   0.212   0.177
STRONG_BULL   0.275   0.108   0.175   0.175   0.267
```

## Evaluation protocol (leakage controls)

- **Walk-forward expanding window:** `min_train=500`, `test=252` trading days (~1y), `step=252`, final remainder fold if >=50 rows. Total 109 folds.
- **No leakage:** P0 fit on TRAIN only; beta fit on TRAIN only; fixed thresholds; sentiment is day-t value (no future). No test-set tuning.
- **Metrics:** multiclass log loss, multiclass Brier score, accuracy. (Calibration summarized by Brier; per-class calibration not meaningful given degenerate M1==M0.)
- **Ablations:** (a) `sentiment=0` constant -> M1 collapses to M0 (identity check); (b) shuffled sentiment (train-side shuffle during fit; test-side shuffle) -> should behave like M0.

## Results (walk-forward, mean across folds)

| Ticker | Folds | M0 LogLoss | M1 LogLoss | dLL (M1-M0) | M0 Brier | M1 Brier | dBrier | M0 Acc | M1 Acc | Sent% test | |beta| |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 17 | 1.5094 | 1.5094 | -0.0000 | 0.7632 | 0.7632 | -0.0000 | 0.2998 | 0.2998 | 0.13% | 0.0119 |
| AMZN | 17 | 1.5679 | 1.5679 | -0.0000 | 0.7845 | 0.7845 | -0.0000 | 0.2628 | 0.2628 | 0.05% | 0.0005 |
| GOOGL | 17 | 1.5003 | 1.5003 | +0.0000 | 0.7597 | 0.7597 | +0.0000 | 0.3075 | 0.3075 | 0.13% | 0.0048 |
| META | 11 | 1.5688 | 1.5688 | -0.0000 | 0.7846 | 0.7846 | -0.0000 | 0.2637 | 0.2637 | 0.07% | 0.0009 |
| MSFT | 17 | 1.4720 | 1.4720 | +0.0000 | 0.7497 | 0.7497 | +0.0000 | 0.3305 | 0.3305 | 0.09% | 0.0012 |
| NVDA | 17 | 1.6222 | 1.6222 | -0.0000 | 0.8047 | 0.8047 | -0.0000 | 0.2101 | 0.2101 | 0.00% | 0.0000 |
| TSLA | 13 | 1.6105 | 1.6105 | -0.0000 | 0.8003 | 0.8003 | -0.0000 | 0.2276 | 0.2276 | 0.06% | 0.0004 |

**Overall (pooled mean over 109 folds / 26,716 test transitions):**

| Metric | Value |
|---|---:|
| M0 LogLoss | 1.546934 |
| M1 LogLoss | 1.546935 |
| dLogLoss (M1-M0) | +0.000000 (worse, noise) |
| M0 Brier | 0.776925 |
| M1 Brier | 0.776925 |
| dBrier (M1-M0) | +0.000000 |
| M0 Accuracy | 0.273776 |
| M1 Accuracy | 0.273776 |
| Folds M1 better (logloss) | 59/109 (noise around 50%) |
| Folds M1 better (brier) | 59/109 (noise around 50%) |
| Mean test sentiment coverage | 0.076% |
| Mean |beta| norm | 0.0030 |

## Ablation

| Model | LogLoss | Brier |
|---|---:|---:|
| M0 baseline | 1.546934 | 0.776925 |
| M1 (real sentiment) | 1.546935 | 0.776925 |
| M1 (sentiment=0 constant) | 1.546934 | 0.776925 |
| M1 (shuffled sentiment) | 1.546935 | 0.776925 |

Ablations confirm the mechanism: with no/meaningless sentiment, M1 == M0. No signal to shuffle.

## HMM / existing Markov baseline check

`inversion/models/regime_models.py` exists but is a **rule-based** bull/bear/neutral regime classifier (SMA/vol thresholds + per-regime RandomForest), not a probabilistic Markov/HMM transition model over return states. No `markov_regime.py` / pomegranate HMM implementation is present in the codebase. Given the sentiment-coverage blocker makes the core SAMTE hypothesis untestable here, an additional HMM baseline would not change the verdict and was not built (would add complexity with no decision value).

## Decision rule outcome

- **Consistent walk-forward improvement?** No. Deltas are ~0; fold wins are 59/109 (random).
- **Ablation confirms signal not noise?** No signal exists to confirm; ablations match M0 as expected.
- **Data sufficiency?** No. 0.00–0.09% sentiment coverage per ticker.

=> **REJECTED / IMPLEMENTED_NOT_VALIDATED**. Do **not** promote SAMTE to production modules.

## What would be needed to re-test

1. Dense, date-aligned daily sentiment covering the same history as prices (no future dates, no gaps-as-zeros except true no-news).
2. Re-run the same script (`docs/research/samte_validation.py`) — it will produce the same walk-forward table; only then can the hypothesis be judged.
3. Consider richer sentiment (FinBERT/Exaone) and non-linear conditioning, but only after (1) is satisfied.

## Artifacts

- `docs/research/samte_validation.py` — reproducible validation script (no production module created).
- `docs/research/samte_validation_folds.csv` — per-fold results (109 rows).
- `docs/research/samte_validation.md` — this report.

## Reproduction

```bash
cd /home/cancelas/Proyectos/Stock-Market-Prediction
uv run python docs/research/samte_validation.py
```

Evidence captured from run on 2026-12-11 (see fold CSV and console output summarized above).
