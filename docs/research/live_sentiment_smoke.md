# Live news-sentiment pipeline — end-to-end smoke test

**Date:** 2026-12-15 · **Ticker tested:** AAPL (RSS live) · **Code changes:** none
(the pipeline ran as-is; no crash forced a fix)

## Verdict

| Question | Answer | Evidence below |
|---|---|---|
| Does the live pipeline run end-to-end (fetch → score → aggregate → merge)? | **Yes.** | RSS fetch exit 0; 100 articles → 100 scored rows → 35 daily rows; `--enrich` preserves row count and adds all 12 sentiment columns |
| Network available? | **Yes (this host, this run).** | Google News RSS returned 100 items, `fecha` 2026-08-10 → 2026-12-15 |
| No-lookahead (post-close → next day) correct? | **Yes for the ±1-day rule; no for weekends/trading-day mapping** (Bug B1) | 10/10 post-close articles shifted +1 calendar day, 0/100 mismatches vs the implemented rule; but 13/100 rows land on Sat/Sun `news_date` and can never join a Mon–Fri price calendar |
| Usable for **live forward** sentiment collection? | **Yes, with caveats B1 + B3 (overwrite semantics)** — run it daily and archive each day's daily output; do not expect one RSS snapshot to reconstruct the past | §2, §5 |
| Usable for **historical backtest**? | **No — confirmed not viable (coverage).** | 0/100 fresh RSS articles and 0/35 daily dates fall inside the price span (ends 2026-03-25); pre-existing `news_*_live.csv` files have only **1–7 rows inside the interim/ml_ready span per ticker** (§4) |

---

## 1. Commands run (literal)

```bash
# 1) Live fetch + score + aggregate (the only network call)
timeout 60 uv run python -m inversion.sentiment.pipeline --ticker AAPL --source rss
# -> INFO Sentimiento AAPL: 100 noticias -> 35 días
# -> Noticias: 100  |  Días con sentimiento: 35
# -> Scored: .../data/raw/news_AAPL_scored.csv
# -> Daily:  .../data/raw/news_AAPL_daily_sentiment.csv   (EXIT:0)

# 2) Enrich test on a COPY in /tmp (real data/interim NOT touched), no re-fetch
uv run python -c "<slice first 300 rows of data/interim/features_AAPL_ml_ready.csv -> /tmp/opencode/AAPL_slice300.csv>"
timeout 60 uv run python -m inversion.sentiment.pipeline --ticker AAPL --no-fetch \
    --news-csv data/raw/news_AAPL.csv --enrich /tmp/opencode/AAPL_slice300.csv
# -> Dataset enriquecido: /tmp/opencode/AAPL_slice300_sentiment.csv (300 filas)  (EXIT:0)

# 2b) Merge-mechanics fixture in /tmp ONLY (synthetic timestamps, see §3b)
timeout 60 uv run python -m inversion.sentiment.pipeline --ticker AAPL --no-fetch \
    --news-csv data/raw/news_AAPL.csv --enrich /tmp/opencode/AAPL_synth_mechanics.csv
# -> Dataset enriquecido: /tmp/opencode/AAPL_synth_mechanics_sentiment.csv (6 filas)  (EXIT:0)
```

Artifacts produced by the pipeline itself (expected, in `data/raw/`):
`news_AAPL.csv` (56K, fresh RSS), `news_AAPL_scored.csv` (66K), `news_AAPL_daily_sentiment.csv` (3,6K).
Note naming (Bug B3): `--source rss` writes `news_<T>.csv`, **not** `news_<T>_live.csv`
(the `_live` suffix is only produced by the NewsAPI.ai fetchers in `fetch.py`).

## 2. Fetch + scoring + aggregation outputs (AAPL, RSS)

### Row counts and schema

| File | Rows | Columns | Date span |
|---|---:|---|---|
| `data/raw/news_AAPL.csv` (raw RSS) | **100** | `fecha, titulo, cuerpo, fuente` (= `CSV_COLUMNS`) | `fecha` 2026-08-10 07:00 UTC → 2026-12-15 22:05 UTC (127 days) |
| `data/raw/news_AAPL_scored.csv` | **100** | raw + `news_date, news_ts_utc, compound, pos, neg, neu, label, lm_polarity, lm_intensity, lm_uncertainty, lm_net_tone, lm_pos_count, lm_neg_count` (17) | `news_date` 2026-08-10 → 2026-12-16 |
| `data/raw/news_AAPL_daily_sentiment.csv` | **35** | exactly `DAILY_SENTIMENT_COLUMNS` (14) — programmatic check `list(daily.columns) == DAILY_SENTIMENT_COLUMNS` → **True** | `date` 2026-08-10 → 2026-12-16, 35 unique dates |

Nulls: 0 in `fecha/titulo` (raw), 0 in all scored key columns, 0 in all daily columns.
Duplicate titles: 0. Title relevance: 98/100 titles contain "Apple" or "AAPL" (91 Apple, 36 AAPL);
2 stray items (e.g. an Nvidia title, a generic tech-stock title) — the RSS query has no ticker filter.

### Sentiment distributions

Scored articles: `compound` mean 0.140, std 0.448, min −0.796, median 0.000, max 0.870.
Labels: positive 41, neutral 38, negative 21.

Daily (35 days): `sentiment_compound` mean 0.126, std 0.361, min −0.636, median 0.056, max 0.778;
`sentiment_pos` mean 0.066 (max 0.267); `sentiment_neg` mean 0.038 (max 0.180);
`sentiment_neu` mean 0.896; `sentiment_std` mean 0.213 (0.0 on single-article days, as expected);
`sentiment_news_count` total = 100 (= raw rows, nothing lost in aggregation), mean 2.86/day,
median 2, max 22 (2026-12-15). LM columns non-degenerate: `lm_polarity` ∈ [−1, 1],
`lm_uncertainty` ∈ [0, 2], `lm_net_tone` ∈ [−2, 2].

Aggregation spot-recomputed from scored rows for 2026-08-10 (n=1, compound 0.533),
2026-12-15 (n=22, compound 0.197045) and 2026-12-16 (n=1, compound 0.7184):
all match the daily file exactly.

### No-lookahead verification (raw → scored → daily, manual trace)

Rule implemented in `normalize_news_timestamps`: parse as UTC → convert to America/New_York →
if local time ≥ 16:00, `news_date` = ET date **+1 calendar day**.

Post-close articles (10/100; ET ≥ 16:00) — all shifted +1 day:

| UTC timestamp | ET timestamp | `news_date` | Title (truncated) |
|---|---|---|---|
| 2026-12-15 22:05:24+00:00 | 2026-12-15 17:05:24−05:00 | **2026-12-16** | Why Apple Stock Is Set to Deliver Solid Gains in 2027 |
| 2026-12-14 04:25:00+00:00 | 2026-12-13 23:25:00−05:00 | **2026-12-14** | This Technology Stock Has Been A Big Winner In 2026… |
| 2026-12-07 21:24:00+00:00 | 2026-12-07 16:24:00−05:00 | **2026-12-08** | Apple Stock Is Expensive. Don’t Sell It. |
| 2026-12-15 00:27:18+00:00 | 2026-12-14 19:27:18−05:00 | **2026-12-15** | AAPL Dec 2026 317.500 call… |
| 2026-12-11 03:30:00+00:00 | 2026-12-10 22:30:00−05:00 | **2026-12-11** | Apple Stock (AAPL) Falls 3.1% as Inflation Data Hits Stocks (Dec 10) |

Pre-close examples stay on the same ET date, e.g. 2026-12-15 15:14 UTC = 10:14 ET → `news_date` 2026-12-15;
2026-12-15 18:46 UTC = 13:46 ET → 2026-12-15. Boundary probes in-sample: 16:19 ET and 16:24 ET shifted to
next day; 15:55 ET and 15:57 ET stayed same day — cutoff behaves as coded (minute granularity, seconds ignored).

Exhaustive check: expected `news_date` recomputed independently for all 100 rows → **0 mismatches**.

## 3. Enrich test (`--enrich`, copies in `/tmp/opencode` only)

### 3a. Real interim slice (task-literal test)

Input: first 300 rows of `data/interim/features_AAPL_ml_ready.csv`
(94 columns, `timestamp` 2007-10-17 → 2008-12-23), copied to `/tmp/opencode/AAPL_slice300.csv`.

Output `/tmp/opencode/AAPL_slice300_sentiment.csv`:

- Rows: **300 → 300 preserved**; columns 94 → 106 (+12 sentiment columns, all present, 0 nulls).
- `timestamp` values identical to input.
- **All sentiment values = 0** (`sentiment_news_count` mean/max = 0, 0 nonzero compound rows):
  correct neutral fill, but trivially so — the slice predates the news by ~18 years, so no date can match.

### 3b. Merge-mechanics fixture (synthetic timestamps, `/tmp` only — NOT real prices)

To prove the join actually attaches non-zero sentiment when dates *do* coincide, a 6-row fixture with
timestamps on real daily-sentiment dates was enriched. This verifies merge mechanics only; it is not
evidence of historical coverage (see §4).

| timestamp | `sentiment_news_count` | `sentiment_compound` | Expected from daily file | Match |
|---|---:|---:|---:|:--:|
| 2026-08-10 | 1 | 0.533 | 1 / 0.533 | ✓ |
| 2026-12-12 (Sat) | 3 | 0.056 | 3 / 0.056 | ✓ |
| 2026-12-14 | 18 | 0.238 | 18 / 0.238 | ✓ |
| 2026-12-15 | 22 | 0.197 | 22 / 0.197 | ✓ |
| 2026-12-16 | 1 | 0.718 | 1 / 0.718 | ✓ |
| 2026-12-17 (no news) | 0 | 0.000 | 0 / 0.000 | ✓ neutral fill |

Real files untouched: `data/interim/features_AAPL_ml_ready.csv`, `data/processed/AAPL_ml_ready.csv` and
`data/raw/news_AAPL_live.csv` sizes/mtimes unchanged by this test (all enrich writes stayed in `/tmp/opencode/`).

## 4. Coverage assessment

### Fresh RSS snapshot (this run)

- Window: raw `fecha` 2026-08-10 → 2026-12-15 (127 days) for 100 articles (Google News RSS cap ≈ 100).
- Daily dates: 35 distinct `news_date`s over 2026-08-10 → 2026-12-16 (128 calendar days);
  93 Mon–Fri business days in that span → **29/93 = 31.2% weekday coverage** (6 of the 35 daily dates
  are Sat/Sun — see B1 — and can never match a trading calendar).
- Density is heavily recency-skewed: by month of `news_date`, Aug 2 / Sep 3 / Oct 12 / Nov 15 / **Dec 68**
  articles. Largest gap between consecutive daily dates: 20 days. Median gap 2,5 days.
- Overlap with prices: `data/processed/AAPL_ml_ready.csv` spans 2007-10-17 → **2026-03-25** (4,638 rows).
  Fresh RSS articles inside that span: **0/100**; daily dates inside: **0/35**.
  (The RSS feed only carries recent news; the price dataset ends ~9 months before the news window.)

### Pre-existing `news_<T>_live.csv` snapshots (recomputed, all 7 tickers)

Consistent with the prior A/B finding (1–7 rows inside the interim span):

| Ticker | `live` rows | Distinct UTC dates | Span | Rows inside ml/interim span | Distinct dates inside |
|---|---:|---:|---|---:|---:|
| AAPL | 754 | 13 | 2014-06-09 → 2026-08-26 | **5** | 5 |
| AMZN | 706 | 10 | 2014-08-14 → 2026-08-26 | **3** | 3 |
| GOOGL | 427 | 28 | 2018-07-24 → 2026-08-26 | **4** | 4 |
| META | 311 | 36 | 2022-06-02 → 2026-08-26 | **2** | 2 |
| MSFT | 774 | 14 | 2014-06-09 → 2026-08-26 | **7** | 7 |
| NVDA | 729 | 6 | 2024-07-21 → 2026-08-26 | **1** | 1 |
| TSLA | 602 | 9 | 2021-01-01 → 2026-08-26 | **3** | 3 |

i.e. 97–99% of each `_live` file sits after 2026-03-25 (e.g. AAPL: 750/754 rows in 2026, essentially a
single 2026-08-26 snapshot plus 4 stray older rows). Against 3,283–4,638 price rows per ticker,
1–7 matching news rows cannot support a historical sentiment backtest, or even a meaningful
feature-coverage statistic.

## 5. Bugs / limitations found (no crash; nothing fixed — leader decides)

- **B1 — Weekend/calendar mapping (material).** `normalize_news_timestamps` shifts post-close news by
  +1 **calendar** day, not to the next **trading** day, and never rolls weekend news forward to Monday.
  In this sample: 15/100 articles published Sat/Sun ET, **13/100 rows land on a Sat/Sun `news_date`**,
  and 6/35 daily dates are weekend dates (2026-08-30, 09-05, 11-28, 12-05, 12-12, 12-13) with 13 articles
  that a left-join on trading days will silently drop (filled as neutral 0). A Friday-evening article
  would likewise map to Saturday instead of Monday (none occurred in this 100; the code guarantees it).
  The no-lookahead *direction* is safe (never same-day after close), but ~13% of live articles are lost
  at merge time. Fix direction: roll `news_date` forward to the next valid trading day
  (business-day calendar at minimum; exchange calendar ideally).
- **B2 — RSS `cuerpo` is HTML boilerplate.** 100/100 bodies are raw Google News anchor HTML
  (`<a href="https://news.google.com/rss/articles/…">…</a>`, mean 428 chars vs 89 for titles).
  Scoring therefore runs VADER/LM over link markup plus the headline repeated; signal is
  carried by titles. Not a crash — values are sane — but body text is not article text.
- **B3 — Output naming / overwrite semantics.** `--source rss` writes `news_<T>.csv` /
  `news_<T>_scored.csv` / `news_<T>_daily_sentiment.csv` and **overwrites** them each run
  (no append/dedupe accumulation; the `_live` NewsAPI path does merge-append, the RSS path does not).
  For forward collection the daily output must be archived externally per run, or coverage
  will only ever be the last ~100-article snapshot (31% of business days in §4, recency-skewed).
- **B4 — Minor:** close cutoff compares hour/minute only (seconds ignored); in-sample boundary
  behaviour (15:55 ET same-day, 16:19/16:24 ET next-day) matches the documented rule, so this is
  a precision note, not a defect. RSS query `"AAPL stock"` has no ticker filter (2/100 off-topic titles).

## 6. Bottom line for the leader

1. **Live forward collection: usable now, as a daily step.** Fetch, VADER+LM scoring, daily aggregation
   and enrich-merge all work end-to-end with clean schemas and correct post-close handling.
   Before relying on it: fix B1 (weekend/trading-day roll) and adopt B3-aware archiving
   (snapshot `*_daily_sentiment.csv` per run and accumulate with dedupe by date/ticker).
   Expect each single RSS run to cover only recent days (~31% of business days over its 127-day
   reach, dense only in the last ~2 weeks) — forward coverage is built by repetition, not by one fetch.
2. **Historical backtest via live/RSS sentiment: still not viable — confirmed with evidence.**
   Fresh RSS has 0 overlap with the price span ending 2026-03-25, and every pre-existing
   `news_*_live.csv` file contributes only 1–7 in-span rows per ticker. Historical sentiment would
   require the GDELT/NewsAPI-history paths to actually deliver in-window articles at scale;
   that was out of scope for this smoke test and is not evidenced here.

*Artifacts from this test: `data/raw/news_AAPL.csv`, `data/raw/news_AAPL_scored.csv`,
`data/raw/news_AAPL_daily_sentiment.csv`, this report. Enrich test files live only in `/tmp/opencode/`.*
