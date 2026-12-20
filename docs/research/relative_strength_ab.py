"""Paired per-ticker walk-forward A/B for relative-strength features (EXPERIMENT ONLY).

``inversion/features/relative_strength.py`` (``add_relative_strength_features``)
exists but had NEVER been A/B-tested. It is a panel construct (cross-sectional
rank/spread/z-score and beta/correlation vs the equal-weight index of the
other tickers), so the experiment builds the wide panel from the 7 interim
files, computes the features once on the full long panel
(``timestamp``, ``ticker``, ``close``) and merges each ticker's own columns
back into its per-ticker frame by timestamp.

Treatment columns (windows 20/60, module defaults): ``xs_rank_{w}``,
``xs_spread_{w}``, ``xs_rel_{w}``, ``beta_ew_{w}``, ``corr_ew_{w}`` -> 10 cols.

Baseline: the frozen 36-column contract (``available_feature_cols``) on the
uniform 94-column interim files.

Methodology (identical folds for both arms, as in
``docs/research/candidate_features_ab.py``):

- ``run_walk_forward_for_frame`` from ``scripts/walk_forward_canonical.py``
  (read-only import): rolling train=500 / test=63, embargo=5 (= target
  horizon), cost 15 bps/side, ``RandomForestClassifier(n_estimators=100,
  class_weight="balanced", random_state=42)``.
- Step is auto-spread so ``--max-folds`` (default 16) folds cover each
  ticker's whole history rather than only its earliest folds.
- Common-valid rows: rows NaN in the baseline OR in any treatment column are
  dropped from BOTH arms, so every arm sees identical row positions and
  identical folds (paired per fold).
- Deltas per fold: treatment - baseline on the same fold. Metrics: AUC,
  accuracy, strategy return net, position changes (turnover proxy), cost.
- Past-only evidence: a prefix-invariance check re-runs the module on the
  panel truncated at 70% of its dates and compares every feature value on the
  kept prefix (must be bit-identical; the module is trailing-window only).

Verdict rule (I18-style, same gate as ``docs/research/panel_features_ab.py``):

- ``not-testable``: < 3 paired folds.
- ``adopt-candidate``: pooled-fold mean dAUC > 0 AND worst pooled-fold
  dAUC >= -0.02 AND >= 4 tickers with mean per-ticker dAUC >= 0.
- ``no-lift``: tested, gate not met.

The stricter prior-candidate re-read (mean dAUC >= +0.005, daccuracy >= 0,
ticker-mean dAUC >= +0.005, worst >= -0.02) is reported alongside, and the
per-ticker table keeps the raw numbers so any threshold can be re-read.

This script writes only its markdown report
(``docs/research/relative_strength_ab_report.md``). It changes no production
code.

Usage:
    uv run python docs/research/relative_strength_ab.py
    uv run python docs/research/relative_strength_ab.py --max-folds 8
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

from inversion.features.relative_strength import add_relative_strength_features  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402

DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "relative_strength_ab_report.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 16
DEFAULT_SEED = 42
WINDOWS = (20, 60)

# I18-style adopt gate (as in panel_features_ab.py) + stricter prior bar.
ADOPT_MIN_TICKERS_NOT_WORSE = 4
ADOPT_MAX_WORST_FOLD_DROP = 0.02
STRICT_MIN_DELTA_AUC = 0.005
STRICT_MIN_POSITIVE_TICKERS = 4

METRICS = ["auc", "accuracy", "strategy_return_net", "position_changes", "cost"]


# ---------------------------------------------------------------------------
# Data loading / panel feature construction
# ---------------------------------------------------------------------------


def load_interim(files: dict[str, Path]) -> dict[str, pd.DataFrame]:
    """Ticker -> timestamp-sorted interim frame (required columns checked)."""
    out: dict[str, pd.DataFrame] = {}
    for ticker, path in files.items():
        raw = pd.read_csv(path, parse_dates=["timestamp"])
        for col in ("timestamp", "close", "target"):
            if col not in raw.columns:
                raise SystemExit(f"{path}: missing required column {col!r}")
        out[ticker] = raw.sort_values("timestamp").reset_index(drop=True)
    return out


def long_panel(raw_by_ticker: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """(timestamp, ticker, close) long panel on the union trading calendar."""
    parts = [df[["timestamp", "close"]].assign(ticker=ticker) for ticker, df in raw_by_ticker.items()]
    panel = pd.concat(parts, ignore_index=True)
    return panel.sort_values(["timestamp", "ticker"]).reset_index(drop=True)


def build_relative_strength_panel(
    raw_by_ticker: dict[str, pd.DataFrame], windows: tuple[int, ...]
) -> tuple[pd.DataFrame, list[str]]:
    """Compute the module once on the full long panel; return (long, new cols)."""
    panel = long_panel(raw_by_ticker)
    enriched = add_relative_strength_features(panel, windows=windows)
    rel_cols = [c for c in enriched.columns if c not in panel.columns]
    return enriched, rel_cols


def prefix_invariance_check(
    raw_by_ticker: dict[str, pd.DataFrame], windows: tuple[int, ...], rel_cols: list[str], cutoff_frac: float = 0.7
) -> dict[str, Any]:
    """Recompute on a truncated panel: prefix feature values must be identical.

    A trailing-window module cannot change a past value when future rows are
    removed, so any non-zero difference here would be lookahead.
    """
    panel = long_panel(raw_by_ticker)
    dates = pd.DatetimeIndex(sorted(panel["timestamp"].unique()))
    cutoff = dates[int(len(dates) * cutoff_frac)]
    kept = panel["timestamp"] <= cutoff
    full = add_relative_strength_features(panel, windows=windows)[rel_cols][kept]
    trunc = add_relative_strength_features(panel[kept].reset_index(drop=True), windows=windows)[rel_cols]
    full = full.reset_index(drop=True)
    a, b = full.to_numpy(dtype=float), trunc.to_numpy(dtype=float)
    nan_mismatch = int((np.isnan(a) != np.isnan(b)).sum())
    both = ~np.isnan(a) & ~np.isnan(b)
    max_abs_diff = float(np.max(np.abs(a[both] - b[both]))) if both.any() else 0.0
    return {
        "cutoff": cutoff,
        "n_rows_compared": int(len(a)),
        "n_cols": len(rel_cols),
        "max_abs_diff": max_abs_diff,
        "nan_mismatch": nan_mismatch,
    }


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
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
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


def summarize(deltas: pd.DataFrame) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Pooled summary over all paired folds + one row per ticker."""
    ticker_rows: list[dict[str, Any]] = []
    for ticker, sub in sorted(deltas.groupby("ticker", sort=True), key=lambda kv: str(kv[0])):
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
    """I18-style adopt gate + stricter prior-bar re-read; returns checks too."""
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
        (
            f"worst pooled-fold dAUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}",
            bool(np.isfinite(worst) and worst >= -ADOPT_MAX_WORST_FOLD_DROP),
            f"{worst:+.4f}",
        ),
        (
            f"tickers with mean dAUC >= 0 >= {ADOPT_MIN_TICKERS_NOT_WORSE}",
            not_worse >= ADOPT_MIN_TICKERS_NOT_WORSE,
            f"{not_worse}/{n_tickers}",
        ),
    ]
    fails = [f"{name} ({detail})" for name, ok, detail in checks if not ok]

    strict_checks = [
        (f"mean dAUC >= +{STRICT_MIN_DELTA_AUC:.3f}", bool(np.isfinite(d_auc) and d_auc >= STRICT_MIN_DELTA_AUC), f"{d_auc:+.4f}"),
        ("mean daccuracy >= 0", bool(np.isfinite(d_acc) and d_acc >= 0), f"{d_acc:+.4f}"),
        (
            f"ticker-mean dAUC >= +{STRICT_MIN_DELTA_AUC:.3f}",
            bool(np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= STRICT_MIN_DELTA_AUC),
            f"{d_auc_ticker_mean:+.4f}",
        ),
        (
            f"tickers with dAUC > 0 >= {STRICT_MIN_POSITIVE_TICKERS}",
            positive >= STRICT_MIN_POSITIVE_TICKERS,
            f"{positive}/{n_tickers}",
        ),
        (
            f"worst-fold dAUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}",
            bool(np.isfinite(worst) and worst >= -ADOPT_MAX_WORST_FOLD_DROP),
            f"{worst:+.4f}",
        ),
    ]
    strict_fails = [f"{name} ({detail})" for name, ok, detail in strict_checks if not ok]
    strict_note = (
        "stricter prior-candidate bar: PASS"
        if not strict_fails
        else "stricter prior-candidate bar: FAIL (" + "; ".join(strict_fails) + ")"
    )
    if fails:
        return "no-lift", "; ".join(fails), strict_note, checks + strict_checks
    return (
        "adopt-candidate",
        "all I18-style criteria met (mean dAUC>0, worst-fold >= -0.02, >=4 tickers not worse)",
        strict_note,
        checks + strict_checks,
    )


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
    rel_cols: list[str],
    coverage: list[dict[str, Any]],
    prefix_check: dict[str, Any],
    pooled: dict[str, Any],
    ticker_rows: list[dict[str, Any]],
    verdict: tuple[str, str, str, list[dict[str, Any]]],
    deltas: pd.DataFrame,
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Relative-strength features A/B — paired per-ticker walk-forward (no production wiring)")
    lines.append("")
    lines.append(
        "> **Experiment only.** `add_relative_strength_features` exists in "
        "`inversion/features/relative_strength.py` but is NOT wired into training defaults. "
        "This report measures it against the frozen 36-col contract baseline on identical "
        "walk-forward folds per ticker. Nothing here changes production code."
    )
    lines.append("")
    lines.append("## Headline verdict")
    lines.append("")
    verdict_name, verdict_reason, strict_note, _checks = verdict
    lines.append(
        "| treatment | verdict | pooled ΔAUC (mean±std, folds) | pooled Δaccuracy | Δnet return/fold | "
        "worst-fold ΔAUC | tickers AUC not worse (≥0) | tickers ΔAUC>0 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    lines.append(
        f"| +relative_strength (10 cols: xs_rank/xs_spread/xs_rel/beta_ew/corr_ew × 20/60) | **{verdict_name}** "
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
        "Per-fold pairing means only the deltas are interpretable, not the absolute levels."
    )
    lines.append("")
    lines.append("## Methodology")
    lines.append("")
    lines.append(
        f"- Data: `data/interim/features_<TICKER>_ml_ready.csv`, {len(ticker_info)} tickers. Baseline columns = "
        f"`available_feature_cols(df)` from `inversion/models/constants.py` (36-col contract); treatment adds the "
        f"{len(rel_cols)} relative-strength columns: {', '.join(rel_cols)}."
    )
    lines.append(
        "- Panel: the feature module is a cross-sectional construct, so it is computed ONCE on the full long panel "
        "(`timestamp`, `ticker`, `close`, union trading calendar) with `add_relative_strength_features(panel, "
        f"windows={tuple(args.windows)})`; each ticker's own columns are then merged into its per-ticker frame by "
        "`timestamp`. Rows are dropped only afterwards (common-valid), never before the trailing windows."
    )
    lines.append(
        "- Runner: `run_walk_forward_for_frame` from `scripts/walk_forward_canonical.py` (read-only import), which "
        "uses `inversion/backtest/walk_forward_framework.walk_forward_validate`. Rolling train="
        f"{args.train_size}, test={args.test_size}, embargo={args.embargo} (= target horizon {TARGET_HORIZON}), "
        f"cost={args.cost_per_side * 10000:.0f} bps/side, RF(n_estimators={args.n_estimators}, "
        f"class_weight='balanced', seed={args.seed}); step auto-spread per ticker so {args.max_folds} folds cover "
        f"the whole history (per-ticker step in the inventory). Elapsed wall time: {elapsed_s:.1f}s."
    )
    lines.append(
        "- Common-valid rows: rows NaN in the baseline OR in any treatment column are dropped from **both** arms, "
        "so both arms see identical rows and identical folds. Deltas are paired per fold (treatment − baseline on "
        "the same fold)."
    )
    lines.append(
        "- Metrics per fold: AUC, accuracy, strategy return net (long if previous prediction=1, canonical "
        "definition), position changes (turnover proxy), cost."
    )
    lines.append(
        "- **Adopt gate (I18-style, pre-registered)**: pooled-fold mean ΔAUC > 0 AND worst pooled-fold ΔAUC >= "
        f"-{ADOPT_MAX_WORST_FOLD_DROP:.2f} AND >= {ADOPT_MIN_TICKERS_NOT_WORSE} tickers with mean per-ticker "
        "ΔAUC >= 0. Otherwise **no-lift**; **not-testable** = < 3 paired folds. The stricter prior-candidate bar "
        f"(mean ΔAUC >= +{STRICT_MIN_DELTA_AUC:.3f}, Δaccuracy >= 0, ticker-mean ΔAUC >= +{STRICT_MIN_DELTA_AUC:.3f}, "
        "worst >= -0.02) is reported for re-reading."
    )
    lines.append("")
    lines.append("## Data inventory per ticker")
    lines.append("")
    lines.append("| ticker | rows (common-valid) | raw rows | span | baseline cols | treatment cols | step | folds/arm |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for info in ticker_info:
        lines.append(
            f"| {info['ticker']} | {info['n_common']} | {info['n_raw']} | {_fmt_date(info['date_min'])} → {_fmt_date(info['date_max'])} "
            f"| {info['n_baseline']} | {info['n_rel']} | {info['step']} | {info['n_folds']} |"
        )
    lines.append("")
    lines.append("## Feature coverage (common-valid rows, pooled)")
    lines.append("")
    lines.append("| feature | non-NaN share | mean | std | tickers non-constant |")
    lines.append("|---|---|---|---|---|")
    for c in coverage:
        lines.append(
            f"| {c['feature']} | {c['non_nan_share']:.2%} | {_fmt(c['mean'])} | {_fmt(c['std'])} | {c['non_constant_tickers']}/{c['n_tickers']} |"
        )
    lines.append("")
    lines.append(
        f"- Past-only check (prefix invariance): the module was re-run on the panel truncated at "
        f"{_fmt_date(prefix_check['cutoff'])} ({int(prefix_check['n_rows_compared'])} rows × "
        f"{prefix_check['n_cols']} cols compared): max |Δ| = {prefix_check['max_abs_diff']:.3g}, "
        f"NaN-pattern mismatches = {prefix_check['nan_mismatch']}. A trailing-window module must be "
        "bit-identical on the kept prefix (any difference would be lookahead)."
    )
    lines.append("")
    lines.append("## I18-style gate (computed)")
    lines.append("")
    lines.append("| check | result | value |")
    lines.append("|---|---|---|")
    for name, ok, detail in _checks:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    lines.append("")
    lines.append("## Per-ticker paired deltas")
    lines.append("")
    lines.append(
        "| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | worst-fold ΔAUC | base acc | Δacc mean±std | "
        "Δnet/fold mean±std | Δpos.changes mean | Δcost mean |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in ticker_rows:
        lines.append(
            f"| {r['ticker']} | {r['n_folds']} | {_fmt(r.get('base_auc_mean'))} | {_fmt(r.get('treat_auc_mean'))} "
            f"| {_fmt(r.get('delta_auc_mean'), signed=True)}±{_fmt(r.get('delta_auc_std'))} "
            f"| {_fmt(r.get('delta_auc_min'), signed=True)} | {_fmt(r.get('base_accuracy_mean'))} "
            f"| {_fmt(r.get('delta_accuracy_mean'), signed=True)}±{_fmt(r.get('delta_accuracy_std'))} "
            f"| {_fmt(r.get('delta_strategy_return_net_mean'), signed=True)}±{_fmt(r.get('delta_strategy_return_net_std'))} "
            f"| {_fmt(r.get('delta_position_changes_mean'), signed=True)} | {_fmt(r.get('delta_cost_mean'), signed=True)} |"
        )
    lines.append(
        f"| **POOLED (folds)** | {pooled.get('n_folds', 0)} | {_fmt(pooled.get('base_auc_mean'))} | {_fmt(pooled.get('treat_auc_mean'))} "
        f"| {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} "
        f"| {_fmt(pooled.get('delta_auc_worst_fold'), signed=True)} | {_fmt(pooled.get('base_accuracy_mean'))} "
        f"| {_fmt(pooled.get('delta_accuracy_mean'), signed=True)}±{_fmt(pooled.get('delta_accuracy_std'))} "
        f"| {_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)}±{_fmt(pooled.get('delta_strategy_return_net_std'))} "
        f"| {_fmt(pooled.get('delta_position_changes_mean'), signed=True)} | {_fmt(pooled.get('delta_cost_mean'), signed=True)} |"
    )
    lines.append(
        f"| ticker-mean-of-means ΔAUC | | | | {_fmt(pooled.get('delta_auc_ticker_mean_of_means'), signed=True)} | | | | | | |"
    )
    lines.append("")
    lines.append("## Fold-level paired deltas (appendix)")
    lines.append("")
    if deltas.empty:
        lines.append("_No paired folds._")
    else:
        lines.append("| ticker | fold | test_start | test_end | base AUC | treat AUC | ΔAUC | Δacc | Δnet | Δpos.changes |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for _, r in deltas.sort_values(["ticker", "period"]).iterrows():
            lines.append(
                f"| {r['ticker']} | {int(r['period'])} | {_fmt_date(r['test_start'])} | {_fmt_date(r['test_end'])} "
                f"| {_fmt(r.get('base_auc'))} | {_fmt(r.get('treat_auc'))} | {_fmt(r.get('delta_auc'), signed=True)} "
                f"| {_fmt(r.get('delta_accuracy'), signed=True)} | {_fmt(r.get('delta_strategy_return_net'), signed=True)} "
                f"| {_fmt(r.get('delta_position_changes'), signed=True)} |"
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
    lines.append("uv run python docs/research/relative_strength_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="relative_strength_ab",
        description="Paired per-ticker walk-forward A/B for relative-strength features vs the 36-col contract. Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to evaluate (default: every interim ticker).")
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Markdown report to write.")
    parser.add_argument("--embargo", type=int, default=DEFAULT_EMBARGO)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--train-size", type=int, default=DEFAULT_TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=DEFAULT_TEST_SIZE)
    parser.add_argument("--step-size", type=int, default=0, help="Fixed step between folds (default 0 = auto-spread).")
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help="Folds per ticker/arm (default 16).")
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--windows", nargs="*", type=int, default=list(WINDOWS), help="Relative-strength windows (default 20 60).")
    args = parser.parse_args(argv)

    started = time.time()
    from walk_forward_canonical import enforce_embargo, run_walk_forward_for_frame

    embargo = enforce_embargo(args.embargo, TARGET_HORIZON)
    windows = tuple(int(w) for w in args.windows)
    max_folds: int | None = int(args.max_folds) if args.max_folds and int(args.max_folds) > 0 else None
    notes: list[str] = []

    files = {
        p.stem.removeprefix("features_").removesuffix("_ml_ready").upper(): p
        for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))
    }
    if args.tickers:
        wanted = [t.upper() for t in args.tickers]
        missing = [t for t in wanted if t not in files]
        if missing:
            notes.append(f"Tickers without interim data (skipped): {', '.join(missing)}.")
        files = {t: files[t] for t in wanted if t in files}
    if not files:
        raise SystemExit(f"no interim files in {args.interim_dir}")

    raw_by_ticker = load_interim(files)
    enriched, rel_cols = build_relative_strength_panel(raw_by_ticker, windows)
    if not rel_cols:
        raise SystemExit("add_relative_strength_features emitted no new columns: nothing to A/B")
    notes.append(
        f"Relative-strength panel computed on {len(enriched)} ticker-days "
        f"({enriched['timestamp'].nunique()} union dates × {enriched['ticker'].nunique()} tickers); "
        f"{len(rel_cols)} treatment columns for windows {windows}."
    )
    prefix_check = prefix_invariance_check(raw_by_ticker, windows, rel_cols)
    notes.append(
        f"Prefix invariance at {_fmt_date(prefix_check['cutoff'])}: max |Δ|={prefix_check['max_abs_diff']:.3g}, "
        f"NaN mismatches={prefix_check['nan_mismatch']} (past-only check)."
    )

    # ---- Pass 1: per-ticker common-valid frame + fold geometry ----
    prepared: dict[str, dict[str, Any]] = {}
    ticker_info: list[dict[str, Any]] = []
    common_frames: dict[str, pd.DataFrame] = {}
    for ticker in sorted(raw_by_ticker):
        raw = raw_by_ticker[ticker]
        baseline_cols = available_feature_cols(raw)
        feats = enriched.loc[enriched["ticker"] == ticker, ["timestamp", *rel_cols]]
        merged = raw.merge(feats, on="timestamp", how="left")
        common = merged.dropna(subset=[*baseline_cols, *rel_cols, "close", "target", "timestamp"]).copy()
        common = common.sort_values("timestamp").reset_index(drop=True)
        common_frames[ticker] = common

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
        prepared[ticker] = {"baseline_cols": baseline_cols, "step": int(step), "starts": starts}
        ticker_info.append(
            {
                "ticker": ticker,
                "n_raw": int(len(raw)),
                "n_common": int(len(common)),
                "date_min": raw["timestamp"].min(),
                "date_max": raw["timestamp"].max(),
                "n_baseline": len(baseline_cols),
                "n_rel": len(rel_cols),
                "step": int(step),
                "n_folds": int(len(starts)),
            }
        )
        notes.append(
            f"{ticker}: raw={len(raw)} common-valid={len(common)} baseline={len(baseline_cols)} "
            f"rel={len(rel_cols)} step={step} folds={len(starts)}."
        )

    # Coverage diagnostics on the pooled common rows.
    all_common = pd.concat(common_frames.values(), ignore_index=True)
    coverage: list[dict[str, Any]] = []
    for col in rel_cols:
        vals = pd.to_numeric(all_common[col], errors="coerce")
        per_ticker = [
            int(pd.to_numeric(common_frames[t][col], errors="coerce").nunique() > 1) for t in sorted(common_frames)
        ]
        coverage.append(
            {
                "feature": col,
                "non_nan_share": float(vals.notna().mean()),
                "mean": float(vals.mean()),
                "std": float(vals.std()),
                "non_constant_tickers": int(sum(per_ticker)),
                "n_tickers": len(per_ticker),
            }
        )

    # ---- Pass 2: baseline then treatment, identical folds per ticker ----
    baseline_folds: dict[str, pd.DataFrame] = {}
    treatment_folds: dict[str, pd.DataFrame] = {}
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
        baseline_folds[ticker] = run_walk_forward_for_frame(frame, prep["baseline_cols"], **kwargs)
        treatment_folds[ticker] = run_walk_forward_for_frame(
            frame, [*prep["baseline_cols"], *rel_cols], **kwargs
        )
        if baseline_folds[ticker].empty or treatment_folds[ticker].empty:
            notes.append(f"{ticker}: an arm produced 0 folds (skipped in pairing).")
            continue
        b, t = baseline_folds[ticker], treatment_folds[ticker]
        if len(b) != len(t) or not (pd.to_datetime(b["test_start"]).values == pd.to_datetime(t["test_start"]).values).all():
            notes.append(f"WARNING: fold spans differ between arms for {ticker} (paired merge may drop folds).")
        print(f"{ticker}: {len(b)} folds done", flush=True)

    # ---- Pairing, summaries, verdict ----
    parts = [
        paired_deltas(baseline_folds[t], treatment_folds[t])
        for t in sorted(treatment_folds)
        if not baseline_folds[t].empty and not treatment_folds[t].empty
    ]
    deltas = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if deltas.empty:
        raise SystemExit("no paired folds: nothing to report")
    pooled, ticker_rows = summarize(deltas)
    verdict = verdict_for_summary(pooled)

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        ticker_info=ticker_info,
        rel_cols=rel_cols,
        coverage=coverage,
        prefix_check=prefix_check,
        pooled=pooled,
        ticker_rows=ticker_rows,
        verdict=verdict,
        deltas=deltas,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    verdict_name, verdict_reason, strict_note, _ = verdict
    print(f"relative_strength_ab elapsed={elapsed:.1f}s paired_folds={len(deltas)}")
    print(
        f"relative_strength: verdict={verdict_name} pooled_dAUC={_fmt(pooled['delta_auc_mean'], signed=True)}"
        f"±{_fmt(pooled['delta_auc_std'])} dACC={_fmt(pooled['delta_accuracy_mean'], signed=True)} "
        f"dNet={_fmt(pooled['delta_strategy_return_net_mean'], signed=True)} "
        f"worstFold_dAUC={_fmt(pooled['delta_auc_worst_fold'], signed=True)} "
        f"notWorse={pooled['tickers_not_worse']}/{pooled['n_tickers']} "
        f"positive={pooled['tickers_positive']}/{pooled['n_tickers']} ({verdict_reason}; {strict_note})"
    )
    for r in ticker_rows:
        print(
            f"  {r['ticker']}: folds={r['n_folds']} baseAUC={_fmt(r.get('base_auc_mean'))} "
            f"treatAUC={_fmt(r.get('treat_auc_mean'))} dAUC={_fmt(r.get('delta_auc_mean'), signed=True)}"
            f"±{_fmt(r.get('delta_auc_std'))} dACC={_fmt(r.get('delta_accuracy_mean'), signed=True)} "
            f"dNet={_fmt(r.get('delta_strategy_return_net_mean'), signed=True)}"
        )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
