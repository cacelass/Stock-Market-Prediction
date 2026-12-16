# Promotion decisions (Dec 2026)

Decisions taken after the full experiment campaign (4 parallel streams + paper/idea
search + every ranked idea tested). Each decision cites the report that evidences it.

## Summary

**Nothing is promoted to default.** All candidates remain opt-in. The system stays
**NOT PROMOTED** against buy & hold, per `fund_mandate.md`.

| Candidate | Decision | Evidence | What would change it |
|---|---|---|---|
| `TopKAllocator` top2_weekly | **Not promoted** (stays opt-in) | `topk_allocation_ab_report.md`: 0.0860 vs 0.0093 baseline net/fold (t=2.88) but random-rotation control p=0.070, worst-fold −0.466 vs B&H −0.232; `topk_risk_ab_report.md`: no overlay fixes the tail without losing the mean; `rrqr_topk_combo_ab_report.md`: in the 16-fold span top2 = 0.0259 vs B&H 0.0390 | Ranking distinguishable from random rotation (p<0.05) and worst-fold within B&H's, on fresh data |
| `include_rrqr=True` in pooled | **Not default** (stays opt-in) | `panel_features_ab_report.md`: +0.0096 pooled AUC (t≈1.99, 5/7); `rrqr_pooled_profit_ab_report.md`: net −0.77%/fold (t=−1.48) — AUC lift does not convert into money; `rrqr_topk_combo_ab_report.md`: negative inside top-k | A decision layer where the AUC lift survives net-of-cost evaluation |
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
