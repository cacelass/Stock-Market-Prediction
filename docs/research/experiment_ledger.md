# Experimental ledger (Dec 2026 campaign) - one table, every family, its verdict

Consolidated record of every experiment family run in this campaign. Each row cites the
report that evidences it (all in `docs/research/`). Bar conventions: paired walk-forward
folds with embargo = horizon, 15 bps/side, RF100 balanced unless stated; "no-lift" = I18-style
gate failed (mean dAUC > 0, worst-fold >= -0.02, >= 4/7 tickers); "fail" = its own pre-stated
bar failed; "inconclusive" = direction not distinguishable from zero given MDE.

## Prediction / features (5-day target)

| Family | Report | Verdict |
|---|---|---|
| Mean-reversion + EXPMA slope features | `candidate_features_ab_report.md` | No-lift |
| Temporal-clustering proxies | `candidate_features_ab_report.md` | No-lift |
| Range-volatility estimators | `range_candle_ab_report.md` | No-lift |
| Candle/gap features | `range_candle_ab_report.md` | No-lift |
| Trend ratios (price/ma-1...) | `ratios_ab_report.md` | No-lift |
| Relative strength (cross-sectional) | `relative_strength_ab_report.md` | No-lift |
| Macro features (real yfinance history) | `macro_ab_report.md` | No-lift |
| News sentiment history (35k articles, RSS) | `news_history_ab_report.md` | No-lift (not a data-absence artifact) |
| EDGAR fundamentals at 5d | `edgar_fundamentals_ab_report.md` | No-lift (not evidence against value at long horizons) |
| Stability-path selection | `stability_selection_ab_report.md` | No-lift |
| RRQR panel factors | `panel_features_ab_report.md`; `rrqr_pooled_profit_ab_report.md` | AUC-only (+0.0096, t=1.99); net -0.77%/fold (t=-1.48) |
| Pooled model as per-ticker signal | `pooled_signal_ab_report.md` | No (-61.3 bps/fold, t=-1.17) |

## Model / training / calibration

| Family | Report | Verdict |
|---|---|---|
| Nested Optuna tuning vs fixed config | `hyperparam_tuning_ab_report.md` | Worse (-0.0324 AUC, t=-2.77) |
| Ensemble config weights vs equal | `model_improvement_report.md` Pass 3 | Worse (dAUC -0.033); equal now default (W4) |
| Nested isotonic/Platt/regime calibration | `calibration_nested_ab_report.md` | Brier better, slope still << 0.7, net worse |
| Label-uniqueness weights | `uniqueness_weights_ab_report.md` | No-lift (ESS unchanged) |
| Meta-labeling filter/sizer | `meta_label_ab_report.md` | Fail (-0.0253/fold, t=-1.02) |
| Model-family bake-off (ET/HGB/LGBM/logit/seed-avg) | `model_family_bakeoff_ab_report.md` | RF unbeaten on AUC and net |
| Regime-conditional models | `regime_models_ab_report.md` | No; one-hot significantly worse (t=-2.08) |

## Decision layer / portfolio (5-day)

| Family | Report | Verdict |
|---|---|---|
| Train-optimized threshold | `threshold_regime_ab_report.md` | Nominal pass, fragile (2x turnover, 1/7 t>=2) |
| Regime-scaled exposure (band) | `threshold_regime_ab_report.md` | Fail |
| Holding/hysteresis/smoothing | `holding_smoothing_ab_report.md` | Fail; drag is abstention + weak gross, not cost |
| Always-invested probability tilt | `tilt_exposure_ab_report.md` | Fail; cross-sectional Spearman 0.0046 (t=0.54) |
| Cross-sectional top-k (7 names) | `topk_allocation_ab_report.md` | Nominal (90.6% gap closed) but p=0.070, worst-fold worse |
| Top-k risk overlays | `topk_risk_ab_report.md` | Overlays de-risk proportionally; no fix |
| Dual-target exit P(r>0) | `dual_target_exit_ab_report.md` | Not validated (+19 bps, t=0.53); P(r>0) AUC <= P(>2%) |
| RRQR x top-k x risk-parity combo | `rrqr_topk_combo_ab_report.md` | None clears; RRQR converts to nothing at allocation |
| GMV / risk-parity on 48 names | `gmv_universe_ab_report.md` | No (Sharpe deltas negative; vol cut, return given up) |

## Target / label engineering

| Family | Report | Verdict |
|---|---|---|
| Threshold/horizon/cost-aware labels | `target_engineering_ab_report.md`; `h10d_validation_report.md` | h_10d best at 16 folds but t=1.54 on full folds - not confirmed |
| Triple-barrier labels + barrier exits | `triple_barrier_ab_report.md` | No; barrier exits significantly worse (t=-4.17) |
| Risk-adjusted labels (r/sigma) | `risk_adjusted_target_ab_report.md` | Negative (matched-rate control t=-0.14) |

## Cross-section with power (52 names)

| Family | Report | Verdict |
|---|---|---|
| Top-k ranking + random control | `broad_universe_topk_ab_report.md` | No skill (p=0.418/0.160); >2% arm ranks volatility |
| Sector-neutral / vol-residual ranking | `sector_neutral_rank_ab_report.md` | Sub-threshold (best p=0.041, IC t<2); vol-residual IC -> 0 |

## Event / earnings (the only real signal found, then attenuated)

| Family | Report | Verdict |
|---|---|---|
| EPS surprise event study (7 tickers, 147 events) | `earnings_surprise_ab_report.md` | Lift (AUC 0.630, perm p=0.020) - fragile |
| Surprise strategy simulation | `earnings_surprise_strategy_ab_report.md` | Edge lives in announcement reaction (not executable); random-entry p>=0.30 |
| PEAD post-reaction drift | `pead_drift_ab_report.md` | Suggestive not detectable (below MDE) |
| Earnings-event sentiment | `earnings_event_sentiment_ab_report.md` | No detectable lift (perm p=0.353) |
| Surprise on 52-name universe (1207 events) | `earnings_surprise_universe_ab_report.md` | **Attenuated**: AUC 0.630 -> 0.533; reaction predictable (0.564) but no executable drift; LS negative after costs |

## Long horizon / value

| Family | Report | Verdict |
|---|---|---|
| EDGAR fundamentals, 6m/12m | `long_horizon_fundamentals_ab_report.md` | Inconclusive: dAUC +0.017/+0.021, block-bootstrap p=0.37/0.64 |
| Excess targets (7 tickers) | `long_horizon_fundamentals_ab_report.md` | Inconclusive: -0.0010/-0.0135 |
| Expanded universe 48 tickers | `universe_expansion_ab_report.md` | Inconclusive below bar: +0.0042 (p=0.232) / +0.0028 (p=0.344) |
| Excess targets (48 tickers) | `universe_excess_ab_report.md` | No support: -0.0005 (p=0.502) / -0.0107 (p=0.900) |

## Market-level / other

| Family | Report | Verdict |
|---|---|---|
| Regime de-risking overlay on B&H | `regime_overlay_ab_report.md` | Fail (Sharpe up, mean down beyond tolerance) |
| Market-news-sentiment timing | `market_sentiment_timing_ab_report.md` | Fail (mood vs future return p=0.24) |
| Regression signal (continuous return) | `regression_signal_ab_report.md` | No net lift; IC +0.129 (t=5.73) but R2 negative |
| Withdrawal/lock-in threshold (MC + HMM + news + parameter noise) | `withdrawal_policy_mc_report.md` | With positive drift, locking gains always cuts expected terminal wealth; only wins at gamma >= 7-10 marginally; partial/periodic beats total lock; P(secured gain) ~99% for hold already |
| Rust feasibility | `rust_feasibility.md` | No: statistically bound, not compute-bound (RF C-code is 62% of folds; numpy rewrite gives 50-77x on the only Python hot spot) |

## Bottom line

Across ~40 families and dozens of arms, no variant clears a pre-stated bar with robust
significance for the >2%-in-5-days prediction task, and none beats equal-weight buy &
hold net of costs on a risk-adjusted basis. The single statistically real signal (EPS
surprise) attenuates with power and lives in the announcement reaction, which daily bars
cannot capture. Remaining progress requires new data (intraday/other history), forward
evidence (the signed paper ledger over >= 12 weeks), or user decisions - not further
transforms of the same data.
