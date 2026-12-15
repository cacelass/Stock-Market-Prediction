# Improvements audit — Dec 2026 (read-only evidence synthesis)

Date: 2026-12-15
Scope: weaknesses and improvement opportunities in the stock prediction/trading
system, ranked by expected value. No code was changed for this audit; the only
file created is this report.
Primary sources (all numbers below are cited to these, none invented):
`reports/walk_forward_canonical.md` (canonical WF, EVAL-WF-001),
`docs/research/model_improvement_report.md` (Passes 1–3, 2026-12-11),
`docs/research/feature_value_audit.md` (2026-06-10),
`docs/research/fund_mandate.md` (FUND-001, promotion gates §4),
`docs/research/ood_uncertainty_report.md` (PAPER-0461), plus `git log` and
spot-checks quoted literally in the Appendix.

> One-sentence verdict: the system has **no evidenced OOS edge over buy & hold
> on any protocol tried so far**, its probabilities are **severely
> miscalibrated (slope 0.162)**, and most of the last session's work added
> standalone modules and gates that are **not wired into the production
> pipeline**, so there is still nothing measured to promote
> (`fund_mandate.md` §5: all §4 gates NOT met).

---

## 1. Current honest state

### 1.1 Canonical walk-forward (the most recent, cleanest protocol)

Protocol (`reports/walk_forward_canonical.md` lines 7–13; `scripts/walk_forward_canonical.py`):
rolling train=500 / test=63 / step=63, embargo=5 (= 5d target horizon),
cost 15 bps/side, RF(100 trees, `class_weight='balanced'`) retrained per fold,
strategy = long if previous day's prediction is 1 else cash. 401 folds total
across 7 tickers (62/65/62/40/62/62/48).

Derived gaps from the summary table (lines 19–25; gap = net − B&H, gross ≈
net + cost are arithmetic on the reported means, labelled derived):

| ticker | folds | AUC mean | strategy net mean/fold | B&H mean/fold | gap (derived) | cost mean/fold | gross≈net+cost | cost/gross≈ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 62 | 0.5452 | −0.0010 | 0.0644 | −0.0654 | 0.0088 | 0.0078 | 1.13 |
| AMZN | 65 | 0.5824 | 0.0004 | 0.0714 | −0.0710 | 0.0082 | 0.0086 | 0.95 |
| GOOGL | 62 | 0.5821 | 0.0059 | 0.0593 | −0.0534 | 0.0086 | 0.0145 | 0.59 |
| META | 40 | 0.5956 | 0.0037 | 0.0745 | −0.0708 | 0.0063 | 0.0100 | 0.63 |
| MSFT | 62 | 0.5798 | 0.0073 | 0.0537 | −0.0464 | 0.0065 | 0.0138 | 0.47 |
| NVDA | 62 | 0.5489 | 0.0152 | 0.1402 | −0.1250 | 0.0093 | 0.0245 | 0.38 |
| TSLA | 48 | 0.5789 | 0.0363 | 0.1061 | −0.0698 | 0.0105 | 0.0468 | 0.22 |

Quantified turnover/cost problem (parse of the fold tables, Appendix A1):
mean position changes per 63-day fold range 4.22 (META) to 7.00 (TSLA),
costing 0.63–1.05 % per fold on average; **cost consumes ≈22 % (TSLA) to
>100 % (AAPL) of the gross mean** — for AAPL and AMZN the gross signal does
not even cover the cost of trading it. Simultaneously, **17–47 % of folds have
zero position changes** and (in the fold tables) net ≈ 0.0000, i.e. the model
sits in cash for whole quarters while B&H averages +5.4 % to +14.0 % over
those same folds. The drag is therefore two-sided: churn-when-active **and**
abstention-when-cash. Accuracy means (0.54–0.68) flatter the model: AUC means
are only 0.545–0.596 with std ≈0.10–0.14 and fold-level AUC minima as low as
0.257 (AAPL). Per `fund_mandate.md` §4.4, promotion needs mean AUC ≥ 0.60 for
≥4/7 tickers and none < 0.55 — **no ticker reaches 0.60 in canonical WF**
(best: META 0.5956), and AAPL (0.5452) and NVDA (0.5489) are below 0.55.

### 1.2 Single-split OOS (`viabilidad`, Pass 1 rerun) — a different protocol, same sign

`model_improvement_report.md` lines 54–63: portfolio **60.79 % vs buy & hold
281.23 %**, Sharpe 0.48, MaxDD −41.24 %, only 2/7 tickers beat their B&H.
Stored baseline (lines 12–21): 77.50 % vs 281.70 %, Sharpe 0.48, MaxDD
−37.66 %, 3/7. Thresholds moved materially with no code change (AMZN
0.68→0.52, AAPL 0.58→0.54, line 80) — evidence of calibration/threshold
instability, not improvement. Canonical WF and viabilidad are different
protocols (daily binary vs calibrated-threshold trading); both underperform
B&H, and neither may be cherry-picked.

### 1.3 Calibration

Overall calibration slope **0.162 (95 % CI −0.009 to 0.329), slope≠1
significant** (`model_improvement_report.md` line 26;
`reports/calibration_by_regime.csv` header row, n=11 619). Regime slopes are
all far below 1 (bear 0.116, bull 0.077, high_vol 0.139 in that CSV). Under
`fund_mandate.md` §2.1/§2.5, slope outside [0.7, 1.3] ⇒ Kelly = 0 and sizing
from probabilities is prohibited: **the system is born in the halt state for
probability-based sizing**.

### 1.4 Promotion status

`fund_mandate.md` §5 (lines 277–285): **every §4 gate fails** — net return vs
B&H, ≥4/7 beating own B&H, Sharpe ≥0.80, MaxDD ≥ −15 %, AUC ≥0.60, calibration
in [0.7, 1.3], and no evidenced signed paper trading (≥12 weeks / ≥100
resolved signals, §4.5). Role permitted today: research/paper only, real
capital 0 %. Every experiment below is judged against these gates, not
against in-sample or accuracy improvements.

### 1.5 What the last session actually shipped (`git log --oneline -30`, Appendix A5)

Useful infrastructure, mostly **not yet wired into the measured pipeline**:
canonical WF report/script (EVAL-WF-001, `8c73247`), reproducible interim
builder (FEAT-PIPE-001, `a44d3e8`), feature-adoption gate helper
(`99168bf`), temporal-clustering wiring into the feature builder (`f254510`),
backtest PnL fix (`9d63093`), fund mandate (`623f778`/FUND-001), OOD check
(`89340a7`), plus a long tail of standalone candidate modules (EXPMA slope,
RRQR factors, dynamic market embedding, cross-sectional neutralization,
mean-reversion descriptors, news co-mention centrality, RL variants — see
§2.7). Passes 1–3 of `model_improvement_report.md` already verified by grep
that the Pass-2/3 helpers (`add_clustering_features`, jitter oversampling,
`confirm_regimes`, sentiment-dynamics/emotion/predictability features,
eval/risk helpers) have **zero references in the production pipeline files**
(lines 37, 113, 142–145, 169).

---

## 2. Weaknesses ranked by expected value

Ranking criterion: (size of evidenced drag or gate blocked) × (probability a
defined experiment fixes it) ÷ (effort + calendar time). Each item gives
evidence, a concrete experiment/fix, effort/risk, and the **exact metric**
that would prove improvement, aligned to `fund_mandate.md` §4.

### W1 — Signal/horizon mismatch: daily binary trading of a 5-day target; cost drag + cash abstention

- **Evidence.** Target = "up >2 % in 5 trading days"
  (`inversion/data/make_dataset.py` lines 16–18, cited in `fund_mandate.md`
  §1.3); canonical strategy instead applies each day's binary prediction to
  the next day only (`scripts/walk_forward_canonical.py` lines 24–26,
  156–170). Result (§1.1): cost eats 22–>100 % of gross mean; 17–47 % of
  folds never trade and earn 0 while B&H earns +5–14 %/fold on average.
  `fund_mandate.md` §2.4 already proposes the fix direction as a rule
  (5-day minimum holding; daily turnover ≤20 % NAV) — it is not implemented
  in the canonical strategy.
- **Experiment (pre-register variants, same folds/costs/embargo):**
  (a) 5-day minimum holding: position changes only every ≥5 trading days or
  on kill-switch; (b) hysteresis on probability: enter ≥τ_hi, exit <τ_lo
  (τ from train only); (c) smoothed probability (e.g. 5d rolling mean of
  P(up>2 %/5d)) thresholded — the recorded per-fold `proba` in
  `_RecordingClassifier` (script lines 178–208) makes this a wrapper change,
  no retraining redesign; (d) non-overlapping 5d rebalance (trade only at
  fold-relative 5d grid); (e) always-invested variant with prob-weighted
  exposure ∈ [0,1] to remove all-cash quarters (tests whether abstention,
  not selection, is the main drag). Report net, gross, #changes, % cash days
  per variant per ticker.
- **Effort/risk.** Low–medium (days; reuses canonical folds). Risk: fewer
  trades ⇒ higher variance per fold; smoothing delays exits in crashes —
  judge on pooled folds, not single folds.
- **Metric that proves it (§4.1 + §4.4).** Mean strategy net per fold > mean
  B&H over the *same* folds for ≥4/7 tickers **and** pooled net > EW B&H in
  the same window, **and** cost/gross materially below 1.0 for every ticker.
  A variant that only cuts cost but still trails B&H is a cheaper failure,
  not a promotion.

### W2 — Calibration slope 0.162: probabilities unusable for sizing/thresholds

- **Evidence.** Slope 0.162, CI −0.009…0.329, slope≠1 significant (n=11 619);
  regime slopes 0.077–0.139 (§1.3). Threshold instability across reruns with
  unchanged code (AMZN 0.68→0.52; `model_improvement_report.md` line 80).
  Mandate consequence: Kelly=0 while slope ∉ [0.7, 1.3] (`fund_mandate.md`
  §2.1, §2.5).
- **Experiment.** Nested recalibration **inside** each WF fold: fit Platt
  (logistic) and isotonic on a train-only calibration slice (e.g. last 20 %
  of the 500-row train window, embargoed), apply to test; compare (i) raw,
  (ii) global Platt, (iii) isotonic, (iv) regime-conditional Platt (regime
  from train-period volatility/bull-bear split, pre-registered taxonomy per
  mandate §6.3/D10). Also sweep recalibration cadence implicitly via the
  rolling 500-row window (already per-fold) vs frozen-for-4-folds. Fixed
  thresholds versioned *before* each test fold (mandate §1.3).
- **Effort/risk.** Medium. Risk: recalibration cannot create ranking skill —
  with AUC ≈0.55–0.60, a perfect monotone remap leaves AUC unchanged; expect
  Brier/threshold gains at best. Regime-conditional fits on small slices may
  overfit (regime CIs in the CSV are wide).
- **Metric that proves it (§4.4).** OOS slope ∈ [0.7, 1.3] (CI not excluding
  significance) on ≥500 resolved predictions, **with** Brier score/improvement
  vs raw, **and** net return not worse than raw under W1's best holding rule.
  Slope fixed but net still ≤ B&H ⇒ still not promotable (§4.1 dominates).

### W3 — Non-stationary level features and a redundant/noise-heavy feature set

- **Evidence.** `feature_value_audit.md`: price-level cluster
  (`close/high/low/open/vwap`, |r|≥0.9997; with `ma_50`/`bb_*`/
  `rolling_max`/`obv` |r|≈0.99+) — "non-stationary levels, not predictive
  features" (lines 134–139); `bb_upper==bb_lower==ma_50` degenerate in the
  audited CSVs (line 136; code has since been fixed to real 20/2σ bands,
  `inversion/features/build_features.py` lines 1299–1304, but the level
  correlation persists mechanically); negative permutation importance for
  `volatility_21` (−0.00201), `volatility` (−0.00159), `lag_1`, `volume`,
  `lag_20`, `vwap`, `momentum_63`, `quarter`, `high`, `log_volume` (lines
  291–294); top permutation features are tiny (+0.00238 ma_200 level,
  +0.00218 sentiment_ma5). OOD report adds that level features contaminate
  distance monitors: feature PSI mean 1.570 / max 14.406, "a few trending
  features shift enormously" (`ood_uncertainty_report.md` lines 75–77, 121–125).
- **Experiment.** Stationary ablation as one paired WF A/B per group (use the
  existing gate, W7): (i) drop raw levels (`close/high/low/open/vwap/bb_upper/
  bb_lower/rolling_max/ma_50/ma_200/obv`), keep stationary transforms
  (`close/ma_200−1`, `ma50/ma200`, `drawdown` already exists, `bb_position/
  bb_width`); (ii) dedupe (`oc_range`≈`return`, `rsi_ma`≈`rsi`, one
  volatility); (iii) drop the negative-permutation list. One group at a time
  so effects are attributable.
- **Effort/risk.** Low–medium (feature-list change + canonical rerun). Risk:
  `ma_200` level was the top permutation feature (+0.00238) — test its ratio
  form rather than deleting the information.
- **Metric that proves it (§4.4 + adoption gate).** Paired-fold mean ΔAUC > 0
  with worst-fold drop within tolerance (gate defaults in
  `walk_forward_framework.py` lines 167–206), **and** no ticker mean AUC
  < 0.55 after the change, **and** `dist_to_train` PSI no longer dominated by
  calendar trend (re-run of the OOD check's control).

### W4 — Ensemble "optimized" weights are unstable and worse than equal weights

- **Evidence.** Pass 3 measurement on saved models (`model_improvement_report.md`
  lines 153–161): weighted vs equal-average **mean ΔAUC −0.033, mean ΔAcc
  −0.083**; AMZN ΔAUC −0.095 (weights rf_sent 0.9), META −0.054 (rf_sent 0.9),
  4/4 tickers worse on accuracy. Caveat stated there: saved weights may
  overlap the evaluation slice, so this is not clean OOS — which is itself
  the problem: the weights were never validated nested-OOS.
- **Experiment/fix.** (1) Immediate: default to equal weighting until
  revalidated (one-line config decision, evidence above). (2) Proper test:
  nested weight derivation — fit weights (simplex-constrained or stacking
  logistic) on train folds only, shrink toward equal
  (w = (1−α)·equal + α·opt, α pre-registered, e.g. 0.5), evaluate per WF fold.
- **Effort/risk.** Low for (1), medium for (2). Risk: stacking on 500-row
  windows with correlated members overfits winners (exactly the AMZN/META
  failure mode); shrinkage is the mitigation, not optional.
- **Metric that proves it (§4.4).** Paired per-fold ΔAUC (weighted − equal)
  mean > 0 **and** worst-fold ΔAUC ≥ −0.02 (pre-register tolerance), on
  strictly nested folds; accuracy alone does not count.

### W5 — GOOGL schema drift breaks cross-ticker comparability

- **Evidence.** Interim CSVs today: GOOGL 106 cols / 4 638 rows vs 47 cols
  for the other six (Appendix A3; same snapshot as `feature_value_audit.md`
  line 30). Canonical WF therefore trades GOOGL on **31 features vs 39** for
  the rest (`walk_forward_canonical.md` lines 469–475) — not because GOOGL
  is worse, but because `available_feature_cols()` intersects constants with
  whatever file is loaded (`inversion/models/constants.py` lines 75–83;
  macro block lines 59–69 present only in GOOGL's file). GOOGL's file also
  lacks `bb_upper/bb_lower/rolling_max/obv` (Appendix A3 check) and carries
  the rich `eb_*`/microstructure block whose provenance/leakage "cannot be
  confirmed from CSV alone" (`feature_value_audit.md` line 173). The new
  builder (`a44d3e8`) deliberately produces common features only and notes
  macro columns "ausentes a propósito" (`build_interim_features.py` line 51),
  so drift will persist until the contract is fixed at the source.
- **Fix.** Freeze one schema: regenerate all 7 interim files with
  `build_interim_features.py`, assert identical feature lists (documented
  exceptions only: META/TSLA later start dates), decide explicitly whether
  macro/VIX/sector columns are in or out for *every* ticker, and add a
  schema-equality test. Quarantine GOOGL-only `eb_*` features until their
  builder is audited with a no-lookahead test.
- **Effort/risk.** Medium (data rebuild + contract test; low modelling risk).
  This alone does not raise AUC, but every other A/B above is uninterpretable
  across tickers until it is done — it is a prerequisite, ranked here by
  direct EV, scheduled first in §3.
- **Metric that proves it.** Identical `available_feature_cols()` output for
  all 7 tickers in CI; canonical WF rerun with equal feature counts; §4 gates
  then comparable per ticker. (Gate: `fund_mandate.md` §6.3 reproducibility —
  fixed dataset/window/thresholds.)

### W6 — Sentiment: historically ~zero coverage for GOOGL, unverifiable alignment elsewhere

- **Evidence.** Quick check of today's interim CSVs (Appendix A2): GOOGL
  `sentiment_score` nonzero fraction **0.1 %** (5 unique values; by year
  2015–2025 ≈0.000 in almost every year), vs ≈100 % nonzero for the other
  six — an asymmetry that itself signals a broken/placeholder series, not a
  real cross-ticker difference. `feature_value_audit.md` lines 172, 302:
  missing sentiment is neutral-filled, creating an artificial
  "no news = neutral" regime; news timestamp alignment is not verifiable
  from the CSVs. Pass 1: the hybrid signal went from degenerate (0 trades)
  to 47 trades purely from a coverage change in the data
  (`model_improvement_report.md` line 76, 81) — i.e. sentiment "improvement"
  claims so far have been data-state artefacts. A live pipeline now exists
  (`9021df6`: `inversion/sentiment/pipeline.py`; live NewsAPI fetcher
  `06c07db`), but a live pipeline produces **forward** data only; it cannot
  retroactively create timestamped historical coverage without a point-in-time
  news archive.
- **What validation would take.** (1) Coverage audit on the live pipeline:
  per ticker, % trading days with ≥1 news item timestamped **before** the
  decision deadline (mandate D6), distribution of items/day, and the
  neutral-fill rate — reported, not assumed. Drop/mask GOOGL sentiment cols
  until then (near-constant, 2–5 unique values: `feature_value_audit.md`
  line 97). (2) Forward-only ablation: sentiment on/off on data accumulated
  after the pipeline freeze, judged by the adoption gate on forward folds.
  (3) Historical backfill only from a point-in-time archive with
  publication timestamps; same-day-after-close items must be lagged to next
  trading day, with a leakage test.
- **Effort/risk.** High in calendar time (mandate §4.5 needs ≥12 weeks /
  ≥100 resolved paper signals regardless); engineering is medium. Risk:
  timestamp leakage is the classic failure and would fabricate edge.
- **Metric that proves it (§4.5 + gate).** Pre-registered coverage threshold
  met for ≥4/7 tickers (threshold itself is a user decision, D6-style — do
  not tune it after seeing results), then paired ΔAUC/Δnet > 0 on forward
  folds with the gate's worst-fold condition, then the §4.5 paper window.

### W7 — Candidate features implemented but never A/B-tested (gate exists, unused outside tests)

- **Evidence.** This session's log adds, among others: EXPMA slope/ROC
  (`92a2066`), RRQR common factors (`9a9872c`), rolling dynamic market
  embedding (`1691cd8`), cross-sectional neutralization (`ecf577b`),
  mean-reversion descriptors (`15d0572`), news co-mention centrality
  (`6176ab5`, self-labelled exploratory), temporal-clustering regime features
  (`f254510`). Spot-check (Appendix A4): `add_expma_slope_features`,
  `RRQRFactors`, `neutralize_cross_section`, `add_clustering_features`,
  `add_sentiment_dynamics_features` have **no references** in
  `build_interim_features.py`, `constants.py`, `build_features.py`,
  `main.py`, or `scripts/walk_forward_canonical.py` (grep exit 1).
  Temporal clustering is the partial exception: wired into
  `add_derived_features` (`build_features.py` line 1354) but its `tc_*`
  columns are **not in `constants.FEATURE_COLS`**, so
  `available_feature_cols()` drops them, and no `tc_*` column exists in any
  current interim CSV (Appendix A3). The adoption gate
  `evaluate_feature_adoption` (`99168bf`; framework lines 167–261) requires
  paired same-fold OOS improvement + worst-fold bound + written rationale —
  and is currently referenced **only by its own tests** (repo grep,
  Appendix A4). The GOOGL-only candidates with positive permutation
  importance (`vwap_dev_5d` +0.00242, `eb_prob_combined` +0.00196,
  `ret_info_ratio_5d` +0.00144; `feature_value_audit.md` lines 225–242) are
  in the same pending queue.
- **Experiment.** One-at-a-time paired canonical-WF A/Bs through the gate:
  baseline = current contract; candidate = baseline + one feature family
  (builder must emit it and constants must list it). Pre-register
  `min_mean_delta` (suggest ≥0.005 AUC) and `max_worst_fold_drop` (suggest
  ≤0.02) **before** running, with the economic rationale string the gate
  requires. Batch order by prior evidence: stationary transforms (W3) →
  `vwap_dev_5d/20d` + `ret_info_ratio_5d` rebuilt for all tickers →
  EXPMA slope → temporal clustering (after W5 contract fix) → RRQR/embedding/
  neutralization (need panel-level builder work) → sentiment dynamics (after W6).
- **Effort/risk.** Low per candidate (hours–days) once W5 is done; panel
  features (RRQR, embedding, neutralization) are medium. Main risk is
  multiple-testing snooping across many candidates — the gate's rationale +
  pre-registered deltas are the discipline; report rejects too.
- **Metric that proves it.** Gate verdict `adopt` (all conditions, framework
  lines 195–207) **and** the §4.4 AUC floors still hold per ticker. A
  candidate adopted on ΔAUC alone that worsens net-under-W1 fails §4.1.

### W8 — Uncertainty scores do not flag shift; do not gate or size on them yet

- **Evidence.** `ood_uncertainty_report.md` lines 68–73, 95–110: pooled
  ID→OOD (6 049 vs 6 049 rows), pre-registered rule P(OOD>ID) ≥0.55 and ratio
  ≥1.10: `rf_tree_std` P=0.497 ratio 1.000 (**no**), `rf_entropy` P=0.499
  ratio 1.001 (**no**), cross-family `ens_disagreement` P=0.583 ratio 1.104
  7/7 tickers (yes, small effect), `dist_to_train` yes but contaminated by
  level features (W3). Scores are saturated (median entropy 0.948/1.0) at
  AUC≈0.53, and performance did not degrade ID→OOD (AUC 0.534→0.523), so the
  blind-spot pattern is only partially testable today (lines 79–83, 114–135).
- **Experiment.** After W2+W3 (calibrated probs, stationary features): rerun
  the same pre-registered protocol on **production** calibrated ensemble
  probabilities, with an explicit regime holdout (train excluding
  2020/2022-style high-vol periods, test inside them) and block-bootstrap
  intervals (report lines 153–157). Only `ens_disagreement`-type cross-family
  scores and a decontaminated distance monitor may candidate as *soft* flags.
- **Effort/risk.** Medium. Risk: ceiling effects persist while AUC≈chance;
  a "verified" flag on a near-chance model still must not feed sizing
  (mandate §2.5 calibration halt governs).
- **Metric that proves it.** Same pre-registered rule (P≥0.55, ratio≥1.10,
  majority of tickers) met on production probabilities under a labelled
  regime holdout — plus, for any sizing use, the §4.4 calibration gate.
  Until then: uncertainty may be *reported* (mandate §6.2 monthly memo),
  not acted on.

---

## 3. Quick wins vs structural projects

### Quick wins (days; no calendar wait; do in this order)

1. **Freeze the schema (W5 prerequisite).** Regenerate all interim files via
   `build_interim_features.py`, assert one feature contract, decide
   macro-in/out, add the equality test. Unblocks every A/B below.
2. **Holding/smoothing variants on recorded probas (W1).** Wrapper-level
   change in the canonical runner; same folds. Highest direct EV per hour.
3. **Equal-weight ensemble default (W4 step 1).** Config decision on existing
   evidence (ΔAUC −0.033); revalidate nested only if pursued.
4. **Stationary-feature ablation (W3) through the existing gate (W7).**
   Feature-list change + canonical rerun.
5. **Mask GOOGL sentiment columns** (near-constant, W6) pending coverage
   proof — removes a fake-neutral regime from one ticker now.
6. **Nested Platt recalibration measurement (W2 first pass).** Global Platt
   per fold; regime-conditional only if global improves Brier without
   hurting net.

### Structural projects (weeks–months, some calendar-bound)

1. **Sentiment validation (W6):** live-pipeline coverage audit, point-in-time
   backfill or forward-only accumulation, then the §4.5 paper window
   (≥12 weeks, ≥100 resolved signed signals). Calendar-bound by design.
2. **Macro/cross-asset sourcing for all tickers (W5 remainder):** VIX/sector/
   treasury/USD for 6/7 tickers from a local, reproducible source — the
   builder currently omits them deliberately (line 51).
3. **Regime-conditional calibration + monitoring cadence (W2/W8):** taxonomy
   decision (mandate D10), monthly memo reporting (§6.2), OOD re-verification
   on production probs after W3.
4. **Panel-level candidate features (W7 tail):** RRQR factors, dynamic
   embedding, cross-sectional neutralization need a multi-ticker panel
   builder and pooled evaluation design; the 7-ticker universe is thin for
   cross-sectional methods (noted in `neutralization.py` lines 3–5).
5. **Signed paper-trading ledger (mandate §6.1).** Prerequisite for §4.5
   regardless of modelling progress; start the clock as soon as W1's best
   variant is frozen, *before* it is proven — paper is the measurement, not
   the reward.

---

## Appendix — literal outputs of quick checks run for this audit

### A1. Canonical WF fold parse (cost/turnover/zero-change folds)

Command: python3 parse of `reports/walk_forward_canonical.md` summary and
fold tables (script in session transcript). Output:

```
AAPL folds=62 AUCmean=0.5452 netMean=-0.0010 BHmean=0.0644 gap=-0.0654 costMean=0.0088 gross~0.0078 cost/gross~1.13
AMZN folds=65 AUCmean=0.5824 netMean=0.0004 BHmean=0.0714 gap=-0.0710 costMean=0.0082 gross~0.0086 cost/gross~0.95
GOOGL folds=62 AUCmean=0.5821 netMean=0.0059 BHmean=0.0593 gap=-0.0534 costMean=0.0086 gross~0.0145 cost/gross~0.59
META folds=40 AUCmean=0.5956 netMean=0.0037 BHmean=0.0745 gap=-0.0708 costMean=0.0063 gross~0.0100 cost/gross~0.63
MSFT folds=62 AUCmean=0.5798 netMean=0.0073 BHmean=0.0537 gap=-0.0464 costMean=0.0065 gross~0.0138 cost/gross~0.47
NVDA folds=62 AUCmean=0.5489 netMean=0.0152 BHmean=0.1402 gap=-0.1250 costMean=0.0093 gross~0.0245 cost/gross~0.38
TSLA folds=48 AUCmean=0.5789 netMean=0.0363 BHmean=0.1061 gap=-0.0698 costMean=0.0105 gross~0.0468 cost/gross~0.22
AAPL n=62 zero=22 (35.5%) mean_changes=5.84 max=21
AMZN n=65 zero=26 (40.0%) mean_changes=5.46 max=24
GOOGL n=62 zero=23 (37.1%) mean_changes=5.71 max=27
META n=40 zero=17 (42.5%) mean_changes=4.22 max=25
MSFT n=62 zero=29 (46.8%) mean_changes=4.35 max=20
NVDA n=62 zero=20 (32.3%) mean_changes=6.21 max=26
TSLA n=48 zero=8 (16.7%) mean_changes=7.00 max=19
```

("gross≈" and "gap" are derived arithmetic on reported means, as labelled in §1.1.)

### A2. Sentiment coverage in current interim CSVs

Command: python3/pandas over `data/interim/features_*_ml_ready.csv`. Output (abridged to load-bearing lines):

```
GOOGL ncols 106 sentiment_cols ['sentiment_score', 'sentiment_noticias', 'sentiment_ma5', 'sentiment_vol', ...]
  sentiment_score nonzero=0.001 mean=0.0002 nunique=5 miss=0.000
  sentiment_ma5 nonzero=0.004 mean=0.0002 nunique=5 miss=0.000
  sentiment_vol nonzero=0.006 mean=0.0011 nunique=5 miss=0.000
AAPL ... sentiment_score nonzero=1.000 mean=-0.1250 nunique=4602 miss=0.003
(AMZN/META/MSFT/NVDA/TSLA likewise nonzero≈1.000, nunique>3200)
GOOGL by year: 2015-2017 mean 0.0 nonzero 0.0; 2018 0.000416/0.003984;
2019 0.001742/0.003968; 2020-2023 0.0/0.0; 2024 -0.002026/0.003968;
2025 0.0/0.0; 2026 0.014740/0.017544
AAPL by year: nonzero_frac 1.0 every year 2015-2026
```

### A3. Schema snapshot + temporal-clustering presence

```
data/interim/features_AAPL_ml_ready.csv 4638 47
data/interim/features_AMZN_ml_ready.csv 4638 47
data/interim/features_GOOGL_ml_ready.csv 4638 106
data/interim/features_META_ml_ready.csv 3283 47
data/interim/features_MSFT_ml_ready.csv 4638 47
data/interim/features_NVDA_ml_ready.csv 4638 47
data/interim/features_TSLA_ml_ready.csv 3760 47
AAPL cols_bb ['bb_upper', 'bb_lower', 'bb_position', 'bb_width']
 corr bb_upper-ma50 0.9999999738406418 equal_frac 0.0
 tc cols none
GOOGL cols_bb [] / tc cols none
```

### A4. Wiring/gate greps

```
grep -rn "add_expma_slope_features|RRQRFactors|neutralize_cross_section|add_clustering_features|add_sentiment_dynamics_features" \
  inversion/data/build_interim_features.py inversion/models/constants.py \
  inversion/features/build_features.py main.py scripts/walk_forward_canonical.py
exit:1        (no matches)
grep "evaluate_feature_adoption" repo-wide: definition in
inversion/backtest/walk_forward_framework.py:167 + tests/test_feature_adoption_gate.py only
```

### A5. Session log (top of `git log --oneline -30`)

```
f3bc21f docs(harness): add IMPL verification report (17/17 PASS)
be51f1a chore(harness): close backlog 784/784 (IMPL verification + pipe tickets + SAMTE/FUND)
ba6de22 docs: regenerate PRD from completed backlog (784/784 done)
9d63093 fix(backtest): correct price-based PnL in backtest_engine and document entrypoints (CLEAN-PIPE-001)
8c73247 feat(evaluation): add canonical walk-forward report (EVAL-WF-001)
a44d3e8 feat(data): add reproducible interim feature builder and fix make features (FEAT-PIPE-001)
16907ac chore(harness): close SAMTE-001 (rejected with evidence)
99168bf feat(backtest): add feature-adoption gate helper (PAPER-0635 adapt)
623f778 chore(harness): close FUND-001 and PAPER-0678
1691cd8 feat(features): add rolling dynamic market embedding (PAPER-0555 adapt)
9a9872c feat(features): add RRQR common-factor features (PAPER-0665 adapt)
92a2066 feat(features): add EXPMA slope/ROC features (PAPER-0673 adapt)
0a1b0bb feat(rl): add downside-penalized reward and policy distillation (PAPER-0618 adapt)
ecf577b feat(features): add cross-sectional neutralization for pooled RF (PAPER-0632 adapt)
89340a7 docs(research): add OOD uncertainty verification check and report (PAPER-0461 adapt)
f254510 feat(features): wire temporal-clustering regime features (PAPER-0377 adapt)
6176ab5 feat(features): add news co-mention centrality features (PAPER-0402 adapt, exploratory)
(+ harness checkpoint commits interleaved)
```

### A6. Calibration CSV header (source of §1.3 regime slopes)

```
reports/calibration_by_regime.csv
all,all,11619,0.16210714448776273,-0.4808959125522675,...,True,500
regime,bear,1183,0.1155... / regime,bull,3349,0.0768... / regime,high_vol,2628,0.1388...
(cols: axis,segment,n,slope_a,intercept_b,se_date,se_ticker,ci_lo,ci_hi,slope_ne_1_significant,n_boot_valid)
```
