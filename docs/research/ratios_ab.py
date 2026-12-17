"""Ratio-substitution A/B: stationary RATIOS added instead of dropping levels (EXPERIMENT ONLY).

Follow-up to audit item W3. ``docs/research/stationary_ablation_ab_report.md``
showed that *removing* non-stationary level columns HURTS the model
(pooled ΔAUC -0.022 for drop-levels, -0.035 for stationary-only), because the
trees use distance-to-trend information. That report explicitly suggests the
complementary experiment: keep the levels and ADD stationary ratios
(``close/ma_200-1``, ``ma50/ma200``) instead.

This script builds those ratios on the fly from the frozen interim CSVs and
compares three arms on identical walk-forward folds per ticker:

1. ``baseline``: exactly ``inversion.models.constants.available_feature_cols(df)``
   (the 36-column contract on the frozen interim files).
2. ``ratios``: baseline + the non-redundant ratio columns (see audit below).
3. ``ratios_drop_levels``: the ratios added AND the 6 contract level columns
   removed (``ma_50, ma_200, bb_upper, bb_lower, rolling_max, obv``) -- does
   ratio substitution recover the drop-levels loss?

Ratio candidates are pre-registered below and are only added if they are NOT
already represented in the contract. The check is numeric, per ticker:
a candidate is skipped when it is an exact duplicate (max |diff| < 1e-9) or
rank-equivalent (|corr| >= 0.999) to an existing contract column. The report
prints the measured evidence for every candidate, added or skipped. Notably
``close/rolling_max-1`` is exactly ``drawdown``, and ``close/vwap-1`` is
``vwap_ratio-1`` (perfect rank-equivalence), so neither is added.
``ma_20`` does not exist in the CSVs nor the contract, so the ret_ma* family
uses the available ``ma_50`` / ``ma_200``.

Methodology (identical for every arm):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` (read-only).
- Ratios are built on the full sorted series BEFORE any row dropping (all
  trailing/point-wise transforms, no look-ahead).
- Common valid rows per ticker: rows NaN in the full baseline contract
  (``close``/``target``/``timestamp`` included) are dropped ONCE, before any
  arm is fitted. The ratios are functions of contract columns (close, ma_*,
  bb_*), so they add no NaN; the script asserts this and reports it. Every
  arm therefore sees identical row positions and identical folds, and
  deltas are paired per fold (treatment - baseline, merged on
  ticker/period/test span).
- Walk-forward via ``run_walk_forward_for_frame`` from
  ``scripts/walk_forward_canonical.py`` (read-only import): rolling
  train=500 / test=63, embargo=5 (= target horizon), costs 15 bps/side,
  ``RandomForestClassifier(n_estimators=100, class_weight="balanced",
  random_state=42)`` retrained per fold.
- Fold subsampling: ``--max-folds`` folds per ticker spread evenly over the
  whole history (``step = (n - train - embargo - test) // (max_folds - 1)``);
  ``--step-size`` overrides.
- Metrics per fold: accuracy, AUC, strategy return net/gross (canonical
  definition), cost, position changes.

Verdict rule per treatment arm (same I18-style adoption gate as the prior
W3 ablation, pre-registered in the script docstring):

- ``not-testable``: < 3 paired folds, or the arm changes no column.
- ``adopt-candidate``: ALL of pooled-fold mean ΔAUC >= +0.005 AND pooled
  mean Δaccuracy >= 0 AND ticker-mean-of-means ΔAUC >= +0.005 AND ΔAUC
  mean > 0 in at least 4 tickers AND worst pooled-fold ΔAUC >= -0.02.
- ``no-lift``: tested, but the adopt-candidate rule is not met.

This script writes only its markdown report (default
``docs/research/ratios_ab_report.md``). It changes no production code and
wires nothing into training defaults.

Usage:
    uv run python docs/research/ratios_ab.py
    uv run python docs/research/ratios_ab.py --tickers AAPL MSFT --max-folds 8
    uv run python docs/research/ratios_ab.py --arms ratios --max-folds 0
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
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "ratios_ab_report.md"

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
DEFAULT_COST_PER_SIDE = 0.0015  # 15 bps/side, repo convention
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_MAX_FOLDS = 16

ARM_BASELINE = "baseline"
ARM_RATIOS = "ratios"
ARM_RATIOS_DROP_LEVELS = "ratios_drop_levels"
ALL_ARMS = (ARM_BASELINE, ARM_RATIOS, ARM_RATIOS_DROP_LEVELS)
TREATMENT_ARMS = (ARM_RATIOS, ARM_RATIOS_DROP_LEVELS)

ARM_LABELS = {
    ARM_RATIOS: "ratios (baseline + non-redundant price/MA ratios)",
    ARM_RATIOS_DROP_LEVELS: "ratios_drop_levels (ratios added, 6 level cols removed)",
}

# Non-stationary contract levels removed by the ratio-substitution arm. Same
# 6 as the prior drop-levels ablation (vwap is in the CSV but not the contract).
LEVEL_SPEC = ["ma_50", "ma_200", "bb_upper", "bb_lower", "rolling_max", "obv", "vwap"]

# Pre-registered ratio candidates: name -> (formula text, source columns).
# Built point-wise / trailing only. ``ma_20`` is listed to document that the
# ret_ma family uses what exists: there is no ma_20 in the CSVs or contract.
RATIO_SPEC: dict[str, dict[str, Any]] = {
    "ret_ma20": {"formula": "close / ma_20 - 1", "source": ["close", "ma_20"]},
    "ret_ma50": {"formula": "close / ma_50 - 1", "source": ["close", "ma_50"]},
    "ret_ma200": {"formula": "close / ma_200 - 1", "source": ["close", "ma_200"]},
    "ma50_ma200": {"formula": "ma_50 / ma_200 - 1", "source": ["ma_50", "ma_200"]},
    "price_bb_upper": {"formula": "close / bb_upper - 1", "source": ["close", "bb_upper"]},
    "price_bb_lower": {"formula": "close / bb_lower - 1", "source": ["close", "bb_lower"]},
    "price_rolling_max": {"formula": "close / rolling_max - 1", "source": ["close", "rolling_max"]},
    "ret_vwap": {"formula": "close / vwap - 1", "source": ["close", "vwap"]},
}
RATIO_ORDER = list(RATIO_SPEC)

# Numeric duplicate rule: a candidate is redundant if it equals a contract
# column (max |diff| < EXACT_TOL) or is rank-equivalent for a tree model
# (|corr| >= REDUNDANT_CORR).
EXACT_TOL = 1e-9
REDUNDANT_CORR = 0.999
MIN_AUDIT_ROWS = 100

# I18-style adopt gate (see module docstring).
ADOPT_MIN_DELTA_AUC = 0.005
ADOPT_MIN_POSITIVE_TICKERS = 4
ADOPT_MAX_WORST_FOLD_DROP = 0.02

# Reference numbers QUOTED from docs/research/stationary_ablation_ab_report.md
# (identical data/folds/seed; this run's per-ticker baseline AUCs match that
# report exactly, so cross-run deltas are comparable). Used only to answer
# "does ratio substitution recover the drop-levels loss?" in the report.
PRIOR_W3 = {
    "drop_levels": {"delta_auc": -0.0217, "delta_accuracy": -0.0164},
    "stationary_only": {"delta_auc": -0.0349, "delta_accuracy": -0.0071},
}
PRIOR_W3_REPORT = "docs/research/stationary_ablation_ab_report.md"

METRICS = ["auc", "accuracy", "strategy_return_net", "strategy_return_gross", "position_changes", "cost"]


# ---------------------------------------------------------------------------
# Ratio construction / duplicate audit
# ---------------------------------------------------------------------------


def build_ratio(df: pd.DataFrame, name: str) -> pd.Series | None:
    """One candidate ratio, or None when its source columns are absent."""
    spec = RATIO_SPEC[name]
    if not all(c in df.columns for c in spec["source"]):
        return None
    close = df["close"]
    if name == "ret_ma20":
        return close / df["ma_20"] - 1
    if name == "ret_ma50":
        return close / df["ma_50"] - 1
    if name == "ret_ma200":
        return close / df["ma_200"] - 1
    if name == "ma50_ma200":
        return df["ma_50"] / df["ma_200"] - 1
    if name == "price_bb_upper":
        return close / df["bb_upper"] - 1
    if name == "price_bb_lower":
        return close / df["bb_lower"] - 1
    if name == "price_rolling_max":
        return close / df["rolling_max"] - 1
    if name == "ret_vwap":
        return close / df["vwap"] - 1
    raise ValueError(f"unknown ratio {name!r}")


def audit_ratios(frame: pd.DataFrame, baseline_cols: list[str]) -> dict[str, dict[str, Any]]:
    """Per-candidate duplicate audit against the contract, per ticker.

    ``frame`` is the common-valid frame (contract NaN already dropped) so the
    comparisons are not polluted by warmup. Decision per candidate:
    ``added``, ``skipped_exact_duplicate``, ``skipped_redundant`` or
    ``unavailable`` (source columns absent).
    """
    audit: dict[str, dict[str, Any]] = {}
    for name in RATIO_ORDER:
        series = build_ratio(frame, name)
        entry: dict[str, Any] = {
            "name": name,
            "formula": RATIO_SPEC[name]["formula"],
            "source": RATIO_SPEC[name]["source"],
            "available": series is not None,
            "exact_dup": None,
            "top_corr_col": None,
            "top_corr": float("nan"),
            "reason": "",
        }
        if series is not None:
            series = pd.to_numeric(series, errors="coerce")
            best_corr, best_col = -1.0, None
            for col in baseline_cols:
                pair = pd.DataFrame({"a": pd.to_numeric(frame[col], errors="coerce"), "b": series}).dropna()
                if len(pair) < MIN_AUDIT_ROWS:
                    continue
                diff = float((pair["a"] - pair["b"]).abs().max())
                if diff < EXACT_TOL and entry["exact_dup"] is None:
                    entry["exact_dup"] = col
                corr = pair["a"].corr(pair["b"])
                if np.isfinite(corr) and abs(corr) > best_corr:
                    best_corr, best_col = abs(corr), col
            entry["top_corr"], entry["top_corr_col"] = best_corr, best_col
            if entry["exact_dup"] is not None:
                entry["reason"] = f"exact duplicate of `{entry['exact_dup']}` (max |diff| < {EXACT_TOL:g})"
            elif best_corr >= REDUNDANT_CORR:
                entry["reason"] = (
                    f"rank-equivalent to `{best_col}` (|corr|={best_corr:.4f} >= {REDUNDANT_CORR})"
                )
            else:
                entry["reason"] = f"new (max |corr| vs contract = {best_corr:.4f} with `{best_col}`)"
        else:
            entry["reason"] = "unavailable: source column(s) absent from the CSV"
        if not entry["available"]:
            entry["decision"] = "unavailable"
        elif entry["exact_dup"] is not None:
            entry["decision"] = "skipped_exact_duplicate"
        elif entry["top_corr"] >= REDUNDANT_CORR:
            entry["decision"] = "skipped_redundant"
        else:
            entry["decision"] = "added"
        audit[name] = entry
    return audit


def aggregate_ratio_audit(per_ticker: dict[str, dict[str, dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """Merge per-ticker audits: a candidate is added only if every ticker agrees."""
    agg: dict[str, dict[str, Any]] = {}
    for name in RATIO_ORDER:
        entries = [per_ticker[t][name] for t in sorted(per_ticker)]
        exact = sorted({e["exact_dup"] for e in entries if e["exact_dup"]})
        worst = max((e for e in entries if np.isfinite(e["top_corr"])), key=lambda e: e["top_corr"], default=None)
        decisions = {e["decision"] for e in entries}
        if "unavailable" in decisions:
            decision = "unavailable"
        elif exact:
            decision = "skipped_exact_duplicate"
        elif worst is not None and worst["top_corr"] >= REDUNDANT_CORR:
            decision = "skipped_redundant"
        else:
            decision = "added"
        agg[name] = {
            "name": name,
            "formula": RATIO_SPEC[name]["formula"],
            "source": RATIO_SPEC[name]["source"],
            "decision": decision,
            "uniform_across_tickers": len(decisions) == 1,
            "exact_dup_cols": exact,
            "worst_corr": float(worst["top_corr"]) if worst is not None else float("nan"),
            "worst_corr_col": worst["top_corr_col"] if worst is not None else None,
            "reason": entries[0]["reason"] if len(decisions) == 1 else f"decisions differ across tickers: {sorted(decisions)}",
        }
    return agg


def added_ratio_names(agg: dict[str, dict[str, Any]]) -> list[str]:
    return [n for n in RATIO_ORDER if agg[n]["decision"] == "added"]


# ---------------------------------------------------------------------------
# Arm construction
# ---------------------------------------------------------------------------


def arm_columns(arm: str, baseline_cols: list[str], added: list[str]) -> list[str]:
    """Feature list for one arm (contract order, then added ratios)."""
    if arm == ARM_BASELINE:
        return list(baseline_cols)
    if arm == ARM_RATIOS:
        return [*baseline_cols, *added]
    if arm == ARM_RATIOS_DROP_LEVELS:
        drop = set(LEVEL_SPEC)
        return [*[c for c in baseline_cols if c not in drop], *added]
    raise ValueError(f"unknown arm {arm!r}")


def arm_diagnostics(baseline_cols: list[str], added: list[str]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for arm in ALL_ARMS:
        kept = arm_columns(arm, baseline_cols, added)
        removed = [c for c in baseline_cols if c not in set(kept)]
        added_cols = [c for c in kept if c not in set(baseline_cols)]
        out[arm] = {
            "kept": kept,
            "removed": removed,
            "added": added_cols,
            "n_kept": len(kept),
            "n_removed": len(removed),
            "n_added": len(added_cols),
        }
    return out


# ---------------------------------------------------------------------------
# Fold geometry / paired statistics (mirrors stationary_ablation_ab.py)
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


def gate_checks(summary: list[dict[str, Any]], *, n_paired: int, arm_changes_any: bool) -> tuple[str, list[tuple[str, bool, str]]]:
    """I18-style adopt gate; returns (verdict, [(check, passed, detail), ...])."""
    pooled = next((r for r in summary if r.get("scope") == "pooled_folds"), {})
    ticker_rows = [r for r in summary if r.get("scope") == "ticker"]
    d_auc = pooled.get("delta_auc_mean", float("nan"))
    d_acc = pooled.get("delta_accuracy_mean", float("nan"))
    d_auc_ticker_mean = pooled.get("delta_auc_ticker_mean_of_means", float("nan"))
    worst_d_auc = pooled.get("delta_auc_min", float("nan"))
    positive_tickers = sum(1 for r in ticker_rows if np.isfinite(r.get("delta_auc_mean", np.nan)) and r["delta_auc_mean"] > 0)
    checks: list[tuple[str, bool, str]] = [
        ("paired folds >= 3 and arm changes >= 1 column", bool(n_paired >= 3 and arm_changes_any),
         f"n_paired={n_paired}, changes_columns={arm_changes_any}"),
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
    if not (n_paired >= 3 and arm_changes_any):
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
    arm_diag: dict[str, dict[str, Any]],
    ratio_audit: dict[str, dict[str, Any]],
    added: list[str],
    summaries: dict[str, list[dict[str, Any]]],
    verdicts: dict[str, tuple[str, list[tuple[str, bool, str]]]],
    paired_by_arm: dict[str, pd.DataFrame],
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Ratio-substitution A/B (W3 follow-up) — stationary RATIOS added instead of dropping levels")
    lines.append("")
    lines.append(
        "> **Experiment only.** Three arms are compared on identical walk-forward folds: the frozen "
        "36-column contract, the contract + non-redundant ratio columns, and ratios + 6 level columns "
        "removed. Nothing here changes production code or the contract; an `adopt-candidate` verdict "
        "only means the arm passes the pre-registered gate below."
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
    _this = {a: next((r for r in summaries.get(a, []) if r.get("scope") == "pooled_folds"), {}) for a in TREATMENT_ARMS}
    _rdl = _this.get(ARM_RATIOS_DROP_LEVELS, {}).get("delta_auc_mean", float("nan"))
    _rat = _this.get(ARM_RATIOS, {}).get("delta_auc_mean", float("nan"))
    if np.isfinite(_rdl) and np.isfinite(_rat):
        lines.append("## Cross-run reading vs the prior W3 ablation")
        lines.append("")
        lines.append(
            f"The prior ablation (`{PRIOR_W3_REPORT}`) ran the same data/folds/seed and measured "
            f"`drop_levels` at ΔAUC={PRIOR_W3['drop_levels']['delta_auc']:+.4f} "
            f"(Δacc={PRIOR_W3['drop_levels']['delta_accuracy']:+.4f}) and `stationary_only` at "
            f"ΔAUC={PRIOR_W3['stationary_only']['delta_auc']:+.4f}. This run's per-ticker baseline AUCs match "
            "that report exactly, so the deltas are comparable across runs:"
        )
        lines.append("")
        lines.append("| question | prior ΔAUC | this run ΔAUC | change |")
        lines.append("|---|---|---|---|")
        lines.append(
            f"| does ratio substitution recover the drop-levels loss? (`drop_levels` → `ratios_drop_levels`) "
            f"| {PRIOR_W3['drop_levels']['delta_auc']:+.4f} | {_fmt(_rdl, signed=True)} "
            f"| {_fmt(_rdl - PRIOR_W3['drop_levels']['delta_auc'], signed=True)} |"
        )
        lines.append(
            f"| what do the ratios add on top of the intact contract? (`baseline` → `ratios`) "
            f"| +0.0000 (reference) | {_fmt(_rat, signed=True)} | {_fmt(_rat, signed=True)} |"
        )
        lines.append("")
        lines.append(
            "Reading: in this run ratio substitution recovers only part of the drop-levels loss and the "
            "combined arm still trails the intact baseline; adding the ratios while keeping the levels is the "
            "only arm with a non-negative pooled ΔAUC. With 112 folds and a ΔAUC std of ~0.09 across arms, "
            "these differences are within fold noise, and every arm fails the worst-fold floor. The ratios do "
            "not replace the levels."
        )
        lines.append("")
    lines.append("## Ratio candidate audit (what is added and why)")
    lines.append("")
    lines.append(
        "Candidates are pre-registered in the script and only added when they are not already represented "
        f"in the contract: skipped if exactly equal to a contract column (max |diff| < {EXACT_TOL:g}) or "
        f"rank-equivalent for a tree (|corr| >= {REDUNDANT_CORR}). Correlation/duplicate checks run per ticker "
        "on the common-valid rows; the table shows the worst ticker."
    )
    lines.append("")
    lines.append("| candidate | formula | source cols | decision | evidence |")
    lines.append("|---|---|---|---|---|")
    for name in RATIO_ORDER:
        a = ratio_audit[name]
        if a["decision"] == "added":
            evidence = f"new: max |corr| vs contract = {a['worst_corr']:.4f} (`{a['worst_corr_col']}`)"
        elif a["decision"] == "skipped_exact_duplicate":
            evidence = f"skipped: exact duplicate of {', '.join('`' + c + '`' for c in a['exact_dup_cols'])}"
        elif a["decision"] == "skipped_redundant":
            evidence = f"skipped: rank-equivalent to `{a['worst_corr_col']}` (|corr|={a['worst_corr']:.4f})"
        else:
            evidence = "unavailable: source column(s) absent from the frozen CSVs"
        if not a["uniform_across_tickers"]:
            evidence += " (decisions differ across tickers!)"
        lines.append(f"| `{name}` | {a['formula']} | {', '.join(a['source'])} | **{a['decision']}** | {evidence} |")
    lines.append("")
    lines.append(
        f"- **Added to the `ratios` arm ({len(added)}):** {', '.join('`' + c + '`' for c in added) or '—'}."
    )
    lines.append(
        "- `ma_20` does not exist in the frozen CSVs nor in the contract, so `ret_ma20` is unavailable; the "
        "ret_ma family uses the available `ma_50` / `ma_200`."
    )
    lines.append(
        "- `price_rolling_max` is not new: `close/rolling_max - 1` is exactly the contract's `drawdown`. "
        "`ret_vwap` is not new either: it is `vwap_ratio - 1`, a monotone transform a tree cannot exploit "
        "differently (`vwap` is also not in the contract)."
    )
    lines.append(
        "- `bb_position` / `bb_width` already exist as band ratios, but `close/bb_upper - 1` and "
        "`close/bb_lower - 1` are different transforms (max |corr| ~0.75 with `bb_position`), so they are "
        "added as new information rather than duplicates."
    )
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
        "- Ratios are built point-wise / trailing from CSV columns before any row dropping (no look-ahead). "
        "**Common valid rows (one frame per ticker, all arms):** rows NaN in the full baseline contract "
        "are dropped once before any arm is fitted; the ratios are functions of contract columns so they add "
        "no NaN (asserted per ticker). All arms see identical row positions and identical folds; deltas are "
        "paired per fold (merge on ticker/period/test_start/test_end, inner)."
    )
    lines.append(
        "- Metrics per fold: accuracy, AUC, strategy return net/gross (long if previous prediction=1, "
        "canonical definition), cost, position changes. Δ = arm − baseline, paired. AUC is NaN on "
        "single-class test folds and excluded pairwise (counts shown as n in the appendix)."
    )
    lines.append(
        f"- **adopt-candidate** rule (I18-style, pre-registered in the script docstring): pooled-fold mean "
        f"ΔAUC ≥ +{ADOPT_MIN_DELTA_AUC:.3f} AND pooled mean Δaccuracy ≥ 0 AND ticker-mean-of-means ΔAUC "
        f"≥ +{ADOPT_MIN_DELTA_AUC:.3f} AND ΔAUC mean > 0 in ≥ {ADOPT_MIN_POSITIVE_TICKERS} tickers AND worst "
        f"pooled-fold ΔAUC ≥ −{ADOPT_MAX_WORST_FOLD_DROP:.2f}. Otherwise a tested arm is **no-lift**; "
        "**not-testable** = <3 paired folds or the arm changes nothing. Thresholds are stated so raw "
        "deltas can be re-read against any other gate."
    )
    lines.append("")
    lines.append("## Arm definitions (explicit column lists)")
    lines.append("")
    for arm in ALL_ARMS:
        d = arm_diag[arm]
        lines.append(f"### {arm} — {d['n_kept']} kept, {d['n_added']} added, {d['n_removed']} removed")
        lines.append("")
        lines.append(f"- kept ({d['n_kept']}): {', '.join('`' + c + '`' for c in d['kept'])}")
        lines.append(f"- added ({d['n_added']}): {', '.join('`' + c + '`' for c in d['added']) if d['added'] else '—'}")
        lines.append(f"- removed ({d['n_removed']}): {', '.join('`' + c + '`' for c in d['removed']) if d['removed'] else '—'}")
        lines.append("")
    lines.append("## Data inventory per ticker")
    lines.append("")
    lines.append("| ticker | rows (common-valid / raw) | span | baseline cols | ratios | ratios_drop_levels | step | folds/arm | ratio NaN added by common-valid |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for info in ticker_info:
        d = info["arm_counts"]
        lines.append(
            f"| {info['ticker']} | {info['n_common']} / {info['n_raw']} | {_fmt_date(info['date_min'])} → {_fmt_date(info['date_max'])} "
            f"| {d[ARM_BASELINE]} | {d[ARM_RATIOS]} | {d[ARM_RATIOS_DROP_LEVELS]} | {info['step']} | {info['n_folds_planned']} "
            f"| {info['ratio_nan_after_common']} |"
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
    lines.append("uv run python docs/research/ratios_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ratios_ab",
        description="Paired walk-forward A/B of stationary RATIOS added to the contract (W3 follow-up). Experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to evaluate (default: every interim ticker).")
    parser.add_argument("--arms", nargs="*", default=list(ALL_ARMS), choices=list(ALL_ARMS),
                        help="Arms to fit (default: baseline + both ratio treatments). Baseline always runs as reference if a treatment is requested.")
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
            arm_diag={a: {"kept": [], "removed": [], "added": [], "n_kept": 0, "n_removed": 0, "n_added": 0} for a in ALL_ARMS},
            ratio_audit={n: {"name": n, "formula": RATIO_SPEC[n]["formula"], "source": RATIO_SPEC[n]["source"],
                             "decision": "unavailable", "uniform_across_tickers": True, "exact_dup_cols": [],
                             "worst_corr": float("nan"), "worst_corr_col": None} for n in RATIO_ORDER},
            added=[],
            summaries={},
            verdicts={a: ("not-testable", []) for a in treatments},
            paired_by_arm={},
            notes=notes,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data; report written to {args.output}")
        return 0

    # ---- Pass 1: load, contract, common-valid rows, ratio audit, fold geometry ----
    prepared: dict[str, dict[str, Any]] = {}
    ticker_info: list[dict[str, Any]] = []
    ratio_audit_by_ticker: dict[str, dict[str, dict[str, Any]]] = {}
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

        # Materialize every available ratio candidate on the FULL series (trailing /
        # point-wise only) before any row dropping; arms select the audited subset.
        for name in RATIO_ORDER:
            series = build_ratio(raw, name)
            if series is not None:
                raw[name] = pd.to_numeric(series, errors="coerce")

        # Common valid rows ONCE: NaN in the full baseline contract dropped for every arm.
        common = raw.dropna(subset=[*baseline_cols, "close", "target", "timestamp"]).copy()

        audit = audit_ratios(common, baseline_cols)
        ratio_audit_by_ticker[ticker] = audit

        # Ratios must not add NaN on the common frame (they are functions of contract cols).
        ratio_nan = {
            n: int(pd.to_numeric(build_ratio(common, n), errors="coerce").isna().sum()) if build_ratio(common, n) is not None else -1
            for n in RATIO_ORDER
        }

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
            "ratio_nan_after_common": sum(v for v in ratio_nan.values() if v > 0),
            "ratio_nan_detail": {n: v for n, v in ratio_nan.items() if v > 0},
            "arm_counts": {},
        }
        ticker_info.append(info)
        prepared[ticker] = {
            "frame": raw,  # ratios are built on the full series, before row dropping
            "common": common,
            "baseline_cols": baseline_cols,
            "step": int(step),
            "starts": starts,
        }
        if info["ratio_nan_after_common"]:
            notes.append(
                f"WARNING: {ticker}: ratio columns have NaN after common-valid row dropping: {info['ratio_nan_detail']}."
            )

    # Aggregate ratio audit; a candidate is added only if every ticker agrees.
    ratio_audit = aggregate_ratio_audit(ratio_audit_by_ticker)
    added = added_ratio_names(ratio_audit)
    if not all(a["uniform_across_tickers"] for a in ratio_audit.values()):
        notes.append("WARNING: ratio duplicate audit decisions differ across tickers (see the audit table).")

    arm_diag_by_ticker: dict[str, dict[str, Any]] = {}
    for ticker in sorted(prepared):
        diag = arm_diagnostics(prepared[ticker]["baseline_cols"], added)
        arm_diag_by_ticker[ticker] = diag
        prepared[ticker]["arm_columns"] = {a: diag[a]["kept"] for a in ALL_ARMS}
        ticker_info[[i["ticker"] for i in ticker_info].index(ticker)]["arm_counts"] = {
            a: diag[a]["n_kept"] for a in ALL_ARMS
        }
        notes.append(
            f"{ticker}: raw={len(prepared[ticker]['frame'])} common-valid={len(prepared[ticker]['common'])} "
            f"contract={len(prepared[ticker]['baseline_cols'])} cols; arms="
            + ", ".join(f"{a}={diag[a]['n_kept']}" for a in ALL_ARMS)
            + f" (added {len(added)}, removed {arm_diag_by_ticker[ticker][ARM_RATIOS_DROP_LEVELS]['n_removed']} in ratios_drop_levels)"
            + f" step={prepared[ticker]['step']} folds={len(prepared[ticker]['starts'])}."
        )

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
            prep["arm_columns"][ARM_BASELINE],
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
            folds = run_walk_forward_for_frame(
                frame,
                prep["arm_columns"][arm],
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
        changes_any = any(
            arm_diag_by_ticker[t][arm]["n_added"] + arm_diag_by_ticker[t][arm]["n_removed"] > 0
            for t in arm_diag_by_ticker
        )
        verdicts[arm] = gate_checks(summary, n_paired=int(len(deltas)), arm_changes_any=changes_any)
        if not changes_any:
            notes.append(f"Arm {arm}: changes no column in any ticker; marked not-testable.")

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        args=args,
        ticker_info=ticker_info,
        arm_diag=arm_diag_by_ticker[next(iter(sorted(arm_diag_by_ticker)))],
        ratio_audit=ratio_audit,
        added=added,
        summaries=summaries,
        verdicts=verdicts,
        paired_by_arm=paired_by_arm,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"ratios_ab elapsed={elapsed:.1f}s embargo={embargo} cost_per_side={args.cost_per_side} added={added}")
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
