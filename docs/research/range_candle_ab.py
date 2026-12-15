"""Walk-forward A/B for range-volatility and candle feature groups (EXPERIMENT ONLY).

Measures whether two feature modules that were added to ``inversion/features/``
but deliberately NOT wired into training defaults actually help, using identical
walk-forward folds per ticker (post-hoc addition, mirroring
``docs/research/candidate_features_ab.py``):

- (a) ``range_vol``: ``add_range_volatility_features`` (Parkinson /
  Garman-Klass / Rogers-Satchell / Yang-Zhang / semivariance ratio,
  windows 5/20/60; 15 columns).
- (b) ``candle``: ``add_candle_features`` (body/shadow ratios, close
  location value, gap features, range expansion 5d/20d, direction streak;
  9 columns).
- (c) ``both``: baseline + range_vol + candle combined.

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
  the comparison would not be paired. Most dropped rows are the
  ``ma_200`` / 60d-window warmup at the start of each series; a few are
  scattered (e.g. ``semivar_down_up_ratio_5d`` is NaN when the trailing
  5d window has no up move). Dropped rows are removed from every arm, so
  folds stay paired and identical.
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

Verdict rule per group (stated here so the raw deltas can be re-read
against any other threshold) — prior candidate-A/B materiality plus the
I18-style gates (positive mean, worst-fold bound, >=4/7 tickers positive):

- ``not-testable``: no candidate columns generated, or < 3 paired folds.
- ``adopt-candidate``: ALL of
  - pooled-fold mean ΔAUC >= +0.005 (materially > 0),
  - pooled mean Δaccuracy >= 0,
  - ticker-mean-of-means ΔAUC >= +0.005,
  - ΔAUC mean > 0 in >= 4 tickers,
  - worst pooled-fold ΔAUC >= -0.02 (pre-registered worst-fold tolerance).
- ``no-lift``: tested, but the adopt-candidate rule is not met.

This script writes only its markdown report (default
``docs/research/range_candle_ab_report.md``). It changes no production
code and wires nothing into training defaults.

Usage:
    uv run python docs/research/range_candle_ab.py
    uv run python docs/research/range_candle_ab.py --tickers AAPL MSFT --max-folds 8
    uv run python docs/research/range_candle_ab.py --groups range_vol candle --max-folds 0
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

from inversion.features.candle_features import add_candle_features  # noqa: E402
from inversion.features.range_volatility import add_range_volatility_features  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402

DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "range_candle_ab_report.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 16

GROUP_RANGE_VOL = "range_vol"
GROUP_CANDLE = "candle"
GROUP_BOTH = "both"
ALL_GROUPS = (GROUP_RANGE_VOL, GROUP_CANDLE, GROUP_BOTH)

GROUP_LABELS = {
    GROUP_RANGE_VOL: "(a) range-volatility (Parkinson/GK/RS/YZ/semivar)",
    GROUP_CANDLE: "(b) candle features (body/shadow/CLV/gap/streak)",
    GROUP_BOTH: "(c) both groups combined",
}

# Adopt gate: prior candidate-A/B materiality + I18-style worst-fold / breadth.
ADOPT_MIN_DELTA_AUC = 0.005
ADOPT_MIN_POSITIVE_TICKERS = 4
ADOPT_MAX_WORST_FOLD_DROP = 0.02

METRICS = ["auc", "accuracy", "strategy_return_net", "strategy_return_gross", "position_changes", "cost"]


# ---------------------------------------------------------------------------
# Feature construction (post-hoc, past-only, on the full sorted series)
# ---------------------------------------------------------------------------


def build_combined_frame(
    df: pd.DataFrame,
    groups: tuple[str, ...],
) -> tuple[pd.DataFrame, dict[str, list[str]], dict[str, str]]:
    """Add candidate groups to a sorted interim frame.

    Returns (combined_frame, {group: candidate_cols}, {group: note}).
    Candidate columns are exactly the columns each ``add_*`` call adds.
    The ``both`` group is the union of the two single-group column sets.
    """
    out = df.copy()
    cand: dict[str, list[str]] = {}
    notes: dict[str, str] = {}

    need_range_vol = GROUP_RANGE_VOL in groups or GROUP_BOTH in groups
    need_candle = GROUP_CANDLE in groups or GROUP_BOTH in groups

    rv_cols: list[str] = []
    if need_range_vol:
        before = set(out.columns)
        augmented = add_range_volatility_features(out)
        rv_cols = [c for c in augmented.columns if c not in before]
        out = augmented
        note = f"{len(rv_cols)} columns: {', '.join(rv_cols)}" if rv_cols else (
            "add_range_volatility_features emitted no new columns (missing OHLC inputs?)"
        )
        cand[GROUP_RANGE_VOL] = rv_cols
        notes[GROUP_RANGE_VOL] = note

    cd_cols: list[str] = []
    if need_candle:
        before = set(out.columns)
        augmented = add_candle_features(out)
        cd_cols = [c for c in augmented.columns if c not in before]
        out = augmented
        note = f"{len(cd_cols)} columns: {', '.join(cd_cols)}" if cd_cols else (
            "add_candle_features emitted no new columns (missing OHLC inputs?)"
        )
        cand[GROUP_CANDLE] = cd_cols
        notes[GROUP_CANDLE] = note

    if GROUP_BOTH in groups:
        both_cols = [*rv_cols, *cd_cols]
        cand[GROUP_BOTH] = both_cols
        notes[GROUP_BOTH] = f"{len(both_cols)} columns (range_vol + candle union)"

    return out, cand, notes


def arm_candidate_cols(group: str, cand_cols: dict[str, list[str]]) -> list[str]:
    """Candidate columns for one treatment arm, from the per-group sets."""
    if group == GROUP_BOTH:
        # Union of the two modules (de-duplicated, order-stable).
        return list(dict.fromkeys([*cand_cols.get(GROUP_RANGE_VOL, []), *cand_cols.get(GROUP_CANDLE, [])]))
    return list(cand_cols.get(group, []))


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
                row[f"delta_{m}_min"] = s["min"]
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
            pooled[f"delta_{m}_min"] = s["min"]
            pooled[f"delta_{m}_worst"] = s["min"]
            pooled[f"delta_{m}_ticker_mean_of_means"] = float(
                np.nanmean([r[f"delta_{m}_mean"] for r in ticker_rows if f"delta_{m}_mean" in r])
            ) if ticker_rows else float("nan")
            pooled[f"delta_{m}_worst_ticker_mean"] = float(
                np.nanmin([r[f"delta_{m}_mean"] for r in ticker_rows if f"delta_{m}_mean" in r])
            ) if ticker_rows else float("nan")
            b = _stats(deltas[f"base_{m}"]) if f"base_{m}" in deltas else {"mean": float("nan")}
            t = _stats(deltas[f"treat_{m}"]) if f"treat_{m}" in deltas else {"mean": float("nan")}
            pooled[f"base_{m}_mean"] = b["mean"]
            pooled[f"treat_{m}_mean"] = t["mean"]
    rows.append(pooled)
    return rows


def verdict_for_group(group: str, summary: list[dict[str, Any]], *, n_paired: int, testable: bool, reason: str = "") -> tuple[str, str]:
    if not testable:
        return "not-testable", reason or "no candidate columns generated"
    if n_paired < 3:
        return "not-testable", f"only {n_paired} paired folds (< 3)"
    pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
    ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
    d_auc = pooled.get("delta_auc_mean", float("nan"))
    d_acc = pooled.get("delta_accuracy_mean", float("nan"))
    d_auc_ticker_mean = pooled.get("delta_auc_ticker_mean_of_means", float("nan"))
    worst_fold = pooled.get("delta_auc_worst", float("nan"))
    positive_tickers = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
    reasons = []
    if not (np.isfinite(d_auc) and d_auc >= ADOPT_MIN_DELTA_AUC):
        reasons.append(f"pooled mean delta AUC {d_auc:.4f} < +{ADOPT_MIN_DELTA_AUC:.3f} (material >0 bar)")
    if not (np.isfinite(d_acc) and d_acc >= 0):
        reasons.append(f"pooled mean delta accuracy {d_acc:.4f} < 0")
    if not (np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= ADOPT_MIN_DELTA_AUC):
        reasons.append(f"ticker-mean delta AUC {d_auc_ticker_mean:.4f} < +{ADOPT_MIN_DELTA_AUC:.3f}")
    if positive_tickers < ADOPT_MIN_POSITIVE_TICKERS:
        reasons.append(
            f"positive delta AUC in only {positive_tickers}/{len(ticker_rows)} tickers (< {ADOPT_MIN_POSITIVE_TICKERS})"
        )
    if not (np.isfinite(worst_fold) and worst_fold >= -ADOPT_MAX_WORST_FOLD_DROP):
        reasons.append(f"worst pooled-fold delta AUC {worst_fold:.4f} < -{ADOPT_MAX_WORST_FOLD_DROP:.2f} (worst-fold bound)")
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
    summaries: dict[str, list[dict[str, Any]]],
    verdicts: dict[str, tuple[str, str]],
    paired_by_group: dict[str, pd.DataFrame],
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Range-volatility / candle features A/B — walk-forward experiment (no production wiring)")
    lines.append("")
    lines.append(
        "> **Experiment only.** These candidate groups exist in `inversion/features/` but are NOT wired "
        "into training defaults. This report measures them against the current baseline on identical "
        "walk-forward folds. Nothing here changes production code."
    )
    lines.append("")
    lines.append("## Headline verdicts")
    lines.append("")
    lines.append(
        "| group | verdict | pooled ΔAUC (mean±std, folds) | pooled Δaccuracy | Δnet return/fold | "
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
        n_t = len(ticker_rows)
        label = GROUP_LABELS[group]
        lines.append(
            f"| {label} | **{verdict}** | {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} "
            f"| {_fmt(pooled.get('delta_accuracy_mean'), signed=True)} | {_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_position_changes_mean'), signed=True)} | {_fmt(pooled.get('delta_auc_worst'), signed=True)} | {pos}/{n_t} |"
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
        "(the canonical contract), identical to `scripts/walk_forward_canonical.py`. "
        "Arms: baseline vs `+range_vol` vs `+candle` vs `+both`."
    )
    lines.append(
        "- Candidate columns are added post-hoc on the full timestamp-sorted series with the existing "
        "`add_*` functions (trailing/past-only), then **common valid rows** are used: rows NaN in baseline "
        "or in any tested candidate group are dropped from BOTH arms, so every arm sees identical row "
        "positions and identical folds (paired per fold). Most dropped rows are the `ma_200` / 60d warmup; "
        "a few are scattered `semivar_down_up_ratio_5d` NaNs (no up move in the trailing 5d window)."
    )
    lines.append(
        "- Metrics per fold: accuracy, AUC, strategy return net/gross (long if previous prediction=1, "
        "canonical definition), cost, position changes (turnover proxy). Δ = treatment − baseline, paired."
    )
    lines.append(
        f"- **adopt-candidate** rule (prior candidate-A/B materiality + I18-style gates): pooled-fold mean "
        f"ΔAUC ≥ +{ADOPT_MIN_DELTA_AUC:.3f} (materially > 0) AND pooled mean Δaccuracy ≥ 0 AND "
        f"ticker-mean-of-means ΔAUC ≥ +{ADOPT_MIN_DELTA_AUC:.3f} AND ΔAUC mean > 0 in ≥ {ADOPT_MIN_POSITIVE_TICKERS} tickers "
        f"AND worst pooled-fold ΔAUC ≥ -{ADOPT_MAX_WORST_FOLD_DROP:.2f}. Otherwise a tested group is **no-lift**. "
        "**not-testable** = no columns / < 3 paired folds. Thresholds are stated so raw deltas can be re-read "
        "against any other gate (e.g. mean > 0 alone, without the materiality or worst-fold bars)."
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
            if r.get("scope") == "ticker":
                label = r["ticker"]
            else:
                label = "**POOLED (folds)**"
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
    if notes:
        lines.append("## Execution notes")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/range_candle_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="range_candle_ab",
        description="Walk-forward A/B for range-volatility / candle feature groups vs canonical baseline. Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to evaluate (default: every interim ticker).")
    parser.add_argument("--groups", nargs="*", default=list(ALL_GROUPS), choices=list(ALL_GROUPS), help="Candidate groups to test (default: all).")
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Markdown report to write.")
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
            summaries={},
            verdicts={g: ("not-testable", "no interim data") for g in groups},
            paired_by_group={},
            notes=notes,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data; report written to {args.output}")
        return 0

    # ---- Pass 1: build frames, common-valid rows, fold geometry ----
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
        combined, cand_cols, cand_notes = build_combined_frame(raw, groups)

        # build_combined_frame always populates the single-module sets, so
        # the 'both' arm can be built even when only 'both' was requested.
        all_cand = [c for g in groups for c in arm_candidate_cols(g, cand_cols)]
        # De-duplicate while preserving order (both-arm union overlaps singles).
        all_cand = list(dict.fromkeys(all_cand))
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

        info = {
            "ticker": ticker,
            "n_raw": int(len(raw)),
            "n_common": int(len(common)),
            "date_min": raw["timestamp"].min(),
            "date_max": raw["timestamp"].max(),
            "n_baseline": len(baseline_cols),
            "candidate_cols": {g: arm_candidate_cols(g, cand_cols) for g in groups},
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
            f"candidates=" + ", ".join(f"{g}={len(info['candidate_cols'].get(g, []))}" for g in groups) + f" step={step} folds={len(starts)}."
        )

    active_groups = list(groups)
    # A group with zero candidate columns in every ticker cannot be tested.
    for g in list(active_groups):
        if not any(prepared[t]["cand_cols"].get(g) or arm_candidate_cols(g, prepared[t]["cand_cols"]) for t in prepared):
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
            cols = [*prep["baseline_cols"], *arm_candidate_cols(g, prep["cand_cols"])]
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
        summaries=summaries,
        verdicts=verdicts,
        paired_by_group=paired_by_group,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"range_candle_ab elapsed={elapsed:.1f}s embargo={embargo} cost_per_side={args.cost_per_side}")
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
