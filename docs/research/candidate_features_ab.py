"""Walk-forward A/B for recently added candidate features (EXPERIMENT ONLY).

Measures whether candidate feature groups that were added to
``inversion/features/`` but deliberately NOT wired into training defaults
actually help, using identical walk-forward folds per ticker:

- (a) ``mr_expma``: ``add_mean_reversion_features`` +
  ``add_expma_slope_features`` (``mr_*`` / ``expma_*`` columns).
- (b) ``tc``: temporal-clustering proxies ``tc_*`` from
  ``add_temporal_clustering_features`` (the single-ticker path used by
  ``add_derived_features``), added on the fly because the interim CSVs
  predate them.
- (c) ``comention``: ``add_comention_centrality_features`` from the local
  news corpus in ``data/raw/news_*_live.csv`` — only fitted if the news
  actually covers the walk-forward folds (see coverage gate below);
  otherwise reported as not-testable with the measured coverage. No
  synthetic news is ever fabricated.

Out of scope (declared, not silently dropped):

- ``neutralize_cross_section``: pooled same-day cross-section transform.
  The canonical evaluation here is per-ticker; a pooled-panel model is a
  different experiment and its folds are not comparable to these.
- TA features emitted by ``add_derived_features``: not one of the named
  candidate groups for this experiment.

Methodology (identical for baseline and every treatment arm):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv``. Baseline columns
  are exactly ``inversion.models.constants.available_feature_cols(df)``,
  as in ``scripts/walk_forward_canonical.py``.
- Candidate columns are added post-hoc to the interim frame with the
  existing ``add_*`` functions (all past-only / trailing windows), on the
  full sorted series, *before* any row dropping.
- Rows that are NaN in the baseline OR in any tested candidate group are
  dropped from BOTH arms (common valid rows). This is load-bearing:
  candidate warmup NaNs would otherwise shift the fold row positions and
  the comparison would not be paired. The dropped rows are almost all
  the ``ma_200`` warmup at the start of each series.
- Walk-forward via ``run_walk_forward_for_frame`` from
  ``scripts/walk_forward_canonical.py`` (read-only import): rolling
  train=500 / test=63, embargo=5 (= target horizon), costs 15 bps/side,
  ``RandomForestClassifier(n_estimators=100, class_weight="balanced")``.
- Fold subsampling: by default ``--max-folds`` folds per ticker are spread
  evenly across the whole history by choosing the step per ticker
  (``step = (n - train - embargo - test) // (max_folds - 1)``), instead of
  taking only the earliest folds. Pass ``--step-size`` to override (then
  ``--max-folds`` truncates to the first folds, canonical behaviour).
- Metrics per fold: accuracy, AUC, strategy return net/gross (canonical
  definition), cost, and position changes (turnover proxy). Deltas are
  paired per fold (treatment - baseline on the same fold).

Comention coverage gate: the comention arm is only fitted when at least
6 pooled folds (across tickers) have >= 5 rows with
``comention_mention_count > 0`` in BOTH train and test windows, covering
at least 3 tickers. Otherwise the group is reported as ``not-testable``
with per-ticker coverage diagnostics. ``--force-comention`` overrides.

Verdict rule per group (stated here so the raw deltas can be re-read
against any other threshold):

- ``not-testable``: no candidate columns generated, < 3 paired folds, or
  the comention coverage gate fails.
- ``adopt-candidate``: pooled-fold mean delta AUC >= +0.005 AND pooled
  mean delta accuracy >= 0 AND ticker-mean delta AUC >= +0.005 AND
  delta AUC mean > 0 in at least 4 tickers.
- ``no-lift``: tested, but the adopt-candidate rule is not met.

This script writes only its markdown report (default
``docs/research/candidate_features_ab_report.md``). It changes no
production code and wires nothing into training defaults.

Usage:
    uv run python docs/research/candidate_features_ab.py
    uv run python docs/research/candidate_features_ab.py --tickers AAPL MSFT --max-folds 8
    uv run python docs/research/candidate_features_ab.py --groups tc --max-folds 0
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

from inversion.features.build_features import add_temporal_clustering_features  # noqa: E402
from inversion.features.market_features import (  # noqa: E402
    add_expma_slope_features,
    add_mean_reversion_features,
)
from inversion.models.constants import available_feature_cols  # noqa: E402

DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_NEWS_DIR = ROOT / "data" / "raw"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "candidate_features_ab_report.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 16

GROUP_MR_EXPMMA = "mr_expma"
GROUP_TC = "tc"
GROUP_COMENTION = "comention"
ALL_GROUPS = (GROUP_MR_EXPMMA, GROUP_TC, GROUP_COMENTION)

COMENTION_MIN_COVERED_FOLDS = 6
COMENTION_MIN_TICKERS_COVERED = 3
COMENTION_MIN_NONZERO_ROWS_PER_WINDOW = 5

ADOPT_MIN_DELTA_AUC = 0.005
ADOPT_MIN_POSITIVE_TICKERS = 4

METRICS = ["auc", "accuracy", "strategy_return_net", "strategy_return_gross", "position_changes", "cost"]


# ---------------------------------------------------------------------------
# News loading / coverage diagnostics
# ---------------------------------------------------------------------------


def load_news(news_dir: Path) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Load ``news_<TICKER>_live.csv`` files into one (date, text, ticker) frame.

    Returns the combined frame (empty with the expected columns when no
    files exist) plus per-file diagnostics: rows, parsed date range. The
    ``*_gdelt.csv`` files are counted in diagnostics only if parseable
    dates are found under ``fecha``; they are not merged into the
    comention input (mixed formats / tiny recent-only coverage), which
    the report states explicitly.
    """
    cols = ["date", "text", "ticker"]
    parts: list[pd.DataFrame] = []
    diagnostics: list[dict[str, Any]] = []
    for path in sorted(news_dir.glob("news_*_live.csv")):
        ticker = path.stem.removeprefix("news_").removesuffix("_live").upper()
        raw = pd.read_csv(path)
        dates = pd.to_datetime(raw["fecha"], errors="coerce", utc=True, format="mixed")
        diag: dict[str, Any] = {
            "file": path.name,
            "ticker": ticker,
            "rows": int(len(raw)),
            "date_min": dates.min(),
            "date_max": dates.max(),
        }
        diagnostics.append(diag)
        part = pd.DataFrame(
            {
                "date": dates.dt.tz_convert("UTC").dt.tz_localize(None).dt.normalize(),
                "text": (
                    raw.get("titulo", pd.Series("", index=raw.index)).fillna("").astype(str)
                    + " "
                    + raw.get("cuerpo", pd.Series("", index=raw.index)).fillna("").astype(str)
                ),
                "ticker": ticker,
            }
        )
        parts.append(part)
    for path in sorted(news_dir.glob("news_*_gdelt.csv")):
        raw = pd.read_csv(path)
        dates = pd.to_datetime(raw["fecha"], errors="coerce", utc=True, format="mixed")
        diagnostics.append(
            {
                "file": path.name,
                "ticker": path.stem.removeprefix("news_").removesuffix("_gdelt").upper(),
                "rows": int(len(raw)),
                "date_min": dates.min(),
                "date_max": dates.max(),
                "note": "gdelt snapshot; counted for diagnostics, not merged into comention input",
            }
        )
    if not parts:
        return pd.DataFrame(columns=cols), diagnostics
    news = pd.concat(parts, ignore_index=True).dropna(subset=["date"])
    return news, diagnostics


# ---------------------------------------------------------------------------
# Feature construction (post-hoc, past-only, on the full sorted series)
# ---------------------------------------------------------------------------


def build_combined_frame(
    df: pd.DataFrame,
    ticker: str,
    groups: tuple[str, ...],
    news: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, list[str]], dict[str, str]]:
    """Add candidate groups to a sorted interim frame.

    Returns (combined_frame, {group: candidate_cols}, {group: note}).
    Candidate columns are exactly the columns each ``add_*`` call adds.
    """
    out = df.copy()
    cand: dict[str, list[str]] = {}
    notes: dict[str, str] = {}

    if GROUP_MR_EXPMMA in groups:
        before = set(out.columns)
        augmented = add_expma_slope_features(add_mean_reversion_features(out))
        new_cols = [c for c in augmented.columns if c not in before]
        out = augmented
        cand[GROUP_MR_EXPMMA] = new_cols
        notes[GROUP_MR_EXPMMA] = f"{len(new_cols)} columns: {', '.join(new_cols)}"

    if GROUP_TC in groups:
        before = set(out.columns)
        augmented = add_temporal_clustering_features(out)
        new_cols = [c for c in augmented.columns if c not in before and c.startswith("tc_")]
        out = augmented
        cand[GROUP_TC] = new_cols
        notes[GROUP_TC] = (
            f"{len(new_cols)} columns: {', '.join(new_cols)}"
            if new_cols
            else "add_temporal_clustering_features emitted no tc_* columns (module unavailable or missing OHLCV inputs)"
        )

    if GROUP_COMENTION in groups:
        if news.empty:
            cand[GROUP_COMENTION] = []
            notes[GROUP_COMENTION] = "no news rows loaded from data/raw/news_*_live.csv"
        else:
            from inversion.features.sentiment_features import add_comention_centrality_features

            injected = []
            if "ticker" not in out.columns:
                out["ticker"] = ticker
                injected.append("ticker")
            if "date" not in out.columns:
                out["date"] = pd.to_datetime(out["timestamp"]).dt.normalize()
                injected.append("date")
            before = set(out.columns)
            augmented = add_comention_centrality_features(
                out,
                news_df=news,
                window_days=20,
                date_col="date",
                text_col="text",
                ticker_col="ticker",
            )
            new_cols = [c for c in augmented.columns if c not in before and c.startswith("comention_")]
            out = augmented.drop(columns=[c for c in injected if c in augmented.columns])
            cand[GROUP_COMENTION] = new_cols
            notes[GROUP_COMENTION] = f"{len(new_cols)} columns: {', '.join(new_cols)}"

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
        return {"mean": float("nan"), "std": float("nan"), "n": 0}
    return {"mean": float(arr.mean()), "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0, "n": int(len(arr))}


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
            pooled[f"delta_{m}_ticker_mean_of_means"] = float(
                np.nanmean([r[f"delta_{m}_mean"] for r in ticker_rows if f"delta_{m}_mean" in r])
            ) if ticker_rows else float("nan")
            b = _stats(deltas[f"base_{m}"]) if f"base_{m}" in deltas else {"mean": float("nan")}
            t = _stats(deltas[f"treat_{m}"]) if f"treat_{m}" in deltas else {"mean": float("nan")}
            pooled[f"base_{m}_mean"] = b["mean"]
            pooled[f"treat_{m}_mean"] = t["mean"]
    rows.append(pooled)
    return rows


def verdict_for_group(group: str, summary: list[dict[str, Any]], *, n_paired: int, testable: bool, reason: str = "") -> tuple[str, str]:
    if not testable:
        return "not-testable", reason or "coverage / generation gate failed (see diagnostics)"
    if n_paired < 3:
        return "not-testable", f"only {n_paired} paired folds (< 3)"
    pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
    ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
    d_auc = pooled.get("delta_auc_mean", float("nan"))
    d_acc = pooled.get("delta_accuracy_mean", float("nan"))
    d_auc_ticker_mean = pooled.get("delta_auc_ticker_mean_of_means", float("nan"))
    positive_tickers = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
    reasons = []
    if not (np.isfinite(d_auc) and d_auc >= ADOPT_MIN_DELTA_AUC):
        reasons.append(f"pooled mean delta AUC {d_auc:.4f} < +{ADOPT_MIN_DELTA_AUC:.3f}")
    if not (np.isfinite(d_acc) and d_acc >= 0):
        reasons.append(f"pooled mean delta accuracy {d_acc:.4f} < 0")
    if not (np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= ADOPT_MIN_DELTA_AUC):
        reasons.append(f"ticker-mean delta AUC {d_auc_ticker_mean:.4f} < +{ADOPT_MIN_DELTA_AUC:.3f}")
    if positive_tickers < ADOPT_MIN_POSITIVE_TICKERS:
        reasons.append(f"positive delta AUC in only {positive_tickers}/{len(ticker_rows)} tickers (< {ADOPT_MIN_POSITIVE_TICKERS})")
    if reasons:
        return "no-lift", "; ".join(reasons)
    return "adopt-candidate", "all adopt-candidate criteria met (see methodology)"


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


def render_report(
    *,
    elapsed_s: float,
    args: argparse.Namespace,
    ticker_info: list[dict[str, Any]],
    news_diagnostics: list[dict[str, Any]],
    summaries: dict[str, list[dict[str, Any]]],
    verdicts: dict[str, tuple[str, str]],
    paired_by_group: dict[str, pd.DataFrame],
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Candidate features A/B — walk-forward experiment (no production wiring)")
    lines.append("")
    lines.append(
        "> **Experiment only.** These candidate groups exist in `inversion/features/` but are NOT wired "
        "into training defaults. This report measures them against the current baseline on identical "
        "walk-forward folds. Nothing here changes production code."
    )
    lines.append("")
    lines.append("## Headline verdicts")
    lines.append("")
    lines.append("| group | verdict | pooled ΔAUC (mean±std, folds) | pooled Δaccuracy | Δnet return/fold | Δposition changes/fold | tickers ΔAUC>0 |")
    lines.append("|---|---|---|---|---|---|---|")
    for group in ALL_GROUPS:
        if group not in summaries and group not in verdicts:
            continue
        verdict, _reason = verdicts.get(group, ("not-tested", ""))
        summary = summaries.get(group, [])
        pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
        ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
        pos = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
        n_t = len(ticker_rows)
        label = {"mr_expma": "(a) mean-reversion + EXPMA slope", "tc": "(b) temporal-clustering proxies tc_*", "comention": "(c) co-mention centrality"}[group]
        lines.append(
            f"| {label} | **{verdict}** | {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} "
            f"| {_fmt(pooled.get('delta_accuracy_mean'), signed=True)} | {_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_position_changes_mean'), signed=True)} | {pos}/{n_t} |"
        )
    lines.append("")
    for group in ALL_GROUPS:
        if group in verdicts:
            lines.append(f"- **{group}**: {verdicts[group][0]} — {verdicts[group][1]}.")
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
        "(the canonical contract), identical to `scripts/walk_forward_canonical.py`."
    )
    lines.append(
        "- Candidate columns are added post-hoc on the full timestamp-sorted series with the existing "
        "`add_*` functions (trailing/past-only), then **common valid rows** are used: rows NaN in baseline "
        "or in any tested candidate group are dropped from BOTH arms, so every arm sees identical row "
        "positions and identical folds (paired per fold)."
    )
    lines.append(
        "- Metrics per fold: accuracy, AUC, strategy return net/gross (long if previous prediction=1, "
        "canonical definition), cost, position changes (turnover proxy). Δ = treatment − baseline, paired."
    )
    lines.append(
        f"- **adopt-candidate** rule: pooled-fold mean ΔAUC ≥ +{ADOPT_MIN_DELTA_AUC:.3f} AND pooled mean "
        f"Δaccuracy ≥ 0 AND ticker-mean-of-means ΔAUC ≥ +{ADOPT_MIN_DELTA_AUC:.3f} AND ΔAUC mean > 0 in "
        f"≥ {ADOPT_MIN_POSITIVE_TICKERS} tickers. Otherwise a tested group is **no-lift**. "
        "**not-testable** = gate/coverage failure below. Thresholds are stated so raw deltas can be re-read."
    )
    lines.append(
        "- Out of scope (declared): `neutralize_cross_section` (pooled same-day cross-section; needs a pooled "
        "panel model, folds not comparable to per-ticker canonical WF) and TA features from "
        "`add_derived_features` (not a named group in this experiment)."
    )
    lines.append("")
    lines.append("## Data inventory per ticker")
    lines.append("")
    lines.append("| ticker | rows (common-valid) | span | baseline cols | candidate cols generated | step used | folds/arm |")
    lines.append("|---|---|---|---|---|---|---|")
    for info in ticker_info:
        cand = info.get("candidate_cols", {})
        cand_str = "; ".join(f"{g}={len(cols)}" for g, cols in cand.items()) or "—"
        lines.append(
            f"| {info['ticker']} | {info['n_common']} ({info['n_raw']} raw) | {_fmt_date(info['date_min'])} → {_fmt_date(info['date_max'])} "
            f"| {info['n_baseline']} | {cand_str} | {info['step']} | {info['n_folds_planned']} |"
        )
    lines.append("")
    lines.append("Candidate column details:")
    lines.append("")
    for info in ticker_info:
        for group, note in info.get("candidate_notes", {}).items():
            lines.append(f"- `{info['ticker']}` **{group}**: {note}")
    lines.append("")
    lines.append("## News / comention diagnostics")
    lines.append("")
    if news_diagnostics:
        lines.append("| file | ticker | rows | parsed date range | rows in ticker interim span |")
        lines.append("|---|---|---|---|---|")
        info_by_ticker = {i["ticker"]: i for i in ticker_info}
        for d in news_diagnostics:
            tinfo = info_by_ticker.get(d["ticker"], {})
            in_span = "—"
            if tinfo and pd.notna(d.get("date_min")) and pd.notna(d.get("date_max")):
                lo, hi = pd.Timestamp(tinfo["date_min"]), pd.Timestamp(tinfo["date_max"])
                dmin, dmax = pd.Timestamp(d["date_min"]), pd.Timestamp(d["date_max"])
                if dmin.tzinfo is not None:
                    dmin = dmin.tz_localize(None)
                if dmax.tzinfo is not None:
                    dmax = dmax.tz_localize(None)
                in_span = str(int(d.get("rows_in_span", 0))) if "rows_in_span" in d else "—"
                _ = (lo, hi, dmin, dmax)
            suffix = f" ({d['note']})" if d.get("note") else ""
            lines.append(
                f"| {d['file']}{suffix} | {d['ticker']} | {d['rows']} | {_fmt_date(d['date_min'])} → {_fmt_date(d['date_max'])} | {in_span} |"
            )
    else:
        lines.append("_No `data/raw/news_*.csv` files found._")
    lines.append("")
    for info in ticker_info:
        cov = info.get("comention_coverage")
        if cov:
            lines.append(
                f"- `{info['ticker']}` comention coverage in common-valid rows: "
                f"{cov['nonzero_rows']}/{cov['n_rows']} rows with mention_count>0 "
                f"({cov['nonzero_share']:.2%}), first {_fmt_date(cov.get('first_nonzero'))}, "
                f"covered folds (train≥{COMENTION_MIN_NONZERO_ROWS_PER_WINDOW} & test≥{COMENTION_MIN_NONZERO_ROWS_PER_WINDOW} nonzero rows): "
                f"{cov['covered_folds']}/{cov['planned_folds']}."
            )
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
            "| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | base acc | Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean±std | Δcost mean |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for r in summary:
            if r.get("scope") == "ticker":
                label = r["ticker"]
            else:
                label = "**POOLED (folds)**"
            lines.append(
                f"| {label} | {r['n_folds']} | {_fmt(r.get('base_auc_mean'))} | {_fmt(r.get('treat_auc_mean'))} "
                f"| {_fmt(r.get('delta_auc_mean'), signed=True)}±{_fmt(r.get('delta_auc_std'))} "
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
    if notes:
        lines.append("## Execution notes")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/candidate_features_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="candidate_features_ab",
        description="Walk-forward A/B for candidate feature groups (mr_expma, tc, comention) vs canonical baseline. Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to evaluate (default: every interim ticker).")
    parser.add_argument("--groups", nargs="*", default=list(ALL_GROUPS), choices=list(ALL_GROUPS), help="Candidate groups to test (default: all).")
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--news-dir", type=Path, default=DEFAULT_NEWS_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Markdown report to write.")
    parser.add_argument("--embargo", type=int, default=DEFAULT_EMBARGO)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--train-size", type=int, default=DEFAULT_TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=DEFAULT_TEST_SIZE)
    parser.add_argument("--step-size", type=int, default=0, help="Fixed step between folds (default 0 = auto-spread max-folds evenly over history).")
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help="Folds per ticker/arm (default 16; 0 = all folds that fit).")
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--force-comention", action="store_true", help="Fit comention arm even if the coverage gate fails (report will flag it).")
    args = parser.parse_args(argv)

    started = time.time()
    # Import here so --help stays cheap and import errors are localised.
    from walk_forward_canonical import enforce_embargo, run_walk_forward_for_frame

    embargo = enforce_embargo(args.embargo, TARGET_HORIZON)
    notes: list[str] = []
    groups = tuple(dict.fromkeys(args.groups))
    max_folds: int | None = int(args.max_folds) if args.max_folds and int(args.max_folds) > 0 else None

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
            ticker_info=[],
            news_diagnostics=[],
            summaries={},
            verdicts={g: ("not-testable", "no interim data") for g in groups},
            paired_by_group={},
            notes=notes,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data; report written to {args.output}")
        return 0

    news, news_diagnostics = load_news(args.news_dir)
    if news.empty:
        notes.append("News corpus empty: no usable rows from `data/raw/news_*_live.csv` (comention will be not-testable).")
    else:
        notes.append(
            f"News corpus (live files): {len(news)} rows, {news['ticker'].nunique()} tickers, "
            f"{_fmt_date(news['date'].min())} → {_fmt_date(news['date'].max())}. "
            "GDELT snapshot files, if present, are diagnostics-only (mixed date formats, recent-only)."
        )

    # ---- Pass 1: build frames, common-valid rows, fold geometry, coverage ----
    prepared: dict[str, dict[str, Any]] = {}
    ticker_info: list[dict[str, Any]] = []
    for ticker in sorted(files):
        path = files[ticker]
        raw = pd.read_csv(path, parse_dates=["timestamp"])
        for col in ("timestamp", "close", "target"):
            if col not in raw.columns:
                raise SystemExit(f"{path}: missing required column {col!r}")
        raw = raw.sort_values("timestamp").reset_index(drop=True)
        baseline_cols = available_feature_cols(raw)
        combined, cand_cols, cand_notes = build_combined_frame(raw, ticker, groups, news)

        # Rows-in-span counts for the news diagnostics table (live files).
        lo, hi = pd.Timestamp(raw["timestamp"].min()), pd.Timestamp(raw["timestamp"].max())
        for d in news_diagnostics:
            if d["ticker"] == ticker and d["file"].endswith("_live.csv"):
                in_span = int(((news["ticker"] == ticker) & (news["date"] >= lo) & (news["date"] <= hi)).sum()) if not news.empty else 0
                d["rows_in_span"] = max(d.get("rows_in_span", 0), in_span)

        all_cand = [c for g in groups for c in cand_cols.get(g, [])]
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
        planned = max_folds if max_folds is not None else len(starts)
        # Canonical runner derives its fold count from step/max_folds; planned
        # folds for coverage = starts actually selected.
        coverage = None
        if GROUP_COMENTION in groups and cand_cols.get(GROUP_COMENTION):
            mention = pd.to_numeric(common["comention_mention_count"], errors="coerce").fillna(0.0)
            covered = 0
            for s in starts:
                tr = mention.iloc[s : s + args.train_size]
                te = mention.iloc[s + args.train_size + embargo : s + args.train_size + embargo + args.test_size]
                if (tr > 0).sum() >= COMENTION_MIN_NONZERO_ROWS_PER_WINDOW and (te > 0).sum() >= COMENTION_MIN_NONZERO_ROWS_PER_WINDOW:
                    covered += 1
            nonzero = mention > 0
            coverage = {
                "n_rows": int(len(common)),
                "nonzero_rows": int(nonzero.sum()),
                "nonzero_share": float(nonzero.mean()) if len(common) else 0.0,
                "first_nonzero": common.loc[nonzero, "timestamp"].min() if nonzero.any() else None,
                "covered_folds": int(covered),
                "planned_folds": int(len(starts)),
            }

        info = {
            "ticker": ticker,
            "n_raw": int(len(raw)),
            "n_common": int(len(common)),
            "date_min": raw["timestamp"].min(),
            "date_max": raw["timestamp"].max(),
            "n_baseline": len(baseline_cols),
            "candidate_cols": cand_cols,
            "candidate_notes": cand_notes,
            "step": int(step),
            "n_folds_planned": int(len(starts)),
            "comention_coverage": coverage,
        }
        ticker_info.append(info)
        prepared[ticker] = {
            "frame": common,
            "baseline_cols": baseline_cols,
            "cand_cols": cand_cols,
            "step": int(step),
            "starts": starts,
            "coverage": coverage,
        }
        notes.append(
            f"{ticker}: raw={len(raw)} common-valid={len(common)} baseline_cols={len(baseline_cols)} "
            f"candidates=" + ", ".join(f"{g}={len(cand_cols.get(g, []))}" for g in groups) + f" step={step} folds={len(starts)}."
        )

    # ---- Comention coverage gate (pooled) ----
    comention_testable = True
    comention_reason = ""
    if GROUP_COMENTION in groups:
        total_covered = sum(i["comention_coverage"]["covered_folds"] for i in ticker_info if i.get("comention_coverage"))
        tickers_covered = sum(1 for i in ticker_info if i.get("comention_coverage") and i["comention_coverage"]["covered_folds"] > 0)
        any_cols = any(prepared[t]["cand_cols"].get(GROUP_COMENTION) for t in prepared)
        if not any_cols:
            comention_testable = False
            comention_reason = "no comention columns generated (no usable news corpus)"
        elif not args.force_comention and (total_covered < COMENTION_MIN_COVERED_FOLDS or tickers_covered < COMENTION_MIN_TICKERS_COVERED):
            comention_testable = False
            comention_reason = (
                f"coverage gate failed: {total_covered} pooled covered folds "
                f"(>= {COMENTION_MIN_COVERED_FOLDS} required) across {tickers_covered} tickers "
                f"(>= {COMENTION_MIN_TICKERS_COVERED} required); news in data/raw is a "
                "recent snapshot with almost no historical depth inside the interim span (see per-ticker coverage above)"
            )
        elif args.force_comention:
            notes.append(
                f"WARNING: --force-comention set; fitting comention despite coverage "
                f"({total_covered} covered folds / {tickers_covered} tickers). Deltas on uncovered folds are seed noise on constant columns."
            )

    active_groups = [g for g in groups if g != GROUP_COMENTION or comention_testable]
    # A group with zero candidate columns in every ticker cannot be tested.
    for g in list(active_groups):
        if not any(prepared[t]["cand_cols"].get(g) for t in prepared):
            active_groups.remove(g)
            notes.append(f"Group {g}: no candidate columns generated in any ticker; marked not-testable.")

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
        if g == GROUP_COMENTION and not comention_testable:
            verdicts[g] = ("not-testable", comention_reason)
            paired_by_group[g] = pd.DataFrame()
            continue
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

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        ticker_info=ticker_info,
        news_diagnostics=news_diagnostics,
        summaries=summaries,
        verdicts=verdicts,
        paired_by_group=paired_by_group,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"candidate_features_ab elapsed={elapsed:.1f}s embargo={embargo} cost_per_side={args.cost_per_side}")
    for g in groups:
        verdict, reason = verdicts[g]
        summary = summaries.get(g, [])
        pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
        print(
            f"{g}: verdict={verdict} pooled_dAUC={_fmt(pooled.get('delta_auc_mean'), signed=True)} "
            f"dACC={_fmt(pooled.get('delta_accuracy_mean'), signed=True)} "
            f"dNet={_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
            f"dPosChanges={_fmt(pooled.get('delta_position_changes_mean'), signed=True)} folds={pooled.get('n_folds', 0)} ({reason})"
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
