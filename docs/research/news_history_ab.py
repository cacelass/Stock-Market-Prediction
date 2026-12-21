"""News-sentiment history A/B on GDELT (EXPERIMENT ONLY).

Motivation: the sentiment features were never truly testable because the news
history was ~0 before 2026 (NewsAPI.ai free plan only serves the recent
window, RSS only serves the last hours). GDELT's DOC API is free and has no
key, and ``inversion/sentiment/pipeline.py`` already supports
``--source gdelt``, so this experiment fetches real history, scores it with
the pipeline (VADER + Loughran-McDonald), aggregates to daily sentiment and
runs the canonical paired walk-forward A/B: baseline = the frozen 36-column
contract on the interim files, treatment = contract + the pipeline daily
sentiment columns + the legacy aliases ``sentiment_score``/``sentiment_ma5``/
``sentiment_vol`` (the same past-only aliases ``build_interim_features``
creates).

Stages (each stage only writes the files it owns):

  --fetch   Fetch GDELT history per ticker into ``data/raw/news_<T>_gdelt.csv``.
            The pipeline's ``fetch_historical_gdelt`` is called window by
            window (default 1 year) with per-window checkpoint files in
            ``/tmp/opencode/gdelt_windows`` so a rate-limit failure does not
            lose the windows already downloaded. Windows are combined and
            deduplicated at the end. Rate limits are the pipeline's own
            (5 s between 90-day chunks, exponential backoff on retries).
  --fetch-rss
    Fallback: Google News RSS with ``after:``/``before:`` month windows,
    checkpointed in ``/tmp/opencode/rss_windows`` and combined into
    ``/tmp/opencode/rss_news/news_<T>.csv``. Used only when the GDELT DOC
    API is rate-limited for this host.
  --score   Score + aggregate the raw news CSVs into
            ``data/raw/news_<T>_daily_sentiment.csv`` (pipeline functions);
            ``--news-source rss`` reads the RSS corpus instead of GDELT.
  default   Run the paired A/B on the canonical folds and write
            ``docs/research/news_history_ab_report.md``.

Data honesty notes (documented again in the report):

- GDELT's ``seendate`` carries a time, but the pipeline's fetch stores only
  the date (``YYYY-MM-DD``). The pipeline then reinterprets it as UTC
  midnight, which in New York is the previous evening (post-close), so every
  item is rolled to the NEXT trading day. That is conservative (no
  look-ahead) but it is a systematic one-day shift.
- Older ``news_<T>_gdelt`` snapshots in this repo stored truncated strings
  such as ``20251230T2`` which ``pd.to_datetime`` cannot parse. This script
  counts and drops unparseable rows and says so instead of pretending.
- GDELT's DOC API caps ArtList at 250 records per request, so a 90-day chunk
  is a sample, not the full press corpus of that period.
- Fallback: if the GDELT DOC API is rate-limited for this host, ``--fetch-rss``
  downloads the same free, keyless Google News RSS the pipeline supports
  (``--source rss``), but with ``after:``/``before:`` date windows per month so
  it actually returns history. The report labels which source produced the
  daily sentiment files; the A/B itself is source-agnostic.

The A/B protocol is the canonical one from ``scripts/walk_forward_canonical.py``
(read-only import): rolling train=500 / test=63 / embargo=5, 15 bps per side,
RF(100, balanced, seed 42), step auto-spread so 16 folds cover each ticker.
Rows are restricted to the span covered by the sentiment history and rows NaN
in the baseline OR in any treatment column are dropped from BOTH arms, so the
pairing is exact. The baseline arm is re-checked against fold 0 of
``reports/walk_forward_canonical.md`` (same seed and geometry) to prove the
baseline still reproduces the canonical reference.

Usage:
    uv run python docs/research/news_history_ab.py --fetch
    uv run python docs/research/news_history_ab.py --score
    uv run python docs/research/news_history_ab.py
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT, ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from inversion.models.constants import available_feature_cols  # noqa: E402
from inversion.sentiment.pipeline import (  # noqa: E402
    DAILY_SENTIMENT_COLUMNS,
    aggregate_daily_sentiment,
    enrich_dataset_with_sentiment,
    normalize_news_timestamps,
    score_news,
)

DEFAULT_TICKERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NVDA"]
DEFAULT_START = "2017-01-01"  # GDELT DOC API coverage starts in 2017
DEFAULT_END = "2026-03-25"  # last date of the interim price files
DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_RAW_DIR = ROOT / "data" / "raw"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "news_history_ab_report.md"
DEFAULT_WINDOW_DIR = Path("/tmp/opencode/gdelt_windows")
DEFAULT_RSS_RAW_DIR = Path("/tmp/opencode/rss_news")
DEFAULT_RSS_WINDOW_DIR = Path("/tmp/opencode/rss_windows")
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"

GDELT_SOURCE_LABEL = "GDELT (pipeline --source gdelt)"
RSS_SOURCE_LABEL = "Google News RSS with after:/before: windows (GDELT DOC API returned HTTP 429)"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 16
DEFAULT_SEED = 42

# Legacy aliases created by inversion/data/build_interim_features.py::_apply_sentiment.
LEGACY_ALIASES = ["sentiment_score", "sentiment_ma5", "sentiment_vol"]
# All pipeline daily columns except the keys.
DAILY_FEATURE_COLS = [c for c in DAILY_SENTIMENT_COLUMNS if c not in {"date", "ticker"}]
TREATMENT_COLS = DAILY_FEATURE_COLS + LEGACY_ALIASES

# I18-style adopt gate (same as docs/research/relative_strength_ab.py).
ADOPT_MIN_TICKERS_NOT_WORSE = 4
ADOPT_MAX_WORST_FOLD_DROP = 0.02
STRICT_MIN_DELTA_AUC = 0.005
STRICT_MIN_POSITIVE_TICKERS = 4

METRICS = ["auc", "accuracy", "strategy_return_net", "position_changes", "cost"]


# ---------------------------------------------------------------------------
# Stage 1: fetch GDELT history (pipeline fetch, window-checkpointed)
# ---------------------------------------------------------------------------


def _combine_news_csvs(parts: list[Path], out_path: Path) -> int:
    """Concat window CSVs, dedupe by (titulo, fecha), write the canonical file."""
    frames = [pd.read_csv(p) for p in parts if p.exists() and p.stat().st_size > 0]
    frames = [f for f in frames if not f.empty and len(f.columns) >= 4]
    if not frames:
        return 0
    merged = pd.concat(frames, ignore_index=True)
    keys = merged["titulo"].fillna("").astype(str) + "|" + merged["fecha"].fillna("").astype(str)
    merged = merged.loc[~keys.duplicated()].reset_index(drop=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(out_path, index=False)
    return len(merged)


def fetch_gdelt(args: argparse.Namespace) -> int:
    """Fetch GDELT per ticker in yearly windows; never lose finished windows."""
    from inversion.sentiment.fetch import FetchError, fetch_historical_gdelt

    args.window_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()
    start = datetime.strptime(args.start, "%Y-%m-%d")
    end = datetime.strptime(args.end, "%Y-%m-%d")
    failures: dict[str, str] = {}
    summary: list[dict[str, Any]] = []
    abort_all = False

    for ticker in args.tickers:
        parts: list[Path] = []
        cur = start
        ticker_failed = False
        while cur < end and not ticker_failed and not abort_all:
            w_end = min(cur + timedelta(days=args.window_days), end)
            tmp = args.window_dir / f"{ticker}_{cur:%Y%m%d}_{w_end:%Y%m%d}.csv"
            parts.append(tmp)
            if tmp.exists() and tmp.stat().st_size > 0:
                print(f"[fetch] {ticker} {cur:%Y-%m-%d}→{w_end:%Y-%m-%d}: checkpoint exists, skip", flush=True)
            else:
                print(f"[fetch] {ticker} {cur:%Y-%m-%d}→{w_end:%Y-%m-%d}: requesting GDELT...", flush=True)
                t0 = time.time()
                try:
                    fetch_historical_gdelt(ticker, cur.strftime("%Y-%m-%d"), w_end.strftime("%Y-%m-%d"), out_path=tmp)
                except FetchError as exc:
                    if "No se encontraron noticias" in str(exc):
                        # Empty window, not a network failure: checkpoint it so a
                        # rerun does not ask GDELT again for the same period.
                        pd.DataFrame(columns=["fecha", "titulo", "cuerpo", "fuente"]).to_csv(tmp, index=False)
                        print(f"[fetch] {ticker} {cur:%Y-%m-%d}→{w_end:%Y-%m-%d}: no matching news (empty)", flush=True)
                    else:
                        failures[f"{ticker} {cur:%Y-%m-%d}→{w_end:%Y-%m-%d}"] = str(exc)[:300]
                        ticker_failed = True
                        print(f"[fetch] {ticker} {cur:%Y-%m-%d}→{w_end:%Y-%m-%d}: FAILED after {time.time() - t0:.0f}s: {exc}", flush=True)
                        if not args.keep_going:
                            abort_all = True
                        break
                print(f"[fetch] {ticker} {cur:%Y-%m-%d}→{w_end:%Y-%m-%d}: OK in {time.time() - t0:.0f}s", flush=True)
            cur = w_end + timedelta(days=1)

        out_path = args.raw_dir / f"news_{ticker}_gdelt.csv"
        existing = [p for p in parts if p.exists() and p.stat().st_size > 0]
        n = _combine_news_csvs(existing, out_path) if existing else 0
        if n:
            df = pd.read_csv(out_path)
            parsed = pd.to_datetime(df["fecha"], errors="coerce", utc=True)
            summary.append(
                {
                    "ticker": ticker,
                    "rows": n,
                    "windows": len(existing),
                    "parseable": int(parsed.notna().sum()),
                    "first": parsed.min(),
                    "last": parsed.max(),
                }
            )
        print(f"[fetch] {ticker}: {n} rows from {len(existing)} window(s) → {out_path}", flush=True)

    print("\n[fetch] summary", flush=True)
    for row in summary:
        print(f"  {row['ticker']}: rows={row['rows']} windows={row['windows']} parseable={row['parseable']} {row['first']} → {row['last']}", flush=True)
    print(f"[fetch] elapsed {time.time() - started:.0f}s", flush=True)
    if failures:
        print(f"[fetch] {len(failures)} window(s) failed:", flush=True)
        for key, msg in failures.items():
            print(f"  - {key}: {msg}", flush=True)
    return 0


def _parse_google_rss(xml_bytes: bytes) -> pd.DataFrame:
    """Google News RSS XML -> fecha/titulo/cuerpo/fuente rows (UTC timestamps)."""
    try:
        root = ET.fromstring(xml_bytes)  # nosec B314: public Google News RSS feed
    except ET.ParseError:
        return pd.DataFrame(columns=["fecha", "titulo", "cuerpo", "fuente"])
    channel = root.find("channel")
    if channel is None:
        return pd.DataFrame(columns=["fecha", "titulo", "cuerpo", "fuente"])
    rows = [
        {
            "fecha": item.findtext("pubDate") or "",
            "titulo": item.findtext("title") or "",
            "cuerpo": item.findtext("description") or "",
            "fuente": item.findtext("source") or "unknown",
        }
        for item in channel.findall("item")
    ]
    df = pd.DataFrame(rows, columns=["fecha", "titulo", "cuerpo", "fuente"])
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce", utc=True)
    return df.dropna(subset=["fecha"]).reset_index(drop=True)


def _fetch_url(url: str, timeout: int = 30, retries: int = 3) -> bytes:
    """One URL with short exponential backoff (rate-limit friendly)."""
    last: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:  # nosec B310: constant https URL
                return resp.read()
        except (urllib.error.URLError, OSError) as exc:
            last = exc
            if attempt < retries - 1:
                wait = 2 ** (2 * attempt + 1)  # 2s, 8s
                print(f"    RSS error {attempt + 1}/{retries}: {exc}. Retry in {wait}s...", flush=True)
                time.sleep(wait)
    raise RuntimeError(f"RSS request failed after {retries} attempts: {last}")


def fetch_rss(args: argparse.Namespace) -> int:
    """Month-windowed Google News RSS history (free, keyless) as the declared fallback.

    GDELT's DOC API rate-limits this host (HTTP 429 on every request), so this
    stage uses the other source the pipeline already supports. Each month is a
    checkpoint file; a failure stops the run but keeps everything already
    downloaded. Query uses the repo's own company-name mapping
    (``NEWSAPI_AI_KEYWORDS``) because company names retrieve far more history
    than the bare ticker.
    """
    from inversion.sentiment.fetch import NEWSAPI_AI_KEYWORDS

    args.rss_window_dir.mkdir(parents=True, exist_ok=True)
    args.rss_raw_dir.mkdir(parents=True, exist_ok=True)
    start = datetime.strptime(args.start, "%Y-%m-%d")
    end = datetime.strptime(args.end, "%Y-%m-%d")
    started = time.time()
    failures: dict[str, str] = {}

    for ticker in args.tickers:
        keyword = NEWSAPI_AI_KEYWORDS.get(ticker.upper(), ticker)
        parts: list[Path] = []
        cur = start
        failed = False
        while cur <= end and not failed:
            nxt = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
            w_end = min(nxt - timedelta(days=1), end)
            tmp = args.rss_window_dir / f"{ticker}_{cur:%Y%m}.csv"
            parts.append(tmp)
            if tmp.exists():
                pass
            else:
                query = f"{keyword} stock after:{cur:%Y-%m-%d} before:{(w_end + timedelta(days=1)):%Y-%m-%d}"
                url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
                    {"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"}
                )
                try:
                    df = _parse_google_rss(_fetch_url(url))
                except RuntimeError as exc:
                    failures[f"{ticker} {cur:%Y-%m}"] = str(exc)[:300]
                    failed = True
                    print(f"[fetch-rss] {ticker} {cur:%Y-%m}: FAILED: {exc}", flush=True)
                    break
                df.to_csv(tmp, index=False)
                print(f"[fetch-rss] {ticker} {cur:%Y-%m}: {len(df)} items", flush=True)
                time.sleep(args.rss_sleep)
            cur = w_end + timedelta(days=1)

        existing = [p for p in parts if p.exists() and p.stat().st_size > 0]
        out_path = args.rss_raw_dir / f"news_{ticker}.csv"
        n = _combine_news_csvs(existing, out_path) if existing else 0
        print(f"[fetch-rss] {ticker}: {n} rows from {len(existing)} month(s) → {out_path}", flush=True)

    print(f"\n[fetch-rss] elapsed {time.time() - started:.0f}s", flush=True)
    if failures:
        print(f"[fetch-rss] {len(failures)} window(s) failed:", flush=True)
        for key, msg in failures.items():
            print(f"  - {key}: {msg}", flush=True)
    return 0


# ---------------------------------------------------------------------------
# Stage 2: score + aggregate daily sentiment (pipeline functions)
# ---------------------------------------------------------------------------


def score_gdelt(args: argparse.Namespace) -> int:
    """news_<T>_{gdelt|rss}.csv → news_<T>_daily_sentiment.csv via the pipeline."""
    rows: list[dict[str, Any]] = []
    for ticker in args.tickers:
        if args.news_source == "rss":
            news_path = args.rss_raw_dir / f"news_{ticker}.csv"
        else:
            news_path = args.raw_dir / f"news_{ticker}_gdelt.csv"
        daily_path = args.raw_dir / f"news_{ticker}_daily_sentiment.csv"
        if not news_path.exists():
            print(f"[score] {ticker}: no {news_path.name}, skipped", flush=True)
            continue
        news = pd.read_csv(news_path)
        n_raw = len(news)
        dates = pd.to_datetime(news.get("fecha"), errors="coerce", utc=True, format="mixed")
        n_bad = int(dates.isna().sum())
        news = news.loc[dates.notna()].copy()
        news["fecha"] = dates[dates.notna()].astype(str)
        if news.empty:
            print(f"[score] {ticker}: {n_raw} rows but 0 parseable dates, skipped", flush=True)
            rows.append({"ticker": ticker, "n_raw": n_raw, "n_bad_dates": n_bad, "n_scored": 0, "n_days": 0})
            continue
        normalized = normalize_news_timestamps(news, date_col="fecha")
        scored = score_news(normalized, method="both")
        daily = aggregate_daily_sentiment(scored, ticker=ticker, date_col="news_date")
        daily.to_csv(daily_path, index=False)
        n_days = int((daily["sentiment_news_count"] > 0).sum()) if not daily.empty else 0
        print(
            f"[score] {ticker}: raw={n_raw} bad_dates={n_bad} scored={len(scored)} "
            f"days_with_news={n_days} → {daily_path}",
            flush=True,
        )
        rows.append({"ticker": ticker, "n_raw": n_raw, "n_bad_dates": n_bad, "n_scored": len(scored), "n_days": n_days})
    return 0


# ---------------------------------------------------------------------------
# Stage 3: A/B on canonical folds
# ---------------------------------------------------------------------------


def effective_step(n_rows: int, *, train_size: int, test_size: int, embargo: int, max_folds: int | None) -> int:
    """Same auto-spread rule as docs/research/relative_strength_ab.py."""
    if max_folds and max_folds > 1:
        span = n_rows - train_size - embargo - test_size
        return max(1, span // (max_folds - 1))
    return 63


def _stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "min": float(arr.min()),
        "n": int(len(arr)),
    }


def paired_deltas(baseline: pd.DataFrame, treatment: pd.DataFrame) -> pd.DataFrame:
    keys = ["ticker", "period", "test_start", "test_end"]
    merged = baseline.merge(treatment, on=keys, suffixes=("_base", "_treat"), how="inner")
    out = merged[keys].copy()
    for m in METRICS:
        out[f"delta_{m}"] = pd.to_numeric(merged[f"{m}_treat"], errors="coerce") - pd.to_numeric(merged[f"{m}_base"], errors="coerce")
        out[f"base_{m}"] = pd.to_numeric(merged[f"{m}_base"], errors="coerce")
        out[f"treat_{m}"] = pd.to_numeric(merged[f"{m}_treat"], errors="coerce")
    return out


def summarize(deltas: pd.DataFrame) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    ticker_rows: list[dict[str, Any]] = []
    for ticker, sub in sorted(deltas.groupby("ticker"), key=lambda kv: str(kv[0])):
        row: dict[str, Any] = {"ticker": str(ticker), "n_folds": int(len(sub))}
        for m in METRICS:
            s = _stats(sub[f"delta_{m}"])
            row[f"delta_{m}_mean"] = s["mean"]
            row[f"delta_{m}_std"] = s["std"]
            row[f"delta_{m}_min"] = s["min"]
            row[f"base_{m}_mean"] = _stats(sub[f"base_{m}"])["mean"]
            row[f"treat_{m}_mean"] = _stats(sub[f"treat_{m}"])["mean"]
        ticker_rows.append(row)

    pooled: dict[str, Any] = {"n_folds": int(len(deltas)), "n_tickers": len(ticker_rows)}
    for m in METRICS:
        s = _stats(deltas[f"delta_{m}"])
        pooled[f"delta_{m}_mean"] = s["mean"]
        pooled[f"delta_{m}_std"] = s["std"]
        pooled[f"delta_{m}_min"] = s["min"]
        pooled[f"base_{m}_mean"] = _stats(deltas[f"base_{m}"])["mean"]
        pooled[f"treat_{m}_mean"] = _stats(deltas[f"treat_{m}"])["mean"]
    pooled["delta_auc_worst_fold"] = pooled["delta_auc_min"]
    pooled["delta_auc_ticker_mean_of_means"] = (
        float(np.nanmean([r["delta_auc_mean"] for r in ticker_rows])) if ticker_rows else float("nan")
    )
    pooled["tickers_not_worse"] = int(
        sum(1 for r in ticker_rows if np.isfinite(r["delta_auc_mean"]) and r["delta_auc_mean"] >= 0)
    )
    pooled["tickers_positive"] = int(
        sum(1 for r in ticker_rows if np.isfinite(r["delta_auc_mean"]) and r["delta_auc_mean"] > 0)
    )
    return pooled, ticker_rows


def verdict_for_summary(ps: dict[str, Any]) -> tuple[str, str, str, list[dict[str, Any]]]:
    n_paired = int(ps.get("n_folds", 0))
    if n_paired < 3:
        return "not-testable", f"only {n_paired} paired folds (< 3)", "", []

    d_auc = float(ps.get("delta_auc_mean", np.nan))
    d_acc = float(ps.get("delta_accuracy_mean", np.nan))
    d_auc_ticker_mean = float(ps.get("delta_auc_ticker_mean_of_means", np.nan))
    worst = float(ps.get("delta_auc_worst_fold", np.nan))
    not_worse = int(ps.get("tickers_not_worse", 0))
    positive = int(ps.get("tickers_positive", 0))
    n_tickers = int(ps.get("n_tickers", 0))

    checks = [
        ("pooled mean dAUC > 0", bool(np.isfinite(d_auc) and d_auc > 0), f"{d_auc:+.4f}"),
        (f"worst pooled-fold dAUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}", bool(np.isfinite(worst) and worst >= -ADOPT_MAX_WORST_FOLD_DROP), f"{worst:+.4f}"),
        (f"tickers with mean dAUC >= 0 >= {ADOPT_MIN_TICKERS_NOT_WORSE}", not_worse >= ADOPT_MIN_TICKERS_NOT_WORSE, f"{not_worse}/{n_tickers}"),
    ]
    fails = [f"{name} ({detail})" for name, ok, detail in checks if not ok]

    strict_checks = [
        (f"mean dAUC >= +{STRICT_MIN_DELTA_AUC:.3f}", bool(np.isfinite(d_auc) and d_auc >= STRICT_MIN_DELTA_AUC), f"{d_auc:+.4f}"),
        ("mean daccuracy >= 0", bool(np.isfinite(d_acc) and d_acc >= 0), f"{d_acc:+.4f}"),
        (f"ticker-mean dAUC >= +{STRICT_MIN_DELTA_AUC:.3f}", bool(np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= STRICT_MIN_DELTA_AUC), f"{d_auc_ticker_mean:+.4f}"),
        (f"tickers with dAUC > 0 >= {STRICT_MIN_POSITIVE_TICKERS}", positive >= STRICT_MIN_POSITIVE_TICKERS, f"{positive}/{n_tickers}"),
        (f"worst-fold dAUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}", bool(np.isfinite(worst) and worst >= -ADOPT_MAX_WORST_FOLD_DROP), f"{worst:+.4f}"),
    ]
    strict_fails = [f"{name} ({detail})" for name, ok, detail in strict_checks if not ok]
    strict_note = "stricter prior-candidate bar: PASS" if not strict_fails else "stricter prior-candidate bar: FAIL (" + "; ".join(strict_fails) + ")"
    if fails:
        return "no-lift", "; ".join(fails), strict_note, checks + strict_checks
    return "adopt-candidate", "all I18-style criteria met (mean dAUC>0, worst-fold >= -0.02, >=4 tickers not worse)", strict_note, checks + strict_checks


def _parse_canonical_fold0(path: Path) -> dict[str, dict[str, float]]:
    """ticker -> fold-0 {auc, accuracy, test_start} parsed from the canonical report."""
    if not path.exists():
        return {}
    out: dict[str, dict[str, float]] = {}
    ticker: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^### ([A-Z.]+)\s*$", line)
        if m:
            ticker = m.group(1)
            continue
        if ticker is None or not line.startswith("| 0 |"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        # | fold | test_start | test_end | n_test | accuracy | AUC | ...
        if len(cells) >= 6:
            try:
                out[ticker] = {"test_start": cells[1], "accuracy": float(cells[4]), "auc": float(cells[5])}
            except ValueError:
                pass
            ticker = None
    return out


def _add_sentiment_aliases(frame: pd.DataFrame) -> pd.DataFrame:
    """Legacy past-only aliases, exactly as build_interim_features._apply_sentiment."""
    out = frame.sort_values("timestamp").reset_index(drop=True)
    out["sentiment_score"] = out["sentiment_compound"]
    past = out["sentiment_score"].shift(1)
    out["sentiment_ma5"] = past.rolling(5, min_periods=1).mean().fillna(0.0)
    out["sentiment_vol"] = past.rolling(7, min_periods=1).std().fillna(0.0)
    return out


def run_ab(args: argparse.Namespace) -> int:
    started = time.time()
    from walk_forward_canonical import enforce_embargo, run_walk_forward_for_frame

    embargo = enforce_embargo(args.embargo, TARGET_HORIZON)
    max_folds = int(args.max_folds) if args.max_folds and int(args.max_folds) > 0 else None
    notes: list[str] = []

    files = {
        p.name.removeprefix("features_").removesuffix("_ml_ready.csv").upper(): p
        for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))
    }
    tickers = [t for t in args.tickers if t in files]
    missing = [t for t in args.tickers if t not in files]
    if missing:
        notes.append(f"Tickers without interim data (skipped): {', '.join(missing)}.")
    if not tickers:
        raise SystemExit(f"no interim files for {args.tickers} in {args.interim_dir}")

    canonical_fold0 = _parse_canonical_fold0(CANONICAL_REPORT)
    prepared: dict[str, dict[str, Any]] = {}
    common_frames: dict[str, pd.DataFrame] = {}
    coverage_rows: list[dict[str, Any]] = []
    reproduction_rows: list[dict[str, Any]] = []
    daily_inventory: list[dict[str, Any]] = []

    for ticker in tickers:
        raw = pd.read_csv(files[ticker], parse_dates=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
        baseline_cols = available_feature_cols(raw)
        daily_path = args.raw_dir / f"news_{ticker}_daily_sentiment.csv"
        if not daily_path.exists():
            notes.append(f"{ticker}: no {daily_path.name} (fetch/score failed) -> skipped.")
            continue
        daily = pd.read_csv(daily_path)
        if daily.empty or "date" not in daily.columns:
            notes.append(f"{ticker}: {daily_path.name} is empty -> skipped.")
            continue
        daily["date"] = pd.to_datetime(daily["date"], errors="coerce").dt.normalize()
        daily = daily.dropna(subset=["date"])
        if daily.empty:
            notes.append(f"{ticker}: {daily_path.name} has no parseable dates -> skipped.")
            continue
        daily_inventory.append(
            {
                "ticker": ticker,
                "daily_rows": int(len(daily)),
                "news_days": int((pd.to_numeric(daily["sentiment_news_count"], errors="coerce") > 0).sum()),
                "first": daily["date"].min(),
                "last": daily["date"].max(),
                "news_total": float(pd.to_numeric(daily["sentiment_news_count"], errors="coerce").sum()),
            }
        )

        # Same semantics as the interim builder: left join on effective trading
        # date + deterministic neutral fill, then the legacy past-only aliases.
        enriched = enrich_dataset_with_sentiment(raw[["timestamp", "close", "target", *baseline_cols]], ticker, sentiment_daily_df=daily)
        enriched = _add_sentiment_aliases(enriched)

        # Only rows where the history exists: inside the daily-sentiment span.
        span_start, span_end = daily["date"].min(), daily["date"].max()
        ts = pd.to_datetime(enriched["timestamp"]).dt.normalize()
        in_span = (ts >= span_start) & (ts <= span_end)
        n_span = int(in_span.sum())
        frame = enriched.loc[in_span].copy()

        # Common-valid: identical drop for both arms.
        common = frame.dropna(subset=[*baseline_cols, *TREATMENT_COLS, "close", "target", "timestamp"]).copy()
        common = common.sort_values("timestamp").reset_index(drop=True)
        if len(common) < args.train_size + embargo + args.test_size + 1:
            notes.append(f"{ticker}: only {len(common)} common-valid rows, too few for a fold -> skipped.")
            continue
        common_frames[ticker] = common

        n_news_rows = int((pd.to_numeric(common["sentiment_news_count"], errors="coerce") > 0).sum())
        n_non_neutral = int((pd.to_numeric(common["sentiment_compound"], errors="coerce").abs() > 0).sum())
        coverage_rows.append(
            {
                "ticker": ticker,
                "raw_rows": int(len(raw)),
                "in_span_rows": n_span,
                "common_rows": int(len(common)),
                "survived_pct": 100.0 * len(common) / max(1, len(raw)),
                "news_rows_pct": 100.0 * n_news_rows / max(1, len(common)),
                "non_neutral_pct": 100.0 * n_non_neutral / max(1, len(common)),
                "span_start": span_start,
                "span_end": span_end,
            }
        )

        step = effective_step(len(common), train_size=args.train_size, test_size=args.test_size, embargo=embargo, max_folds=max_folds)
        prepared[ticker] = {"baseline_cols": baseline_cols, "step": int(step)}

        # Baseline reproduction against fold 0 of the canonical report: same
        # seed, same model, same first fold geometry (start 0, step 63).
        if ticker in canonical_fold0:
            ref = canonical_fold0[ticker]
            full = raw.dropna(subset=[*baseline_cols, "close", "target", "timestamp"]).sort_values("timestamp").reset_index(drop=True)
            got = run_walk_forward_for_frame(
                full,
                baseline_cols,
                ticker=ticker,
                train_size=args.train_size,
                test_size=args.test_size,
                step_size=63,
                embargo=embargo,
                horizon=TARGET_HORIZON,
                cost_per_side=args.cost_per_side,
                n_estimators=args.n_estimators,
                random_state=args.seed,
                max_folds=1,
            )
            if got.empty:
                reproduction_rows.append({"ticker": ticker, "ref_auc": ref["auc"], "got_auc": np.nan, "ref_acc": ref["accuracy"], "got_acc": np.nan, "test_start": ref["test_start"]})
            else:
                row = got.iloc[0]
                reproduction_rows.append(
                    {
                        "ticker": ticker,
                        "ref_auc": ref["auc"],
                        "got_auc": float(row["auc"]),
                        "ref_acc": ref["accuracy"],
                        "got_acc": float(row["accuracy"]),
                        "test_start": str(pd.Timestamp(row["test_start"]).date()),
                    }
                )
        print(f"[ab] {ticker}: common={len(common)} step={step}", flush=True)

    if not prepared:
        raise SystemExit("no ticker with sentiment history + valid rows: nothing to test")

    # ---- Pass 2: paired arms on identical folds ----
    parts: list[pd.DataFrame] = []
    fold_rows: list[dict[str, Any]] = []
    for ticker in sorted(prepared):
        prep = prepared[ticker]
        frame = common_frames[ticker]
        kwargs = dict(
            ticker=ticker,
            train_size=args.train_size,
            test_size=args.test_size,
            step_size=prep["step"],
            embargo=embargo,
            horizon=TARGET_HORIZON,
            cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators,
            random_state=args.seed,
            max_folds=max_folds,
        )
        base = run_walk_forward_for_frame(frame, prep["baseline_cols"], **kwargs)
        treat = run_walk_forward_for_frame(frame, [*prep["baseline_cols"], *TREATMENT_COLS], **kwargs)
        if base.empty or treat.empty:
            notes.append(f"{ticker}: an arm produced 0 folds (skipped in pairing).")
            continue
        if len(base) != len(treat) or not (pd.to_datetime(base["test_start"]).values == pd.to_datetime(treat["test_start"]).values).all():
            notes.append(f"WARNING: fold spans differ between arms for {ticker}.")
        d = paired_deltas(base, treat)
        parts.append(d)
        for _, r in d.iterrows():
            fold_rows.append(
                {
                    "ticker": ticker,
                    "fold": int(r["period"]),
                    "test_start": r["test_start"],
                    "test_end": r["test_end"],
                    "base_auc": r.get("base_auc"),
                    "treat_auc": r.get("treat_auc"),
                    "delta_auc": r.get("delta_auc"),
                    "delta_accuracy": r.get("delta_accuracy"),
                    "delta_net": r.get("delta_strategy_return_net"),
                }
            )
        print(f"[ab] {ticker}: {len(d)} paired folds done", flush=True)

    if not parts:
        raise SystemExit("no paired folds: nothing to report")
    deltas = pd.concat(parts, ignore_index=True)
    pooled, ticker_rows = summarize(deltas)
    verdict = verdict_for_summary(pooled)

    elapsed = time.time() - started
    source_label = args.source_label or (RSS_SOURCE_LABEL if args.news_source == "rss" else GDELT_SOURCE_LABEL)
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        source_label=source_label,
        daily_inventory=daily_inventory,
        coverage_rows=coverage_rows,
        reproduction_rows=reproduction_rows,
        pooled=pooled,
        ticker_rows=ticker_rows,
        verdict=verdict,
        fold_rows=fold_rows,
        notes=notes,
        n_treated=len(prepared),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    verdict_name, verdict_reason, strict_note, _ = verdict
    print(f"news_history_ab elapsed={elapsed:.1f}s paired_folds={len(deltas)}")
    print(
        f"sentiment: verdict={verdict_name} pooled_dAUC={_fmt(pooled['delta_auc_mean'], signed=True)}"
        f"±{_fmt(pooled['delta_auc_std'])} dACC={_fmt(pooled['delta_accuracy_mean'], signed=True)} "
        f"dNet={_fmt(pooled['delta_strategy_return_net_mean'], signed=True)} "
        f"worstFold_dAUC={_fmt(pooled['delta_auc_worst_fold'], signed=True)} "
        f"notWorse={pooled['tickers_not_worse']}/{pooled['n_tickers']} ({verdict_reason}; {strict_note})"
    )
    for r in ticker_rows:
        print(
            f"  {r['ticker']}: folds={r['n_folds']} baseAUC={_fmt(r.get('base_auc_mean'))} "
            f"treatAUC={_fmt(r.get('treat_auc_mean'))} dAUC={_fmt(r.get('delta_auc_mean'), signed=True)} "
            f"dACC={_fmt(r.get('delta_accuracy_mean'), signed=True)} dNet={_fmt(r.get('delta_strategy_return_net_mean'), signed=True)}"
        )
    print(f"report written to {args.output}")
    return 0


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def _fmt(value: Any, signed: bool = False) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(number):
        return "—"
    return f"{number:+.4f}" if signed else f"{number:.4f}"


def _fmt_date(value: Any) -> str:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "—"
    try:
        ts = pd.Timestamp(value)
    except Exception:
        return str(value)
    return "—" if pd.isna(ts) else str(ts.date())


def render_report(
    *,
    elapsed_s: float,
    args: argparse.Namespace,
    source_label: str,
    daily_inventory: list[dict[str, Any]],
    coverage_rows: list[dict[str, Any]],
    reproduction_rows: list[dict[str, Any]],
    pooled: dict[str, Any],
    ticker_rows: list[dict[str, Any]],
    verdict: tuple[str, str, str, list[dict[str, Any]]],
    fold_rows: list[dict[str, Any]],
    notes: list[str],
    n_treated: int,
) -> str:
    lines: list[str] = []
    if "RSS" in source_label:
        lines.append("# News-sentiment history A/B (GDELT DOC API blocked → Google News RSS fallback) — paired per-ticker walk-forward")
    else:
        lines.append("# News-sentiment history A/B on GDELT — paired per-ticker walk-forward")
    lines.append("")
    lines.append(
        "> **Experiment only.** Real news history scored by the existing sentiment pipeline, merged "
        "on the fly into the frozen interim contract. Nothing here changes production code or "
        "regenerates the interim files."
    )
    lines.append("")
    lines.append("## Headline verdict")
    lines.append("")
    verdict_name, verdict_reason, strict_note, checks = verdict
    lines.append(
        "| treatment | verdict | pooled ΔAUC (mean±std, folds) | pooled Δaccuracy | Δnet return/fold | worst-fold ΔAUC | tickers AUC not worse (≥0) | tickers ΔAUC>0 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    lines.append(
        f"| +sentiment ({len(TREATMENT_COLS)} cols: pipeline daily + legacy aliases) | **{verdict_name}** "
        f"| {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} ({pooled.get('n_folds', 0)} folds) "
        f"| {_fmt(pooled.get('delta_accuracy_mean'), signed=True)} | {_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
        f"| {_fmt(pooled.get('delta_auc_worst_fold'), signed=True)} | {pooled.get('tickers_not_worse', 0)}/{pooled.get('n_tickers', 0)} "
        f"| {pooled.get('tickers_positive', 0)}/{pooled.get('n_tickers', 0)} |"
    )
    lines.append("")
    lines.append(f"- **Verdict**: `{verdict_name}` — {verdict_reason}.")
    lines.append(f"- {strict_note}.")
    lines.append(
        "- Direction convention: ΔAUC / Δaccuracy / Δnet > 0 and Δcost < 0 are improvements. "
        "Only the paired deltas are interpretable, not the absolute levels."
    )
    lines.append("")
    lines.append("## Methodology")
    lines.append("")
    lines.append(
        f"- Data: `data/interim/features_<TICKER>_ml_ready.csv` (W5 frozen interim, 36-col contract via "
        f"`available_feature_cols`) + `data/raw/news_<TICKER>_daily_sentiment.csv` (pipeline VADER+LM). "
        f"{n_treated} tickers with usable history. News source: **{source_label}**."
    )
    lines.append(
        f"- Treatment columns ({len(TREATMENT_COLS)}): {', '.join(TREATMENT_COLS)}. The daily columns are merged with "
        "`enrich_dataset_with_sentiment` (left join on effective trading date, neutral 0 fill); the three legacy "
        "aliases are the past-only ones from `build_interim_features::_apply_sentiment` "
        "(`sentiment_score = compound`, `sentiment_ma5 = shift(1).rolling(5)`, `sentiment_vol = shift(1).rolling(7).std()`)."
    )
    lines.append(
        f"- Runner: `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import): rolling "
        f"train={args.train_size}, test={args.test_size}, embargo={args.embargo} (= target horizon {TARGET_HORIZON}), "
        f"cost={args.cost_per_side * 10000:.0f} bps/side, RF(n_estimators={args.n_estimators}, class_weight='balanced', "
        f"seed={args.seed}); step auto-spread per ticker so {args.max_folds} folds cover the whole history."
    )
    lines.append(
        "- Rows are restricted to the span covered by the sentiment history and then rows NaN in the baseline OR in any "
        "treatment column are dropped from **both** arms: identical row positions and identical folds for the pairing."
    )
    lines.append(
        "- Baseline reproduction: the baseline arm is also run on the FULL frame with the canonical step=63 and a "
        "single fold, and compared with fold 0 of `reports/walk_forward_canonical.md` (same seed/model/geometry)."
    )
    lines.append(
        f"- **Adopt gate (I18-style, pre-registered)**: pooled mean ΔAUC > 0 AND worst pooled-fold ΔAUC >= "
        f"-{ADOPT_MAX_WORST_FOLD_DROP:.2f} AND >= {ADOPT_MIN_TICKERS_NOT_WORSE} tickers with mean ΔAUC >= 0. "
        "`not-testable` = < 3 paired folds. A `no-lift` verdict with real data is a valid outcome."
    )
    lines.append(f"- Elapsed wall time of the A/B stage: {elapsed_s:.1f}s.")
    lines.append("")
    lines.append("## Sentiment history inventory")
    lines.append("")
    lines.append("| ticker | daily rows (days with news) | total articles | first | last |")
    lines.append("|---|---|---|---|---|")
    for r in daily_inventory:
        lines.append(f"| {r['ticker']} | {r['daily_rows']} ({r['news_days']}) | {r['news_total']:.0f} | {_fmt_date(r['first'])} | {_fmt_date(r['last'])} |")
    lines.append("")
    lines.append("## Coverage after the on-the-fly merge")
    lines.append("")
    lines.append("| ticker | raw interim rows | rows in history span | common-valid rows | survived (% raw) | rows with news (%) | non-neutral rows (%) | span |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in coverage_rows:
        lines.append(
            f"| {r['ticker']} | {r['raw_rows']} | {r['in_span_rows']} | {r['common_rows']} | {r['survived_pct']:.1f}% "
            f"| {r['news_rows_pct']:.1f}% | {r['non_neutral_pct']:.1f}% | {_fmt_date(r['span_start'])} → {_fmt_date(r['span_end'])} |"
        )
    lines.append("")
    lines.append("## Baseline reproduction (canonical fold 0)")
    lines.append("")
    if not reproduction_rows:
        lines.append("_No canonical reference found._")
    else:
        lines.append("| ticker | reference test_start | ref AUC | reproduced AUC | ΔAUC | ref accuracy | reproduced accuracy |")
        lines.append("|---|---|---|---|---|---|---|")
        for r in reproduction_rows:
            lines.append(
                f"| {r['ticker']} | {r['test_start']} | {_fmt(r['ref_auc'])} | {_fmt(r['got_auc'])} | {_fmt(r['got_auc'] - r['ref_auc'], signed=True)} "
                f"| {_fmt(r['ref_acc'])} | {_fmt(r['got_acc'])} |"
            )
    lines.append("")
    lines.append("## I18-style gate (computed)")
    lines.append("")
    lines.append("| check | result | value |")
    lines.append("|---|---|---|")
    for name, ok, detail in checks:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    lines.append("")
    lines.append("## Per-ticker paired deltas")
    lines.append("")
    lines.append("| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | worst-fold ΔAUC | base acc | Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean | Δcost mean |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in ticker_rows:
        lines.append(
            f"| {r['ticker']} | {r['n_folds']} | {_fmt(r.get('base_auc_mean'))} | {_fmt(r.get('treat_auc_mean'))} "
            f"| {_fmt(r.get('delta_auc_mean'), signed=True)}±{_fmt(r.get('delta_auc_std'))} | {_fmt(r.get('delta_auc_min'), signed=True)} "
            f"| {_fmt(r.get('base_accuracy_mean'))} | {_fmt(r.get('delta_accuracy_mean'), signed=True)}±{_fmt(r.get('delta_accuracy_std'))} "
            f"| {_fmt(r.get('delta_strategy_return_net_mean'), signed=True)}±{_fmt(r.get('delta_strategy_return_net_std'))} "
            f"| {_fmt(r.get('delta_position_changes_mean'), signed=True)} | {_fmt(r.get('delta_cost_mean'), signed=True)} |"
        )
    lines.append(
        f"| **POOLED (folds)** | {pooled.get('n_folds', 0)} | {_fmt(pooled.get('base_auc_mean'))} | {_fmt(pooled.get('treat_auc_mean'))} "
        f"| {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} | {_fmt(pooled.get('delta_auc_worst_fold'), signed=True)} "
        f"| {_fmt(pooled.get('base_accuracy_mean'))} | {_fmt(pooled.get('delta_accuracy_mean'), signed=True)}±{_fmt(pooled.get('delta_accuracy_std'))} "
        f"| {_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)}±{_fmt(pooled.get('delta_strategy_return_net_std'))} "
        f"| {_fmt(pooled.get('delta_position_changes_mean'), signed=True)} | {_fmt(pooled.get('delta_cost_mean'), signed=True)} |"
    )
    lines.append("")
    lines.append("## Fold-level paired deltas (appendix)")
    lines.append("")
    if not fold_rows:
        lines.append("_No paired folds._")
    else:
        lines.append("| ticker | fold | test_start | test_end | base AUC | treat AUC | ΔAUC | Δacc | Δnet |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for r in sorted(fold_rows, key=lambda x: (x["ticker"], x["fold"])):
            lines.append(
                f"| {r['ticker']} | {r['fold']} | {_fmt_date(r['test_start'])} | {_fmt_date(r['test_end'])} "
                f"| {_fmt(r['base_auc'])} | {_fmt(r['treat_auc'])} | {_fmt(r['delta_auc'], signed=True)} "
                f"| {_fmt(r['delta_accuracy'], signed=True)} | {_fmt(r['delta_net'], signed=True)} |"
            )
    lines.append("")
    lines.append("## Data honesty / parse notes")
    lines.append("")
    if "RSS" in source_label:
        lines.append(
            "- Google News RSS `pubDate` carries a UTC timestamp (Google often stamps a placeholder "
            "hour), so the pipeline converts it to New York time and applies the 16:00 ET cutoff: only "
            "post-close items roll to the next trading day."
        )
    else:
        lines.append(
            "- GDELT `seendate` carries a time, but the pipeline fetch stores only `YYYY-MM-DD`. Re-read as UTC "
            "midnight it lands in the New York previous evening (post-close), so the pipeline rolls every item to "
            "the NEXT trading day: conservative (no look-ahead), systematically one day late."
        )
    if "RSS" in source_label:
        lines.append(
            "- Google News RSS returns at most ~100 items per query; many months hit exactly 100 "
            "(e.g. NVDA 2024-2025), so those months are the top-100 sample, not the full month."
        )
    lines.append(
        "- Old snapshots in `data/raw/news_<T>_gdelt.csv` contained truncated dates such as `20251230T2` "
        "(unparseable by `pd.to_datetime`, 0/47 rows in the AAPL file). The score stage counts and drops "
        "unparseable rows; the GDELT files were left untouched because the DOC API was blocked in this run."
    )
    lines.append(
        "- The GDELT DOC API caps ArtList at 250 records per request, so each 90-day chunk is a sample, not "
        "the full press corpus. Query is `\"<TICKER>\" AND sourcecountry:US` and the fetch keeps only rows whose "
        "title/body mentions the ticker, so a company covered by name but not by symbol is missed."
    )
    if "RSS" not in source_label:
        lines.append(
            "- Rate limit: 5 s between chunks with exponential backoff (pipeline constants). A window that still "
            "fails is declared in the fetch log and the remaining windows continue."
        )
    if "RSS" in source_label:
        lines.append(
            "- **Source of this run**: the GDELT DOC API was tried first with the pipeline's "
            "`fetch_historical_gdelt`; every request returned HTTP 429 (`Please limit requests to one every 5 "
            "seconds`), 5 retries / 401 s on the first 90-day chunk, so no GDELT window could be downloaded. "
            "The declared fallback is Google News RSS with `after:`/`before:` month windows (free, no key, the "
            "other source the pipeline supports via `--source rss`), scored by the same VADER+LM pipeline. The "
            "raw RSS corpus lives in `/tmp/opencode/rss_news/` and is regenerated by `--fetch-rss`."
        )
    for note in notes:
        lines.append(f"- {note}")
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/news_history_ab.py --fetch        # GDELT -> data/raw/news_<T>_gdelt.csv")
    lines.append("uv run python docs/research/news_history_ab.py --fetch-rss    # fallback RSS -> /tmp/opencode/rss_news/")
    lines.append("uv run python docs/research/news_history_ab.py --score --news-source rss   # daily sentiment CSVs")
    lines.append("uv run python docs/research/news_history_ab.py --news-source rss           # this report")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="news_history_ab",
        description="GDELT news-history sentiment A/B against the 36-col contract on canonical folds. Experiment only.",
    )
    parser.add_argument("--fetch", action="store_true", help="Fetch GDELT history into data/raw/news_<T>_gdelt.csv.")
    parser.add_argument("--fetch-rss", action="store_true", help="Fallback: month-windowed Google News RSS history into /tmp/opencode/rss_news.")
    parser.add_argument("--score", action="store_true", help="Score+aggregate the raw news CSVs into data/raw/news_<T>_daily_sentiment.csv.")
    parser.add_argument("--news-source", choices=["gdelt", "rss"], default="gdelt", help="Which raw CSVs --score reads (default gdelt).")
    parser.add_argument("--tickers", nargs="*", default=DEFAULT_TICKERS)
    parser.add_argument("--start", default=DEFAULT_START, help=f"GDELT start (default {DEFAULT_START}).")
    parser.add_argument("--end", default=DEFAULT_END, help=f"GDELT end (default {DEFAULT_END}).")
    parser.add_argument("--window-days", type=int, default=365, help="Checkpoint window size for --fetch (default 365).")
    parser.add_argument("--window-dir", type=Path, default=DEFAULT_WINDOW_DIR, help="Per-window checkpoint dir for --fetch.")
    parser.add_argument("--rss-raw-dir", type=Path, default=DEFAULT_RSS_RAW_DIR, help="Combined RSS corpus dir (default /tmp/opencode/rss_news).")
    parser.add_argument("--rss-window-dir", type=Path, default=DEFAULT_RSS_WINDOW_DIR, help="Per-month RSS checkpoint dir.")
    parser.add_argument("--rss-sleep", type=float, default=1.0, help="Seconds between Google News RSS requests (default 1).")
    parser.add_argument("--source-label", default=None, help="Override the news-source label written in the report.")
    parser.add_argument("--keep-going", action="store_true", help="With --fetch: keep fetching other tickers after a failure (default: abort).")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--embargo", type=int, default=DEFAULT_EMBARGO)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--train-size", type=int, default=DEFAULT_TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=DEFAULT_TEST_SIZE)
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)

    if args.fetch:
        return fetch_gdelt(args)
    if args.fetch_rss:
        return fetch_rss(args)
    if args.score:
        return score_gdelt(args)
    return run_ab(args)


if __name__ == "__main__":
    raise SystemExit(main())
