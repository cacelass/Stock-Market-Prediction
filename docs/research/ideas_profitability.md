# Profitability ideas grounded in what this system already tried

Date: 2026-12-16
Stream: RESEARCH subagent. No code changed; this file is the only artifact.
Inputs: 700 paper notes in `docs/knowledge/papers/`, the five
`docs/research/adapt_papers_implementation_report*.md`, the canonical
walk-forward audit (`docs/research/improvements_audit_dec2026.md`), the fund
mandate (`docs/research/fund_mandate.md`), and ten 2025-2026 web sources
visited (URLs in section 6).

## TL;DR

The system has no demonstrated OOS edge and its probabilities are unusable for
sizing (calibration slope 0.162). The canonical walk-forward also shows the
strategy is punished twice: costs eat 22 % to >100 % of gross while 17-47 % of
folds sit in cash during a bull market. The highest-value ideas are therefore
**not new features**; they are ideas that make the *decision layer* selective
and cost-aware on top of the existing weak signal:

1. **Meta-labeling**: a secondary model that decides whether a primary signal
   is worth trading, and how much.
2. **Cross-sectional top-k allocation**: rank the 7 tickers each day instead
   of trading each one independently against cash.
3. **Economic threshold + always-invested exposure**: replace the fixed 0.6 /
   class-1 rule with a train-only expected-value threshold and a continuous
   exposure arm.
4. **Stability-path feature selection**: keep only features selected across
   folds, to cut noise without adding a new feature family.
5. **Label-uniqueness sample weights**: correct the effective sample size of
   overlapping 5-day labels.

All five are wrapper-level changes on the already-recorded canonical
probabilities (`_RecordingClassifier` in `scripts/walk_forward_canonical.py`
records `proba` per fold), so none requires retraining the RF to get a first
answer. That is deliberate: with AUC 0.55-0.60, every extra moving part is
another way to overfit.

## 1. What the existing evidence already rules out

From the stream brief and the local reports, these are settled and are not
re-suggested here: mean-reversion+EXPMA features, temporal-clustering
proxies, range-volatility estimators, candle/gap features, trend ratios,
stationary ablation (dropping levels hurts), holding-period / hysteresis /
smoothing variants, nested isotonic/Platt/regime calibration (Brier better,
slope still <<0.7, net worse), optimised ensemble weights (worse than equal),
and RRQR panel factors beyond the modest opt-in result (+0.0096 pooled AUC,
5/7 tickers).

The promotion gate is the target, not AUC alone (`fund_mandate.md` §4):
net > equal-weight buy & hold, >=4/7 tickers beating their own B&H,
Sharpe >= 0.80 and >= B&H + 0.10, MaxDD >= -15 %, AUC >= 0.60 for >=4/7 and
none < 0.55, calibration slope in [0.7, 1.3].

## 2. Local paper-note audit: adapt/adopt decisions not implemented

Method: `grep -l -E '^\*\*Decision: (adapt|adopt)' docs/knowledge/papers/*.md`
returns **114 notes today** (the implementation reports were written against
earlier snapshots of 170/174, so counts differ). Each profitability-relevant
candidate below was checked against `inversion/` with the grep shown. The rest
are already dispositioned in the five implementation reports (mostly RL,
risk-measure theory, portfolio-optimisation theory, or sentiment already
covered).

| Note | Idea worth testing | Code check (grep evidence) | Status |
|---|---|---|---|
| `docs/knowledge/papers/2407.06390v2.md` (JANET) | Split-conformal trade/no-trade gate: act only on singleton `{up}` sets. | `inversion/models/conformal.py` exists (LAC/APS), but `grep -rn conformal inversion --include='*.py'` only returns that module, an `ensemble/calibration.py` method and a comment in `backtest/uncertainty.py`: no gate consumes it. | NOT implemented as a gate |
| `docs/knowledge/papers/2206.12148v1.md` | Sliding-window log-optimal portfolio with time-varying weights. | `grep -rniE 'log.?optimal|growth.?optimal' inversion --include='*.py'` -> no matches. | NOT implemented |
| `docs/knowledge/papers/2301.02754v1.md` | Frequency-dependent log-optimal weights with transaction costs. | Same grep -> no matches; `inversion/trading/portfolio.py` only has equal weights and mechanical rebalance. | NOT implemented |
| `docs/knowledge/papers/2110.11156v3.md` | DAA (dynamic asset allocation) part; AE/DMS parts were implemented in pass 3. | `grep -rniE 'dynamic.?asset|\bdaa\b' inversion --include='*.py'` -> no matches. | NOT implemented |
| `docs/knowledge/papers/2306.07928v1.md` | Probability-weighted "lazy" exposure and cost-aware mean-variance. | `grep -rn add_expma_slope_features inversion` -> only its definition in `features/market_features.py`; `inversion/trading/backtest.py` is binary long/cash (no fractional exposure). | PARTIAL: feature exists unwired; sizing NOT implemented |
| `docs/knowledge/papers/2610.09246v1.md` | Worst-case CVaR with reward-penalty for allocation. | `grep -rniE 'reward.?penalty|worst.?case.?cvar' inversion/risk inversion/optimization --include='*.py'` -> no matches. | NOT implemented |
| `docs/knowledge/papers/1811.10041v1.md` | MC-dropout uncertainty for position sizing / skipping trades. | `grep -rn MCDropoutPredictor inversion --include='*.py'` -> only its definition in `confidence/bayesian_dropout.py`. | NOT wired to sizing |
| `docs/knowledge/papers/1912.07775v1.md` | Change-point-validated regime boundaries / train-window selection. | CUSUM exists in `monitoring/change_point.py` and `monitoring/drift_classification.py`; no use for split or regime selection. | NOT implemented as split signal |
| `docs/knowledge/papers/2006.03014v2.md` | RMT-cleaned cross-ticker correlation/residual features. | `grep -rniE 'rmt|random.?matrix' inversion --include='*.py'` -> no matches. | NOT implemented |
| `docs/knowledge/papers/2201.08283v1.md` | Lead-lag clusters as cross-ticker features. | `grep -rni lead_lag inversion --include='*.py'` -> no matches. | NOT implemented |
| `docs/knowledge/papers/2012.06325v1.md` | Wavelet multi-frequency features. | `grep -rni wavelet inversion --include='*.py'` -> no matches. | NOT implemented |
| `docs/knowledge/papers/2302.13979v1.md` | Wasserstein-Kelly sizing. | `wasserstein_kelly_fraction` exists in `inversion/risk/robust_kelly.py`. | IMPLEMENTED (module only) |

Also relevant but already implemented or unwired-by-design:
`1712.05031v1` produced `break_even_hit_rate`/`timing_expected_value` in
`inversion/evaluation/strategy_benchmark.py`, but `grep -rn` finds them only
there and in `tests/test_adapt_papers_pass3_eval_risk.py` - the decision rule
is not used by any trading/threshold path. `2512.12924v1` (walk-forward
discipline) is already instantiated in `inversion/backtest/walk_forward_framework.py`.

Honest conclusion of the local audit: the 700-note corpus is mostly risk,
portfolio and RL theory. Only the 12 rows above are both unimplemented and
plausibly profit-relevant, and of those only the first five are worth running
before the next model change.

## 3. Web sources collected (2025-2026)

All ten URLs were fetched and read; nothing below is inferred from a title.

| Source | What it actually says | Relevance here |
|---|---|---|
| https://arxiv.org/abs/2612.08107 | Two-stage meta-labeling for medium-term trades: primary event construction, secondary AI model decides take/pass under return targets and holding constraints. | Direct template for idea 1. |
| https://arxiv.org/abs/2510.14986 | RegimeFolio: VIX regime classifier + regime/sector-specific RF/GB ensembles + regime-aware mean-variance with shrinkage covariance; reported Sharpe 1.17 on 34 US equities 2020-2024. | Regime-conditional allocation template (idea 7). |
| https://arxiv.org/abs/2503.18025 | Decision regret pre/post calibration: recalibration fixes miscalibration regret, but grouping loss remains; multicalibration is a cheaper alternative to fine-tuning. | Explains why nested recalibration improved Brier but not net; motivates multicalibration (idea 8). |
| https://arxiv.org/abs/2604.15531 | Falsification audit: many significant walk-forward findings are artifacts under martingale nulls; test complete workflows on zero-predictability synthetic classes. | Mandatory guard for every experiment below. |
| https://arxiv.org/abs/2610.13644 | SelectArena benchmark: tree-based selection (CART, RF importance) and F-Test are Pareto-optimal on performance/runtime; F-Test leads on stability; search-based selection is slow and unstable. | Supports stability-path selection and simple selectors (idea 4). |
| https://arxiv.org/abs/2512.12924 | Rigorous walk-forward protocol; honest insignificant result (p=0.34); strong regime dependence (loses in stable markets, gains in high-vol). | Already a local adapt note; reinforces regime split reporting. |
| https://arxiv.org/abs/2608.01494 | Conformal Kelly: coverage transfers (0.745 vs 0.75 target) but economics do not - net log growth 7-8.5 % vs 9.5 % equal-weight, last on Sharpe/Calmar. | Strong caution against conformal/Kelly sizing as a profit source (idea 6). |
| https://arxiv.org/abs/2606.00060 | BTC ML trading under 10 bps costs: naive sign strategies fail after costs; a cost-aware execution filter (trade only when forecast magnitude exceeds a cost-based threshold) restores profitability. | Direct support for idea 3 (cost-aware threshold). |
| https://arxiv.org/abs/2502.04284 | Multi-period optimal trading with alpha decay and costs: optimal policy is a no-trade zone; trade only when signal strength exits it. | Theory behind cost-aware bands; local hysteresis evidence says expect little. |
| https://arxiv.org/abs/2607.19385 | Top-K portfolio construction from cross-sectional ranks with explicit weights and transaction-cost adjustment. | Portfolio-construction template for idea 2. |

## 4. Ranked ideas

Ranking rule: expected net/fold improvement x probability of surviving a
paired A/B, divided by effort and overfitting risk. "Expected metric" is a
prior, not a claim; each idea states the stop rule that would kill it.

| # | Idea | Source | Exact validating experiment | Expected metric (net/fold, slope, AUC) | Effort | Risk |
|---|---|---|---|---|---|---|
| 1 | Meta-labeling trade filter/sizer | arXiv:2612.08107; local: none | Per canonical fold: primary = recorded `preds==1`; meta-label = forward 5d net return > 0 (after 30 bps round trip); secondary logistic/RF(max_depth=2) on the same feature row + primary proba, trained only on primary-positive train rows with the last 5 train rows purged; test trade only if `q >= q0`, size `min(cap, q)`. Pre-register `q0` = train median. | Trades precision +5-10 pp; net/fold +0.002..+0.006 on >=4/7 tickers; secondary pool AUC >= 0.52 or stop. Slope of traded subset reported (target >= 0.3, unlikely 0.7). | M (2-4 d) | Small meta-train sets (~50-150 rows/fold); overfit. Mitigate: fixed `q0`, report all folds, pooled secondary AUC floor. |
| 2 | Cross-sectional top-k allocation | arXiv:2607.19385; local: `2206.12148v1`, `2301.02754v1` | Pooled RF (`inversion/models/pooled.py`) over the 7 tickers; each test day rank by proba, hold top-k equal-weight (k=1,2,3) or rank-weighted, 5-day overlapping or daily; same 15 bps costs. | Pooled net vs EW B&H: gap from -0.05..-0.12/fold to within +/-0.02; Sharpe +0.1-0.2; if top-k <= EW B&H for every k, stop. | M-L (3-5 d) | 7 correlated mega-caps: little cross-sectional dispersion; still just tech beta. |
| 3 | Economic threshold + always-invested exposure | arXiv:2606.00060, arXiv:2502.04284; local: `1712.05031v1` helper unused | Arms on recorded probas: (A) trade only if `p >= breakeven` computed from train avg win/loss and 30 bps; (B) exposure = clip((p-p10)/(p90-p10),0,1) always invested, no threshold; (C) B with a 30 bps-based dead band. Same folds/costs. | Cost/gross < 0.5 for AAPL/AMZN (now 1.13/0.95); cash days < 10 %; net/fold not worse for >=5/7; honest comparator is B&H, not the current strategy. | S-M (1-2 d) | Hysteresis/smoothing already failed locally. B may just equal B&H minus costs; that is still informative (it separates selection from abstention). |
| 4 | Stability-path feature selection | arXiv:2610.13644; local: `inversion/features/feature_selection.py` | For each fold run the existing RF-importance/ElasticNet selector; keep features chosen in >=60 % of folds (stability path); retrain and compare paired folds. | Paired Delta AUC >= +0.003 mean with worst-fold >= -0.02; feature count -30 % or more; net/fold >= baseline. | S (1 d) | Feature families already failed; gain mostly from noise removal. |
| 5 | Label-uniqueness sample weights | Local: `inversion/features/purged_cv.py` (overlap acknowledged via embargo); web conventions (risklab.ai, fynance docs) | Compute average uniqueness over each 5-day label span; pass as `sample_weight` to the RF; same folds, paired A/B. | Delta AUC +0.003..+0.01; lower fold variance; net/fold >= baseline. | S (0.5-1 d) | `class_weight='balanced'` interaction; small effect. |
| 6 | Conformal singleton trade gate | Local: `2407.06390v2`; arXiv:2608.01494 | Per fold, split calibration from train (purged), build LAC sets on test, trade only singleton `{up}`. | Precision up but trade count collapses; net/fold >= baseline only if precision gain > missed winners. Conformal Kelly evidence says economics probably do not transfer. | S-M | Near-zero trades, like the 17-47 % cash folds. |
| 7 | Regime-conditional expert allocation | arXiv:2510.14986; local: `2110.11156v3` (DAA) | VIX/vol regime from train only; separate RF per regime or regime-specific exposure; compare to one pooled RF. | Sharpe/DD improvement with net/fold not worse; regime slopes reported. | M | Regime proxies and regime calibration already failed locally; high overfit risk on 7 tickers. |
| 8 | Multicalibration by regime | arXiv:2503.18025 | Post-hoc multicalibration (regime x probability bin) on train-only slices, evaluated on test; compare Brier, slope and net to the already-failed Platt/isotonic/regime variants. | Slope from 0.162 toward >=0.3 with net not worse; if only Brier improves, reject (same as prior calibration result). | M | Grouping loss may dominate; small slices. |
| 9 | Frequency-aware rebalancing | Local: `2301.02754v1` | Log-optimal weights on a sliding window, rebalanced every 1/5/10 days with 15 bps; compare pooled net and turnover. | Beats daily rebalancing net by more than costs; if holding variants fail again, stop. | M | Holding-period variants already failed. |
| 10 | Worst-case CVaR reward-penalty sizing | Local: `2610.09246v1` | Replace fixed fraction with worst-case CVaR allocation on train return scenarios; compare DD and net per fold. | Lower MaxDD with net/fold not worse; if net falls, reject. | M | Risk-only gain; no edge to allocate. |
| 11 | MC-dropout uncertainty sizing | Local: `1811.10041v1` | Use `MCDropoutPredictor` on an RF surrogate? No - RF has no dropout; only ensemble disagreement is available. Use `ens_disagreement` to skip trades. | Precision gain; OOD report says `rf_entropy`/`tree_std` do not flag shift (P~0.5), so expected ~0. | S | Method not applicable to RF; low ceiling. |
| 12 | Change-point training windows | Local: `1912.07775v1` | Detect change points on train returns/vol only; start the 500-row window at the last change point (or weight recent regime). | Paired Delta AUC > 0 with worst-fold bound; if regime proxies fail as before, stop. | M | Regime proxies failed; window shortening raises variance. |

## 5. What to run next round (top 3, pre-registered)

Protocol for all three: same canonical folds (`scripts/walk_forward_canonical.py`),
same 15 bps/side, same embargo=5, no retuning of the RF, and a written
pre-registration of the decision rule before looking at results. Report per
ticker and pooled: net mean/fold vs B&H mean/fold on the same folds, Sharpe,
MaxDD, cost/gross, % cash days, position changes, AUC and calibration slope of
the traded subset. Adopt only through
`inversion/backtest/walk_forward_framework.py::evaluate_feature_adoption`
with `min_mean_delta` and `max_worst_fold_drop` fixed in advance.

1. **Meta-labeling** (highest EV): it is the only idea that changes *what is
   predicted* (trade success) rather than *how the same signal is dressed*.
   It directly targets precision and gives a sizing variable, and it can fail
   cleanly (secondary AUC floor).
2. **Cross-sectional top-k**: it is the only idea that uses the fact that
   there are 7 correlated names instead of 7 independent binary bets, and it
   removes the cash-abstention drag by construction.
3. **Economic threshold + always-invested arm**: cheapest and most diagnostic.
   The always-invested arm answers whether the current failure is selection
   or abstention; the EV-threshold arm turns the unused `break_even_hit_rate`
   into an actual decision rule.

Before trusting any positive result, run the falsification check from
arXiv:2604.15531 on synthetic zero-predictability returns with the same
workflow; a workflow that finds edge there is falsified.

## 6. Sources actually visited

Local:
- `docs/research/improvements_audit_dec2026.md` (canonical WF numbers, W1-W8)
- `docs/research/fund_mandate.md` (promotion gates)
- `docs/research/adapt_papers_implementation_report.md` and pass 2 / pass 3 reports
- The 12 paper notes listed in section 2
- `inversion/models/conformal.py`, `inversion/risk/robust_kelly.py`,
  `inversion/trading/backtest.py`, `inversion/trading/signals.py`,
  `inversion/trading/portfolio.py`, `inversion/features/purged_cv.py`,
  `scripts/walk_forward_canonical.py`

Web (fetched):
- https://arxiv.org/abs/2612.08107
- https://arxiv.org/abs/2510.14986
- https://arxiv.org/abs/2503.18025
- https://arxiv.org/abs/2604.15531
- https://arxiv.org/abs/2610.13644
- https://arxiv.org/abs/2512.12924
- https://arxiv.org/abs/2608.01494
- https://arxiv.org/abs/2606.00060
- https://arxiv.org/abs/2502.04284
- https://arxiv.org/abs/2607.19385

---

## Outcomes (Dec 2026) — every idea tested

| # | Idea | Experiment report | Verdict |
|---|------|-------------------|---------|
| 1 | Meta-labeling filter/sizer | `meta_label_ab_report.md` | **Fail** — filtered −0.0253/fold (t=−1.02); keeps worse entries than it drops |
| 2 | Cross-sectional top-k allocation | `topk_allocation_ab_report.md`, `topk_risk_ab_report.md` | **Nominal only** — top2_weekly 0.0860 vs 0.0093 baseline (t=2.88) and 90.6% of B&H gap, but MC random-rotation p=0.070 and worst-fold −0.466 vs B&H −0.232; risk overlays de-risk proportionally, no fix |
| 3 | Economic threshold / always-invested | `threshold_regime_ab_report.md`, `tilt_exposure_ab_report.md` | **Fail** — threshold passes bar narrowly but fragile (2× turnover, 1/7 t≥2); tilt never beats equal weight; cross-sectional Spearman 0.0046 (t=0.54) = no ranking signal |
| 4 | Stability-path feature selection | `stability_selection_ab_report.md` | **No-lift** — ΔAUC +0.0002 (p=0.98), net slightly worse despite −52% features |
| 5 | Label-uniqueness weights | `uniqueness_weights_ab_report.md` | **No-lift** — ESS 497.5/500 unchanged; overlap not fixable by these weights |

RRQR follow-up (`rrqr_pooled_profit_ab_report.md`): pooled AUC +0.0096 (t=1.99) does **not** translate to net return (−0.77%/fold, t=−1.48). AUC is not a sufficient adoption criterion.

Conclusion: none of the ranked ideas robustly makes the system more profitable than the current model. `TopKAllocator` (top-k) remains opt-in, not promoted; `include_rrqr` remains opt-in, not default. Promotion of either is a user decision.

## Outcomes round 3 (Dec 2026) - new idea families

| Idea | Experiment report | Verdict |
|---|---|---|
| Relative strength (xs rank/spread/z, self-excluded beta) | `relative_strength_ab_report.md` | **No-lift** - +0.0050 AUC but worst-fold -0.298, 3/7 tickers |
| Multi-horizon ensemble (3d/5d/10d, 5d+cost) | `multihorizon_ensemble_ab_report.md` | **Not confirmed** - all deltas slightly negative; dispersion falls, mean does not rise (p10 alone +0.0235, t=1.33) |
| Dual-target exit (P(r>0) instead of 1-P(>2%)) | `dual_target_exit_ab_report.md` | **Not validated** - primary +19bps (t=0.53); P(r>0) AUC 0.578 <= P(>2%) 0.588 (no added information) |

Pattern after ~25 experiment families: the per-ticker daily OHLCV+VADER signal shows no robust net-of-cost edge under any transformation tested. Remaining credible paths are new data (fundamentals, intraday/LOB, pre-2026 news history), not new transforms of the same data.
