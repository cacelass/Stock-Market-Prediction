# Universe-expansion long-horizon fundamentals A/B (126d / 252d) — power gain on ~50 S&P 100 names

> **Experiment only.** Widens the point-in-time universe of the long-horizon value test from 7 to ~50 tickers to cut the minimum detectable effect. Nothing here is wired into production training.

> **SURVIVORSHIP BIAS — read before any number.** The universe is the **current** S&P 100 membership (Dec 2026). Firms that were in the index in 2010 and later failed, were acquired or were dropped are absent, so hit rates and mean returns are biased **upward** and the panel is not the investable universe of 2010. The paired A/B delta is more robust to this than the levels (both arms see the same survivors), but a value effect measured on survivors is still not a clean estimate. Treat positive results as an upper bound, never as a strategy return.

## Headline verdict (pre-stated bar: dAUC >= +0.005 AND one-sided p < 0.10)

- **126** (126d): row-block dAUC +0.0042 (p=0.232, 90% CI [-0.0056, +0.0167], MDE 0.0115); dNet/fold +0.0002 (p=0.438); dAlpha +0.0018 (p=0.062). **DOES NOT clear the pre-stated bar**.
- **252** (252d): row-block dAUC +0.0028 (p=0.344, 90% CI [-0.0098, +0.0152], MDE 0.0127); dNet/fold +0.0018 (p=0.276); dAlpha +0.0007 (p=0.112). **DOES NOT clear the pre-stated bar**.

Two arms are tested; a single p<0.10 among them is weak evidence, and the bar was pre-stated, not chosen after seeing the numbers. A null here is absence of evidence while the MDE is above +0.005.

## Power: MDE before vs after

`MDE` = 1.645 × bootstrap SE of the pooled mean paired dAUC: the smallest positive effect detectable at 95% one-sided. `before` is the prior 7-ticker report for the 126/252 arms (parsed from its markdown when present, otherwise the values of the committed report); `after` is this run.

| arm | before: tickers | before: OOS rows | before MDE | after: tickers | after: OOS rows | after MDE | MDE ratio | sqrt(n) ratio |
|---|---|---|---|---|---|---|---|---|
| 126 | 7 | 23373 | 0.0138 | 48 | 147987 | 0.0115 | 0.8346 | 0.3819 |
| 252 | 7 | 21609 | 0.0204 | 48 | 135891 | 0.0127 | 0.6238 | 0.3819 |

The `sqrt(n)` ratio is the crude prediction (power ~ sqrt of independent windows); the MDE ratio is what actually happened. They are not expected to match exactly: the universe here is cross-sectional (many tickers share market-wide shocks), rows per ticker differ, and the feature set is reduced, so tickers are not fully independent draws.

## Universe and data coverage

S&P 100 constituents from Wikipedia (`https://en.wikipedia.org/wiki/S%26P_100`), capped at 50 by evenly spaced selection over the alphabetical list (deterministic, covers all sectors, independent of any result). Tickers sharing a CIK are de-duplicated before the analysis (preferring the ticker with cached EDGAR data). Prices: yfinance adjusted daily closes 2010-01-01..2026; fundamentals: SEC EDGAR companyfacts, point-in-time (effective = filed + 1 day).

Universe list used (50 tickers): AAPL, ABT, ADBE, AMD, AMT, ANET, AXP, BAC, BLK, BNY, C, CMCSA, COP, CSCO, CVX, DELL, DIS, EMR, GD, GEV, GM, GOOGL, HD, INTC, ISRG, JPM, LIN, LMT, LRCX, MCD, MDT, MMM, MRK, MSFT, NEE, NOW, ORCL, PFE, PLTR, QCOM, SBUX, SNDK, T, TMUS, TXN, UNH, UPS, V, WFC, XOM.

| ticker | security | price rows | first price | last price | EDGAR facts kept | rows with any fundamental | covered share |
|---|---|---|---|---|---|---|---|
| AAPL | Apple Inc. | 4268 | 2010-01-04 | 2026-12-21 | 2258 | 4268 | 1.000 |
| ABT | Abbott Laboratories | 4268 | 2010-01-04 | 2026-12-21 | 1944 | 4268 | 1.000 |
| ADBE | Adobe Inc. | 4268 | 2010-01-04 | 2026-12-21 | 2153 | 4268 | 1.000 |
| AMD | Advanced Micro Devices | 4268 | 2010-01-04 | 2026-12-21 | 1899 | 4120 | 0.965 |
| AMT | American Tower | 4268 | 2010-01-04 | 2026-12-21 | 2731 | 4268 | 1.000 |
| ANET | Arista Networks | 3155 | 2014-06-06 | 2026-12-21 | 1540 | 3110 | 0.986 |
| AXP | American Express | 4268 | 2010-01-04 | 2026-12-21 | 1937 | 4268 | 1.000 |
| BAC | Bank of America | 4268 | 2010-01-04 | 2026-12-21 | 2084 | 4268 | 1.000 |
| BLK | BlackRock | 4268 | 2010-01-04 | 2026-12-21 | 309 | 531 | 0.124 |
| BNY | BNY Mellon | 4268 | 2010-01-04 | 2026-12-21 | 2267 | 4268 | 1.000 |
| C | Citigroup | 4268 | 2010-01-04 | 2026-12-21 | 2652 | 4268 | 1.000 |
| CMCSA | Comcast | 4268 | 2010-01-04 | 2026-12-21 | 2187 | 4268 | 1.000 |
| COP | ConocoPhillips | 4268 | 2010-01-04 | 2026-12-21 | 2398 | 4268 | 1.000 |
| CSCO | Cisco | 4268 | 2010-01-04 | 2026-12-21 | 2259 | 4268 | 1.000 |
| CVX | Chevron Corporation | 4268 | 2010-01-04 | 2026-12-21 | 2307 | 4268 | 1.000 |
| DELL | Dell Technologies | 2601 | 2016-08-17 | 2026-12-21 | 1374 | 2601 | 1.000 |
| DIS | Walt Disney Company (The) | 4268 | 2010-01-04 | 2026-12-21 | 1017 | 1916 | 0.449 |
| EMR | Emerson Electric | 4268 | 2010-01-04 | 2026-12-21 | 2458 | 4268 | 1.000 |
| GD | General Dynamics | 4268 | 2010-01-04 | 2026-12-21 | 1611 | 4268 | 1.000 |
| GEV | GE Vernova | 687 | 2024-03-27 | 2026-12-21 | 373 | 663 | 0.965 |
| GM | General Motors | 4046 | 2010-11-18 | 2026-12-21 | 2563 | 3866 | 0.956 |
| GOOGL | Alphabet Inc. (Class A) | 4268 | 2010-01-04 | 2026-12-21 | 984 | 2801 | 0.656 |
| HD | Home Depot | 4268 | 2010-01-04 | 2026-12-21 | 2112 | 4268 | 1.000 |
| INTC | Intel | 4268 | 2010-01-04 | 2026-12-21 | 1850 | 4268 | 1.000 |
| ISRG | Intuitive Surgical | 4268 | 2010-01-04 | 2026-12-21 | 2378 | 4268 | 1.000 |
| JPM | JPMorgan Chase | 4268 | 2010-01-04 | 2026-12-21 | 1847 | 4268 | 1.000 |
| LIN | Linde plc | 4268 | 2010-01-04 | 2026-12-21 | 1125 | 2297 | 0.538 |
| LMT | Lockheed Martin | 4268 | 2010-01-04 | 2026-12-21 | 2172 | 4268 | 1.000 |
| LRCX | Lam Research | 4268 | 2010-01-04 | 2026-12-21 | 1766 | 4056 | 0.950 |
| MCD | McDonald's | 4268 | 2010-01-04 | 2026-12-21 | 2028 | 4268 | 1.000 |
| MDT | Medtronic | 4268 | 2010-01-04 | 2026-12-21 | 1746 | 2971 | 0.696 |
| MMM | 3M | 4268 | 2010-01-04 | 2026-12-21 | 3140 | 4268 | 1.000 |
| MRK | Merck & Co. | 4268 | 2010-01-04 | 2026-12-21 | 1882 | 4268 | 1.000 |
| MSFT | Microsoft | 4268 | 2010-01-04 | 2026-12-21 | 2244 | 4268 | 1.000 |
| NEE | NextEra Energy | 4268 | 2010-01-04 | 2026-12-21 | 2037 | 4268 | 1.000 |
| NOW | ServiceNow | 3640 | 2012-06-29 | 2026-12-21 | 1479 | 3610 | 0.992 |
| ORCL | Oracle Corporation | 4268 | 2010-01-04 | 2026-12-21 | 1906 | 4268 | 1.000 |
| PFE | Pfizer | 4268 | 2010-01-04 | 2026-12-21 | 2073 | 4268 | 1.000 |
| PLTR | Palantir Technologies | 1564 | 2020-09-30 | 2026-12-21 | 771 | 1531 | 0.979 |
| QCOM | Qualcomm | 4268 | 2010-01-04 | 2026-12-21 | 2476 | 4268 | 1.000 |
| SBUX | Starbucks | 4268 | 2010-01-04 | 2026-12-21 | 2539 | 4268 | 1.000 |
| SNDK | Sandisk | 466 | 2025-02-13 | 2026-12-21 | 249 | 450 | 0.966 |
| T | AT&T | 4268 | 2010-01-04 | 2026-12-21 | 2249 | 4268 | 1.000 |
| TMUS | T-Mobile US | 4268 | 2010-01-04 | 2026-12-21 | 2178 | 4117 | 0.965 |
| TXN | Texas Instruments | 4268 | 2010-01-04 | 2026-12-21 | 1825 | 4268 | 1.000 |
| UNH | UnitedHealth Group | 4268 | 2010-01-04 | 2026-12-21 | 2285 | 4268 | 1.000 |
| UPS | United Parcel Service | 4268 | 2010-01-04 | 2026-12-21 | 1834 | 4268 | 1.000 |
| V | Visa Inc. | 4268 | 2010-01-04 | 2026-12-21 | 1237 | 4268 | 1.000 |
| WFC | Wells Fargo | 4268 | 2010-01-04 | 2026-12-21 | 1883 | 4268 | 1.000 |
| XOM | ExxonMobil | 4268 | 2010-01-04 | 2026-12-21 | 78 | 98 | 0.023 |

Coverage is the share of price rows with at least one point-in-time fundamental available. XBRL starts ~2009-2011, so the early 2010 rows of some tickers carry no fundamental (sentinel-filled, `fund_available`=0): that is a data-source boundary, not a gap filled.

**Declared failures / skips:**

- GEV/126: skipped (too_short, 310 usable rows)
- GEV/252: skipped (too_short, 184 usable rows)
- SNDK/126: skipped (too_short, 89 usable rows)
- SNDK/252: skipped (too_short, 0 usable rows)

## Protocol

- **Frames:** daily closes (yfinance, adjusted) -> 11 reduced technical features -> PIT EDGAR fundamental columns via `merge_asof(direction='backward')` on `filed + 1 day` (exact logic replicated from `edgar_fundamentals_ab.py`).
- **Reduced technical set (11 cols):** ret_1, ret_5, ret_21, ret_63, ret_126, vol_21, vol_63, rsi_14, ma50_ratio, ma200_ratio, drawdown_252. All are computable from closes alone and past-only; the 36-column contract set only exists for the original 7 tickers (interim files), which is why it is not used here.
- **Arms:** `tech` = the 11 reduced technical features; `tech+fund` = the same + `fund_earnings_yield`, `fund_book_to_price`, `fund_debt_ratio`, `fund_net_margin`, `fund_revenue_growth_yoy`, `fund_available`.
- **Targets:** 126d and 252d forward close-to-close return > 0. **Folds:** train=500 / test=63 / step=63 rows, embargo = horizon (126 / 252 rows), all folds that fit, RF(100, balanced, seed=42) refit per fold.
- **Money:** each test-row signal is held for the full horizon, earning that row's h-day return; 15 bps round-trip on 0→1 entries. `net` is the per-signal mean (not compounded: h-day labels overlap). `alpha` is the exposure-adjusted timing component `(position - fold exposure) * h-day return - cost`.
- **Significance:** circular block bootstrap over concatenated OOS rows (block = horizon, primary) and over folds (block = horizon/step; conservative block = max(horizon, train)/step). Naive paired t is a reference only.

> **NOT identical to the original 7-ticker arm protocol.** The target, fold geometry, estimator, costs and bootstrap are the same, but the feature arm here is 11 price-only technicals instead of the 36-column contract set, and the universe is different. The MDE comparison measures the power of the design, not a like-for-like replication.

## Results per arm

### 126 (126d, 48 tickers, 2349 paired folds)

| unit | metric | pooled mean | naive t p | p one-sided | p two-sided | 90% CI | MDE |
|---|---|---|---|---|---|---|---|
| row (block=h) | auc | +0.0042 | — | 0.232 | 0.464 | [-0.0056, +0.0167] | 0.0115 |
| row (block=h) | strategy_return_net | +0.0002 | — | 0.438 | 0.876 | [-0.0053, +0.0056] | 0.0055 |
| row (block=h) | timing_alpha | +0.0018 | — | 0.062 | 0.124 | [-0.0002, +0.0043] | 0.0022 |
| fold (block=h/step) | auc | +0.0573 | <0.001 | <0.001 | <0.001 | [+0.0452, +0.0690] | 0.0119 |
| fold (block=h/step) | strategy_return_net | +0.0002 | 0.589 | 0.447 | 0.894 | [-0.0056, +0.0059] | 0.0058 |
| fold (block=h/step) | timing_alpha | +0.0018 | 0.002 | 0.003 | 0.005 | [+0.0007, +0.0029] | 0.0011 |
| fold (block=max(h,train)/step) | auc | +0.0573 | <0.001 | <0.001 | <0.001 | [+0.0475, +0.0672] | 0.0100 |
| fold (block=max(h,train)/step) | strategy_return_net | +0.0002 | 0.589 | 0.471 | 0.942 | [-0.0029, +0.0032] | 0.0031 |
| fold (block=max(h,train)/step) | timing_alpha | +0.0018 | 0.002 | <0.001 | <0.001 | [+0.0012, +0.0025] | 0.0007 |

Per-ticker pooled-OOS dAUC: mean +0.0042 (positive in 26/48). Per-fold dAUC: mean±std +0.0524±0.2593 (finite-AUC folds 1271/2349); per-fold dNet mean±std +0.0009±0.0797. Base rate 0.682; buy-and-hold h-day mean over the same test rows +0.0916.

The two units disagree and both are shown: per-fold AUC is measured inside a 63-row span of a separately fitted model, while the row-pooled AUC concatenates folds whose probability scales differ, which can dilute the paired delta. The fold test asks whether the fundamental block improves within-fold ranking; the row test asks whether it improves the pooled ranking. The pre-stated bar is assessed on the row-pooled metric (the prior report's primary), so a positive fold-level result alone does not clear it.

Verdict: **inconclusive (absence of evidence)** — dAUC +0.0042 with 90% CI [-0.0056, +0.0167], p=0.232: the CI still covers effects above the +0.005 bar. With MDE 0.0115 the design cannot resolve smaller effects.

### 252 (252d, 48 tickers, 2157 paired folds)

| unit | metric | pooled mean | naive t p | p one-sided | p two-sided | 90% CI | MDE |
|---|---|---|---|---|---|---|---|
| row (block=h) | auc | +0.0028 | — | 0.344 | 0.688 | [-0.0098, +0.0152] | 0.0127 |
| row (block=h) | strategy_return_net | +0.0018 | — | 0.276 | 0.552 | [-0.0030, +0.0071] | 0.0050 |
| row (block=h) | timing_alpha | +0.0007 | — | 0.112 | 0.224 | [-0.0003, +0.0016] | 0.0009 |
| fold (block=h/step) | auc | +0.0509 | <0.001 | <0.001 | <0.001 | [+0.0374, +0.0647] | 0.0136 |
| fold (block=h/step) | strategy_return_net | +0.0018 | 0.434 | 0.270 | 0.540 | [-0.0030, +0.0068] | 0.0049 |
| fold (block=h/step) | timing_alpha | +0.0007 | 0.090 | 0.020 | 0.040 | [+0.0001, +0.0013] | 0.0006 |
| fold (block=max(h,train)/step) | auc | +0.0509 | <0.001 | <0.001 | <0.001 | [+0.0397, +0.0625] | 0.0115 |
| fold (block=max(h,train)/step) | strategy_return_net | +0.0018 | 0.434 | 0.277 | 0.553 | [-0.0032, +0.0069] | 0.0050 |
| fold (block=max(h,train)/step) | timing_alpha | +0.0007 | 0.090 | 0.025 | 0.051 | [+0.0001, +0.0012] | 0.0006 |

Per-ticker pooled-OOS dAUC: mean +0.0028 (positive in 21/48). Per-fold dAUC: mean±std +0.0482±0.2457 (finite-AUC folds 787/2157); per-fold dNet mean±std +0.0016±0.0944. Base rate 0.744; buy-and-hold h-day mean over the same test rows +0.1842.

The two units disagree and both are shown: per-fold AUC is measured inside a 63-row span of a separately fitted model, while the row-pooled AUC concatenates folds whose probability scales differ, which can dilute the paired delta. The fold test asks whether the fundamental block improves within-fold ranking; the row test asks whether it improves the pooled ranking. The pre-stated bar is assessed on the row-pooled metric (the prior report's primary), so a positive fold-level result alone does not clear it.

Verdict: **inconclusive (absence of evidence)** — dAUC +0.0028 with 90% CI [-0.0098, +0.0152], p=0.344: the CI still covers effects above the +0.005 bar. With MDE 0.0127 the design cannot resolve smaller effects.

## Same-protocol diagnostic on tickers shared with the original 7 (reduced features)

Restricting this run's pairs to the tickers that overlap with the prior experiment's 7 shows whether the reduced feature set alone changes the picture on familiar names. It is still NOT the prior protocol (11 price features instead of 36 contract features), and only the overlapping tickers are present in this universe.

| arm | tickers | OOS rows | dAUC | p one-sided | 90% CI | MDE |
|---|---|---|---|---|---|---|
| 126 | 3 | 9639 | +0.1091 | <0.001 | [+0.0522, +0.1660] | 0.0570 |
| 252 | 3 | 8883 | +0.0353 | 0.156 | [-0.0196, +0.0944] | 0.0593 |

## Coverage sensitivity (data-availability subset)

Some tickers have a short EDGAR history (recent IPO/spin-off, or the current registrant is a holding company created recently), so in their early folds the fundamental arm is identical to the technical arm and dilutes dAUC toward zero. This subset keeps tickers where at least 50% of price rows carry a fundamental. The split is by data availability, never by result.

| arm | tickers (>=50% coverage) | dAUC | p one-sided | 90% CI | MDE | dAUC all tickers |
|---|---|---|---|---|---|---|
| 126 | 45 | +0.0043 | 0.238 | [-0.0067, +0.0169] | 0.0118 | +0.0042 |
| 252 | 45 | +0.0024 | 0.362 | [-0.0108, +0.0154] | 0.0133 | +0.0028 |

## Limitations (honest)

- **Survivorship bias**: current index membership, so delisted/failed firms are absent and levels are biased upward. The A/B delta is paired within the same survivors, but this is not a clean value-premium estimate.
- The universe is US large caps 2010-2026, a mostly bull sample with a handful of drawdowns; base rates for 6-12 month direction are high (~0.75-0.85), so a direction target is dominated by the drift.
- The reduced technical set is 11 price features, not the 36-column contract: the expanded test has more cross-section but less per-row information than the prior one.
- Long-horizon labels overlap by construction; the block bootstrap mitigates but cannot remove the dependence, and train windows overlap more than labels do.
- Tickers are not independent: market-wide shocks create a strong common factor, so the effective sample is far below rows x tickers; the MDE already reflects that through the bootstrap, but the sqrt(n) prediction is optimistic.
- EDGAR per-share values are split-adjusted with yfinance split events; the price series is adjusted for splits and dividends, so a slow dividend residual remains in price-denominated ratios.
- A 500-row train window contains ~2 annual filings, so the fundamental block is nearly constant inside a fold; trees cannot extrapolate ratios outside the train range.
- The target is direction (> 0), a coarse summary of a 6-12 month return; a regression/ranking target is a different experiment.
- Two arms are tested at a pre-stated p<0.10 bar; that is a screening bar, not confirmation. Any hit needs replication on another universe/seed.

## Execution notes

- Total wall clock: 324.1s (fetch 0.0s, analysis 324.1s); workers=6; seed=42; n_estimators=100; bootstrap draws=2000 (row bootstrap 500).
- Data fetch policy: SEC <= 10 req/s with declared UA `Stock-Market-Prediction research opencode-iceman@cancelas.dev`; yfinance batch calls (prices, splits), no per-ticker hammering.
- Low fundamental coverage (<50% of price rows): XOM 2%, BLK 12%, DIS 45%. Cause is a short companyfacts history for the CURRENT registrant (recent IPO/spin-off, or a holding-company reorganization such as XOM -> ExxonMobil Holdings, CIK 2115436); predecessor CIKs are deliberately not mixed in (same rule as GOOGL in the prior report).

## How to reproduce

```bash
uv run python docs/research/universe_expansion_ab.py --fetch   # prices + EDGAR (checkpointed), then the A/B
uv run python docs/research/universe_expansion_ab.py           # cached data, run the A/B
```

## Appendix: per-ticker summary

| arm | ticker | usable rows | folds | base rate | dAUC mean | dNet mean | test rows with fundamentals | covered share |
|---|---|---|---|---|---|---|---|---|
| 126 | AAPL | 3891 | 51 | 0.768 | +0.0670 | +0.0147 | 3213/3213 | 1.000 |
| 126 | ABT | 3891 | 51 | 0.752 | +0.0358 | +0.0124 | 3213/3213 | 1.000 |
| 126 | ADBE | 3891 | 51 | 0.687 | +0.1295 | -0.0002 | 3213/3213 | 1.000 |
| 126 | AMD | 3891 | 51 | 0.617 | +0.1731 | -0.0001 | 3213/3213 | 1.000 |
| 126 | AMT | 3891 | 51 | 0.669 | +0.0549 | +0.0028 | 3213/3213 | 1.000 |
| 126 | ANET | 2778 | 34 | 0.750 | +0.0991 | +0.0038 | 2142/2142 | 1.000 |
| 126 | AXP | 3891 | 51 | 0.699 | +0.0311 | -0.0057 | 3213/3213 | 1.000 |
| 126 | BAC | 3891 | 51 | 0.653 | +0.0014 | -0.0108 | 3213/3213 | 1.000 |
| 126 | BLK | 3890 | 51 | 0.711 | +0.0025 | +0.0016 | 354/3213 | 0.110 |
| 126 | BNY | 3888 | 51 | 0.717 | +0.1372 | +0.0128 | 3213/3213 | 1.000 |
| 126 | C | 3891 | 51 | 0.613 | -0.0321 | -0.0036 | 3213/3213 | 1.000 |
| 126 | CMCSA | 3891 | 51 | 0.636 | +0.0769 | +0.0069 | 3213/3213 | 1.000 |
| 126 | COP | 3890 | 51 | 0.590 | -0.0460 | -0.0016 | 3213/3213 | 1.000 |
| 126 | CSCO | 3891 | 51 | 0.706 | +0.1182 | -0.0001 | 3213/3213 | 1.000 |
| 126 | CVX | 3891 | 51 | 0.640 | +0.0649 | +0.0036 | 3213/3213 | 1.000 |
| 126 | DELL | 2224 | 25 | 0.672 | +0.1680 | +0.0777 | 1575/1575 | 1.000 |
| 126 | DIS | 3891 | 51 | 0.611 | +0.0390 | +0.0032 | 1738/3213 | 0.541 |
| 126 | EMR | 3891 | 51 | 0.637 | +0.0021 | +0.0038 | 3213/3213 | 1.000 |
| 126 | GD | 3891 | 51 | 0.709 | -0.0443 | -0.0099 | 3213/3213 | 1.000 |
| 126 | GM | 3669 | 48 | 0.581 | +0.1055 | +0.0062 | 3024/3024 | 1.000 |
| 126 | GOOGL | 3891 | 51 | 0.774 | -0.0047 | +0.0206 | 2623/3213 | 0.816 |
| 126 | HD | 3891 | 51 | 0.756 | +0.0284 | -0.0024 | 3213/3213 | 1.000 |
| 126 | INTC | 3891 | 51 | 0.604 | +0.1406 | -0.0359 | 3213/3213 | 1.000 |
| 126 | ISRG | 3891 | 51 | 0.703 | -0.0331 | +0.0272 | 3213/3213 | 1.000 |
| 126 | JPM | 3891 | 51 | 0.759 | +0.1482 | -0.0026 | 3213/3213 | 1.000 |
| 126 | LIN | 3891 | 51 | 0.747 | +0.0636 | -0.0011 | 2119/3213 | 0.660 |
| 126 | LMT | 3890 | 51 | 0.737 | +0.0589 | -0.0005 | 3213/3213 | 1.000 |
| 126 | LRCX | 3890 | 51 | 0.695 | +0.0857 | -0.0370 | 3213/3213 | 1.000 |
| 126 | MCD | 3891 | 51 | 0.705 | +0.0170 | -0.0001 | 3213/3213 | 1.000 |
| 126 | MDT | 3891 | 51 | 0.660 | +0.0396 | -0.0006 | 2793/3213 | 0.869 |
| 126 | MMM | 3891 | 51 | 0.643 | -0.0078 | -0.0063 | 3213/3213 | 1.000 |
| 126 | MRK | 3891 | 51 | 0.721 | -0.0711 | -0.0023 | 3213/3213 | 1.000 |
| 126 | MSFT | 3891 | 51 | 0.770 | +0.1211 | +0.0175 | 3213/3213 | 1.000 |
| 126 | NEE | 3891 | 51 | 0.769 | -0.0066 | -0.0015 | 3213/3213 | 1.000 |
| 126 | NOW | 3258 | 41 | 0.694 | +0.1580 | +0.0250 | 2583/2583 | 1.000 |
| 126 | ORCL | 3891 | 51 | 0.644 | +0.0410 | -0.0205 | 3213/3213 | 1.000 |
| 126 | PFE | 3891 | 51 | 0.618 | +0.0902 | -0.0032 | 3213/3213 | 1.000 |
| 126 | PLTR | 1187 | 8 | 0.682 | +0.0892 | -0.0938 | 504/504 | 1.000 |
| 126 | QCOM | 3891 | 51 | 0.557 | +0.1476 | +0.0106 | 3213/3213 | 1.000 |
| 126 | SBUX | 3891 | 51 | 0.667 | +0.0577 | -0.0020 | 3213/3213 | 1.000 |
| 126 | T | 3891 | 51 | 0.596 | +0.1137 | +0.0013 | 3213/3213 | 1.000 |
| 126 | TMUS | 3891 | 51 | 0.664 | +0.1349 | +0.0104 | 3213/3213 | 1.000 |
| 126 | TXN | 3891 | 51 | 0.714 | +0.0438 | -0.0074 | 3213/3213 | 1.000 |
| 126 | UNH | 3891 | 51 | 0.764 | +0.0275 | +0.0044 | 3213/3213 | 1.000 |
| 126 | UPS | 3891 | 51 | 0.584 | +0.0218 | +0.0039 | 3213/3213 | 1.000 |
| 126 | V | 3891 | 51 | 0.822 | +0.0677 | -0.0003 | 3213/3213 | 1.000 |
| 126 | WFC | 3891 | 51 | 0.663 | -0.0139 | -0.0129 | 3213/3213 | 1.000 |
| 126 | XOM | 3891 | 51 | 0.593 | +0.0080 | +0.0005 | 0/3213 | 0.000 |
| 252 | AAPL | 3765 | 47 | 0.827 | +0.1327 | +0.0347 | 2961/2961 | 1.000 |
| 252 | ABT | 3765 | 47 | 0.761 | -0.0032 | -0.0169 | 2961/2961 | 1.000 |
| 252 | ADBE | 3765 | 47 | 0.738 | +0.0289 | -0.0069 | 2961/2961 | 1.000 |
| 252 | AMD | 3765 | 47 | 0.661 | +0.0589 | +0.0075 | 2961/2961 | 1.000 |
| 252 | AMT | 3765 | 47 | 0.748 | +0.1041 | +0.0080 | 2961/2961 | 1.000 |
| 252 | ANET | 2652 | 30 | 0.827 | -0.2123 | +0.0025 | 1890/1890 | 1.000 |
| 252 | AXP | 3765 | 47 | 0.731 | +0.0237 | +0.0430 | 2961/2961 | 1.000 |
| 252 | BAC | 3765 | 47 | 0.645 | +0.0427 | -0.0062 | 2961/2961 | 1.000 |
| 252 | BLK | 3764 | 47 | 0.771 | -0.0165 | -0.0022 | 228/2961 | 0.077 |
| 252 | BNY | 3762 | 47 | 0.700 | -0.0857 | +0.0036 | 2961/2961 | 1.000 |
| 252 | C | 3765 | 47 | 0.633 | +0.0712 | -0.0002 | 2961/2961 | 1.000 |
| 252 | CMCSA | 3765 | 47 | 0.660 | +0.1828 | -0.0010 | 2961/2961 | 1.000 |
| 252 | COP | 3764 | 47 | 0.627 | +0.1166 | -0.0039 | 2961/2961 | 1.000 |
| 252 | CSCO | 3765 | 47 | 0.802 | +0.1974 | +0.0167 | 2961/2961 | 1.000 |
| 252 | CVX | 3765 | 47 | 0.716 | +0.1565 | -0.0101 | 2961/2961 | 1.000 |
| 252 | DELL | 2098 | 21 | 0.724 | +0.2152 | +0.0115 | 1323/1323 | 1.000 |
| 252 | DIS | 3765 | 47 | 0.658 | +0.0805 | +0.0042 | 1612/2961 | 0.544 |
| 252 | EMR | 3765 | 47 | 0.693 | +0.0748 | +0.0102 | 2961/2961 | 1.000 |
| 252 | GD | 3765 | 47 | 0.723 | +0.0829 | -0.0051 | 2961/2961 | 1.000 |
| 252 | GM | 3543 | 44 | 0.666 | +0.1370 | +0.0216 | 2772/2772 | 1.000 |
| 252 | GOOGL | 3765 | 47 | 0.833 | +0.0474 | +0.0294 | 2497/2961 | 0.843 |
| 252 | HD | 3765 | 47 | 0.826 | +0.0722 | -0.0025 | 2961/2961 | 1.000 |
| 252 | INTC | 3765 | 47 | 0.647 | +0.0534 | -0.0456 | 2961/2961 | 1.000 |
| 252 | ISRG | 3765 | 47 | 0.738 | +0.0835 | +0.0390 | 2961/2961 | 1.000 |
| 252 | JPM | 3765 | 47 | 0.782 | +0.0103 | +0.0064 | 2961/2961 | 1.000 |
| 252 | LIN | 3765 | 47 | 0.845 | -0.0253 | +0.0070 | 1993/2961 | 0.673 |
| 252 | LMT | 3764 | 47 | 0.854 | +0.0151 | -0.0031 | 2961/2961 | 1.000 |
| 252 | LRCX | 3764 | 47 | 0.738 | +0.0476 | -0.0333 | 2961/2961 | 1.000 |
| 252 | MCD | 3765 | 47 | 0.832 | +0.0706 | +0.0061 | 2961/2961 | 1.000 |
| 252 | MDT | 3765 | 47 | 0.738 | +0.0006 | -0.0037 | 2667/2961 | 0.901 |
| 252 | MMM | 3765 | 47 | 0.673 | +0.0968 | -0.0021 | 2961/2961 | 1.000 |
| 252 | MRK | 3765 | 47 | 0.772 | +0.0702 | -0.0086 | 2961/2961 | 1.000 |
| 252 | MSFT | 3765 | 47 | 0.870 | -0.1031 | +0.0104 | 2961/2961 | 1.000 |
| 252 | NEE | 3765 | 47 | 0.863 | +0.0691 | +0.0088 | 2961/2961 | 1.000 |
| 252 | NOW | 3132 | 37 | 0.758 | +0.0540 | +0.0212 | 2331/2331 | 1.000 |
| 252 | ORCL | 3765 | 47 | 0.754 | +0.0719 | -0.0361 | 2961/2961 | 1.000 |
| 252 | PFE | 3765 | 47 | 0.695 | +0.0231 | +0.0040 | 2961/2961 | 1.000 |
| 252 | PLTR | 1061 | 4 | 0.794 | +0.1854 | +0.0000 | 252/252 | 1.000 |
| 252 | QCOM | 3765 | 47 | 0.687 | +0.1169 | -0.0018 | 2961/2961 | 1.000 |
| 252 | SBUX | 3765 | 47 | 0.721 | +0.0202 | -0.0123 | 2961/2961 | 1.000 |
| 252 | T | 3765 | 47 | 0.641 | -0.0701 | +0.0046 | 2961/2961 | 1.000 |
| 252 | TMUS | 3765 | 47 | 0.771 | -0.0004 | -0.0071 | 2961/2961 | 1.000 |
| 252 | TXN | 3765 | 47 | 0.782 | +0.0083 | +0.0087 | 2961/2961 | 1.000 |
| 252 | UNH | 3765 | 47 | 0.846 | +0.0607 | -0.0079 | 2961/2961 | 1.000 |
| 252 | UPS | 3765 | 47 | 0.681 | -0.0197 | +0.0138 | 2961/2961 | 1.000 |
| 252 | V | 3765 | 47 | 0.906 | +0.0947 | +0.0170 | 2961/2961 | 1.000 |
| 252 | WFC | 3765 | 47 | 0.679 | -0.0178 | -0.0351 | 2961/2961 | 1.000 |
| 252 | XOM | 3765 | 47 | 0.670 | +0.0194 | -0.0023 | 0/2961 | 0.000 |
