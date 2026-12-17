"""Paired-fold stationary-feature ablation A/B (EXPERIMENT ONLY, audit item W3).

Measures, on identical walk-forward folds per ticker, whether removing
non-stationary / empirically harmful feature groups from the current model
contract helps out-of-sample. This is the W3 experiment pre-registered in
``docs/research/improvements_audit_dec2026.md`` (section W3), motivated by
``docs/research/feature_value_audit.md``: price-LEVEL features
(``close/high/low/open/vwap`` |r|>=0.9997, also ``ma_50``/``bb_*``/
``rolling_max``/``obv`` at |r|~0.99) are non-stationary levels that can
memorize regimes, and a defined set of columns has negative permutation
importance (AUC) on held-out data.

Arms (all subsets of the current contract — nothing is added):

1. ``baseline``: exactly ``inversion.models.constants.available_feature_cols(df)``
   (36 columns on the frozen interim files: 94-col CSVs, identical schema
   for all 7 tickers after the W5 regeneration).
2. ``drop_levels``: baseline minus the non-stationary level columns named
   for this experiment (``ma_50, ma_200, bb_upper, bb_lower, rolling_max,
   obv, vwap``), intersected with the contract. Presence is verified per
   ticker in the report — e.g. ``vwap`` exists in the interim CSVs but is
   NOT in the contract, so on the contract it is a no-op and the arm
   removes 6 of the 36 columns.
3. ``stationary_only``: baseline intersected with an explicit whitelist of
   ratio / difference / bounded-transform columns (return pct-changes,
   rolling return-state, RSI family, price ratios, lagged returns,
   bb_position/bb_width, atr_ratio, volume_ratio, vol ratios, drawdown).
   Everything else — levels, ``atr_14`` (price units), ``log_volume``
   (raw level), calendar codes (``day_of_week/month/week_of_year/
   quarter``) and ``obv_change`` (pct-change of a zero-crossing cumulative
   sum, not a well-defined stationary ratio) — is excluded. The explicit
   kept/removed lists are printed in the report.
4. ``drop_negative_perm``: baseline minus the negative-permutation-
   importance columns named for this experiment (``volatility_21,
   volatility, lag_1, volume, lag_20, momentum_63, quarter, log_volume``),
   intersected with the contract (``volume`` is in the CSVs but not in the
   contract, so 7 of the 36 columns are removed).

Methodology (identical for every arm):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` (read-only).
- Common valid rows per ticker: rows NaN in the full baseline contract
  (``close``/``target``/``timestamp`` included) are dropped ONCE, before
  any arm is fitted. Every arm is a subset of the contract, so every arm
  sees identical row positions, identical folds, and deltas are paired
  per fold (treatment - baseline on the same fold, merged on
  ticker/period/test span). The dropped rows are almost all the
  ``ma_200`` warmup at the start of each series.
- Walk-forward via ``run_walk_forward_for_frame`` from
  ``scripts/walk_forward_canonical.py`` (read-only import): rolling
  train=500 / test=63, embargo=5 (= target horizon), costs 15 bps/side,
  ``RandomForestClassifier(n_estimators=100, class_weight="balanced",
  random_state=42)`` retrained per fold.
- Fold subsampling: by default ``--max-folds`` folds per ticker are spread
  evenly across the whole history by choosing the step per ticker
  (``step = (n - train - embargo - test) // (max_folds - 1)``), instead of
  taking only the earliest folds. Pass ``--step-size`` to override (then
  ``--max-folds`` truncates to the first folds, canonical behaviour).
- Metrics per fold: accuracy, AUC, strategy return net/gross (canonical
  definition), cost, and position changes (turnover proxy).

Verdict rule per treatment arm (I18-style adoption gate, as pre-registered
in ``docs/research/range_candle_ab.py``; stated here so the raw deltas can
be re-read against any other threshold):

- ``not-testable``: < 3 paired folds, or the arm removes nothing.
- ``adopt-candidate``: ALL of pooled-fold mean delta AUC >= +0.005 AND
  pooled mean delta accuracy >= 0 AND ticker-mean-of-means delta AUC
  >= +0.005 AND delta AUC mean > 0 in at least 4 tickers AND worst
  pooled-fold delta AUC >= -0.02.
- ``no-lift``: tested, but the adopt-candidate rule is not met. The
  report prints every sub-check so a near-miss is visible as such.

Context note: the regenerated interim files (W5) carry real
20d/2-sigma Bollinger bands — the audited ``bb_upper == bb_lower ==
ma_50`` degeneracy is gone (equal-fraction 0), but the bands are still
price levels mechanically correlated with ``ma_50``. The report prints
the measured ``corr(bb_upper, ma_50)`` / equal-fraction per ticker.

This script writes only its markdown report (default
``docs/research/stationary_ablation_ab_report.md``). It changes no
production code and wires nothing into training defaults.

Usage:
    uv run python docs/research/stationary_ablation_ab.py
    uv run python docs/research/stationary_ablation_ab.py --tickers AAPL MSFT --max-folds 8
    uv run python docs/research/stationary_ablation_ab.py --arms drop_levels --max-folds 0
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

DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "stationary_ablation_ab_report.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 16

ARM_BASELINE = "baseline"
ARM_DROP_LEVELS = "drop_levels"
ARM_STATIONARY_ONLY = "stationary_only"
ARM_DROP_NEGATIVE_PERM = "drop_negative_perm"
ALL_ARMS = (ARM_BASELINE, ARM_DROP_LEVELS, ARM_STATIONARY_ONLY, ARM_DROP_NEGATIVE_PERM)
TREATMENT_ARMS = (ARM_DROP_LEVELS, ARM_STATIONARY_ONLY, ARM_DROP_NEGATIVE_PERM)

ARM_LABELS = {
    ARM_DROP_LEVELS: "drop-levels (remove non-stationary price levels)",
    ARM_STATIONARY_ONLY: "stationary-only (ratio/difference/bounded whitelist)",
    ARM_DROP_NEGATIVE_PERM: "drop-negative-perm (remove negative permutation-importance cols)",
}

# --- Arm definitions (explicit; intersected with the live contract) --------

# Non-stationary price/volume LEVELS named for the drop-levels arm (task/W3).
# Presence in the contract is verified at runtime; absent names are reported.
LEVEL_SPEC = ["ma_50", "ma_200", "bb_upper", "bb_lower", "rolling_max", "obv", "vwap"]
# Other CSV level columns named in the audit but never in the contract
# (reported so "drop levels" is not misread as pruning the model input set).
LEVEL_CSV_NOT_CONTRACT = ["close", "high", "low", "open", "vwap"]

# Negative-permutation-importance columns named for the drop-negative-perm
# arm (feature_value_audit.md: volatility_21 -0.00201, volatility -0.00159,
# lag_1, volume, lag_20, vwap, momentum_63, quarter, high, log_volume).
NEG_PERM_SPEC = [
    "volatility_21",
    "volatility",
    "lag_1",
    "volume",
    "lag_20",
    "momentum_63",
    "quarter",
    "log_volume",
]

# Stationary whitelist: ratio / pct-change / difference / bounded transforms
# as constructed in inversion/features/build_features.py:add_derived_features
# (each entry's construction is cited in the report by group).
STATIONARY_WHITELIST = [
    # pct-changes and rolling state of returns
    "return",  # close.pct_change()
    "volatility",  # rolling(20) std of return
    "volatility_21",  # rolling(21) std of return
    "vol_5",  # rolling(5) std of return
    "vol_63",  # rolling(63) std of return
    "vol_ratio",  # vol_5 / vol_63
    # bounded oscillator family (0-100 scale)
    "rsi",
    "rsi_change",  # rsi.diff(5)
    "rsi_ma",  # rolling(10) mean of rsi
    # price momentum as pct-changes
    "momentum_10",  # close.pct_change(10)
    "momentum_21",  # close.pct_change(21)
    "momentum_63",  # close.pct_change(63)
    # intraday ratios
    "hl_range",  # (high-low)/close
    "oc_range",  # (close-open)/open
    "vwap_ratio",  # close/vwap (vwap here = typical price proxy)
    # lagged returns
    "lag_1",  # return.shift(1)
    "lag_5",  # return.shift(5)
    "lag_20",  # return.shift(20)
    # normalized bands / ranges (dimensionless ratios of levels)
    "bb_position",  # (close-bb_lower)/(bb_upper-bb_lower)
    "bb_width",  # (bb_upper-bb_lower)/bb_mid
    "atr_ratio",  # atr_14/close
    "drawdown",  # (close-rolling_max)/rolling_max
    # volume ratio (dimensionless)
    "volume_ratio",  # volume/rolling(20) mean volume
]

# Baseline-contract columns excluded from stationary_only, grouped by reason.
STATIONARY_EXCLUDED_REASONS = {
    "levels (price/volume)": ["ma_50", "ma_200", "bb_upper", "bb_lower", "rolling_max", "obv"],
    "price-units / raw level": ["atr_14", "log_volume"],
    "calendar codes (not ratio/diff transforms)": ["day_of_week", "month", "week_of_year", "quarter"],
    "pct-change of zero-crossing cumsum (ill-defined ratio)": ["obv_change"],
}

# I18-style adopt gate (see module docstring).
ADOPT_MIN_DELTA_AUC = 0.005
ADOPT_MIN_POSITIVE_TICKERS = 4
ADOPT_MAX_WORST_FOLD_DROP = 0.02

METRICS = ["auc", "accuracy", "strategy_return_net", "strategy_return_gross", "position_changes", "cost"]


# ---------------------------------------------------------------------------
# Arm construction
# ---------------------------------------------------------------------------


def arm_columns(arm: str, baseline_cols: list[str]) -> list[str]:
    """Contract subset for one arm (order = contract order)."""
    if arm == ARM_BASELINE:
        return list(baseline_cols)
    if arm == ARM_DROP_LEVELS:
        drop = set(LEVEL_SPEC)
        return [c for c in baseline_cols if c not in drop]
    if arm == ARM_STATIONARY_ONLY:
        keep = set(STATIONARY_WHITELIST)
        return [c for c in baseline_cols if c in keep]
    if arm == ARM_DROP_NEGATIVE_PERM:
        drop = set(NEG_PERM_SPEC)
        return [c for c in baseline_cols if c not in drop]
    raise ValueError(f"unknown arm {arm!r}")


def arm_diagnostics(baseline_cols: list[str], csv_cols: list[str]) -> dict[str, dict[str, Any]]:
    """Per-arm kept/removed/absent lists relative to the contract (for report)."""
    base_set = set(baseline_cols)
    csv_set = set(csv_cols)
    out: dict[str, dict[str, Any]] = {}
    for arm in ALL_ARMS:
        kept = arm_columns(arm, baseline_cols)
        out[arm] = {
            "kept": kept,
            "removed": [c for c in baseline_cols if c not in set(kept)],
            "n_kept": len(kept),
            "n_removed": len(baseline_cols) - len(kept),
        }
    out[ARM_DROP_LEVELS]["spec_present"] = [c for c in LEVEL_SPEC if c in base_set]
    out[ARM_DROP_LEVELS]["spec_absent_from_contract"] = [c for c in LEVEL_SPEC if c not in base_set]
    out[ARM_DROP_LEVELS]["spec_absent_in_csv"] = [c for c in LEVEL_SPEC if c not in csv_set]
    out[ARM_DROP_LEVELS]["audit_levels_csv_not_contract"] = [
        c for c in LEVEL_CSV_NOT_CONTRACT if c in csv_set and c not in base_set
    ]
    out[ARM_DROP_NEGATIVE_PERM]["spec_present"] = [c for c in NEG_PERM_SPEC if c in base_set]
    out[ARM_DROP_NEGATIVE_PERM]["spec_absent_from_contract"] = [c for c in NEG_PERM_SPEC if c not in base_set]
    out[ARM_DROP_NEGATIVE_PERM]["spec_absent_in_csv"] = [c for c in NEG_PERM_SPEC if c not in csv_set]
    out[ARM_STATIONARY_ONLY]["whitelist_absent_from_contract"] = [
        c for c in STATIONARY_WHITELIST if c not in base_set
    ]
    return out


def bb_diagnostic(df: pd.DataFrame) -> dict[str, Any]:
    """Is bb_upper still degenerate vs ma_50 on the regenerated interim files?"""
    diag: dict[str, Any] = {"corr_bb_upper_ma50": float("nan"), "equal_frac_bb_upper_ma50": float("nan")}
    if {"bb_upper", "ma_50"} <= set(df.columns):
        pair = df[["bb_upper", "ma_50"]].dropna()
        if len(pair) > 2:
            diag["corr_bb_upper_ma50"] = float(pair["bb_upper"].corr(pair["ma_50"]))
            diag["equal_frac_bb_upper_ma50"] = float((pair["bb_upper"] == pair["ma_50"]).mean())
    return diag


# ---------------------------------------------------------------------------
# Fold geometry / paired statistics (mirrors candidate_features_ab.py)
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


def summarize_deltas(deltas: pd.DataFrame, arm: str) -> list[dict[str, Any]]:
    """One row per ticker plus pooled rows for an arm's paired deltas."""
    rows: list[dict[str, Any]] = []
    if deltas.empty:
        return rows
    for ticker, sub in sorted(deltas.groupby("ticker", sort=True), key=lambda kv: str(kv[0])):
        row: dict[str, Any] = {"arm": arm, "ticker": str(ticker), "scope": "ticker", "n_folds": int(len(sub))}
        for m in METRICS:
            col = f"delta_{m}"
            if col in sub:
                s = _stats(sub[col])
                row[f"delta_{m}_mean"] = s["mean"]
                row[f"delta_{m}_std"] = s["std"]
                row[f"delta_{m}_min"] = s["min"]  # worst-fold delta for this ticker
                row[f"delta_{m}_n"] = s["n"]
                b = _stats(sub[f"base_{m}"]) if f"base_{m}" in sub else {"mean": float("nan")}
                t = _stats(sub[f"treat_{m}"]) if f"treat_{m}" in sub else {"mean": float("nan")}
                row[f"base_{m}_mean"] = b["mean"]
                row[f"treat_{m}_mean"] = t["mean"]
        rows.append(row)
    pooled: dict[str, Any] = {"arm": arm, "ticker": "POOLED", "scope": "pooled_folds", "n_folds": int(len(deltas))}
    ticker_rows = [r for r in rows if r["scope"] == "ticker"]
    for m in METRICS:
        col = f"delta_{m}"
        if col in deltas:
            s = _stats(deltas[col])
            pooled[f"delta_{m}_mean"] = s["mean"]
            pooled[f"delta_{m}_std"] = s["std"]
            pooled[f"delta_{m}_min"] = s["min"]  # worst pooled-fold delta
            pooled[f"delta_{m}_n"] = s["n"]
            pooled[f"delta_{m}_ticker_mean_of_means"] = float(
                np.nanmean([r[f"delta_{m}_mean"] for r in ticker_rows if f"delta_{m}_mean" in r])
            ) if ticker_rows else float("nan")
            b = _stats(deltas[f"base_{m}"]) if f"base_{m}" in deltas else {"mean": float("nan")}
            t = _stats(deltas[f"treat_{m}"]) if f"treat_{m}" in deltas else {"mean": float("nan")}
            pooled[f"base_{m}_mean"] = b["mean"]
            pooled[f"treat_{m}_mean"] = t["mean"]
    rows.append(pooled)
    return rows


def gate_checks(summary: list[dict[str, Any]], *, n_paired: int, arm_removed_any: bool) -> tuple[str, list[tuple[str, bool, str]]]:
    """I18-style adopt gate; returns (verdict, [(check, passed, detail), ...])."""
    pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
    ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
    d_auc = pooled.get("delta_auc_mean", float("nan"))
    d_acc = pooled.get("delta_accuracy_mean", float("nan"))
    d_auc_ticker_mean = pooled.get("delta_auc_ticker_mean_of_means", float("nan"))
    worst_d_auc = pooled.get("delta_auc_min", float("nan"))
    positive_tickers = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
    checks: list[tuple[str, bool, str]] = [
        ("paired folds >= 3 and arm removes >= 1 column", bool(n_paired >= 3 and arm_removed_any),
         f"n_paired={n_paired}, removes_columns={arm_removed_any}"),
        (f"pooled mean delta AUC >= +{ADOPT_MIN_DELTA_AUC:.3f}",
         bool(np.isfinite(d_auc) and d_auc >= ADOPT_MIN_DELTA_AUC), f"pooled ΔAUC={d_auc:.4f}"),
        ("pooled mean delta accuracy >= 0",
         bool(np.isfinite(d_acc) and d_acc >= 0), f"pooled Δacc={d_acc:.4f}"),
        (f"ticker-mean-of-means delta AUC >= +{ADOPT_MIN_DELTA_AUC:.3f}",
         bool(np.isfinite(d_auc_ticker_mean) and d_auc_ticker_mean >= ADOPT_MIN_DELTA_AUC),
         f"ticker-mean ΔAUC={d_auc_ticker_mean:.4f}"),
        (f"delta AUC mean > 0 in >= {ADOPT_MIN_POSITIVE_TICKERS} tickers",
         bool(positive_tickers >= ADOPT_MIN_POSITIVE_TICKERS),
         f"{positive_tickers}/{len(ticker_rows)} tickers > 0"),
        (f"worst pooled-fold delta AUC >= -{ADOPT_MAX_WORST_FOLD_DROP:.2f}",
         bool(np.isfinite(worst_d_auc) and worst_d_auc >= -ADOPT_MAX_WORST_FOLD_DROP),
         f"worst ΔAUC={worst_d_auc:.4f}"),
    ]
    if not (n_paired >= 3 and arm_removed_any):
        return "not-testable", checks
    return ("adopt-candidate" if all(ok for _, ok, _ in checks) else "no-lift"), checks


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
    arm_diag_by_ticker: dict[str, dict[str, Any]],
    summaries: dict[str, list[dict[str, Any]]],
    verdicts: dict[str, tuple[str, list[tuple[str, bool, str]]]],
    paired_by_arm: dict[str, pd.DataFrame],
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Stationary-feature ablation A/B — walk-forward experiment (audit item W3, no production wiring)")
    lines.append("")
    lines.append(
        "> **Experiment only.** Four column subsets of the frozen 36-column contract are compared on "
        "identical walk-forward folds. Nothing here changes production code or the contract; an "
        "`adopt-candidate` verdict only means the ablation passes the pre-registered gate below."
    )
    lines.append("")
    lines.append("## Headline verdicts")
    lines.append("")
    lines.append(
        "| arm | verdict | folds paired | base AUC (pooled) | treat AUC (pooled) | ΔAUC mean±std | "
        "worst ΔAUC | Δaccuracy | Δnet/fold | Δpos.changes/fold | tickers ΔAUC>0 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    _ref_summary = next((summaries.get(a, []) for a in TREATMENT_ARMS if summaries.get(a)), [])
    _ref_pooled = next((r for r in _ref_summary if r.get("scope") == "pooled_folds"), {})
    lines.append(
        f"| baseline (36-col contract, reference) | — | {_ref_pooled.get('n_folds', '—')} "
        f"| {_fmt(_ref_pooled.get('base_auc_mean'))} | — | — | — | — | — | — | — |"
    )
    for arm in TREATMENT_ARMS:
        if arm not in summaries and arm not in verdicts:
            continue
        verdict, checks = verdicts.get(arm, ("not-tested", []))
        summary = summaries.get(arm, [])
        pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
        ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
        pos = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
        n_t = len(ticker_rows)
        lines.append(
            f"| {ARM_LABELS[arm]} (`{arm}`) | **{verdict}** | {pooled.get('n_folds', 0)} "
            f"| {_fmt(pooled.get('base_auc_mean'))} | {_fmt(pooled.get('treat_auc_mean'))} "
            f"| {_fmt(pooled.get('delta_auc_mean'), signed=True)}±{_fmt(pooled.get('delta_auc_std'))} "
            f"| {_fmt(pooled.get('delta_auc_min'), signed=True)} "
            f"| {_fmt(pooled.get('delta_accuracy_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
            f"| {_fmt(pooled.get('delta_position_changes_mean'), signed=True)} | {pos}/{n_t} |"
        )
    lines.append("")
    for arm in TREATMENT_ARMS:
        if arm in verdicts:
            verdict, checks = verdicts[arm]
            failed = "; ".join(f"{name} [{detail}]" for name, ok, detail in checks if not ok)
            lines.append(f"- **{arm}**: {verdict}" + (f" — failed: {failed}." if failed else " — all adopt-candidate criteria met (see gate table below)."))
    lines.append("")
    lines.append("## Methodology")
    lines.append("")
    lines.append(
        f"- Data: `data/interim/features_<TICKER>_ml_ready.csv` (frozen interim, 94-column CSVs; real rows only). "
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
        "- **Common valid rows (one frame per ticker, all arms):** rows NaN in the full baseline contract "
        "are dropped once before any arm is fitted. Every ablation arm is a subset of the contract, so all "
        "arms see identical row positions and identical folds; deltas are paired per fold "
        "(merge on ticker/period/test_start/test_end, inner). Fold-span identity is asserted in the run log."
    )
    lines.append(
        "- Metrics per fold: accuracy, AUC, strategy return net/gross (long if previous prediction=1, "
        "canonical definition), cost, position changes. Δ = ablation arm − baseline, paired. AUC is NaN "
        "on single-class test folds and excluded pairwise (counts shown as n in the appendix)."
    )
    lines.append(
        f"- **adopt-candidate** rule (I18-style, pre-registered in the script docstring): pooled-fold mean "
        f"ΔAUC ≥ +{ADOPT_MIN_DELTA_AUC:.3f} AND pooled mean Δaccuracy ≥ 0 AND ticker-mean-of-means ΔAUC "
        f"≥ +{ADOPT_MIN_DELTA_AUC:.3f} AND ΔAUC mean > 0 in ≥ {ADOPT_MIN_POSITIVE_TICKERS} tickers AND worst "
        f"pooled-fold ΔAUC ≥ −{ADOPT_MAX_WORST_FOLD_DROP:.2f}. Otherwise a tested arm is **no-lift**; "
        "**not-testable** = <3 paired folds or the arm removes nothing. Thresholds are stated so raw "
        "deltas can be re-read against any other gate."
    )
    lines.append(
        "- Scope note vs the audit's W3 sketch: the audit also lists stationary *transforms to add* "
        "(`close/ma_200−1`, `ma50/ma200`) and a dedupe group (`oc_range`≈`return`, `rsi_ma`≈`rsi`). "
        "This experiment is ablation-only (subsets of the existing contract): no new columns are built, "
        "so it tests the harm of keeping levels/noise, not the benefit of adding transforms."
    )
    lines.append("")
    lines.append("## Arm definitions (explicit column lists)")
    lines.append("")
    # Arm lists are identical across tickers when the frozen contract is uniform; print the first
    # ticker's lists and state uniformity (per-ticker counts are in the inventory table).
    if ticker_info:
        first = ticker_info[0]["ticker"]
        diag = arm_diag_by_ticker[first]
        uniform = all(
            arm_diag_by_ticker[t][a]["kept"] == diag[a]["kept"]
            for t in arm_diag_by_ticker
            for a in ALL_ARMS
        )
        lines.append(
            f"Column lists below are for `{first}`; identical for every ticker: **{'yes' if uniform else 'NO — see per-ticker counts in the inventory table'}**."
        )
        lines.append("")
        for arm in ALL_ARMS:
            d = diag[arm]
            lines.append(f"### {arm} — {d['n_kept']} kept, {d['n_removed']} removed")
            lines.append("")
            lines.append(f"- kept ({d['n_kept']}): {', '.join('`' + c + '`' for c in d['kept'])}")
            lines.append(f"- removed ({d['n_removed']}): {', '.join('`' + c + '`' for c in d['removed']) if d['removed'] else '—'}")
            if arm == ARM_DROP_LEVELS:
                lines.append(
                    f"- spec `{', '.join(LEVEL_SPEC)}`: present in contract = {', '.join('`' + c + '`' for c in d['spec_present']) or '—'}; "
                    f"absent from contract = {', '.join('`' + c + '`' for c in d['spec_absent_from_contract']) or '—'}"
                    + (f" (in CSV but not contract: {', '.join(d['audit_levels_csv_not_contract'])})" if d["audit_levels_csv_not_contract"] else "")
                    + (f"; absent from CSV entirely: {', '.join(d['spec_absent_in_csv'])}" if d["spec_absent_in_csv"] else "")
                    + ". The model never saw the absent ones, so this arm is a contract-level ablation only."
                )
            if arm == ARM_DROP_NEGATIVE_PERM:
                lines.append(
                    f"- spec `{', '.join(NEG_PERM_SPEC)}`: present in contract = {', '.join('`' + c + '`' for c in d['spec_present']) or '—'}; "
                    f"absent from contract = {', '.join('`' + c + '`' for c in d['spec_absent_from_contract']) or '—'}"
                    + (f"; absent from CSV entirely: {', '.join(d['spec_absent_in_csv'])}" if d["spec_absent_in_csv"] else "")
                    + "."
                )
            if arm == ARM_STATIONARY_ONLY:
                excl = "; ".join(
                    f"{reason}: {', '.join('`' + c + '`' for c in cols if c in diag[ARM_BASELINE]['kept'])}"
                    for reason, cols in STATIONARY_EXCLUDED_REASONS.items()
                )
                lines.append(f"- excluded from baseline, by reason — {excl}.")
                if d["whitelist_absent_from_contract"]:
                    lines.append(f"- whitelist names absent from contract (ignored): {', '.join(d['whitelist_absent_from_contract'])}.")
        lines.append("")
    else:
        lines.append("_No tickers evaluated._")
        lines.append("")
    lines.append("## Data inventory per ticker")
    lines.append("")
    lines.append(
        "| ticker | rows (common-valid / raw) | span | baseline cols | drop_levels | stationary_only | "
        "drop_negative_perm | step | folds/arm | corr(bb_upper,ma_50) | bb==ma_50 frac |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for info in ticker_info:
        d = arm_diag_by_ticker[info["ticker"]]
        bb = info.get("bb_diag", {})
        lines.append(
            f"| {info['ticker']} | {info['n_common']} / {info['n_raw']} | {_fmt_date(info['date_min'])} → {_fmt_date(info['date_max'])} "
            f"| {d[ARM_BASELINE]['n_kept']} | {d[ARM_DROP_LEVELS]['n_kept']} | {d[ARM_STATIONARY_ONLY]['n_kept']} "
            f"| {d[ARM_DROP_NEGATIVE_PERM]['n_kept']} | {info['step']} | {info['n_folds_planned']} "
            f"| {_fmt(bb.get('corr_bb_upper_ma50'))} | {_fmt(bb.get('equal_frac_bb_upper_ma50'))} |"
        )
    lines.append("")
    lines.append(
        "The last two columns check the audited Bollinger degeneracy on the regenerated interim files: "
        "equal-fraction 0.0 means the bands are no longer copies of `ma_50` (real 20d/2σ bands), while "
        "corr ≈ 0.99+ confirms they remain price levels."
    )
    lines.append("")
    lines.append("## Adoption-gate sub-checks (per treatment arm)")
    lines.append("")
    for arm in TREATMENT_ARMS:
        if arm not in verdicts:
            continue
        verdict, checks = verdicts[arm]
        lines.append(f"### {arm} — **{verdict}**")
        lines.append("")
        lines.append("| check | passed | detail |")
        lines.append("|---|---|---|")
        for name, ok, detail in checks:
            lines.append(f"| {name} | {'yes' if ok else '**no**'} | {detail} |")
        lines.append("")
    lines.append("## Per-ticker paired deltas")
    lines.append("")
    lines.append(
        "Treat AUC < 0.55 on a ticker is flagged (◦) — the W3 sketch's secondary floor ('no ticker mean "
        "AUC < 0.55 after the change'); it is reported, not part of the adopt gate above."
    )
    lines.append("")
    for arm in TREATMENT_ARMS:
        summary = summaries.get(arm)
        if not summary:
            continue
        lines.append(f"### {arm} — verdict: **{verdicts.get(arm, ('—', []))[0]}**")
        lines.append("")
        lines.append(
            "| ticker | folds | base AUC | treat AUC | ΔAUC mean±std | worst ΔAUC | base acc | "
            "Δacc mean±std | Δnet/fold mean±std | Δpos.changes mean±std | Δcost mean |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for r in summary:
            label = r["ticker"] if r.get("scope") == "ticker" else "**POOLED (folds)**"
            flag = ""
            if r.get("scope") == "ticker" and np.isfinite(r.get("treat_auc_mean", np.nan)) and r["treat_auc_mean"] < 0.55:
                flag = " ◦"
            lines.append(
                f"| {label}{flag} | {r['n_folds']} | {_fmt(r.get('base_auc_mean'))} | {_fmt(r.get('treat_auc_mean'))} "
                f"| {_fmt(r.get('delta_auc_mean'), signed=True)}±{_fmt(r.get('delta_auc_std'))} "
                f"| {_fmt(r.get('delta_auc_min'), signed=True)} "
                f"| {_fmt(r.get('base_accuracy_mean'))} | {_fmt(r.get('delta_accuracy_mean'), signed=True)}±{_fmt(r.get('delta_accuracy_std'))} "
                f"| {_fmt(r.get('delta_strategy_return_net_mean'), signed=True)}±{_fmt(r.get('delta_strategy_return_net_std'))} "
                f"| {_fmt(r.get('delta_position_changes_mean'), signed=True)}±{_fmt(r.get('delta_position_changes_std'))} "
                f"| {_fmt(r.get('delta_cost_mean'), signed=True)} |"
            )
        lines.append("")
    lines.append("## Fold-level paired deltas (appendix)")
    lines.append("")
    for arm, deltas in paired_by_arm.items():
        if deltas is None or deltas.empty:
            lines.append(f"### {arm}\n\n_No paired folds._\n")
            continue
        lines.append(f"### {arm}")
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
    lines.append("uv run python docs/research/stationary_ablation_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="stationary_ablation_ab",
        description="Paired walk-forward ablation of level / negative-importance features (audit W3). Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to evaluate (default: every interim ticker).")
    parser.add_argument("--arms", nargs="*", default=list(ALL_ARMS), choices=list(ALL_ARMS),
                        help="Arms to fit (default: baseline + all three treatments). Baseline always runs as reference if a treatment is requested.")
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
    arms = tuple(dict.fromkeys(args.arms))
    treatments = [a for a in arms if a != ARM_BASELINE]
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
            arm_diag_by_ticker={},
            summaries={},
            verdicts={a: ("not-testable", []) for a in treatments},
            paired_by_arm={},
            notes=notes,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data; report written to {args.output}")
        return 0

    # ---- Pass 1: load, contract, arm columns, common-valid rows, fold geometry ----
    prepared: dict[str, dict[str, Any]] = {}
    ticker_info: list[dict[str, Any]] = []
    arm_diag_by_ticker: dict[str, dict[str, Any]] = {}
    for ticker in sorted(files):
        path = files[ticker]
        raw = pd.read_csv(path, parse_dates=["timestamp"])
        for col in ("timestamp", "close", "target"):
            if col not in raw.columns:
                raise SystemExit(f"{path}: missing required column {col!r}")
        raw = raw.sort_values("timestamp").reset_index(drop=True)
        baseline_cols = available_feature_cols(raw)
        if not baseline_cols:
            raise SystemExit(f"{path}: available_feature_cols() returned no columns")
        diag = arm_diagnostics(baseline_cols, list(raw.columns))
        arm_diag_by_ticker[ticker] = diag

        # Common valid rows ONCE: NaN in the full baseline contract dropped for every arm.
        common = raw.dropna(subset=[*baseline_cols, "close", "target", "timestamp"]).copy()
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
            "n_dropped_warmup": int(len(raw) - len(common)),
            "date_min": raw["timestamp"].min(),
            "date_max": raw["timestamp"].max(),
            "step": int(step),
            "n_folds_planned": int(len(starts)),
            "bb_diag": bb_diagnostic(raw),
        }
        ticker_info.append(info)
        prepared[ticker] = {
            "frame": common,
            "baseline_cols": baseline_cols,
            "step": int(step),
            "starts": starts,
        }
        notes.append(
            f"{ticker}: raw={len(raw)} common-valid={len(common)} (dropped {len(raw) - len(common)}, mostly ma_200 warmup) "
            f"contract={len(baseline_cols)} cols; arms=" + ", ".join(f"{a}={diag[a]['n_kept']}" for a in ALL_ARMS)
            + f" step={step} folds={len(starts)}; corr(bb_upper,ma_50)={_fmt(info['bb_diag']['corr_bb_upper_ma50'])}, "
            f"bb==ma_50 frac={_fmt(info['bb_diag']['equal_frac_bb_upper_ma50'])}."
        )

    # Contract uniformity (frozen interim after W5 should be identical for all tickers).
    contracts = {t: tuple(p["baseline_cols"]) for t, p in prepared.items()}
    if len(set(contracts.values())) > 1:
        notes.append(
            "WARNING: contract differs across tickers: "
            + "; ".join(f"{t}={len(c)} cols" for t, c in sorted(contracts.items()))
            + ". Arms are computed per ticker, so pairings still hold within ticker."
        )
    else:
        only = next(iter(contracts.values()))
        notes.append(f"Contract uniform across {len(contracts)} tickers ({len(only)} cols): {', '.join(only)}.")

    # ---- Pass 2: fit baseline once per ticker, then each treatment arm ----
    baseline_folds: dict[str, pd.DataFrame] = {}
    treatment_folds: dict[str, dict[str, pd.DataFrame]] = {a: {} for a in treatments}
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
        for arm in treatments:
            cols = arm_columns(arm, prep["baseline_cols"])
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
            treatment_folds[arm][ticker] = folds
            if folds.empty:
                notes.append(f"{ticker}/{arm}: treatment produced 0 folds.")

    # Fold-identity check: baseline vs treatment test spans must match.
    for arm in treatments:
        for ticker in sorted(treatment_folds.get(arm, {})):
            b, t = baseline_folds.get(ticker), treatment_folds[arm].get(ticker)
            if b is None or t is None or b.empty or t.empty:
                continue
            if len(b) != len(t) or not (pd.to_datetime(b["test_start"]).values == pd.to_datetime(t["test_start"]).values).all():
                notes.append(f"WARNING: fold spans differ between baseline and {arm} for {ticker} (paired merge may drop folds).")

    # ---- Paired summaries + I18-style verdicts ----
    summaries: dict[str, list[dict[str, Any]]] = {}
    paired_by_arm: dict[str, pd.DataFrame] = {}
    verdicts: dict[str, tuple[str, list[tuple[str, bool, str]]]] = {}
    for arm in treatments:
        parts: list[pd.DataFrame] = []
        for ticker in sorted(treatment_folds.get(arm, {})):
            b, t = baseline_folds.get(ticker), treatment_folds[arm].get(ticker)
            if b is None or t is None or b.empty or t.empty:
                continue
            parts.append(paired_deltas(b, t))
        deltas = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        paired_by_arm[arm] = deltas
        summary = summarize_deltas(deltas, arm) if not deltas.empty else []
        summaries[arm] = summary
        removed_any = any(arm_diag_by_ticker[t][arm]["n_removed"] > 0 for t in arm_diag_by_ticker)
        verdicts[arm] = gate_checks(summary, n_paired=int(len(deltas)), arm_removed_any=removed_any)
        if not removed_any:
            notes.append(f"Arm {arm}: removes no contract column in any ticker; marked not-testable.")

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        ticker_info=ticker_info,
        arm_diag_by_ticker=arm_diag_by_ticker,
        summaries=summaries,
        verdicts=verdicts,
        paired_by_arm=paired_by_arm,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"stationary_ablation_ab elapsed={elapsed:.1f}s embargo={embargo} cost_per_side={args.cost_per_side}")
    for arm in treatments:
        verdict, checks = verdicts[arm]
        failed = "; ".join(f"{name} [{detail}]" for name, ok, detail in checks if not ok)
        summary = summaries.get(arm, [])
        pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
        print(
            f"{arm}: verdict={verdict} pooled_dAUC={_fmt(pooled.get('delta_auc_mean'), signed=True)} "
            f"worst_dAUC={_fmt(pooled.get('delta_auc_min'), signed=True)} "
            f"dACC={_fmt(pooled.get('delta_accuracy_mean'), signed=True)} "
            f"dNet={_fmt(pooled.get('delta_strategy_return_net_mean'), signed=True)} "
            f"dPosChanges={_fmt(pooled.get('delta_position_changes_mean'), signed=True)} "
            f"folds={pooled.get('n_folds', 0)}" + (f" failed=[{failed}]" if failed else "")
        )
        for r in summary:
            if r.get("scope") == "ticker":
                print(
                    f"  {r['ticker']}: folds={r['n_folds']} baseAUC={_fmt(r.get('base_auc_mean'))} "
                    f"treatAUC={_fmt(r.get('treat_auc_mean'))} dAUC={_fmt(r.get('delta_auc_mean'), signed=True)} "
                    f"worst_dAUC={_fmt(r.get('delta_auc_min'), signed=True)} "
                    f"dACC={_fmt(r.get('delta_accuracy_mean'), signed=True)} dNet={_fmt(r.get('delta_strategy_return_net_mean'), signed=True)}"
                )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
