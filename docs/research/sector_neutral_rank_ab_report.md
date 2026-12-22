# Sector-neutral ranking A/B on the broad universe

> **Real data**: 52 US large-cap series, adjusted closes 2010-01-04 .. 2026-12-21 from `data/raw/prices_universe.csv`, the same pooled walk-forward model as `broad_universe_topk_ab.py` (imported, not edited). Experiment only: no production code changed.

## Question

The broad-universe experiment found that with 52 names the raw pooled ranking was still indistinguishable from a random rotation (`top5_weekly` p=0.418, `top10_weekly` p=0.160), and that the one arm which did rank -- `fwd_5d > 2%` -- was essentially a **volatility ranking** (per-date Spearman 0.384 with `vol_20`), not expected-return skill. A standard remedy never tested here is **sector-neutral ranking**: z-score the probability inside each GICS sector before selecting names, which removes sector comovement and isolates stock-specific signal. Does sector-neutralization -- or additionally regressing volatility out -- reveal any stock-specific ranking skill that the raw ranking lacked?

## Design (fixed before looking at results)

- **Same data, features, label, folds and model as `broad_universe_topk_ab.py`** (imported, not edited): 11 causal price features, pooled expanding walk-forward (>=4 train years, next calendar year test, 5-day embargo), `RandomForestClassifier(100, class_weight='balanced', random_state=42)`. There is **one OOF probability per (date, ticker)**; every rule below is applied analytically to those identical probabilities, so differences between rules are differences in the selection rule, not in the model.
- **Sector map**: GICS sectors for all 52 names from the S&P 100 Wikipedia table, embedded in the script (see below). No sector data is fetched at run time.
- **Rules**, each with its bottom-k counterpart as a direction check:
  1. `raw`: top-k by probability (the prior experiment).
  2. `sector_neutral`: per date, z-score probability within sector, then top-k overall. A sector with a single eligible name that date gets z=0.
  3. `best_per_sector`: top-1 inside every sector, hold all sectors (~11 names, no k).
  4. `vol_resid`: sector-neutral, then per date regress `vol_20` out of the score (y - a - b·z(vol_20)) and rank by the residual -- if any non-vol signal remains, this is where it shows.
- **Two random controls**, both 1000 draws with the same weekly schedule, costs and fold sleeves: (a) *uniform*: random names with the same number of holdings per week (the prior null, comparable across rules); (b) *sector-matched*: random names with the same **per-sector counts** as the real rule each week, which isolates within-sector selection from sector allocation.
- **Metrics**: net mean per fold (15 bps/side on traded notional), random-control p-values, per-date Spearman(score, next 5-day return) with naive and non-overlapping t, top-minus-bottom net spread, against equal-weight buy & hold of the same universe.
- **Pre-stated bar for stock-specific ranking skill**: uniform p <= 0.05 AND sector-matched p <= 0.05 AND non-overlap IC t >= 2 AND top-minus-bottom spread > 0. With ~7 rule families this is still weak evidence, but it is the bar.

## Sector map

Source: GICS Sector column of the S&P 100 constituents table, https://en.wikipedia.org/wiki/S%26P_100 (fetched 2026-12-22; embedded, not re-fetched).

| sector | names | tickers |
|---|---:|---|
| Communication Services | 5 | CMCSA, DIS, GOOGL, T, TMUS |
| Consumer Discretionary | 4 | GM, HD, MCD, SBUX |
| Consumer Staples | 1 | MDLZ |
| Energy | 3 | COP, CVX, XOM |
| Financials | 8 | AXP, BAC, BLK, BNY, C, JPM, V, WFC |
| Health Care | 7 | ABT, GILD, ISRG, MDT, MRK, PFE, UNH |
| Industrials | 6 | EMR, GD, GEV, LMT, MMM, UPS |
| Information Technology | 15 | AAPL, ADBE, AMD, ANET, CSCO, DELL, INTC, LRCX, MSFT, NOW, ORCL, PLTR, QCOM, SNDK, TXN |
| Materials | 1 | LIN |
| Real Estate | 1 | AMT |
| Utilities | 1 | NEE |

## Primary label (`fwd_5d > 0`)

### Rule metrics

Net mean per fold over the 5-day weekly grid, equal weight, 15 bps/side. `p uniform` = P(random k-name rotation >= rule) for top rules and P(random <= rule) for bottom rules (1000 draws). `p sector` uses the same number of names per sector as the real rule each week, so it asks whether the rule picks better names *inside* the sectors it holds. ΔB&H is the paired difference against equal-weight buy & hold of the same universe, t across folds.

| rule | k | names/wk | net/fold | gross | cost | turnover/fold | ΔB&H (t) | p uniform | p sector |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `raw_top5` | 5 | 5.0 | 0.0484 | 0.1739 | 0.1255 | 83.63 | -0.1355 (t=-3.89) | 0.418 | 0.301 |
| `raw_bottom5` | 5 | 5.0 | 0.0719 | 0.1950 | 0.1231 | 82.03 | -0.1120 (t=-2.81) | 0.840 | 0.639 |
| `sector_neutral_top5` | 5 | 5.0 | 0.0706 | 0.1962 | 0.1256 | 83.73 | -0.1133 (t=-3.31) | 0.168 | 0.192 |
| `sector_neutral_bottom5` | 5 | 5.0 | 0.0523 | 0.1766 | 0.1243 | 82.87 | -0.1316 (t=-3.11) | 0.636 | 0.497 |
| `vol_resid_top5` | 5 | 5.0 | 0.0620 | 0.1887 | 0.1267 | 84.47 | -0.1219 (t=-3.21) | 0.242 | 0.335 |
| `vol_resid_bottom5` | 5 | 5.0 | 0.0549 | 0.1811 | 0.1262 | 84.13 | -0.1291 (t=-2.98) | 0.663 | 0.659 |
| `raw_top10` | 10 | 10.0 | 0.0759 | 0.1850 | 0.1090 | 72.68 | -0.1080 (t=-4.03) | 0.160 | 0.072 |
| `raw_bottom10` | 10 | 10.0 | 0.0624 | 0.1705 | 0.1082 | 72.10 | -0.1216 (t=-6.49) | 0.617 | 0.293 |
| `sector_neutral_top10` | 10 | 10.0 | 0.0925 | 0.2014 | 0.1089 | 72.60 | -0.0915 (t=-6.08) | 0.041 | 0.084 |
| `sector_neutral_bottom10` | 10 | 10.0 | 0.0674 | 0.1742 | 0.1068 | 71.17 | -0.1165 (t=-7.21) | 0.709 | 0.608 |
| `vol_resid_top10` | 10 | 10.0 | 0.0944 | 0.2030 | 0.1086 | 72.40 | -0.0895 (t=-4.03) | 0.034 | 0.047 |
| `vol_resid_bottom10` | 10 | 10.0 | 0.0620 | 0.1699 | 0.1079 | 71.95 | -0.1220 (t=-7.41) | 0.607 | 0.537 |
| `best_per_sector` | 1/sector | 11.0 | 0.0769 | 0.1504 | 0.0735 | 49.03 | -0.1071 (t=-4.54) | 0.179 | 0.229 |
| `worst_per_sector` | 1/sector | 11.0 | 0.0697 | 0.1422 | 0.0725 | 48.36 | -0.1142 (t=-5.46) | 0.711 | 0.590 |
| *EW B&H arithmetic* | — | 52 | 0.1839 | 0.1839 | 0.0000 | 0.0000 | — | — | — |
| *EW B&H compounded* | — | 52 | 0.1928 | — | — | — | — | — | — |

### Ranking scores

Per-date cross-sectional Spearman between the rule score and the next 5-day return (continuous; the prior report's IC was against the binary label, so its level is not directly comparable), then the non-overlapping t uses every 5th date. `vol ρ` is the mean per-date Spearman of the same score with trailing 20-day volatility. The vol-residual rows are a *linear* cross-sectional control, so their vol ρ is small but not exactly zero.

| score | IC mean | t naive | t non-overlap | dates IC>0 | vol ρ (t) |
|---|---:|---:|---:|---:|---:|
| `raw proba` | 0.0058 | 1.97 | 1.62 | 51.0% | 0.0086 (t=2.62) |
| `sector-z` | 0.0071 | 2.84 | 1.86 | 52.0% | 0.0107 (t=4.11) |
| `within-sector rank` | 0.0074 | 3.02 | 1.95 | 51.4% | 0.0085 (t=3.31) |
| `sector-z, vol-residual` | 0.0061 | 2.48 | 1.73 | 51.9% | 0.0284 (t=17.16) |
| `raw, vol-residual (diagnostic)` | 0.0042 | 1.49 | 1.47 | 50.3% | 0.0322 (t=18.00) |
| *vol_20 vs next 5-day return* | 0.0273 | 5.72 | — | 55.1% | 1.0000 |

### Direction check (top vs bottom)

Top minus bottom net mean (positive = the ordering has the right direction). The last two columns repeat the sector-matched null.

| family | k | top | bottom | top − bottom | p top | p bottom | p top (sector) | p bottom (sector) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `raw` | 5 | 0.0484 | 0.0719 | -0.0235 | 0.418 | 0.840 | 0.301 | 0.639 |
| `raw` | 10 | 0.0759 | 0.0624 | 0.0136 | 0.160 | 0.617 | 0.072 | 0.293 |
| `sector_neutral` | 5 | 0.0706 | 0.0523 | 0.0184 | 0.168 | 0.636 | 0.192 | 0.497 |
| `sector_neutral` | 10 | 0.0925 | 0.0674 | 0.0251 | 0.041 | 0.709 | 0.084 | 0.608 |
| `vol_resid` | 5 | 0.0620 | 0.0549 | 0.0071 | 0.242 | 0.663 | 0.335 | 0.659 |
| `vol_resid` | 10 | 0.0944 | 0.0620 | 0.0324 | 0.034 | 0.607 | 0.047 | 0.537 |
| `best_per_sector` | 1/sector | 0.0769 | 0.0697 | 0.0072 | 0.179 | 0.711 | 0.229 | 0.590 |

### Net per fold, top rules

| year | `raw_top5` | `sector_neutral_top5` | `vol_resid_top5` | `raw_top10` | `sector_neutral_top10` | `vol_resid_top10` | `best_per_sector` | B&H arith |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2015 | -0.0451 | 0.0559 | -0.0033 | -0.0031 | -0.0286 | -0.0197 | 0.0053 | 0.0088 |
| 2016 | -0.0968 | -0.0857 | -0.1152 | 0.0035 | 0.0585 | 0.0039 | 0.0488 | 0.2217 |
| 2017 | 0.2558 | 0.2047 | 0.2024 | 0.2207 | 0.1987 | 0.1868 | 0.2054 | 0.2917 |
| 2018 | 0.0453 | 0.0126 | -0.0414 | -0.0008 | -0.0303 | 0.0030 | 0.0400 | 0.0500 |
| 2019 | 0.2026 | 0.0605 | 0.1365 | 0.2065 | 0.1733 | 0.1912 | 0.1984 | 0.3050 |
| 2020 | 0.0944 | 0.2238 | 0.0901 | 0.3122 | 0.1627 | 0.2398 | 0.1511 | 0.2369 |
| 2021 | 0.1527 | 0.2168 | 0.2306 | 0.0720 | 0.1949 | 0.2075 | 0.1916 | 0.2903 |
| 2022 | -0.1130 | -0.3093 | -0.3565 | -0.1748 | -0.1434 | -0.1679 | -0.1314 | -0.0936 |
| 2023 | 0.0526 | 0.0753 | 0.1304 | 0.1126 | 0.1030 | 0.0728 | 0.0242 | 0.2277 |
| 2024 | 0.0855 | 0.1147 | 0.1833 | 0.0593 | 0.1442 | 0.1183 | 0.0714 | 0.2329 |
| 2025 | -0.1323 | 0.0529 | -0.0148 | 0.0350 | 0.1044 | 0.0874 | 0.0029 | 0.2749 |
| 2026 | 0.0795 | 0.2255 | 0.3017 | 0.0679 | 0.1722 | 0.2095 | 0.1147 | 0.1606 |

## Secondary label (`fwd_5d > 2%`)

### Rule metrics

Net mean per fold over the 5-day weekly grid, equal weight, 15 bps/side. `p uniform` = P(random k-name rotation >= rule) for top rules and P(random <= rule) for bottom rules (1000 draws). `p sector` uses the same number of names per sector as the real rule each week, so it asks whether the rule picks better names *inside* the sectors it holds. ΔB&H is the paired difference against equal-weight buy & hold of the same universe, t across folds.

| rule | k | names/wk | net/fold | gross | cost | turnover/fold | ΔB&H (t) | p uniform | p sector |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `raw_top5` | 5 | 5.0 | 0.1662 | 0.2746 | 0.1084 | 72.27 | -0.0178 (t=-0.81) | 0.000 | 0.005 |
| `raw_bottom5` | 5 | 5.0 | -0.0149 | 0.0987 | 0.1136 | 75.77 | -0.1989 (t=-4.91) | 0.030 | 0.025 |
| `sector_neutral_top5` | 5 | 5.0 | 0.1176 | 0.2316 | 0.1140 | 76.00 | -0.0663 (t=-1.56) | 0.003 | 0.015 |
| `sector_neutral_bottom5` | 5 | 5.0 | 0.0021 | 0.1181 | 0.1160 | 77.33 | -0.1818 (t=-5.69) | 0.113 | 0.168 |
| `vol_resid_top5` | 5 | 5.0 | 0.0844 | 0.2023 | 0.1179 | 78.60 | -0.0995 (t=-5.33) | 0.076 | 0.043 |
| `vol_resid_bottom5` | 5 | 5.0 | 0.0424 | 0.1607 | 0.1183 | 78.87 | -0.1415 (t=-4.21) | 0.517 | 0.413 |
| `raw_top10` | 10 | 10.0 | 0.1475 | 0.2386 | 0.0911 | 60.75 | -0.0365 (t=-1.50) | 0.000 | 0.001 |
| `raw_bottom10` | 10 | 10.0 | 0.0467 | 0.1438 | 0.0971 | 64.75 | -0.1372 (t=-4.79) | 0.344 | 0.231 |
| `sector_neutral_top10` | 10 | 10.0 | 0.1042 | 0.1987 | 0.0945 | 62.98 | -0.0798 (t=-4.63) | 0.016 | 0.008 |
| `sector_neutral_bottom10` | 10 | 10.0 | 0.0340 | 0.1322 | 0.0983 | 65.50 | -0.1500 (t=-5.63) | 0.157 | 0.223 |
| `vol_resid_top10` | 10 | 10.0 | 0.0824 | 0.1800 | 0.0977 | 65.10 | -0.1016 (t=-4.60) | 0.100 | 0.057 |
| `vol_resid_bottom10` | 10 | 10.0 | 0.0583 | 0.1587 | 0.1004 | 66.93 | -0.1256 (t=-6.90) | 0.546 | 0.263 |
| `best_per_sector` | 1/sector | 11.0 | 0.0846 | 0.1500 | 0.0654 | 43.62 | -0.0993 (t=-4.24) | 0.094 | 0.099 |
| `worst_per_sector` | 1/sector | 11.0 | 0.0502 | 0.1190 | 0.0688 | 45.88 | -0.1337 (t=-5.36) | 0.334 | 0.112 |
| *EW B&H arithmetic* | — | 52 | 0.1839 | 0.1839 | 0.0000 | 0.0000 | — | — | — |
| *EW B&H compounded* | — | 52 | 0.1928 | — | — | — | — | — | — |

### Ranking scores

Per-date cross-sectional Spearman between the rule score and the next 5-day return (continuous; the prior report's IC was against the binary label, so its level is not directly comparable), then the non-overlapping t uses every 5th date. `vol ρ` is the mean per-date Spearman of the same score with trailing 20-day volatility. The vol-residual rows are a *linear* cross-sectional control, so their vol ρ is small but not exactly zero.

| score | IC mean | t naive | t non-overlap | dates IC>0 | vol ρ (t) |
|---|---:|---:|---:|---:|---:|
| `raw proba` | 0.0140 | 3.86 | 1.73 | 53.2% | 0.3838 (t=113.07) |
| `sector-z` | 0.0052 | 1.89 | 1.22 | 50.3% | 0.2548 (t=93.46) |
| `within-sector rank` | 0.0051 | 1.88 | 1.30 | 50.6% | 0.2505 (t=93.59) |
| `sector-z, vol-residual` | -0.0021 | -0.80 | 0.23 | 48.4% | 0.0713 (t=42.20) |
| `raw, vol-residual (diagnostic)` | 0.0017 | 0.55 | 0.54 | 50.0% | 0.0959 (t=47.96) |
| *vol_20 vs next 5-day return* | 0.0273 | 5.72 | — | 55.1% | 1.0000 |

### Direction check (top vs bottom)

Top minus bottom net mean (positive = the ordering has the right direction). The last two columns repeat the sector-matched null.

| family | k | top | bottom | top − bottom | p top | p bottom | p top (sector) | p bottom (sector) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `raw` | 5 | 0.1662 | -0.0149 | 0.1811 | 0.000 | 0.030 | 0.005 | 0.025 |
| `raw` | 10 | 0.1475 | 0.0467 | 0.1008 | 0.000 | 0.344 | 0.001 | 0.231 |
| `sector_neutral` | 5 | 0.1176 | 0.0021 | 0.1155 | 0.003 | 0.113 | 0.015 | 0.168 |
| `sector_neutral` | 10 | 0.1042 | 0.0340 | 0.0702 | 0.016 | 0.157 | 0.008 | 0.223 |
| `vol_resid` | 5 | 0.0844 | 0.0424 | 0.0419 | 0.076 | 0.517 | 0.043 | 0.413 |
| `vol_resid` | 10 | 0.0824 | 0.0583 | 0.0240 | 0.100 | 0.546 | 0.057 | 0.263 |
| `best_per_sector` | 1/sector | 0.0846 | 0.0502 | 0.0344 | 0.094 | 0.334 | 0.099 | 0.112 |

## Verdict

### Scorecard against the pre-stated bar

| label | family | k | p uniform | p sector | IC t non-overlap | top − bottom | passes |
|---|---|---:|---:|---:|---:|---:|---|
| `pos` | `raw` | 5 | 0.418 | 0.301 | 1.62 | -0.0235 | no |
| `pos` | `raw` | 10 | 0.160 | 0.072 | 1.62 | 0.0136 | no |
| `pos` | `sector_neutral` | 5 | 0.168 | 0.192 | 1.86 | 0.0184 | no |
| `pos` | `sector_neutral` | 10 | 0.041 | 0.084 | 1.86 | 0.0251 | no |
| `pos` | `vol_resid` | 5 | 0.242 | 0.335 | 1.73 | 0.0071 | no |
| `pos` | `vol_resid` | 10 | 0.034 | 0.047 | 1.73 | 0.0324 | no |
| `pos` | `best_per_sector` | 1/sector | 0.179 | 0.229 | 1.95 | 0.0072 | no |
| `gt2` | `raw` | 5 | 0.000 | 0.005 | 1.73 | 0.1811 | no |
| `gt2` | `raw` | 10 | 0.000 | 0.001 | 1.73 | 0.1008 | no |
| `gt2` | `sector_neutral` | 5 | 0.003 | 0.015 | 1.22 | 0.1155 | no |
| `gt2` | `sector_neutral` | 10 | 0.016 | 0.008 | 1.22 | 0.0702 | no |
| `gt2` | `vol_resid` | 5 | 0.076 | 0.043 | 0.23 | 0.0419 | no |
| `gt2` | `vol_resid` | 10 | 0.100 | 0.057 | 0.23 | 0.0240 | no |
| `gt2` | `best_per_sector` | 1/sector | 0.094 | 0.099 | 1.30 | 0.0344 | no |

### Does sector-neutralization reveal stock-specific skill?

**No.** No rule family clears the pre-stated bar. The closest families meet 3 of its 4 conditions (`gt2:raw` k=5; `gt2:raw` k=10; `gt2:sector_neutral` k=5; `gt2:sector_neutral` k=10; `pos:vol_resid` k=10) and none reaches a non-overlap IC t >= 2.

- **Primary label (`> 0`)** -- neutralization moves the ranking from "inside the random distribution" to "borderline", not to skill. k=5: raw 0.0484 (p uniform 0.418 / sector 0.301), sector-z 0.0706 (0.168 / 0.192), vol-resid 0.0620 (0.242 / 0.335), best-per-sector 0.0769 (0.179 / 0.229). k=10: raw 0.0759 (0.160 / 0.072), sector-z 0.0925 (0.041 / 0.084), vol-resid 0.0944 (0.034 / 0.047). The lowest primary-label p is 0.034 (`vol_resid` k=10), but the best non-overlap IC t across the four families is 1.95 -- below 2 -- with raw 1.62, sector-z 1.86, within-sector rank 1.95, vol-residual 1.73.
- **Secondary label (`> 2%`)** -- the arm whose raw ranking had power, and residualizing vol confirms it was volatility. Raw IC 0.0140 with vol ρ 0.3838 (t=113.07); sector-z IC 0.0052 (vol ρ 0.2548); after regressing vol out, IC is 0.0017 (raw) and -0.0021 (sector-z, t non-overlap 0.23). The sector-neutral top-k still beats both nulls (p 0.003 / 0.015 at k=5, 0.016 / 0.008 at k=10) because sector-z keeps a vol tilt -- the sector-matched null does not control volatility -- while the vol-residual rule does not (p 0.076 / 0.043 at k=5, 0.100 / 0.057 at k=10).
- **Costs** -- every rule trails EW B&H (0.1839 arithmetic): the best top rule nets 0.0944 while paying 0.109/fold in costs (15 bps/side on 72.4 units of traded notional per fold). The nulls pay the same costs, so the p-values are about ranking, but no rotation here is close to holding the universe.
- **Honest read** -- the answer is no: sector-neutralization only nudges the p-values (the best non-overlap IC t stays below 2) and vol-residualization removes IC instead of adding it, so the one ranking with power (`> 2%`) was a volatility ranking, as the prior experiment suspected. What survives is a sub-threshold hint on the primary label at k=10 that would need a different model or feature set to be trusted. This is a no-skill result for this feature set and model, not a proof that no ranking exists.

## Execution notes

- Protocol: horizon=5d, weekly grid=5d, k=[5, 10] plus best-per-sector, random draws=1000, cost/side=0.0015, seed=42, labels=['pos', 'gt2'], max_years=None.
- Runtime: 130.9s on 52 series (2 label pass(es)).
- Reproduction check: `raw_top5` net 0.0484 / random p 0.418 and `raw_top10` net 0.0759 / p 0.160; the prior report published 0.0484 / 0.418 and 0.0759 / 0.160, so the shared out-of-fold probabilities are identical. Its `> 2%` vol tilt 0.3838 (t=113.07) is reproduced as 0.3838 (t=113.07).
- No harness, no commit: experiment-only artifact.

## How to reproduce

```bash
uv run python docs/research/sector_neutral_rank_ab.py
```
