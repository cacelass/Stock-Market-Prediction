"""RRQR x top-k allocation combo A/B: do the two weak positives compound? (EXPERIMENT ONLY).

Prior evidence, both weak:
- RRQR pooled panel A/B: +0.0096 pooled AUC (t=+1.99) but NET -0.77%/fold
  (t=-1.48) under the canonical 0.60/0.40 long/cash band.
- top-k allocation A/B: top2_weekly net 0.0860 vs B&H EW 0.0940, random-control
  p=0.070, worst fold -0.4659 vs B&H -0.2321.

This experiment crosses the two on the SAME 16 pooled folds as
``rrqr_pooled_profit_ab.py`` (loader, fold geometry and RRQR fit imported
read-only, so the fold dates are identical):

- model: pooled RF baseline (36 contract cols) vs pooled RF +RRQR
  (train-only ``RRQRFactors`` fit per fold, frozen transform).
- allocation, per fold on the 63 test dates x 7 tickers probability matrix:
  (a) ``band``: per-ticker 0.60/0.40 hysteresis long/cash, 1/7 capital each
      (the reference decision layer of the RRQR net experiment);
  (b) ``top2_eq``: top-2 by probability, weekly re-rank, equal 1/2 each
      (``TopKAllocator`` read-only import, the prior top-k winner);
  (c) ``top2_iv``: same top-2 weekly selection, weights inside the selected
      names proportional to 1/vol (risk-parity-ish);
  (d) ``rp7``: all 7 names always invested, weights proportional to 1/vol,
      weekly rebalance.

Vol is TRAIN-ONLY: rolling 20-day std of daily returns over the fold's 500
train dates, last value, frozen for the whole 63-day test window - the
allocation never sees a test price when sizing. Implemented locally because
``TopKAllocator`` only ships the equal scheme (module left untouched).

Accounting (same convention as both prior experiments): target weights decided
at close t earn the t -> t+1 close-to-close return; every target change costs
15 bps/side x |dw|; each fold starts flat (w_{-1}=0); the last test day is not
scored and there is no fold-end liquidation. Net per fold is the arithmetic sum
of daily net returns; compounded net is used only for the paired comparison
against B&H.

Reads production/research modules read-only; writes only its markdown report.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RESEARCH_DIR = ROOT / "docs" / "research"
for _path in (ROOT, RESEARCH_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from inversion.features.factor_rrqr import RRQRFactors  # noqa: E402
from inversion.trading.topk_strategy import TopKAllocator  # noqa: E402
from panel_features_ab import (  # noqa: E402
    build_fold_specs,
    load_pooled_panel,
    rrqr_pooled_features,
    safe_auc,
)
from rrqr_pooled_profit_ab import (  # noqa: E402
    COST_PER_SIDE,
    EMBARGO_DAYS,
    EMBEDDING_COMPONENTS,
    EMBEDDING_WINDOW,
    ENTER,
    EXIT,
    INTERIM_DIR,
    MAX_FOLDS,
    TEST_DAYS,
    TRAIN_DAYS,
    fit_predict_proba,
    load_close_panel,
    paired_stats,
    prob_band_positions,
)

OUTPUT = RESEARCH_DIR / "rrqr_topk_combo_ab_report.md"

MODELS = ("base", "rrqr")
ALLOCS = ("band", "top2_eq", "top2_iv", "rp7")
ARM_ORDER: tuple[tuple[str, str], ...] = tuple((m, a) for m in MODELS for a in ALLOCS)
ARM_LABEL = {
    ("base", "band"): "(a) band long/cash",
    ("base", "top2_eq"): "(b) top2 weekly equal",
    ("base", "top2_iv"): "(c) top2 weekly inv-vol",
    ("base", "rp7"): "(d) full risk-parity (7)",
    ("rrqr", "band"): "(a) band long/cash",
    ("rrqr", "top2_eq"): "(b) top2 weekly equal",
    ("rrqr", "top2_iv"): "(c) top2 weekly inv-vol",
    ("rrqr", "rp7"): "(d) full risk-parity (7)",
}
MODEL_LABEL = {"base": "RF baseline", "rrqr": "RF +RRQR"}
REF_ARM = ("base", "top2_eq")  # best single-factor arm: top2_weekly on the baseline predictor
BAR_DELTA = 0.005  # +50 bps/fold
BAR_T = 2.0
VOL_WINDOW = 20
REBALANCE_EVERY = 5
TOPK = 2


# ---------------------------------------------------------------------------
# Per-fold building blocks
# ---------------------------------------------------------------------------


def pivot_rows(values: np.ndarray, rows: pd.DataFrame, dates: pd.DatetimeIndex, tickers: list[str]) -> pd.DataFrame:
    """(date x ticker) frame from pooled long rows, aligned to the fold dates."""
    frame = pd.DataFrame(
        {
            "timestamp": rows["timestamp"].to_numpy(),
            "ticker": rows["ticker"].to_numpy(),
            "value": np.asarray(values, dtype=float),
        }
    )
    return frame.pivot(index="timestamp", columns="ticker", values="value").reindex(index=dates, columns=tickers)


def train_frozen_vol(wide_returns: pd.DataFrame, train_dates: pd.DatetimeIndex, tickers: list[str]) -> pd.Series:
    """Per-ticker vol from the TRAIN window only: last rolling-20d std, frozen.

    The test window's prices are never touched: the same sigma is used for the
    whole fold. Fallback for a short/NaN train slice is the full-train std.
    """
    train = wide_returns.loc[train_dates, tickers]
    rolling = train.rolling(VOL_WINDOW, min_periods=VOL_WINDOW).std()
    sigma = rolling.iloc[-1].fillna(train.std()).fillna(0.0)
    return sigma.clip(lower=1e-8)


def allocation_weights(alloc: str, proba_frame: pd.DataFrame, inv_vol: pd.Series) -> pd.DataFrame:
    """Target weights for one allocation arm; columns keep proba_frame's order."""
    if alloc == "band":
        out = pd.DataFrame(0.0, index=proba_frame.index, columns=proba_frame.columns)
        for ticker in proba_frame.columns:
            positions = prob_band_positions(proba_frame[ticker].to_numpy(dtype=float), enter=ENTER, exit_=EXIT)
            out[ticker] = positions / float(proba_frame.shape[1])
        return out

    topk = TopKAllocator(k=TOPK, rebalance="weekly", weight_scheme="equal")
    if alloc == "top2_eq":
        return topk.weights(proba_frame)

    inv = inv_vol.reindex(proba_frame.columns).to_numpy(dtype=float)
    if alloc == "top2_iv":
        selected = (topk.weights(proba_frame).to_numpy(dtype=float) > 0).astype(float)
        raw = selected * inv
        denom = raw.sum(axis=1, keepdims=True)
        weights = np.divide(raw, denom, out=np.zeros_like(raw), where=denom > 0)
        return pd.DataFrame(weights, index=proba_frame.index, columns=proba_frame.columns)

    if alloc == "rp7":
        target = inv / inv.sum()
        arr = np.zeros((len(proba_frame), len(proba_frame.columns)), dtype=float)
        current = np.zeros_like(target)
        for t in range(len(arr)):
            if t % REBALANCE_EVERY == 0:  # weekly schedule; frozen vol -> constant target
                current = target
            arr[t] = current
        return pd.DataFrame(arr, index=proba_frame.index, columns=proba_frame.columns)

    raise ValueError(f"unknown allocation {alloc!r}")


def evaluate_weights(weights: pd.DataFrame, close: pd.DataFrame, cost_per_side: float = COST_PER_SIDE) -> dict[str, float]:
    """Gross/net/cost/turnover/exposure of one fold (decision t earns t->t+1)."""
    w = weights.to_numpy(dtype=float)
    px = close.to_numpy(dtype=float)
    if len(w) < 2:
        return {"gross": 0.0, "cost": 0.0, "net": 0.0, "net_comp": 0.0, "turnover": 0.0, "exposure": 0.0, "trades": 0}
    returns = px[1:] / px[:-1] - 1.0
    w_dec = w[:-1]
    prev = np.vstack([np.zeros((1, w.shape[1])), w_dec[:-1]])
    d_w = w_dec - prev
    gross_d = (w_dec * returns).sum(axis=1)
    cost_d = np.abs(d_w).sum(axis=1) * float(cost_per_side)
    net_d = gross_d - cost_d
    return {
        "gross": float(gross_d.sum()),
        "cost": float(cost_d.sum()),
        "net": float(net_d.sum()),
        "net_comp": float(np.prod(1.0 + net_d) - 1.0),
        "turnover": float(np.abs(d_w).sum()),
        "exposure": float(w_dec.sum(axis=1).mean()),
        "trades": int(np.count_nonzero(np.abs(d_w) > 1e-12)),
    }


def buy_hold_metrics(close: pd.DataFrame) -> dict[str, float]:
    """Equal-weight B&H over the fold window: compounded, arithmetic, no-rebalance."""
    returns = close.to_numpy(dtype=float)
    returns = returns[1:] / returns[:-1] - 1.0
    ew = returns.mean(axis=1)
    return {
        "bh_ew_comp": float(np.prod(1.0 + ew) - 1.0),
        "bh_ew_arith": float(ew.sum()),
        "bh_ew_hold": float((np.prod(1.0 + returns, axis=0) - 1.0).mean()),
    }


# ---------------------------------------------------------------------------
# Main experiment
# ---------------------------------------------------------------------------


def main() -> int:
    started = time.time()
    common, wide_returns, tickers, contract_cols, _emb_cols, inventory, notes = load_pooled_panel(
        INTERIM_DIR, None, EMBEDDING_WINDOW, EMBEDDING_COMPONENTS
    )
    dates = pd.DatetimeIndex(sorted(common["timestamp"].unique()))
    close_panel = load_close_panel(INTERIM_DIR, tickers, dates)
    if close_panel.isna().any().any():
        notes.append("WARNING: NaN close values on common dates; affected folds are skipped in the portfolio evaluation.")

    fold_specs, step_days = build_fold_specs(
        dates,
        train_days=TRAIN_DAYS,
        test_days=TEST_DAYS,
        embargo_days=EMBARGO_DAYS,
        step_days_arg=0,
        max_folds=MAX_FOLDS,
    )
    if not fold_specs:
        raise SystemExit("no folds fit the requested geometry")
    notes.append(
        f"Fold geometry: {len(dates)} common dates, train={TRAIN_DAYS}d embargo={EMBARGO_DAYS}d "
        f"test={TEST_DAYS}d step={step_days}d -> {len(fold_specs)} pooled folds (identical to rrqr_pooled_profit_ab)."
    )

    fold_records: list[dict[str, Any]] = []
    auc_records: list[dict[str, Any]] = []
    sigma_records: list[dict[str, Any]] = []
    consistency_diffs: list[float] = []
    date_series = common["timestamp"]

    for spec in fold_specs:
        fold_id = int(spec["fold_id"])
        train_dates: pd.DatetimeIndex = spec["train_dates"]
        test_dates: pd.DatetimeIndex = spec["test_dates"]
        train_mask = date_series.isin(train_dates).to_numpy()
        test_mask = date_series.isin(test_dates).to_numpy()
        train_pool = common.loc[train_mask].copy()
        test_pool = common.loc[test_mask].copy()
        assert train_pool["timestamp"].max() < test_pool["timestamp"].min()

        # RRQR: fit on the fold's TRAIN wide-returns slice only, frozen transform.
        train_wide = wide_returns.loc[train_dates]
        estimator = RRQRFactors().fit(train_wide.loc[train_wide.notna().all(axis=1)])
        assert estimator.tickers_ == tickers
        needed_dates = train_dates.append(test_dates)
        transformed = estimator.transform(wide_returns.loc[needed_dates])
        tr_extra, _rrqr_cols = rrqr_pooled_features(transformed, train_pool, tickers)
        te_extra, _ = rrqr_pooled_features(transformed, test_pool, tickers)

        y_train = train_pool["target"].to_numpy(dtype=int)
        y_test = test_pool["target"].to_numpy(dtype=int)
        x_train_base = train_pool[contract_cols].to_numpy(dtype=float)
        x_test_base = test_pool[contract_cols].to_numpy(dtype=float)
        arm_features = {
            "base": (x_train_base, x_test_base),
            "rrqr": (
                np.hstack([x_train_base, tr_extra.to_numpy(dtype=float)]),
                np.hstack([x_test_base, te_extra.to_numpy(dtype=float)]),
            ),
        }

        proba_by_model: dict[str, np.ndarray] = {}
        for model_name in MODELS:
            x_train, x_test = arm_features[model_name]
            nonfinite = int((~np.isfinite(x_train)).sum() + (~np.isfinite(x_test)).sum())
            if nonfinite:
                notes.append(f"WARNING fold {fold_id} model {model_name}: {nonfinite} non-finite feature values filled with 0.")
                x_train = np.nan_to_num(x_train, nan=0.0, posinf=0.0, neginf=0.0)
                x_test = np.nan_to_num(x_test, nan=0.0, posinf=0.0, neginf=0.0)
            proba_by_model[model_name] = fit_predict_proba(x_train, y_train, x_test)
            auc_records.append({"fold_id": fold_id, "model": model_name, "auc": safe_auc(y_test, proba_by_model[model_name])})

        close_frame = close_panel.loc[test_dates, tickers]
        if not np.isfinite(close_frame.to_numpy(dtype=float)).all():
            notes.append(f"WARNING fold {fold_id}: non-finite close values; portfolio arms skipped.")
            continue

        proba_frames = {m: pivot_rows(proba_by_model[m], test_pool, test_dates, tickers) for m in MODELS}
        if any(f.isna().any().any() for f in proba_frames.values()):
            notes.append(f"WARNING fold {fold_id}: probability pivot has NaN; rows filled with 0.5.")
            proba_frames = {m: f.fillna(0.5) for m, f in proba_frames.items()}

        sigma = train_frozen_vol(wide_returns, train_dates, tickers)
        sigma_records.append({"fold_id": fold_id, **{t: float(sigma[t]) for t in tickers}})
        inv_vol = 1.0 / sigma

        record: dict[str, Any] = {
            "fold_id": fold_id,
            "test_start": test_dates.min(),
            "test_end": test_dates.max(),
            **buy_hold_metrics(close_frame),
        }
        for model_name in MODELS:
            for alloc in ALLOCS:
                weights = allocation_weights(alloc, proba_frames[model_name], inv_vol)
                for key, value in evaluate_weights(weights, close_frame).items():
                    record[f"{model_name}__{alloc}__{key}"] = value

        # Cross-check the equal top-2 accounting against the read-only allocator.
        equal_alloc = TopKAllocator(k=TOPK, rebalance="weekly", weight_scheme="equal")
        for model_name in MODELS:
            bt = equal_alloc.backtest(close_frame, proba_frames[model_name])
            consistency_diffs.append(abs(float(bt["net_return"]) - record[f"{model_name}__top2_eq__net_comp"]))

        fold_records.append(record)
        print(
            f"fold {fold_id}: test {pd.Timestamp(test_dates.min()).date()}->{pd.Timestamp(test_dates.max()).date()} "
            f"rrqr_rank={estimator.rank_} done",
            flush=True,
        )

    fold_df = pd.DataFrame(fold_records).set_index("fold_id")
    bh_stats = {
        "comp": paired_stats(fold_df["bh_ew_comp"]),
        "arith": paired_stats(fold_df["bh_ew_arith"]),
        "hold": paired_stats(fold_df["bh_ew_hold"]),
    }

    arm_stats: dict[tuple[str, str], dict[str, Any]] = {}
    ref_net = fold_df[f"{REF_ARM[0]}__{REF_ARM[1]}__net"]
    for model_name, alloc in ARM_ORDER:
        key = f"{model_name}__{alloc}"
        net = fold_df[f"{key}__net"]
        comp = fold_df[f"{key}__net_comp"]
        stats = paired_stats(net)
        arm_stats[(model_name, alloc)] = {
            "net": stats,
            "gross_mean": float(fold_df[f"{key}__gross"].mean()),
            "cost_mean": float(fold_df[f"{key}__cost"].mean()),
            "turnover_mean": float(fold_df[f"{key}__turnover"].mean()),
            "exposure_mean": float(fold_df[f"{key}__exposure"].mean()),
            "sharpe": stats["mean"] / stats["std"] if stats["std"] > 0 else float("nan"),
            "vs_ref": paired_stats(net - ref_net),
            "vs_bh": paired_stats(comp - fold_df["bh_ew_comp"]),
        }

    rrqr_effect = {
        alloc: paired_stats(fold_df[f"rrqr__{alloc}__net"] - fold_df[f"base__{alloc}__net"]) for alloc in ALLOCS
    }

    auc_df = pd.DataFrame(auc_records).pivot(index="fold_id", columns="model", values="auc")
    auc_stats = paired_stats(auc_df["rrqr"] - auc_df["base"])
    auc_base_mean = float(auc_df["base"].mean())
    auc_rrqr_mean = float(auc_df["rrqr"].mean())

    bar_pass = {
        arm: bool(arm_stats[arm]["vs_ref"]["mean"] >= BAR_DELTA and arm_stats[arm]["vs_ref"]["t"] >= BAR_T)
        for arm in ARM_ORDER
        if arm[0] == "rrqr"
    }
    passing = [arm for arm, ok in bar_pass.items() if ok]
    best_arm = max(ARM_ORDER, key=lambda arm: arm_stats[arm]["net"]["mean"])
    best_base = max((arm for arm in ARM_ORDER if arm[0] == "base"), key=lambda arm: arm_stats[arm]["net"]["mean"])

    if passing:
        verdict = (
            "candidate only, not promotion: "
            + ", ".join(f"{m}/{a}" for m, a in passing)
            + " clears the pre-stated bar vs the best single-factor arm; it is one grid point on 16 folds, not a validated strategy."
        )
    else:
        verdict = (
            "no combination evidence supports promotion: no RRQR x allocation arm moves net returns by "
            f"the pre-stated bar (+{BAR_DELTA * 10000:.0f} bps/fold and paired t>={BAR_T:.0f}) against the best single-factor arm."
        )

    sigma_df = pd.DataFrame(sigma_records).set_index("fold_id")
    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        tickers=tickers,
        contract_cols=contract_cols,
        inventory=inventory,
        step_days=step_days,
        n_folds=len(fold_df),
        fold_df=fold_df,
        bh_stats=bh_stats,
        arm_stats=arm_stats,
        rrqr_effect=rrqr_effect,
        auc_stats=auc_stats,
        auc_base_mean=auc_base_mean,
        auc_rrqr_mean=auc_rrqr_mean,
        sigma_min=float(sigma_df.to_numpy().min()),
        sigma_max=float(sigma_df.to_numpy().max()),
        consistency_max_diff=float(max(consistency_diffs)) if consistency_diffs else float("nan"),
        bar_pass=bar_pass,
        best_arm=best_arm,
        best_base=best_base,
        verdict=verdict,
        notes=notes,
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(report, encoding="utf-8")

    print(
        f"\nrrqr_topk_combo_ab elapsed={elapsed:.1f}s folds={len(fold_df)} step_days={step_days}\n"
        f"B&H EW comp: mean={bh_stats['comp']['mean']:+.4f} std={bh_stats['comp']['std']:.4f} "
        f"worst={bh_stats['comp']['worst']:+.4f} | arith mean={bh_stats['arith']['mean']:+.4f}\n"
        f"AUC: base={auc_base_mean:.4f} rrqr={auc_rrqr_mean:.4f} dAUC={auc_stats['mean']:+.4f} "
        f"t={auc_stats['t']:+.2f}\n"
    )
    print(f"{'arm':<26}{'net_mean':>10}{'std':>9}{'worst':>9}{'sharpe':>8}{'d_vs_ref':>10}{'t_ref':>8}{'d_vs_bh':>10}{'t_bh':>7}")
    for model_name, alloc in ARM_ORDER:
        s = arm_stats[(model_name, alloc)]
        tag = f"{model_name}/{ARM_LABEL[(model_name, alloc)]}"
        print(
            f"{tag:<26}{s['net']['mean']:>+10.4f}{s['net']['std']:>9.4f}{s['net']['worst']:>+9.4f}{s['sharpe']:>8.3f}"
            f"{s['vs_ref']['mean']:>+10.4f}{s['vs_ref']['t']:>+8.2f}{s['vs_bh']['mean']:>+10.4f}{s['vs_bh']['t']:>+7.2f}"
        )
    print(f"\nVERDICT: {verdict}")
    print(f"report written to {OUTPUT}")
    return 0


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


def _pct(value: Any, signed: bool = False) -> str:
    try:
        number = float(value) * 100.0
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(number):
        return "—"
    return f"{number:+.1f}%" if signed else f"{number:.1f}%"


def _date(value: Any) -> str:
    if value is None:
        return "—"
    ts = pd.Timestamp(value)
    return "—" if pd.isna(ts) else str(ts.date())


def _win_rate(stats: dict[str, float]) -> str:
    n = int(stats.get("n", 0))
    return f"{100.0 * stats.get('positive', 0) / n:.0f}%" if n else "—"


def render_report(
    *,
    elapsed_s: float,
    tickers: list[str],
    contract_cols: list[str],
    inventory: list[dict[str, Any]],
    step_days: int,
    n_folds: int,
    fold_df: pd.DataFrame,
    bh_stats: dict[str, dict[str, float]],
    arm_stats: dict[tuple[str, str], dict[str, Any]],
    rrqr_effect: dict[str, dict[str, float]],
    auc_stats: dict[str, float],
    auc_base_mean: float,
    auc_rrqr_mean: float,
    sigma_min: float,
    sigma_max: float,
    consistency_max_diff: float,
    bar_pass: dict[tuple[str, str], bool],
    best_arm: tuple[str, str],
    best_base: tuple[str, str],
    verdict: str,
    notes: list[str],
) -> str:
    lines: list[str] = []
    add = lines.append
    band_ref = arm_stats[("base", "band")]["net"]["mean"]
    bh_mean = bh_stats["comp"]["mean"]

    add("# RRQR x top-2 / risk-parity allocation combo A/B (experiment only)")
    add("")
    add(
        "> **Experiment only.** Same 16 pooled folds, panel and pooled RF as `rrqr_pooled_profit_ab.py` "
        "(loader/folds/RRQR imported read-only), crossed with four allocation rules. Nothing is wired into "
        "production; the only production-touching imports are read-only."
    )
    add("")
    add("## Headline")
    add("")
    add(f"**Verdict: {verdict}**")
    add("")
    best_combo = max((arm for arm in ARM_ORDER if arm[0] == "rrqr"), key=lambda arm: arm_stats[arm]["net"]["mean"])
    combo_ref = arm_stats[best_combo]["vs_ref"]
    add(
        f"- Best arm overall: `{best_arm[0]}/{best_arm[1]}` at net {_fmt(arm_stats[best_arm]['net']['mean'], signed=True)}/fold; "
        f"best baseline-predictor arm: `{best_base[0]}/{best_base[1]}` at {_fmt(arm_stats[best_base]['net']['mean'], signed=True)}; "
        f"best combination arm: `{best_combo[0]}/{best_combo[1]}` at {_fmt(arm_stats[best_combo]['net']['mean'], signed=True)} "
        f"(Δ vs best single {_fmt(combo_ref['mean'], signed=True)}, t={_fmt(combo_ref['t'], signed=True)})."
    )
    add(
        f"- B&H EW on these folds: mean {_fmt(bh_mean)} (std {_fmt(bh_stats['comp']['std'])}, worst "
        f"{_fmt(bh_stats['comp']['worst'], signed=True)}); the prior 39-fold report span was 0.0940/0.1565/-0.2321."
    )
    add(
        f"- Pre-stated bar for \"moves net returns\": Δnet >= +0.005/fold AND paired t >= 2 vs the best "
        f"single-factor arm (`top2_weekly` on the baseline predictor). Arms clearing it: "
        f"{', '.join(f'`{m}/{a}`' for m, a in bar_pass if bar_pass[(m, a)]) if any(bar_pass.values()) else 'none'}."
    )
    add("")
    add("## B&H reference (recomputed on these folds)")
    add("")
    add("| benchmark | mean | std | worst fold |")
    add("|---|---|---|---|")
    add(
        f"| B&H EW compounded (daily rebalanced) | {_fmt(bh_stats['comp']['mean'])} | "
        f"{_fmt(bh_stats['comp']['std'])} | {_fmt(bh_stats['comp']['worst'], signed=True)} |"
    )
    add(f"| B&H EW arithmetic | {_fmt(bh_stats['arith']['mean'])} | {_fmt(bh_stats['arith']['std'])} | {_fmt(bh_stats['arith']['worst'], signed=True)} |")
    add(
        f"| B&H EW no-rebalance (equal initial capital) | {_fmt(bh_stats['hold']['mean'])} | "
        f"{_fmt(bh_stats['hold']['std'])} | {_fmt(bh_stats['hold']['worst'], signed=True)} |"
    )
    add("| _prior 39-fold report span (for scale only)_ | _0.0940_ | _0.1565_ | _-0.2321_ |")
    add("")
    add(
        f"Folds are the 16 non-overlapping 63-day test windows of the RRQR pooled experiment "
        f"({_date(fold_df['test_start'].min())} → {_date(fold_df['test_end'].max())}), so B&H differs from the "
        "prior 39 contiguous-fold span; this run's own B&H is the reference used everywhere below."
    )
    add("")
    add("## 8-arm grid (2 models x 4 allocations, paired folds)")
    add("")
    add(
        "Net per fold is a decimal sum of daily net returns (×100 = %); 0.005 = 50 bps. Sharpe proxy = "
        "mean/std across folds (not annualized; ×2 is the naive quarterly-to-annual scaling). Gap vs B&H = "
        "arm net mean − B&H EW compounded mean. Gap closed = (arm − band baseline) / (B&H − band baseline). "
        "The (d) rows are identical across models by construction: risk parity ignores the probability ranking."
    )
    add("")
    add(
        "| model | allocation | net mean/fold | net std | worst fold | Sharpe proxy | gross mean | cost mean "
        "| turnover/fold | exposure | gap vs B&H | gap closed |"
    )
    add("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for model_name, alloc in ARM_ORDER:
        s = arm_stats[(model_name, alloc)]
        gap = s["net"]["mean"] - bh_mean
        denom = bh_mean - band_ref
        closed = (s["net"]["mean"] - band_ref) / denom if abs(denom) > 1e-12 else float("nan")
        add(
            f"| {MODEL_LABEL[model_name]} | {ARM_LABEL[(model_name, alloc)]} | {_fmt(s['net']['mean'], signed=True)} "
            f"| {_fmt(s['net']['std'])} | {_fmt(s['net']['worst'], signed=True)} | {s['sharpe']:.3f} "
            f"| {_fmt(s['gross_mean'], signed=True)} | {_fmt(s['cost_mean'])} | {s['turnover_mean']:.2f} "
            f"| {_pct(s['exposure_mean'])} | {_fmt(gap, signed=True)} | {_pct(closed, signed=True)} |"
        )
    add("")
    add("## Paired comparisons")
    add("")
    add(
        "Δ vs best single-factor arm = `top2_eq` on the baseline predictor (arithmetic net, identical "
        "accounting). Δ vs B&H = compounded arm net − compounded B&H EW per fold. Win% = folds with Δ>0. "
        "The bar column applies the pre-stated rule (+50 bps and t>=2) vs the best single-factor arm."
    )
    add("")
    add("| model | allocation | Δ vs best single (mean±std) | t | win% | Δ vs B&H (mean±std) | t | win% | bar |")
    add("|---|---|---|---:|---:|---|---:|---:|---|")
    for model_name, alloc in ARM_ORDER:
        s = arm_stats[(model_name, alloc)]
        d_ref = s["vs_ref"]
        d_bh = s["vs_bh"]
        bar = "—"
        if (model_name, alloc) in bar_pass:
            bar = "PASS" if bar_pass[(model_name, alloc)] else "fail"
        add(
            f"| {MODEL_LABEL[model_name]} | {ARM_LABEL[(model_name, alloc)]} "
            f"| {_fmt(d_ref['mean'], signed=True)}±{_fmt(d_ref['std'])} | {_fmt(d_ref['t'], signed=True)} | {_win_rate(d_ref)} "
            f"| {_fmt(d_bh['mean'], signed=True)}±{_fmt(d_bh['std'])} | {_fmt(d_bh['t'], signed=True)} | {_win_rate(d_bh)} | {bar} |"
        )
    add("")
    add("## Does RRQR help inside each allocation? (paired RRQR − baseline)")
    add("")
    add("The (d) delta is exactly zero by construction (risk parity ignores the probabilities).")
    add("| allocation | base net mean | +RRQR net mean | Δ mean±std | t | worst Δfold |")
    add("|---|---:|---:|---|---:|---:|")
    for alloc in ALLOCS:
        d = rrqr_effect[alloc]
        add(
            f"| {ARM_LABEL[('base', alloc)]} | {_fmt(arm_stats[('base', alloc)]['net']['mean'], signed=True)} "
            f"| {_fmt(arm_stats[('rrqr', alloc)]['net']['mean'], signed=True)} "
            f"| {_fmt(d['mean'], signed=True)}±{_fmt(d['std'])} | {_fmt(d['t'], signed=True)} | {_fmt(d['worst'], signed=True)} |"
        )
    add("")
    add("## AUC reproduction (same folds as the RRQR experiments)")
    add("")
    add(
        f"Pooled AUC mean/fold: baseline {_fmt(auc_base_mean)}, +RRQR {_fmt(auc_rrqr_mean)}, "
        f"Δ {_fmt(auc_stats['mean'], signed=True)}±{_fmt(auc_stats['std'])} (t={_fmt(auc_stats['t'], signed=True)}, "
        f"worst fold {_fmt(auc_stats['worst'], signed=True)}). The prior pooled run reported +0.0096±0.0192 (t=+1.99)."
    )
    add("")
    add("## Methodology")
    add("")
    add(
        f"- Panel: `data/interim/features_<TICKER>_ml_ready.csv`, {len(tickers)} tickers ({', '.join(tickers)}), "
        f"timestamp-aligned on the intersection, complete dates, common-valid rows (same loader as "
        f"`panel_features_ab.py`). Contract cols ({len(contract_cols)}): {', '.join(contract_cols)}."
    )
    add(
        f"- Folds: identical date splits to `rrqr_pooled_profit_ab.py` (`build_fold_specs`): rolling by date, "
        f"train={TRAIN_DAYS}d, embargo={EMBARGO_DAYS}d, test={TEST_DAYS}d, step={step_days}d, max {MAX_FOLDS} → "
        f"{n_folds} paired folds. Each fold is a 63-date x 7-ticker test window."
    )
    add(
        "- Models: pooled `RandomForestClassifier(n_estimators=100, class_weight='balanced', random_state=42, "
        "n_jobs=-1)`. **baseline** = 36 contract cols; **+RRQR** = contract + `rrqr_factor_0`, `rrqr_common`, "
        "`rrqr_residual` from an `RRQRFactors` fit on the fold's train wide-returns slice only, frozen and "
        "transformed on train+test dates."
    )
    add(
        "- Allocation (a) `band`: per-ticker hysteresis long/cash (enter p ≥ "
        f"{ENTER:.2f}, exit p ≤ {EXIT:.2f}), 1/7 capital each, state starts flat; (b) `top2_eq`: rank by "
        "probability, re-rank every 5 trading days, hold the top 2 equal-weighted (`TopKAllocator` read-only); "
        "(c) `top2_iv`: same weekly top-2 selection, weights inside the selection ∝ 1/σ; (d) `rp7`: all 7 "
        "names, weights ∝ 1/σ, weekly schedule."
    )
    add(
        f"- σ (inverse-vol input) is TRAIN-ONLY and frozen: rolling {VOL_WINDOW}-day std of daily returns over "
        f"the fold's {TRAIN_DAYS} train dates, last value; the 63 test dates never enter the estimate. "
        f"Range across folds/tickers: {sigma_min:.4f} → {sigma_max:.4f}. With a frozen σ the weekly rebalance of "
        "`rp7` is a single entry rebalance (target constant); the schedule is still applied literally."
    )
    add(
        f"- Accounting: target weights at close t earn the t→t+1 close-to-close return; cost = "
        f"{COST_PER_SIDE * 10000:.0f} bps/side × Σ|Δw| on every target change; w_(−1)=0 at fold start; the last "
        "test day is not scored and there is no fold-end liquidation. Net/fold = arithmetic daily sum; "
        "compounded net only for the B&H paired test."
    )
    add(
        f"- Consistency check: the equal top-2 arm's compounded net matches `TopKAllocator.backtest` on every "
        f"fold/model (max |diff| = {consistency_max_diff:.2e})."
    )
    add(
        "- t-stats are paired across 16 folds (`mean / (std(ddof=1)/sqrt(n))`): a descriptive summary with 16 "
        "folds and 8 arms, not a multiple-testing-corrected claim."
    )
    add("")
    add("## Per-fold appendix (selected arms)")
    add("")
    add("| fold | test span | B&H comp | band base | top2_eq base | top2_eq +RRQR | rp7 +RRQR |")
    add("|---|---|---|---|---|---|---|")
    for fold_id, row in fold_df.iterrows():
        add(
            f"| {int(fold_id)} | {_date(row['test_start'])} → {_date(row['test_end'])} | {_fmt(row['bh_ew_comp'], signed=True)} "
            f"| {_fmt(row['base__band__net'], signed=True)} | {_fmt(row['base__top2_eq__net'], signed=True)} "
            f"| {_fmt(row['rrqr__top2_eq__net'], signed=True)} | {_fmt(row['rrqr__rp7__net'], signed=True)} |"
        )
    add("")
    add("## Caveats")
    add("")
    add(
        "- Weights are targets: drift between rebalances is not modeled, so turnover costs are lower bounds "
        "(repo convention, same as both prior experiments)."
    )
    add(
        "- The pooled model never sees ticker identity; the cross-sectional ranking is still applied per date "
        "across the 7 names. Absolute levels are not production performance."
    )
    add(
        "- Inverse-vol is frozen per fold by design (train-only). A rolling past-only σ would make (c)/(d) "
        "timing-dependent; that variant is not tested here."
    )
    add(
        "- 16 folds, one data snapshot, 8 arms: any single PASS is a candidate, and the prior random-control "
        "result (top-k ranking not distinguishable from random, p=0.070) still caps how much selection skill "
        "can be claimed."
    )
    add("")
    add("## Execution notes")
    add("")
    for note in notes:
        add(f"- {note}")
    add(f"- Elapsed wall time: {elapsed_s:.1f}s.")
    add("")
    add("## How to reproduce")
    add("")
    add("```bash")
    add("uv run python docs/research/rrqr_topk_combo_ab.py")
    add("```")
    add("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
