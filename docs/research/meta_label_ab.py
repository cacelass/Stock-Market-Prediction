"""Meta-labeling A/B inside canonical walk-forward OOF probabilities (experiment only).

Question: does meta-labeling (Lopez de Prado) improve net profitability on
real data over taking *every* primary entry? Experiment only: no production
code is touched; it reads ``inversion/models/meta_label.py`` and the canonical
WF patterns from ``scripts/walk_forward_canonical.py``.

Shared OOF pass (identical folds/model to the canonical report)
---------------------------------------------------------------
Per ticker, one recorded walk-forward pass over
``data/interim/features_<TICKER>_ml_ready.csv``: rolling train=500,
test=63, step=63, embargo=5 (>= 5d horizon), ``RandomForestClassifier(100,
class_weight="balanced")`` retrained per fold, seed 42. The recorded
probabilities are the only primary signal used below (no refit per strategy),
and the exact canonical long/cash rule is recomputed as a reproduction check
against ``reports/walk_forward_canonical.md``.

Meta dataset
------------
``build_meta_dataset(oof_proba, prices, horizon=5, threshold=0.60,
cost=0.0015)``: one row per primary entry (``proba >= 0.60``), with context
features known at entry time and a label = 1 if the entry's net 5d return
(entry at next open, exit at close t+5, 2 x 15 bps costs) is positive.

Nested walk-forward scheme (no leakage)
--------------------------------------
For test fold *k* (0-based) starting at prepared-frame position
``505 + 63k``:

- The meta-model is fit **only on an expanding pool of past OOF entries**
  from folds < *k* whose 5d labels are already resolved strictly before
  fold *k* starts: entry position ``t <= test_start - HORIZON - 1``
  (a label of day *t* is known at *t*+5; the last 5 rows before the test
  fold are purged, mirroring ``calibration_nested_ab.py``). Entries from
  the current fold are never used for fitting.
- The pool must hold >= ``MIN_META_N`` entries to evaluate fold *k*;
  earlier folds are excluded from **every** variant so all comparisons
  are paired on identical folds. Folds with zero primary entries are
  excluded too (nothing to filter).
- Why not "primary trained on the fold's train window, predicted on that
  same window"? Those predictions are in-sample (optimistic) and the meta
  labels would be fit on a distribution the test fold never sees. The
  expanding prior-OOF pool is the honest, simplest scheme: every pool
  entry is an out-of-sample prediction from a model trained strictly in
  its past, with a realized label.

Per evaluated fold, on that fold's primary entries (each entry = 1 unit,
``net_return`` already includes round-trip costs):

- ``all``      every entry at size 1 (baseline).
- ``filtered`` entries with ``size_multiplier(p_meta, min_edge=0.55) > 0``
  at size 1 (keep/drop only).
- ``sized``    ``net_return * size_multiplier(p_meta, min_edge=0.55)`` with
  size in {0, 0.5, 1}.

Pre-stated promotion bar (per variant, paired over folds):
mean net delta per fold >= +0.005 (+50 bps) **and** paired t >= 2 **and**
>= 4/7 tickers with positive mean delta.

Usage:
    uv run python docs/research/meta_label_ab.py
    uv run python docs/research/meta_label_ab.py --tickers AAPL MSFT
    uv run python docs/research/meta_label_ab.py --max-folds 16
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.backtest.walk_forward_framework import validate_no_lookahead, walk_forward_validate  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402
from inversion.models.meta_label import (  # noqa: E402
    FEATURE_COLS,
    LABEL_COL,
    RETURN_COL,
    MetaLabelModel,
    build_meta_dataset,
)

# Canonical WF configuration (scripts/walk_forward_canonical.py defaults).
TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
EMBARGO = 5
HORIZON = 5
COST_PER_SIDE = 0.0015
DEFAULT_N_ESTIMATORS = 100
SEED = 42

# Meta-labeling configuration.
THRESHOLD = 0.60
MIN_EDGE = 0.55
MIN_META_N = 50            # min resolved prior-OOF entries to evaluate a fold
ENTER = 0.60               # prob-band reference only
EXIT = 0.40

# Pre-stated bar.
BAR_DELTA = 0.005          # +50 bps per fold
BAR_T = 2.0
BAR_POSITIVE_TICKERS = 4   # of 7

INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "meta_label_ab_report.md"

# Published canonical per-ticker means (reports/walk_forward_canonical.md,
# regenerated 2026-12-16 with the current data/interim snapshot). Used only as
# a reproduction check for the shared OOF pass.
PUBLISHED_CANONICAL_NET_MEAN = {
    "AAPL": -0.0011, "AMZN": -0.0067, "GOOGL": -0.0053, "META": 0.0022,
    "MSFT": 0.0057, "NVDA": 0.0178, "TSLA": 0.0490,
}
PUBLISHED_CANONICAL_BH_MEAN = {
    "AAPL": 0.0644, "AMZN": 0.0692, "GOOGL": 0.0593, "META": 0.0745,
    "MSFT": 0.0537, "NVDA": 0.1402, "TSLA": 0.1061,
}


# ---------------------------------------------------------------------------
# Recording wrapper (same pattern as scripts/walk_forward_canonical.py)
# ---------------------------------------------------------------------------

class _RecordingClassifier:
    """Records predictions/probas during ``walk_forward_validate``."""

    def __init__(self, base: Any, sink: list[dict[str, Any]]) -> None:
        self._base = base
        self._sink = sink

    def fit(self, X: Any, y: Any) -> "_RecordingClassifier":
        self._base.fit(X, y)
        return self

    def predict(self, X: Any) -> np.ndarray:
        preds = np.asarray(self._base.predict(X))
        self._sink.append({"preds": preds, "proba": self._pos_proba(X)})
        return preds

    def predict_proba(self, X: Any) -> np.ndarray:
        return np.asarray(self._base.predict_proba(X))

    def _pos_proba(self, X: Any) -> np.ndarray:
        classes = list(getattr(self._base, "classes_", [0, 1]))
        if len(classes) == 1:
            return np.full(len(X), 1.0 if classes[0] == 1 else 0.0)
        proba = np.asarray(self._base.predict_proba(X))
        col = classes.index(1) if 1 in classes else proba.shape[1] - 1
        return proba[:, col]


# ---------------------------------------------------------------------------
# Frame prep + return helpers
# ---------------------------------------------------------------------------

def prepare_frame(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    if "timestamp" in out.columns:
        out["timestamp"] = pd.to_datetime(out["timestamp"])
        out = out.sort_values("timestamp").set_index("timestamp")
    else:
        out.index = pd.to_datetime(out.index)
        out = out.sort_index()
    return out.dropna(subset=[*feature_cols, "target", "close"])


def canonical_fold_net(preds: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Exact replication of the canonical long/cash fold rule (reproduction check)."""
    preds = np.asarray(preds)
    prices = np.asarray(close, dtype=float)
    positions_prev = np.where(preds[:-1] > 0, 1.0, 0.0)
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(positions_prev * daily[: len(positions_prev)])) if len(preds) > 1 else 0.0
    all_pos = np.where(preds > 0, 1, 0)
    changes = int(np.sum(all_pos[1:] != all_pos[:-1])) if len(all_pos) > 1 else 0
    cost = changes * float(cost_per_side)
    return {"gross": gross, "net": gross - cost, "cost": cost, "trades": changes}


def buy_and_hold(close: np.ndarray) -> float:
    prices = np.asarray(close, dtype=float)
    if len(prices) < 2 or prices[0] == 0:
        return 0.0
    return float(prices[-1] / prices[0] - 1.0)


def prob_band_positions(p: np.ndarray, enter: float = ENTER, exit_: float = EXIT) -> np.ndarray:
    """Hysteresis long/cash positions: enter p>=enter, exit p<=exit."""
    pos = np.zeros(len(p), dtype=int)
    state = 0
    for t, pt in enumerate(p):
        if state == 0 and pt >= enter:
            state = 1
        elif state == 1 and pt <= exit_:
            state = 0
        pos[t] = state
    return pos


def evaluate_positions(pos: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Decision at close t earns t->t+1; every position change costs one side."""
    d = np.asarray(pos[:-1], dtype=int)
    prices = np.asarray(close, dtype=float)
    if len(d) == 0 or len(prices) < 2:
        return {"gross": 0.0, "net": 0.0, "cost": 0.0, "trades": 0}
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(d * daily[: len(d)]))
    prev = np.concatenate([[0], d[:-1]])
    trades = int(np.sum(d != prev))
    cost = trades * float(cost_per_side)
    return {"gross": gross, "net": gross - cost, "cost": cost, "trades": trades}


# ---------------------------------------------------------------------------
# Per-ticker run: shared OOF pass + nested meta-labeling
# ---------------------------------------------------------------------------

def run_ticker(
    df: pd.DataFrame,
    feature_cols: list[str],
    *,
    ticker: str,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    max_folds: int | None,
    min_meta_n: int,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """One recorded OOF pass; returns (fold metrics, entry rows, info)."""
    prep = prepare_frame(df, feature_cols)
    if max_folds is not None:
        needed = TRAIN_SIZE + EMBARGO + (max_folds - 1) * STEP_SIZE + TEST_SIZE
        prep = prep.iloc[:needed]

    sink: list[dict[str, Any]] = []

    def factory() -> _RecordingClassifier:
        base = RandomForestClassifier(
            n_estimators=int(n_estimators), random_state=int(seed),
            n_jobs=-1, class_weight="balanced",
        )
        return _RecordingClassifier(base, sink)

    results = walk_forward_validate(
        prep, feature_cols, "target", factory,
        train_size=TRAIN_SIZE, test_size=TEST_SIZE, step_size=STEP_SIZE,
        embargo=EMBARGO, cost_bps=float(cost_per_side) * 10000.0,
    )
    info: dict[str, Any] = {
        "ticker": ticker, "n_folds_total": 0, "n_eval": 0,
        "n_skipped_pool": 0, "n_skipped_empty": 0,
        "pool_min": None, "pool_max": None, "meta_single_class_folds": 0,
        "canonical_net_mean": float("nan"), "bh_mean": float("nan"),
        "prob_band_net_mean": float("nan"),
        "n_entries_eval": 0, "n_kept_eval": 0,
    }
    if results.empty:
        return pd.DataFrame(), pd.DataFrame(), info
    validate_no_lookahead(results, min_embargo=EMBARGO, index=prep.index)
    if len(sink) != len(results):
        raise RuntimeError(f"{ticker}: recorded {len(sink)} folds for {len(results)} results")
    n_folds = int(len(results))
    info["n_folds_total"] = n_folds

    # ---- shared OOF pass bookkeeping + canonical reproduction
    oof_start = TRAIN_SIZE + EMBARGO
    proba_full = np.full(len(prep), np.nan, dtype=float)
    can_nets: list[float] = []
    bh_all: list[float] = []
    pb_nets: list[float] = []
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = oof_start + i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        close = test_df["close"].to_numpy(dtype=float)
        p = np.asarray(sink[i]["proba"], dtype=float)
        proba_full[test_pos : test_pos + len(p)] = p
        can_nets.append(canonical_fold_net(np.asarray(sink[i]["preds"]), close, cost_per_side)["net"])
        bh_all.append(buy_and_hold(close))
        pb_nets.append(evaluate_positions(prob_band_positions(p), close, cost_per_side)["net"])
    info["canonical_net_mean"] = float(np.mean(can_nets))
    info["bh_mean"] = float(np.mean(bh_all))
    info["prob_band_net_mean"] = float(np.mean(pb_nets))

    # ---- meta dataset over the OOF region (price context keeps full history)
    price_cols = [c for c in ("open", "close") if c in prep.columns]
    prices_meta = prep[price_cols].reset_index(drop=True)
    dataset = build_meta_dataset(
        proba_full, prices_meta, horizon=HORIZON, threshold=THRESHOLD, cost=cost_per_side,
    )
    oof_end = oof_start + n_folds * TEST_SIZE
    dataset = dataset[(dataset.index >= oof_start) & (dataset.index < oof_end)].copy()
    dataset["fold"] = ((dataset.index - oof_start) // TEST_SIZE).astype(int)

    fold_rows: list[dict[str, Any]] = []
    entry_rows: list[dict[str, Any]] = []
    for k in range(n_folds):
        test_start = oof_start + k * STEP_SIZE
        test = dataset[dataset["fold"] == k]
        pool = dataset[dataset.index <= test_start - HORIZON - 1]
        if test.empty:
            info["n_skipped_empty"] += 1
            continue
        if len(pool) < min_meta_n:
            info["n_skipped_pool"] += 1
            continue
        info["n_eval"] += 1
        info["pool_min"] = len(pool) if info["pool_min"] is None else min(info["pool_min"], len(pool))
        info["pool_max"] = len(pool) if info["pool_max"] is None else max(info["pool_max"], len(pool))

        meta = MetaLabelModel(random_state=seed).fit(pool[list(FEATURE_COLS)], pool[LABEL_COL])
        if meta._pipeline is None:  # single-class / empty pool fallback (constant)
            info["meta_single_class_folds"] += 1
        p_meta = meta.predict_proba(test[list(FEATURE_COLS)])
        sizes = meta.size_multiplier(p_meta, min_edge=MIN_EDGE)
        kept = sizes > 0

        net = test[RETURN_COL].to_numpy(dtype=float)
        row: dict[str, Any] = {
            "ticker": ticker, "fold": k, "pool_n": int(len(pool)),
            "n_entries": int(len(test)), "n_kept": int(kept.sum()),
            "n_dropped": int((~kept).sum()),
            "net_all": float(net.sum()),
            "net_filtered": float(net[kept].sum()),
            "net_sized": float((net * sizes).sum()),
            "hit_all": float((net > 0).mean()),
            "hit_kept": float((net[kept] > 0).mean()) if kept.any() else float("nan"),
            "hit_dropped": float((net[~kept] > 0).mean()) if (~kept).any() else float("nan"),
            "kept_frac": float(kept.mean()),
            "size_mean": float(sizes.mean()),
        }
        fold_rows.append(row)
        info["n_entries_eval"] += int(len(test))
        info["n_kept_eval"] += int(kept.sum())
        for j in range(len(test)):
            entry_rows.append({
                "ticker": ticker, "fold": k,
                "net": float(net[j]), "kept": bool(kept[j]),
                "size": float(sizes[j]), "p_meta": float(p_meta[j]),
            })

    return pd.DataFrame(fold_rows), pd.DataFrame(entry_rows), info


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------

def stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "max": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "min": float(arr.min()), "max": float(arr.max()), "n": int(len(arr)),
    }


def paired_t(delta: Any) -> float:
    s = stats(delta)
    if s["n"] < 2 or not np.isfinite(s["std"]) or s["std"] <= 0:
        return float("nan")
    return float(s["mean"] / (s["std"] / np.sqrt(s["n"])))


def fmt(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def build_report(
    *,
    fold_df: pd.DataFrame,
    entry_df: pd.DataFrame,
    infos: list[dict[str, Any]],
    notes: list[str],
    runtime_s: float,
    args: argparse.Namespace,
    tickers_run: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Meta-labeling A/B on canonical walk-forward OOF probabilities")
    lines.append("")
    lines.append(
        "> **Real data** from `data/interim/features_*_ml_ready.csv`, one shared OOF "
        "probability pass per ticker on the canonical folds (train=500, test=63, "
        "step=63, embargo=5, `RandomForestClassifier(100, class_weight='balanced')` "
        "per fold, seed=42). Meta-models are fit **nestedly** on resolved prior-OOF "
        "entries only (protocol below) — no test-fold leakage. Experiment only: no "
        "production code was changed."
    )
    lines.append("")
    lines.append("## Question and pre-stated bar")
    lines.append("")
    lines.append(
        "Does meta-labeling improve net profitability over taking *every* primary "
        f"entry (`proba >= {THRESHOLD:.2f}`)? Bar, stated before the run: mean net "
        f"delta per fold **>= +{BAR_DELTA * 10000:.0f} bps** AND paired t **>= {BAR_T:.0f}** "
        f"AND **>= {BAR_POSITIVE_TICKERS}/7** tickers with positive mean delta."
    )
    lines.append("")
    lines.append("## Protocol (exact)")
    lines.append("")
    lines.append(
        f"- **Primary signal**: recorded OOF RF probability; entry event when "
        f"`proba >= {THRESHOLD:.2f}`. Net return per entry from "
        f"`build_meta_dataset` (entry at next open, exit at close t+{HORIZON}, "
        f"{cost_per_side_bps(args):.0f} bps/side charged round trip)."
    )
    lines.append(
        f"- **Meta features**: `{', '.join(FEATURE_COLS)}` (context known at entry time). "
        f"**Label**: 1 if the entry's net 5d return > 0."
    )
    lines.append(
        f"- **Nested scheme**: for test fold *k* (starts at row `{TRAIN_SIZE + EMBARGO}+63k`), "
        f"the meta-model is fit only on the expanding pool of entries from folds < *k* whose "
        f"labels are resolved before the fold starts (`t <= test_start - {HORIZON} - 1`, "
        f"purging the last {HORIZON} rows). Folds are evaluated only when the pool has "
        f">= {MIN_META_N} entries; earlier folds are excluded from **all** variants so "
        "comparisons are paired. Folds with zero primary entries are excluded."
    )
    lines.append(
        "- **Why not in-sample train predictions**: predicting the fold's own 500-row train "
        "window with the fold model gives optimistic probabilities and a meta train/test "
        "distribution mismatch. The expanding prior-OOF pool uses only out-of-sample "
        "predictions with realized labels."
    )
    lines.append(
        f"- **Variants per fold** (each entry = 1 unit; net already net of costs): `all` = every "
        f"entry at size 1; `filtered` = entries with `size_multiplier(p_meta, min_edge={MIN_EDGE}) > 0` "
        f"at size 1; `sized` = `net * size_multiplier(...)` with size in {{0, 0.5, 1}}."
    )
    lines.append("")
    lines.append(
        "Caveat: entries can overlap (consecutive signals hold the same 5 days), so a fold's "
        "`net` is a per-entry proxy sum, not a capital-constrained portfolio. All variants share "
        "the same entries, so the paired delta is still an honest A/B; exposure columns make "
        "the capital difference visible."
    )
    lines.append("")

    # ---- reproduction check
    lines.append("## Reproduction check of the shared OOF pass")
    lines.append("")
    lines.append(
        "| ticker | folds | canonical net mean (this run) | published | diff | "
        "B&H mean (this run) | published | prob-band 0.60/0.40 net mean (reference) |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    diffs: list[float] = []
    for inf in infos:
        t = inf["ticker"]
        pub_net = PUBLISHED_CANONICAL_NET_MEAN.get(t, float("nan"))
        pub_bh = PUBLISHED_CANONICAL_BH_MEAN.get(t, float("nan"))
        diff = inf["canonical_net_mean"] - pub_net if np.isfinite(pub_net) else float("nan")
        if np.isfinite(diff):
            diffs.append(abs(diff))
        lines.append(
            f"| {t} | {inf['n_folds_total']} | {fmt(inf['canonical_net_mean'])} | {fmt(pub_net)} "
            f"| {fmt(diff)} | {fmt(inf['bh_mean'])} | {fmt(pub_bh)} | {fmt(inf['prob_band_net_mean'])} |"
        )
    max_diff = max(diffs, default=float("nan"))
    lines.append("")
    if args.max_folds is None:
        lines.append(
            f"Max |diff| on canonical net mean across tickers: {fmt(max_diff)}. Near zero confirms "
            "this OOF pass uses the same folds/model as `reports/walk_forward_canonical.md`."
        )
    else:
        lines.append(
            f"Max |diff| on canonical net mean: {fmt(max_diff)} (partial run, max_folds="
            f"{args.max_folds}: published means cover all folds, so a nonzero diff is expected)."
        )
    lines.append("")

    if fold_df.empty:
        lines.append("## Result")
        lines.append("")
        lines.append(
            f"**NO EVALUATED FOLDS**: no fold reached the minimum meta pool "
            f"(>= {MIN_META_N} resolved prior-OOF entries). Nothing is claimed."
        )
        lines.append("")
        lines.append("## Execution notes")
        lines.append("")
        for n in notes:
            lines.append(f"- {n}")
        lines.append(f"- Runtime: {runtime_s:.1f}s.")
        return "\n".join(lines)

    # ---- per-ticker aggregation
    def ticker_metrics(t: str) -> dict[str, Any]:
        sub = fold_df[fold_df["ticker"] == t]
        e = entry_df[entry_df["ticker"] == t]
        out: dict[str, Any] = {"ticker": t, "n_folds": int(len(sub))}
        for col in ("net_all", "net_filtered", "net_sized"):
            out[col] = float(sub[col].mean()) if len(sub) else float("nan")
        out["d_filtered"] = float((sub["net_filtered"] - sub["net_all"]).mean())
        out["d_sized"] = float((sub["net_sized"] - sub["net_all"]).mean())
        out["t_filtered"] = paired_t(sub["net_filtered"] - sub["net_all"])
        out["t_sized"] = paired_t(sub["net_sized"] - sub["net_all"])
        out["entries_per_fold"] = float(sub["n_entries"].mean())
        out["kept_per_fold"] = float(sub["n_kept"].mean())
        out["kept_pct"] = float(e["kept"].mean()) if len(e) else float("nan")
        out["size_mean"] = float(e["size"].mean()) if len(e) else float("nan")
        for grp, mask in (("all", np.ones(len(e), dtype=bool)),
                          ("kept", e["kept"].to_numpy() if len(e) else []),
                          ("dropped", ~e["kept"].to_numpy() if len(e) else [])):
            g = e[mask] if len(e) else e
            out[f"hit_{grp}"] = float((g["net"] > 0).mean()) if len(g) else float("nan")
            out[f"n_{grp}"] = int(len(g))
        return out

    rows = [ticker_metrics(t) for t in tickers_run]

    lines.append("## Headline (per ticker, evaluated folds)")
    lines.append("")
    lines.append(
        "| ticker | folds | entries/fold | kept/fold | kept % | mean size | hit all | hit kept | hit dropped "
        "| Δ filtered | Δ sized | t filtered | t sized |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        lines.append(
            f"| {r['ticker']} | {r['n_folds']} | {fmt(r['entries_per_fold'], 1)} | {fmt(r['kept_per_fold'], 1)} "
            f"| {fmt(r['kept_pct'], 3)} | {fmt(r['size_mean'], 3)} | {fmt(r['hit_all'])} | {fmt(r['hit_kept'])} "
            f"| {fmt(r['hit_dropped'])} | {fmt(r['d_filtered'])} | {fmt(r['d_sized'])} "
            f"| {fmt(r['t_filtered'], 2)} | {fmt(r['t_sized'], 2)} |"
        )
    lines.append("")
    lines.append(
        "Nets are per-fold sums of the entries' net 5d returns (1 unit per entry; costs included). "
        "Δ = variant − all on identical folds; t = mean/(std/sqrt(n)) of the per-fold deltas."
    )
    lines.append("")
    lines.append("## Net per fold by ticker and variant (mean / std / worst fold)")
    lines.append("")
    lines.append("| ticker | all mean | all std | all worst | filtered mean | filtered std | filtered worst | sized mean | sized std | sized worst |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for t in tickers_run:
        sub = fold_df[fold_df["ticker"] == t]
        cells = [t]
        for col in ("net_all", "net_filtered", "net_sized"):
            s = stats(sub[col])
            cells += [fmt(s["mean"]), fmt(s["std"]), fmt(s["min"])]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")

    # ---- pooled
    lines.append("## Pooled across all evaluated folds")
    lines.append("")
    lines.append("| variant | mean net/fold | std | worst fold | total net | mean Δ vs all | paired t | n folds |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for name, col in (("all", "net_all"), ("filtered", "net_filtered"), ("sized", "net_sized")):
        s = stats(fold_df[col])
        if name == "all":
            d_mean, t_stat = 0.0, float("nan")
        else:
            delta = fold_df[col] - fold_df["net_all"]
            d_mean, t_stat = float(delta.mean()), paired_t(delta)
        lines.append(
            f"| {name} | {fmt(s['mean'])} | {fmt(s['std'])} | {fmt(s['min'])} "
            f"| {fmt(float(fold_df[col].sum()))} | {fmt(d_mean)} | {fmt(t_stat, 2)} | {s['n']} |"
        )
    lines.append("")

    # ---- kept vs dropped
    lines.append("## Kept vs dropped entries (meta decision, pooled over evaluated folds)")
    lines.append("")
    lines.append("| ticker | kept n | kept hit | kept mean net | dropped n | dropped hit | dropped mean net | all hit |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in rows:
        e = entry_df[entry_df["ticker"] == r["ticker"]]
        k = e[e["kept"]]
        d = e[~e["kept"]]
        lines.append(
            f"| {r['ticker']} | {len(k)} | {fmt((k['net'] > 0).mean() if len(k) else float('nan'))} "
            f"| {fmt(k['net'].mean() if len(k) else float('nan'))} "
            f"| {len(d)} | {fmt((d['net'] > 0).mean() if len(d) else float('nan'))} "
            f"| {fmt(d['net'].mean() if len(d) else float('nan'))} "
            f"| {fmt((e['net'] > 0).mean() if len(e) else float('nan'))} |"
        )
    k_all = entry_df[entry_df["kept"]]
    d_all = entry_df[~entry_df["kept"]]
    lines.append(
        f"| **pooled** | {len(k_all)} | {fmt((k_all['net'] > 0).mean() if len(k_all) else float('nan'))} "
        f"| {fmt(k_all['net'].mean() if len(k_all) else float('nan'))} "
        f"| {len(d_all)} | {fmt((d_all['net'] > 0).mean() if len(d_all) else float('nan'))} "
        f"| {fmt(d_all['net'].mean() if len(d_all) else float('nan'))} "
        f"| {fmt((entry_df['net'] > 0).mean())} |"
    )
    lines.append("")

    # ---- verdict
    lines.append("## Verdict vs the pre-stated bar (computed)")
    lines.append("")
    lines.append("| variant | mean Δ/fold | ≥ +50 bps | paired t | ≥ 2 | tickers Δ>0 | ≥ 4/7 | verdict |")
    lines.append("|---|---|---|---|---|---|---|---|")
    any_pass = False
    for name, col in (("filtered", "net_filtered"), ("sized", "net_sized")):
        delta = fold_df[col] - fold_df["net_all"]
        d_mean, t_stat = float(delta.mean()), paired_t(delta)
        pos = sum(1 for r in rows if r[f"d_{name}"] > 0)
        c1 = d_mean >= BAR_DELTA
        c2 = bool(np.isfinite(t_stat) and t_stat >= BAR_T)
        c3 = pos >= BAR_POSITIVE_TICKERS
        passed = c1 and c2 and c3
        any_pass = any_pass or passed
        lines.append(
            f"| {name} | {fmt(d_mean)} | {'yes' if c1 else 'no'} | {fmt(t_stat, 2)} "
            f"| {'yes' if c2 else 'no'} | {pos}/{len(rows)} | {'yes' if c3 else 'no'} "
            f"| **{'PASS' if passed else 'FAIL'}** |"
        )
    lines.append("")
    if any_pass:
        lines.append(
            "- At least one variant clears the bar on this data. Before promoting anything: the "
            "primary signal itself is weak (canonical net < B&H), so a filter pass mostly means it "
            "drops/shrinks losing trades on this sample — check kept-vs-dropped hit rates, "
            "exposure and worst-fold stability, and remember the 5d labels overlap."
        )
    else:
        lines.append(
            "- **Neither variant clears the bar.** On this evidence meta-labeling does not improve "
            "net profitability enough to justify itself: it cannot create edge from a weak primary, "
            "it can only drop or shrink trades. The filter's ranking value (kept vs dropped hit "
            "rates) is reported above; if kept hit rate is not clearly above dropped, the meta-model "
            "is not finding anything the primary did not already encode."
        )
    lines.append("")

    # ---- execution notes
    lines.append("## Execution notes")
    lines.append("")
    for n in notes:
        lines.append(f"- {n}")
    for inf in infos:
        t = inf["ticker"]
        lines.append(
            f"- {t}: {inf['n_folds_total']} folds in the OOF pass, {inf['n_eval']} evaluated "
            f"({inf['n_skipped_pool']} skipped for pool<{MIN_META_N}, {inf['n_skipped_empty']} with no entries); "
            f"pool at evaluated folds: {inf['pool_min'] if inf['pool_min'] is not None else '—'}…"
            f"{inf['pool_max'] if inf['pool_max'] is not None else '—'} entries; "
            f"meta constant fallback on {inf['meta_single_class_folds']} fold(s); "
            f"evaluated entries: {inf['n_entries_eval']} (kept {inf['n_kept_eval']})."
        )
    lines.append(
        f"- Runtime: {runtime_s:.1f}s (one OOF pass per ticker; meta fits are cheap on top). "
        f"n_estimators={args.n_estimators}, seed={args.seed}, max_folds={args.max_folds}, "
        f"min_meta_n={args.min_meta_n}, cost/side={args.cost_per_side:.4f}."
    )
    lines.append(
        "- Limits: per-entry proxy returns (overlapping 5d holds, unconstrained capital); the "
        "meta-model sees only prior folds, so early folds have small pools by construction; "
        "the 7-ticker sample is small for a 3-condition bar."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/meta_label_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def cost_per_side_bps(args: argparse.Namespace) -> float:
    return float(args.cost_per_side) * 10000.0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Meta-labeling A/B inside canonical walk-forward OOF probabilities (experiment)."
    )
    parser.add_argument("--tickers", nargs="*", default=None)
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cost-per-side", type=float, default=COST_PER_SIDE)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--max-folds", type=int, default=None)
    parser.add_argument("--min-meta-n", type=int, default=MIN_META_N)
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    notes: list[str] = []
    files = {
        p.stem.removeprefix("features_").removesuffix("_ml_ready"): p
        for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))
    }
    if args.tickers:
        files = {t.upper(): files[t.upper()] for t in args.tickers if t.upper() in files}
    if not files:
        report = (
            "# Meta-labeling A/B on canonical walk-forward OOF probabilities\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing fabricated).\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data in {args.interim_dir}; report written to {args.output}")
        return 0

    frames: dict[str, tuple[pd.DataFrame, list[str]]] = {}
    for ticker, path in sorted(files.items()):
        df = pd.read_csv(path, parse_dates=["timestamp"])
        cols = available_feature_cols(df)
        if not cols:
            notes.append(f"{ticker}: skipped (no known feature columns in {path.name}).")
            continue
        for col in ("timestamp", "close", "target"):
            if col not in df.columns:
                raise ValueError(f"{path}: missing required column {col!r}")
        frames[ticker] = (df, cols)
        notes.append(f"{ticker}: {path.name}, {len(cols)} features.")

    fold_parts: list[pd.DataFrame] = []
    entry_parts: list[pd.DataFrame] = []
    infos: list[dict[str, Any]] = []
    for ticker in sorted(frames):
        df, cols = frames[ticker]
        folds, entries, info = run_ticker(
            df, cols, ticker=ticker, cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators, seed=args.seed,
            max_folds=args.max_folds, min_meta_n=args.min_meta_n,
        )
        infos.append(info)
        if not folds.empty:
            fold_parts.append(folds)
        if not entries.empty:
            entry_parts.append(entries)
        notes.append(f"{ticker}: {info['n_folds_total']} folds, {info['n_eval']} evaluated after nested-pool eligibility.")

    fold_df = pd.concat(fold_parts, ignore_index=True) if fold_parts else pd.DataFrame()
    entry_df = pd.concat(entry_parts, ignore_index=True) if entry_parts else pd.DataFrame()

    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        fold_df=fold_df, entry_df=entry_df, infos=infos, notes=notes,
        runtime_s=runtime_s, args=args, tickers_run=sorted(frames),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    print(f"tickers={sorted(frames)} eval_folds={len(fold_df)} entries={len(entry_df)} runtime={runtime_s:.1f}s")
    if not fold_df.empty:
        for name, col in (("all", "net_all"), ("filtered", "net_filtered"), ("sized", "net_sized")):
            print(f"{name}: mean net/fold={fold_df[col].mean():.4f}")
        for name, col in (("filtered", "net_filtered"), ("sized", "net_sized")):
            delta = fold_df[col] - fold_df["net_all"]
            print(f"{name}: mean delta={delta.mean():.4f} t={paired_t(delta):.2f}")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
