"""EDGAR point-in-time fundamentals A/B (EXPERIMENT ONLY).

Motivation
----------
The previous fundamentals attempt (``docs/research/fundamentals_ab.py``) used
free yfinance statements and was INCONCLUSIVE: Yahoo exposes only the last
~5 quarters, so the fundamental input was a step function with 2-3 values over
thousands of rows. This script replaces that feed with SEC EDGAR XBRL
company facts (free, no API key), which carry multi-year history AND the
``filed`` date of every value -- the key advantage for point-in-time
alignment without lookahead.

Data source and access policy
-----------------------------
- ``https://www.sec.gov/files/company_tickers.json`` -> ticker -> CIK map.
- ``https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`` per ticker.

SEC requires a declared contact User-Agent and <= 10 requests/second. The
requests below send a project User-Agent with a contact address and sleep
between calls. Note: SEC rejects contact domains it classifies as automated
tooling (github.com is rejected with 403), so the working project-domain
contact is used and this is documented in the report.

Raw extract per ticker: ``data/raw/edgar_<TICKER>.csv`` (long format, one row
per XBRL fact kept):

    ticker, cik, record_type, concept, taxonomy, tag, alias_priority, unit,
    start, end, filed, form, fy, fp, value, source

``record_type='fact'`` rows are SEC XBRL facts. ``record_type='split'`` rows
are stock-split events (free yfinance corporate actions) saved in the same
file because per-share fundamentals must be converted to the price series'
split basis; without them a 28x split like AAPL's would swamp every per-share
ratio. They are clearly tagged with ``source='yfinance'``, never mixed into
the SEC facts.

Concepts and tag aliases (per company, the tags that company actually files)
---------------------------------------------------------------------------
- revenue:      RevenueFromContractWithCustomerExcludingAssessedTax > Revenues > SalesRevenueNet
- net_income:   NetIncomeLoss > ProfitLoss
- eps_diluted:  EarningsPerShareDiluted > EarningsPerShareBasicAndDiluted
- equity:       StockholdersEquity > StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest
- assets:       Assets
- liabilities:  Liabilities (derived as Assets - Equity when a company never tags it, e.g. AMZN)
- shares:       CommonStockSharesOutstanding > EntityCommonStockSharesOutstanding
                > WeightedAverageNumberOfSharesOutstandingBasic > WeightedAverageNumberOfDilutedSharesOutstanding
                (META files no balance-sheet share count in companyfacts, so weighted-average shares are used)

Point-in-time rule
------------------
A fact for period ending E is usable only from ``filed + 1 calendar day``
(filings are often disseminated after the close; the extra day is the
conservative choice). The trading frame is then joined with
``merge_asof(..., direction='backward')``, so a row on date d only ever sees
facts whose effective date is <= d. No fact is used before it was filed.

Quarterly flows (revenue, net income, EPS) are put on a fiscal-quarter table:
3-month facts directly; Q4 (and any missing quarter) derived from YTD/annual
differences only when both inputs were already filed. TTM = sum of the last 4
quarter ends when they span ~1 year (250-300 days), else the last annual value,
else the last quarter annualized (x4); the method is recorded per row.

Features (past-only, merged on trading dates)
---------------------------------------------
- ``fund_earnings_yield``      = EPS_ttm / close
- ``fund_book_to_price``       = (equity / shares) / close
- ``fund_debt_ratio``          = liabilities / assets
- ``fund_net_margin``          = net_income_ttm / revenue_ttm
- ``fund_revenue_growth_yoy``  = revenue_q / revenue_{q-4} - 1 (only when both filed)
- ``fund_available``           = 1 once any fundamental is public, else 0

Before the first filing the ratios are 0.0 (neutral sentinel, never a future
value) and ``fund_available`` separates the state; rows are not dropped so the
folds stay identical to the prior experiment.

A/B protocol (same folds/estimator/costs as docs/research/candidate_features_ab.py)
-----------------------------------------------------------------------------------
train=500, test=63, embargo=5, 15 bps/side, RandomForest(100, balanced,
seed=42), 16 folds per ticker spread evenly over the history, baseline =
``available_feature_cols(df)`` (36-column contract on frozen interim),
treatment = baseline + the 6 fundamental columns. Deltas are paired per fold.

Verdict rule
------------
Pre-registered I18-style gate: adopt-candidate iff pooled mean dAUC >= +0.005
AND pooled mean dAccuracy >= 0 AND ticker-mean-of-means dAUC >= +0.005 AND
dAUC > 0 in >= 4 tickers AND worst pooled-fold dAUC >= -0.02. A near-constant
override (median < 8 distinct input values per feature or < 10% test coverage)
marks the run ``inconclusive`` instead -- the prior yfinance run had 2-3
distinct values, so the threshold is on distinct values, not on the daily
change share (a quarterly feed changes ~4 times/year by construction).

Usage:
    uv run python docs/research/edgar_fundamentals_ab.py --fetch   # download SEC facts, write CSVs, run A/B
    uv run python docs/research/edgar_fundamentals_ab.py           # cached CSVs, run A/B
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from inversion.models.constants import available_feature_cols  # noqa: E402

TICKERS = ("AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA")
DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_RAW_DIR = ROOT / "data" / "raw"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "edgar_fundamentals_ab_report.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 16
DEFAULT_SEED = 42

SEC_COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
DEFAULT_USER_AGENT = "Stock-Market-Prediction research opencode-iceman@cancelas.dev"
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

INPUT_FOR_FEATURE = {
    "fund_earnings_yield": "input_eps_ttm",
    "fund_book_to_price": "input_book_per_share",
    "fund_debt_ratio": "input_debt_ratio",
    "fund_net_margin": "input_net_margin",
    "fund_revenue_growth_yoy": "input_revenue_yoy",
}

METRICS = ["auc", "accuracy", "strategy_return_net", "strategy_return_gross", "position_changes", "cost"]

ADOPT_MIN_DELTA_AUC = 0.005
ADOPT_MIN_POSITIVE_TICKERS = 4
ADOPT_MIN_WORST_FOLD_AUC = -0.02
# The prior yfinance attempt had 2-3 distinct input values over the whole
# history. A quarterly feed changes ~4 times/year (~1.6% of daily rows) by
# construction, so the "near-constant" test is on distinct values, not on the
# daily change share.
NEAR_CONSTANT_MIN_INPUT_DISTINCT = 8
MIN_COVERED_TEST_SHARE = 0.10

QUARTER_DAYS = (80, 100)
TTM_SPAN_DAYS = (250, 300)
YOY_DAYS = (350, 380)


# ---------------------------------------------------------------------------
# Fetch (network; only with --fetch)
# ---------------------------------------------------------------------------


def _get_json(url: str, *, user_agent: str, cache_path: Path, refresh: bool, min_interval: float = SEC_MIN_INTERVAL_S) -> Any:
    """GET a JSON document with a declared UA, polite spacing and an on-disk cache."""
    if cache_path.exists() and not refresh:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    request = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310 - fixed https SEC endpoints
        payload = response.read()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_bytes(payload)
    time.sleep(min_interval)
    return json.loads(payload)


def load_cik_map(cache_dir: Path, *, user_agent: str, refresh: bool) -> dict[str, dict[str, Any]]:
    """ticker -> {cik, title} for this project's tickers, from SEC's official map."""
    payload = _get_json(
        SEC_COMPANY_TICKERS_URL,
        user_agent=user_agent,
        cache_path=cache_dir / "company_tickers.json",
        refresh=refresh,
    )
    wanted = set(TICKERS)
    out: dict[str, dict[str, Any]] = {}
    for entry in payload.values():
        ticker = str(entry.get("ticker", "")).upper()
        if ticker in wanted and ticker not in out:
            out[ticker] = {"cik": int(entry["cik_str"]), "title": str(entry.get("title", ""))}
    missing = sorted(wanted - set(out))
    if missing:
        raise SystemExit(f"SEC company_tickers.json has no CIK for: {', '.join(missing)}")
    return out


def load_companyfacts(ticker: str, cik: int, cache_dir: Path, *, user_agent: str, refresh: bool) -> dict[str, Any]:
    return _get_json(
        SEC_COMPANYFACTS_URL.format(cik=cik),
        user_agent=user_agent,
        cache_path=cache_dir / f"{ticker}_companyfacts.json",
        refresh=refresh,
    )


def load_splits(ticker: str) -> pd.DataFrame:
    """Free stock-split events (date, ratio) from yfinance; empty when unavailable."""
    try:
        import yfinance as yf

        splits = yf.Ticker(ticker).splits
    except Exception:
        return pd.DataFrame(columns=["date", "ratio"])
    if splits is None or len(splits) == 0:
        return pd.DataFrame(columns=["date", "ratio"])
    index = pd.DatetimeIndex(splits.index)
    if index.tz is not None:
        index = index.tz_localize(None)
    frame = pd.DataFrame({"date": index.normalize(), "ratio": splits.to_numpy(dtype=float)})
    return frame.sort_values("date").reset_index(drop=True)


def extract_facts(ticker: str, cik: int, facts_json: dict[str, Any]) -> pd.DataFrame:
    """Long-format extract of every alias fact for the concepts this project uses."""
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


def fetch_ticker(ticker: str, cik: int, raw_dir: Path, cache_dir: Path, *, user_agent: str, refresh: bool) -> tuple[Path, str]:
    """Fetch SEC facts + splits for one ticker and write data/raw/edgar_<T>.csv."""
    path = raw_dir / f"edgar_{ticker}.csv"
    if path.exists() and not refresh:
        return path, "cached"
    facts = extract_facts(ticker, cik, load_companyfacts(ticker, cik, cache_dir, user_agent=user_agent, refresh=refresh))
    splits = load_splits(ticker)
    frame = pd.concat([facts, split_rows(ticker, cik, splits)], ignore_index=True) if not splits.empty else facts
    raw_dir.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    note = f"{len(facts)} SEC facts, {len(splits)} split events"
    return path, note


# ---------------------------------------------------------------------------
# Point-in-time feature construction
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
        {
            "end": annual["end"],
            "effective": annual["effective"],
            "value": annual["value_adj"],
            "priority": annual["alias_priority"] + 20,
            "kind": "annual",
        }
    )
    return pd.DataFrame(events), annual_events


def pit_flow_step(events: pd.DataFrame, annual_events: pd.DataFrame) -> pd.DataFrame:
    """Step series of TTM / latest quarter / YoY growth, each value known from its effective date."""
    frames = [f.assign(kind=f["kind"]) for f in (events, annual_events) if not f.empty]
    if not frames:
        return pd.DataFrame(columns=["effective", "ttm", "q", "yoy", "method", "n_q"])
    combined = pd.concat(frames, ignore_index=True)
    # Same effective date: higher alias priority (lower number) applied last wins.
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
        rows.append(
            {
                "effective": effective,
                "ttm": ttm,
                "q": quarter_state[ends[-1]] if ends else float("nan"),
                "yoy": yoy,
                "method": method,
                "n_q": len(ends),
            }
        )
    return pd.DataFrame(rows)


def pit_instant_step(facts: pd.DataFrame) -> pd.DataFrame:
    """Step series of the latest filed balance-sheet value (as-of, forward filled)."""
    frame = facts[["end", "effective", "value_adj", "alias_priority", "duration"]].dropna(subset=["end"])
    if frame.empty:
        return pd.DataFrame(columns=["effective", "value"])
    # Same effective date: high priority last (wins); for duration facts the
    # shortest window (the quarter, not YTD/annual) is applied last.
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
    methods: list[pd.DataFrame] = []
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
            methods.append(step.assign(concept=concept))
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
    timeline = timeline.sort_values("effective").ffill().reset_index(drop=True)
    return timeline


def add_fundamental_features(frame: pd.DataFrame, timeline: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Merge the as-of timeline into the trading frame and derive the fundamental ratios.

    Returns (modelling frame with FUND_COLS filled, pre-fill ratios, fundamental inputs);
    the last two feed the variance audit so price-driven variation is not confused
    with fundamental variation.
    """
    df = frame.sort_values("timestamp").reset_index(drop=True).copy()
    inputs = pd.DataFrame(index=df.index)
    ratios = pd.DataFrame(index=df.index)
    if timeline.empty:
        for col in FUND_COLS:
            df[col] = 0.0
        return df, ratios, inputs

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

    # Companies that never tag total liabilities (AMZN): Assets - Equity is the identity.
    liabilities = liabilities.where(liabilities.notna(), assets - equity)
    book_per_share = equity / shares.replace(0.0, np.nan)
    net_margin = net_income_ttm / revenue_ttm.replace(0.0, np.nan)
    debt_ratio = liabilities / assets.replace(0.0, np.nan)

    inputs = pd.DataFrame(
        {
            "input_eps_ttm": eps_ttm,
            "input_book_per_share": book_per_share,
            "input_debt_ratio": debt_ratio,
            "input_net_margin": net_margin,
            "input_revenue_yoy": revenue_yoy,
        }
    )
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
    return df, raw_ratios, inputs


# ---------------------------------------------------------------------------
# Variance audit
# ---------------------------------------------------------------------------


def _series_variation(series: pd.Series) -> dict[str, Any]:
    """Valid count, distinct values, and rows where an ffilled series changes."""
    valid = series.dropna()
    filled = series.ffill()
    if not valid.empty:
        filled = filled.loc[valid.index.min() :]
    diff = filled.diff()
    changes = int(((diff != 0) & diff.notna()).sum())
    return {
        "n_valid": int(valid.size),
        "first_valid": valid.index.min() if not valid.empty else None,
        "last_valid": valid.index.max() if not valid.empty else None,
        "n_distinct": int(valid.round(10).nunique()),
        "change_rows": changes,
        "change_share": changes / len(filled) if len(filled) else 0.0,
    }


def variance_table(ticker: str, ratios: pd.DataFrame, inputs: pd.DataFrame, dates: pd.Series) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for col in FUND_RATIO_COLS:
        feature = _series_variation(ratios[col])
        source = _series_variation(inputs[INPUT_FOR_FEATURE[col]])
        rows.append(
            {
                "ticker": ticker,
                "feature": col,
                "input": INPUT_FOR_FEATURE[col].removeprefix("input_"),
                "n_rows": int(len(ratios)),
                "n_valid": feature["n_valid"],
                "first_valid": dates.loc[feature["first_valid"]] if feature["first_valid"] is not None else None,
                "last_valid": dates.loc[feature["last_valid"]] if feature["last_valid"] is not None else None,
                "feature_distinct": feature["n_distinct"],
                "feature_change_share": feature["change_share"],
                "input_distinct": source["n_distinct"],
                "input_changes": source["change_rows"],
                "input_change_share": source["change_share"],
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Fold geometry / paired statistics (same as candidate_features_ab.py)
# ---------------------------------------------------------------------------


def effective_step(n_rows: int, *, train_size: int, test_size: int, embargo: int, max_folds: int | None) -> int:
    if max_folds and max_folds > 1:
        span = n_rows - train_size - embargo - test_size
        return max(1, span // (max_folds - 1))
    return 63


def fold_starts(n_rows: int, *, train_size: int, test_size: int, embargo: int, step: int) -> list[int]:
    starts: list[int] = []
    start = 0
    while start + train_size + embargo + test_size <= n_rows:
        starts.append(start)
        start += step
    return starts


def _stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "n": 0}
    return {"mean": float(arr.mean()), "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0, "n": int(len(arr))}


def paired_deltas(baseline: pd.DataFrame, treatment: pd.DataFrame) -> pd.DataFrame:
    keys = ["ticker", "period", "test_start", "test_end"]
    merged = baseline.merge(treatment, on=keys, suffixes=("_base", "_treat"), how="inner")
    out = merged[keys].copy()
    for metric in METRICS:
        if f"{metric}_base" in merged and f"{metric}_treat" in merged:
            out[f"delta_{metric}"] = pd.to_numeric(merged[f"{metric}_treat"], errors="coerce") - pd.to_numeric(merged[f"{metric}_base"], errors="coerce")
            out[f"base_{metric}"] = pd.to_numeric(merged[f"{metric}_base"], errors="coerce")
            out[f"treat_{metric}"] = pd.to_numeric(merged[f"{metric}_treat"], errors="coerce")
    return out


def summarize_deltas(deltas: pd.DataFrame) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if deltas.empty:
        return rows
    for ticker, sub in sorted(deltas.groupby("ticker", sort=True), key=lambda kv: str(kv[0])):
        row: dict[str, Any] = {"ticker": str(ticker), "scope": "ticker", "n_folds": int(len(sub))}
        for metric in METRICS:
            col = f"delta_{metric}"
            if col in sub:
                stats = _stats(sub[col])
                row[f"delta_{metric}_mean"] = stats["mean"]
                row[f"delta_{metric}_std"] = stats["std"]
                row[f"base_{metric}_mean"] = _stats(sub[f"base_{metric}"])["mean"] if f"base_{metric}" in sub else float("nan")
                row[f"treat_{metric}_mean"] = _stats(sub[f"treat_{metric}"])["mean"] if f"treat_{metric}" in sub else float("nan")
        rows.append(row)
    pooled: dict[str, Any] = {"ticker": "POOLED", "scope": "pooled_folds", "n_folds": int(len(deltas))}
    ticker_rows = [r for r in rows if r["scope"] == "ticker"]
    for metric in METRICS:
        col = f"delta_{metric}"
        if col in deltas:
            stats = _stats(deltas[col])
            pooled[f"delta_{metric}_mean"] = stats["mean"]
            pooled[f"delta_{metric}_std"] = stats["std"]
            pooled[f"delta_{metric}_ticker_mean_of_means"] = (
                float(np.nanmean([r[f"delta_{metric}_mean"] for r in ticker_rows if f"delta_{metric}_mean" in r])) if ticker_rows else float("nan")
            )
            pooled[f"delta_{metric}_worst_fold"] = float(pd.to_numeric(deltas[col], errors="coerce").min())
            pooled[f"base_{metric}_mean"] = _stats(deltas[f"base_{metric}"])["mean"] if f"base_{metric}" in deltas else float("nan")
            pooled[f"treat_{metric}_mean"] = _stats(deltas[f"treat_{metric}"])["mean"] if f"treat_{metric}" in deltas else float("nan")
    rows.append(pooled)
    return rows


def gate_verdict(summary: list[dict[str, Any]], *, n_paired: int) -> tuple[str, list[str]]:
    """Pre-registered I18-style gate (same thresholds as the prior fundamentals run)."""
    if n_paired < 3:
        return "not-testable", [f"only {n_paired} paired folds (< 3)"]
    pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
    ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
    d_auc = pooled.get("delta_auc_mean", float("nan"))
    d_acc = pooled.get("delta_accuracy_mean", float("nan"))
    d_auc_ticker_mean = pooled.get("delta_auc_ticker_mean_of_means", float("nan"))
    worst = pooled.get("delta_auc_worst_fold", float("nan"))
    positive = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
    reasons: list[str] = []
    if not (np.isfinite(d_auc) and d_auc >= ADOPT_MIN_DELTA_AUC):
        reasons.append(f"pooled mean dAUC {d_auc:+.4f} < +{ADOPT_MIN_DELTA_AUC:.3f}")
    if not (np.isfinite(d_acc) and d_acc >= 0):
        reasons.append(f"pooled mean dAccuracy {d_acc:+.4f} < 0")
    if not (np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= ADOPT_MIN_DELTA_AUC):
        reasons.append(f"ticker-mean dAUC {d_auc_ticker_mean:+.4f} < +{ADOPT_MIN_DELTA_AUC:.3f}")
    if positive < ADOPT_MIN_POSITIVE_TICKERS:
        reasons.append(f"dAUC > 0 in {positive}/{len(ticker_rows)} tickers (< {ADOPT_MIN_POSITIVE_TICKERS})")
    if not (np.isfinite(worst) and worst >= ADOPT_MIN_WORST_FOLD_AUC):
        reasons.append(f"worst-fold dAUC {worst:+.4f} < {ADOPT_MIN_WORST_FOLD_AUC:.3f}")
    return ("adopt-candidate" if not reasons else "no-lift"), reasons


def final_verdict(gate: str, gate_reasons: list[str], variance: pd.DataFrame, *, covered_test_rows: int, total_test_rows: int) -> tuple[str, str]:
    """Override a gate outcome when the features still cannot carry information."""
    if gate == "not-testable":
        return gate, "; ".join(gate_reasons)
    feature_rows = variance[variance["feature"].isin(FUND_RATIO_COLS)] if not variance.empty else pd.DataFrame()
    median_input_distinct = float(feature_rows.groupby("feature")["input_distinct"].median().median()) if not feature_rows.empty else 0.0
    covered_share = covered_test_rows / total_test_rows if total_test_rows else 0.0
    details = (
        f"median {median_input_distinct:.0f} distinct input values per feature, "
        f"{covered_test_rows}/{total_test_rows} test rows ({covered_share:.1%}) with any fundamental"
    )
    if median_input_distinct < NEAR_CONSTANT_MIN_INPUT_DISTINCT or covered_share < MIN_COVERED_TEST_SHARE:
        return "inconclusive", f"the fundamental component is near-constant ({details}); the A/B deltas are noise, not evidence against fundamentals"
    if gate == "adopt-candidate":
        return gate, f"all I18 gate criteria met ({details})"
    return "no-lift", "; ".join(gate_reasons) + f" ({details})"


def change_rows(frame: pd.DataFrame, cols: list[str]) -> int:
    # Sentinel fill so the first appearance of a value also counts as a change.
    diff = frame[cols].fillna(-1e30).diff()
    return int(((diff != 0) & diff.notna()).any(axis=1).sum())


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
        stamp = pd.Timestamp(value)
    except Exception:
        return str(value)
    return "—" if pd.isna(stamp) else str(stamp.date())


def _fmt_pct(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(number) else f"{number:.2%}"


def render_report(
    *,
    elapsed_s: float,
    args: argparse.Namespace,
    cik_rows: list[dict[str, Any]],
    tag_rows: list[dict[str, Any]],
    alignment_rows: list[dict[str, Any]],
    coverage: pd.DataFrame,
    variance: pd.DataFrame,
    summaries: list[dict[str, Any]],
    deltas: pd.DataFrame,
    fold_coverage: pd.DataFrame,
    gate: str,
    gate_reasons: list[str],
    verdict: str,
    verdict_reason: str,
    covered_test_rows: int,
    total_test_rows: int,
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# EDGAR fundamentals A/B (SEC XBRL, point-in-time) — walk-forward experiment")
    lines.append("")
    lines.append(
        "> **Experiment only.** Unblocks the fundamentals condition of the 2606.24575 / 1709.03226 adaptations with a real "
        "multi-year point-in-time feed. Nothing here is wired into production training, and no production file is touched."
    )
    lines.append("")
    lines.append("## Headline verdict")
    lines.append("")
    lines.append(f"**{verdict.upper()}** — {verdict_reason}.")
    lines.append("")
    lines.append(f"Pre-registered I18 gate: **{gate}**" + ("" if gate == "adopt-candidate" else f" ({'; '.join(gate_reasons)})") + ".")
    lines.append("")
    pooled = next((r for r in summaries if r.get("scope") == "pooled_folds"), {})
    lines.append(
        f"Pooled paired folds: dAUC {_fmt(pooled.get('delta_auc_mean'), True)}±{_fmt(pooled.get('delta_auc_std'))}, "
        f"dAccuracy {_fmt(pooled.get('delta_accuracy_mean'), True)}, dNet/fold {_fmt(pooled.get('delta_strategy_return_net_mean'), True)}, "
        f"dPosition changes/fold {_fmt(pooled.get('delta_position_changes_mean'), True)} (n={pooled.get('n_folds', 0)} folds)."
    )
    lines.append("")
    lines.append("## Data source and CIK map")
    lines.append("")
    lines.append(
        "SEC EDGAR XBRL company facts (`https://data.sec.gov/api/xbrl/companyfacts/`), free and keyless, with CIKs resolved from "
        "`https://www.sec.gov/files/company_tickers.json`. Every request declares a contact User-Agent and is spaced by "
        f"{SEC_MIN_INTERVAL_S:.1f}s (<= 10 req/s). SEC rejects github.com contact domains as undeclared automated tools (403), "
        "so the project-domain contact below is used."
    )
    lines.append("")
    lines.append(f"User-Agent for this run: `{args.user_agent}`.")
    lines.append("")
    lines.append("| ticker | CIK | entity | SEC facts kept | concepts found | split events |")
    lines.append("|---|---|---|---|---|---|")
    for row in cik_rows:
        lines.append(
            f"| {row['ticker']} | {row['cik']} | {row['title']} | {row['n_facts']} | {row['concepts']} | {row['n_splits']} |"
        )
    lines.append("")
    lines.append("## Tag mapping per ticker")
    lines.append("")
    lines.append(
        "Every alias fact is stored in `data/raw/edgar_<T>.csv`; at each filed date the highest-priority tag with a value for "
        "that period wins (priority order below). A company only ever contributes the tags it actually files."
    )
    lines.append("")
    lines.append("| ticker | concept | tags used (priority order: n facts, period range) |")
    lines.append("|---|---|---|")
    current = None
    for row in tag_rows:
        if row["ticker"] != current:
            current = row["ticker"]
        lines.append(f"| {row['ticker']} | {row['concept']} | {row['tags']} |")
    lines.append("")
    lines.append("Fallbacks that are not a plain tag swap (documented, not hidden):")
    lines.append("")
    for note in args.mapping_notes:
        lines.append(f"- {note}")
    lines.append("")
    lines.append("## Point-in-time alignment")
    lines.append("")
    lines.append(
        "A fact for period end E is used only from `filed + 1 calendar day` (filings are often disseminated after the close; the "
        "extra day is conservative). Trading rows are joined with `merge_asof(direction='backward')`, so a row can only see "
        "facts with effective date <= its own date. There is no fallback lag and no estimated announcement date: the filed date "
        "is the actual publication date carried by XBRL."
    )
    lines.append("")
    lines.append("| ticker | concept | period end | value | filed | effective | form | period→filed (days) |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for row in alignment_rows:
        lines.append(
            f"| {row['ticker']} | {row['concept']} | {_fmt_date(row['period_end'])} | {row['value']:.4g} | {_fmt_date(row['filed'])} "
            f"| {_fmt_date(row['effective'])} | {row['form']} | {row['lag_days']} |"
        )
    lines.append("")
    lines.append(
        f"Alignment check across all kept facts: {args.n_facts_total} facts, {args.n_facts_effective_after_filed} with "
        f"effective > filed, {args.n_facts_total - args.n_facts_effective_after_filed} used before filing; median "
        f"period-end → first-filed lag {args.median_filing_lag:.0f} days (10-Q/10-K statutory deadlines are 40-90 days; "
        "later re-filings of the same comparative period only make the data more conservative, never earlier)."
    )
    lines.append("")
    lines.append("## Coverage on the trading frame")
    lines.append("")
    lines.append(
        "Coverage is measured on the frozen interim rows after the fundamental merge. The 2007-2009 pre-XBRL era has no "
        "machine-readable facts (XBRL became mandatory in 2009-2011), which is a data-source boundary, not a gap we filled. "
        "GOOGL starts in 2015 because the CIK mandated by `company_tickers.json` is Alphabet Inc. (1652044, incorporated in "
        "2015); Google Inc.'s earlier filings live under predecessor CIK 1288776 and are deliberately not mixed in."
    )
    lines.append("")
    lines.append("| ticker | trading rows | rows with any fundamental | first fundamental | last fundamental | rows with all 5 | any-input change share |")
    lines.append("|---|---|---|---|---|---|---|")
    for _, row in coverage.iterrows():
        lines.append(
            f"| {row['ticker']} | {int(row['n_rows'])} | {int(row['n_covered'])} ({_fmt_pct(row['covered_share'])}) "
            f"| {_fmt_date(row['first_covered'])} | {_fmt_date(row['last_covered'])} | {int(row['n_all5'])} | {_fmt_pct(row['input_changes_per_day'])} |"
        )
    lines.append("")
    lines.append("## Feature variance (measured BEFORE the A/B)")
    lines.append("")
    lines.append(
        "The fundamental INPUT only moves when a filing arrives; the final ratio also moves daily through the price "
        "denominator. Both are reported so a daily-varying ratio is not mistaken for a varying fundamental. The prior "
        "yfinance attempt had 2-3 distinct input values over the whole history; this table is the check that the EDGAR feed "
        "actually fixed that."
    )
    lines.append("")
    lines.append(
        "| ticker | feature | input | valid rows | first valid | last valid | input distinct | input changes | input change share "
        "| ratio distinct | ratio change share |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for _, row in variance.iterrows():
        lines.append(
            f"| {row['ticker']} | {row['feature']} | {row['input']} | {int(row['n_valid'])}/{int(row['n_rows'])} "
            f"| {_fmt_date(row['first_valid'])} | {_fmt_date(row['last_valid'])} | {int(row['input_distinct'])} "
            f"| {int(row['input_changes'])} | {_fmt_pct(row['input_change_share'])} | {int(row['feature_distinct'])} "
            f"| {_fmt_pct(row['feature_change_share'])} |"
        )
    lines.append("")
    lines.append(
        "Variance summary: median input distinct values per feature "
        f"{float(variance.groupby('feature')['input_distinct'].median().median()):.0f}; max input change share "
        f"{_fmt_pct(float(variance['input_change_share'].max()))}; median ratio change share "
        f"{_fmt_pct(float(variance.groupby('feature')['feature_change_share'].median().median()))}."
    )
    lines.append("")
    lines.append("## A/B methodology")
    lines.append("")
    lines.append(
        f"- Data: `data/interim/features_<TICKER>_ml_ready.csv`; run: train={args.train_size}, test={args.test_size}, "
        f"max_folds={args.max_folds}, embargo={args.embargo} (= horizon {TARGET_HORIZON}), cost={args.cost_per_side * 10000:.0f} bps/side, "
        f"RF(n_estimators={args.n_estimators}, class_weight='balanced', seed={args.seed}). Elapsed wall time: {elapsed_s:.1f}s."
    )
    lines.append(
        "- Baseline = `available_feature_cols(df)` (36-column contract on frozen interim); treatment = baseline + the 6 fundamental columns."
    )
    lines.append(
        "- `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import), identical folds for both arms, "
        "16 folds per ticker spread evenly over the history; deltas paired per fold on ticker/period/test span."
    )
    lines.append(
        f"- Gate: adopt-candidate iff pooled mean dAUC >= +{ADOPT_MIN_DELTA_AUC:.3f} AND pooled mean dAccuracy >= 0 AND ticker-mean-of-means "
        f"dAUC >= +{ADOPT_MIN_DELTA_AUC:.3f} AND dAUC > 0 in >= {ADOPT_MIN_POSITIVE_TICKERS} tickers AND worst pooled-fold dAUC >= {ADOPT_MIN_WORST_FOLD_AUC:.3f}. "
        "If the features are near-constant the verdict is OVERRIDDEN to `inconclusive` (the gate result would be noise)."
    )
    lines.append("")
    lines.append("## A/B results")
    lines.append("")
    lines.append("| ticker | folds | base AUC | treat AUC | dAUC mean±std | base acc | dAcc mean±std | dNet/fold mean±std | dPos.changes mean±std |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for row in summaries:
        label = row["ticker"] if row.get("scope") == "ticker" else "**POOLED (folds)**"
        lines.append(
            f"| {label} | {row['n_folds']} | {_fmt(row.get('base_auc_mean'))} | {_fmt(row.get('treat_auc_mean'))} "
            f"| {_fmt(row.get('delta_auc_mean'), True)}±{_fmt(row.get('delta_auc_std'))} | {_fmt(row.get('base_accuracy_mean'))} "
            f"| {_fmt(row.get('delta_accuracy_mean'), True)}±{_fmt(row.get('delta_accuracy_std'))} "
            f"| {_fmt(row.get('delta_strategy_return_net_mean'), True)}±{_fmt(row.get('delta_strategy_return_net_std'))} "
            f"| {_fmt(row.get('delta_position_changes_mean'), True)}±{_fmt(row.get('delta_position_changes_std'))} |"
        )
    lines.append("")
    if total_test_rows:
        folds_with_test = int((fold_coverage["test_fund_rows"] > 0).sum())
        folds_with_train = int((fold_coverage["train_changes"] > 0).sum())
        lines.append(
            f"Fundamental coverage in the A/B: {covered_test_rows}/{total_test_rows} test rows ({covered_test_rows / total_test_rows:.1%}) have any fundamental; "
            f"{folds_with_test}/{len(fold_coverage)} folds have fundamentals in the test span and {folds_with_train}/{len(fold_coverage)} in the train window."
        )
    lines.append("")
    lines.append("## Per-fold paired deltas (appendix)")
    lines.append("")
    lines.append("`test_fund_rows` = test rows with a fundamental available; `train_changes` = train rows where any fundamental input changes.")
    lines.append("")
    lines.append("| ticker | period | test_start | test_fund_rows | train_changes | base AUC | treat AUC | dAUC | dAcc | dNet |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for _, row in deltas.sort_values(["ticker", "period"]).iterrows():
        coverage_row = fold_coverage[(fold_coverage["ticker"] == row["ticker"]) & (fold_coverage["period"] == row["period"])]
        cov = coverage_row.iloc[0] if not coverage_row.empty else {}
        lines.append(
            f"| {row['ticker']} | {int(row['period'])} | {_fmt_date(row['test_start'])} | {int(cov.get('test_fund_rows', 0))} "
            f"| {int(cov.get('train_changes', 0))} | {_fmt(row.get('base_auc'))} | {_fmt(row.get('treat_auc'))} "
            f"| {_fmt(row.get('delta_auc'), True)} | {_fmt(row.get('delta_accuracy'), True)} | {_fmt(row.get('delta_strategy_return_net'), True)} |"
        )
    lines.append("")
    lines.append("## Limitations (honest)")
    lines.append("")
    limitations = [
        (
            "XBRL starts around 2009: the 2007-2009 rows of the price history have no machine-readable "
            "fundamentals and are sentinel-filled with `fund_available=0`."
        ),
        (
            "Prices in the interim files are adjusted (splits AND dividends). Split factors are applied to "
            "per-share fundamentals; the dividend adjustment remains a slow residual bias in the "
            "price-denominated ratios."
        ),
        (
            "Quarterly values are the numbers as filed at the time (point-in-time), including restatements "
            "only from the date they were filed; this is the intended behaviour, not a bug."
        ),
        (
            "TTM uses the last 4 quarter ends when they span ~1 year, else the last annual value, else the "
            "last quarter annualized; the method is recorded per row in the timeline."
        ),
        (
            "10-Q/10-K filed dates can precede the earnings call by a day or follow it; `filed + 1 day` is "
            "the conservative bound, not an exchange-timestamp reconstruction."
        ),
        (
            "META has no balance-sheet share count in companyfacts (weighted-average shares used); AMZN "
            "never tags total liabilities (Assets - Equity used); both are documented above."
        ),
        (
            "A no-lift result would mean the 5-day tree does not improve with these slow ratios under this "
            "protocol; it is not evidence that value investing does not work at longer horizons."
        ),
    ]
    for limitation in limitations:
        lines.append(f"- {limitation}")
    lines.append("")
    if notes:
        lines.append("## Execution notes")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/edgar_fundamentals_ab.py --fetch   # SEC + splits, write data/raw/edgar_*.csv, run A/B")
    lines.append("uv run python docs/research/edgar_fundamentals_ab.py           # cached CSVs + A/B")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="edgar_fundamentals_ab",
        description="SEC EDGAR point-in-time fundamentals: fetch, align, variance audit, paired walk-forward A/B. Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=list(TICKERS))
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--cache-dir", type=Path, default=Path(tempfile.gettempdir()) / "edgar_cache")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--fetch", action="store_true", help="Fetch SEC company facts (and splits) over the network.")
    parser.add_argument("--refetch", action="store_true", help="Overwrite cached JSON/CSV when fetching.")
    parser.add_argument("--user-agent", default=DEFAULT_USER_AGENT, help="Declared contact User-Agent sent to SEC.")
    parser.add_argument("--embargo", type=int, default=DEFAULT_EMBARGO)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--train-size", type=int, default=DEFAULT_TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=DEFAULT_TEST_SIZE)
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)

    started = time.time()
    from walk_forward_canonical import enforce_embargo, run_walk_forward_for_frame

    embargo = enforce_embargo(args.embargo, TARGET_HORIZON)
    tickers = [t.upper() for t in args.tickers]
    notes: list[str] = []

    # ---- Pass 1: raw data (fetch or cache) ----
    cik_map: dict[str, dict[str, Any]] = {}
    if args.fetch:
        cik_map = load_cik_map(args.cache_dir, user_agent=args.user_agent, refresh=args.refetch)
    raw_by_ticker: dict[str, pd.DataFrame] = {}
    for ticker in tickers:
        if args.fetch:
            if ticker not in cik_map:
                notes.append(f"{ticker}: no CIK in SEC company_tickers.json; skipped.")
                continue
            path, note = fetch_ticker(
                ticker,
                cik_map[ticker]["cik"],
                args.raw_dir,
                args.cache_dir,
                user_agent=args.user_agent,
                refresh=args.refetch,
            )
            notes.append(f"{ticker}: fetch -> {path.name} ({note}).")
        raw = load_raw(args.raw_dir, ticker)
        if raw.empty:
            notes.append(f"{ticker}: no EDGAR CSV; skipped.")
            continue
        raw_by_ticker[ticker] = raw

    if not raw_by_ticker:
        notes.append("No EDGAR data available; run with --fetch first.")

    # ---- Pass 2: per-ticker features + variance audit ----
    cik_rows: list[dict[str, Any]] = []
    tag_rows: list[dict[str, Any]] = []
    alignment_rows: list[dict[str, Any]] = []
    coverage_rows: list[dict[str, Any]] = []
    variance_parts: list[pd.DataFrame] = []
    fold_cov_parts: list[pd.DataFrame] = []
    prepared: dict[str, dict[str, Any]] = {}
    n_facts_total = 0
    n_facts_effective_after_filed = 0
    original_lags: list[float] = []

    for ticker in sorted(raw_by_ticker):
        raw = raw_by_ticker[ticker]
        facts, splits = prepare_facts(raw)
        if facts.empty:
            notes.append(f"{ticker}: EDGAR CSV has no usable facts; skipped.")
            continue
        n_facts_total += len(facts)
        n_facts_effective_after_filed += int((facts["effective"] > facts["filed"]).sum())

        cik_value = int(facts["cik"].dropna().iloc[0]) if facts["cik"].notna().any() else ""
        title = cik_map.get(ticker, {}).get("title", "")
        cik_rows.append(
            {
                "ticker": ticker,
                "cik": cik_value,
                "title": title,
                "n_facts": len(facts),
                "concepts": ", ".join(sorted(facts["concept"].unique())),
                "n_splits": len(splits),
            }
        )
        for concept, group in facts.groupby("concept", sort=True):
            parts = []
            for tag, sub in group.groupby(["alias_priority", "tag"], sort=True):
                parts.append(
                    f"{tag[1]} ({len(sub)}; {sub['end'].min().date()}..{sub['end'].max().date()})"
                )
            tag_rows.append({"ticker": ticker, "concept": concept, "tags": " > ".join(parts)})

        timeline = build_timeline(facts)

        # Alignment proof: the ORIGINAL disclosure of the first and last revenue
        # period (earliest filed version of each period, not later comparatives).
        revenue = facts[facts["concept"] == "revenue"]
        original = revenue.sort_values("filed").groupby("end", as_index=False).first()
        for label, group in (("first period", original.sort_values("end").head(1)), ("last period", original.sort_values("end").tail(1))):
            if group.empty:
                continue
            row = group.iloc[0]
            alignment_rows.append(
                {
                    "ticker": ticker,
                    "concept": f"revenue ({label})",
                    "period_end": row["end"],
                    "value": float(row["value_adj"]),
                    "filed": row["filed"],
                    "effective": row["effective"],
                    "form": row["form"],
                    "lag_days": int((row["filed"] - row["end"]).days),
                }
            )
        original_lags.extend((original["filed"] - original["end"]).dt.days.tolist())

        interim_path = args.interim_dir / f"features_{ticker}_ml_ready.csv"
        if not interim_path.exists():
            notes.append(f"{ticker}: no interim file; skipped.")
            continue
        interim = pd.read_csv(interim_path, parse_dates=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
        featured, raw_ratios, inputs = add_fundamental_features(interim, timeline)

        variance = pd.DataFrame(variance_table(ticker, raw_ratios, inputs, featured["timestamp"]))
        variance_parts.append(variance)

        coverage_rows.append(
            {
                "ticker": ticker,
                "n_rows": len(featured),
                "n_covered": int(featured[FUND_FLAG_COL].sum()),
                "covered_share": float(featured[FUND_FLAG_COL].mean()),
                "first_covered": featured.loc[featured[FUND_FLAG_COL] == 1, "timestamp"].min(),
                "last_covered": featured.loc[featured[FUND_FLAG_COL] == 1, "timestamp"].max(),
                "n_all5": int(inputs.notna().all(axis=1).sum()),
                "input_changes_per_day": float(inputs.fillna(-1e30).diff().ne(0).any(axis=1).sum() / len(featured)),
            }
        )

        baseline_cols = available_feature_cols(featured)
        combined = pd.concat([featured, inputs], axis=1)
        common = combined.dropna(subset=[*baseline_cols, "close", "target", "timestamp"]).reset_index(drop=True)
        step = effective_step(len(common), train_size=args.train_size, test_size=args.test_size, embargo=embargo, max_folds=args.max_folds)
        starts = fold_starts(len(common), train_size=args.train_size, test_size=args.test_size, embargo=embargo, step=step)
        starts = starts[: args.max_folds] if args.max_folds else starts

        coverage_folds: list[dict[str, Any]] = []
        input_cols = list(inputs.columns)
        for period, start in enumerate(starts):
            train = common.iloc[start : start + args.train_size]
            test = common.iloc[start + args.train_size + embargo : start + args.train_size + embargo + args.test_size]
            coverage_folds.append(
                {
                    "ticker": ticker,
                    "period": period,
                    "test_fund_rows": int(test[FUND_FLAG_COL].sum()) if FUND_FLAG_COL in test else 0,
                    "train_changes": change_rows(train, input_cols),
                    "n_test": int(len(test)),
                }
            )
        fold_cov_parts.append(pd.DataFrame(coverage_folds))

        prepared[ticker] = {
            "common": common,
            "baseline_cols": baseline_cols,
            "treatment_cols": [*baseline_cols, *FUND_COLS],
            "step": step,
        }
        notes.append(
            f"{ticker}: interim rows {len(interim)} common-valid {len(common)} timeline rows {len(timeline)} "
            f"baseline cols {len(baseline_cols)} treatment cols {len(baseline_cols) + len(FUND_COLS)} step {step} folds {len(starts)}."
        )

    variance_all = pd.concat(variance_parts, ignore_index=True) if variance_parts else pd.DataFrame()
    fold_coverage = pd.concat(fold_cov_parts, ignore_index=True) if fold_cov_parts else pd.DataFrame()
    coverage = pd.DataFrame(coverage_rows)

    # ---- Pass 3: A/B ----
    parts: list[pd.DataFrame] = []
    for ticker in sorted(prepared):
        item = prepared[ticker]
        base = run_walk_forward_for_frame(
            item["common"],
            item["baseline_cols"],
            ticker=ticker,
            train_size=args.train_size,
            test_size=args.test_size,
            step_size=item["step"],
            embargo=embargo,
            horizon=TARGET_HORIZON,
            cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators,
            random_state=args.seed,
            max_folds=args.max_folds,
        )
        treat = run_walk_forward_for_frame(
            item["common"],
            item["treatment_cols"],
            ticker=ticker,
            train_size=args.train_size,
            test_size=args.test_size,
            step_size=item["step"],
            embargo=embargo,
            horizon=TARGET_HORIZON,
            cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators,
            random_state=args.seed,
            max_folds=args.max_folds,
        )
        if base.empty or treat.empty:
            notes.append(f"{ticker}: A/B produced 0 folds in one arm.")
            continue
        parts.append(paired_deltas(base, treat))
    deltas = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    summaries = summarize_deltas(deltas)
    gate, gate_reasons = gate_verdict(summaries, n_paired=int(len(deltas)))
    covered_test_rows = int(fold_coverage["test_fund_rows"].sum()) if not fold_coverage.empty else 0
    total_test_rows = int(fold_coverage["n_test"].sum()) if not fold_coverage.empty else 0
    verdict, verdict_reason = final_verdict(gate, gate_reasons, variance_all, covered_test_rows=covered_test_rows, total_test_rows=total_test_rows)

    mapping_notes = [
        (
            "META: no `CommonStockSharesOutstanding` and no dei cover-page share count in companyfacts; "
            "`WeightedAverageNumberOfSharesOutstandingBasic` is used (documented approximation for book-per-share)."
        ),
        (
            "AMZN: `us-gaap:Liabilities` is never tagged; total liabilities are derived from the accounting "
            "identity `Assets - StockholdersEquity` (Assets == LiabilitiesAndStockholdersEquity)."
        ),
        "GOOGL: no dei share count; `CommonStockSharesOutstanding` (all classes) is used.",
        "NVDA: balance-sheet `CommonStockSharesOutstanding` exists only for part of the history; dei cover-page count fills the rest.",
        (
            "Per-share EPS and share counts are converted to the price series' split basis with the split events "
            "stored in the raw CSV (source=yfinance); monetary values (revenue, net income, equity, assets, "
            "liabilities) are split-invariant and left as filed."
        ),
    ]
    args.mapping_notes = mapping_notes
    args.n_facts_total = n_facts_total
    args.n_facts_effective_after_filed = n_facts_effective_after_filed
    args.median_filing_lag = float(np.median(original_lags)) if original_lags else float("nan")

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        cik_rows=cik_rows,
        tag_rows=tag_rows,
        alignment_rows=alignment_rows,
        coverage=coverage,
        variance=variance_all,
        summaries=summaries,
        deltas=deltas,
        fold_coverage=fold_coverage,
        gate=gate,
        gate_reasons=gate_reasons,
        verdict=verdict,
        verdict_reason=verdict_reason,
        covered_test_rows=covered_test_rows,
        total_test_rows=total_test_rows,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"edgar_fundamentals_ab elapsed={elapsed:.1f}s embargo={embargo} cost_per_side={args.cost_per_side}")
    if not variance_all.empty:
        for feature, group in variance_all.groupby("feature"):
            print(
                f"  variance {feature}: median input distinct {group['input_distinct'].median():.0f}, "
                f"max input change share {group['input_change_share'].max():.2%}, "
                f"median ratio change share {group['feature_change_share'].median():.2%}, valid rows {int(group['n_valid'].sum())}"
            )
    print(
        f"verdict={verdict} gate={gate} pooled_dAUC={_fmt(pooled_delta(summaries, 'auc'), True)} "
        f"dACC={_fmt(pooled_delta(summaries, 'accuracy'), True)} dNet={_fmt(pooled_delta(summaries, 'strategy_return_net'), True)} "
        f"folds={len(deltas)} covered_test_rows={covered_test_rows}/{total_test_rows}"
    )
    print(f"report written to {args.output}")
    return 0


def pooled_delta(summaries: list[dict[str, Any]], metric: str) -> float:
    pooled = next((r for r in summaries if r.get("scope") == "pooled_folds"), {})
    return pooled.get(f"delta_{metric}_mean", float("nan"))


if __name__ == "__main__":
    raise SystemExit(main())
