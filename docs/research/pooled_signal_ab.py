"""Pooled-vs-per-ticker trading signal A/B on the SAME canonical walk-forward folds (EXPERIMENT ONLY).

Question: is the pooled (all-tickers) RF a better *per-ticker* trading
signal than each ticker's own RF? Production already routes tickers without
own signal to a global pool model (README: "Enrutado híbrido: los tickers sin
señal propia predicen vía un modelo global entrenado sobre el pool de todos
(NVDA hoy)"), but the pooled model had never been A/B-tested as a per-ticker
signal on net returns in the canonical fold structure.

Protocol (read-only reuse of ``scripts/walk_forward_canonical.py``):

- Per ticker: canonical rolling walk-forward, train=500 / test=63 / step=63
  rows, embargo=5 (>= 5-day label horizon), RF100 ``class_weight='balanced'``,
  seed 42, 15 bps per side. ``per_ticker`` reproduces the canonical report
  exactly (all folds) before any A/B is read.
- ``pooled_signal``: for each canonical fold of a ticker, ONE RF is trained
  on every ticker's rows whose timestamp lies inside that fold's chronological
  train span ``[train_start, train_end]`` (cut at train end: no embargo or
  test row can leak in), using the same 36-column contract, then used to
  predict that ticker's canonical test rows. No ticker dummies (the task
  fixes the 36 contract columns), so this is the pool as a *signal*, not the
  production pooled artifact.
- Decision layers, applied identically to both arms:
  * ``band``: canonical 0.60/0.40 hysteresis long/cash (``signals.py``),
    position at close t earns t->t+1 (shift 1 day), 15 bps per position
    change, fold starts flat. This is the primary trading signal.
  * ``argmax``: canonical long iff pred==1, canonical within-fold position
    change cost. Used for exact reproduction and as a secondary check.
- Metrics per ticker-fold: AUC, accuracy, net, trades, cash fraction; paired
  deltas (pooled - per_ticker) aggregated across all ticker-folds and per
  ticker, with ``t = mean / (std/sqrt(n))``.

Standard bar for a NET claim: mean delta >= +50 bps/fold AND t >= 2. AUC is
reported separately and never promoted as money.

The fold cap (``--max-folds``, default 16 per ticker) exists because
7 tickers x ~60 folds x 1 pooled fit each is heavy; the full canonical
per-ticker pass still runs uncapped for the reproduction check.

Writes only its own markdown report. No production code is changed.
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
from sklearn.metrics import accuracy_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT, ROOT / "scripts"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import walk_forward_canonical as wfc  # noqa: E402

# Canonical geometry (scripts/walk_forward_canonical.py defaults).
TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
EMBARGO = 5
HORIZON = 5
COST_PER_SIDE = 0.0015
N_ESTIMATORS = 100
SEED = 42
# Canonical probability band (inversion/trading/signals.py).
ENTER = 0.60
EXIT = 0.40
# Fold cap: 7 tickers x N folds x 1 pooled fit each.
DEFAULT_MAX_FOLDS = 16

DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "pooled_signal_ab_report.md"
DEFAULT_PUBLISHED = ROOT / "reports" / "walk_forward_canonical.md"

METRICS = ("auc", "accuracy", "band_net", "band_trades", "band_cash", "argmax_net", "argmax_trades", "argmax_cash")


# ---------------------------------------------------------------------------
# Data loading / canonical reproduction
# ---------------------------------------------------------------------------


def load_prepared(interim_dir: Path, tickers: list[str] | None) -> tuple[dict[str, pd.DataFrame], list[str], list[str]]:
    """Per-ticker prepared frames (canonical ``_prepare_frame``) + shared feature list."""
    files = wfc.discover_ticker_files(interim_dir, tickers)
    notes: list[str] = []
    if tickers:
        missing = [t.upper() for t in tickers if t.upper() not in files]
        if missing:
            notes.append(f"Tickers without interim data (skipped): {', '.join(missing)}.")
    prepared: dict[str, pd.DataFrame] = {}
    feature_cols: list[str] | None = None
    for ticker in sorted(files):
        df, cols = wfc.load_ticker_frame(files[ticker])
        if feature_cols is None:
            feature_cols = cols
        elif cols != feature_cols:
            raise ValueError(f"{ticker}: feature columns differ from the shared contract ({len(cols)} vs {len(feature_cols)}).")
        prepared[ticker] = wfc._prepare_frame(df, cols)
    if not prepared:
        raise FileNotFoundError(f"no features_*_ml_ready.csv found in {interim_dir}")
    return prepared, list(feature_cols or []), notes


def run_canonical(prepared: dict[str, pd.DataFrame], feature_cols: list[str]) -> pd.DataFrame:
    """Full canonical per-ticker walk-forward (all folds), exact defaults."""
    frames = [
        wfc.run_walk_forward_for_frame(frame, feature_cols, ticker=ticker)
        for ticker, frame in sorted(prepared.items())
    ]
    frames = [f for f in frames if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=wfc.FOLD_COLUMNS)


def parse_published(path: Path) -> dict[str, dict[str, float]]:
    """Parse the per-ticker summary table of reports/walk_forward_canonical.md."""
    if not path.exists():
        return {}
    out: dict[str, dict[str, float]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 9 or not cells[0].isupper() or not cells[1].isdigit():
            continue
        try:
            out[cells[0]] = {
                "folds": int(cells[1]),
                "accuracy_mean": float(cells[2]),
                "auc_mean": float(cells[5]),
                "net_mean": float(cells[8]),
            }
        except ValueError:
            continue
    return out


def compare_reproduction(aggregate: pd.DataFrame, published: dict[str, dict[str, float]]) -> pd.DataFrame:
    """max-abs diff of the canonical run against the published report (1e-3 tolerance)."""
    rows: list[dict[str, Any]] = []
    pairs = (("accuracy_mean", "accuracy_mean"), ("auc_mean", "auc_mean"), ("net_mean", "strategy_return_net_mean"))
    for _, r in aggregate.iterrows():
        ticker = str(r["ticker"])
        pub = published.get(ticker)
        row: dict[str, Any] = {"ticker": ticker, "folds_run": int(r["n_folds"]), "folds_pub": int(pub["folds"]) if pub else None}
        for key, col in pairs:
            run = float(r[col])
            ref = float(pub[key]) if pub else float("nan")
            row[f"{key}_run"] = run
            row[f"{key}_pub"] = ref
            row[f"{key}_diff"] = abs(run - ref) if pub else float("nan")
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Decision layers (identical for both arms)
# ---------------------------------------------------------------------------


def band_positions(p: Any, enter: float = ENTER, exit_: float = EXIT) -> np.ndarray:
    """Hysteresis long/cash positions: enter p>=enter, exit p<=exit, else hold."""
    proba = np.asarray(p, dtype=float)
    pos = np.zeros(len(proba), dtype=int)
    state = 0
    for i, pi in enumerate(proba):
        if state == 0 and pi >= enter:
            state = 1
        elif state == 1 and pi <= exit_:
            state = 0
        pos[i] = state
    return pos


def evaluate_band(pos: Any, close: Any, cost_per_side: float = COST_PER_SIDE) -> dict[str, float]:
    """Decision at close t earns t->t+1; every change (entry included) costs one side."""
    d = np.asarray(pos[:-1], dtype=int)
    prices = np.asarray(close, dtype=float)
    if len(d) == 0 or len(prices) < 2:
        return {"gross": 0.0, "net": 0.0, "cost": 0.0, "trades": 0, "cash_frac": 1.0}
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(d * daily[: len(d)]))
    prev = np.concatenate([[0], d[:-1]])
    trades = int(np.sum(d != prev))
    cost = trades * float(cost_per_side)
    return {
        "gross": gross,
        "net": gross - cost,
        "cost": cost,
        "trades": trades,
        "cash_frac": float(np.mean(d == 0)) if len(d) else 1.0,
    }


def evaluate_argmax(preds: Any, close: Any, cost_per_side: float = COST_PER_SIDE) -> dict[str, float]:
    """Exact canonical rule: long iff pred==1, cost on within-fold position changes."""
    pred = np.asarray(preds)
    prices = np.asarray(close, dtype=float)
    if len(pred) < 2 or len(prices) < 2:
        return {"gross": 0.0, "net": 0.0, "cost": 0.0, "trades": 0, "cash_frac": 1.0}
    d = np.where(pred[:-1] > 0, 1.0, 0.0)
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(d * daily[: len(d)]))
    all_pos = np.where(pred > 0, 1, 0)
    trades = int(np.sum(all_pos[1:] != all_pos[:-1]))
    cost = trades * float(cost_per_side)
    return {
        "gross": gross,
        "net": gross - cost,
        "cost": cost,
        "trades": trades,
        "cash_frac": float(np.mean(d == 0)),
    }


def paired_stats(values: Any) -> dict[str, float]:
    """mean/std(ddof=1)/paired t/worst/count>0 over finite values."""
    arr = np.asarray(list(values), dtype=float)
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


def _nanmean(values: Any) -> float:
    arr = np.asarray(list(values), dtype=float)
    arr = arr[np.isfinite(arr)]
    return float(arr.mean()) if len(arr) else float("nan")


# ---------------------------------------------------------------------------
# A/B runner
# ---------------------------------------------------------------------------


def _make_rf(n_estimators: int, seed: int) -> RandomForestClassifier:
    return RandomForestClassifier(
        n_estimators=int(n_estimators),
        random_state=int(seed),
        n_jobs=-1,
        class_weight="balanced",
    )


def _positive_proba(model: RandomForestClassifier, X: pd.DataFrame) -> np.ndarray:
    classes = list(getattr(model, "classes_", [0, 1]))
    if len(classes) == 1:
        return np.full(len(X), 1.0 if classes[0] == 1 else 0.0)
    proba = np.asarray(model.predict_proba(X))
    col = classes.index(1) if 1 in classes else proba.shape[1] - 1
    return proba[:, col]


def _safe_auc(y: np.ndarray, p: np.ndarray) -> float:
    if len(y) and len(np.unique(y)) > 1:
        return float(roc_auc_score(y, p))
    return float("nan")


def run_ab(
    prepared: dict[str, pd.DataFrame],
    feature_cols: list[str],
    *,
    max_folds: int,
    n_estimators: int,
    seed: int,
    cost_per_side: float,
) -> pd.DataFrame:
    """Paired canonical folds: per-ticker RF vs one pooled RF per fold."""
    rows: list[dict[str, Any]] = []
    for ticker in sorted(prepared):
        frame = prepared[ticker]
        n_total = 1 + (len(frame) - TRAIN_SIZE - EMBARGO - TEST_SIZE) // STEP_SIZE
        n_eval = int(min(max_folds, max(0, n_total)))
        for k in range(n_eval):
            lo = k * STEP_SIZE
            train = frame.iloc[lo : lo + TRAIN_SIZE]
            test = frame.iloc[lo + TRAIN_SIZE + EMBARGO : lo + TRAIN_SIZE + EMBARGO + TEST_SIZE]
            train_start, train_end, test_start = train.index[0], train.index[-1], test.index[0]
            embargo_rows = int(frame.index.get_loc(test_start) - frame.index.get_loc(train_end) - 1)

            parts = []
            for other in sorted(prepared):
                other_frame = prepared[other]
                mask = (other_frame.index >= train_start) & (other_frame.index <= train_end)
                if mask.any():
                    parts.append(other_frame.loc[mask])
            pooled_train = pd.concat(parts)
            # Leakage guards: chronological cut at train end, embargo by date.
            if pooled_train.index.max() > train_end or pooled_train.index.max() >= test_start or embargo_rows < EMBARGO:
                raise AssertionError(
                    f"{ticker} fold {k}: pooled train leaks past the embargo "
                    f"(max={pooled_train.index.max()}, train_end={train_end}, test_start={test_start}, gap={embargo_rows})."
                )

            y_test = test["target"].to_numpy()
            close = test["close"].to_numpy()

            ind_model = _make_rf(n_estimators, seed).fit(train[feature_cols], train["target"])
            ind_p = _positive_proba(ind_model, test[feature_cols])
            ind_pred = np.asarray(ind_model.predict(test[feature_cols]))

            pool_model = _make_rf(n_estimators, seed).fit(pooled_train[feature_cols], pooled_train["target"])
            pool_p = _positive_proba(pool_model, test[feature_cols])
            pool_pred = np.asarray(pool_model.predict(test[feature_cols]))

            row: dict[str, Any] = {
                "ticker": ticker,
                "fold": k,
                "n_folds_total": int(n_total),
                "train_start": train_start,
                "train_end": train_end,
                "test_start": test_start,
                "test_end": test.index[-1],
                "n_test": int(len(test)),
                "n_train_pool": int(len(pooled_train)),
                "n_tickers_pool": int(len(parts)),
                "embargo_rows": embargo_rows,
            }
            for arm, p, pred in (("ind", ind_p, ind_pred), ("pool", pool_p, pool_pred)):
                band = evaluate_band(band_positions(p), close, cost_per_side)
                arg = evaluate_argmax(pred, close, cost_per_side)
                row[f"{arm}_auc"] = _safe_auc(y_test, p)
                row[f"{arm}_accuracy"] = float(accuracy_score(y_test, pred))
                row[f"{arm}_band_net"] = band["net"]
                row[f"{arm}_band_trades"] = band["trades"]
                row[f"{arm}_band_cash"] = band["cash_frac"]
                row[f"{arm}_argmax_net"] = arg["net"]
                row[f"{arm}_argmax_trades"] = arg["trades"]
                row[f"{arm}_argmax_cash"] = arg["cash_frac"]
            rows.append(row)
        print(f"  {ticker}: {n_eval}/{n_total} folds", flush=True)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def per_ticker_table(ab: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for ticker, g in ab.groupby("ticker", sort=True):
        row: dict[str, Any] = {"ticker": ticker, "folds": int(len(g))}
        for metric in METRICS:
            own = g[f"ind_{metric}"]
            pool = g[f"pool_{metric}"]
            delta = pool - own
            row[f"own_{metric}"] = _nanmean(own)
            row[f"pool_{metric}"] = _nanmean(pool)
            row[f"d_{metric}"] = _nanmean(delta)
            row[f"t_{metric}"] = paired_stats(delta)["t"]
        for arm in ("ind", "pool"):
            band = paired_stats(g[f"{arm}_band_net"])
            arg = paired_stats(g[f"{arm}_argmax_net"])
            row[f"{arm}_band_std"] = band["std"]
            row[f"{arm}_band_worst"] = band["worst"]
            row[f"{arm}_argmax_std"] = arg["std"]
            row[f"{arm}_argmax_worst"] = arg["worst"]
        rows.append(row)
    return pd.DataFrame(rows)


def summary_row(ab: pd.DataFrame, label: str) -> dict[str, Any]:
    row: dict[str, Any] = {"ticker": label, "folds": int(len(ab))}
    for metric in METRICS:
        own = ab[f"ind_{metric}"]
        pool = ab[f"pool_{metric}"]
        delta = pool - own
        stats = paired_stats(delta)
        row[f"own_{metric}"] = _nanmean(own)
        row[f"pool_{metric}"] = _nanmean(pool)
        row[f"d_{metric}"] = stats["mean"]
        row[f"t_{metric}"] = stats["t"]
        row[f"n_{metric}"] = stats["n"]
    for arm in ("ind", "pool"):
        row[f"{arm}_band_std"] = paired_stats(ab[f"{arm}_band_net"])["std"]
        row[f"{arm}_band_worst"] = paired_stats(ab[f"{arm}_band_net"])["worst"]
        row[f"{arm}_argmax_std"] = paired_stats(ab[f"{arm}_argmax_net"])["std"]
        row[f"{arm}_argmax_worst"] = paired_stats(ab[f"{arm}_argmax_net"])["worst"]
    return row


def ticker_mean_row(pt: pd.DataFrame) -> dict[str, Any]:
    row: dict[str, Any] = {"ticker": f"Ticker mean (n={len(pt)})", "folds": int(pt["folds"].sum())}
    for metric in METRICS:
        deltas = pt[f"d_{metric}"]
        row[f"d_{metric}"] = _nanmean(deltas)
        row[f"t_{metric}"] = paired_stats(deltas)["t"]
        row[f"own_{metric}"] = _nanmean(pt[f"own_{metric}"])
        row[f"pool_{metric}"] = _nanmean(pt[f"pool_{metric}"])
    return row


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------


def _f(value: Any, nd: int = 4) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(number) else f"{number:.{nd}f}"


def _bps(value: Any, nd: int = 1) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(number) else f"{number * 10000.0:+.{nd}f}"


def _pct(value: Any, nd: int = 1) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(number) else f"{number * 100.0:.{nd}f}%"


def render_report(
    *,
    ab: pd.DataFrame,
    per_ticker: pd.DataFrame,
    overall: dict[str, Any],
    ticker_mean: dict[str, Any],
    repro: pd.DataFrame,
    repro_max_diff: float,
    repro_tolerance: float,
    cross_check: dict[str, float],
    max_folds: int,
    n_estimators: int,
    seed: int,
    cost_per_side: float,
    runtime_s: float,
    notes: list[str],
) -> str:
    lines: list[str] = []
    add = lines.append

    band = paired_stats(ab["pool_band_net"] - ab["ind_band_net"])
    auc = paired_stats(ab["pool_auc"] - ab["ind_auc"])
    arg = paired_stats(ab["pool_argmax_net"] - ab["ind_argmax_net"])
    band_ok = bool(np.isfinite(band["mean"]) and band["mean"] >= 0.005 and np.isfinite(band["t"]) and band["t"] >= 2)
    auc_ok = bool(np.isfinite(auc["mean"]) and auc["mean"] > 0)
    arg_ok = bool(np.isfinite(arg["mean"]) and arg["mean"] >= 0.005 and np.isfinite(arg["t"]) and arg["t"] >= 2)

    add("# Pooled vs per-ticker signal A/B on canonical folds")
    add("")
    add(
        "**Question.** Is the pooled (all-tickers) RF a better per-ticker trading signal than each "
        "ticker's own RF, on the *same* canonical walk-forward folds and net of the same costs?"
    )
    add("")
    add("## Verdict")
    add("")
    add(
        f"- **Net claim (primary, band 0.60/0.40): {'SUPPORTED' if band_ok else 'NOT supported'}.** "
        f"Δnet = {_bps(band['mean'])} bps/fold (pooled − per-ticker), t = {_f(band['t'], 2)}, "
        f"n = {band['n']} ticker-folds, {band['positive']}/{band['n']} folds improve. "
        f"Bar: ≥ +50 bps/fold and t ≥ 2."
    )
    add(
        f"- **AUC (reported separately, not money): {'pooled higher' if auc_ok else 'no pooled lift'}.** "
        f"ΔAUC = {_f(auc['mean'])} (t = {_f(auc['t'], 2)}, n = {auc['n']})."
    )
    add(
        f"- **Secondary argmax rule:** Δnet = {_bps(arg['mean'])} bps/fold, t = {_f(arg['t'], 2)} → "
        f"{'SUPPORTED' if arg_ok else 'NOT supported'} under the same bar."
    )
    weakest = per_ticker.sort_values("own_auc")["ticker"].tolist()
    nvda = per_ticker[per_ticker["ticker"] == "NVDA"].iloc[0] if "NVDA" in set(per_ticker["ticker"]) else None
    if nvda is not None:
        add(
            f"- **Routing (NVDA, the README pool case):** Δnet = {_bps(nvda['d_band_net'])} bps/fold "
            f"(t = {_f(nvda['t_band_net'], 2)}), ΔAUC = {_f(nvda['d_auc'])} "
            f"(own {_f(nvda['own_auc'])} → pooled {_f(nvda['pool_auc'])}). "
            f"Weakest own-signal order (AUC): {', '.join(weakest)}."
        )
    add("")
    add(
        "Reading: the pooled model is the *same* single all-ticker model for every ticker; only the "
        "test rows differ. A pooled AUC lift that does not survive the band + 15 bps/side is not money."
    )
    add("")

    add("## Methodology")
    add("")
    add(
        f"- Canonical folds, read-only reuse of `scripts/walk_forward_canonical.py`: "
        f"train={TRAIN_SIZE}, test={TEST_SIZE}, step={STEP_SIZE} rows, embargo={EMBARGO} (≥ {HORIZON}-day label), "
        f"RF(n_estimators={n_estimators}, class_weight='balanced', seed={seed}), {cost_per_side * 10000:.0f} bps/side."
    )
    add(
        f"- `per_ticker`: the canonical per-ticker RF, all folds run first and checked against "
        f"`reports/walk_forward_canonical.md` (max|diff| = {_f(repro_max_diff, 6)}, tolerance {repro_tolerance:g})."
    )
    add(
        f"- `pooled_signal`: ONE RF per fold trained on every ticker's rows inside the fold's chronological "
        f"train span, cut at train end (embargo by date enforced with an assertion). Same 36 contract columns, "
        f"no ticker dummies. It then predicts the scored ticker's canonical test rows."
    )
    add(
        f"- A/B capped at `--max-folds {max_folds}` per ticker (default {DEFAULT_MAX_FOLDS}) because "
        f"7 tickers × ~60 folds × 1 pooled fit each is heavy; the reproduction pass is uncapped."
    )
    add(
        "- `band`: hysteresis long/cash, enter p ≥ 0.60, exit p ≤ 0.40, else hold; position at close t earns "
        "t→t+1 (shift 1 day); 15 bps per position change (entry included); each fold starts flat."
    )
    add("- `argmax`: canonical long iff pred==1 with the canonical within-fold position-change cost (exact reproduction).")
    add("- Paired t = mean(Δ)/(std(Δ)/√n) over ticker-folds; the per-ticker t uses that ticker's folds only.")
    add("")

    add("## Reproduction of the canonical per-ticker pipeline")
    add("")
    if repro.empty:
        add("_No canonical run was made (`--skip-repro`). This A/B is then unreproduced against the published report._")
    else:
        add("| ticker | folds run | folds published | acc run | acc published | |Δ| | AUC run | AUC published | |Δ| | net run | net published | |Δ| |")
        add("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for _, r in repro.iterrows():
            add(
                f"| {r['ticker']} | {int(r['folds_run'])} | {r['folds_pub'] if r['folds_pub'] is not None else '—'} "
                f"| {_f(r['accuracy_mean_run'])} | {_f(r['accuracy_mean_pub'])} | {_f(r['accuracy_mean_diff'], 6)} "
                f"| {_f(r['auc_mean_run'])} | {_f(r['auc_mean_pub'])} | {_f(r['auc_mean_diff'], 6)} "
                f"| {_f(r['net_mean_run'])} | {_f(r['net_mean_pub'])} | {_f(r['net_mean_diff'], 6)} |"
            )
        add("")
        add(
            f"Max |diff| over accuracy/AUC/net means = **{_f(repro_max_diff, 6)}** "
            f"(tolerance {repro_tolerance:g}) → {'PASS' if repro_max_diff <= repro_tolerance else 'FAIL'}."
        )
        add(
            f"A/B per-ticker folds cross-checked against the same canonical run: "
            f"max|Δaccuracy| = {_f(cross_check.get('accuracy'), 9)}, "
            f"max|ΔAUC| = {_f(cross_check.get('auc'), 9)}, "
            f"max|Δargmax net| = {_f(cross_check.get('argmax_net'), 9)}, "
            f"max|Δargmax trades| = {_f(cross_check.get('argmax_trades'), 9)}."
        )
    add("")

    add("## Headline: ranking skill (mean per ticker-fold)")
    add("")
    add("| ticker | folds | own AUC | pooled AUC | ΔAUC | t(ΔAUC) | own acc | pooled acc | Δacc |")
    add("|---|---|---|---|---|---|---|---|---|")
    for _, r in per_ticker.iterrows():
        add(
            f"| {r['ticker']} | {int(r['folds'])} | {_f(r['own_auc'])} | {_f(r['pool_auc'])} | {_f(r['d_auc'])} "
            f"| {_f(r['t_auc'], 2)} | {_f(r['own_accuracy'])} | {_f(r['pool_accuracy'])} | {_f(r['d_accuracy'])} |"
        )
    for row in (overall, ticker_mean):
        add(
            f"| **{row['ticker']}** | {int(row['folds'])} | {_f(row['own_auc'])} | {_f(row['pool_auc'])} | {_f(row['d_auc'])} "
            f"| {_f(row['t_auc'], 2)} | {_f(row['own_accuracy'])} | {_f(row['pool_accuracy'])} | {_f(row['d_accuracy'])} |"
        )
    add("")

    add("## Headline: money (band 0.60/0.40, 15 bps/side, shift 1 day)")
    add("")
    add(
        "| ticker | folds | own net | pooled net | Δnet bps | t(Δnet) | own std | pooled std | own worst | pooled worst "
        "| own trades | pooled trades | own cash | pooled cash |"
    )
    add("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for _, r in per_ticker.iterrows():
        add(
            f"| {r['ticker']} | {int(r['folds'])} | {_bps(r['own_band_net'])} | {_bps(r['pool_band_net'])} | {_bps(r['d_band_net'])} "
            f"| {_f(r['t_band_net'], 2)} | {_bps(r['ind_band_std'])} | {_bps(r['pool_band_std'])} "
            f"| {_bps(r['ind_band_worst'])} | {_bps(r['pool_band_worst'])} "
            f"| {_f(r['own_band_trades'], 1)} | {_f(r['pool_band_trades'], 1)} "
            f"| {_f(r['own_band_cash'], 3)} | {_f(r['pool_band_cash'], 3)} |"
        )
    for row in (overall, ticker_mean):
        add(
            f"| **{row['ticker']}** | {int(row['folds'])} | {_bps(row['own_band_net'])} | {_bps(row['pool_band_net'])} | {_bps(row['d_band_net'])} "
            f"| {_f(row['t_band_net'], 2)} | {_bps(row.get('ind_band_std'))} | {_bps(row.get('pool_band_std'))} "
            f"| {_bps(row.get('ind_band_worst'))} | {_bps(row.get('pool_band_worst'))} "
            f"| {_f(row['own_band_trades'], 1)} | {_f(row['pool_band_trades'], 1)} "
            f"| {_f(row['own_band_cash'], 3)} | {_f(row['pool_band_cash'], 3)} |"
        )
    add("")
    add(
        f"Net units: bps per fold. Own net mean = {_bps(overall['own_band_net'])} bps, pooled = "
        f"{_bps(overall['pool_band_net'])} bps; Δ = {_bps(overall['d_band_net'])} bps "
        f"(t = {_f(overall['t_band_net'], 2)} over {overall['n_band_net']} pairs)."
    )
    add("")

    add("## Paired deltas (pooled − per-ticker)")
    add("")
    add("| layer | metric | mean Δ | std | t | n | folds > 0 |")
    add("|---|---|---|---|---|---|---|")
    for layer, stat in (("band", band), ("argmax", arg), ("AUC", auc)):
        metric = "net" if layer in ("band", "argmax") else "AUC"
        mean_txt = _bps(stat["mean"]) + " bps" if layer in ("band", "argmax") else _f(stat["mean"])
        std_txt = _bps(stat["std"]) + " bps" if layer in ("band", "argmax") else _f(stat["std"])
        add(
            f"| {layer} | {metric} | {mean_txt} | {std_txt} | {_f(stat['t'], 2)} | {stat['n']} | {stat['positive']}/{stat['n']} |"
        )
    add("")
    add(
        "Caveat: ticker-folds share dates across tickers (7 tickers per fold index), so the all-pairs t is "
        "optimistic about independence. The ticker-mean row (n=7) above is the conservative companion; both "
        "must clear the bar for a strong claim."
    )
    add("")

    add("## Weak-own-signal tickers (does the pool help exactly those?)")
    add("")
    add("| rank | ticker | own AUC | pooled AUC | ΔAUC | Δnet bps | t(Δnet) |")
    add("|---|---|---|---|---|---|---|")
    ranked = per_ticker.sort_values("own_auc").reset_index(drop=True)
    for i, r in ranked.iterrows():
        add(
            f"| {i + 1} | {r['ticker']} | {_f(r['own_auc'])} | {_f(r['pool_auc'])} | {_f(r['d_auc'])} "
            f"| {_bps(r['d_band_net'])} | {_f(r['t_band_net'], 2)} |"
        )
    add("")
    bottom3 = ranked.head(3)
    add(
        f"Bottom-3 by own AUC ({', '.join(bottom3['ticker'])}): mean ΔAUC = {_f(bottom3['d_auc'].mean())}, "
        f"mean Δnet = {_bps(bottom3['d_band_net'].mean())} bps/fold. "
        f"Top-3: mean ΔAUC = {_f(ranked.tail(3)['d_auc'].mean())}, "
        f"mean Δnet = {_bps(ranked.tail(3)['d_band_net'].mean())} bps/fold."
    )
    add("")

    add("## Secondary: canonical argmax rule (exact reproduction convention)")
    add("")
    add("| ticker | folds | own net | pooled net | Δnet bps | t(Δnet) | own trades | pooled trades | own cash | pooled cash |")
    add("|---|---|---|---|---|---|---|---|---|---|")
    for _, r in per_ticker.iterrows():
        add(
            f"| {r['ticker']} | {int(r['folds'])} | {_bps(r['own_argmax_net'])} | {_bps(r['pool_argmax_net'])} | {_bps(r['d_argmax_net'])} "
            f"| {_f(r['t_argmax_net'], 2)} | {_f(r['own_argmax_trades'], 1)} | {_f(r['pool_argmax_trades'], 1)} "
            f"| {_f(r['own_argmax_cash'], 3)} | {_f(r['pool_argmax_cash'], 3)} |"
        )
    add(
        f"| **{overall['ticker']}** | {int(overall['folds'])} | {_bps(overall['own_argmax_net'])} | {_bps(overall['pool_argmax_net'])} "
        f"| {_bps(overall['d_argmax_net'])} | {_f(overall['t_argmax_net'], 2)} | {_f(overall['own_argmax_trades'], 1)} "
        f"| {_f(overall['pool_argmax_trades'], 1)} | {_f(overall['own_argmax_cash'], 3)} | {_f(overall['pool_argmax_cash'], 3)} |"
    )
    add("")

    add("## Pool health per fold")
    add("")
    add(
        f"- Pooled train rows: mean {_f(ab['n_train_pool'].mean(), 0)}, min {int(ab['n_train_pool'].min())}, "
        f"max {int(ab['n_train_pool'].max())}; tickers in pool: mean {_f(ab['n_tickers_pool'].mean(), 1)}, "
        f"min {int(ab['n_tickers_pool'].min())}."
    )
    add(
        f"- Embargo gap in rows between pooled train end and test start: min {int(ab['embargo_rows'].min())}, "
        f"max {int(ab['embargo_rows'].max())} (required ≥ {EMBARGO})."
    )
    add("")

    if notes:
        add("## Run notes")
        add("")
        for note in notes:
            add(f"- {note}")
        add("")

    add("## Reproduce")
    add("")
    add("```bash")
    add("uv run python docs/research/pooled_signal_ab.py")
    add("uv run python docs/research/pooled_signal_ab.py --max-folds 4 --tickers AAPL NVDA")
    add("```")
    add("")
    add(f"_Runtime of the reported run: {runtime_s:.1f}s._")
    add("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pooled_signal_ab",
        description="Pooled vs per-ticker RF signal A/B on the same canonical walk-forward folds (experiment only).",
    )
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--tickers", nargs="*", default=None)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--published", type=Path, default=DEFAULT_PUBLISHED, help="Canonical report to reproduce against.")
    parser.add_argument("--max-folds", type=int, default=DEFAULT_MAX_FOLDS, help=f"Paired folds per ticker (default {DEFAULT_MAX_FOLDS}).")
    parser.add_argument("--n-estimators", type=int, default=N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--cost-per-side", type=float, default=COST_PER_SIDE)
    parser.add_argument("--skip-repro", action="store_true", help="Skip the uncapped canonical reproduction pass.")
    return parser


def main(argv: list[str] | None = None) -> int:
    started = time.perf_counter()
    args = build_arg_parser().parse_args(argv)
    if args.max_folds < 1:
        raise SystemExit("--max-folds must be >= 1")
    if args.cost_per_side < 0:
        raise SystemExit("--cost-per-side must be >= 0")

    notes: list[str] = []
    prepared, feature_cols, load_notes = load_prepared(args.interim_dir, args.tickers)
    notes.extend(load_notes)
    rows_txt = ", ".join(f"{t}={len(f)}" for t, f in sorted(prepared.items()))
    notes.append(f"{len(prepared)} tickers, {len(feature_cols)} contract features; prepared rows: {rows_txt}.")

    repro = pd.DataFrame()
    repro_max_diff = float("nan")
    if not args.skip_repro:
        print("canonical reproduction pass (all folds)...", flush=True)
        canonical_folds = run_canonical(prepared, feature_cols)
        aggregate = wfc.aggregate_folds(canonical_folds)
        published = parse_published(args.published)
        repro = compare_reproduction(aggregate, published)
        diff_cols = [c for c in repro.columns if c.endswith("_diff")]
        if diff_cols and not published:
            notes.append(f"No published canonical table parsed from {args.published}; reproduction diff not checked.")
        elif diff_cols:
            repro_max_diff = float(np.nanmax(repro[diff_cols].to_numpy(dtype=float)))
    else:
        canonical_folds = pd.DataFrame()
        notes.append("--skip-repro: no canonical reproduction pass was run.")

    print(f"A/B pass (max {args.max_folds} folds/ticker)...", flush=True)
    ab = run_ab(
        prepared,
        feature_cols,
        max_folds=args.max_folds,
        n_estimators=args.n_estimators,
        seed=args.seed,
        cost_per_side=args.cost_per_side,
    )

    # Cross-check the A/B per-ticker arm against the canonical fold table.
    cross_check: dict[str, float] = {}
    if not canonical_folds.empty:
        merged = ab.merge(
            canonical_folds.rename(columns={"period": "fold"}),
            on=["ticker", "fold"],
            suffixes=("", "_canon"),
        )
        cross_check = {
            "accuracy": float(np.nanmax(np.abs(merged["ind_accuracy"] - merged["accuracy"]))),
            "auc": float(np.nanmax(np.abs(merged["ind_auc"] - merged["auc"]))),
            "argmax_net": float(np.nanmax(np.abs(merged["ind_argmax_net"] - merged["strategy_return_net"]))),
            "argmax_trades": float(np.nanmax(np.abs(merged["ind_argmax_trades"] - merged["position_changes"]))),
        }

    per_ticker = per_ticker_table(ab)
    overall = summary_row(ab, "ALL ticker-folds")
    ticker_mean = ticker_mean_row(per_ticker)

    runtime_s = time.perf_counter() - started
    report = render_report(
        ab=ab,
        per_ticker=per_ticker,
        overall=overall,
        ticker_mean=ticker_mean,
        repro=repro,
        repro_max_diff=repro_max_diff,
        repro_tolerance=1e-3,
        cross_check=cross_check,
        max_folds=args.max_folds,
        n_estimators=args.n_estimators,
        seed=args.seed,
        cost_per_side=args.cost_per_side,
        runtime_s=runtime_s,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    band = paired_stats(ab["pool_band_net"] - ab["ind_band_net"])
    auc = paired_stats(ab["pool_auc"] - ab["ind_auc"])
    print(
        f"band: Δnet={band['mean'] * 10000:+.1f} bps/fold t={band['t']:.2f} n={band['n']} "
        f"| AUC: Δ={auc['mean']:+.4f} t={auc['t']:.2f}"
    )
    print(f"report written to {args.output} ({runtime_s:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
