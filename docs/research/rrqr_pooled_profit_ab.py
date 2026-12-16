"""RRQR pooled A/B: does the AUC lift translate into NET PROFITABILITY? (EXPERIMENT ONLY).

The prior pooled panel A/B (``panel_features_ab.py``) found +0.0096 pooled AUC
for the RRQR common-factor arm (train-fit per fold, 5/7 tickers not worse,
16 paired folds). AUC is not money: this experiment re-runs exactly the same
paired panel and fold date splits (same loader, same 16 chronological-by-date
folds, same pooled RF) and adds the decision layer:

- per ticker, the canonical prob-band long/cash rule (enter p >= 0.60, exit
  p <= 0.40, hysteresis; state starts flat every fold) applied to the pooled
  model's per-row test probabilities,
- position decided at close t earns the t -> t+1 close-to-close return
  (shifted one day, no same-day look-ahead),
- 15 bps per side on every position change (repo convention:
  0.1% commission + 0.05% slippage),
- net = gross - cost, per fold and ticker; paired deltas (+RRQR - baseline)
  with a t-stat across the 16 folds.

It reads production modules and the prior experiment module only; it writes
just its markdown report. Nothing here is wired into production.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
RESEARCH_DIR = ROOT / "docs" / "research"
for _path in (ROOT, RESEARCH_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from inversion.features.factor_rrqr import RRQRFactors  # noqa: E402
from panel_features_ab import (  # noqa: E402
    build_fold_specs,
    load_pooled_panel,
    rrqr_pooled_features,
)

INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = RESEARCH_DIR / "rrqr_pooled_profit_ab_report.md"

# Same geometry as panel_features_ab.py (defaults) -> identical paired folds.
TRAIN_DAYS = 500
TEST_DAYS = 63
EMBARGO_DAYS = 5
MAX_FOLDS = 16
N_ESTIMATORS = 100
SEED = 42
EMBEDDING_WINDOW = 60
EMBEDDING_COMPONENTS = 2

# Decision layer (canonical prob band, repo convention for costs).
ENTER = 0.60
EXIT = 0.40
COST_PER_SIDE = 0.0015

ARM_BASE = "baseline"
ARM_RRQR = "rrqr"
ARMS = (ARM_BASE, ARM_RRQR)


# ---------------------------------------------------------------------------
# Decision-layer helpers (same rule as meta_label_ab / threshold_regime_ab)
# ---------------------------------------------------------------------------


def prob_band_positions(p: np.ndarray, enter: float = ENTER, exit_: float = EXIT) -> np.ndarray:
    """Hysteresis long/cash positions: enter p>=enter, exit p<=exit, else hold."""
    pos = np.zeros(len(p), dtype=int)
    state = 0
    for t, pt in enumerate(p):
        if state == 0 and pt >= enter:
            state = 1
        elif state == 1 and pt <= exit_:
            state = 0
        pos[t] = state
    return pos


def evaluate_positions(pos: np.ndarray, close: np.ndarray, cost_per_side: float = COST_PER_SIDE) -> dict[str, float]:
    """Decision at close t earns t->t+1; every position change costs one side."""
    d = np.asarray(pos[:-1], dtype=int)
    prices = np.asarray(close, dtype=float)
    if len(d) == 0 or len(prices) < 2:
        return {"gross": 0.0, "net": 0.0, "cost": 0.0, "trades": 0, "exposure": 0.0}
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(d * daily[: len(d)]))
    prev = np.concatenate([[0], d[:-1]])
    trades = int(np.sum(d != prev))
    cost = trades * float(cost_per_side)
    return {"gross": gross, "net": gross - cost, "cost": cost, "trades": trades, "exposure": float(d.mean())}


def paired_stats(deltas: Any) -> dict[str, float]:
    """mean/std(ddof=1)/paired t/worst/count>0 of a finite delta series."""
    arr = np.asarray(list(deltas), dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "t": float("nan"), "worst": float("nan"), "n": 0, "positive": 0}
    mean = float(arr.mean())
    std = float(arr.std(ddof=1)) if len(arr) > 1 else 0.0
    t_stat = mean / (std / np.sqrt(len(arr))) if len(arr) > 1 and std > 0 else float("nan")
    return {
        "mean": mean,
        "std": std,
        "t": t_stat,
        "worst": float(arr.min()),
        "n": int(len(arr)),
        "positive": int(np.sum(arr > 0)),
    }


def safe_auc(y_true: np.ndarray, proba: np.ndarray) -> float:
    if len(np.unique(y_true)) < 2:
        return float("nan")
    return float(roc_auc_score(y_true, proba))


def fit_predict_proba(x_train: np.ndarray, y_train: np.ndarray, x_test: np.ndarray) -> np.ndarray:
    model = RandomForestClassifier(
        n_estimators=N_ESTIMATORS,
        class_weight="balanced",
        random_state=SEED,
        n_jobs=-1,
    )
    model.fit(x_train, y_train)
    if 1 not in model.classes_:
        return np.zeros(len(x_test), dtype=float)
    col = int(np.where(model.classes_ == 1)[0][0])
    return np.asarray(model.predict_proba(x_test)[:, col], dtype=float)


def load_close_panel(interim_dir: Path, tickers: list[str], dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Wide (dates x tickers) close panel, timestamp-aligned like the pooled panel."""
    series: dict[str, pd.Series] = {}
    for ticker in tickers:
        path = interim_dir / f"features_{ticker}_ml_ready.csv"
        df = pd.read_csv(path, parse_dates=["timestamp"], usecols=["timestamp", "close"])
        s = df.set_index("timestamp")["close"]
        series[ticker] = s[~s.index.duplicated(keep="first")].reindex(dates)
    return pd.DataFrame(series)[tickers]


# ---------------------------------------------------------------------------
# Main experiment
# ---------------------------------------------------------------------------


def main() -> int:
    started = time.time()
    common, wide_returns, tickers, contract_cols, emb_cols, inventory, notes = load_pooled_panel(
        INTERIM_DIR, None, EMBEDDING_WINDOW, EMBEDDING_COMPONENTS
    )
    dates = pd.DatetimeIndex(sorted(common["timestamp"].unique()))
    close_panel = load_close_panel(INTERIM_DIR, tickers, dates)
    if close_panel.isna().any().any():
        notes.append(
            "WARNING: NaN close values on common dates for some ticker; affected ticker-folds are skipped in the trading evaluation."
        )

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
        f"test={TEST_DAYS}d step={step_days}d -> {len(fold_specs)} pooled folds "
        "(auto-spread, same as panel_features_ab.py)."
    )

    pooled_rows: dict[str, list[dict[str, Any]]] = {arm: [] for arm in ARMS}
    ticker_rows: dict[str, list[dict[str, Any]]] = {arm: [] for arm in ARMS}
    trade_rows: dict[str, list[dict[str, Any]]] = {arm: [] for arm in ARMS}
    rrqr_fold_info: list[dict[str, Any]] = []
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
        tr_extra, rrqr_cols = rrqr_pooled_features(transformed, train_pool, tickers)
        te_extra, _ = rrqr_pooled_features(transformed, test_pool, tickers)
        rrqr_fold_info.append(
            {
                "fold_id": fold_id,
                "train_start": train_dates.min(),
                "train_end": train_dates.max(),
                "test_start": test_dates.min(),
                "test_end": test_dates.max(),
                "rank": int(estimator.rank_),
            }
        )

        y_train = train_pool["target"].to_numpy(dtype=int)
        y_test = test_pool["target"].to_numpy(dtype=int)
        x_train_base = train_pool[contract_cols].to_numpy(dtype=float)
        x_test_base = test_pool[contract_cols].to_numpy(dtype=float)
        arm_features = {
            ARM_BASE: (x_train_base, x_test_base),
            ARM_RRQR: (
                np.hstack([x_train_base, tr_extra.to_numpy(dtype=float)]),
                np.hstack([x_test_base, te_extra.to_numpy(dtype=float)]),
            ),
        }

        for arm in ARMS:
            x_train, x_test = arm_features[arm]
            nonfinite = int((~np.isfinite(x_train)).sum() + (~np.isfinite(x_test)).sum())
            if nonfinite:
                notes.append(f"WARNING fold {fold_id} arm {arm}: {nonfinite} non-finite feature values filled with 0.")
                x_train = np.nan_to_num(x_train, nan=0.0, posinf=0.0, neginf=0.0)
                x_test = np.nan_to_num(x_test, nan=0.0, posinf=0.0, neginf=0.0)
            proba = fit_predict_proba(x_train, y_train, x_test)

            pooled_rows[arm].append(
                {
                    "fold_id": fold_id,
                    "test_start": test_dates.min(),
                    "test_end": test_dates.max(),
                    "n_test": int(len(test_pool)),
                    "auc": safe_auc(y_test, proba),
                    "accuracy": float(np.mean((proba >= 0.5).astype(int) == y_test)),
                    "brier": float(np.mean((proba - y_test.astype(float)) ** 2)),
                }
            )

            test_tickers = test_pool["ticker"].to_numpy()
            test_timestamps = test_pool["timestamp"].to_numpy()
            for ticker in tickers:
                tmask = test_tickers == ticker
                ticker_rows[arm].append(
                    {"fold_id": fold_id, "ticker": ticker, "auc": safe_auc(y_test[tmask], proba[tmask])}
                )
                close_t = close_panel.loc[pd.DatetimeIndex(test_timestamps[tmask]), ticker].to_numpy(dtype=float)
                if not np.isfinite(close_t).all():
                    continue
                positions = prob_band_positions(proba[tmask])
                ev = evaluate_positions(positions, close_t)
                trade_rows[arm].append(
                    {
                        "fold_id": fold_id,
                        "ticker": ticker,
                        "n_days": int(tmask.sum()),
                        "buy_hold": float(close_t[-1] / close_t[0] - 1.0),
                        **ev,
                    }
                )
        print(
            f"fold {fold_id}: test {pd.Timestamp(test_dates.min()).date()}→{pd.Timestamp(test_dates.max()).date()} "
            f"n_test={len(test_pool)} rrqr_rank={rrqr_fold_info[-1]['rank']} done",
            flush=True,
        )

    # ---- AUC summary (paired) ---------------------------------------------
    pooled_dfs = {arm: pd.DataFrame(pooled_rows[arm]).set_index("fold_id") for arm in ARMS}
    ticker_dfs = {arm: pd.DataFrame(ticker_rows[arm]) for arm in ARMS}
    trade_dfs = {arm: pd.DataFrame(trade_rows[arm]) for arm in ARMS}

    auc_delta = (pooled_dfs[ARM_RRQR]["auc"] - pooled_dfs[ARM_BASE]["auc"]).dropna()
    auc_stats = paired_stats(auc_delta)
    ticker_auc_delta: dict[str, dict[str, float]] = {}
    for ticker in tickers:
        base = ticker_dfs[ARM_BASE][ticker_dfs[ARM_BASE]["ticker"] == ticker].set_index("fold_id")["auc"]
        treat = ticker_dfs[ARM_RRQR][ticker_dfs[ARM_RRQR]["ticker"] == ticker].set_index("fold_id")["auc"]
        ticker_auc_delta[ticker] = paired_stats((treat - base).dropna())

    # ---- Net profitability summary (paired) -------------------------------
    ticker_net: dict[str, dict[str, Any]] = {}
    for ticker in tickers:
        base = trade_dfs[ARM_BASE][trade_dfs[ARM_BASE]["ticker"] == ticker].set_index("fold_id")
        treat = trade_dfs[ARM_RRQR][trade_dfs[ARM_RRQR]["ticker"] == ticker].set_index("fold_id")
        delta = (treat["net"] - base["net"]).dropna()
        ticker_net[ticker] = {
            "base": paired_stats(base["net"]),
            "treat": paired_stats(treat["net"]),
            "delta": paired_stats(delta),
            "base_trades": float(base["trades"].mean()),
            "treat_trades": float(treat["trades"].mean()),
            "base_exposure": float(base["exposure"].mean()),
            "treat_exposure": float(treat["exposure"].mean()),
            "buy_hold": float(base["buy_hold"].mean()),
        }

    port_base = trade_dfs[ARM_BASE].groupby("fold_id")["net"].mean()
    port_treat = trade_dfs[ARM_RRQR].groupby("fold_id")["net"].mean()
    port_delta = paired_stats((port_treat - port_base).dropna())
    port_base_stats = paired_stats(port_base)
    port_treat_stats = paired_stats(port_treat)
    trades_base_total = int(trade_dfs[ARM_BASE]["trades"].sum())
    trades_treat_total = int(trade_dfs[ARM_RRQR]["trades"].sum())
    exposure_base = float(trade_dfs[ARM_BASE]["exposure"].mean())
    exposure_treat = float(trade_dfs[ARM_RRQR]["exposure"].mean())

    # Does the per-fold AUC bump co-move with the per-fold net bump?
    fold_compare = pd.DataFrame(
        {"delta_auc": pooled_dfs[ARM_RRQR]["auc"] - pooled_dfs[ARM_BASE]["auc"], "delta_net": port_treat - port_base}
    ).dropna()
    corr_auc_net = float(fold_compare["delta_auc"].corr(fold_compare["delta_net"])) if len(fold_compare) > 2 else float("nan")

    tickers_net_positive = sum(1 for t in tickers if ticker_net[t]["delta"]["mean"] > 0)
    auc_verdict = (
        "reproduced adopt-candidate"
        if auc_stats["mean"] > 0 and auc_stats["worst"] >= -0.02 and sum(1 for t in tickers if ticker_auc_delta[t]["mean"] >= 0) >= 4
        else "did NOT reproduce the prior adopt-candidate"
    )
    if port_delta["mean"] > 0 and np.isfinite(port_delta["t"]) and port_delta["t"] >= 2.0:
        net_verdict = "net-positive with t>=2"
    elif port_delta["mean"] > 0:
        net_verdict = "net-positive but not significant (t<2)"
    else:
        net_verdict = "no net lift (AUC lift only)"

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        tickers=tickers,
        contract_cols=contract_cols,
        inventory=inventory,
        step_days=step_days,
        n_folds=len(fold_specs),
        pooled_dfs=pooled_dfs,
        auc_stats=auc_stats,
        ticker_auc_delta=ticker_auc_delta,
        ticker_net=ticker_net,
        port_base=port_base,
        port_treat=port_treat,
        port_base_stats=port_base_stats,
        port_treat_stats=port_treat_stats,
        port_delta=port_delta,
        trades_base_total=trades_base_total,
        trades_treat_total=trades_treat_total,
        exposure_base=exposure_base,
        exposure_treat=exposure_treat,
        corr_auc_net=corr_auc_net,
        tickers_net_positive=tickers_net_positive,
        rrqr_fold_info=rrqr_fold_info,
        auc_verdict=auc_verdict,
        net_verdict=net_verdict,
        notes=notes,
    )
    DEFAULT_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_OUTPUT.write_text(report, encoding="utf-8")

    print(
        f"rrqr_pooled_profit_ab elapsed={elapsed:.1f}s folds={len(fold_specs)} step_days={step_days}\n"
        f"AUC: base={pooled_dfs[ARM_BASE]['auc'].mean():.4f} treat={pooled_dfs[ARM_RRQR]['auc'].mean():.4f} "
        f"dAUC={auc_stats['mean']:+.4f}±{auc_stats['std']:.4f} t={auc_stats['t']:+.2f} ({auc_verdict})\n"
        f"NET: base={port_base_stats['mean']:+.4f}/fold treat={port_treat_stats['mean']:+.4f}/fold "
        f"dNet={port_delta['mean']:+.4f}±{port_delta['std']:.4f} t={port_delta['t']:+.2f} "
        f"tickers+={tickers_net_positive}/{len(tickers)} ({net_verdict})"
    )
    print(f"report written to {DEFAULT_OUTPUT}")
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
    return f"{number:+.2f}%" if signed else f"{number:.2f}%"


def _date(value: Any) -> str:
    if value is None:
        return "—"
    ts = pd.Timestamp(value)
    return "—" if pd.isna(ts) else str(ts.date())


def render_report(
    *,
    elapsed_s: float,
    tickers: list[str],
    contract_cols: list[str],
    inventory: list[dict[str, Any]],
    step_days: int,
    n_folds: int,
    pooled_dfs: dict[str, pd.DataFrame],
    auc_stats: dict[str, float],
    ticker_auc_delta: dict[str, dict[str, float]],
    ticker_net: dict[str, dict[str, Any]],
    port_base: pd.Series,
    port_treat: pd.Series,
    port_base_stats: dict[str, float],
    port_treat_stats: dict[str, float],
    port_delta: dict[str, float],
    trades_base_total: int,
    trades_treat_total: int,
    exposure_base: float,
    exposure_treat: float,
    corr_auc_net: float,
    tickers_net_positive: int,
    rrqr_fold_info: list[dict[str, Any]],
    auc_verdict: str,
    net_verdict: str,
    notes: list[str],
) -> str:
    lines: list[str] = []
    add = lines.append
    add("# RRQR pooled A/B: AUC lift vs NET profitability (experiment only)")
    add("")
    add(
        "> **Experiment only.** Same paired panel, fold date splits and pooled RF as "
        "`panel_features_ab.py` (RRQR arm: +0.0096 pooled AUC), plus the canonical prob-band "
        "decision layer. Nothing here is wired into production; the only production-touching "
        "import is read-only."
    )
    add("")
    add("## Headline")
    add("")
    add("| metric | baseline | +RRQR | paired Δ (RRQR − baseline) | t-stat |")
    add("|---|---|---|---|---|")
    add(
        f"| pooled AUC (mean/fold) | {_fmt(pooled_dfs[ARM_BASE]['auc'].mean())} "
        f"| {_fmt(pooled_dfs[ARM_RRQR]['auc'].mean())} "
        f"| {_fmt(auc_stats['mean'], signed=True)}±{_fmt(auc_stats['std'])} | {_fmt(auc_stats['t'], signed=True)} |"
    )
    add(
        f"| portfolio net (mean/fold, 0.60/0.40 band, 15 bps/side) | {_pct(port_base_stats['mean'], signed=True)} "
        f"| {_pct(port_treat_stats['mean'], signed=True)} "
        f"| {_pct(port_delta['mean'], signed=True)}±{_pct(port_delta['std'])} | {_fmt(port_delta['t'], signed=True)} |"
    )
    add(
        f"| portfolio net worst fold | {_pct(port_base_stats['worst'], signed=True)} "
        f"| {_pct(port_treat_stats['worst'], signed=True)} | {_pct(port_delta['worst'], signed=True)} | |"
    )
    add(f"| position changes (all ticker-folds) | {trades_base_total} | {trades_treat_total} | {trades_treat_total - trades_base_total:+d} | |")
    add(f"| mean long exposure | {_pct(exposure_base)} | {_pct(exposure_treat)} | {_pct(exposure_treat - exposure_base, signed=True)} | |")
    add("")
    add(
        f"- **AUC**: {auc_verdict} — pooled ΔAUC {_fmt(auc_stats['mean'], signed=True)}±{_fmt(auc_stats['std'])} "
        f"over {auc_stats['n']} paired folds (t={_fmt(auc_stats['t'], signed=True)}), worst fold "
        f"{_fmt(auc_stats['worst'], signed=True)}, tickers not worse "
        f"{sum(1 for t in tickers if ticker_auc_delta[t]['mean'] >= 0)}/{len(tickers)}."
    )
    add(
        f"- **Net profitability**: {net_verdict} — portfolio Δnet {_pct(port_delta['mean'], signed=True)}"
        f"±{_pct(port_delta['std'])} per fold over {port_delta['n']} paired folds (t={_fmt(port_delta['t'], signed=True)}), "
        f"worst fold {_pct(port_delta['worst'], signed=True)}, tickers with positive Δnet mean "
        f"{tickers_net_positive}/{len(tickers)}."
    )
    if auc_stats["mean"] > 0 and not (port_delta["mean"] > 0 and np.isfinite(port_delta["t"]) and port_delta["t"] >= 2.0):
        add(
            "- **Plainly**: the RRQR AUC bump does **not** translate into a significant net-return bump "
            "under the canonical long/cash band and 15 bps/side. Better ranking of test rows did not "
            "produce more money after the band rule and costs."
        )
    add(f"- Per-fold correlation between ΔAUC and portfolio Δnet: r = {_fmt(corr_auc_net, signed=True)}.")
    add("")
    add("## Methodology")
    add("")
    add(
        f"- Panel: identical to `panel_features_ab.py` (loader imported read-only): "
        f"`data/interim/features_<TICKER>_ml_ready.csv`, {len(tickers)} tickers ({', '.join(tickers)}), "
        f"timestamp-aligned on the intersection of dates, complete dates only, common-valid rows "
        f"(contract features + target + wide returns + embedding warmup, the prior experiment's exact filter). "
        f"Contract cols ({len(contract_cols)}): {', '.join(contract_cols)}."
    )
    add(
        f"- Folds: identical date splits to the prior experiment (same `build_fold_specs`): rolling by date, "
        f"train={TRAIN_DAYS} trading days, embargo={EMBARGO_DAYS} excluded dates (= target horizon 5), "
        f"test={TEST_DAYS} days, step={step_days} days auto-spread, max {MAX_FOLDS} folds -> {n_folds} paired folds. "
        f"Test windows do not overlap (step {step_days} > test {TEST_DAYS}), so fold deltas are independent-ish "
        "and a paired t-stat is meaningful as a descriptive summary."
    )
    add(
        "- Arms (paired, same folds): **baseline** = 36 contract cols; **+RRQR** = contract + "
        "`rrqr_factor_0`, `rrqr_common`, `rrqr_residual` (own-ticker common/residual from the transform). "
        "`RRQRFactors` (module defaults, lags=(0,1,2), rtol=0.05) is fit on the fold's **train** wide-returns "
        "slice only, then frozen and transformed on train+test dates."
    )
    add(
        f"- Model per fold/arm: `RandomForestClassifier(n_estimators={N_ESTIMATORS}, class_weight='balanced', "
        f"random_state={SEED}, n_jobs=-1)`, same as the prior experiment. No scaler (trees are scale-invariant)."
    )
    add(
        f"- Decision layer, per ticker on the pooled model's per-row probabilities: hysteresis long/cash band "
        f"(enter p ≥ {ENTER:.2f}, exit p ≤ {EXIT:.2f}, else hold), state starts flat at each fold's first test day. "
        "The position decided at close t earns the t→t+1 close-to-close return (shifted one day, no same-day "
        f"look-ahead). Cost = {COST_PER_SIDE * 10000:.0f} bps per side on every position change "
        "(0.1% commission + 0.05% slippage, repo convention). Net = gross − cost, no shorting."
    )
    add(
        "- t-stat: paired across folds, `mean / (std(ddof=1) / sqrt(n))`. It is a descriptive signal with 16 folds, "
        "not a multiple-testing-corrected claim."
    )
    add("")
    add("## Data inventory per ticker")
    add("")
    add("| ticker | raw rows | aligned rows | common-valid rows | common span |")
    add("|---|---|---|---|---|")
    for info in inventory:
        add(
            f"| {info['ticker']} | {info['n_raw']} | {info['n_aligned']} | {info['n_common']} "
            f"| {_date(info['date_min_common'])} → {_date(info['date_max_common'])} |"
        )
    add("")
    add("## AUC (reproduction check) per ticker")
    add("")
    add("| ticker | paired folds | ΔAUC mean±std | t-stat | worst fold |")
    add("|---|---|---|---|---|")
    for ticker in tickers:
        s = ticker_auc_delta[ticker]
        add(f"| {ticker} | {s['n']} | {_fmt(s['mean'], signed=True)}±{_fmt(s['std'])} | {_fmt(s['t'], signed=True)} | {_fmt(s['worst'], signed=True)} |")
    add(
        f"| **POOLED folds** | {auc_stats['n']} | {_fmt(auc_stats['mean'], signed=True)}±{_fmt(auc_stats['std'])} "
        f"| {_fmt(auc_stats['t'], signed=True)} | {_fmt(auc_stats['worst'], signed=True)} |"
    )
    add("")
    add("## Net profitability per ticker (0.60/0.40 band, 15 bps/side, shift 1 day)")
    add("")
    add(
        "| ticker | base net mean/fold | +RRQR net mean/fold | Δnet mean±std | t-stat | worst Δfold "
        "| base trades/fold | +RRQR trades/fold | exposure base→RRQR | B&H mean/fold |"
    )
    add("|---|---|---|---|---|---|---|---|---|---|")
    for ticker in tickers:
        r = ticker_net[ticker]
        add(
            f"| {ticker} | {_pct(r['base']['mean'], signed=True)}±{_pct(r['base']['std'])} "
            f"| {_pct(r['treat']['mean'], signed=True)}±{_pct(r['treat']['std'])} "
            f"| {_pct(r['delta']['mean'], signed=True)}±{_pct(r['delta']['std'])} | {_fmt(r['delta']['t'], signed=True)} "
            f"| {_pct(r['delta']['worst'], signed=True)} | {r['base_trades']:.1f} | {r['treat_trades']:.1f} "
            f"| {_pct(r['base_exposure'])}→{_pct(r['treat_exposure'])} | {_pct(r['buy_hold'], signed=True)} |"
        )
    add(
        f"| **PORTFOLIO (equal-weight, folds)** | {_pct(port_base_stats['mean'], signed=True)}±{_pct(port_base_stats['std'])} "
        f"| {_pct(port_treat_stats['mean'], signed=True)}±{_pct(port_treat_stats['std'])} "
        f"| {_pct(port_delta['mean'], signed=True)}±{_pct(port_delta['std'])} | {_fmt(port_delta['t'], signed=True)} "
        f"| {_pct(port_delta['worst'], signed=True)} | {trades_base_total / max(port_delta['n'], 1) / len(tickers):.1f} "
        f"| {trades_treat_total / max(port_delta['n'], 1) / len(tickers):.1f} | {_pct(exposure_base)}→{_pct(exposure_treat)} | |"
    )
    add("")
    add("## Fold-level appendix")
    add("")
    add("| fold | test span | base AUC | +RRQR AUC | ΔAUC | base net | +RRQR net | Δnet |")
    add("|---|---|---|---|---|---|---|---|")
    for fold_id in sorted(pooled_dfs[ARM_BASE].index):
        b = pooled_dfs[ARM_BASE].loc[fold_id]
        t = pooled_dfs[ARM_RRQR].loc[fold_id]
        add(
            f"| {int(fold_id)} | {_date(b['test_start'])} → {_date(b['test_end'])} "
            f"| {_fmt(b['auc'])} | {_fmt(t['auc'])} | {_fmt(t['auc'] - b['auc'], signed=True)} "
            f"| {_pct(port_base.get(fold_id), signed=True)} | {_pct(port_treat.get(fold_id), signed=True)} "
            f"| {_pct((port_treat - port_base).get(fold_id), signed=True)} |"
        )
    add("")
    add("## RRQR per-fold fit info (train-only fits)")
    add("")
    add("| fold | train span | test span | rank_ |")
    add("|---|---|---|---|")
    for info in rrqr_fold_info:
        add(
            f"| {info['fold_id']} | {_date(info['train_start'])} → {_date(info['train_end'])} "
            f"| {_date(info['test_start'])} → {_date(info['test_end'])} | {info['rank']} |"
        )
    add("")
    add("## Verdict")
    add("")
    add(
        f"- **AUC**: {auc_verdict}. The ranking improvement over the same 16 folds is "
        f"{_fmt(auc_stats['mean'], signed=True)} (t={_fmt(auc_stats['t'], signed=True)}), consistent with the prior "
        "adopt-candidate read."
    )
    add(
        f"- **Net**: {net_verdict}. Portfolio Δnet {_pct(port_delta['mean'], signed=True)}"
        f"±{_pct(port_delta['std'])}/fold, t={_fmt(port_delta['t'], signed=True)}; only "
        f"{tickers_net_positive}/{len(tickers)} tickers have a positive mean Δnet; position changes "
        f"{trades_base_total}→{trades_treat_total}."
    )
    if auc_stats["mean"] > 0 and not (port_delta["mean"] > 0 and np.isfinite(port_delta["t"]) and port_delta["t"] >= 2.0):
        add(
            "- **Honest read**: AUC lift without net lift. RRQR improves the pooled model's ranking "
            "(AUC) but the 0.60/0.40 band + 15 bps/side converts that into no significant net return. "
            "AUC is not a sufficient adoption criterion for this decision layer."
        )
    add("")
    add("## Caveats")
    add("")
    add(
        "- The net evaluation reuses the pooled model's probabilities per ticker; the model itself never sees "
        "the ticker identity (no dummies), but the decision rule is applied per ticker series."
    )
    add(
        "- Each fold's band state starts flat and the 63-day test window truncates the first/last position "
        "(the last day's position earns nothing inside the fold). Fold boundaries therefore cost a little "
        "turnover the canonical per-ticker run would not have."
    )
    add(
        "- Costs are the repo convention (15 bps/side); no borrow, no shorting, no slippage model beyond it. "
        "Absolute net levels are not production performance."
    )
    add(
        "- AUC and net deltas are noisy over 16 folds and several tickers; the paired t-stat is a summary, "
        "not proof. The AUC lift itself was only t≈2 in the prior experiment."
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
    add("uv run python docs/research/rrqr_pooled_profit_ab.py")
    add("```")
    add("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
