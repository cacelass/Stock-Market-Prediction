"""Walk-forward A/B for the macro feature group (EXPERIMENT ONLY).

The macro columns (VIX, sector ETFs, 10y treasury, USD index) exist in
``inversion/features/macro_features.py`` and are declared OPTIONAL in
``inversion/models/constants.py``, but they were never A/B-tested: the interim
CSVs are frozen WITHOUT them, so ``available_feature_cols`` never selects them
in the canonical baseline (36 columns).

This experiment builds the missing local macro source ONCE, honestly:

- Fetch step: yfinance history for the exact tickers the module uses
  (``^VIX``, ``XLK/XLF/XLE`` (+XLV/XLI), ``^TNX``, ``DX-Y.NYB``), saved to
  ``data/raw/macro_vix.csv``, ``macro_sector.csv``, ``macro_treasury.csv``,
  ``macro_usd.csv``. Afterwards the experiment is offline-reproducible: the
  CSVs are read and no network is touched.
- Why not the module helpers directly: ``macro_features.fetch_*`` hardcodes
  ``period="5y"``. The interim span is 2007-10-17 -> 2026-03-25, so a 5y
  fetch would either force zero-filling 14 years (forbidden: no fabrication)
  or cut the A/B to the last ~5 years, which cannot reproduce the canonical
  folds. This setup mirrors those helpers' yfinance calls and normalization
  with ``period="max"`` instead, and then feeds the saved frames to
  ``add_macro_features(vix_data=..., sector_data=..., treasury_data=...,
  usd_data=..., use_yf_fetch=False)`` exactly like the production pipeline
  (``inversion/data/build_interim_features.py``) consumes local macro CSVs.
  If yfinance fails for a series, that group is declared unavailable and
  excluded from the arms (never zero-filled and treated as data).

Methodology (identical for baseline and every treatment arm, mirroring
``docs/research/candidate_features_ab.py`` / ``range_candle_ab.py``):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv``. Baseline columns
  are exactly ``inversion.models.constants.available_feature_cols(df)``,
  as in ``scripts/walk_forward_canonical.py``.
- Macro columns are added post-hoc with ``add_macro_features`` on the full
  timestamp-sorted series, merged by date only (value at t, trailing ffill
  inside the helper) - no look-ahead.
- Rows that are NaN in the baseline OR in any tested macro arm are dropped
  from BOTH arms (common valid rows), so every arm sees identical row
  positions and identical folds (paired per fold).
- Walk-forward via ``run_walk_forward_for_frame`` from
  ``scripts/walk_forward_canonical.py`` (read-only import): rolling
  train=500 / test=63, embargo=5 (= target horizon), costs 15 bps/side,
  ``RandomForestClassifier(n_estimators=100, class_weight="balanced")``,
  seed 42, 16 folds per ticker spread evenly over the history.
- Metrics per fold: accuracy, AUC, strategy return net/gross (canonical
  definition), cost, position changes (turnover proxy). Deltas are paired
  per fold (treatment - baseline on the same fold).
- Baseline reproduction check: the 16-fold baseline means are compared with
  the 62-fold means in ``reports/walk_forward_canonical.md`` (approximate:
  a spread subset of the same folds, not exact fold-by-fold).

Arms:

- ``macro_all``: all available macro columns (VIX + sector + treasury + USD).
- ``vix_only``: ``vix_level``, ``vix_ma20``, ``vix_change``.

Verdict rule per arm (pre-registered here; prior candidate-A/B materiality
plus the I18-style gates):

- ``not-testable``: no candidate columns generated, or < 3 paired folds.
- ``adopt-candidate``: ALL of
  - pooled-fold mean dAUC >= +0.005 (materially > 0),
  - pooled mean daccuracy >= 0,
  - ticker-mean-of-means dAUC >= +0.005,
  - dAUC mean > 0 in >= 4 tickers,
  - worst pooled-fold dAUC >= -0.02.
- ``no-lift``: tested, but the adopt rule is not met.

This script writes only its markdown report (default
``docs/research/macro_ab_report.md``) plus the one-time macro CSVs under
``data/raw/``. It changes no production code and wires nothing into
training defaults.

Usage:
    uv run python docs/research/macro_ab.py
    uv run python docs/research/macro_ab.py --refresh-macro
    uv run python docs/research/macro_ab.py --tickers AAPL MSFT --max-folds 8
    uv run python docs/research/macro_ab.py --fetch-only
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

from inversion.features.macro_features import MACRO_COLUMNS, add_macro_features  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402

DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_MACRO_DIR = ROOT / "data" / "raw"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "macro_ab_report.md"
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 16

GROUP_MACRO_ALL = "macro_all"
GROUP_VIX_ONLY = "vix_only"
ALL_GROUPS = (GROUP_MACRO_ALL, GROUP_VIX_ONLY)

GROUP_LABELS = {
    GROUP_MACRO_ALL: "(a) all macro columns (VIX + sector + treasury + USD)",
    GROUP_VIX_ONLY: "(b) VIX only (level / MA20 / change)",
}

# Macro source groups -> the columns add_macro_features derives from them.
MACRO_GROUP_COLS: dict[str, list[str]] = {
    "vix": ["vix_level", "vix_ma20", "vix_change"],
    "sector": ["sector_xlk", "sector_xlf", "sector_xle"],
    "treasury": ["treasury_yield", "treasury_change"],
    "usd": ["usd_index", "usd_change"],
}

# Saved local macro files (owned by this experiment) and their yfinance source.
SERIES_FILES: dict[str, str] = {
    "vix": "macro_vix.csv",
    "sector": "macro_sector.csv",
    "treasury": "macro_treasury.csv",
    "usd": "macro_usd.csv",
}
SERIES_SOURCES: dict[str, str] = {
    "vix": "^VIX",
    "sector": "XLK, XLF, XLE, XLV, XLI",
    "treasury": "^TNX",
    "usd": "DX-Y.NYB",
}
SECTOR_TICKERS = ["XLK", "XLF", "XLE", "XLV", "XLI"]

# Adopt gate: prior candidate-A/B materiality + I18-style worst-fold / breadth.
ADOPT_MIN_DELTA_AUC = 0.005
ADOPT_MIN_POSITIVE_TICKERS = 4
ADOPT_MAX_WORST_FOLD_DROP = 0.02

METRICS = ["auc", "accuracy", "strategy_return_net", "strategy_return_gross", "position_changes", "cost"]


# ---------------------------------------------------------------------------
# Macro fetch / local cache (one network step, then offline)
# ---------------------------------------------------------------------------


def _normalize_timestamp_series(ts: Any) -> pd.Series:
    """Exactly what ``add_macro_features`` does before merging: naive dates."""
    return pd.to_datetime(pd.Series(ts)).dt.tz_localize(None).dt.normalize()


def _ticker_close_frame(ticker: str, column: str, period: str) -> pd.DataFrame:
    """Mirror of ``macro_features.fetch_vix`` etc. with a configurable period.

    The module helpers hardcode ``period="5y"``; the normalization below is
    copied from them (reset_index Date -> timestamp, Close -> column), so the
    saved CSV is a drop-in input for ``add_macro_features``.
    """
    import yfinance as yf

    hist = yf.Ticker(ticker).history(period=period)
    if hist.empty:
        return pd.DataFrame(columns=["timestamp", column])
    hist = hist.reset_index().rename(columns={"Date": "timestamp"})
    out = hist[["timestamp", "Close"]].rename(columns={"Close": column})
    out["timestamp"] = _normalize_timestamp_series(out["timestamp"])
    return out


def _sector_close_frame(period: str) -> pd.DataFrame:
    """Mirror of ``macro_features.fetch_sector_data`` with a configurable period."""
    import yfinance as yf

    data = yf.download(SECTOR_TICKERS, period=period, progress=False)["Close"]
    if data.empty:
        return pd.DataFrame(columns=["timestamp", *SECTOR_TICKERS])
    data = data.reset_index().rename(columns={"Date": "timestamp"})
    data["timestamp"] = _normalize_timestamp_series(data["timestamp"])
    return data


def fetch_series(name: str, period: str) -> pd.DataFrame:
    """Fetch one macro series from yfinance; empty frame (declared) on failure."""
    try:
        if name == "vix":
            return _ticker_close_frame("^VIX", "vix_close", period)
        if name == "treasury":
            return _ticker_close_frame("^TNX", "treasury_yield", period)
        if name == "usd":
            return _ticker_close_frame("DX-Y.NYB", "usd_index", period)
        if name == "sector":
            return _sector_close_frame(period)
        raise ValueError(f"unknown macro series {name!r}")
    except Exception as exc:  # network / yfinance errors are declared, not hidden
        print(f"[macro] fetch {name} failed: {exc!r}", file=sys.stderr)
        return pd.DataFrame(columns=["timestamp"])


def load_macro_data(
    macro_dir: Path, *, refresh: bool = False, period: str = "max"
) -> tuple[dict[str, pd.DataFrame], list[str]]:
    """Read the local macro CSVs, fetching each missing series exactly once."""
    macro_dir.mkdir(parents=True, exist_ok=True)
    data: dict[str, pd.DataFrame] = {}
    notes: list[str] = []
    for name, filename in SERIES_FILES.items():
        path = macro_dir / filename
        if path.exists() and not refresh:
            df = pd.read_csv(path, parse_dates=["timestamp"])
            notes.append(f"{name}: loaded offline from `{path.relative_to(ROOT)}` ({len(df)} rows).")
        else:
            df = fetch_series(name, period)
            if df.empty:
                notes.append(
                    f"{name}: yfinance returned no data for {SERIES_SOURCES[name]}; "
                    "group declared UNAVAILABLE and excluded from the arms (no zero-fill)."
                )
            else:
                df.to_csv(path, index=False)
                notes.append(
                    f"{name}: fetched {SERIES_SOURCES[name]} from yfinance (period={period}, "
                    f"{len(df)} rows) -> `{path.relative_to(ROOT)}`."
                )
        data[name] = df
    return data, notes


def macro_coverage(
    macro_data: dict[str, pd.DataFrame],
    price_dates: set[pd.Timestamp],
    price_min: pd.Timestamp,
    price_max: pd.Timestamp,
) -> list[dict[str, Any]]:
    """Coverage of each saved macro series vs the price calendar."""
    rows: list[dict[str, Any]] = []
    for name in SERIES_FILES:
        df = macro_data.get(name, pd.DataFrame())
        row: dict[str, Any] = {
            "series": name,
            "file": SERIES_FILES[name],
            "source": SERIES_SOURCES[name],
            "rows": int(len(df)),
            "start": None,
            "end": None,
            "in_span": 0,
            "missing_in_span": 0,
            "first_in_span": None,
            "last_in_span": None,
        }
        if not df.empty and "timestamp" in df.columns:
            ts = pd.to_datetime(df["timestamp"]).dt.tz_localize(None).dt.normalize()
            row["start"], row["end"] = ts.min(), ts.max()
            in_span = ts[(ts >= price_min) & (ts <= price_max)]
            row["in_span"] = int(len(in_span))
            row["missing_in_span"] = int(len(price_dates - set(in_span)))
            row["first_in_span"] = in_span.min() if len(in_span) else None
            row["last_in_span"] = in_span.max() if len(in_span) else None
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# Feature construction (post-hoc, past-only, on the full sorted series)
# ---------------------------------------------------------------------------


def _nonempty(df: pd.DataFrame | None) -> pd.DataFrame | None:
    return df if df is not None and not df.empty else None


def build_combined_frame(
    df: pd.DataFrame,
    groups: tuple[str, ...],
    macro_data: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, dict[str, list[str]], dict[str, str]]:
    """Add macro columns via the production helper and select each arm's cols.

    Returns (combined_frame, {group: candidate_cols}, {group: note}).
    Groups whose yfinance source is unavailable are excluded, never zero-filled
    into a candidate arm.
    """
    before = set(df.columns)
    out = add_macro_features(
        df,
        vix_data=_nonempty(macro_data.get("vix")),
        sector_data=_nonempty(macro_data.get("sector")),
        treasury_data=_nonempty(macro_data.get("treasury")),
        usd_data=_nonempty(macro_data.get("usd")),
        use_yf_fetch=False,
    )
    available_groups = [g for g in MACRO_GROUP_COLS if not macro_data.get(g, pd.DataFrame()).empty]
    macro_cols = [c for c in MACRO_COLUMNS if c in out.columns and c not in before and any(c in MACRO_GROUP_COLS[g] for g in available_groups)]

    cand: dict[str, list[str]] = {}
    notes: dict[str, str] = {}
    if GROUP_MACRO_ALL in groups:
        cand[GROUP_MACRO_ALL] = list(macro_cols)
        notes[GROUP_MACRO_ALL] = (
            f"{len(macro_cols)} columns from {', '.join(available_groups)}: {', '.join(macro_cols)}"
            if macro_cols
            else "no macro columns available (all sources failed)"
        )
    if GROUP_VIX_ONLY in groups:
        vix_cols = [c for c in MACRO_GROUP_COLS["vix"] if c in macro_cols]
        cand[GROUP_VIX_ONLY] = vix_cols
        notes[GROUP_VIX_ONLY] = f"{len(vix_cols)} columns: {', '.join(vix_cols)}" if vix_cols else "VIX source unavailable"
    return out, cand, notes


# ---------------------------------------------------------------------------
# Fold geometry / paired statistics
# ---------------------------------------------------------------------------


def effective_step(n_rows: int, *, train_size: int, test_size: int, embargo: int, step_size: int, max_folds: int | None) -> int:
    if step_size and step_size > 0:
        return int(step_size)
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
        return {"mean": float("nan"), "std": float("nan"), "median": float("nan"), "min": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "median": float(np.median(arr)),
        "min": float(arr.min()),
        "n": int(len(arr)),
    }


def paired_deltas(baseline: pd.DataFrame, treatment: pd.DataFrame) -> pd.DataFrame:
    """Per-fold treatment - baseline on identical folds (merge on keys)."""
    keys = ["ticker", "period", "test_start", "test_end"]
    merged = baseline.merge(treatment, on=keys, suffixes=("_base", "_treat"), how="inner")
    out = merged[keys].copy()
    for m in METRICS:
        if f"{m}_base" in merged and f"{m}_treat" in merged:
            out[f"delta_{m}"] = pd.to_numeric(merged[f"{m}_treat"], errors="coerce") - pd.to_numeric(
                merged[f"{m}_base"], errors="coerce"
            )
            out[f"base_{m}"] = pd.to_numeric(merged[f"{m}_base"], errors="coerce")
            out[f"treat_{m}"] = pd.to_numeric(merged[f"{m}_treat"], errors="coerce")
    return out


def summarize_deltas(deltas: pd.DataFrame, group: str) -> list[dict[str, Any]]:
    """One row per ticker plus pooled rows for a group's paired deltas."""
    rows: list[dict[str, Any]] = []
    if deltas.empty:
        return rows
    for ticker, sub in sorted(deltas.groupby("ticker", sort=True), key=lambda kv: str(kv[0])):
        row: dict[str, Any] = {"group": group, "ticker": str(ticker), "scope": "ticker", "n_folds": int(len(sub))}
        for m in METRICS:
            col = f"delta_{m}"
            if col in sub:
                s = _stats(sub[col])
                row[f"delta_{m}_mean"] = s["mean"]
                row[f"delta_{m}_std"] = s["std"]
                row[f"delta_{m}_median"] = s["median"]
                row[f"delta_{m}_worst"] = s["min"]
                b = _stats(sub[f"base_{m}"]) if f"base_{m}" in sub else {"mean": float("nan")}
                t = _stats(sub[f"treat_{m}"]) if f"treat_{m}" in sub else {"mean": float("nan")}
                row[f"base_{m}_mean"] = b["mean"]
                row[f"treat_{m}_mean"] = t["mean"]
        rows.append(row)
    pooled: dict[str, Any] = {"group": group, "ticker": "POOLED", "scope": "pooled_folds", "n_folds": int(len(deltas))}
    ticker_rows = [r for r in rows if r["scope"] == "ticker"]
    for m in METRICS:
        col = f"delta_{m}"
        if col in deltas:
            s = _stats(deltas[col])
            pooled[f"delta_{m}_mean"] = s["mean"]
            pooled[f"delta_{m}_std"] = s["std"]
            pooled[f"delta_{m}_median"] = s["median"]
            pooled[f"delta_{m}_worst"] = s["min"]
            pooled[f"delta_{m}_ticker_mean_of_means"] = float(
                np.nanmean([r[f"delta_{m}_mean"] for r in ticker_rows if f"delta_{m}_mean" in r])
            ) if ticker_rows else float("nan")
            b = _stats(deltas[f"base_{m}"]) if f"base_{m}" in deltas else {"mean": float("nan")}
            t = _stats(deltas[f"treat_{m}"]) if f"treat_{m}" in deltas else {"mean": float("nan")}
            pooled[f"base_{m}_mean"] = b["mean"]
            pooled[f"treat_{m}_mean"] = t["mean"]
    rows.append(pooled)
    return rows


def gate_checks(summary: list[dict[str, Any]]) -> list[tuple[str, bool, str]]:
    """I18-style adopt gate, one check per row so the raw deltas can be re-read."""
    pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
    ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
    d_auc = pooled.get("delta_auc_mean", float("nan"))
    d_acc = pooled.get("delta_accuracy_mean", float("nan"))
    d_auc_ticker_mean = pooled.get("delta_auc_ticker_mean_of_means", float("nan"))
    worst_fold = pooled.get("delta_auc_worst", float("nan"))
    positive_tickers = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
    nonworse_tickers = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] >= 0)
    return [
        ("mean dAUC > 0 (plain I18)", bool(np.isfinite(d_auc) and d_auc > 0), f"{d_auc:+.4f}"),
        (f"mean dAUC >= +{ADOPT_MIN_DELTA_AUC:.3f} (materiality)", bool(np.isfinite(d_auc) and d_auc >= ADOPT_MIN_DELTA_AUC), f"{d_auc:+.4f}"),
        ("mean daccuracy >= 0", bool(np.isfinite(d_acc) and d_acc >= 0), f"{d_acc:+.4f}"),
        (f"ticker-mean dAUC >= +{ADOPT_MIN_DELTA_AUC:.3f}", bool(np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= ADOPT_MIN_DELTA_AUC), f"{d_auc_ticker_mean:+.4f}"),
        (f"dAUC > 0 in >= {ADOPT_MIN_POSITIVE_TICKERS} tickers", positive_tickers >= ADOPT_MIN_POSITIVE_TICKERS, f"{positive_tickers}/{len(ticker_rows)}"),
        (f"worst pooled-fold dAUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}", bool(np.isfinite(worst_fold) and worst_fold >= -ADOPT_MAX_WORST_FOLD_DROP), f"{worst_fold:+.4f}"),
        ("plain I18 breadth: dAUC >= 0 in >= 4 tickers (re-read)", nonworse_tickers >= 4, f"{nonworse_tickers}/{len(ticker_rows)}"),
    ]


def verdict_for_group(group: str, summary: list[dict[str, Any]], *, n_paired: int, testable: bool, reason: str = "") -> tuple[str, str]:
    if not testable:
        return "not-testable", reason or "no candidate columns generated"
    if n_paired < 3:
        return "not-testable", f"only {n_paired} paired folds (< 3)"
    checks = gate_checks(summary)
    failed = [(name, detail) for name, passed, detail in checks if not passed and "re-read" not in name]
    if failed:
        return "no-lift", "; ".join(f"{name}: {detail}" for name, detail in failed)
    return "adopt-candidate", "all adopt-candidate criteria met (see methodology)"


def load_canonical_means(path: Path) -> dict[str, dict[str, float]]:
    """Parse the per-ticker summary table of reports/walk_forward_canonical.md."""
    out: dict[str, dict[str, float]] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 9:
            continue
        try:
            out[cells[0]] = {
                "n_folds": int(cells[1]),
                "accuracy_mean": float(cells[2]),
                "auc_mean": float(cells[5]),
                "strategy_return_net_mean": float(cells[8]),
            }
        except ValueError:
            continue
    return out


# ---------------------------------------------------------------------------
# Report rendering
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


def _delta(a: Any, b: Any) -> float:
    try:
        return float(a) - float(b)
    except (TypeError, ValueError):
        return float("nan")


def render_report(
    *,
    elapsed_s: float,
    args: argparse.Namespace,
    macro_coverage_rows: list[dict[str, Any]],
    macro_notes: list[str],
    canonical_means: dict[str, dict[str, float]],
    ticker_info: list[dict[str, Any]],
    summaries: dict[str, list[dict[str, Any]]],
    verdicts: dict[str, tuple[str, str]],
    paired_by_group: dict[str, pd.DataFrame],
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Macro features A/B — walk-forward experiment (no production wiring)")
    lines.append("")
    lines.append(
        "> **Experiment only.** The 10 macro columns (`vix_*`, `sector_*`, `treasury_*`, `usd_*`) are "
        "declared OPTIONAL in `inversion/models/constants.py` but were never A/B-tested because no local "
        "macro source existed. This report measures them on identical walk-forward folds after fetching "
        "`data/raw/macro_*.csv` once from yfinance. Nothing here changes production code."
    )
    lines.append("")
    lines.append("## Headline verdicts")
    lines.append("")
    lines.append(
        "| arm | verdict | pooled ΔAUC (mean±std, folds) | pooled Δaccuracy | Δnet return/fold | "
        "Δposition changes/fold | worst-fold ΔAUC | tickers ΔAUC>0 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for group in ALL_GROUPS:
        if group not in summaries and group not in verdicts:
            continue
        verdict, _reason = verdicts.get(group, ("not-tested", ""))
        summary = summaries.get(group, [])
        pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
        ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
        pos = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
        lines.append(
            f"| {GROUP_LABELS[group]} | **{verdict}** | {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} "
            f"| {_fmt(pooled.get('delta_accuracy_mean'), signed=True)} | {_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_position_changes_mean'), signed=True)} | {_fmt(pooled.get('delta_auc_worst'), signed=True)} | {pos}/{len(ticker_rows)} |"
        )
    lines.append("")
    for group in ALL_GROUPS:
        if group in verdicts:
            lines.append(f"- **{group}**: {verdicts[group][0]} — {verdicts[group][1]}.")
    lines.append("")
    lines.append("## Macro data coverage (fetched once, then offline)")
    lines.append("")
    lines.append(
        "| series | source (yfinance) | saved file | rows | full range | rows inside price span | missing price dates inside span (pre-ffill) | first → last inside span |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for row in macro_coverage_rows:
        lines.append(
            f"| {row['series']} | {row['source']} | `data/raw/{row['file']}` | {row['rows']} "
            f"| {_fmt_date(row['start'])} → {_fmt_date(row['end'])} | {row['in_span']} | {row['missing_in_span']} "
            f"| {_fmt_date(row['first_in_span'])} → {_fmt_date(row['last_in_span'])} |"
        )
    lines.append("")
    lines.append(
        "- Fetch path: yfinance with `period=max`, normalized exactly like `inversion/features/macro_features.py` "
        "(`fetch_vix` / `fetch_sector_data` / `fetch_treasury_yield` / `fetch_usd_index`), which hardcodes "
        "`period=\"5y\"` and cannot cover the 2007→2026 interim span. Saved once under `data/raw/`; subsequent runs "
        "read the CSVs and never touch the network (`--refresh-macro` re-fetches)."
    )
    lines.append(
        "- Merge path: `add_macro_features(..., use_yf_fetch=False)` with the saved frames, i.e. exactly how "
        "`inversion/data/build_interim_features.py` consumes local macro sources. Merge is by date; missing dates "
        "are trailing-ffilled inside the helper (past-only, no look-ahead)."
    )
    lines.append("")
    lines.append("## Methodology")
    lines.append("")
    lines.append(
        f"- Data: `data/interim/features_<TICKER>_ml_ready.csv` (real rows only). "
        f"Run: train={args.train_size}, test={args.test_size}, step="
        + (f"{args.step_size} (fixed)" if args.step_size else "auto-spread per ticker")
        + f", max_folds={args.max_folds if args.max_folds else 'all'}, embargo={args.embargo} (= horizon {TARGET_HORIZON}), "
        f"cost={args.cost_per_side * 10000:.0f} bps/side, RF(n_estimators={args.n_estimators}, class_weight='balanced', seed={args.seed}). "
        f"Elapsed wall time: {elapsed_s:.1f}s."
    )
    lines.append(
        "- Runner: `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import), "
        "which uses `inversion/backtest/walk_forward_framework.walk_forward_validate`."
    )
    lines.append(
        "- Baseline columns per ticker: `available_feature_cols(df)` from `inversion/models/constants.py` "
        "(the canonical 36-column contract, macro absent from the frozen interim)."
    )
    lines.append(
        "- Macro columns are added post-hoc on the full timestamp-sorted series, then **common valid rows** are "
        "used: rows NaN in baseline or in any tested macro arm are dropped from BOTH arms, so every arm sees "
        "identical row positions and identical folds (paired per fold)."
    )
    lines.append(
        "- Metrics per fold: accuracy, AUC, strategy return net/gross (long if previous prediction=1, canonical "
        "definition), cost, position changes (turnover proxy). Δ = treatment − baseline, paired."
    )
    lines.append(
        f"- **adopt-candidate** rule (pre-registered: materiality + I18-style): pooled-fold mean ΔAUC ≥ "
        f"+{ADOPT_MIN_DELTA_AUC:.3f} AND pooled mean Δaccuracy ≥ 0 AND ticker-mean-of-means ΔAUC ≥ "
        f"+{ADOPT_MIN_DELTA_AUC:.3f} AND ΔAUC mean > 0 in ≥ {ADOPT_MIN_POSITIVE_TICKERS} tickers AND worst "
        f"pooled-fold ΔAUC ≥ -{ADOPT_MAX_WORST_FOLD_DROP:.2f}. Otherwise **no-lift**; **not-testable** = no "
        "columns / < 3 paired folds. Thresholds are stated so raw deltas can be re-read against any other gate."
    )
    lines.append("")
    lines.append("## Baseline reproduction vs `reports/walk_forward_canonical.md`")
    lines.append("")
    lines.append(
        "Approximate check: this run uses 16 folds auto-spread over the history, the canonical report uses all "
        "folds at step 63, so the means are a spread subset of the same folds (not fold-by-fold identical). "
        "Same rows, same 36 baseline columns, same runner."
    )
    lines.append("")
    lines.append("| ticker | folds here | canonical folds | acc here | canonical acc | Δ | AUC here | canonical AUC | Δ | net/fold here | canonical net | Δ |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for info in ticker_info:
        t = info["ticker"]
        canon = canonical_means.get(t)
        here = info.get("baseline_mean", {})
        if not canon:
            lines.append(f"| {t} | {info['n_folds_planned']} | — | {_fmt(here.get('accuracy'))} | — | — | {_fmt(here.get('auc'))} | — | — | {_fmt(here.get('net'))} | — | — |")
            continue
        lines.append(
            f"| {t} | {info['n_folds_planned']} | {canon['n_folds']} "
            f"| {_fmt(here.get('accuracy'))} | {_fmt(canon['accuracy_mean'])} | {_fmt(_delta(here.get('accuracy'), canon['accuracy_mean']), signed=True)} "
            f"| {_fmt(here.get('auc'))} | {_fmt(canon['auc_mean'])} | {_fmt(_delta(here.get('auc'), canon['auc_mean']), signed=True)} "
            f"| {_fmt(here.get('net'))} | {_fmt(canon['strategy_return_net_mean'])} | {_fmt(_delta(here.get('net'), canon['strategy_return_net_mean']), signed=True)} |"
        )
    lines.append("")
    lines.append("## Data inventory per ticker")
    lines.append("")
    lines.append("| ticker | rows (common-valid) | span | baseline cols | macro cols per arm | step used | folds/arm |")
    lines.append("|---|---|---|---|---|---|---|")
    for info in ticker_info:
        cand = info.get("candidate_cols", {})
        cand_str = "; ".join(f"{g}={len(cols)}" for g, cols in cand.items()) or "—"
        lines.append(
            f"| {info['ticker']} | {info['n_common']} ({info['n_raw']} raw) | {_fmt_date(info['date_min'])} → {_fmt_date(info['date_max'])} "
            f"| {info['n_baseline']} | {cand_str} | {info['step']} | {info['n_folds_planned']} |"
        )
    lines.append("")
    lines.append("Macro column details:")
    lines.append("")
    for info in ticker_info:
        for group, note in info.get("candidate_notes", {}).items():
            lines.append(f"- `{info['ticker']}` **{group}**: {note}")
    lines.append("")
    lines.append("## I18-style gate checks")
    lines.append("")
    for group in ALL_GROUPS:
        summary = summaries.get(group)
        if not summary:
            continue
        lines.append(f"### {group} — verdict: **{verdicts.get(group, ('—', ''))[0]}**")
        lines.append("")
        lines.append("| check | pass | value |")
        lines.append("|---|---|---|")
        for name, passed, detail in gate_checks(summary):
            lines.append(f"| {name} | {'yes' if passed else 'no'} | {detail} |")
        lines.append("")
    lines.append("## Per-ticker paired deltas")
    lines.append("")
    for group in ALL_GROUPS:
        summary = summaries.get(group)
        if not summary:
            continue
        lines.append(f"### {group} — verdict: **{verdicts.get(group, ('—', ''))[0]}**")
        lines.append("")
        lines.append(
            "| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | worst-fold ΔAUC | base acc | Δacc mean±std | "
            "Δnet/fold mean±std | Δpos.changes mean±std | Δcost mean |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for r in summary:
            label = r["ticker"] if r.get("scope") == "ticker" else "**POOLED (folds)**"
            lines.append(
                f"| {label} | {r['n_folds']} | {_fmt(r.get('base_auc_mean'))} | {_fmt(r.get('treat_auc_mean'))} "
                f"| {_fmt(r.get('delta_auc_mean'), signed=True)}±{_fmt(r.get('delta_auc_std'))} "
                f"| {_fmt(r.get('delta_auc_worst'), signed=True)} "
                f"| {_fmt(r.get('base_accuracy_mean'))} | {_fmt(r.get('delta_accuracy_mean'), signed=True)}±{_fmt(r.get('delta_accuracy_std'))} "
                f"| {_fmt(r.get('delta_strategy_return_net_mean'), signed=True)}±{_fmt(r.get('delta_strategy_return_net_std'))} "
                f"| {_fmt(r.get('delta_position_changes_mean'), signed=True)}±{_fmt(r.get('delta_position_changes_std'))} "
                f"| {_fmt(r.get('delta_cost_mean'), signed=True)} |"
            )
        lines.append("")
    lines.append("## Fold-level paired deltas (appendix)")
    lines.append("")
    for group, deltas in paired_by_group.items():
        if deltas is None or deltas.empty:
            lines.append(f"### {group}\n\n_No paired folds._\n")
            continue
        lines.append(f"### {group}")
        lines.append("")
        lines.append("| ticker | period | test_start | base AUC | treat AUC | ΔAUC | Δacc | Δnet | Δpos.changes |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for _, r in deltas.sort_values(["ticker", "period"]).iterrows():
            lines.append(
                f"| {r['ticker']} | {int(r['period'])} | {_fmt_date(r['test_start'])} | {_fmt(r.get('base_auc'))} "
                f"| {_fmt(r.get('treat_auc'))} | {_fmt(r.get('delta_auc'), signed=True)} | {_fmt(r.get('delta_accuracy'), signed=True)} "
                f"| {_fmt(r.get('delta_strategy_return_net'), signed=True)} | {_fmt(r.get('delta_position_changes'), signed=True)} |"
            )
        lines.append("")
    if macro_notes or notes:
        lines.append("## Execution notes")
        lines.append("")
        for note in [*macro_notes, *notes]:
            lines.append(f"- {note}")
        lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/macro_ab.py            # reads data/raw/macro_*.csv (offline)")
    lines.append("uv run python docs/research/macro_ab.py --refresh-macro   # re-fetches from yfinance")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="macro_ab",
        description="Walk-forward A/B for macro features (VIX/sector/treasury/USD) vs canonical baseline. Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to evaluate (default: every interim ticker).")
    parser.add_argument("--groups", nargs="*", default=list(ALL_GROUPS), choices=list(ALL_GROUPS), help="Macro arms to test (default: all).")
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--macro-dir", type=Path, default=DEFAULT_MACRO_DIR, help="Where macro_*.csv live / are saved.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Markdown report to write.")
    parser.add_argument("--refresh-macro", action="store_true", help="Re-fetch macro series from yfinance even if local CSVs exist.")
    parser.add_argument("--fetch-only", action="store_true", help="Only fetch/save the macro CSVs, then exit.")
    parser.add_argument("--embargo", type=int, default=DEFAULT_EMBARGO)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--train-size", type=int, default=DEFAULT_TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=DEFAULT_TEST_SIZE)
    parser.add_argument("--step-size", type=int, default=0, help="Fixed step between folds (default 0 = auto-spread max-folds evenly over history).")
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help="Folds per ticker/arm (default 16; 0 = all folds that fit).")
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    started = time.time()
    # Import here so --help stays cheap and import errors are localised.
    from walk_forward_canonical import enforce_embargo, run_walk_forward_for_frame

    embargo = enforce_embargo(args.embargo, TARGET_HORIZON)
    notes: list[str] = []
    groups = tuple(dict.fromkeys(args.groups))
    max_folds: int | None = int(args.max_folds) if args.max_folds and int(args.max_folds) > 0 else None

    macro_data, macro_notes = load_macro_data(args.macro_dir, refresh=args.refresh_macro)
    for note in macro_notes:
        print(f"[macro] {note}")
    if args.fetch_only:
        return 0

    files = {
        p.stem.removeprefix("features_").removesuffix("_ml_ready"): p
        for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))
    }
    if args.tickers:
        wanted = [t.upper() for t in args.tickers]
        missing = [t for t in wanted if t not in files]
        if missing:
            notes.append(f"Tickers without interim data (skipped): {', '.join(missing)}.")
        files = {t: files[t] for t in wanted if t in files}
    if not files:
        notes.append(f"No interim files in {args.interim_dir}; nothing to evaluate.")
        report = render_report(
            elapsed_s=time.time() - started,
            args=args,
            macro_coverage_rows=[],
            macro_notes=macro_notes,
            canonical_means={},
            ticker_info=[],
            summaries={},
            verdicts={g: ("not-testable", "no interim data") for g in groups},
            paired_by_group={},
            notes=notes,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data; report written to {args.output}")
        return 0

    raw_frames: dict[str, pd.DataFrame] = {}
    for ticker, path in files.items():
        frame = pd.read_csv(path, parse_dates=["timestamp"])
        for col in ("timestamp", "close", "target"):
            if col not in frame.columns:
                raise SystemExit(f"{path}: missing required column {col!r}")
        raw_frames[ticker] = frame.sort_values("timestamp").reset_index(drop=True)

    price_dates = {ts for frame in raw_frames.values() for ts in frame["timestamp"]}
    price_min, price_max = min(price_dates), max(price_dates)
    coverage_rows = macro_coverage(macro_data, price_dates, price_min, price_max)

    # ---- Pass 1: build frames, common-valid rows, fold geometry ----
    prepared: dict[str, dict[str, Any]] = {}
    ticker_info: list[dict[str, Any]] = []
    for ticker in sorted(raw_frames):
        raw = raw_frames[ticker]
        baseline_cols = available_feature_cols(raw)
        combined, cand_cols, cand_notes = build_combined_frame(raw, groups, macro_data)

        all_cand = list(dict.fromkeys(c for g in groups for c in cand_cols.get(g, [])))
        common = combined.dropna(subset=[*baseline_cols, *all_cand, "close", "target", "timestamp"]).copy()
        step = effective_step(
            len(common),
            train_size=args.train_size,
            test_size=args.test_size,
            embargo=embargo,
            step_size=args.step_size,
            max_folds=max_folds,
        )
        starts = fold_starts(len(common), train_size=args.train_size, test_size=args.test_size, embargo=embargo, step=step)
        if max_folds is not None:
            starts = starts[:max_folds]

        info: dict[str, Any] = {
            "ticker": ticker,
            "n_raw": int(len(raw)),
            "n_common": int(len(common)),
            "date_min": raw["timestamp"].min(),
            "date_max": raw["timestamp"].max(),
            "n_baseline": len(baseline_cols),
            "candidate_cols": {g: cand_cols.get(g, []) for g in groups},
            "candidate_notes": {g: cand_notes[g] for g in groups if g in cand_notes},
            "step": int(step),
            "n_folds_planned": int(len(starts)),
        }
        ticker_info.append(info)
        prepared[ticker] = {
            "frame": common,
            "baseline_cols": baseline_cols,
            "cand_cols": cand_cols,
            "step": int(step),
            "starts": starts,
        }
        notes.append(
            f"{ticker}: raw={len(raw)} common-valid={len(common)} baseline_cols={len(baseline_cols)} "
            + ", ".join(f"{g}={len(info['candidate_cols'].get(g, []))}" for g in groups)
            + f" step={step} folds={len(starts)}."
        )

    active_groups = list(groups)
    # An arm with zero candidate columns in every ticker cannot be tested.
    for g in list(active_groups):
        if not any(prepared[t]["cand_cols"].get(g) for t in prepared):
            active_groups.remove(g)
            notes.append(f"Arm {g}: no candidate columns generated in any ticker; marked not-testable.")

    # ---- Pass 2: fit baseline once per ticker, then each active treatment ----
    baseline_folds: dict[str, pd.DataFrame] = {}
    treatment_folds: dict[str, dict[str, pd.DataFrame]] = {g: {} for g in active_groups}
    for ticker in sorted(prepared):
        prep = prepared[ticker]
        frame = prep["frame"]
        base = run_walk_forward_for_frame(
            frame,
            prep["baseline_cols"],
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
        baseline_folds[ticker] = base
        if base.empty:
            notes.append(f"{ticker}: baseline produced 0 folds.")
            continue
        for g in active_groups:
            cols = [*prep["baseline_cols"], *prep["cand_cols"].get(g, [])]
            folds = run_walk_forward_for_frame(
                frame,
                cols,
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
            treatment_folds[g][ticker] = folds
            if folds.empty:
                notes.append(f"{ticker}/{g}: treatment produced 0 folds.")

    # Baseline reproduction means (for the canonical-report comparison section).
    for info in ticker_info:
        base = baseline_folds.get(info["ticker"], pd.DataFrame())
        info["baseline_mean"] = {
            "accuracy": _stats(base["accuracy"])["mean"] if not base.empty else float("nan"),
            "auc": _stats(base["auc"])["mean"] if not base.empty else float("nan"),
            "net": _stats(base["strategy_return_net"])["mean"] if not base.empty else float("nan"),
        }

    # Fold-identity check: baseline vs treatment test spans must match.
    for g in active_groups:
        for ticker in sorted(treatment_folds.get(g, {})):
            b, t = baseline_folds.get(ticker), treatment_folds[g].get(ticker)
            if b is None or t is None or b.empty or t.empty:
                continue
            if len(b) != len(t) or not (pd.to_datetime(b["test_start"]).values == pd.to_datetime(t["test_start"]).values).all():
                notes.append(f"WARNING: fold spans differ between baseline and {g} for {ticker} (paired merge may drop folds).")

    # ---- Paired summaries + verdicts ----
    summaries: dict[str, list[dict[str, Any]]] = {}
    paired_by_group: dict[str, pd.DataFrame] = {}
    verdicts: dict[str, tuple[str, str]] = {}
    for g in groups:
        if g not in active_groups:
            verdicts[g] = ("not-testable", "no candidate columns generated in any ticker")
            paired_by_group[g] = pd.DataFrame()
            continue
        parts: list[pd.DataFrame] = []
        for ticker in sorted(treatment_folds.get(g, {})):
            b, t = baseline_folds.get(ticker), treatment_folds[g].get(ticker)
            if b is None or t is None or b.empty or t.empty:
                continue
            parts.append(paired_deltas(b, t))
        deltas = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        paired_by_group[g] = deltas
        summary = summarize_deltas(deltas, g) if not deltas.empty else []
        summaries[g] = summary
        verdicts[g] = verdict_for_group(g, summary, n_paired=int(len(deltas)), testable=True)

    canonical_means = load_canonical_means(CANONICAL_REPORT)
    if not canonical_means:
        notes.append(f"Could not parse per-ticker means from `{CANONICAL_REPORT.relative_to(ROOT)}`; reproduction table left blank.")

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        macro_coverage_rows=coverage_rows,
        macro_notes=macro_notes,
        canonical_means=canonical_means,
        ticker_info=ticker_info,
        summaries=summaries,
        verdicts=verdicts,
        paired_by_group=paired_by_group,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"macro_ab elapsed={elapsed:.1f}s embargo={embargo} cost_per_side={args.cost_per_side}")
    for g in groups:
        verdict, reason = verdicts[g]
        summary = summaries.get(g, [])
        pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
        print(
            f"{g}: verdict={verdict} pooled_dAUC={_fmt(pooled.get('delta_auc_mean'), signed=True)} "
            f"dACC={_fmt(pooled.get('delta_accuracy_mean'), signed=True)} "
            f"dNet={_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
            f"dPosChanges={_fmt(pooled.get('delta_position_changes_mean'), signed=True)} "
            f"worstFold_dAUC={_fmt(pooled.get('delta_auc_worst'), signed=True)} folds={pooled.get('n_folds', 0)} ({reason})"
        )
        for r in summary:
            if r.get("scope") == "ticker":
                print(
                    f"  {r['ticker']}: folds={r['n_folds']} dAUC={_fmt(r.get('delta_auc_mean'), signed=True)} "
                    f"dACC={_fmt(r.get('delta_accuracy_mean'), signed=True)} dNet={_fmt(r.get('delta_strategy_return_net_mean'), signed=True)}"
                )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
