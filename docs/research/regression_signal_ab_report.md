# Regression signal A/B — continuous r_5d vs binary P(r_5d > 2%)

> The production signal is a binary classifier traded with a 0.6/0.4 band. A regression on the continuous 5-day forward return has never been A/B'd in this campaign. Question: does predicted magnitude order the future better than P(>2%), and does it improve the exit?

## Method

- Walk-forward identical to `scripts/walk_forward_canonical.py`: rolling train=500, test=63, step=63, **embargo=5** (>= 5-day label horizon), classifier RF100 `class_weight='balanced'`, **15 bps per side**, positions shifted 1 day (close t -> return t+1).
- Fold cap **16 per ticker** (runtime; rolling only looks backwards, so these are the first folds of the full run). Same folds for every arm. Tickers: AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA.
- Regressor: `RandomForestRegressor(n_estimators=100, min_samples_leaf=40, random_state=42)` on `r_5d`. Leaf size 40 is what the production regression (`inversion/models/train_regression.py`) defines; the rest are sklearn defaults.
- Cost counts position changes between consecutive days inside the fold (canonical framework convention; an entry on the fold's first day is not charged).

### Arms and matching

| arm | enter | exit | role |
|---|---|---|---|
| base_cls | p2 >= 0.6 | p2 <= 0.4 | canonical band |
| reg_qmatch | pred_r > train-window quantile at base's long rate | pred_r <= same threshold | **primary, pre-registered** |
| reg_qtest | pred_r > test-window quantile at base's long rate | pred_r <= same threshold | diagnostic: exact equal exposure |
| reg_zero | pred_r > 0 | pred_r <= 0 | fixed zero threshold |
| hybrid | p2 >= 0.6 | pred_r <= 0 | regression exit instead of the 0.4 band |

`reg_qmatch` calibrates its threshold on the regressor's in-sample train predictions; base's long rate comes from base's positions on the fold (an evaluation-time exposure match, not a tradable rule). `reg_qtest` is the same idea using the test predictions, which forces the exposure to match exactly.

**Pre-stated bar** (written before running, never moved): the regression adds value only if the primary arm (`reg_qmatch`) reaches **net delta >= +50 bps/fold AND paired t >= 2 AND >= 4/7 tickers positive**. The IC and R2 are diagnostics, not pass/fail criteria.

## Data and label base rates

| ticker | rows (prepared) | folds run | P(r>2%) | P(r>0) | P(r<0) |
|---|---|---|---|---|---|
| AAPL | 4434 | 16 | 0.346 | 0.571 | 0.428 |
| AMZN | 4433 | 16 | 0.343 | 0.555 | 0.445 |
| GOOGL | 4434 | 16 | 0.319 | 0.567 | 0.433 |
| META | 3079 | 16 | 0.348 | 0.563 | 0.437 |
| MSFT | 4434 | 16 | 0.295 | 0.574 | 0.424 |
| NVDA | 4434 | 16 | 0.414 | 0.567 | 0.430 |
| TSLA | 3556 | 16 | 0.422 | 0.538 | 0.461 |

## Exact reproduction of the canonical runner

The rolling loop is re-run with the canonical argmax strategy and compared fold by fold against `scripts/walk_forward_canonical.run_walk_forward_for_frame` (same prep, windows and cost) on the same tickers and fold cap. This verifies the fold structure that every arm builds on; `base_cls` itself uses the 0.6/0.4 band, so its numbers legitimately differ from the canonical argmax strategy.

| check | max abs diff | folds | verdict |
|---|---|---|---|
| test span (start/end index) | 0.000000 | 7 | OK |
| accuracy | 0.000000 | 112 | OK |
| AUC | 0.000000 | 112 | OK |
| strategy net | 0.000000 | 112 | OK |
| cost | 0.000000 | 112 | OK |
| position changes | 0.000000 | 112 | OK |

## Headline (pooled over folds)

| arm | net mean/fold | net std | worst fold | median | Δ vs base | paired t (p) | tickers Δ>0 | trades/fold | cash frac | long frac |
|---|---|---|---|---|---|---|---|---|---|---|
| base_cls | 0.0161 | 0.0557 | -0.1662 | 0.0000 | +0 bps | — | — | 1.18 | 0.891 | 0.109 |
| reg_qmatch | 0.0077 | 0.0432 | -0.1720 | 0.0000 | -83 bps | -1.8962 (0.0605) | 1/7 | 1.23 | 0.882 | 0.118 |
| reg_qtest | 0.0081 | 0.0583 | -0.3029 | 0.0000 | -79 bps | -1.5539 (0.1231) | 2/7 | 3.12 | 0.892 | 0.108 |
| reg_zero | 0.0273 | 0.1059 | -0.2801 | 0.0119 | +112 bps | 1.2708 (0.2064) | 6/7 | 5.53 | 0.485 | 0.515 |
| hybrid | 0.0166 | 0.0750 | -0.1983 | 0.0000 | +5 bps | 0.1092 (0.9132) | 2/7 | 1.08 | 0.847 | 0.153 |

Δ is the mean paired per-fold difference (arm − base) on the same folds; `tickers Δ>0` counts tickers whose mean paired delta is positive. Folds are non-overlapping within a ticker but contemporaneous across tickers, so the pooled t is optimistic; the ticker count and the per-ticker table are the stricter read.
Match quality (the apples-to-apples part): base trades 1.18/fold at 0.109 long fraction; `reg_qmatch` trades 1.23/fold at 0.118. `reg_qtest` matches exposure exactly but, without hysteresis, trades 2.6x as often, so its cost drag is part of its result.

## Regression diagnostics: does predicted r_5d order the future at all?

- **Spearman IC per fold** (predicted return vs realized r_5d): mean **0.1288**, std 0.2380, t = **5.73** (p = 0.0000), n = 112 folds, 69.6% positive. A t of 2 or less means the ordering is not distinguishable from noise.
- **Pooled OOS R2** (all test predictions): **-0.0893**  |  Pearson 0.0464  |  Spearman 0.0398  (n = 7056). Negative R2 = the regression is worse than predicting the mean in squared error; a positive Spearman would still mean the *ranking* carries signal.
- **Per-fold R2**: mean -0.2070, median -0.1418, 24.1% of 112 folds positive. The gap between the mean per-fold IC and the pooled Spearman is expected: each fold has its own prediction scale, so pooling mixes regimes while the per-fold IC only asks whether the ordering is right inside each block.

| model | score | label | AUC mean | folds |
|---|---|---|---|---|
| p2 (base) | p2 (base) | r>2% | 0.5878 | 112 |
| pred_r | pred_r | r>2% | 0.5733 | 112 |
| pred_r | pred_r | r>0 | 0.5652 | 112 |

`pred_r` as the score for the r>2% label is the comparable number: same label and folds as base's p2 AUC.

## Per-ticker

| ticker | folds | IC mean | AUC p2 | AUC pred_r | R2 pooled | Pearson pooled | Spearman pooled | net base | net qmatch | net qtest | net zero | net hybrid | Δ qmatch−base |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | 0.1053 | 0.5466 | 0.5474 | -0.1322 | 0.0518 | 0.0631 | 0.0264 | 0.0118 | 0.0270 | 0.0462 | 0.0228 | -146 bps |
| AMZN | 16 | 0.0831 | 0.5667 | 0.5406 | -0.0906 | -0.0207 | -0.0160 | 0.0043 | -0.0041 | -0.0006 | 0.0165 | 0.0142 | -84 bps |
| GOOGL | 16 | 0.1034 | 0.5814 | 0.5558 | -0.1339 | 0.0466 | 0.0246 | 0.0006 | 0.0000 | 0.0015 | 0.0284 | 0.0004 | -6 bps |
| META | 16 | 0.1968 | 0.6508 | 0.6409 | -0.0564 | 0.0615 | 0.0273 | 0.0215 | 0.0063 | 0.0143 | 0.0341 | 0.0348 | -153 bps |
| MSFT | 16 | 0.2203 | 0.5909 | 0.5994 | -0.0626 | 0.0499 | 0.0312 | 0.0058 | 0.0004 | -0.0010 | 0.0186 | 0.0029 | -54 bps |
| NVDA | 16 | 0.1172 | 0.5653 | 0.5584 | -0.1022 | 0.0114 | 0.0499 | -0.0001 | 0.0089 | -0.0163 | 0.0216 | -0.0041 | +90 bps |
| TSLA | 16 | 0.0754 | 0.6132 | 0.5708 | -0.0653 | 0.0939 | 0.0808 | 0.0542 | 0.0310 | 0.0322 | 0.0259 | 0.0452 | -232 bps |

## Verdict

Prior (before running): magnitude is harder than direction, so a small positive IC is plausible but a net lift over the classifier is unlikely. The IC is reported as the diagnostic for whether a magnitude signal exists at all in this project.

Primary `reg_qmatch`: Δ = -83 bps/fold (bar >= +50 → FAIL), paired t = -1.90 (bar >= 2 → FAIL), tickers positive = 1/7 (bar >= 4 → FAIL).
Secondary: `reg_zero` Δ = +112 bps (t = 1.27); `hybrid` Δ = +5 bps (t = 0.11).

**The pre-stated bar is NOT met: the regression does not add value over the binary classifier in this A/B.** That does not prove the idea wrong, but nothing here justifies a production change.
The IC is the interesting part: mean 0.1288 with t = 5.73 says the regression *does* order the 5-day returns out-of-sample even if trading it at these costs does not pay.

## Runtime

67.9s for 112 folds x 5 arms x 2 RFs (classifier + regressor) (RF100, -1 jobs), including the canonical reproduction re-run.

## Reproduce

```bash
uv run python docs/research/regression_signal_ab.py
```
