# PAPER-0461 — OOD uncertainty verification check (arXiv:2112.05000v1)

Empirical check only (script + report). No production code was changed.
Script: `docs/research/ood_uncertainty_check.py`
Run: `uv run python docs/research/ood_uncertainty_check.py` (repo root)

## Question

Liu et al. (2021) show GP uncertainty rises on out-of-distribution (OOD) data
while BNN / MC-dropout uncertainty does not: popular ensemble-style uncertainty
can be silently overconfident exactly under shift. This project's adapted
lesson (`docs/knowledge/papers/2112.05000v1.md`, decision=adapt): before any
uncertainty/disagreement score is trusted for gating or sizing, it must be
*verified* to rise on later/regime-shifted held-out periods. Does any candidate
score do that on this project's data?

## Method

Design fixed in the script docstring before results were produced:

- Per ticker, chronological slices of the ml-ready features: **TRAIN = first
  60%** of rows (only slice used to fit models/scalers), **ID-holdout = next
  20%** (unseen, nearer in time), **OOD-holdout = last 20%** (unseen, latest;
  temporal proxy for regime shift).
- Features/target from the production contract
  `inversion.models.constants.available_feature_cols` (read-only import).
  Medians and robust (IQR) scales estimated on TRAIN only. Seed 42,
  RandomForest 300 trees, HistGradientBoosting 200 iterations.
- Per-row scores from TRAIN-fitted models only:
  1. `rf_tree_std` — std across RF trees of P(target=1). Proxy for
     ensemble/MC-style disagreement (the paper's failing case).
  2. `rf_entropy` — binary entropy of RF mean probability. Analogue of the
     entropy proxy used as "conformal width" in
     `inversion/confidence/uncertainty.py`.
  3. `ens_disagreement` — |P_RF − P_HGB| between two model families. Binary
     analogue of `variance_score` in `inversion/backtest/uncertainty.py`
     (for binary probabilities that formula reduces to exactly |p − q|).
  4. `dist_to_train` — Euclidean distance to the TRAIN centroid in
     robust-standardised feature space. Positive control (GP/distance-like):
     should rise if the later slice really is shifted.
- Statistics: Mann-Whitney U with P(OOD>ID) effect size (0.5 = no shift),
  median ratio, and PSI of each score (ID vs OOD), pooled and per ticker.
  Secondary contrast: within the unseen 40%, top-quartile `volatility_21`
  rows (threshold = 75th pct of the ID slice, per ticker) vs the rest.
- Pre-registered verdict rule: a score "flags shift" iff pooled P(OOD>ID)
  ≥ 0.55 AND median ratio ≥ 1.10 AND it rises in a majority of tickers.
  PSI ≥ 0.10 = moderate, ≥ 0.25 = large (convention).
- Accuracy/AUC/Brier per period check whether performance actually degraded
  while uncertainty stayed flat (the paper's blind-spot pattern).

This is a clearly-labelled **proxy**: the production ensemble probabilities
and MC-dropout module (`inversion/confidence/bayesian_dropout.py`, an untrained
toy NN) were not exercised; RF/HGB refits on the same feature contract stand in.

## Data used

`data/interim/features_<TICKER>_ml_ready.csv` for AAPL, AMZN, GOOGL, META,
MSFT, NVDA, TSLA (read-only; 31–39 features per ticker after the production
contract; target = next-period up/down, base rate ≈ 35–42% positives).
Slices (printed by the script): e.g. AAPL TRAIN 2007-10-17..2018-11-01,
ID 2018-11-02..2022-07-13, OOD 2022-07-14..2026-03-25; META/TSLA start later
(2013/2011) with correspondingly later windows. Pooled n_ID = n_OOD = 6 049.

## Numeric results (actual script output)

### Primary: ID-holdout vs OOD-holdout (pooled, 6 049 vs 6 049 rows)

| score | med_ID | med_OOD | ratio | P(OOD>ID) | MWU p | PSI | tickers up | flags? |
|---|---|---|---|---|---|---|---|---|
| rf_tree_std | 0.4362 | 0.4362 | 1.000 | 0.497 | 5.57e-01 | 0.008 | 4/7 | **no** |
| rf_entropy | 0.9484 | 0.9493 | 1.001 | 0.499 | 8.31e-01 | 0.010 | 4/7 | **no** |
| ens_disagreement | 0.2350 | 0.2594 | 1.104 | 0.583 | 5.54e-56 | 0.096 | 7/7 | **yes** |
| dist_to_train | 17.7058 | 40.3181 | 2.277 | 0.752 | 0.00e+00 | 1.371 | 7/7 | **yes** |

Feature-distribution shift (context): mean feature PSI (ID vs OOD) = 1.570,
median = 0.112, max = 14.406 over 265 ticker-features — a few trending
features shift enormously, the typical feature shifts moderately.

Performance did **not** degrade in the later slice: ID accuracy 0.610 /
AUC 0.534 / Brier 0.240 vs OOD accuracy 0.626 / AUC 0.523 / Brier 0.239
(row-weighted across tickers). So the temporal holdout shows no
"performance fell but uncertainty stayed flat" pattern — the models are near
chance (AUC ≈ 0.53) in both periods.

### Secondary: high-volatility rows within the unseen 40%

High-vol (top quartile of `volatility_21`): n=2 411, accuracy 0.594.
Rest: n=9 687, accuracy 0.624. All scores mildly elevated in high-vol rows:
rf_tree_std ratio 1.014, P(hi>rest)=0.561, PSI 0.155; rf_entropy ratio 1.031,
P=0.623, PSI 0.245; ens_disagreement ratio 1.036, P=0.518, PSI 0.057;
dist_to_train ratio 1.099, P=0.542, PSI 0.135.

## Verdict

- **`rf_tree_std` and `rf_entropy` do NOT flag the temporal shift**
  (P(OOD>ID) = 0.497 / 0.499, median ratio 1.000 / 1.001, PSI ≈ 0.01).
  This replicates the paper's blind-spot pattern for within-family ensemble
  disagreement, on the temporal contrast. Caveat below: both scores are
  saturated near their maxima, which mechanically prevents a rise.
- **`ens_disagreement` (RF vs HGB, different families) DOES flag it**,
  modestly: P(OOD>ID)=0.583 (Cliff's δ≈0.17, small), median ratio 1.104,
  rises in 7/7 tickers, PSI 0.096 (just under the "moderate" 0.10 line).
  Cross-family disagreement is more shift-sensitive than within-family
  tree variance here.
- **`dist_to_train` flags it strongly** (ratio 2.277, PSI 1.371) — but see
  limitations: this control is contaminated by trending level features, so
  it overstates genuine OOD-ness.
- Under high volatility (secondary), everything rises only slightly;
  entropy is the most sensitive (P=0.623, PSI 0.245) while accuracy drops
  from 0.624 to 0.594 — a mild version of the blind-spot pattern.

## Limitations

1. **Saturated scores.** Median `rf_tree_std`=0.436 (max ≈0.5) and median
   `rf_entropy`=0.948 (max 1.0): this near-chance RF (AUC≈0.53) assigns
   ≈coin-flip probabilities almost everywhere, so these scores have almost
   no headroom to rise under shift. "Does not flag" is therefore partly a
   ceiling effect of a weak model, not a clean refutation/confirmation of
   the paper's mechanism. Re-verification with the calibrated production
   ensemble is needed.
2. **Contaminated positive control.** `dist_to_train` and feature PSI are
   inflated by mechanically trending features (cumulative `obv`, price-level
   `ma_50`/`ma_200`/`bb_upper`/`bb_lower`/`rolling_max`): later rows are
   far from the train centroid partly by construction, not necessarily by
   regime. Excluding/replacing level features would give a cleaner control.
3. **Temporal ≠ labelled OOD.** "Last 20%" is a regime-shift proxy; it mixes
   drift, seasonality and genuinely new regimes. Performance did not degrade
   there, so this contrast cannot show the full paper pattern.
4. **Anti-conservative p-values.** Rows are serially correlated and tickers
   share calendar dates; Mann-Whitney p is reported but effect sizes +
   per-ticker consistency (7/7, 4/7) are the primary evidence.
5. **Proxy scope.** Production probabilities, calibration (isotonic),
   sentiment ensemble members and `bayesian_dropout.py` were not tested;
   `inversion/backtest/uncertainty.py`'s 3-class Poisson-vs-GBM score maps
   only by analogy to the binary |p−q| used here.

## Recommendation — which gates may / may not trust these scores

- **May trust (cautiously, as one weak signal among several):**
  cross-family disagreement such as RF-vs-HGB `ens_disagreement`. It rose in
  7/7 tickers under temporal shift (small effect). Suitable as a *soft*
  monitoring flag, not a hard gate, until re-verified on production probs.
- **May NOT trust for regime gating/sizing:** within-family RF tree-variance
  / vote-entropy alone. By analogy this warns against trusting the
  entropy-based conformal proxy and any same-family variance score in
  `inversion/confidence/uncertainty.py` (its `bootstrap_std` resamples rows
  of fixed probs, so it is not a model-refit uncertainty either), and against
  MC-dropout-style scores the paper already indicts.
- **Distance-based monitors:** promising (strongest signal) but only after
  removing trending level features (or using stationary transforms) and
  calibrating thresholds on an ID holdout; as-is it would fire on calendar
  time alone.
- **Before any gating/sizing use:** rerun this protocol with (a) production
  calibrated ensemble probabilities, (b) a stronger-than-chance model so
  scores are not saturated, (c) an explicit regime holdout (e.g. train
  excluding a high-volatility period such as 2020/2022, test inside it),
  and (d) block-bootstrap intervals across time/tickers.

## Evidence

Command: `uv run python docs/research/ood_uncertainty_check.py`
(exit 0; key output reproduced in the tables above — pooled comparison,
feature PSI mean/median/max = 1.570/0.112/14.406, performance ID vs OOD,
high-volatility secondary contrast, and pre-registered verdict lines).
