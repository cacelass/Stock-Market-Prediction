"""Universe-expansion long-horizon fundamentals A/B (EXPERIMENT ONLY).

Why this experiment
-------------------
The prior long-horizon A/B (``docs/research/long_horizon_fundamentals_ab.py``)
could not resolve a value premium: 7 tickers, row-block MDE 0.0138 (126d) and
0.0204 (252d) for dAUC, i.e. only effects several times the +0.005
materiality bar were detectable, and the observed dAUC (+0.0032 / -0.0044)
with block-bootstrap p=0.37 / 0.64 was inconclusive. Power scales roughly
with sqrt(n_tickers), so this script widens the point-in-time universe to
~50 S&P 100 names and re-runs the same long-horizon target/fold/money/
bootstrap protocol.

What is different from the prior run (stated, not hidden)
---------------------------------------------------------
- Universe: CURRENT S&P 100 constituents (Wikipedia) instead of 7 mega-cap
  tech names. Current constituents mean SURVIVORSHIP BIAS: firms that were
  in the index in 2010 and later failed or were dropped are absent, which
  biases hit rates and returns UPWARD. The paired A/B delta is less exposed
  than the levels, but this is not a survivorship-free universe and the
  report says so prominently.
- Features: the 36-column contract set only exists for the original 7
  tickers (interim files), so the expanded run uses a REDUCED technical set
  computable from daily closes alone (11 features, listed below) vs the same
  + EDGAR fundamentals. It is therefore NOT the same arm protocol as the
  prior report; it is the same target / fold geometry / money / bootstrap
  protocol on a wider but shallower feature set. Both facts are reported.

Data sources (free only, no money)
----------------------------------
- Constituents: https://en.wikipedia.org/wiki/S%26P_100, parsed with bs4
  (pandas.read_html needs lxml/html5lib and neither is installed here; no
  dependency is added for a single table).
- Prices: yfinance batch download of adjusted daily closes, 2010-2026.
- Fundamentals: SEC EDGAR XBRL company facts, same access policy as
  ``edgar_fundamentals_ab.py``: declared contact User-Agent, <= 10 req/s,
  on-disk JSON cache, one CSV per ticker.

Replicated, not imported
------------------------
The SEC fetch, point-in-time alignment and the long-horizon analysis helpers
are replicated from ``docs/research/edgar_fundamentals_ab.py`` and
``docs/research/long_horizon_fundamentals_ab.py``. Both are read-only here and
neither is edited; the replication is deliberate so that this script runs
standalone and the two experiments can be compared by inspection.

Outputs (owned by this experiment)
----------------------------------
- ``data/raw/prices_universe.csv``  consolidated daily closes
- ``data/raw/edgar_<T>.csv``         NEW tickers only (the original 7 are reused, never overwritten)
- ``docs/research/universe_expansion_ab_report.md``

Usage:
    uv run python docs/research/universe_expansion_ab.py --fetch   # prices + EDGAR, then the A/B
    uv run python docs/research/universe_expansion_ab.py           # cached data, run the A/B
"""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import time
import urllib.request
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
RESEARCH_DIR = ROOT / "docs" / "research"
OUTPUT = RESEARCH_DIR / "universe_expansion_ab_report.md"
PRICES_PATH = RAW_DIR / "prices_universe.csv"
PRIOR_REPORT = RESEARCH_DIR / "long_horizon_fundamentals_ab_report.md"
DEFAULT_CACHE_DIR = (Path("/tmp/opencode") if Path("/tmp/opencode").is_dir() else Path(tempfile.gettempdir())) / "edgar_cache_universe"

WIKI_SP100_URL = "https://en.wikipedia.org/wiki/S%26P_100"
USER_AGENT = "Stock-Market-Prediction research opencode-iceman@cancelas.dev"
PRICE_START = "2010-01-01"
PRICE_END = "2027-01-01"  # exclusive for yfinance
UNIVERSE_CAP = 50

# The 7 tickers of the prior experiment: their data/raw/edgar_*.csv is reused,
# never overwritten (owned-file rule).
PRIOR_TICKERS = ("AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA")

# ---- Protocol constants: identical to long_horizon_fundamentals_ab.py ----
TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
N_ESTIMATORS = 100
SEED = 42
N_BOOT = 2000
COST_ROUND_TRIP = 0.0015  # 15 bps round-trip, charged on 0->1 entries
ARM_HORIZONS = {"126": 126, "252": 252}
DEFAULT_ARMS = "126,252"

# Pre-stated bar for THIS experiment (stated before the run, in the task):
# the value hypothesis clears it iff dAUC >= +0.005 AND one-sided p < 0.10.
BAR_DELTA_AUC = 0.005
BAR_P = 0.10

METRICS = ["auc", "accuracy", "balanced_accuracy", "strategy_return_net", "strategy_return_gross", "timing_alpha"]

# Reduced technical feature set: only daily closes, all past-only.
TECH_COLS = [
    "ret_1",
    "ret_5",
    "ret_21",
    "ret_63",
    "ret_126",
    "vol_21",
    "vol_63",
    "rsi_14",
    "ma50_ratio",
    "ma200_ratio",
    "drawdown_252",
]

# ---- EDGAR constants replicated from edgar_fundamentals_ab.py ----
SEC_COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SEC_MIN_INTERVAL_S = 0.2  # <= 10 requests/s

CONCEPT_ALIASES: dict[str, tuple[tuple[str, str], ...]] = {
    "revenue": (
        ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
        ("us-gaap", "Revenues"),
        ("us-gaap", "SalesRevenueNet"),
    ),
    "net_income": (
        ("us-gaap", "NetIncomeLoss"),
        ("us-gaap", "ProfitLoss"),
    ),
    "eps_diluted": (
        ("us-gaap", "EarningsPerShareDiluted"),
        ("us-gaap", "EarningsPerShareBasicAndDiluted"),
    ),
    "equity": (
        ("us-gaap", "StockholdersEquity"),
        ("us-gaap", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"),
    ),
    "assets": (("us-gaap", "Assets"),),
    "liabilities": (("us-gaap", "Liabilities"),),
    "shares": (
        ("us-gaap", "CommonStockSharesOutstanding"),
        ("dei", "EntityCommonStockSharesOutstanding"),
        ("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic"),
        ("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding"),
    ),
}
CONCEPTS = tuple(CONCEPT_ALIASES)
FLOW_CONCEPTS = ("revenue", "net_income", "eps_diluted")

FUND_RATIO_COLS = ["fund_earnings_yield", "fund_book_to_price", "fund_debt_ratio", "fund_net_margin", "fund_revenue_growth_yoy"]
FUND_FLAG_COL = "fund_available"
FUND_COLS = [*FUND_RATIO_COLS, FUND_FLAG_COL]

QUARTER_DAYS = (80, 100)
TTM_SPAN_DAYS = (250, 300)
YOY_DAYS = (350, 380)


# ---------------------------------------------------------------------------
# Universe: S&P 100 from Wikipedia (free)
# ---------------------------------------------------------------------------


def http_get(url: str, *, user_agent: str = USER_AGENT, timeout: int = 180) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed https URLs
        return response.read()


def parse_sp100(html: str) -> pd.DataFrame:
    """Symbol/Security table from the S&P 100 wiki page (bs4: lxml is not installed)."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for table in soup.find_all("table", class_="wikitable"):
        first_row = table.find("tr")
        if first_row is None:
            continue
        headers = [th.get_text(" ", strip=True) for th in first_row.find_all("th")]
        name_header = next((h for h in ("Security", "Name") if h in headers), None)
        if "Symbol" not in headers or name_header is None:
            continue
        sym_i, sec_i = headers.index("Symbol"), headers.index(name_header)
        rows = []
        for tr in table.find_all("tr")[1:]:
            cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(cells) <= max(sym_i, sec_i):
                continue
            rows.append({"symbol": cells[sym_i], "security": cells[sec_i]})
        frame = pd.DataFrame(rows)
        if not frame.empty:
            frame["ticker"] = frame["symbol"].str.upper().str.replace(".", "-", regex=False)
            return frame.drop_duplicates("ticker").sort_values("ticker").reset_index(drop=True)
    raise SystemExit(f"could not find the S&P 100 constituents table at {WIKI_SP100_URL}")


def select_universe(frame: pd.DataFrame, cap: int) -> pd.DataFrame:
    """Cap the universe by spreading the choice across the whole alphabetical list.

    Taking the first 50 alphabetically would concentrate the sample in A-G;
    evenly spaced indices cover the whole index (and therefore all sectors)
    while keeping the selection deterministic and independent of any result.
    """
    frame = frame.sort_values("ticker").reset_index(drop=True)
    if cap and len(frame) > cap:
        idx = np.unique(np.round(np.linspace(0, len(frame) - 1, cap)).astype(int))
        frame = frame.iloc[idx].reset_index(drop=True)
    return frame


# ---------------------------------------------------------------------------
# Prices: yfinance batch adjusted closes (free), checkpointed to one CSV
# ---------------------------------------------------------------------------


def _close_frame(data: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    if data is None or data.empty:
        return pd.DataFrame(columns=tickers)
    if isinstance(data.columns, pd.MultiIndex):
        close = data.xs("Close", axis=1, level=0) if "Close" in data.columns.get_level_values(0) else data["Close"]
        close.columns = [str(c) for c in close.columns]
    else:
        close = data[["Close"]].rename(columns={"Close": tickers[0]})
    close.index = pd.DatetimeIndex(close.index).tz_localize(None) if getattr(close.index, "tz", None) is not None else close.index
    close.index.name = "Date"
    return close.reindex(columns=tickers)


def fetch_prices(tickers: list[str], path: Path, *, refresh: bool) -> tuple[pd.DataFrame, list[str], list[str]]:
    """Batch download missing tickers, merge into the checkpointed wide close CSV."""
    import yfinance as yf

    existing = pd.DataFrame()
    if path.exists() and not refresh:
        existing = pd.read_csv(path, index_col=0, parse_dates=True)
    missing = [t for t in tickers if t not in existing.columns or existing[t].notna().sum() == 0]
    notes: list[str] = []
    failed: list[str] = []
    if missing:
        # A failed ticker may already be an all-NaN column from a previous run.
        existing = existing.drop(columns=[c for c in missing if c in existing.columns])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            data = yf.download(missing, start=PRICE_START, end=PRICE_END, auto_adjust=True, progress=False, threads=True)
        closes = _close_frame(data, missing)
        failed = [t for t in missing if t not in closes.columns or closes[t].notna().sum() == 0]
        closes = closes.drop(columns=failed, errors="ignore")
        existing = closes if existing.empty else existing.join(closes, how="outer")
        notes.append(f"downloaded {len(closes)}/{len(missing)} missing tickers in one batch")
    existing = existing.sort_index()
    path.parent.mkdir(parents=True, exist_ok=True)
    existing.to_csv(path)
    return existing, failed, notes


# ---------------------------------------------------------------------------
# EDGAR fetch: minimal helpers replicated from edgar_fundamentals_ab.py
# ---------------------------------------------------------------------------


def _get_json(url: str, *, cache_path: Path, refresh: bool = False, min_interval: float = SEC_MIN_INTERVAL_S) -> Any:
    """GET JSON with declared UA, polite spacing and an on-disk cache."""
    if cache_path.exists() and not refresh:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310 - fixed https SEC endpoints
        payload = response.read()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_bytes(payload)
    time.sleep(min_interval)
    return json.loads(payload)


def load_cik_map(tickers: list[str], cache_dir: Path) -> dict[str, dict[str, Any]]:
    payload = _get_json(SEC_COMPANY_TICKERS_URL, cache_path=cache_dir / "company_tickers.json")
    wanted = set(tickers)
    out: dict[str, dict[str, Any]] = {}
    for entry in payload.values():
        ticker = str(entry.get("ticker", "")).upper()
        if ticker in wanted and ticker not in out:
            out[ticker] = {"cik": int(entry["cik_str"]), "title": str(entry.get("title", ""))}
    return out


def load_companyfacts(ticker: str, cik: int, cache_dir: Path) -> dict[str, Any]:
    return _get_json(SEC_COMPANYFACTS_URL.format(cik=cik), cache_path=cache_dir / f"{ticker}_companyfacts.json")


def extract_facts(ticker: str, cik: int, facts_json: dict[str, Any]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    facts = facts_json.get("facts", {})
    for concept, aliases in CONCEPT_ALIASES.items():
        for priority, (taxonomy, tag) in enumerate(aliases):
            node = facts.get(taxonomy, {}).get(tag)
            if not node:
                continue
            for unit, entries in sorted(node.get("units", {}).items()):
                for entry in entries:
                    rows.append(
                        {
                            "ticker": ticker,
                            "cik": cik,
                            "record_type": "fact",
                            "concept": concept,
                            "taxonomy": taxonomy,
                            "tag": tag,
                            "alias_priority": priority,
                            "unit": unit,
                            "start": entry.get("start"),
                            "end": entry.get("end"),
                            "filed": entry.get("filed"),
                            "form": entry.get("form", ""),
                            "fy": str(entry.get("fy", "")),
                            "fp": str(entry.get("fp", "")),
                            "value": entry.get("val"),
                            "source": "sec_companyfacts",
                        }
                    )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    return frame.drop_duplicates(subset=["concept", "taxonomy", "tag", "unit", "start", "end", "filed", "value"]).reset_index(drop=True)


def split_rows(ticker: str, cik: int, splits: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for row in splits.itertuples(index=False):
        rows.append(
            {
                "ticker": ticker,
                "cik": cik,
                "record_type": "split",
                "concept": "split",
                "taxonomy": "",
                "tag": "stock_split",
                "alias_priority": 0,
                "unit": "ratio",
                "start": "",
                "end": pd.Timestamp(row.date).date().isoformat(),
                "filed": pd.Timestamp(row.date).date().isoformat(),
                "form": "",
                "fy": "",
                "fp": "",
                "value": float(row.ratio),
                "source": "yfinance",
            }
        )
    return pd.DataFrame(rows)


def fetch_splits_batch(tickers: list[str]) -> dict[str, pd.DataFrame]:
    """Split events for many tickers in ONE polite yfinance batch call.

    The prior script called ``yf.Ticker(t).splits`` once per ticker; a batch is
    politer to Yahoo and is the only adaptation of its fetch logic.
    """
    import yfinance as yf

    empty = pd.DataFrame(columns=["date", "ratio"])
    out = {t: empty.copy() for t in tickers}
    if not tickers:
        return out
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        data = yf.download(tickers, start="1990-01-01", end=PRICE_END, auto_adjust=True, actions=True, progress=False, threads=True)
    if data is None or data.empty:
        return out
    splits = data["Stock Splits"] if isinstance(data.columns, pd.MultiIndex) else data[["Stock Splits"]].rename(columns={"Stock Splits": tickers[0]})
    for ticker in tickers:
        if ticker not in splits.columns:
            continue
        series = splits[ticker].dropna()
        series = series[series != 0]
        if series.empty:
            continue
        index = pd.DatetimeIndex(series.index)
        if index.tz is not None:
            index = index.tz_localize(None)
        out[ticker] = pd.DataFrame({"date": index.normalize(), "ratio": series.to_numpy(dtype=float)}).sort_values("date").reset_index(drop=True)
    return out


def fetch_edgar_universe(
    tickers: list[str],
    *,
    cache_dir: Path,
    raw_dir: Path,
    max_consecutive_failures: int = 5,
) -> tuple[list[str], list[str], list[str]]:
    """Fetch companyfacts for tickers lacking a cached CSV; checkpoint after each.

    The original 7 CSV files are never overwritten (owned-file rule).
    Returns (fetched, skipped_existing, failures) with failures declared in the report.
    """
    cik_map = load_cik_map(tickers, cache_dir)
    missing_cik = [t for t in tickers if t not in cik_map]
    to_fetch = [t for t in tickers if t in cik_map and not (raw_dir / f"edgar_{t}.csv").exists()]
    reused = [t for t in tickers if (raw_dir / f"edgar_{t}.csv").exists()]
    splits = fetch_splits_batch(to_fetch) if to_fetch else {}
    fetched: list[str] = []
    failures: list[str] = [f"{t}: no CIK in SEC company_tickers.json" for t in missing_cik]
    consecutive = 0
    for ticker in to_fetch:
        if consecutive >= max_consecutive_failures:
            failures.append(f"stopped after {max_consecutive_failures} consecutive failures; {len(to_fetch) - len(fetched)} tickers not fetched")
            break
        try:
            cik = cik_map[ticker]["cik"]
            facts = extract_facts(ticker, cik, load_companyfacts(ticker, cik, cache_dir))
            split_frame = split_rows(ticker, cik, splits.get(ticker, pd.DataFrame(columns=["date", "ratio"])))
            frame = pd.concat([facts, split_frame], ignore_index=True) if not split_frame.empty else facts
            raw_dir.mkdir(parents=True, exist_ok=True)
            frame.to_csv(raw_dir / f"edgar_{ticker}.csv", index=False)
            fetched.append(ticker)
            consecutive = 0
        except Exception as exc:  # network/JSON errors are per-ticker, never fatal
            failures.append(f"{ticker}: {type(exc).__name__}: {exc}")
            consecutive += 1
        time.sleep(SEC_MIN_INTERVAL_S)
    return fetched, reused, failures


# ---------------------------------------------------------------------------
# Point-in-time fundamentals: replicated from edgar_fundamentals_ab.py
# ---------------------------------------------------------------------------


def load_raw(raw_dir: Path, ticker: str) -> pd.DataFrame:
    path = raw_dir / f"edgar_{ticker}.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, parse_dates=["start", "end", "filed"])


def split_factor(dates: pd.Series, splits: pd.DataFrame) -> np.ndarray:
    """Cumulative split ratio of every split AFTER each date (today basis = 1)."""
    factor = np.ones(len(dates), dtype=float)
    if splits.empty:
        return factor
    values = dates.to_numpy(dtype="datetime64[ns]")
    for row in splits.itertuples(index=False):
        cutoff = np.datetime64(pd.Timestamp(row.date).to_datetime64(), "ns")
        factor = factor * np.where(values < cutoff, float(row.ratio), 1.0)
    return factor


def prepare_facts(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Facts with effective dates and per-share values converted to the price split basis."""
    facts = raw[raw["record_type"] == "fact"].copy()
    splits = raw.loc[raw["record_type"] == "split", ["end", "value"]].rename(columns={"end": "date", "value": "ratio"})
    facts = facts.dropna(subset=["end", "filed"]).copy()
    facts["start"] = pd.to_datetime(facts["start"])
    facts["end"] = pd.to_datetime(facts["end"]).dt.normalize()
    facts["filed"] = pd.to_datetime(facts["filed"]).dt.normalize()
    facts["effective"] = facts["filed"] + pd.Timedelta(days=1)
    facts["duration"] = (facts["end"] - facts["start"]).dt.days
    facts["value"] = pd.to_numeric(facts["value"], errors="coerce")
    facts = facts.dropna(subset=["value"])
    factor = split_factor(facts["filed"], splits)
    adjusted = facts["value"].to_numpy(dtype=float).copy()
    is_eps = (facts["concept"] == "eps_diluted").to_numpy()
    is_shares = (facts["concept"] == "shares").to_numpy()
    adjusted = np.where(is_eps, adjusted / factor, adjusted)
    adjusted = np.where(is_shares, adjusted * factor, adjusted)
    facts["value_adj"] = adjusted
    return facts, splits


def flow_events(facts: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Quarter-table events (with Q4/YTD derivations) plus annual-value events."""
    frame = facts[["start", "end", "effective", "value_adj", "alias_priority"]].dropna(subset=["start"]).copy()
    frame["duration"] = (frame["end"] - frame["start"]).dt.days
    events: list[dict[str, Any]] = []
    direct = frame[(frame["duration"] >= QUARTER_DAYS[0]) & (frame["duration"] <= QUARTER_DAYS[1])]
    for row in direct.itertuples(index=False):
        events.append({"end": row.end, "effective": row.effective, "value": row.value_adj, "priority": int(row.alias_priority), "kind": "q_direct"})
    cumulative = frame[frame["duration"] >= 170]
    for _, group in cumulative.groupby("start"):
        for long_row in group.itertuples(index=False):
            known = group[(group["end"] < long_row.end) & (group["effective"] <= long_row.effective)]
            if known.empty:
                continue
            best_end = known["end"].max()
            short_row = known[known["end"] == best_end].sort_values("effective").iloc[-1]
            if QUARTER_DAYS[0] <= (long_row.end - best_end).days <= QUARTER_DAYS[1]:
                events.append(
                    {
                        "end": long_row.end,
                        "effective": long_row.effective,
                        "value": long_row.value_adj - short_row["value_adj"],
                        "priority": int(long_row.alias_priority) + 10,
                        "kind": "ytd_diff",
                    }
                )
    annual = frame[(frame["duration"] >= YOY_DAYS[0]) & (frame["duration"] <= 380)]
    annual_events = pd.DataFrame(
        {"end": annual["end"], "effective": annual["effective"], "value": annual["value_adj"], "priority": annual["alias_priority"] + 20, "kind": "annual"}
    )
    return pd.DataFrame(events), annual_events


def pit_flow_step(events: pd.DataFrame, annual_events: pd.DataFrame) -> pd.DataFrame:
    """Step series of TTM / latest quarter / YoY growth, each value known from its effective date."""
    frames = [f.assign(kind=f["kind"]) for f in (events, annual_events) if not f.empty]
    if not frames:
        return pd.DataFrame(columns=["effective", "ttm", "q", "yoy", "method", "n_q"])
    combined = pd.concat(frames, ignore_index=True)
    combined = combined.sort_values(["effective", "priority"], ascending=[True, False], kind="stable")
    quarter_state: dict[pd.Timestamp, float] = {}
    annual_state: dict[pd.Timestamp, float] = {}
    rows: list[dict[str, Any]] = []
    for effective, group in combined.groupby("effective", sort=True):
        for row in group.itertuples(index=False):
            if row.kind == "annual":
                annual_state[row.end] = row.value
            else:
                quarter_state[row.end] = row.value
        ends = sorted(quarter_state)
        ttm, method = float("nan"), ""
        if len(ends) >= 4:
            last4 = ends[-4:]
            if TTM_SPAN_DAYS[0] <= (last4[-1] - last4[0]).days <= TTM_SPAN_DAYS[1]:
                ttm, method = float(sum(quarter_state[e] for e in last4)), "sum4q"
        if not np.isfinite(ttm) and annual_state:
            ttm, method = float(annual_state[max(annual_state)]), "annual"
        if not np.isfinite(ttm) and ends:
            ttm, method = float(4.0 * quarter_state[ends[-1]]), "annualized_q"
        yoy = float("nan")
        if ends:
            latest = ends[-1]
            prior = [e for e in ends if YOY_DAYS[0] <= (latest - e).days <= YOY_DAYS[1]]
            if prior and quarter_state[prior[-1]] != 0:
                yoy = float(quarter_state[latest] / quarter_state[prior[-1]] - 1.0)
        rows.append({"effective": effective, "ttm": ttm, "q": quarter_state[ends[-1]] if ends else float("nan"), "yoy": yoy, "method": method, "n_q": len(ends)})
    return pd.DataFrame(rows)


def pit_instant_step(facts: pd.DataFrame) -> pd.DataFrame:
    """Step series of the latest filed balance-sheet value (as-of, forward filled)."""
    frame = facts[["end", "effective", "value_adj", "alias_priority", "duration"]].dropna(subset=["end"])
    if frame.empty:
        return pd.DataFrame(columns=["effective", "value"])
    frame = frame.sort_values(["effective", "alias_priority", "duration"], ascending=[True, False, False], kind="stable")
    state: dict[pd.Timestamp, float] = {}
    rows: list[dict[str, Any]] = []
    for effective, group in frame.groupby("effective", sort=True):
        for row in group.itertuples(index=False):
            state[row.end] = row.value_adj
        rows.append({"effective": effective, "value": state[max(state)]})
    return pd.DataFrame(rows)


def build_timeline(facts: pd.DataFrame) -> pd.DataFrame:
    """Union of every concept's effective dates, forward filled, one row per effective date."""
    steps: dict[str, pd.DataFrame] = {}
    for concept in CONCEPTS:
        sub = facts[facts["concept"] == concept]
        if sub.empty:
            continue
        if concept in FLOW_CONCEPTS:
            events, annual = flow_events(sub)
            step = pit_flow_step(events, annual)
            if step.empty:
                continue
            steps[f"{concept}_ttm"] = step[["effective", "ttm"]].rename(columns={"ttm": f"{concept}_ttm"})
            steps[f"{concept}_q"] = step[["effective", "q"]].rename(columns={"q": f"{concept}_q"})
            steps[f"{concept}_yoy"] = step[["effective", "yoy"]].rename(columns={"yoy": f"{concept}_yoy"})
        else:
            step = pit_instant_step(sub)
            if step.empty:
                continue
            steps[concept] = step.rename(columns={"value": concept})
    if not steps:
        return pd.DataFrame(columns=["effective"])
    index = pd.DatetimeIndex(sorted(set().union(*(set(frame["effective"]) for frame in steps.values()))))
    timeline = pd.DataFrame({"effective": index})
    for name, frame in steps.items():
        series = frame.drop_duplicates("effective", keep="last").set_index("effective")[name]
        timeline[name] = timeline["effective"].map(series)
    return timeline.sort_values("effective").ffill().reset_index(drop=True)


def add_fundamental_features(frame: pd.DataFrame, timeline: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Merge the as-of timeline into the trading frame (merge_asof, backward)."""
    df = frame.sort_values("timestamp").reset_index(drop=True).copy()
    if timeline.empty:
        for col in FUND_COLS:
            df[col] = 0.0
        return df, pd.DataFrame(index=df.index)

    merged = pd.merge_asof(df[["timestamp"]], timeline.sort_values("effective"), left_on="timestamp", right_on="effective", direction="backward")
    merged.index = df.index

    revenue_ttm = merged.get("revenue_ttm", pd.Series(np.nan, index=df.index))
    net_income_ttm = merged.get("net_income_ttm", pd.Series(np.nan, index=df.index))
    eps_ttm = merged.get("eps_diluted_ttm", pd.Series(np.nan, index=df.index))
    equity = merged.get("equity", pd.Series(np.nan, index=df.index))
    shares = merged.get("shares", pd.Series(np.nan, index=df.index))
    assets = merged.get("assets", pd.Series(np.nan, index=df.index))
    liabilities = merged.get("liabilities", pd.Series(np.nan, index=df.index))
    revenue_yoy = merged.get("revenue_yoy", pd.Series(np.nan, index=df.index))

    # Companies that never tag total liabilities (e.g. AMZN): Assets - Equity.
    liabilities = liabilities.where(liabilities.notna(), assets - equity)
    book_per_share = equity / shares.replace(0.0, np.nan)
    net_margin = net_income_ttm / revenue_ttm.replace(0.0, np.nan)
    debt_ratio = liabilities / assets.replace(0.0, np.nan)

    ratios = pd.DataFrame(
        {
            "fund_earnings_yield": eps_ttm / df["close"],
            "fund_book_to_price": book_per_share / df["close"],
            "fund_debt_ratio": debt_ratio,
            "fund_net_margin": net_margin,
            "fund_revenue_growth_yoy": revenue_yoy,
        }
    )
    df[FUND_RATIO_COLS] = ratios
    df[FUND_FLAG_COL] = ratios.notna().any(axis=1).astype(int)
    raw_ratios = ratios.copy()
    df[FUND_RATIO_COLS] = df[FUND_RATIO_COLS].fillna(0.0)
    return df, raw_ratios


# ---------------------------------------------------------------------------
# Per-ticker frame: prices -> technical features -> PIT fundamentals
# ---------------------------------------------------------------------------


def technical_features(px: pd.DataFrame) -> pd.DataFrame:
    """Fixed 11-feature reduced set, computable from daily closes alone, all past-only."""
    df = px.sort_values("timestamp").reset_index(drop=True).copy()
    close = df["close"]
    ret = close.pct_change()
    df["ret_1"] = ret
    for window in (5, 21, 63, 126):
        df[f"ret_{window}"] = close.pct_change(window)
    df["vol_21"] = ret.rolling(21).std()
    df["vol_63"] = ret.rolling(63).std()
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0.0, np.nan)
    df["rsi_14"] = 100.0 - 100.0 / (1.0 + rs)
    df["ma50_ratio"] = close / close.rolling(50).mean() - 1.0
    df["ma200_ratio"] = close / close.rolling(200).mean() - 1.0
    df["drawdown_252"] = close / close.rolling(252).max() - 1.0
    return df


def load_ticker_frame(ticker: str, prices: pd.DataFrame, raw_dir: Path) -> tuple[pd.DataFrame, int]:
    px = prices[[ticker]].rename(columns={ticker: "close"}).reset_index()
    px.columns = ["timestamp", "close"]
    px["timestamp"] = pd.to_datetime(px["timestamp"])
    px = px.dropna(subset=["close"]).reset_index(drop=True)
    px = technical_features(px)
    raw = load_raw(raw_dir, ticker)
    n_facts = int((raw["record_type"] == "fact").sum()) if not raw.empty else 0
    timeline = build_timeline(prepare_facts(raw)[0]) if not raw.empty else pd.DataFrame(columns=["effective"])
    frame, _ = add_fundamental_features(px, timeline)
    return frame, n_facts


def add_target(frame: pd.DataFrame, horizon: int) -> pd.DataFrame:
    df = frame.copy()
    df["fwd_ret"] = df["close"].shift(-horizon) / df["close"] - 1.0
    df["target_h"] = np.where(df["fwd_ret"].notna(), (df["fwd_ret"] > 0).astype(float), np.nan)
    return df


# ---------------------------------------------------------------------------
# Walk-forward: replicated from long_horizon_fundamentals_ab.py
# ---------------------------------------------------------------------------


def fold_starts(n_rows: int, *, train_size: int, test_size: int, embargo: int, step: int, max_folds: int | None) -> list[int]:
    starts: list[int] = []
    start = 0
    while start + train_size + embargo + test_size <= n_rows:
        starts.append(start)
        start += step
    return starts[:max_folds] if max_folds else starts


def change_rows(frame: pd.DataFrame, cols: list[str]) -> int:
    diff = frame[cols].fillna(-1e30).diff()
    return int(((diff != 0) & diff.notna()).any(axis=1).sum())


def run_walk_forward(
    frame: pd.DataFrame,
    feature_cols: list[str],
    *,
    ticker: str,
    arm: str,
    horizon: int,
    train_size: int,
    test_size: int,
    step_size: int,
    max_folds: int | None,
    cost_round_trip: float,
    n_estimators: int,
    seed: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One feature arm over the chronological folds of one ticker/target arm."""
    starts = fold_starts(len(frame), train_size=train_size, test_size=test_size, embargo=horizon, step=step_size, max_folds=max_folds)
    fund_cols = [c for c in FUND_RATIO_COLS if c in frame.columns]
    rows: list[dict[str, Any]] = []
    oos_parts: list[pd.DataFrame] = []
    for period, start in enumerate(starts):
        train = frame.iloc[start : start + train_size]
        test_start = start + train_size + horizon
        test = frame.iloc[test_start : test_start + test_size]
        y_train = train["target_h"].to_numpy(dtype=int)
        y_test = test["target_h"].to_numpy(dtype=int)
        model = RandomForestClassifier(
            n_estimators=int(n_estimators),
            class_weight="balanced",
            random_state=int(seed),
            n_jobs=1,
        )
        model.fit(train[feature_cols], y_train)
        proba = model.predict_proba(test[feature_cols])
        positive = list(model.classes_).index(1) if 1 in model.classes_ else proba.shape[1] - 1
        proba_pos = proba[:, positive]
        preds = (proba_pos >= 0.5).astype(float)
        auc = float(roc_auc_score(y_test, proba_pos)) if len(np.unique(y_test)) > 1 else float("nan")
        returns = test["fwd_ret"].to_numpy(dtype=float)
        entries = np.maximum(0.0, np.diff(preds, prepend=0.0))
        gross = float(np.mean(preds * returns))
        cost = float(cost_round_trip * np.mean(entries))
        exposure = float(preds.mean())
        alpha_rows = (preds - exposure) * returns - cost_round_trip * entries
        tn, fp = int(np.sum((preds == 0) & (y_test == 1))), int(np.sum((preds == 1) & (y_test == 0)))
        tp, fn = int(np.sum((preds == 1) & (y_test == 1))), int(np.sum((preds == 0) & (y_test == 0)))
        tpr = tp / (tp + fn) if (tp + fn) else float("nan")
        tnr = tn / (tn + fp) if (tn + fp) else float("nan")
        rows.append(
            {
                "ticker": ticker,
                "arm": arm,
                "period": period,
                "test_start": test["timestamp"].iloc[0],
                "test_end": test["timestamp"].iloc[-1],
                "n_test": int(len(test)),
                "test_fund_rows": int(test[FUND_FLAG_COL].sum()),
                "train_fund_changes": change_rows(train, fund_cols),
                "base_rate": float(y_test.mean()),
                "auc": auc,
                "accuracy": float(np.mean(preds == y_test)),
                "balanced_accuracy": float(np.nanmean([tpr, tnr])),
                "strategy_return_gross": gross,
                "strategy_return_net": float(gross - cost),
                "timing_alpha": float(np.mean(alpha_rows)),
                "position_share": exposure,
                "mean_proba": float(proba_pos.mean()),
                "entries": float(entries.sum()),
                "buy_hold_h": float(np.mean(returns)),
            }
        )
        oos_parts.append(
            pd.DataFrame(
                {
                    "timestamp": test["timestamp"].to_numpy(),
                    "y": y_test,
                    "proba": proba_pos,
                    "ret": returns,
                    "net": preds * returns - cost_round_trip * entries,
                    "alpha": alpha_rows,
                }
            )
        )
    folds = pd.DataFrame(rows)
    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame(columns=["timestamp", "y", "proba", "ret", "net", "alpha"])
    return folds, oos


def paired_deltas(baseline: pd.DataFrame, treatment: pd.DataFrame) -> pd.DataFrame:
    keys = ["ticker", "arm", "period", "test_start", "test_end"]
    merged = baseline.merge(treatment, on=keys, suffixes=("_base", "_treat"), how="inner")
    out = merged[keys].copy()
    for col in ("n_test", "test_fund_rows", "train_fund_changes", "base_rate", "buy_hold_h"):
        out[col] = merged[f"{col}_base"]
    for metric in METRICS:
        out[f"base_{metric}"] = merged[f"{metric}_base"]
        out[f"treat_{metric}"] = merged[f"{metric}_treat"]
        out[f"delta_{metric}"] = merged[f"{metric}_treat"] - merged[f"{metric}_base"]
    out["pos_base"] = merged["position_share_base"]
    out["pos_treat"] = merged["position_share_treat"]
    out["proba_base"] = merged["mean_proba_base"]
    out["proba_treat"] = merged["mean_proba_treat"]
    return out


def analyse_ticker(ticker: str, frame: pd.DataFrame, arms: list[str], cfg: dict[str, Any]) -> dict[str, Any]:
    """Worker: both feature arms over every fold of every target arm for one ticker."""
    results: dict[str, Any] = {}
    for arm in arms:
        horizon = ARM_HORIZONS[arm]
        df = add_target(frame, horizon)
        needed = [*TECH_COLS, "close", "target_h", "fwd_ret"]
        common = df.dropna(subset=needed).reset_index(drop=True)
        if len(common) < cfg["train_size"] + horizon + cfg["test_size"] + 1:
            results[arm] = {"status": "too_short", "n_rows": len(common)}
            continue
        kwargs = dict(
            ticker=ticker,
            arm=arm,
            horizon=horizon,
            train_size=cfg["train_size"],
            test_size=cfg["test_size"],
            step_size=cfg["step_size"],
            max_folds=cfg["max_folds"],
            cost_round_trip=cfg["cost_round_trip"],
            n_estimators=cfg["n_estimators"],
            seed=cfg["seed"],
        )
        base_folds, base_oos = run_walk_forward(common, TECH_COLS, **kwargs)
        treat_folds, treat_oos = run_walk_forward(common, [*TECH_COLS, *FUND_COLS], **kwargs)
        if base_folds.empty or treat_folds.empty:
            results[arm] = {"status": "no_folds", "n_rows": len(common)}
            continue
        if not base_oos["timestamp"].equals(treat_oos["timestamp"]):
            raise RuntimeError(f"{ticker}/{arm}: OOS rows are not aligned between feature arms")
        paired = paired_deltas(base_folds, treat_folds)
        results[arm] = {
            "status": "ok",
            "n_rows": len(common),
            "base_rate": float(common["target_h"].mean()),
            "n_folds": len(paired),
            "first_test": paired["test_start"].iloc[0],
            "last_test": paired["test_end"].iloc[-1],
            "test_rows": int(paired["n_test"].sum()),
            "test_fund_rows": int(paired["test_fund_rows"].sum()),
            "paired": paired,
            "oos": {
                "y": base_oos["y"].to_numpy(dtype=int),
                "p_base": base_oos["proba"].to_numpy(dtype=float),
                "p_treat": treat_oos["proba"].to_numpy(dtype=float),
                "net_base": base_oos["net"].to_numpy(dtype=float),
                "net_treat": treat_oos["net"].to_numpy(dtype=float),
                "alpha_base": base_oos["alpha"].to_numpy(dtype=float),
                "alpha_treat": treat_oos["alpha"].to_numpy(dtype=float),
            },
        }
    return {"ticker": ticker, "arms": results}


# ---------------------------------------------------------------------------
# Statistics: replicated from long_horizon_fundamentals_ab.py
# ---------------------------------------------------------------------------


def _mean_std(values: Any) -> tuple[float, float, int]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return float("nan"), float("nan"), 0
    return float(arr.mean()), float(arr.std(ddof=1)) if len(arr) > 1 else 0.0, int(len(arr))


def circular_block_bootstrap(values_by_ticker: dict[str, np.ndarray], *, block: int, n_boot: int, seed: int) -> dict[str, float]:
    """Block bootstrap of the ticker-balanced pooled mean delta (folds are serially dependent)."""
    arrays = []
    for ticker in sorted(values_by_ticker):
        arr = np.asarray(values_by_ticker[ticker], dtype=float)
        arr = arr[np.isfinite(arr)]
        if len(arr):
            arrays.append(arr)
    if not arrays:
        return {k: float("nan") for k in ("obs", "p_one", "p_two", "ci90_lo", "ci90_hi", "se", "mde")}
    rng = np.random.default_rng(int(seed))
    obs = float(np.mean([a.mean() for a in arrays]))
    draws = np.empty(int(n_boot), dtype=float)
    for b in range(int(n_boot)):
        means = []
        for arr in arrays:
            n = len(arr)
            n_blocks = int(np.ceil(n / block))
            starts = rng.integers(0, n, size=n_blocks)
            sample = np.concatenate([np.take(arr, np.arange(s, s + block), mode="wrap") for s in starts])[:n]
            means.append(float(sample.mean()))
        draws[b] = float(np.mean(means))
    p_one = float(np.mean(draws <= 0.0))
    p_two = float(min(1.0, 2.0 * min(p_one, float(np.mean(draws >= 0.0)))))
    lo, hi = np.percentile(draws, [5.0, 95.0])
    se = float(draws.std(ddof=1))
    return {"obs": obs, "p_one": p_one, "p_two": p_two, "ci90_lo": float(lo), "ci90_hi": float(hi), "se": se, "mde": float(1.645 * se)}


def naive_t(values: Any) -> tuple[float, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 3 or np.allclose(arr, arr[0]):
        return float("nan"), float("nan")
    result = scipy_stats.ttest_1samp(arr, 0.0)
    return float(result.statistic), float(result.pvalue)


def row_block_bootstrap(pairs_by_ticker: dict[str, dict[str, np.ndarray]], *, horizon: int, n_boot: int, seed: int) -> dict[str, dict[str, float]]:
    """Circular block bootstrap over concatenated OOS test rows, block = horizon."""
    rng = np.random.default_rng(int(seed))
    tickers = sorted(pairs_by_ticker)
    obs_auc: list[float] = []
    obs_net: list[float] = []
    obs_alpha: list[float] = []
    for ticker in tickers:
        d = pairs_by_ticker[ticker]
        y = d["y"]
        if len(np.unique(y)) > 1:
            obs_auc.append(float(roc_auc_score(y, d["p_treat"]) - roc_auc_score(y, d["p_base"])))
        obs_net.append(float(d["net_treat"].mean() - d["net_base"].mean()))
        obs_alpha.append(float(d["alpha_treat"].mean() - d["alpha_base"].mean()))
    draws_auc = np.full(int(n_boot), np.nan, dtype=float)
    draws_net = np.full(int(n_boot), np.nan, dtype=float)
    draws_alpha = np.full(int(n_boot), np.nan, dtype=float)
    for b in range(int(n_boot)):
        aucs: list[float] = []
        nets: list[float] = []
        alphas: list[float] = []
        for ticker in tickers:
            d = pairs_by_ticker[ticker]
            n = len(d["y"])
            n_blocks = int(np.ceil(n / horizon))
            starts = rng.integers(0, n, size=n_blocks)
            idx = np.concatenate([np.arange(s, s + horizon) % n for s in starts])[:n]
            y = d["y"][idx]
            if len(np.unique(y)) > 1:
                aucs.append(float(roc_auc_score(y, d["p_treat"][idx]) - roc_auc_score(y, d["p_base"][idx])))
            nets.append(float(d["net_treat"][idx].mean() - d["net_base"][idx].mean()))
            alphas.append(float(d["alpha_treat"][idx].mean() - d["alpha_base"][idx].mean()))
        if aucs:
            draws_auc[b] = float(np.mean(aucs))
        if nets:
            draws_net[b] = float(np.mean(nets))
        if alphas:
            draws_alpha[b] = float(np.mean(alphas))

    def summarize(draws: np.ndarray, obs: float) -> dict[str, float]:
        valid = draws[np.isfinite(draws)]
        if len(valid) == 0:
            return {k: float("nan") for k in ("obs", "p_one", "p_two", "ci90_lo", "ci90_hi", "se", "mde")}
        p_one = float(np.mean(valid <= 0.0))
        p_two = float(min(1.0, 2.0 * min(p_one, float(np.mean(valid >= 0.0)))))
        lo, hi = np.percentile(valid, [5.0, 95.0])
        se = float(valid.std(ddof=1))
        return {"obs": float(obs), "p_one": p_one, "p_two": p_two, "ci90_lo": float(lo), "ci90_hi": float(hi), "se": se, "mde": float(1.645 * se)}

    return {
        "auc": summarize(draws_auc, float(np.mean(obs_auc)) if obs_auc else float("nan")),
        "strategy_return_net": summarize(draws_net, float(np.mean(obs_net)) if obs_net else float("nan")),
        "timing_alpha": summarize(draws_alpha, float(np.mean(obs_alpha)) if obs_alpha else float("nan")),
    }


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------


def fmt(value: Any, signed: bool = False, digits: int = 4) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(number):
        return "—"
    return f"{number:+.{digits}f}" if signed else f"{number:.{digits}f}"


def fmt_date(value: Any) -> str:
    try:
        ts = pd.Timestamp(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if pd.isna(ts) else ts.date().isoformat()


def fmt_p(value: float) -> str:
    if not np.isfinite(value):
        return "—"
    return "<0.001" if value < 0.001 else f"{value:.3f}"


# The working-tree prior report can be overwritten by another run while this
# experiment is in progress (it was, by an excess-arm run). When the 126/252
# arms are no longer parseable, fall back to the values of the committed report.
PRIOR_FALLBACK: dict[str, dict[str, Any]] = {
    "mde": {"126": "0.0138", "252": "0.0204"},
    "oos_rows": {"126": 23373, "252": 21609},
    "dAUC": {"126": "+0.0032", "252": "-0.0044"},
}


def load_prior_numbers(path: Path) -> dict[str, Any]:
    """MDE and OOS row counts of the prior 7-ticker report (parsed, not hardcoded)."""
    out: dict[str, Any] = {"mde": {}, "oos_rows": {}, "dAUC": {}}
    if path.exists():
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            if re.match(r"\|\s*(126|252)\s*\|\s*row \(block=h\)\s*\|\s*auc\s*\|", line):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                out["dAUC"][cells[0]] = cells[3]
                out["mde"][cells[0]] = cells[-1]
        section = text.split("## Pooled out-of-sample AUC", 1)[-1].split("\n## ", 1)[0]
        for line in section.splitlines():
            match = re.match(r"\|\s*(126|252)\s*\|\s*[A-Z.\-]+\s*\|\s*(\d+)\s*\|", line)
            if match:
                out["oos_rows"][match.group(1)] = out["oos_rows"].get(match.group(1), 0) + int(match.group(2))
    for key, fallback in PRIOR_FALLBACK.items():
        for arm, value in fallback.items():
            out[key].setdefault(arm, value)
    return out


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def render_report(
    *,
    elapsed_s: float,
    fetch_s: float,
    args: argparse.Namespace,
    universe: pd.DataFrame,
    cobertura: pd.DataFrame,
    failures: list[str],
    notes: list[str],
    prior: dict[str, Any],
    arm_stats: dict[str, dict[str, Any]],
    per_ticker: pd.DataFrame,
    overlap7: dict[str, dict[str, Any]],
) -> str:
    lines: list[str] = []
    add = lines.append
    add("# Universe-expansion long-horizon fundamentals A/B (126d / 252d) — power gain on ~50 S&P 100 names")
    add("")
    add(
        "> **Experiment only.** Widens the point-in-time universe of the long-horizon value test from 7 to ~50 tickers "
        "to cut the minimum detectable effect. Nothing here is wired into production training."
    )
    add("")
    add("> **SURVIVORSHIP BIAS — read before any number.** The universe is the **current** S&P 100 membership "
        "(Dec 2026). Firms that were in the index in 2010 and later failed, were acquired or were dropped are absent, so "
        "hit rates and mean returns are biased **upward** and the panel is not the investable universe of 2010. The paired "
        "A/B delta is more robust to this than the levels (both arms see the same survivors), but a value effect measured "
        "on survivors is still not a clean estimate. Treat positive results as an upper bound, never as a strategy return.")
    add("")
    add("## Headline verdict (pre-stated bar: dAUC >= +0.005 AND one-sided p < 0.10)")
    add("")
    for arm, stats in arm_stats.items():
        bar = stats["clears_bar"]
        add(
            f"- **{arm}** ({stats['horizon']}d): row-block dAUC {fmt(stats['row']['auc']['obs'], signed=True)} "
            f"(p={fmt_p(stats['row']['auc']['p_one'])}, 90% CI [{fmt(stats['row']['auc']['ci90_lo'], signed=True)}, "
            f"{fmt(stats['row']['auc']['ci90_hi'], signed=True)}], MDE {fmt(stats['row']['auc']['mde'])}); "
            f"dNet/fold {fmt(stats['row']['strategy_return_net']['obs'], signed=True)} "
            f"(p={fmt_p(stats['row']['strategy_return_net']['p_one'])}); dAlpha {fmt(stats['row']['timing_alpha']['obs'], signed=True)} "
            f"(p={fmt_p(stats['row']['timing_alpha']['p_one'])}). **{'CLEARS the pre-stated bar' if bar else 'DOES NOT clear the pre-stated bar'}**."
        )
    add("")
    add(
        "Two arms are tested; a single p<0.10 among them is weak evidence, and the bar was pre-stated, not chosen after seeing the numbers. "
        "A null here is absence of evidence while the MDE is above +0.005."
    )
    add("")
    add("## Power: MDE before vs after")
    add("")
    add(
        "`MDE` = 1.645 × bootstrap SE of the pooled mean paired dAUC: the smallest positive effect detectable at 95% one-sided. "
        "`before` is the prior 7-ticker report for the 126/252 arms (parsed from its markdown when present, otherwise the values of the committed report); `after` is this run."
    )
    add("")
    add("| arm | before: tickers | before: OOS rows | before MDE | after: tickers | after: OOS rows | after MDE | MDE ratio | sqrt(n) ratio |")
    add("|---|---|---|---|---|---|---|---|---|")
    for arm, stats in arm_stats.items():
        n_before = 7
        n_after = stats["n_tickers"]
        ratio_pred = np.sqrt(n_before / n_after) if n_after else float("nan")
        mde_ratio = float("nan")
        try:
            mde_ratio = stats["row"]["auc"]["mde"] / float(prior["mde"][arm])
        except (KeyError, TypeError, ValueError):
            pass
        add(
            f"| {arm} | {n_before} | {prior['oos_rows'].get(arm, '—')} | {prior['mde'].get(arm, '—')} | {n_after} "
            f"| {stats['oos_rows']} | {fmt(stats['row']['auc']['mde'])} | {fmt(mde_ratio)} | {fmt(ratio_pred)} |"
        )
    add("")
    add(
        "The `sqrt(n)` ratio is the crude prediction (power ~ sqrt of independent windows); the MDE ratio is what actually "
        "happened. They are not expected to match exactly: the universe here is cross-sectional (many tickers share market-wide shocks), "
        "rows per ticker differ, and the feature set is reduced, so tickers are not fully independent draws."
    )
    add("")
    add("## Universe and data coverage")
    add("")
    add(
        f"S&P 100 constituents from Wikipedia (`{WIKI_SP100_URL}`), capped at {args.max_tickers} by evenly spaced selection over the "
        "alphabetical list (deterministic, covers all sectors, independent of any result). Tickers sharing a CIK are de-duplicated "
        "before the analysis (preferring the ticker with cached EDGAR data). Prices: yfinance adjusted daily closes "
        f"{PRICE_START}..2026; fundamentals: SEC EDGAR companyfacts, point-in-time (effective = filed + 1 day)."
    )
    add("")
    add(f"Universe list used ({len(universe)} tickers): {', '.join(universe['ticker'])}.")
    add("")
    add("| ticker | security | price rows | first price | last price | EDGAR facts kept | rows with any fundamental | covered share |")
    add("|---|---|---|---|---|---|---|---|")
    for _, row in cobertura.iterrows():
        add(
            f"| {row['ticker']} | {row['security']} | {int(row['n_price_rows']) if np.isfinite(row['n_price_rows']) else '—'} "
            f"| {fmt_date(row['first_price'])} | {fmt_date(row['last_price'])} | {int(row['n_facts']) if np.isfinite(row['n_facts']) else '—'} "
            f"| {int(row['n_covered']) if np.isfinite(row['n_covered']) else '—'} | {fmt(row['covered_share'], digits=3) if np.isfinite(row['covered_share']) else '—'} |"
        )
    add("")
    add(
        "Coverage is the share of price rows with at least one point-in-time fundamental available. XBRL starts ~2009-2011, so the "
        "early 2010 rows of some tickers carry no fundamental (sentinel-filled, `fund_available`=0): that is a data-source boundary, not a gap filled."
    )
    add("")
    if failures:
        add("**Declared failures / skips:**")
        add("")
        for failure in failures:
            add(f"- {failure}")
        add("")
    add("## Protocol")
    add("")
    add(
        "- **Frames:** daily closes (yfinance, adjusted) -> 11 reduced technical features -> PIT EDGAR fundamental columns via "
        "`merge_asof(direction='backward')` on `filed + 1 day` (exact logic replicated from `edgar_fundamentals_ab.py`)."
    )
    add(
        f"- **Reduced technical set ({len(TECH_COLS)} cols):** {', '.join(TECH_COLS)}. All are computable from closes alone and past-only; "
        "the 36-column contract set only exists for the original 7 tickers (interim files), which is why it is not used here."
    )
    add(
        "- **Arms:** `tech` = the 11 reduced technical features; `tech+fund` = the same + `fund_earnings_yield`, `fund_book_to_price`, "
        "`fund_debt_ratio`, `fund_net_margin`, `fund_revenue_growth_yoy`, `fund_available`."
    )
    add(
        f"- **Targets:** 126d and 252d forward close-to-close return > 0. **Folds:** train={args.train_size} / test={args.test_size} / "
        f"step={args.step_size} rows, embargo = horizon (126 / 252 rows), all folds that fit, RF(100, balanced, seed=42) refit per fold."
    )
    add(
        f"- **Money:** each test-row signal is held for the full horizon, earning that row's h-day return; {COST_ROUND_TRIP * 10000:.0f} bps "
        "round-trip on 0→1 entries. `net` is the per-signal mean (not compounded: h-day labels overlap). `alpha` is the exposure-adjusted "
        "timing component `(position - fold exposure) * h-day return - cost`."
    )
    add(
        "- **Significance:** circular block bootstrap over concatenated OOS rows (block = horizon, primary) and over folds "
        "(block = horizon/step; conservative block = max(horizon, train)/step). Naive paired t is a reference only."
    )
    add("")
    add("> **NOT identical to the original 7-ticker arm protocol.** The target, fold geometry, estimator, costs and bootstrap are the same, "
        "but the feature arm here is 11 price-only technicals instead of the 36-column contract set, and the universe is different. "
        "The MDE comparison measures the power of the design, not a like-for-like replication.")
    add("")
    add("## Results per arm")
    add("")
    for arm, stats in arm_stats.items():
        add(f"### {arm} ({stats['horizon']}d, {stats['n_tickers']} tickers, {stats['n_folds']} paired folds)")
        add("")
        add(
            "| unit | metric | pooled mean | naive t p | p one-sided | p two-sided | 90% CI | MDE |"
        )
        add("|---|---|---|---|---|---|---|---|")
        for unit_key, unit_label in (("row", "row (block=h)"), ("fold", "fold (block=h/step)"), ("cons", "fold (block=max(h,train)/step)")):
            for metric in ("auc", "strategy_return_net", "timing_alpha"):
                boot = stats[unit_key][metric]
                naive_p = stats["naive_p"].get(metric, float("nan")) if unit_key != "row" else float("nan")
                add(
                    f"| {unit_label} | {metric} | {fmt(boot['obs'], signed=True)} | {fmt_p(naive_p)} | {fmt_p(boot['p_one'])} "
                    f"| {fmt_p(boot['p_two'])} | [{fmt(boot['ci90_lo'], signed=True)}, {fmt(boot['ci90_hi'], signed=True)}] | {fmt(boot['mde'])} |"
                )
        add("")
        add(
            f"Per-ticker pooled-OOS dAUC: mean {fmt(stats['mean_pooled_auc'], signed=True)} "
            f"(positive in {stats['n_positive_tickers']}/{stats['n_auc_tickers']}). "
            f"Per-fold dAUC: mean±std {fmt(stats['fold_delta_auc_mean'], signed=True)}±{fmt(stats['fold_delta_auc_std'])} "
            f"(finite-AUC folds {stats['n_finite_auc']}/{stats['n_folds']}); per-fold dNet mean±std "
            f"{fmt(stats['fold_delta_net_mean'], signed=True)}±{fmt(stats['fold_delta_net_std'])}. "
            f"Base rate {fmt(stats['base_rate'], digits=3)}; buy-and-hold h-day mean over the same test rows {fmt(stats['buy_hold'], signed=True)}."
        )
        add("")
        add(
            "The two units disagree and both are shown: per-fold AUC is measured inside a 63-row span of a separately fitted model, "
            "while the row-pooled AUC concatenates folds whose probability scales differ, which can dilute the paired delta. "
            "The fold test asks whether the fundamental block improves within-fold ranking; the row test asks whether it improves "
            "the pooled ranking. The pre-stated bar is assessed on the row-pooled metric (the prior report's primary), so a positive "
            "fold-level result alone does not clear it."
        )
        add("")
        add(f"Verdict: **{stats['verdict']}** — {stats['verdict_reason']}")
        add("")
    add("## Same-protocol diagnostic on tickers shared with the original 7 (reduced features)")
    add("")
    add(
        "Restricting this run's pairs to the tickers that overlap with the prior experiment's 7 shows whether the reduced feature set "
        "alone changes the picture on familiar names. It is still NOT the prior protocol (11 price features instead of 36 contract features), "
        "and only the overlapping tickers are present in this universe."
    )
    add("")
    add("| arm | tickers | OOS rows | dAUC | p one-sided | 90% CI | MDE |")
    add("|---|---|---|---|---|---|---|")
    for arm, stats in overlap7.items():
        add(
            f"| {arm} | {stats['n_tickers']} | {stats['oos_rows']} | {fmt(stats['auc']['obs'], signed=True)} | {fmt_p(stats['auc']['p_one'])} "
            f"| [{fmt(stats['auc']['ci90_lo'], signed=True)}, {fmt(stats['auc']['ci90_hi'], signed=True)}] | {fmt(stats['auc']['mde'])} |"
        )
    add("")
    add("## Coverage sensitivity (data-availability subset)")
    add("")
    add(
        "Some tickers have a short EDGAR history (recent IPO/spin-off, or the current registrant is a holding company created recently), "
        "so in their early folds the fundamental arm is identical to the technical arm and dilutes dAUC toward zero. This subset keeps "
        "tickers where at least 50% of price rows carry a fundamental. The split is by data availability, never by result."
    )
    add("")
    add("| arm | tickers (>=50% coverage) | dAUC | p one-sided | 90% CI | MDE | dAUC all tickers |")
    add("|---|---|---|---|---|---|---|")
    for arm, stats in arm_stats.items():
        high = stats["high_cov"]
        add(
            f"| {arm} | {stats['n_high_cov_tickers']} | {fmt(high['obs'], signed=True)} | {fmt_p(high['p_one'])} "
            f"| [{fmt(high['ci90_lo'], signed=True)}, {fmt(high['ci90_hi'], signed=True)}] | {fmt(high['mde'])} "
            f"| {fmt(stats['row']['auc']['obs'], signed=True)} |"
        )
    add("")
    add("## Limitations (honest)")
    add("")
    for limitation in (
        "**Survivorship bias**: current index membership, so delisted/failed firms are absent and levels are biased upward. The A/B delta is paired within the same survivors, but this is not a clean value-premium estimate.",
        "The universe is US large caps 2010-2026, a mostly bull sample with a handful of drawdowns; base rates for 6-12 month direction are high (~0.75-0.85), so a direction target is dominated by the drift.",
        "The reduced technical set is 11 price features, not the 36-column contract: the expanded test has more cross-section but less per-row information than the prior one.",
        "Long-horizon labels overlap by construction; the block bootstrap mitigates but cannot remove the dependence, and train windows overlap more than labels do.",
        "Tickers are not independent: market-wide shocks create a strong common factor, so the effective sample is far below rows x tickers; the MDE already reflects that through the bootstrap, but the sqrt(n) prediction is optimistic.",
        "EDGAR per-share values are split-adjusted with yfinance split events; the price series is adjusted for splits and dividends, so a slow dividend residual remains in price-denominated ratios.",
        "A 500-row train window contains ~2 annual filings, so the fundamental block is nearly constant inside a fold; trees cannot extrapolate ratios outside the train range.",
        "The target is direction (> 0), a coarse summary of a 6-12 month return; a regression/ranking target is a different experiment.",
        "Two arms are tested at a pre-stated p<0.10 bar; that is a screening bar, not confirmation. Any hit needs replication on another universe/seed.",
    ):
        add(f"- {limitation}")
    add("")
    add("## Execution notes")
    add("")
    add(f"- Total wall clock: {elapsed_s:.1f}s (fetch {fetch_s:.1f}s, analysis {elapsed_s - fetch_s:.1f}s); workers={args.workers}; seed={args.seed}; n_estimators={N_ESTIMATORS}; bootstrap draws={args.n_boot} (row bootstrap {args.row_boot}).")
    add(f"- Data fetch policy: SEC <= 10 req/s with declared UA `{USER_AGENT}`; yfinance batch calls (prices, splits), no per-ticker hammering.")
    for note in notes:
        add(f"- {note}")
    add("")
    add("## How to reproduce")
    add("")
    add("```bash")
    add("uv run python docs/research/universe_expansion_ab.py --fetch   # prices + EDGAR (checkpointed), then the A/B")
    add("uv run python docs/research/universe_expansion_ab.py           # cached data, run the A/B")
    add("```")
    add("")
    add("## Appendix: per-ticker summary")
    add("")
    add("| arm | ticker | usable rows | folds | base rate | dAUC mean | dNet mean | test rows with fundamentals | covered share |")
    add("|---|---|---|---|---|---|---|---|---|")
    for _, row in per_ticker.sort_values(["arm", "ticker"]).iterrows():
        add(
            f"| {row['arm']} | {row['ticker']} | {int(row['n_rows'])} | {int(row['n_folds'])} | {fmt(row['base_rate'], digits=3)} "
            f"| {fmt(row['d_auc_mean'], signed=True)} | {fmt(row['d_net_mean'], signed=True)} | {int(row['test_fund_rows'])}/{int(row['test_rows'])} "
            f"| {fmt(row['covered_share'], digits=3)} |"
        )
    add("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="universe_expansion_ab", description="Universe-expansion long-horizon EDGAR A/B (experiment only).")
    parser.add_argument("--fetch", action="store_true", help="fetch Wikipedia universe, yfinance prices and SEC companyfacts")
    parser.add_argument("--refresh-prices", action="store_true", help="re-download prices even if the CSV exists")
    parser.add_argument("--max-tickers", type=int, default=UNIVERSE_CAP)
    parser.add_argument("--arms", default=DEFAULT_ARMS, help=f"comma-separated horizons from {sorted(ARM_HORIZONS)}")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument("--train-size", type=int, default=TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=TEST_SIZE)
    parser.add_argument("--step-size", type=int, default=STEP_SIZE)
    parser.add_argument("--max-folds", type=int, default=None)
    parser.add_argument("--n-boot", type=int, default=N_BOOT)
    parser.add_argument("--row-boot", type=int, default=500)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    started = time.time()
    notes: list[str] = []
    failures: list[str] = []
    fetch_s = 0.0

    arms = [token.strip() for token in args.arms.split(",") if token.strip()]
    unknown = [arm for arm in arms if arm not in ARM_HORIZONS]
    if unknown:
        raise SystemExit(f"unknown arms {unknown}; choose from {sorted(ARM_HORIZONS)}")

    # ---- Universe ----
    try:
        html = http_get(WIKI_SP100_URL).decode("utf-8", errors="replace")
        universe = select_universe(parse_sp100(html), args.max_tickers)
    except Exception as exc:
        if not PRICES_PATH.exists():
            raise SystemExit(f"universe fetch failed and no cached prices: {exc}") from exc
        cached = pd.read_csv(PRICES_PATH, index_col=0, nrows=1)
        universe = pd.DataFrame({"ticker": list(cached.columns), "security": list(cached.columns)})
        notes.append(f"Wikipedia universe unavailable ({type(exc).__name__}); reused the tickers of {PRICES_PATH.name}.")

    # ---- Prices ----
    if args.fetch or not PRICES_PATH.exists():
        if not args.fetch:
            raise SystemExit(f"{PRICES_PATH} is missing; run once with --fetch")
        fetch_started = time.time()
        prices, failed, price_notes = fetch_prices(list(universe["ticker"]), PRICES_PATH, refresh=args.refresh_prices)
        fetch_s += time.time() - fetch_started
        notes.extend(price_notes)
        failures.extend(f"{ticker}: no usable price history from yfinance" for ticker in failed)
    else:
        prices = pd.read_csv(PRICES_PATH, index_col=0, parse_dates=True)
    prices = prices.dropna(axis=1, how="all")
    prices = prices[[t for t in universe["ticker"] if t in prices.columns]]
    if prices.empty:
        raise SystemExit("no price data; run with --fetch")

    # ---- EDGAR ----
    if args.fetch:
        fetch_started = time.time()
        fetched, reused, edgar_failures = fetch_edgar_universe(
            list(prices.columns), cache_dir=args.cache_dir, raw_dir=RAW_DIR
        )
        fetch_s += time.time() - fetch_started
        failures.extend(edgar_failures)
        notes.append(
            f"EDGAR: {len(fetched)} new ticker CSVs fetched, {len(reused)} reused from cache "
            f"({', '.join(sorted(set(reused) & set(PRIOR_TICKERS)))} are the original 7, never overwritten), {len(edgar_failures)} failures."
        )

    # ---- One frame per ticker, de-duplicated by CIK ----
    frames: dict[str, pd.DataFrame] = {}
    ciks: dict[str, int | None] = {}
    facts_by_ticker: dict[str, int] = {}
    for ticker in prices.columns:
        raw_path = RAW_DIR / f"edgar_{ticker}.csv"
        if not raw_path.exists():
            failures.append(f"{ticker}: no EDGAR CSV (skipped)")
            continue
        try:
            cik_series = pd.read_csv(raw_path, usecols=["cik"], nrows=50)["cik"].dropna()
            ciks[ticker] = int(cik_series.iloc[0]) if len(cik_series) else None
        except Exception:
            ciks[ticker] = None
        frames[ticker], facts_by_ticker[ticker] = load_ticker_frame(ticker, prices, RAW_DIR)
    deduped: dict[str, pd.DataFrame] = {}
    seen_cik: dict[int, str] = {}
    for ticker in sorted(frames):
        cik = ciks.get(ticker)
        if cik is not None and cik in seen_cik:
            other = seen_cik[cik]
            keep = ticker if (ticker in PRIOR_TICKERS and other not in PRIOR_TICKERS) else other
            failures.append(f"{ticker}: same CIK {cik} as {other}; dropped {ticker if keep != ticker else other}")
            if keep == ticker:
                deduped.pop(other, None)
                deduped[ticker] = frames[ticker]
                seen_cik[cik] = ticker
            continue
        if cik is not None:
            seen_cik[cik] = ticker
        deduped[ticker] = frames[ticker]
    frames = deduped
    if not frames:
        raise SystemExit("no ticker has both prices and EDGAR data; run with --fetch")

    # ---- Walk-forward per ticker in worker processes (deterministic: RF seeded per fold) ----
    cfg = {
        "train_size": args.train_size,
        "test_size": args.test_size,
        "step_size": args.step_size,
        "max_folds": args.max_folds,
        "cost_round_trip": COST_ROUND_TRIP,
        "n_estimators": N_ESTIMATORS,
        "seed": args.seed,
    }
    tasks = [(ticker, frame, arms, cfg) for ticker, frame in sorted(frames.items())]
    results: dict[str, Any] = {}
    if args.workers <= 1:
        for ticker, frame, arm_list, config in tasks:
            results[ticker] = analyse_ticker(ticker, frame, arm_list, config)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(analyse_ticker, ticker, frame, arm_list, config): ticker for ticker, frame, arm_list, config in tasks}
            for future in futures:
                result = future.result()
                results[result["ticker"]] = result

    # ---- Aggregate ----
    per_ticker_rows: list[dict[str, Any]] = []
    oos_by_arm: dict[str, dict[str, dict[str, np.ndarray]]] = {arm: {} for arm in arms}
    deltas_by_arm: dict[str, list[pd.DataFrame]] = {arm: [] for arm in arms}
    base_rate_rows: dict[str, list[float]] = {arm: [] for arm in arms}
    buy_hold: dict[str, list[float]] = {arm: [] for arm in arms}
    for ticker, result in sorted(results.items()):
        for arm in arms:
            arm_result = result["arms"].get(arm, {})
            if arm_result.get("status") != "ok":
                failures.append(
                    f"{ticker}/{arm}: skipped ({arm_result.get('status')}, {arm_result.get('n_rows', 0)} usable rows)"
                )
                continue
            paired = arm_result["paired"]
            deltas_by_arm[arm].append(paired)
            oos_by_arm[arm][ticker] = arm_result["oos"]
            base_rate_rows[arm].append(arm_result["base_rate"])
            buy_hold[arm].extend(paired["buy_hold_h"].tolist())
            per_ticker_rows.append(
                {
                    "arm": arm,
                    "ticker": ticker,
                    "n_rows": arm_result["n_rows"],
                    "n_folds": arm_result["n_folds"],
                    "base_rate": arm_result["base_rate"],
                    "d_auc_mean": paired["delta_auc"].mean(),
                    "d_net_mean": paired["delta_strategy_return_net"].mean(),
                    "test_fund_rows": arm_result["test_fund_rows"],
                    "test_rows": arm_result["test_rows"],
                    "covered_share": arm_result["test_fund_rows"] / arm_result["test_rows"] if arm_result["test_rows"] else float("nan"),
                }
            )

    arm_stats: dict[str, dict[str, Any]] = {}
    overlap7: dict[str, dict[str, Any]] = {}
    coverage_by_ticker = {ticker: float(frame[FUND_FLAG_COL].mean()) for ticker, frame in frames.items()}
    for arm in arms:
        if not deltas_by_arm[arm]:
            failures.append(f"{arm}: no paired folds at all")
            continue
        horizon = ARM_HORIZONS[arm]
        sub = pd.concat(deltas_by_arm[arm], ignore_index=True)
        row_pairs = oos_by_arm[arm]
        row_boot = row_block_bootstrap(row_pairs, horizon=horizon, n_boot=args.row_boot, seed=args.seed)
        high_cov_pairs = {ticker: pair for ticker, pair in row_pairs.items() if coverage_by_ticker.get(ticker, 0.0) >= 0.5}
        high_cov_auc = (
            row_block_bootstrap(high_cov_pairs, horizon=horizon, n_boot=args.row_boot, seed=args.seed)["auc"]
            if high_cov_pairs
            else {key: float("nan") for key in ("obs", "p_one", "p_two", "ci90_lo", "ci90_hi", "se", "mde")}
        )

        fold_stats: dict[str, dict[str, float]] = {}
        cons_stats: dict[str, dict[str, float]] = {}
        naive_ps: dict[str, float] = {}
        for metric in ("auc", "strategy_return_net", "timing_alpha"):
            by_ticker = {ticker: group[f"delta_{metric}"].to_numpy(dtype=float) for ticker, group in sub.groupby("ticker", sort=True)}
            fold_stats[metric] = circular_block_bootstrap(
                by_ticker, block=max(1, int(round(horizon / args.step_size))), n_boot=args.n_boot, seed=args.seed
            )
            cons_stats[metric] = circular_block_bootstrap(
                by_ticker, block=max(1, int(round(max(horizon, args.train_size) / args.step_size))), n_boot=args.n_boot, seed=args.seed
            )
            _, naive_ps[metric] = naive_t(sub[f"delta_{metric}"])

        # Pooled-OOS per-ticker dAUC (same quantity the row bootstrap averages).
        per_ticker_auc: dict[str, float] = {}
        for ticker, pair in row_pairs.items():
            if len(np.unique(pair["y"])) > 1:
                per_ticker_auc[ticker] = float(roc_auc_score(pair["y"], pair["p_treat"]) - roc_auc_score(pair["y"], pair["p_base"]))
        n_positive = sum(1 for value in per_ticker_auc.values() if value > 0)
        mean_pooled_auc = float(np.mean(list(per_ticker_auc.values()))) if per_ticker_auc else float("nan")
        auc_boot = row_boot["auc"]
        clears_bar = bool(np.isfinite(auc_boot["obs"]) and auc_boot["obs"] >= BAR_DELTA_AUC and np.isfinite(auc_boot["p_one"]) and auc_boot["p_one"] < BAR_P)
        if clears_bar:
            verdict = "clears the pre-stated bar"
            verdict_reason = (
                f"dAUC {fmt(auc_boot['obs'], signed=True)} >= +{BAR_DELTA_AUC:.3f} and one-sided p={fmt_p(auc_boot['p_one'])} < {BAR_P:.2f}. "
                "Screening evidence only: two arms were tested and the universe is survivorship-biased."
            )
        elif not (np.isfinite(auc_boot["mde"]) and auc_boot["mde"] > 0):
            verdict = "inconclusive (degenerate bootstrap)"
            verdict_reason = (
                "the row-block bootstrap has zero variance (each ticker's OOS series is no longer than one block), "
                "so no p-value or MDE can be trusted for this arm."
            )
        elif np.isfinite(auc_boot["ci90_hi"]) and auc_boot["ci90_hi"] < BAR_DELTA_AUC:
            verdict = "evidence of absence"
            verdict_reason = (
                f"90% CI [{fmt(auc_boot['ci90_lo'], signed=True)}, {fmt(auc_boot['ci90_hi'], signed=True)}] lies entirely below "
                f"+{BAR_DELTA_AUC:.3f}: this design excludes a meaningful value effect within its assumptions."
            )
        else:
            verdict = "inconclusive (absence of evidence)"
            verdict_reason = (
                f"dAUC {fmt(auc_boot['obs'], signed=True)} with 90% CI [{fmt(auc_boot['ci90_lo'], signed=True)}, "
                f"{fmt(auc_boot['ci90_hi'], signed=True)}], p={fmt_p(auc_boot['p_one'])}: the CI still covers effects above the "
                f"+{BAR_DELTA_AUC:.3f} bar. With MDE {fmt(auc_boot['mde'])} the design cannot resolve smaller effects."
            )

        arm_stats[arm] = {
            "horizon": horizon,
            "n_tickers": len(row_pairs),
            "n_folds": len(sub),
            "oos_rows": int(sum(len(pair["y"]) for pair in row_pairs.values())),
            "row": row_boot,
            "fold": fold_stats,
            "cons": cons_stats,
            "high_cov": high_cov_auc,
            "naive_p": naive_ps,
            "clears_bar": clears_bar,
            "verdict": verdict,
            "verdict_reason": verdict_reason,
            "n_positive_tickers": n_positive,
            "n_auc_tickers": len(per_ticker_auc),
            "mean_pooled_auc": mean_pooled_auc,
            "n_high_cov_tickers": len(high_cov_pairs),
            "base_rate": float(np.mean(base_rate_rows[arm])),
            "buy_hold": float(np.mean(buy_hold[arm])),
            "fold_delta_auc_mean": float(sub["delta_auc"].mean()),
            "fold_delta_auc_std": float(sub["delta_auc"].std(ddof=1)),
            "fold_delta_net_mean": float(sub["delta_strategy_return_net"].mean()),
            "fold_delta_net_std": float(sub["delta_strategy_return_net"].std(ddof=1)),
            "n_finite_auc": int(sub["delta_auc"].notna().sum()),
        }

        # Same-protocol diagnostic restricted to the original 7 tickers.
        overlap_pairs = {ticker: pair for ticker, pair in row_pairs.items() if ticker in PRIOR_TICKERS}
        if overlap_pairs:
            overlap7[arm] = {
                "n_tickers": len(overlap_pairs),
                "oos_rows": int(sum(len(pair["y"]) for pair in overlap_pairs.values())),
                "auc": row_block_bootstrap(overlap_pairs, horizon=horizon, n_boot=args.row_boot, seed=args.seed)["auc"],
            }

    per_ticker = pd.DataFrame(per_ticker_rows)

    # Coverage table: price rows, facts, rows with any fundamental.
    coverage_rows: list[dict[str, Any]] = []
    for _, entry in universe.iterrows():
        ticker = entry["ticker"]
        if ticker not in prices.columns:
            coverage_rows.append(
                {"ticker": ticker, "security": entry["security"], "n_price_rows": float("nan"), "first_price": None, "last_price": None,
                 "n_facts": float("nan"), "n_covered": float("nan"), "covered_share": float("nan")}
            )
            continue
        series = prices[ticker].dropna()
        frame = frames.get(ticker)
        if frame is None:
            coverage_rows.append(
                {"ticker": ticker, "security": entry["security"], "n_price_rows": len(series), "first_price": series.index.min(),
                 "last_price": series.index.max(), "n_facts": float("nan"), "n_covered": float("nan"), "covered_share": float("nan")}
            )
            continue
        coverage_rows.append(
            {
                "ticker": ticker,
                "security": entry["security"],
                "n_price_rows": len(series),
                "first_price": series.index.min(),
                "last_price": series.index.max(),
                "n_facts": facts_by_ticker.get(ticker, 0),
                "n_covered": int(frame[FUND_FLAG_COL].sum()),
                "covered_share": float(frame[FUND_FLAG_COL].mean()),
            }
        )
    cobertura = pd.DataFrame(coverage_rows)

    low_cov = {ticker: share for ticker, share in coverage_by_ticker.items() if share < 0.5}
    if low_cov:
        items = ", ".join(f"{ticker} {share:.0%}" for ticker, share in sorted(low_cov.items(), key=lambda kv: kv[1]))
        notes.append(
            f"Low fundamental coverage (<50% of price rows): {items}. Cause is a short companyfacts history for the CURRENT "
            "registrant (recent IPO/spin-off, or a holding-company reorganization such as XOM -> ExxonMobil Holdings, CIK 2115436); "
            "predecessor CIKs are deliberately not mixed in (same rule as GOOGL in the prior report)."
        )

    prior = load_prior_numbers(PRIOR_REPORT)
    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        fetch_s=fetch_s,
        args=args,
        universe=universe,
        cobertura=cobertura,
        failures=failures,
        notes=notes,
        prior=prior,
        arm_stats=arm_stats,
        per_ticker=per_ticker,
        overlap7=overlap7,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"universe_expansion_ab elapsed={elapsed:.1f}s tickers={len(frames)} arms={','.join(arms)}")
    for arm, stats in arm_stats.items():
        print(
            f"  {arm}: tickers={stats['n_tickers']} folds={stats['n_folds']} dAUC={fmt(stats['row']['auc']['obs'], signed=True)} "
            f"p={fmt_p(stats['row']['auc']['p_one'])} MDE={fmt(stats['row']['auc']['mde'])} verdict={stats['verdict']}"
        )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
