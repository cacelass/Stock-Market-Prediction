"""Fundamentals A/B: free yfinance fundamentals on the canonical baseline (EXPERIMENT ONLY).

Motivation
----------
The two paper adaptations of arXiv 2606.24575 and 1709.03226 are both
CONDITIONAL on a fundamentals feed the project did not have. This script gets
one for free (yfinance is already a project dependency), saves it raw per
ticker, derives past-only ratio features and runs the standard paired
walk-forward A/B (baseline vs +fundamentals) on the frozen interim files.

What is fetched per ticker (raw, saved to ``data/raw/fundamentals_<T>.csv``)
---------------------------------------------------------------------------
Long format, one row per value:
``ticker, record_type, period_end, announcement_date, alignment, field, value``

- ``income_statement``: Operating Revenue, Gross Profit, Net Income,
  Net Income Common Stockholders (whatever yfinance exposes).
- ``balance_sheet``: Total Debt, Stockholders Equity, Common Stock Equity,
  Ordinary Shares Number, Share Issued, Total Assets.
- ``earnings_date``: the full ``Ticker.earnings_dates`` table (past and
  future), when the optional ``lxml`` dependency is importable.
- ``info_snapshot``: ``Ticker.info`` ratios (trailingPE, priceToBook,
  marketCap, sharesOutstanding, bookValue, trailingEps, forwardPE,
  debtToEquity, returnOnEquity, profitMargins, revenueGrowth,
  earningsGrowth) stamped with the fetch date.

Availability is declared, not assumed: the free endpoint serves only the
last ~5-7 quarters per statement (measured per ticker in the report), so the
fundamental history covers roughly the last 1-2 years of a ~19-year price
series. ``info`` is a TODAY snapshot (no history), so it is saved for
completeness but NEVER used as a feature - using it historically would be
lookahead by construction.

Point-in-time alignment (lookahead risk, documented exactly)
-----------------------------------------------------------
yfinance quarterly statements are stamped with the PERIOD END date, not the
date the numbers became public. Joining on period end would leak future
information into the past. Alignment implemented here:

1. For each period end, take the FIRST earnings announcement date strictly
   after it and not after the fetch date (an actual past announcement, never
   a future estimate).
2. The values become usable from the NEXT business day (announcements are
   typically at 16:00 ET, after the close of that day).
3. If no announcement date is available for a quarter, align it to
   period_end + 45 calendar days and label the run
   "optimistic alignment - upper bound".

Every statement row in the raw CSV carries its ``announcement_date`` and the
``alignment`` method used, so the shift is auditable.

Features (past-only, forward filled from the last ANNOUNCED quarter)
--------------------------------------------------------------------
- ``fund_earnings_yield``: quarterly net income / shares / close (= EPS_q / price)
- ``fund_book_to_price``: book equity / shares / close
- ``fund_debt_to_equity``: total debt / book equity
- ``fund_revenue_growth_yoy``: revenue_q / revenue_{q-4} - 1
- ``fund_net_margin``: quarterly net income / quarterly revenue
- ``fund_available``: 1 once any fundamental is public, else 0

Single-quarter values (the literal definitions above), not TTM: with 5-7
quarters the only 4-consecutive-quarter window ends after the interim series
does, so TTM would have zero usable rows (measured in the report). Before the
first announcement the ratios are undefined: they are filled with 0.0
(neutral sentinel, never a future value) and ``fund_available`` lets the tree
separate that state. Rows are NOT dropped on fundamental NaN: with
fundamentals covering only the tail of the series, common-valid dropping
would leave no fold at all (documented protocol deviation from
candidate_features_ab.py, which drops candidate-NaN rows from both arms).

A/B protocol (same folds/estimator/costs as docs/research/candidate_features_ab.py)
----------------------------------------------------------------------------------
- Data: ``data/interim/features_<TICKER>_ml_ready.csv``; baseline columns are
  exactly ``available_feature_cols(df)`` (the 36-column contract on frozen
  interim).
- ``run_walk_forward_for_frame`` (read-only import): train=500 / test=63,
  embargo=5 (= horizon), 15 bps/side, RF(100, class_weight="balanced",
  seed=42), 16 folds per ticker spread evenly over the history.
- Metrics per fold: accuracy, AUC, net/gross strategy return, cost,
  position changes. Deltas paired per fold (treatment - baseline).

Verdict rule
------------
The I18-style gate is pre-registered: adopt-candidate iff pooled mean
ΔAUC >= +0.005 AND pooled mean Δaccuracy >= 0 AND ticker-mean-of-means
ΔAUC >= +0.005 AND ΔAUC > 0 in >= 4 tickers AND worst pooled-fold
ΔAUC >= -0.02. If the fundamental component is near-constant (measured per
feature: distinct values of the fundamental input and the share of rows where
it changes, reported separately from daily price variation), a gate outcome is
noise: the verdict is ``inconclusive`` - the features cannot matter with this
coverage, which is NOT evidence against fundamentals. ``no-lift`` is reserved
for features that actually vary.

Usage:
    uv run --with lxml python docs/research/fundamentals_ab.py --fetch   # network fetch
    uv run python docs/research/fundamentals_ab.py                        # cached raw CSVs
"""

from __future__ import annotations

import argparse
import sys
import time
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
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "fundamentals_ab_report.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 16
DEFAULT_SEED = 42

FALLBACK_LAG_DAYS = 45
YOY_MIN_DAYS = 300
YOY_MAX_DAYS = 430

INCOME_FIELDS = ("Operating Revenue", "Gross Profit", "Net Income", "Net Income Common Stockholders")
BALANCE_FIELDS = ("Total Debt", "Stockholders Equity", "Common Stock Equity", "Ordinary Shares Number", "Share Issued", "Total Assets")
INFO_FIELDS = (
    "trailingPE",
    "priceToBook",
    "marketCap",
    "sharesOutstanding",
    "bookValue",
    "trailingEps",
    "forwardPE",
    "debtToEquity",
    "returnOnEquity",
    "profitMargins",
    "revenueGrowth",
    "earningsGrowth",
)

FUND_RATIO_COLS = ["fund_earnings_yield", "fund_book_to_price", "fund_debt_to_equity", "fund_revenue_growth_yoy", "fund_net_margin"]
FUND_FLAG_COL = "fund_available"
FUND_COLS = [*FUND_RATIO_COLS, FUND_FLAG_COL]

METRICS = ["auc", "accuracy", "strategy_return_net", "strategy_return_gross", "position_changes", "cost"]

ADOPT_MIN_DELTA_AUC = 0.005
ADOPT_MIN_POSITIVE_TICKERS = 4
ADOPT_MIN_WORST_FOLD_AUC = -0.02
NEAR_CONSTANT_MAX_CHANGE_SHARE = 0.05
MIN_COVERED_TEST_SHARE = 0.10


# ---------------------------------------------------------------------------
# Fetch (network; only with --fetch)
# ---------------------------------------------------------------------------


def _statement_rows(ticker: str, record_type: str, table: pd.DataFrame | None, fields: tuple[str, ...]) -> list[dict[str, Any]]:
    """Flatten one yfinance statement into long rows (NaN values skipped)."""
    rows: list[dict[str, Any]] = []
    if table is None or table.empty:
        return rows
    for period_end in table.columns:
        period = pd.Timestamp(period_end).normalize()
        for field in fields:
            if field not in table.index:
                continue
            series = table.loc[field]
            if isinstance(series, pd.DataFrame):  # duplicated index label
                series = series.iloc[0]
            value = pd.to_numeric(pd.Series([series.get(period_end)]), errors="coerce").iloc[0]
            if pd.isna(value):
                continue
            rows.append(
                {
                    "ticker": ticker,
                    "record_type": record_type,
                    "period_end": period,
                    "announcement_date": pd.NaT,
                    "alignment": "",
                    "field": field,
                    "value": float(value),
                }
            )
    return rows


def _earnings_dates(ticker_obj: Any) -> tuple[list[pd.Timestamp], str]:
    """Return sorted announcement dates (date granularity) plus a diagnostic note."""
    try:
        table = ticker_obj.earnings_dates
    except Exception as exc:  # missing lxml, network error, endpoint change...
        return [], f"earnings_dates unavailable ({type(exc).__name__}: {exc})"
    if table is None or table.empty:
        return [], "earnings_dates empty"
    index = pd.DatetimeIndex(table.index)
    if index.tz is not None:
        index = index.tz_convert("America/New_York")
    dates = sorted({pd.Timestamp(d).normalize().tz_localize(None) for d in index})
    return dates, f"earnings_dates: {len(dates)} dates {dates[0].date()} .. {dates[-1].date()}"


def align_announcement(period_end: pd.Timestamp, earnings_dates: list[pd.Timestamp], fetch_date: pd.Timestamp) -> tuple[pd.Timestamp, str]:
    """First actual announcement after period end (<= fetch date), else period_end + 45d."""
    candidates = [d for d in earnings_dates if period_end < d <= fetch_date]
    if candidates:
        return min(candidates), "earnings_date"
    return period_end + pd.Timedelta(days=FALLBACK_LAG_DAYS), "fallback_45d"


def fetch_ticker(ticker: str, raw_dir: Path, fetch_date: pd.Timestamp, *, refetch: bool = False) -> tuple[Path, str]:
    """Fetch/save one ticker's raw fundamentals CSV (idempotent unless refetch)."""
    path = raw_dir / f"fundamentals_{ticker}.csv"
    if path.exists() and not refetch:
        return path, "cached"

    import yfinance as yf

    obj = yf.Ticker(ticker)
    rows: list[dict[str, Any]] = []
    rows += _statement_rows(ticker, "income_statement", obj.quarterly_income_stmt, INCOME_FIELDS)
    rows += _statement_rows(ticker, "balance_sheet", obj.quarterly_balance_sheet, BALANCE_FIELDS)

    earnings_dates, earnings_note = _earnings_dates(obj)
    for date in earnings_dates:
        rows.append(
            {
                "ticker": ticker,
                "record_type": "earnings_date",
                "period_end": pd.NaT,
                "announcement_date": date,
                "alignment": "earnings_date",
                "field": "earnings_date",
                "value": np.nan,
            }
        )

    info_note = "info: unavailable"
    try:
        info = obj.info or {}
        kept = {k: info.get(k) for k in INFO_FIELDS if info.get(k) is not None}
        for key, value in kept.items():
            try:
                numeric = float(value)
            except (TypeError, ValueError):
                continue
            rows.append(
                {
                    "ticker": ticker,
                    "record_type": "info_snapshot",
                    "period_end": pd.NaT,
                    "announcement_date": fetch_date,
                    "alignment": "snapshot",
                    "field": key,
                    "value": numeric,
                }
            )
        info_note = f"info snapshot: {len(kept)} fields"
    except Exception as exc:
        info_note = f"info unavailable ({type(exc).__name__}: {exc})"

    frame = pd.DataFrame(rows)
    if frame.empty:
        return path, "no rows fetched"
    statement = frame["record_type"].isin(["income_statement", "balance_sheet"])
    for period_end, group in frame[statement].groupby("period_end"):
        announcement, method = align_announcement(pd.Timestamp(period_end), earnings_dates, fetch_date)
        frame.loc[group.index, "announcement_date"] = announcement
        frame.loc[group.index, "alignment"] = method
    raw_dir.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, date_format="%Y-%m-%d")
    note = f"{earnings_note}; {info_note}; statement rows {int(statement.sum())}"
    return path, note


# ---------------------------------------------------------------------------
# Loading / quarter table / features
# ---------------------------------------------------------------------------


def load_raw(raw_dir: Path, ticker: str) -> pd.DataFrame:
    path = raw_dir / f"fundamentals_{ticker}.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, parse_dates=["period_end", "announcement_date"])


def quarter_table(raw: pd.DataFrame) -> pd.DataFrame:
    """Wide per-period-end table (statement fields + announcement metadata)."""
    statement = raw[raw["record_type"].isin(["income_statement", "balance_sheet"])].copy()
    if statement.empty:
        return pd.DataFrame()
    wide = statement.pivot_table(index="period_end", columns="field", values="value", aggfunc="last")
    meta = statement.groupby("period_end")[["announcement_date", "alignment"]].first()
    return wide.join(meta).sort_index()


def _first_col(table: pd.DataFrame, *names: str) -> pd.Series:
    for name in names:
        if name in table.columns:
            return pd.to_numeric(table[name], errors="coerce")
    return pd.Series(np.nan, index=table.index, dtype=float)


def _year_over_year(values: pd.Series) -> pd.Series:
    """q / q-4 - 1 only when the two periods are ~one year apart."""
    out = pd.Series(np.nan, index=values.index, dtype=float)
    dates = list(values.index)
    for i in range(4, len(values)):
        if pd.isna(values.iloc[i]) or pd.isna(values.iloc[i - 4]):
            continue
        if not (YOY_MIN_DAYS <= (dates[i] - dates[i - 4]).days <= YOY_MAX_DAYS):
            continue
        previous = values.iloc[i - 4]
        if previous == 0:
            continue
        out.iloc[i] = float(values.iloc[i] / previous - 1.0)
    return out


def derive_quarters(table: pd.DataFrame) -> pd.DataFrame:
    """Per-quarter derived values plus the point-in-time effective date."""
    out = pd.DataFrame(index=table.index)
    revenue = _first_col(table, "Operating Revenue")
    net_income = _first_col(table, "Net Income", "Net Income Common Stockholders")
    equity = _first_col(table, "Stockholders Equity", "Common Stock Equity")
    debt = _first_col(table, "Total Debt")
    shares = _first_col(table, "Ordinary Shares Number", "Share Issued")
    out["revenue"] = revenue
    out["net_income"] = net_income
    out["equity"] = equity
    out["debt"] = debt
    out["shares"] = shares
    out["revenue_yoy"] = _year_over_year(revenue)
    out["eps_q"] = net_income / shares
    out["book_per_share"] = equity / shares
    out["debt_to_equity"] = debt / equity
    out["net_margin"] = net_income / revenue
    out["announcement_date"] = table["announcement_date"]
    out["alignment"] = table["alignment"]
    effective = []
    for period_end, row in out.iterrows():
        if row["alignment"] == "earnings_date" and pd.notna(row["announcement_date"]):
            effective.append(pd.Timestamp(row["announcement_date"]) + pd.offsets.BDay(1))
        else:
            effective.append(pd.Timestamp(period_end) + pd.Timedelta(days=FALLBACK_LAG_DAYS))
    out["effective_date"] = effective
    return out


INPUT_FOR_FEATURE = {
    "fund_earnings_yield": "eps_q",
    "fund_book_to_price": "book_per_share",
    "fund_debt_to_equity": "debt_to_equity",
    "fund_revenue_growth_yoy": "revenue_yoy",
    "fund_net_margin": "net_margin",
}


def add_fundamental_features(frame: pd.DataFrame, quarters: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Merge announced quarters as-of each date and compute past-only ratios.

    Returns (frame with FUND_COLS filled for modelling, pre-fill ratio frame,
    pre-price fundamental inputs) all indexed like ``frame``; the last two feed
    the variance audit so price-driven and fundamental-driven variation are
    reported separately.
    """
    df = frame.sort_values("timestamp").reset_index(drop=True).copy()
    if quarters.empty:
        for col in FUND_COLS:
            df[col] = 0.0
        empty = pd.DataFrame(index=df.index)
        return df, empty, empty

    usable = quarters.dropna(subset=["effective_date"]).sort_values("effective_date")
    usable = usable.drop_duplicates("effective_date", keep="last")
    right = usable[["effective_date", "eps_q", "book_per_share", "debt_to_equity", "net_margin", "revenue_yoy"]].reset_index(drop=True)
    merged = pd.merge_asof(df, right, left_on="timestamp", right_on="effective_date", direction="backward")

    inputs = merged[["eps_q", "book_per_share", "debt_to_equity", "net_margin", "revenue_yoy"]].copy()
    raw_features = pd.DataFrame(
        {
            "fund_earnings_yield": inputs["eps_q"] / merged["close"],
            "fund_book_to_price": inputs["book_per_share"] / merged["close"],
            "fund_debt_to_equity": inputs["debt_to_equity"],
            "fund_revenue_growth_yoy": inputs["revenue_yoy"],
            "fund_net_margin": inputs["net_margin"],
        },
        index=df.index,
    )
    df[FUND_RATIO_COLS] = raw_features
    df[FUND_FLAG_COL] = raw_features.notna().any(axis=1).astype(int)
    df[FUND_RATIO_COLS] = df[FUND_RATIO_COLS].fillna(0.0)
    df = df.drop(columns=["effective_date", "eps_q", "book_per_share", "debt_to_equity", "net_margin", "revenue_yoy"], errors="ignore")
    return df, raw_features, inputs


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
        "first_valid": valid.index.min() if not valid.empty else pd.NaT,
        "last_valid": valid.index.max() if not valid.empty else pd.NaT,
        "n_distinct": int(valid.round(10).nunique()),
        "std": float(valid.std(ddof=1)) if valid.size > 1 else float("nan"),
        "min": float(valid.min()) if not valid.empty else float("nan"),
        "max": float(valid.max()) if not valid.empty else float("nan"),
        "change_rows": changes,
        "change_share": changes / len(filled) if len(filled) else 0.0,
    }


def _date_at(index: Any, dates: pd.Series) -> Any:
    """Map a frame row position to its timestamp (NaT when undefined)."""
    if index is None or pd.isna(index):
        return pd.NaT
    try:
        return pd.Timestamp(dates.loc[index])
    except Exception:
        return pd.NaT


def variance_table(ticker: str, raw_features: pd.DataFrame, inputs: pd.DataFrame, dates: pd.Series) -> list[dict[str, Any]]:
    """How much each fundamental feature actually varies (the key honesty table).

    Two levels per feature: the fundamental INPUT (e.g. book value per share,
    which only moves when a new quarter is announced) and the final ratio
    (which also moves daily through the price denominator).
    """
    rows: list[dict[str, Any]] = []
    for col in FUND_RATIO_COLS:
        feature = _series_variation(raw_features[col]) if col in raw_features else _series_variation(pd.Series(dtype=float))
        input_name = INPUT_FOR_FEATURE[col]
        source = _series_variation(inputs[input_name]) if input_name in inputs else _series_variation(pd.Series(dtype=float))
        rows.append(
            {
                "ticker": ticker,
                "feature": col,
                "input": input_name,
                "n_rows": int(len(raw_features[col])) if col in raw_features else 0,
                "n_valid": feature["n_valid"],
                "first_valid": _date_at(feature["first_valid"], dates),
                "last_valid": _date_at(feature["last_valid"], dates),
                "feature_distinct": feature["n_distinct"],
                "feature_std": feature["std"],
                "feature_change_share": feature["change_share"],
                "input_distinct": source["n_distinct"],
                "input_std": source["std"],
                "input_min": source["min"],
                "input_max": source["max"],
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
    """Pre-registered I18-style gate (same as ratios_ab.py)."""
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
        reasons.append(f"pooled mean ΔAUC {d_auc:+.4f} < +{ADOPT_MIN_DELTA_AUC:.3f}")
    if not (np.isfinite(d_acc) and d_acc >= 0):
        reasons.append(f"pooled mean Δaccuracy {d_acc:+.4f} < 0")
    if not (np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= ADOPT_MIN_DELTA_AUC):
        reasons.append(f"ticker-mean ΔAUC {d_auc_ticker_mean:+.4f} < +{ADOPT_MIN_DELTA_AUC:.3f}")
    if positive < ADOPT_MIN_POSITIVE_TICKERS:
        reasons.append(f"ΔAUC > 0 in {positive}/{len(ticker_rows)} tickers (< {ADOPT_MIN_POSITIVE_TICKERS})")
    if not (np.isfinite(worst) and worst >= ADOPT_MIN_WORST_FOLD_AUC):
        reasons.append(f"worst-fold ΔAUC {worst:+.4f} < {ADOPT_MIN_WORST_FOLD_AUC:.3f}")
    return ("adopt-candidate" if not reasons else "no-lift"), reasons


def final_verdict(gate: str, gate_reasons: list[str], variance: pd.DataFrame, *, covered_test_rows: int, total_test_rows: int) -> tuple[str, str]:
    """Override a gate outcome when the features cannot carry information."""
    if gate == "not-testable":
        return gate, "; ".join(gate_reasons)
    feature_rows = variance[variance["feature"].isin(FUND_RATIO_COLS)] if not variance.empty else pd.DataFrame()
    max_input_change_share = float(feature_rows["input_change_share"].max()) if not feature_rows.empty else 0.0
    median_input_distinct = float(feature_rows.groupby("feature")["input_distinct"].median().median()) if not feature_rows.empty else 0.0
    median_feature_change_share = float(feature_rows.groupby("feature")["feature_change_share"].median().median()) if not feature_rows.empty else 0.0
    covered_share = covered_test_rows / total_test_rows if total_test_rows else 0.0
    details = (
        f"fundamental input changes in at most {max_input_change_share:.2%} of rows (median {median_input_distinct:.1f} distinct values), "
        f"final ratios change in a median {median_feature_change_share:.2%} of rows (price denominator), "
        f"{covered_test_rows}/{total_test_rows} test rows ({covered_share:.1%}) with any fundamental"
    )
    if max_input_change_share < NEAR_CONSTANT_MAX_CHANGE_SHARE or covered_share < MIN_COVERED_TEST_SHARE:
        return "inconclusive", f"the fundamental component is near-constant ({details}); the A/B deltas are noise, not evidence against fundamentals"
    if gate == "adopt-candidate":
        return gate, f"all I18 gate criteria met ({details})"
    return "no-lift", "; ".join(gate_reasons) + f" ({details})"


def change_rows(frame: pd.DataFrame, cols: list[str]) -> int:
    diff = frame[cols].diff()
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
    if value is None:
        return "—"
    try:
        stamp = pd.Timestamp(value)
    except Exception:
        return str(value)
    return "—" if pd.isna(stamp) else str(stamp.date())


def render_report(
    *,
    elapsed_s: float,
    args: argparse.Namespace,
    inventory: list[dict[str, Any]],
    field_availability: list[dict[str, Any]],
    alignment_rows: list[dict[str, Any]],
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
    lines.append("# Fundamentals A/B (free yfinance feed) — walk-forward experiment")
    lines.append("")
    lines.append(
        "> **Experiment only.** Unblocks the fundamentals condition of the 2606.24575 / 1709.03226 adaptations. "
        "Nothing here is wired into production training, and no production file is touched."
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
        f"Pooled paired folds: ΔAUC {_fmt(pooled.get('delta_auc_mean'), True)}±{_fmt(pooled.get('delta_auc_std'))}, "
        f"Δaccuracy {_fmt(pooled.get('delta_accuracy_mean'), True)}, Δnet/fold {_fmt(pooled.get('delta_strategy_return_net_mean'), True)}, "
        f"Δposition changes/fold {_fmt(pooled.get('delta_position_changes_mean'), True)} (n={pooled.get('n_folds', 0)} folds)."
    )
    lines.append("")
    lines.append("## Data fetched")
    lines.append("")
    lines.append("| ticker | raw records | statement quarters (income / balance) | period range | announcement dates | info snapshot fields |")
    lines.append("|---|---|---|---|---|---|")
    for row in inventory:
        lines.append(
            f"| {row['ticker']} | {row['n_records']} | {row['n_income_quarters']} / {row['n_balance_quarters']} | "
            f"{_fmt_date(row['period_min'])} → {_fmt_date(row['period_max'])} | {row['n_earnings_dates']} "
            f"({_fmt_date(row['earnings_min'])} → {_fmt_date(row['earnings_max'])}) | {row['n_info_fields']} |"
        )
    lines.append("")
    lines.append("Per-field availability (quarters with a non-null value / quarters fetched):")
    lines.append("")
    lines.append("| ticker | " + " | ".join(sorted({r["field"] for r in field_availability})) + " |")
    lines.append("|---" * (1 + len({r["field"] for r in field_availability})) + "|")
    by_ticker: dict[str, dict[str, str]] = {}
    for row in field_availability:
        by_ticker.setdefault(row["ticker"], {})[row["field"]] = f"{row['n_values']}/{row['n_quarters']}"
    for ticker in TICKERS:
        cells = by_ticker.get(ticker, {})
        fields = sorted({r["field"] for r in field_availability})
        lines.append(f"| {ticker} | " + " | ".join(cells.get(f, "0/0") for f in fields) + " |")
    lines.append("")
    lines.append("`info` ratios are a TODAY snapshot with no history: saved for completeness, never used as features (that would be lookahead).")
    lines.append("")
    lines.append("## Point-in-time alignment")
    lines.append("")
    lines.append(
        "yfinance stamps statements with the **period end**, not the publication date. For each period end the script takes the "
        "**first earnings announcement strictly after it** (actual past date, never a future estimate), and the values become "
        "usable from the **next business day** (announcements are typically 16:00 ET, after the close). Quarters without an "
        "announcement date fall back to `period_end + 45 calendar days`."
    )
    lines.append("")
    if alignment_rows:
        lines.append("| ticker | alignment used | lag period_end → announcement (days, median) |")
        lines.append("|---|---|---|")
        for row in alignment_rows:
            lines.append(f"| {row['ticker']} | {row['methods']} | {_fmt(row['median_lag_days'])} |")
        lines.append("")
    lines.append(f"Alignment label for this run: **{args.alignment_label}**.")
    lines.append("")
    lines.append("## Feature definitions")
    lines.append("")
    lines.append("- `fund_earnings_yield` = quarterly net income / shares / close (= EPS_q / price)")
    lines.append("- `fund_book_to_price` = book equity / shares / close")
    lines.append("- `fund_debt_to_equity` = total debt / book equity")
    lines.append("- `fund_revenue_growth_yoy` = revenue quarter / same quarter one year earlier - 1")
    lines.append("- `fund_net_margin` = quarterly net income / quarterly revenue")
    lines.append("- `fund_available` = 1 once any fundamental is public, else 0")
    lines.append("")
    lines.append(
        "Single-quarter values: with 5–7 quarters the only 4-consecutive-quarter window ends after the interim series does, so "
        "TTM would have zero usable rows. Before the first announcement ratios are undefined and filled with 0.0 (neutral "
        "sentinel, never a future value) with `fund_available` separating the state. Rows are not dropped on fundamental NaN: "
        "dropping them would leave no fold (fundamentals cover only the tail)."
    )
    lines.append("")
    lines.append("## Feature variance (can this feature matter at all?)")
    lines.append("")
    lines.append(
        "The fundamental INPUT only moves when a new quarter is announced; the final ratio also moves daily through the price "
        "denominator. Both are reported so a daily-varying ratio is not mistaken for a varying fundamental."
    )
    lines.append("")
    lines.append(
        "| ticker | feature | fundamental input | valid rows | first valid | last valid | input distinct | input changes "
        "| input change share | ratio distinct | ratio change share |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for _, row in variance.iterrows():
        lines.append(
            f"| {row['ticker']} | {row['feature']} | {row['input']} | {int(row['n_valid'])}/{int(row['n_rows'])} "
            f"| {_fmt_date(row['first_valid'])} | {_fmt_date(row['last_valid'])} "
            f"| {int(row['input_distinct'])} | {int(row['input_changes'])} | {row['input_change_share']:.2%} "
            f"| {int(row['feature_distinct'])} | {row['feature_change_share']:.2%} |"
        )
    lines.append("")
    lines.append(
        "With 5–7 quarterly statements the fundamental input is a step function with at most a handful of values over thousands "
        "of rows. A tree cannot learn a stable relation from that, so any fold-level delta is dominated by which rows happen to "
        "sit in the covered tail."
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
        "- Baseline = `available_feature_cols(df)` (36-column contract on frozen interim); treatment = baseline + the 6 fundamental columns above."
    )
    lines.append(
        "- `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import), identical folds for both arms, "
        "16 folds per ticker spread evenly over the history; deltas paired per fold on ticker/period/test span."
    )
    lines.append(
        f"- Gate: adopt-candidate iff pooled mean ΔAUC ≥ +{ADOPT_MIN_DELTA_AUC:.3f} AND pooled mean Δaccuracy ≥ 0 AND ticker-mean-of-means "
        f"ΔAUC ≥ +{ADOPT_MIN_DELTA_AUC:.3f} AND ΔAUC > 0 in ≥ {ADOPT_MIN_POSITIVE_TICKERS} tickers AND worst pooled-fold ΔAUC ≥ {ADOPT_MIN_WORST_FOLD_AUC:.3f}. "
        "If the features are near-constant the verdict is OVERRIDDEN to `inconclusive` (the gate result would be noise)."
    )
    lines.append("")
    lines.append("## A/B results")
    lines.append("")
    lines.append("| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | base acc | Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean±std |")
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
            f"Fundamental coverage: {covered_test_rows}/{total_test_rows} test rows ({covered_test_rows / total_test_rows:.1%}) have any fundamental; "
            f"{folds_with_test}/{len(fold_coverage)} folds have fundamentals in the test span and {folds_with_train}/{len(fold_coverage)} in the train window "
            "(the rest are entirely outside the fundamental history)."
        )
    else:
        lines.append("No test rows.")
    if not deltas.empty and not fold_coverage.empty:
        merged = deltas.merge(fold_coverage[["ticker", "period", "test_fund_rows", "train_changes"]], on=["ticker", "period"], how="left")
        covered = merged[(merged["test_fund_rows"] > 0) & (merged["train_changes"] > 0)]
        if not covered.empty:
            auc = pd.to_numeric(covered["delta_auc"], errors="coerce")
            lines.append("")
            lines.append(
                f"Covered-fold subset (n={len(covered)}, at most one fold per ticker - anecdote, not evidence): "
                f"ΔAUC mean {auc.mean():+.4f}, range [{auc.min():+.4f}, {auc.max():+.4f}], positive in {int((auc > 0).sum())}/{len(auc)}."
            )
    lines.append("")
    lines.append("## Per-fold paired deltas (appendix)")
    lines.append("")
    lines.append("`test_fund_rows` = test rows with a fundamental available; `train_changes` = train rows where any fundamental input changes.")
    lines.append("")
    lines.append("| ticker | period | test_start | test_fund_rows | train_changes | base AUC | treat AUC | ΔAUC | Δacc | Δnet |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for _, row in deltas.sort_values(["ticker", "period"]).iterrows():
        coverage = fold_coverage[(fold_coverage["ticker"] == row["ticker"]) & (fold_coverage["period"] == row["period"])]
        cov_row = coverage.iloc[0] if not coverage.empty else {}
        lines.append(
            f"| {row['ticker']} | {int(row['period'])} | {_fmt_date(row['test_start'])} | {int(cov_row.get('test_fund_rows', 0))} "
            f"| {int(cov_row.get('train_changes', 0))} | {_fmt(row.get('base_auc'))} | {_fmt(row.get('treat_auc'))} "
            f"| {_fmt(row.get('delta_auc'), True)} | {_fmt(row.get('delta_accuracy'), True)} | {_fmt(row.get('delta_strategy_return_net'), True)} |"
        )
    lines.append("")
    lines.append("## Limitations (honest)")
    lines.append("")
    lines.append("- yfinance free statements expose only the last ~5–7 quarters: no multi-year fundamental history, so the walk-forward barely sees them.")
    lines.append(
        "- Quarterly statements are restated snapshots: values carry period-end dates and today's restated figures, "
        "not the numbers as originally published."
    )
    lines.append("- `info` ratios are a today snapshot and are not usable historically.")
    lines.append("- Per-share ratios assume the price series and share counts are on a consistent split basis.")
    lines.append(
        "- Announcement alignment removes the main lookahead, but the +1 business day shift is a conservative "
        "approximation (some companies report before the open)."
    )
    lines.append("- With this coverage the experiment is a pipeline/feasibility check, not a test of whether fundamentals predict the 5-day target.")
    lines.append(
        "- Empty all-NaN columns returned by Yahoo (balance-sheet period ends with no usable field) are not stored as data: "
        "availability is declared per field, nothing is filled."
    )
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
    lines.append("uv run --with lxml python docs/research/fundamentals_ab.py --fetch   # re-download raw fundamentals")
    lines.append("uv run python docs/research/fundamentals_ab.py                        # cached CSVs + A/B")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fundamentals_ab",
        description="Free yfinance fundamentals: fetch, point-in-time align, variance audit, paired walk-forward A/B. Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=list(TICKERS))
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--fetch", action="store_true", help="Fetch from yfinance over the network (otherwise cached CSVs are used).")
    parser.add_argument("--refetch", action="store_true", help="Overwrite existing raw CSVs when fetching.")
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
    fetch_date = pd.Timestamp.today().normalize()
    notes: list[str] = []

    # ---- Pass 1: raw data (fetch or cache) ----
    raw_by_ticker: dict[str, pd.DataFrame] = {}
    inventory: list[dict[str, Any]] = []
    field_availability: list[dict[str, Any]] = []
    alignment_rows: list[dict[str, Any]] = []
    fallback_tickers: list[str] = []
    for ticker in tickers:
        if args.fetch:
            path, note = fetch_ticker(ticker, args.raw_dir, fetch_date, refetch=args.refetch)
            notes.append(f"{ticker}: fetch -> {path.name} ({note}).")
        raw = load_raw(args.raw_dir, ticker)
        if raw.empty:
            notes.append(f"{ticker}: no raw fundamentals CSV; skipped.")
            continue
        raw_by_ticker[ticker] = raw
        statement = raw[raw["record_type"].isin(["income_statement", "balance_sheet"])]
        income = statement[statement["record_type"] == "income_statement"]
        balance = statement[statement["record_type"] == "balance_sheet"]
        earnings = raw[raw["record_type"] == "earnings_date"]
        info = raw[raw["record_type"] == "info_snapshot"]
        inventory.append(
            {
                "ticker": ticker,
                "n_records": int(len(raw)),
                "n_income_quarters": int(income["period_end"].nunique()),
                "n_balance_quarters": int(balance["period_end"].nunique()),
                "period_min": statement["period_end"].min(),
                "period_max": statement["period_end"].max(),
                "n_earnings_dates": int(earnings["announcement_date"].nunique()),
                "earnings_min": earnings["announcement_date"].min(),
                "earnings_max": earnings["announcement_date"].max(),
                "n_info_fields": int(info["field"].nunique()),
            }
        )
        for field, group in statement.groupby("field"):
            same_type = statement[statement["record_type"].isin(group["record_type"].unique())]
            field_availability.append(
                {"ticker": ticker, "field": field, "n_values": int(group["value"].notna().sum()), "n_quarters": int(same_type["period_end"].nunique())}
            )
        methods = sorted(statement["alignment"].dropna().unique())
        if "fallback_45d" in methods:
            fallback_tickers.append(ticker)
        lag = (pd.to_datetime(statement["announcement_date"]) - pd.to_datetime(statement["period_end"])).dt.days
        alignment_rows.append(
            {
                "ticker": ticker,
                "methods": ", ".join(methods) or "none",
                "median_lag_days": float(lag.median()) if lag.notna().any() else float("nan"),
            }
        )

    if fallback_tickers:
        alignment_label = "optimistic alignment - upper bound (fallback lag used for: " + ", ".join(fallback_tickers) + ")"
    else:
        alignment_label = "actual announcement dates (earnings_date + 1 business day)"
    args.alignment_label = alignment_label
    if fallback_tickers:
        notes.append(f"Fallback alignment used for {', '.join(fallback_tickers)}: period_end + {FALLBACK_LAG_DAYS}d. Run labelled optimistic.")

    # ---- Pass 2: per-ticker features, variance, folds ----
    variance_parts: list[pd.DataFrame] = []
    fold_cov_parts: list[pd.DataFrame] = []
    baseline_folds: dict[str, pd.DataFrame] = {}
    treatment_folds: dict[str, pd.DataFrame] = {}
    for ticker in sorted(raw_by_ticker):
        interim_path = args.interim_dir / f"features_{ticker}_ml_ready.csv"
        if not interim_path.exists():
            notes.append(f"{ticker}: no interim file; skipped.")
            continue
        raw = pd.read_csv(interim_path, parse_dates=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
        quarters = derive_quarters(quarter_table(raw_by_ticker[ticker]))
        featured, raw_features, fund_inputs = add_fundamental_features(raw, quarters)

        variance_parts.append(pd.DataFrame(variance_table(ticker, raw_features, fund_inputs, featured["timestamp"])))
        baseline_cols = available_feature_cols(featured)
        input_cols = [f"input_{INPUT_FOR_FEATURE[col]}" for col in FUND_RATIO_COLS]
        combined = pd.concat([featured, fund_inputs.add_prefix("input_")], axis=1)
        common = combined.dropna(subset=[*baseline_cols, "close", "target", "timestamp"]).reset_index(drop=True)
        step = effective_step(len(common), train_size=args.train_size, test_size=args.test_size, embargo=embargo, max_folds=args.max_folds)
        starts = fold_starts(len(common), train_size=args.train_size, test_size=args.test_size, embargo=embargo, step=step)
        starts = starts[: args.max_folds] if args.max_folds else starts

        coverage_rows: list[dict[str, Any]] = []
        for period, start in enumerate(starts):
            train = common.iloc[start : start + args.train_size]
            test = common.iloc[start + args.train_size + embargo : start + args.train_size + embargo + args.test_size]
            coverage_rows.append(
                {
                    "ticker": ticker,
                    "period": period,
                    "test_fund_rows": int(test[FUND_FLAG_COL].sum()) if FUND_FLAG_COL in test else 0,
                    "train_changes": change_rows(train, input_cols),
                    "n_test": int(len(test)),
                }
            )
        fold_cov_parts.append(pd.DataFrame(coverage_rows))

        treatment_cols = [*baseline_cols, *FUND_COLS]
        base = run_walk_forward_for_frame(
            common,
            baseline_cols,
            ticker=ticker,
            train_size=args.train_size,
            test_size=args.test_size,
            step_size=step,
            embargo=embargo,
            horizon=TARGET_HORIZON,
            cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators,
            random_state=args.seed,
            max_folds=args.max_folds,
        )
        treat = run_walk_forward_for_frame(
            common,
            treatment_cols,
            ticker=ticker,
            train_size=args.train_size,
            test_size=args.test_size,
            step_size=step,
            embargo=embargo,
            horizon=TARGET_HORIZON,
            cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators,
            random_state=args.seed,
            max_folds=args.max_folds,
        )
        baseline_folds[ticker] = base
        treatment_folds[ticker] = treat
        notes.append(
            f"{ticker}: interim rows {len(raw)} common-valid {len(common)} baseline cols {len(baseline_cols)} "
            f"treatment cols {len(treatment_cols)} step {step} folds {len(base)}/{len(treat)}."
        )

    variance = pd.concat(variance_parts, ignore_index=True) if variance_parts else pd.DataFrame()
    fold_coverage = pd.concat(fold_cov_parts, ignore_index=True) if fold_cov_parts else pd.DataFrame()

    # ---- Pass 3: paired deltas, gate, verdict ----
    parts: list[pd.DataFrame] = []
    for ticker in sorted(treatment_folds):
        base, treat = baseline_folds.get(ticker), treatment_folds.get(ticker)
        if base is None or treat is None or base.empty or treat.empty:
            continue
        parts.append(paired_deltas(base, treat))
    deltas = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    summaries = summarize_deltas(deltas)
    gate, gate_reasons = gate_verdict(summaries, n_paired=int(len(deltas)))
    covered_test_rows = int(fold_coverage["test_fund_rows"].sum()) if not fold_coverage.empty else 0
    total_test_rows = int(fold_coverage["n_test"].sum()) if not fold_coverage.empty else 0
    verdict, verdict_reason = final_verdict(gate, gate_reasons, variance, covered_test_rows=covered_test_rows, total_test_rows=total_test_rows)

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        inventory=inventory,
        field_availability=field_availability,
        alignment_rows=alignment_rows,
        variance=variance,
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

    print(f"fundamentals_ab elapsed={elapsed:.1f}s embargo={embargo} cost_per_side={args.cost_per_side} alignment={alignment_label}")
    if not variance.empty:
        per_feature = variance.groupby("feature").agg(
            median_input_distinct=("input_distinct", "median"),
            max_input_change_share=("input_change_share", "max"),
            median_ratio_change_share=("feature_change_share", "median"),
            n_valid=("n_valid", "sum"),
        )
        for feature, row in per_feature.iterrows():
            print(
                f"  variance {feature}: input distinct {row['median_input_distinct']:.0f} (median), "
                f"input change share max {row['max_input_change_share']:.2%}, ratio change share median {row['median_ratio_change_share']:.2%}, "
                f"valid rows {int(row['n_valid'])}"
            )
    print(
        f"verdict={verdict} gate={gate} pooled_dAUC={_fmt(pooled_delta(summaries, 'auc'), True)} "
        f"dACC={_fmt(pooled_delta(summaries, 'accuracy'), True)} dNet={_fmt(pooled_delta(summaries, 'strategy_return_net'), True)} "
        f"folds={int(len(deltas))} covered_test_rows={covered_test_rows}/{total_test_rows}"
    )
    print(f"report written to {args.output}")
    return 0


def pooled_delta(summaries: list[dict[str, Any]], metric: str) -> float:
    pooled = next((r for r in summaries if r.get("scope") == "pooled_folds"), {})
    return pooled.get(f"delta_{metric}_mean", float("nan"))


if __name__ == "__main__":
    raise SystemExit(main())
