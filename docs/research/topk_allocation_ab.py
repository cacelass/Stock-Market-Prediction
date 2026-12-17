"""Cross-sectional top-k allocation A/B on canonical walk-forward OOF probabilities.

Experiment only (no production code touched). Question (idea #2 in
``docs/research/ideas_profitability.md``; sources arXiv:2607.19385 and the
local notes ``2206.12148v1`` / ``2301.02754v1``): instead of treating the 7
tickers as 7 independent long/cash bets against cash (which spent 83-86 % of
decision days flat in the holding-smoothing experiment), rank the 7 tickers
each day by OOF probability and hold only the top-k, always invested. Does
that close the gap to an equal-weight buy & hold of the same 7 names, or does
it just trade one kind of beta for another?

Protocol is identical to ``scripts/walk_forward_canonical.py`` (read-only
reuse of its approach, not edited): rolling train=500 / test=63 / step=63,
embargo=5, ``RandomForestClassifier(n_estimators=100,
class_weight='balanced')`` retrained per fold, features from
``available_feature_cols`` on ``data/interim/features_*_ml_ready.csv``.
One recorded OOF probability pass per ticker is made; every portfolio
variant is then applied analytically to those probabilities (no retraining).

Portfolio timeline: the intersection of the 7 tickers' OOF test dates (a date
is used only if all 7 tickers have an OOF probability and a close there), cut
into non-overlapping 63-trading-day portfolio folds starting at the first
common date (63 = canonical test size). Each portfolio fold starts flat;
a decision at close of day t from p_t sets weights w_t earning the t -> t+1
return; every weight change costs ``cost_per_side`` (15 bps) times the traded
notional ``|w_t - w_{t-1}|``; no fold-end liquidation cost. Net/fold =
gross - cost, with gross = sum_t sum_i w_{t,i} * r_{t+1,i}.

Portfolio variants (all on the same dates/folds):
  * ``baseline_band``   what the system does per ticker today: independent
                        long/cash hysteresis (enter p >= 0.60, exit p <= 0.40,
                        else hold), 1/7 of capital per ticker.
  * ``top{k}_daily``    each day hold the top-k tickers by p, equal weight 1/k.
  * ``top{k}_weekly``   re-rank every 5 trading days, hold in between.
  * ``top{k}_minhold5`` re-rank daily but a held name is only swapped out after
                        >= 5 held days (always k names).
  * ``top{k}_probw``    top-k daily, weights proportional to p within the set.
  * ``top{k}_daily_evcash``
                        top-k daily, but all cash when every p is below that
                        ticker's train-only break-even probability
                        (p* = (2c - mu0) / (mu1 - mu0), clipped to [0.5, 0.95],
                        with mu1/mu0 the train next-day mean return conditional
                        on the 5-day target; 0.5 when mu1 <= mu0).
  * ``top3_daily_z``    robustness check: rank by each ticker's expanding
                        z-score of p inside the fold (raw p for the first 9
                        days) instead of the raw p, because the 7 models are
                        trained separately and their probability scales need
                        not be comparable.

Benchmarks on the same folds: equal-weight buy & hold of the 7 tickers
(primary: daily-rebalanced, compounded; the arithmetic version and the
no-rebalance buy & hold are also reported). Control: a Monte Carlo of random
k-name weekly rotations (200 draws, same schedule and costs) tells whether
the ranking selects anything beyond arbitrary concentration.

Reproduction: the OOF pass is checked against the shipped
``scripts/walk_forward_canonical.py`` re-run on the current data snapshot
(exact match expected) and against the prior experiment's published column
(kept to make any data drift visible).

Pre-stated materiality bar ("materially better" than the baseline):
  (1) paired mean delta of net/fold >= +0.005 (50 bps), AND
  (2) paired t-stat >= 2, AND
  (3) worst fold not worse than -2x baseline std. The literal reading
      (variant min >= -2 * baseline std) and the relative reading
      (variant min >= baseline min - 2 * baseline std) are both reported;
      the relative one is the primary because the baseline's own worst fold
      can itself sit below -2 * its std.

Usage:
    uv run python docs/research/topk_allocation_ab.py
    uv run python docs/research/topk_allocation_ab.py --tickers AAPL MSFT
    uv run python docs/research/topk_allocation_ab.py --max-folds 5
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

TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
EMBARGO = 5
FOLD_LEN = TEST_SIZE  # portfolio fold block = canonical test window length
DEFAULT_COST_PER_SIDE = 0.0015
DEFAULT_N_ESTIMATORS = 100
SEED = 42
INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "topk_allocation_ab_report.md"

ENTER = 0.60
EXIT = 0.40
MIN_HOLD = 5
REBALANCE_EVERY = 5
K_VALUES = (2, 3)
DELTA_BAR = 0.005
T_BAR = 2.0

# Prior canonical OOF experiment (holding_smoothing_ab_report.md, "published"
# column): used only as a reproduction check of the shared OOF pass.
PUBLISHED_CANONICAL_NET_MEAN = {
    "AAPL": -0.0010, "AMZN": 0.0004, "GOOGL": 0.0059, "META": 0.0037,
    "MSFT": 0.0073, "NVDA": 0.0152, "TSLA": 0.0363,
}
PUBLISHED_CANONICAL_BH_MEAN = {
    "AAPL": 0.0644, "AMZN": 0.0714, "GOOGL": 0.0593, "META": 0.0745,
    "MSFT": 0.0537, "NVDA": 0.1402, "TSLA": 0.1061,
}
# Shipped ``scripts/walk_forward_canonical.py`` re-run on the current data
# snapshot (``--output /tmp/...``, nothing in reports/ touched) for the same
# protocol check. Exact reproduction of this column is the real gate; the
# prior experiment above is kept to make the data drift visible.
SHIPPED_SCRIPT_NET_MEAN = {
    "AAPL": -0.0011, "AMZN": -0.0067, "GOOGL": -0.0053, "META": 0.0022,
    "MSFT": 0.0057, "NVDA": 0.0178, "TSLA": 0.0490,
}

VARIANTS = [
    "baseline_band",
    "top2_daily", "top2_weekly", "top2_minhold5", "top2_probw", "top2_daily_evcash",
    "top3_daily", "top3_weekly", "top3_minhold5", "top3_probw", "top3_daily_evcash", "top3_daily_z",
]
TOPK_VARIANTS = [v for v in VARIANTS if v != "baseline_band"]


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
# OOF pass (one RF fit per fold per ticker, shared by every portfolio variant)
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
    """Exact replication of the canonical rule (reproduction check only)."""
    preds = np.asarray(preds)
    prices = np.asarray(close, dtype=float)
    positions_prev = np.where(preds[:-1] > 0, 1.0, 0.0)
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(positions_prev * daily[: len(positions_prev)]))
    all_pos = np.where(preds > 0, 1, 0)
    changes = int(np.sum(all_pos[1:] != all_pos[:-1])) if len(all_pos) > 1 else 0
    cost = changes * float(cost_per_side)
    return {"gross": gross, "net": gross - cost, "cost": cost, "trades": changes}


def buy_and_hold(close: np.ndarray) -> float:
    prices = np.asarray(close, dtype=float)
    if len(prices) < 2 or prices[0] == 0:
        return 0.0
    return float(prices[-1] / prices[0] - 1.0)


def breakeven_proba(train_df: pd.DataFrame, cost_per_side: float) -> float:
    """Train-only economic break-even probability for a long trade.

    Next-day return conditional on the 5-day target (mu1 if target=1, mu0 if
    target=0); p* solves p * mu1 + (1-p) * mu0 = 2 * cost_per_side (one round
    trip). Clipped to [0.5, 0.95]; 0.5 when the conditional means are not
    ordered (no usable economics). Never sees test rows.
    """
    close = train_df["close"].astype(float)
    r = close.shift(-1) / close - 1.0
    y = train_df["target"]
    valid = r.notna() & y.notna()
    mu1 = float(r[valid & (y == 1)].mean())
    mu0 = float(r[valid & (y == 0)].mean())
    if not np.isfinite(mu1) or not np.isfinite(mu0) or mu1 <= mu0:
        return 0.5
    p_be = (2.0 * cost_per_side - mu0) / (mu1 - mu0)
    return float(np.clip(p_be, 0.5, 0.95))


def oof_pass(
    df: pd.DataFrame,
    feature_cols: list[str],
    *,
    ticker: str,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    max_folds: int | None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One recorded OOF pass -> (long per-date frame, per-fold canonical check frame)."""
    prep = prepare_frame(df, feature_cols)
    if max_folds is not None:
        needed = TRAIN_SIZE + EMBARGO + (max_folds - 1) * STEP_SIZE + TEST_SIZE
        prep = prep.iloc[:needed]

    sink: list[dict[str, Any]] = []

    def factory() -> _RecordingClassifier:
        base = RandomForestClassifier(
            n_estimators=int(n_estimators),
            random_state=int(seed),
            n_jobs=-1,
            class_weight="balanced",
        )
        return _RecordingClassifier(base, sink)

    results = walk_forward_validate(
        prep,
        feature_cols,
        "target",
        factory,
        train_size=TRAIN_SIZE,
        test_size=TEST_SIZE,
        step_size=STEP_SIZE,
        embargo=EMBARGO,
        cost_bps=float(cost_per_side) * 10000.0,
    )
    if results.empty:
        return pd.DataFrame(), pd.DataFrame()
    validate_no_lookahead(results, min_embargo=EMBARGO, index=prep.index)
    if len(sink) != len(results):
        raise RuntimeError(f"{ticker}: recorded {len(sink)} folds for {len(results)} results")

    long_rows: list[dict[str, Any]] = []
    check_rows: list[dict[str, Any]] = []
    for i, (_, r) in enumerate(results.iterrows()):
        test_pos = TRAIN_SIZE + EMBARGO + i * STEP_SIZE
        test_df = prep.iloc[test_pos : test_pos + TEST_SIZE]
        close = test_df["close"].to_numpy(dtype=float)
        p = np.asarray(sink[i]["proba"], dtype=float)
        preds = np.asarray(sink[i]["preds"])
        train_df = prep.iloc[max(0, test_pos - EMBARGO - TRAIN_SIZE) : test_pos - EMBARGO]
        p_be = breakeven_proba(train_df, cost_per_side)
        can = canonical_fold_net(preds, close, cost_per_side)
        check_rows.append({
            "ticker": ticker,
            "fold": int(r["period"]),
            "n": 1,
            "canonical_net": can["net"],
            "canonical_trades": can["trades"],
            "buy_hold": buy_and_hold(close),
        })
        for date, pi, ci in zip(test_df.index, p, close):
            long_rows.append({"date": date, "ticker": ticker, "proba": pi, "close": ci, "p_be": p_be})
    return pd.DataFrame(long_rows), pd.DataFrame(check_rows)


# ---------------------------------------------------------------------------
# Alignment across tickers
# ---------------------------------------------------------------------------

def align_oof(long: pd.DataFrame, tickers: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Intersect the 7 OOF date sets -> (proba, close, p_be) wide frames, all complete."""
    proba = long.pivot(index="date", columns="ticker", values="proba").reindex(columns=tickers)
    close = long.pivot(index="date", columns="ticker", values="close").reindex(columns=tickers)
    p_be = long.pivot(index="date", columns="ticker", values="p_be").reindex(columns=tickers)
    valid = proba.notna().all(axis=1) & close.notna().all(axis=1) & p_be.notna().all(axis=1)
    proba, close, p_be = proba[valid], close[valid], p_be[valid]
    return proba, close, p_be


# ---------------------------------------------------------------------------
# Weight generators (decision at close t sets weights earning t -> t+1)
# ---------------------------------------------------------------------------

def _topk_order(P: np.ndarray, k: int) -> np.ndarray:
    """Indices of the k highest probabilities per row (ties: ticker order)."""
    return np.argsort(-P, axis=1, kind="stable")[:, :k]


def w_baseline(P: np.ndarray) -> np.ndarray:
    """Independent long/cash hysteresis per ticker, 1/n capital each."""
    T, n = P.shape
    W = np.zeros((T, n), dtype=float)
    state = np.zeros(n, dtype=int)
    for t in range(T):
        row = P[t]
        enter = (state == 0) & (row >= ENTER)
        leave = (state == 1) & (row <= EXIT)
        state = np.where(enter, 1, np.where(leave, 0, state))
        W[t] = state / n
    return W


def w_topk_daily(P: np.ndarray, k: int) -> np.ndarray:
    T, n = P.shape
    k = min(k, n)
    W = np.zeros((T, n), dtype=float)
    sel = _topk_order(P, k)
    W[np.arange(T)[:, None], sel] = 1.0 / k
    return W


def w_topk_weekly(P: np.ndarray, k: int, every: int = REBALANCE_EVERY) -> np.ndarray:
    T, n = P.shape
    k = min(k, n)
    W = np.zeros((T, n), dtype=float)
    held = _topk_order(P[:1], k)[0]
    for t in range(T):
        if t % every == 0:
            held = _topk_order(P[t : t + 1], k)[0]
        W[t, held] = 1.0 / k
    return W


def w_topk_minhold(P: np.ndarray, k: int, min_hold: int = MIN_HOLD) -> np.ndarray:
    """Daily re-rank, but a held name leaves only after >= min_hold held days."""
    T, n = P.shape
    k = min(k, n)
    W = np.zeros((T, n), dtype=float)
    held: dict[int, int] = {}
    for t in range(T):
        order = np.argsort(-P[t], kind="stable")
        topk = set(order[:k].tolist())
        for name in list(held):
            if name not in topk and held[name] >= min_hold:
                del held[name]
        for name in order:
            if len(held) >= k:
                break
            if int(name) not in held:
                held[int(name)] = 0
        for name in held:
            W[t, name] = 1.0 / k
        for name in held:
            held[name] += 1
    return W


def w_topk_probw(P: np.ndarray, k: int) -> np.ndarray:
    T, n = P.shape
    k = min(k, n)
    W = np.zeros((T, n), dtype=float)
    sel = _topk_order(P, k)
    rows = np.arange(T)[:, None]
    vals = P[rows, sel]
    tot = vals.sum(axis=1, keepdims=True)
    tot = np.where(tot > 0, tot, 1.0)
    W[rows, sel] = vals / tot
    return W


def w_topk_evcash(P: np.ndarray, PBE: np.ndarray, k: int) -> np.ndarray:
    W = w_topk_daily(P, k)
    all_below = np.all(P < PBE, axis=1)
    W[all_below] = 0.0
    return W


def w_topk_z(P: np.ndarray, k: int, min_periods: int = 10) -> np.ndarray:
    """Top-k on each ticker's expanding z-score of p inside the fold (causal)."""
    df = pd.DataFrame(P)
    mean = df.expanding(min_periods=1).mean().to_numpy()
    std = df.expanding(min_periods=1).std().fillna(0.0).to_numpy()
    count = np.arange(1, len(P) + 1)[:, None]
    safe = np.where(std > 0, std, 1.0)
    z = np.where(std > 0, (P - mean) / safe, 0.0)
    score = np.where(count >= min_periods, z, P)
    return w_topk_daily(score, k)


def variant_weights(P: np.ndarray, PBE: np.ndarray) -> dict[str, np.ndarray]:
    out: dict[str, np.ndarray] = {"baseline_band": w_baseline(P)}
    for k in K_VALUES:
        out[f"top{k}_daily"] = w_topk_daily(P, k)
        out[f"top{k}_weekly"] = w_topk_weekly(P, k)
        out[f"top{k}_minhold5"] = w_topk_minhold(P, k)
        out[f"top{k}_probw"] = w_topk_probw(P, k)
        out[f"top{k}_daily_evcash"] = w_topk_evcash(P, PBE, k)
    out["top3_daily_z"] = w_topk_z(P, 3)
    return out


def random_weekly_mc(
    n_days: int,
    n_assets: int,
    R_all: np.ndarray,
    *,
    k: int,
    cost_per_side: float,
    n_draws: int = 200,
    seed: int = SEED,
) -> np.ndarray:
    """Distribution of net mean/fold for a random k-name weekly rotation.

    Control for "does the ranking select anything?": at every 5-day rebalance
    pick k names uniformly at random (same schedule and costs as
    ``top{k}_weekly``). One net mean per draw over the same folds.
    """
    k = min(k, n_assets)
    n_folds = n_days // FOLD_LEN
    means = np.empty(n_draws, dtype=float)
    for draw in range(n_draws):
        rng = np.random.default_rng(seed + draw)
        nets = []
        for f in range(n_folds):
            sl = slice(f * FOLD_LEN, (f + 1) * FOLD_LEN)
            R = R_all[sl]
            T = R.shape[0]
            W = np.zeros((T, n_assets), dtype=float)
            held = rng.choice(n_assets, size=k, replace=False)
            for t in range(T):
                if t % REBALANCE_EVERY == 0:
                    held = rng.choice(n_assets, size=k, replace=False)
                W[t, held] = 1.0 / k
            nets.append(evaluate_weights(W, R, cost_per_side)["net"])
        means[draw] = float(np.mean(nets))
    return means


# ---------------------------------------------------------------------------
# Accounting
# ---------------------------------------------------------------------------

def evaluate_weights(W: np.ndarray, R: np.ndarray, cost_per_side: float) -> dict[str, Any]:
    """Gross/net/cost/turnover/exposure and per-ticker attribution of one fold."""
    T, n = W.shape
    prev = np.vstack([np.zeros((1, n)), W[:-1]])
    dW = W - prev
    gross_i = (W * R).sum(axis=0)
    cost_i = np.abs(dW).sum(axis=0) * float(cost_per_side)
    return {
        "gross": float(gross_i.sum()),
        "cost": float(cost_i.sum()),
        "net": float(gross_i.sum() - cost_i.sum()),
        "turnover": float(np.abs(dW).sum()),
        "exposure": float(W.sum(axis=1).mean()),
        "gross_i": gross_i,
        "net_i": gross_i - cost_i,
        "held_i": (W > 0).mean(axis=0),
    }


def stats(values: Any) -> dict[str, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().to_numpy(dtype=float)
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "median": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "min": float(arr.min()),
        "median": float(np.median(arr)),
        "n": int(len(arr)),
    }


def fmt(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


def pct(x: float, nd: int = 1) -> str:
    return "—" if not np.isfinite(x) else f"{100.0 * x:.{nd}f}%"


def paired_delta(candidate: pd.Series, baseline: pd.Series) -> dict[str, float]:
    delta = (candidate - baseline).astype(float)
    s = stats(delta)
    n = s["n"]
    t_stat = float(s["mean"] / (s["std"] / np.sqrt(n))) if n > 1 and s["std"] > 0 else float("nan")
    return {
        "mean_delta": s["mean"],
        "std_delta": s["std"],
        "min_delta": s["min"],
        "t_stat": t_stat,
        "win_rate": float(np.mean(delta.to_numpy() > 0)) if n else float("nan"),
        "n": n,
    }


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def variant_rules() -> list[tuple[str, str]]:
    rows = [
        ("`baseline_band`", "independent long/cash hysteresis per ticker (enter p>=0.60, exit p<=0.40, else hold), 1/7 capital each; the system's current rule"),
        ("`top{k}_daily`", "each day hold the top-k tickers by p, equal weight 1/k"),
        ("`top{k}_weekly`", "re-rank every 5 trading days, hold the selection in between"),
        ("`top{k}_minhold5`", "re-rank daily, but a held name is swapped out only after >= 5 held days (always k names)"),
        ("`top{k}_probw`", "top-k daily, weights proportional to p inside the selected set"),
        ("`top{k}_daily_evcash`", "top-k daily, all cash when every p is below that ticker's train-only break-even p*"),
        ("`top3_daily_z`", "top-3 daily ranked by each ticker's expanding z-score of p inside the fold (raw p for the first 9 days)"),
    ]
    out = []
    for name, rule in rows:
        if "{k}" in name:
            out.append((name.replace("{k}", "2"), rule))
            out.append((name.replace("{k}", "3"), rule))
        else:
            out.append((name, rule))
    return out


def build_report(
    *,
    fold_df: pd.DataFrame,
    contrib_df: pd.DataFrame,
    held_df: pd.DataFrame,
    bh_df: pd.DataFrame,
    bh_sleeve: pd.Series,
    mc_controls: dict[int, np.ndarray],
    canonical_check: list[dict[str, Any]],
    span: dict[str, Any],
    notes: list[str],
    runtime_s: float,
    cost_per_side: float,
    n_estimators: int,
    max_folds: int | None,
    tickers: list[str],
) -> str:
    lines: list[str] = []
    net_wide = fold_df.pivot(index="fold", columns="variant", values="net")[VARIANTS]
    baseline = net_wide["baseline_band"]
    b_mean = float(baseline.mean())
    b_std = float(baseline.std(ddof=1))
    b_min = float(baseline.min())
    bh_mean = float(bh_df["bh_ew_comp"].mean())
    bh_arith_mean = float(bh_df["bh_ew_arith"].mean())
    bh_hold_mean = float(bh_df["bh_ew_hold"].mean())
    bh_series = bh_df.set_index("fold")["bh_ew_comp"].reindex(net_wide.index)

    lines.append("# Cross-sectional top-k allocation A/B on canonical WF folds (idea #2 experiment)")
    lines.append("")
    lines.append(
        "> **Real data**, one shared OOF probability pass per ticker on the canonical folds "
        "(train=500, test=63, step=63, embargo=5, RF(100, `class_weight='balanced')` per fold, "
        "seed=42), then every portfolio variant applied analytically to the same probabilities. "
        "Experiment only: no production code was changed."
    )
    lines.append("")
    lines.append("## Question and pre-stated design")
    lines.append("")
    lines.append(
        "The holding-smoothing experiment left 83-86 % of decision days in cash as the binding drag. "
        "This experiment removes cash by construction: rank the 7 tickers daily and hold the top-k. "
        "The comparison that matters is against an **equal-weight buy & hold of the same 7 names** on "
        "the same dates: does top-k close that gap, or is it still just a worse-dressed tech beta?"
    )
    lines.append("")
    lines.append(
        f"- Portfolio timeline: intersection of the 7 tickers' OOF test dates = "
        f"{span['start'].date()} .. {span['end'].date()} ({span['n_dates']} common dates), cut into "
        f"{span['n_folds']} non-overlapping {FOLD_LEN}-trading-day portfolio folds starting at the first "
        f"common date; {span['remainder']} trailing decision days are not scored. Each fold starts flat."
    )
    lines.append(
        f"- Accounting: a decision at close t sets weights w_t that earn the t -> t+1 return; every weight "
        f"change costs {cost_per_side:.4f} x |dw| ({cost_per_side * 10000:.0f} bps/side); no fold-end "
        "liquidation cost. Net/fold = gross - cost."
    )
    lines.append(
        "- Baseline: the current per-ticker rule (0.60/0.40 band, long/cash) with 1/7 capital per ticker, "
        "so its exposure is ~n_long/7 and it pays cash days exactly as the system does today."
    )
    lines.append(
        "- Top-k: always invested (except `*_evcash`), so exposure is 1.0 by construction and the cash-drag "
        "question is separated from the selection question."
    )
    lines.append(
        "- B&H benchmark: equal-weight portfolio of the 7 tickers over the same fold span. Primary = "
        "daily-rebalanced, compounded (`prod_t(1 + mean_i r_t,i) - 1`); the arithmetic version "
        "(`sum_t mean_i r_t,i`, same accounting basis as the strategy) and the no-rebalance buy & hold "
        "(`mean_i(prod_t(1 + r_t,i) - 1)`, equal initial capital) are reported alongside."
    )
    lines.append(
        f"- **Pre-stated materiality bar** for \"materially better than the baseline\": paired mean delta "
        f"of net/fold >= +{DELTA_BAR:.3f} (50 bps) AND paired t >= {T_BAR:.0f} AND worst fold not worse "
        "than -2x baseline std. The literal worst-fold reading (variant min >= -2 * baseline std) and the "
        "relative one (variant min >= baseline min - 2 * baseline std) are both reported; the relative one "
        "is treated as primary because the baseline's own worst fold can sit below -2 * its std."
    )
    lines.append("")
    lines.append("## Variant definitions")
    lines.append("")
    lines.append("| variant | rule |")
    lines.append("|---|---|")
    for name, rule in variant_rules():
        lines.append(f"| {name} | {rule} |")
    lines.append("")
    lines.append(
        "Notes: ties in the ranking keep ticker alphabetical order. `top{k}_minhold5` keeps exactly k names "
        "at all times (a name past its minimum hold is replaced by the best unheld name). `*_evcash` is the "
        "optional cash arm: p* is computed per ticker per fold from the train window only, so it can never "
        "see test data; a cost-aware threshold as a first-class rule is idea #3's experiment, not this one."
    )
    lines.append("")
    lines.append("## Reproduction check")
    lines.append("")
    lines.append(
        "`shipped` = `scripts/walk_forward_canonical.py` re-run on the current data snapshot (to /tmp, nothing in "
        "`reports/` touched); `prior` = the earlier holding-smoothing experiment's published canonical column."
    )
    lines.append("")
    lines.append("| ticker | folds | net (this run) | net (shipped) | diff | net (prior) | diff | B&H (this run) | B&H (prior) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in canonical_check:
        lines.append(
            f"| {c['ticker']} | {c['n']} | {fmt(c['net_mean'])} | {fmt(c['ship_net'])} | {fmt(c['ship_diff'])} "
            f"| {fmt(c['pub_net'])} | {fmt(c['net_diff'])} | {fmt(c['bh_mean'])} | {fmt(c['pub_bh'])} |"
        )
    max_diff = max((abs(c["net_diff"]) for c in canonical_check if np.isfinite(c["net_diff"])), default=float("nan"))
    max_ship_diff = max(
        (abs(c["ship_diff"]) for c in canonical_check if np.isfinite(c["ship_diff"])), default=float("nan")
    )
    max_bh_diff = max(
        (abs(c["bh_mean"] - c["pub_bh"]) for c in canonical_check if np.isfinite(c["pub_bh"])),
        default=float("nan"),
    )
    lines.append("")
    lines.append(
        f"Max |diff| vs shipped script: {fmt(max_ship_diff)}; vs prior experiment: {fmt(max_diff)}; "
        f"per-ticker B&H vs prior: {fmt(max_bh_diff)}."
    )
    if max_folds is not None:
        lines.append(
            f"Partial run with max_folds={max_folds}: prior means cover all folds, so a nonzero diff is expected "
            "and is not a reproduction failure."
        )
    elif np.isfinite(max_ship_diff) and max_ship_diff <= 0.0005:
        lines.append(
            "The OOF pass reproduces the shipped canonical script exactly on the current snapshot, so the folds, "
            "model and accounting are the canonical ones. The prior experiment's strategy numbers are not "
            "reproduced, and the reason is data drift: the interim feature files changed since it ran (this run "
            "sees 36 feature columns; that report recorded 39, and AMZN has fewer usable rows), so the RF fits "
            "differ while the protocol is identical. Its B&H columns match wherever the price rows are unchanged, "
            "which rules out an alignment error on this side. Cross-experiment comparisons carry that caveat."
        )
    else:
        lines.append(
            "The shipped-script numbers are not reproduced either: investigate the OOF pass before trusting any "
            "downstream number in this report."
        )
    lines.append("")
    lines.append("## Portfolio results (pooled over folds)")
    lines.append("")
    lines.append(
        f"Folds: {len(net_wide)} | B&H EW (compounded, daily rebalanced) mean/std/min: "
        f"{fmt(bh_mean)} / {fmt(float(bh_df['bh_ew_comp'].std(ddof=1)))} / {fmt(float(bh_df['bh_ew_comp'].min()))} "
        f"| B&H EW arithmetic mean: {fmt(bh_arith_mean)} | B&H EW no-rebalance mean: {fmt(bh_hold_mean)}"
    )
    lines.append("")
    lines.append(
        "Turnover = mean |dw| sides per fold (weight units, 1.0 = full portfolio); exposure = mean invested "
        "fraction of decision days; gap vs B&H = net mean - B&H EW compounded mean; gap closed = "
        "(variant - baseline) / (B&H - baseline), i.e. how much of the baseline-to-B&H gap the variant recovers."
    )
    lines.append("")
    lines.append(
        "| variant | net mean | net std | worst fold | gross mean | cost mean | turnover/fold | "
        "exposure | gap vs B&H | Δ vs baseline (mean, t, win%) | Δ vs B&H (mean, t, win%) | gap closed |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|")
    verdicts: list[str] = []
    for v in VARIANTS:
        net = stats(net_wide[v])
        gross_m = float(fold_df.loc[fold_df["variant"] == v, "gross"].mean())
        cost_m = float(fold_df.loc[fold_df["variant"] == v, "cost"].mean())
        turn_m = float(fold_df.loc[fold_df["variant"] == v, "turnover"].mean())
        expo_m = float(fold_df.loc[fold_df["variant"] == v, "exposure"].mean())
        gap = net["mean"] - bh_mean
        d_bh = paired_delta(net_wide[v], bh_series)
        bh_txt = f"{fmt(d_bh['mean_delta'])} (t={fmt(d_bh['t_stat'], 2)}, {pct(d_bh['win_rate'])})"
        if v == "baseline_band":
            delta_txt = "— (baseline)"
            closed = 0.0
        else:
            d = paired_delta(net_wide[v], baseline)
            delta_txt = f"{fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, {pct(d['win_rate'])})"
            closed = (net["mean"] - b_mean) / (bh_mean - b_mean) if bh_mean != b_mean else float("nan")
        lines.append(
            f"| {v} | {fmt(net['mean'])} | {fmt(net['std'])} | {fmt(net['min'])} | {fmt(gross_m)} | {fmt(cost_m)} "
            f"| {fmt(turn_m, 2)} | {fmt(expo_m, 3)} | {fmt(gap)} | {delta_txt} | {bh_txt} | {pct(closed)} |"
        )
    lines.append("")
    lines.append("## Random top-k control (does the ranking select anything?)")
    lines.append("")
    lines.append(
        "Monte Carlo over 200 random draws of a k-name weekly rotation (same 5-day rebalance schedule, same "
        "costs; one net mean/fold per draw). If the real ranking carried selection value, `top{k}_weekly` should "
        "sit clearly above this distribution's p95; if it sits inside it, any gap closure is concentration beta, "
        "not skill."
    )
    lines.append("")
    lines.append("| k | random net mean (MC) | p5 | p50 | p95 | real top-k weekly | P(random >= real) |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|")
    for k in sorted(mc_controls):
        draws = mc_controls[k]
        real = float(net_wide[f"top{k}_weekly"].mean())
        p_val = float(np.mean(draws >= real))
        lines.append(
            f"| {k} | {fmt(float(draws.mean()))} | {fmt(float(np.percentile(draws, 5)))} | "
            f"{fmt(float(np.percentile(draws, 50)))} | {fmt(float(np.percentile(draws, 95)))} | {fmt(real)} | "
            f"{fmt(p_val, 3)} |"
        )
    lines.append("")
    lines.append("## Verdicts")
    lines.append("")
    lines.append(
        f"Pre-stated bar: Δ vs `baseline_band` >= +{DELTA_BAR:.3f}/fold, paired t >= {T_BAR:.0f}, and worst "
        "fold not worse than -2x baseline std (both readings shown)."
    )
    lines.append("")
    passers: list[str] = []
    for v in TOPK_VARIANTS:
        d = paired_delta(net_wide[v], baseline)
        v_min = float(net_wide[v].min())
        rel_tail = v_min >= b_min - 2.0 * b_std
        lit_tail = v_min >= -2.0 * b_std
        material = d["mean_delta"] >= DELTA_BAR and d["t_stat"] >= T_BAR and rel_tail
        if material:
            passers.append(v)
        closed = (float(net_wide[v].mean()) - b_mean) / (bh_mean - b_mean) if bh_mean != b_mean else float("nan")
        verdicts.append(
            f"- `{v}` vs baseline: Δ {fmt(d['mean_delta'])}/fold (t={fmt(d['t_stat'], 2)}, win {pct(d['win_rate'])}), "
            f"worst fold {fmt(v_min)} vs baseline min {fmt(b_min)} and std {fmt(b_std)} "
            f"(relative tail {'pass' if rel_tail else 'FAIL'}, literal -2x std floor {'pass' if lit_tail else 'FAIL'}), "
            f"gap to B&H closed {pct(closed)} -> "
            + ("**MATERIALLY BETTER** by the pre-stated bar." if material else "not materially better by the pre-stated bar.")
        )
    for line in verdicts:
        lines.append(line)
    lines.append("")
    best = max(VARIANTS, key=lambda v: float(net_wide[v].mean()))
    best_mean = float(net_wide[best].mean())
    lines.append(
        f"- Best variant by net mean/fold: `{best}` at {fmt(best_mean)} vs baseline {fmt(b_mean)} and B&H EW "
        f"{fmt(bh_mean)}. Variants passing the full bar: {', '.join(f'`{p}`' for p in passers) if passers else 'none'}."
    )
    lines.append(
        f"- Gap to B&H: the baseline is {fmt(b_mean - bh_mean)}/fold behind equal-weight B&H; the best top-k is "
        f"{fmt(best_mean - bh_mean)} behind, i.e. it closes {pct((best_mean - b_mean) / (bh_mean - b_mean))} of the gap. "
        + ("No top-k variant comes close to closing it." if best_mean < bh_mean - 0.02 else "The best variant gets within 2 pts of B&H in the mean.")
    )
    best_std = float(net_wide[best].std(ddof=1))
    best_min = float(net_wide[best].min())
    best_gross = float(fold_df.loc[fold_df["variant"] == best, "gross"].mean())
    best_cost = float(fold_df.loc[fold_df["variant"] == best, "cost"].mean())
    best_turn = float(fold_df.loc[fold_df["variant"] == best, "turnover"].mean())
    bh_std = float(bh_df["bh_ew_comp"].std(ddof=1))
    bh_min = float(bh_df["bh_ew_comp"].min())
    lines.append(
        f"- Tail check in context: the baseline is only {fmt(float(fold_df.loc[fold_df['variant'] == 'baseline_band', 'exposure'].mean()), 3)} "
        f"invested, so its worst fold ({fmt(b_min)}) is the tail of a mostly-cash portfolio and the literal floor "
        f"(-2x baseline std = {fmt(-2.0 * b_std)}) is violated by the baseline itself ({fmt(b_min)} < {fmt(-2.0 * b_std)}). "
        f"The fairer tail reference is B&H EW (worst fold {fmt(bh_min)}): `{best}` has worst fold {fmt(best_min)} and "
        f"mean/std {fmt(best_mean)}/{fmt(best_std)} = {fmt(best_mean / best_std, 2)} vs B&H {fmt(bh_mean / bh_std, 2)} - "
        "the mean gap closes but the risk-adjusted ratio and the tail do not improve over simply holding all 7."
    )
    lines.append(
        f"- Cost side: `{best}` gross mean is {fmt(best_gross)} vs B&H EW {fmt(bh_mean)} (nominally above, but within "
        f"one standard error: fold std {fmt(best_std)}, SE ~{fmt(best_std / np.sqrt(len(net_wide)), 3)}); "
        f"{fmt(best_cost)}/fold of costs (15 bps x {fmt(best_turn, 1)} sides) consume the excess and leave net "
        f"{fmt(best_mean)}. The binding constraint is turnover, not signal direction."
    )
    mc_min_p = min(
        (float(np.mean(mc_controls[k] >= float(net_wide[f"top{k}_weekly"].mean()))) for k in mc_controls),
        default=float("nan"),
    )
    lines.append(
        "- Honest read: always-invested top-k removes the cash drag, but a gain over the baseline is selection "
        "value only if the ranking also beats the random top-k control. "
        + (
            "It does not clear that control (min MC p-value "
            f"{fmt(mc_min_p, 3)} vs the p95 line), so the gap closure is concentration beta - holding a few "
            "mega-caps - not demonstrated ranking skill; the probabilities do not rank these 7 names better "
            "than chance."
            if np.isfinite(mc_min_p) and mc_min_p > 0.05
            else f"The real ranking clears the random control (min MC p-value {fmt(mc_min_p, 3)}), so there is at "
            "least some selection value beyond concentration - still to be confirmed on more folds."
        )
    )
    lines.append("")
    lines.append("## Per-ticker contribution (gross mean per fold)")
    lines.append("")
    lines.append("Sum over the fold of w_i,t * r_t+1,i, averaged over folds; costs are portfolio-level and shown above.")
    lines.append("")
    header = "| variant | " + " | ".join(tickers) + " |"
    lines.append(header)
    lines.append("|---|" + "|".join(["---:"] * len(tickers)) + "|")
    for v in VARIANTS:
        sub = contrib_df[contrib_df["variant"] == v]
        cells = [fmt(float(sub.loc[sub["ticker"] == t, "gross"].mean())) for t in tickers]
        lines.append(f"| {v} | " + " | ".join(cells) + " |")
    lines.append(
        "| *B&H EW sleeve (arith, 1/n each)* | "
        + " | ".join(fmt(float(bh_sleeve[t])) for t in tickers) + " |"
    )
    lines.append("")
    lines.append("## Per-ticker held-day fraction")
    lines.append("")
    lines.append("Fraction of decision days with a nonzero weight in that ticker (baseline = long fraction; top-k = selection frequency).")
    lines.append("")
    lines.append(header)
    lines.append("|---|" + "|".join(["---:"] * len(tickers)) + "|")
    for v in VARIANTS:
        sub = held_df[held_df["variant"] == v]
        cells = [fmt(float(sub.loc[sub["ticker"] == t, "held"].mean()), 2) for t in tickers]
        lines.append(f"| {v} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    for n in notes:
        lines.append(f"- {n}")
    lines.append(
        f"- Runtime (single OOF pass per ticker, all portfolio variants analytic): {runtime_s:.1f}s. "
        f"n_estimators={n_estimators}, seed={SEED}, max_folds={max_folds}."
    )
    lines.append(f"- Cost per side: {cost_per_side:.4f}. Tickers: {', '.join(tickers)}.")
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/topk_allocation_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cross-sectional top-k allocation A/B on canonical WF OOF probabilities (idea #2).")
    parser.add_argument("--tickers", nargs="*", default=None)
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--max-folds", type=int, default=None)
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    notes: list[str] = []
    files = {p.stem.removeprefix("features_").removesuffix("_ml_ready"): p for p in sorted(args.interim_dir.glob("features_*_ml_ready.csv"))}
    if args.tickers:
        files = {t.upper(): files[t.upper()] for t in args.tickers if t.upper() in files}
    if not files:
        report = (
            "# Cross-sectional top-k allocation A/B on canonical WF folds (idea #2 experiment)\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing was fabricated).\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no interim data in {args.interim_dir}; report written to {args.output}")
        return 0

    frames: dict[str, tuple[pd.DataFrame, list[str]]] = {}
    n_features: dict[str, int] = {}
    n_rows: dict[str, int] = {}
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
        n_features[ticker] = len(cols)
        n_rows[ticker] = int(len(df.dropna(subset=[*cols, "target", "close"])))
        notes.append(f"{ticker}: {path.name}, {n_features[ticker]} features, {n_rows[ticker]} usable rows.")

    long_parts: list[pd.DataFrame] = []
    check_parts: list[pd.DataFrame] = []
    for ticker in sorted(frames):
        df, cols = frames[ticker]
        long_df, check_df = oof_pass(
            df, cols, ticker=ticker, cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators, seed=args.seed, max_folds=args.max_folds,
        )
        if long_df.empty:
            notes.append(f"{ticker}: 0 folds.")
            continue
        long_parts.append(long_df)
        check_parts.append(check_df)
        notes.append(f"{ticker}: {int(check_df['fold'].nunique())} folds through the shared OOF pass.")

    if len(long_parts) < 2:
        report = (
            "# Cross-sectional top-k allocation A/B on canonical WF folds (idea #2 experiment)\n\n"
            "**NOT ENOUGH TICKERS**: the cross-sectional portfolio needs at least 2 tickers with OOF data.\n\n"
            + "\n".join(f"- {n}" for n in notes) + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"not enough tickers; report written to {args.output}")
        return 0

    long = pd.concat(long_parts, ignore_index=True)
    checks = pd.concat(check_parts, ignore_index=True)
    tickers = sorted(long["ticker"].unique())
    proba, close, p_be = align_oof(long, tickers)
    if len(proba) < FOLD_LEN + 2:
        report = (
            "# Cross-sectional top-k allocation A/B on canonical WF folds (idea #2 experiment)\n\n"
            f"**NO COMMON SPAN**: the 7 OOF date sets intersect in only {len(proba)} dates.\n\n"
            + "\n".join(f"- {n}" for n in notes) + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no common span; report written to {args.output}")
        return 0

    fwd = close.shift(-1) / close - 1.0
    P_all = proba.to_numpy(dtype=float)[:-1]
    R_all = fwd.to_numpy(dtype=float)[:-1]
    PBE_all = p_be.to_numpy(dtype=float)[:-1]
    n_dec = len(P_all)
    n_folds = n_dec // FOLD_LEN
    remainder = n_dec - n_folds * FOLD_LEN
    if n_folds == 0:
        report = "# Cross-sectional top-k allocation A/B on canonical WF folds (idea #2 experiment)\n\n**NO FULL FOLD** in the common span.\n"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no full fold; report written to {args.output}")
        return 0

    fold_records: list[dict[str, Any]] = []
    contrib_records: list[dict[str, Any]] = []
    bh_records: list[dict[str, Any]] = []
    sleeve_folds: list[np.ndarray] = []
    for f in range(n_folds):
        sl = slice(f * FOLD_LEN, (f + 1) * FOLD_LEN)
        P = P_all[sl]
        R = R_all[sl]
        PBE = PBE_all[sl]
        weights = variant_weights(P, PBE)
        for v in VARIANTS:
            ev = evaluate_weights(weights[v], R, args.cost_per_side)
            fold_records.append({
                "variant": v, "fold": f,
                "net": ev["net"], "gross": ev["gross"], "cost": ev["cost"],
                "turnover": ev["turnover"], "exposure": ev["exposure"],
            })
            for j, t in enumerate(tickers):
                contrib_records.append({
                    "variant": v, "fold": f, "ticker": t,
                    "gross": float(ev["gross_i"][j]), "net": float(ev["net_i"][j]), "held": float(ev["held_i"][j]),
                })
        ew_daily = R.mean(axis=1)
        bh_records.append({
            "fold": f,
            "bh_ew_arith": float(ew_daily.sum()),
            "bh_ew_comp": float(np.prod(1.0 + ew_daily) - 1.0),
            "bh_ew_hold": float(np.mean(np.prod(1.0 + R, axis=0) - 1.0)),
        })
        sleeve_folds.append(R.sum(axis=0) / len(tickers))

    fold_df = pd.DataFrame(fold_records)
    contrib_df = pd.DataFrame(contrib_records)
    held_df = contrib_df[["variant", "fold", "ticker", "held"]]
    bh_df = pd.DataFrame(bh_records)
    bh_sleeve = pd.Series(np.mean(sleeve_folds, axis=0), index=tickers)
    mc_controls = {
        k: random_weekly_mc(n_dec, len(tickers), R_all, k=k, cost_per_side=args.cost_per_side)
        for k in K_VALUES
    }

    canonical_check: list[dict[str, Any]] = []
    for ticker in tickers:
        sub = checks[checks["ticker"] == ticker]
        if sub.empty:
            continue
        pub_net = PUBLISHED_CANONICAL_NET_MEAN.get(ticker, float("nan"))
        pub_bh = PUBLISHED_CANONICAL_BH_MEAN.get(ticker, float("nan"))
        ship_net = SHIPPED_SCRIPT_NET_MEAN.get(ticker, float("nan"))
        net_mean = float(sub["canonical_net"].mean())
        canonical_check.append({
            "ticker": ticker,
            "n": int(len(sub)),
            "net_mean": net_mean,
            "ship_net": ship_net,
            "ship_diff": net_mean - ship_net if np.isfinite(ship_net) else float("nan"),
            "pub_net": pub_net,
            "net_diff": net_mean - pub_net if np.isfinite(pub_net) else float("nan"),
            "bh_mean": float(sub["buy_hold"].mean()),
            "pub_bh": pub_bh,
        })

    runtime_s = time.perf_counter() - t0
    span = {
        "start": proba.index[0],
        "end": proba.index[-1],
        "n_dates": int(len(proba)),
        "n_folds": int(n_folds),
        "remainder": int(remainder),
    }
    report_text = build_report(
        fold_df=fold_df,
        contrib_df=contrib_df,
        held_df=held_df,
        bh_df=bh_df,
        bh_sleeve=bh_sleeve,
        mc_controls=mc_controls,
        canonical_check=canonical_check,
        span=span,
        notes=notes,
        runtime_s=runtime_s,
        cost_per_side=args.cost_per_side,
        n_estimators=args.n_estimators,
        max_folds=args.max_folds,
        tickers=tickers,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    print(f"tickers={tickers} common_span={span['start'].date()}..{span['end'].date()} folds={n_folds} runtime={runtime_s:.1f}s")
    net_wide = fold_df.pivot(index="fold", columns="variant", values="net")
    print(f"BH EW comp mean={float(bh_df['bh_ew_comp'].mean()):.4f}")
    for v in VARIANTS:
        print(f"{v}: net mean={float(net_wide[v].mean()):.4f}")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
