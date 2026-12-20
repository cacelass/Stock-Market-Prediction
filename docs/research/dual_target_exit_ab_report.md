# Dual-target exit A/B — P(r_5d > 0) for the exit band

> Audit P1-1: class 0 of the canonical target is *'NOT >2% in 5d'* (it includes +1% rises), so exiting at `p2 <= 0.4` fires on *not strongly bullish*, not on *bearish*. This report tests the never-tested fix idea: a second RF on `r_5d > 0` whose P(r>0) drives the exit.

## Method

- Walk-forward identical to `scripts/walk_forward_canonical.py`: rolling train=500, test=63, step=63, **embargo=5** (>= 5-day label horizon), RF100 `class_weight='balanced'` retrained per fold, **15 bps per side**, positions shifted 1 day (close t -> return t+1).
- Fold cap **16 per ticker** (documented runtime cap; rolling only looks backwards so these are the first folds of the full run). Tickers: AAPL, AMZN, GOOGL, META, MSFT, NVDA, TSLA.
- Three RFs per fold on the same X: `p2` on target (r>2%), `p_pos` on (r>0), and a 3-class RF with down = r<0, neutral = 0<=r<=2%, up = r>2% (`p_up` = P(up), `p_down` = P(down)).
- Arms are hysteresis state machines (enter when flat, exit when long, hold otherwise), flat at each fold start. Cost counts position changes between consecutive days inside the fold, the canonical framework convention (an entry on the fold's first day is not charged).

### Arms and pre-registration

| arm | enter | exit | role |
|---|---|---|---|
| base | p2 >= 0.6 | p2 <= 0.4 | canonical signals.py band |
| dual_exit_40/45/50 | p2 >= 0.6 | p_pos <= 0.40/0.45/0.50 | **primary = 0.45, pre-registered** |
| dual_both | p_pos >= 0.55 AND p2 >= 0.55 | p_pos <= 0.45 | both models must agree to enter |
| three_class_down_40/45/50 | p_up >= 0.6 | p_down >= 0.40/0.45/0.50 | **primary = 0.45** |
| three_class_equiv | p_up >= 0.6 | p_up <= 0.4 | same band logic, 3-class p_up |

**Pre-stated bar** (written before running, never moved): the fix idea passes only if the primary arm (`dual_exit_45`) reaches **net delta >= +50 bps/fold AND paired t >= 2 AND >= 4/7 tickers positive**. Threshold sensitivity is descriptive only.

## Data and label base rates

| ticker | rows (prepared) | folds run | P(r>2%) | P(r>0) | P(r<0) | P(0<=r<=2%) |
|---|---|---|---|---|---|---|
| AAPL | 4434 | 16 | 0.346 | 0.571 | 0.428 | 0.226 |
| AMZN | 4433 | 16 | 0.343 | 0.555 | 0.445 | 0.212 |
| GOOGL | 4434 | 16 | 0.319 | 0.567 | 0.433 | 0.249 |
| META | 3079 | 16 | 0.348 | 0.563 | 0.437 | 0.216 |
| MSFT | 4434 | 16 | 0.295 | 0.574 | 0.424 | 0.281 |
| NVDA | 4434 | 16 | 0.414 | 0.567 | 0.430 | 0.157 |
| TSLA | 3556 | 16 | 0.422 | 0.538 | 0.461 | 0.117 |

The ~55% base rate of `r>0` (vs ~35% for `r>2%`) is why class weighting matters and why `p_pos` is a very different signal from `p2`.

## Exact reproduction of the canonical runner

My rolling loop is re-run with the canonical argmax strategy and compared, fold by fold, against `scripts/walk_forward_canonical.run_walk_forward_for_frame` (same data prep, windows and cost) on the same ticker and fold cap. This verifies the fold structure that arm 1 builds on; arm 1 itself uses the 0.6/0.4 band instead of argmax, so its numbers legitimately differ from the canonical argmax strategy.

| check | max abs diff | folds | verdict |
|---|---|---|---|
| test span (start/end index) | 0.000000 | 7 | OK |
| accuracy | 0.000000 | 112 | OK |
| AUC | 0.000000 | 112 | OK |
| strategy net | 0.000000 | 112 | OK |
| cost | 0.000000 | 112 | OK |
| position changes | 0.000000 | 112 | OK |

## Headline (pooled over folds)

| arm | net mean/fold | net std | worst fold | median | Δ vs base | paired t (p) | tickers Δ>0 | trades/fold | cash frac |
|---|---|---|---|---|---|---|---|---|---|
| base | 0.0161 | 0.0557 | -0.1662 | 0.0000 | +0 bps | — | — | 1.18 | 0.891 |
| dual_exit_40 | 0.0229 | 0.0801 | -0.2098 | 0.0000 | +68 bps | 1.5138 (0.1329) | 5/7 | 0.78 | 0.800 |
| dual_exit_45 | 0.0180 | 0.0687 | -0.2098 | 0.0000 | +19 bps | 0.5294 (0.5976) | 4/7 | 0.86 | 0.825 |
| dual_exit_50 | 0.0156 | 0.0579 | -0.1662 | 0.0000 | -5 bps | -0.1540 (0.8779) | 3/7 | 1.04 | 0.851 |
| dual_both | 0.0242 | 0.0836 | -0.2584 | 0.0000 | +82 bps | 1.4479 (0.1505) | 5/7 | 1.16 | 0.774 |
| three_class_down_40 | 0.0115 | 0.0407 | -0.1520 | 0.0000 | -46 bps | -1.0805 (0.2823) | 3/7 | 1.04 | 0.916 |
| three_class_down_45 | 0.0172 | 0.0479 | -0.1662 | 0.0000 | +11 bps | 0.2587 (0.7964) | 4/7 | 0.83 | 0.898 |
| three_class_down_50 | 0.0179 | 0.0518 | -0.1662 | 0.0000 | +18 bps | 0.4139 (0.6797) | 5/7 | 0.73 | 0.874 |
| three_class_equiv | 0.0163 | 0.0437 | -0.1662 | 0.0000 | +2 bps | 0.0436 (0.9653) | 3/7 | 0.91 | 0.918 |

Δ is the mean paired per-fold difference (arm − base) on the same folds, in return units per fold; `tickers Δ>0` counts tickers whose mean paired delta is positive.

> Caveat: folds overlap in time across tickers, so the pooled paired t treats correlated folds as independent and is optimistic. The ticker count and the per-ticker table are the stricter read.

## Model AUC (mean over folds with both classes in test)

| model | score | label | AUC mean | folds |
|---|---|---|---|---|
| p2 | p2 | r>2% | 0.5878 | 112 |
| p_pos | p_pos | r>0 | 0.5781 | 112 |
| p_up | p_up | r>2% | 0.5841 | 112 |
| p_down | p_down | r<0 | 0.5734 | 112 |

## Per-ticker mean net per fold

| ticker | base | dual_exit_40 | dual_exit_45 | dual_exit_50 | dual_both | three_class_down_40 | three_class_down_45 | three_class_down_50 | three_class_equiv |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 0.0264 | 0.0305 | 0.0247 | 0.0249 | 0.0236 | 0.0134 | 0.0221 | 0.0313 | 0.0264 |
| AMZN | 0.0043 | 0.0105 | 0.0105 | 0.0055 | 0.0188 | 0.0075 | 0.0090 | 0.0104 | 0.0043 |
| GOOGL | 0.0006 | 0.0006 | 0.0006 | 0.0004 | -0.0012 | 0.0007 | 0.0012 | 0.0021 | 0.0012 |
| META | 0.0215 | 0.0417 | 0.0377 | 0.0353 | 0.0277 | 0.0061 | 0.0107 | 0.0118 | 0.0004 |
| MSFT | 0.0058 | 0.0191 | 0.0128 | 0.0119 | 0.0191 | 0.0045 | 0.0090 | 0.0085 | 0.0037 |
| NVDA | -0.0001 | -0.0078 | 0.0000 | -0.0041 | 0.0144 | 0.0125 | 0.0212 | 0.0178 | 0.0294 |
| TSLA | 0.0542 | 0.0656 | 0.0397 | 0.0355 | 0.0673 | 0.0360 | 0.0471 | 0.0435 | 0.0485 |

## Per-ticker Δ vs base (mean paired net difference)

| ticker | dual_exit_40 | dual_exit_45 | dual_exit_50 | dual_both | three_class_down_40 | three_class_down_45 | three_class_down_50 | three_class_equiv |
|---|---|---|---|---|---|---|---|---|
| AAPL | +41 bps | -17 bps | -15 bps | -27 bps | -130 bps | -43 bps | +49 bps | +0 bps |
| AMZN | +61 bps | +62 bps | +12 bps | +145 bps | +32 bps | +46 bps | +61 bps | -0 bps |
| GOOGL | +0 bps | +0 bps | -2 bps | -18 bps | +0 bps | +5 bps | +15 bps | +5 bps |
| META | +202 bps | +161 bps | +137 bps | +61 bps | -155 bps | -109 bps | -98 bps | -212 bps |
| MSFT | +133 bps | +71 bps | +61 bps | +133 bps | -12 bps | +32 bps | +28 bps | -21 bps |
| NVDA | -76 bps | +2 bps | -39 bps | +145 bps | +126 bps | +213 bps | +179 bps | +296 bps |
| TSLA | +115 bps | -145 bps | -187 bps | +132 bps | -181 bps | -71 bps | -107 bps | -57 bps |

## Threshold sensitivity (descriptive, not the primary)

| exit rule | threshold | net mean/fold | Δ vs base | paired t | tickers Δ>0 |
|---|---|---|---|---|---|
| dual_exit | 0.40 | 0.0229 | +68 bps | 1.5138 | 5/7 |
| dual_exit | 0.45 (primary) | 0.0180 | +19 bps | 0.5294 | 4/7 |
| dual_exit | 0.50 | 0.0156 | -5 bps | -0.1540 | 3/7 |
| three_class_down | 0.40 | 0.0115 | -46 bps | -1.0805 | 3/7 |
| three_class_down | 0.45 (primary) | 0.0172 | +11 bps | 0.2587 | 4/7 |
| three_class_down | 0.50 | 0.0179 | +18 bps | 0.4139 | 5/7 |

## Verdict

Primary arm `dual_exit_45`: Δ = +19 bps/fold (bar: >= +50 bps → FAIL), paired t = 0.5294 (bar: >= 2 → FAIL), tickers positive = 4/7 (bar: >= 4 → PASS).

**The pre-stated bar is NOT met: the dual-target exit is not validated by this A/B.** The idea is not proven wrong, but nothing here justifies replacing the exit band in production, and no threshold from the sensitivity grid is promoted post hoc.

## Runtime

91.5s for 112 folds x 9 arms x 3 RFs (RF100, -1 jobs), including the canonical reproduction re-run.

## Reproduce

```bash
uv run python docs/research/dual_target_exit_ab.py
```
