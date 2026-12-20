# Pooled vs per-ticker signal A/B on canonical folds

**Question.** Is the pooled (all-tickers) RF a better per-ticker trading signal than each ticker's own RF, on the *same* canonical walk-forward folds and net of the same costs?

## Verdict

- **Net claim (primary, band 0.60/0.40): NOT supported.** Δnet = -61.3 bps/fold (pooled − per-ticker), t = -1.17, n = 112 ticker-folds, 29/112 folds improve. Bar: ≥ +50 bps/fold and t ≥ 2.
- **AUC (reported separately, not money): no pooled lift.** ΔAUC = -0.0074 (t = -0.83, n = 112).
- **Secondary argmax rule:** Δnet = -119.4 bps/fold, t = -1.61 → NOT supported under the same bar.
- **Routing (NVDA, the README pool case):** Δnet = +154.5 bps/fold (t = 1.05), ΔAUC = -0.0444 (own 0.5653 → pooled 0.5208). Weakest own-signal order (AUC): AAPL, NVDA, AMZN, GOOGL, MSFT, TSLA, META.

Reading: the pooled model is the *same* single all-ticker model for every ticker; only the test rows differ. A pooled AUC lift that does not survive the band + 15 bps/side is not money.

## Methodology

- Canonical folds, read-only reuse of `scripts/walk_forward_canonical.py`: train=500, test=63, step=63 rows, embargo=5 (≥ 5-day label), RF(n_estimators=100, class_weight='balanced', seed=42), 15 bps/side.
- `per_ticker`: the canonical per-ticker RF, all folds run first and checked against `reports/walk_forward_canonical.md` (max|diff| = 0.000047, tolerance 0.001).
- `pooled_signal`: ONE RF per fold trained on every ticker's rows inside the fold's chronological train span, cut at train end (embargo by date enforced with an assertion). Same 36 contract columns, no ticker dummies. It then predicts the scored ticker's canonical test rows.
- A/B capped at `--max-folds 16` per ticker (default 16) because 7 tickers × ~60 folds × 1 pooled fit each is heavy; the reproduction pass is uncapped.
- `band`: hysteresis long/cash, enter p ≥ 0.60, exit p ≤ 0.40, else hold; position at close t earns t→t+1 (shift 1 day); 15 bps per position change (entry included); each fold starts flat.
- `argmax`: canonical long iff pred==1 with the canonical within-fold position-change cost (exact reproduction).
- Paired t = mean(Δ)/(std(Δ)/√n) over ticker-folds; the per-ticker t uses that ticker's folds only.

## Reproduction of the canonical per-ticker pipeline

| ticker | folds run | folds published | acc run | acc published | |Δ| | AUC run | AUC published | |Δ| | net run | net published | |Δ| |
|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 62 | 62 | 0.6180 | 0.6180 | 0.000024 | 0.5455 | 0.5455 | 0.000030 | -0.0011 | -0.0011 | 0.000030 |
| AMZN | 62 | 62 | 0.6321 | 0.6321 | 0.000004 | 0.5725 | 0.5725 | 0.000006 | -0.0067 | -0.0067 | 0.000016 |
| GOOGL | 62 | 62 | 0.6600 | 0.6600 | 0.000010 | 0.5896 | 0.5896 | 0.000028 | -0.0053 | -0.0053 | 0.000013 |
| META | 40 | 40 | 0.6262 | 0.6262 | 0.000010 | 0.6071 | 0.6071 | 0.000016 | 0.0022 | 0.0022 | 0.000040 |
| MSFT | 62 | 62 | 0.6846 | 0.6846 | 0.000012 | 0.5846 | 0.5846 | 0.000003 | 0.0057 | 0.0057 | 0.000035 |
| NVDA | 62 | 62 | 0.5445 | 0.5445 | 0.000047 | 0.5661 | 0.5661 | 0.000014 | 0.0178 | 0.0178 | 0.000042 |
| TSLA | 48 | 48 | 0.5456 | 0.5456 | 0.000035 | 0.5884 | 0.5884 | 0.000041 | 0.0490 | 0.0490 | 0.000007 |

Max |diff| over accuracy/AUC/net means = **0.000047** (tolerance 0.001) → PASS.
A/B per-ticker folds cross-checked against the same canonical run: max|Δaccuracy| = 0.000000000, max|ΔAUC| = 0.000000000, max|Δargmax net| = 0.000000000, max|Δargmax trades| = 0.000000000.

## Headline: ranking skill (mean per ticker-fold)

| ticker | folds | own AUC | pooled AUC | ΔAUC | t(ΔAUC) | own acc | pooled acc | Δacc |
|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | 0.5466 | 0.5652 | 0.0186 | 0.67 | 0.5873 | 0.6409 | 0.0536 |
| AMZN | 16 | 0.5667 | 0.5613 | -0.0054 | -0.27 | 0.6458 | 0.6151 | -0.0308 |
| GOOGL | 16 | 0.5814 | 0.6049 | 0.0235 | 0.93 | 0.7024 | 0.7073 | 0.0050 |
| META | 16 | 0.6508 | 0.6412 | -0.0096 | -0.38 | 0.6796 | 0.6865 | 0.0069 |
| MSFT | 16 | 0.5909 | 0.6005 | 0.0095 | 0.36 | 0.7212 | 0.7222 | 0.0010 |
| NVDA | 16 | 0.5653 | 0.5208 | -0.0444 | -2.59 | 0.6210 | 0.6101 | -0.0109 |
| TSLA | 16 | 0.6132 | 0.5689 | -0.0443 | -2.28 | 0.6002 | 0.5744 | -0.0258 |
| **ALL ticker-folds** | 112 | 0.5878 | 0.5804 | -0.0074 | -0.83 | 0.6511 | 0.6509 | -0.0001 |
| **Ticker mean (n=7)** | 112 | 0.5878 | 0.5804 | -0.0074 | -0.71 | 0.6511 | 0.6509 | -0.0001 |

## Headline: money (band 0.60/0.40, 15 bps/side, shift 1 day)

| ticker | folds | own net | pooled net | Δnet bps | t(Δnet) | own std | pooled std | own worst | pooled worst | own trades | pooled trades | own cash | pooled cash |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | +262.7 | +117.9 | -144.9 | -0.76 | +720.8 | +258.2 | -1662.3 | -66.4 | 2.4 | 0.9 | 0.761 | 0.917 |
| AMZN | 16 | +43.1 | -36.1 | -79.2 | -0.49 | +419.9 | +520.0 | -1129.7 | -1770.1 | 0.9 | 0.7 | 0.951 | 0.913 |
| GOOGL | 16 | +6.3 | +47.1 | +40.8 | 1.02 | +25.1 | +155.6 | +0.0 | +0.0 | 0.1 | 0.2 | 0.995 | 0.982 |
| META | 16 | +214.5 | +48.6 | -165.9 | -1.47 | +517.7 | +224.2 | -242.2 | -386.2 | 0.8 | 0.5 | 0.959 | 0.984 |
| MSFT | 16 | +57.7 | +74.7 | +17.0 | 0.28 | +179.6 | +167.2 | -16.8 | -17.0 | 0.8 | 0.9 | 0.950 | 0.946 |
| NVDA | 16 | -1.3 | +153.2 | +154.5 | 1.05 | +704.4 | +372.3 | -1216.9 | -223.4 | 1.8 | 1.1 | 0.844 | 0.854 |
| TSLA | 16 | +540.6 | +289.1 | -251.5 | -1.39 | +744.2 | +581.7 | -539.9 | -581.1 | 1.8 | 1.8 | 0.777 | 0.896 |
| **ALL ticker-folds** | 112 | +160.5 | +99.2 | -61.3 | -1.17 | +556.8 | +364.7 | -1662.3 | -1770.1 | 1.2 | 0.9 | 0.891 | 0.927 |
| **Ticker mean (n=7)** | 112 | +160.5 | +99.2 | -61.3 | -1.16 | — | — | — | — | 1.2 | 0.9 | 0.891 | 0.927 |

Net units: bps per fold. Own net mean = +160.5 bps, pooled = +99.2 bps; Δ = -61.3 bps (t = -1.17 over 112 pairs).

## Paired deltas (pooled − per-ticker)

| layer | metric | mean Δ | std | t | n | folds > 0 |
|---|---|---|---|---|---|---|
| band | net | -61.3 bps | +554.5 bps | -1.17 | 112 | 29/112 |
| argmax | net | -119.4 bps | +786.1 bps | -1.61 | 112 | 35/112 |
| AUC | AUC | -0.0074 | 0.0945 | -0.83 | 112 | 48/112 |

Caveat: ticker-folds share dates across tickers (7 tickers per fold index), so the all-pairs t is optimistic about independence. The ticker-mean row (n=7) above is the conservative companion; both must clear the bar for a strong claim.

## Weak-own-signal tickers (does the pool help exactly those?)

| rank | ticker | own AUC | pooled AUC | ΔAUC | Δnet bps | t(Δnet) |
|---|---|---|---|---|---|---|
| 1 | AAPL | 0.5466 | 0.5652 | 0.0186 | -144.9 | -0.76 |
| 2 | NVDA | 0.5653 | 0.5208 | -0.0444 | +154.5 | 1.05 |
| 3 | AMZN | 0.5667 | 0.5613 | -0.0054 | -79.2 | -0.49 |
| 4 | GOOGL | 0.5814 | 0.6049 | 0.0235 | +40.8 | 1.02 |
| 5 | MSFT | 0.5909 | 0.6005 | 0.0095 | +17.0 | 0.28 |
| 6 | TSLA | 0.6132 | 0.5689 | -0.0443 | -251.5 | -1.39 |
| 7 | META | 0.6508 | 0.6412 | -0.0096 | -165.9 | -1.47 |

Bottom-3 by own AUC (AAPL, NVDA, AMZN): mean ΔAUC = -0.0104, mean Δnet = -23.2 bps/fold. Top-3: mean ΔAUC = -0.0148, mean Δnet = -133.4 bps/fold.

## Secondary: canonical argmax rule (exact reproduction convention)

| ticker | folds | own net | pooled net | Δnet bps | t(Δnet) | own trades | pooled trades | own cash | pooled cash |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 16 | -122.1 | +129.2 | +251.4 | 1.37 | 8.2 | 5.4 | 0.770 | 0.892 |
| AMZN | 16 | +85.6 | -72.3 | -157.9 | -0.87 | 3.9 | 3.8 | 0.927 | 0.895 |
| GOOGL | 16 | +1.0 | +22.6 | +21.6 | 0.27 | 1.4 | 1.8 | 0.976 | 0.963 |
| META | 16 | +197.8 | +48.1 | -149.7 | -1.18 | 4.2 | 3.1 | 0.939 | 0.950 |
| MSFT | 16 | +31.2 | +41.5 | +10.3 | 0.18 | 2.3 | 2.2 | 0.926 | 0.932 |
| NVDA | 16 | +37.6 | +22.9 | -14.7 | -0.06 | 7.4 | 6.4 | 0.786 | 0.832 |
| TSLA | 16 | +635.9 | -160.8 | -796.7 | -2.66 | 6.8 | 7.2 | 0.770 | 0.824 |
| **ALL ticker-folds** | 112 | +123.8 | +4.5 | -119.4 | -1.61 | 4.9 | 4.3 | 0.871 | 0.898 |

## Pool health per fold

- Pooled train rows: mean 2896, min 2499, max 3500; tickers in pool: mean 6.1, min 5.
- Embargo gap in rows between pooled train end and test start: min 5, max 5 (required ≥ 5).

## Run notes

- 7 tickers, 36 contract features; prepared rows: AAPL=4439, AMZN=4438, GOOGL=4439, META=3084, MSFT=4439, NVDA=4439, TSLA=3561.

## Reproduce

```bash
uv run python docs/research/pooled_signal_ab.py
uv run python docs/research/pooled_signal_ab.py --max-folds 4 --tickers AAPL NVDA
```

_Runtime of the reported run: 135.7s._
