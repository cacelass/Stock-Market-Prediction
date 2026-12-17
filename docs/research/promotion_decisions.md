# Promotion decisions (Dec 2026)

Decisions taken after the full experiment campaign (4 parallel streams + paper/idea
search + every ranked idea tested). Each decision cites the report that evidences it.

## Summary

**User decision (2026-12-17): `top2_weekly` and `include_rrqr=True` were APPROVED for
default use** (accepted risk, documented caveats), and **D1–D11 were approved**
(cf. `fund_mandate.md` §7). Everything else stays opt-in. The system stays
**NOT PROMOTED** against buy & hold for real capital, per `fund_mandate.md`.

| Candidate | Decision | Evidence | What would change it |
|---|---|---|---|
| `TopKAllocator` top2_weekly | **PROMOTED as default allocation** (user-approved 2026-12-17; equal-weight fallback without probabilities) | `topk_allocation_ab_report.md`: 0.0860 vs 0.0093 baseline net/fold (t=2.88) but random-rotation control p=0.070, worst-fold −0.466 vs B&H −0.232; `topk_risk_ab_report.md`: no overlay fixes the tail without losing the mean; `rrqr_topk_combo_ab_report.md`: in the 16-fold span top2 = 0.0259 vs B&H 0.0390 | Ranking distinguishable from random rotation (p<0.05) and worst-fold within B&H's, on fresh data |
| `include_rrqr=True` in pooled | **ENABLED by default** (user-approved 2026-12-17; explicit off stays byte-identical) | `panel_features_ab_report.md`: +0.0096 pooled AUC (t≈1.99, 5/7); `rrqr_pooled_profit_ab_report.md`: net −0.77%/fold (t=−1.48) — AUC lift does not convert into money; `rrqr_topk_combo_ab_report.md`: negative inside top-k | A decision layer where the AUC lift survives net-of-cost evaluation |
| Risk-parity (7 names, inv-vol) | **Not default** | `rrqr_topk_combo_ab_report.md`: best worst-fold of the grid (−0.2917 vs B&H −0.2848) and Sharpe proxy 0.201, but Δ vs best single +0.0029 (t=0.12) and it ignores the model's probabilities entirely — it is diversification, not signal | Evidence it beats equal-weight B&H risk-adjusted on more folds |
| `weight_shrinkage` default = equal weights | **Kept** (already default) | `model_improvement_report.md` Pass 3: config weights ΔAUC −0.033 | Revalidated nested weight optimization |
| Temporal CV in `train_calibrated_rf` | **Kept** (fixed) | `calibration_nested_ab_report.md`: production used shuffled cv=5; TimeSeriesSplit now | — |
| Meta-labeling, threshold optimization, regime scaling, uniqueness weights, stability selection, tilt exposure | **Not wired** | `meta_label_ab_report.md`, `threshold_regime_ab_report.md`, `uniqueness_weights_ab_report.md`, `stability_selection_ab_report.md`, `tilt_exposure_ab_report.md` — all failed their pre-stated bars | Any passing a pre-stated bar on fresh folds |

## The one policy that beat every measured alternative

Equal-weight buy & hold of the same 7 tickers (B&H EW) had the best risk-adjusted
numbers in every comparison span (e.g. 0.0940 mean / −0.2321 worst fold on 39 folds;
0.0390 on the 16-fold pooled span). The model's probability has no detectable
cross-sectional ordering (Spearman 0.0046, t=0.54) and no decision layer tested
turned it into net-of-cost alpha. The correct operational stance remains:
**research / decision-support only, 0% real capital**, until a candidate clears the
promotion gates in `fund_mandate.md`.

## Open items requiring the user

- D1–D11 in `fund_mandate.md` (drawdown tolerance, vol target, Kelly cap, capital
  stage, promotion thresholds, TZ/deadline, costs, benchmark convention, mandate
  concentration, technical details, monetisation path).
- Fundamentals data feed (blocks the 0679/0684 adaptations).

## Recommended values for D1–D11 (leader's evidence-based recommendation)

The user delegated these decisions ("do what you think is optimal"). These are my recommendations with the
evidence behind each; the mandate document keeps them as PROPOSED until approved.

| D | Question | Recommended | Evidence |
|---|---|---|---|
| D1 | Drawdown tolerance | **−15% for the strategy** (warning −10%), not for B&H: B&H EW itself has worst-fold −0.23..−0.28 and the band strategy was −0.075; historical per-ticker MaxDD to −61% (TSLA) means per-ticker limit must be separate and wider | `fund_mandate.md` §2; `topk_risk_ab_report.md`; `model_improvement_report.md` |
| D2 | Vol target | **Keep 10% annualized only as a risk cap for any capital deployment** — H2 showed vol-targeting improves Sharpe (1.22→1.35) and tail (−0.24→−0.19) but costs 58–147 bps/fold of mean; it is a risk tool, not a return enhancer | `regime_overlay_ab_report.md` |
| D3 | Kelly cap | **Keep 0.25× with 10% NAV cap and Kelly=0 while calibration slope outside [0.7, 1.3]** — current slope 0.16 forces Kelly≈0, which is the honest consequence | `calibration_nested_ab_report.md` |
| D4 | Capital stage | **0% real capital; paper trading only**, and only with a promoted strategy | `promotion_decisions.md`; all A/Bs |
| D5 | Promotion thresholds | **Keep the mandate's gate** (WF≥5 folds net>benchmark; Sharpe≥benchmark+0.10 and ≥0.80; AUC≥0.60 in ≥4/7; slope [0.7,1.3] with ≥500 resolved; ≥12 weeks/100 signals paper) — nothing measured in this campaign comes close, so the gate is not the binding constraint, the signal is | `fund_mandate.md` §4 |
| D6 | TZ/deadline | **16:00 ET close with BDay approximation** (as implemented, holidays not modelled); add a NYSE holiday calendar **before** forward collection starts | `pipeline.py`; `live_sentiment_smoke.md` |
| D7 | Costs | **15 bps/side** (0.1% commission + 0.05% slippage) everywhere | canonical reports |
| D8 | Benchmark | **B&H EW of the same 7, daily-rebalanced compounded as primary** (0.0940 on 39 folds), no-rebalance (0.0951) as secondary | `topk_allocation_ab_report.md` |
| D9 | Concentration | Document 100% mega-cap tech as a known mandate risk; no sector cap until the universe grows | `fund_mandate.md` |
| D10 | Technical details | **embargo=5** (equals label horizon), 20d realized vol, vol-percentile regime phases | canonical framework |
| D11 | Monetisation | **Tooling/research B2B + audited forward track record**; no return claims until D5 gate passes | `orientacion_fondos_inversion.md` |
