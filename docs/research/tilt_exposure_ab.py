"""Tilt / exposure A/B on canonical WF OOF probabilities: does p add value on top of an always-invested portfolio?

Experiment only (no production code touched). Question: the holding/smoothing
experiment showed the probability-band strategy sits 83-86 % of decision days
in cash and therefore cannot compete with buy & hold in a bull market --
abstention is the drag. This experiment removes abstention by construction:
the portfolio is always fully invested and the OOF probability only TILTS the
allocation around equal weight. The fair B&H benchmark is the equal-weight
always-invested portfolio (same 7 names, same dates, same accounting), so the
question is not "strategy vs cash" but "does p allocate better than 1/n?".

Protocol is identical to ``scripts/walk_forward_canonical.py`` (read-only
reuse of its approach, not edited): rolling train=500 / test=63 / step=63,
embargo=5, ``RandomForestClassifier(n_estimators=100,
class_weight='balanced')`` retrained per fold, features from
``available_feature_cols`` on ``data/interim/features_*_ml_ready.csv``.
One recorded OOF probability pass per ticker is made; every portfolio
variant is then applied analytically to those probabilities (no retraining).

Portfolio timeline: the intersection of the tickers' OOF test dates (a date is
used only if every ticker has an OOF probability and a close there), cut into
non-overlapping 63-trading-day portfolio folds starting at the first common
date. With all 7 tickers the intersection is META's OOF span (it has the
shortest history), so portfolio fold f coincides with META's canonical fold f.
Each portfolio fold starts flat; a decision at close of day t from p_t sets
weights w_t earning the t -> t+1 close-to-close return; every weight change
costs ``cost_per_side`` (15 bps) times the traded notional ``|w_t - w_{t-1}|``;
no fold-end liquidation cost. Net/fold = gross - cost with
gross = sum_t sum_i w_{t,i} * r_{t+1,i}. Weights are target weights: drift
between rebalances is not charged (same convention as
``docs/research/topk_allocation_ab.py`` and the canonical framework).

Variants (all always invested, same dates/folds):
  * ``ew``                w_i = 1/n every day. This IS the B&H benchmark
                          (daily-rebalanced equal weight; the compounded and
                          no-rebalance readings are reported alongside).
  * ``tilt_{lam}_daily``   z_i = cross-sectional z-score of p that day;
                          v_i = (1/n)(1 + lam z_i); w = Euclidean projection
                          of v onto {sum w = 1, wmin <= w <= wmax}
                          ([0.05, 0.25]). Projected daily.
  * ``tilt_{lam}_weekly``  same target, recomputed every 5 trading days and
                          held in between. PRIMARY = ``tilt_0.5_weekly``.
  * ``tilt_0.5_threshold`` same daily target, but traded only when the L1
                          change vs the currently held target exceeds 0.25.
  * ``tilt_ls_1.0_weekly`` v_i = 1/n + lam z_i / n with bounds [0, 2/n]
                          (underweight allowed, no shorts), weekly.
  * ``probw_daily`` / ``probw_weekly``
                          w_i proportional to max(p_i - 0.5, 1e-3),
                          renormalized (conviction-only bet), daily / weekly.

The projection (bisection on the dual variable) is used instead of plain
clip+renormalize so the cap is satisfied exactly after normalization.

Cross-sectional diagnostic (reported even if the tilt fails): per day, the
Spearman rank correlation across the 7 tickers between z_t and the next-day
return r_{t+1}; its mean over days with a t-stat (mean / (std / sqrt(T))), the
share of positive days, and the top-2-minus-bottom-2 next-day return spread.
Spearman(z, r) == Spearman(p, r) because z is an affine transform of p within
each day.

Pre-stated materiality bar for the PRIMARY variant: paired mean net delta vs
``ew`` >= +0.005/fold (50 bps) AND paired t >= 2. This is about beating B&H,
not the old cash strategy.

Usage:
    uv run python docs/research/tilt_exposure_ab.py
    uv run python docs/research/tilt_exposure_ab.py --tickers AAPL MSFT
    uv run python docs/research/tilt_exposure_ab.py --max-folds 5
"""

from __future__ import annotations

import argparse
import re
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
CANONICAL_REPORT = ROOT / "reports" / "walk_forward_canonical.md"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "tilt_exposure_ab_report.md"

TILT_LAMBDAS = (0.25, 0.5, 1.0)
W_MIN = 0.05
W_MAX = 0.25
REBALANCE_EVERY = 5
MIN_CHANGE = 0.25
PROBW_EPS = 1e-3
DELTA_BAR = 0.005
T_BAR = 2.0
PRIMARY = "tilt_0.5_weekly"

VARIANTS = [
    "ew",
    "tilt_0.25_daily", "tilt_0.5_daily", "tilt_1.0_daily",
    "tilt_0.25_weekly", "tilt_0.5_weekly", "tilt_1.0_weekly",
    "tilt_0.5_threshold", "tilt_ls_1.0_weekly",
    "probw_daily", "probw_weekly",
]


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
    """One recorded OOF pass -> (per-date frame, per-fold canonical check frame)."""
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
        can = canonical_fold_net(preds, close, cost_per_side)
        check_rows.append({
            "ticker": ticker,
            "fold": int(r["period"]),
            "canonical_net": can["net"],
            "buy_hold": buy_and_hold(close),
        })
        for date, pi, ci in zip(test_df.index, p, close):
            long_rows.append({"date": date, "ticker": ticker, "proba": pi, "close": ci})
    return pd.DataFrame(long_rows), pd.DataFrame(check_rows)


# ---------------------------------------------------------------------------
# Alignment across tickers
# ---------------------------------------------------------------------------

def align_oof(long: pd.DataFrame, tickers: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Intersect the tickers' OOF date sets -> (proba, close) wide frames, all complete."""
    proba = long.pivot(index="date", columns="ticker", values="proba").reindex(columns=tickers)
    close = long.pivot(index="date", columns="ticker", values="close").reindex(columns=tickers)
    valid = proba.notna().all(axis=1) & close.notna().all(axis=1)
    return proba[valid], close[valid]


# ---------------------------------------------------------------------------
# Weight generators (decision at close t sets weights earning t -> t+1)
# ---------------------------------------------------------------------------

def cross_sectional_z(P: np.ndarray) -> np.ndarray:
    """Per-day z-score across names (population std); 0 when a day has no dispersion."""
    mu = P.mean(axis=1, keepdims=True)
    sd = P.std(axis=1, keepdims=True)
    safe = np.where(sd > 0, sd, 1.0)
    return np.where(sd > 0, (P - mu) / safe, 0.0)


def project_bounded_simplex(V: np.ndarray, lo: float, hi: float, n_iter: int = 80) -> np.ndarray:
    """Euclidean projection of each row of V onto {sum w = 1, lo <= w <= hi}.

    Bisection on the dual variable tau: w(tau) = clip(V - tau, lo, hi); the
    sum is decreasing in tau, so the row-wise root of sum(w(tau)) = 1 is found
    independently per row. Requires n*lo <= 1 <= n*hi (true here).
    """
    T = V.shape[0]
    a = np.full(T, -10.0)
    b = np.full(T, 10.0)
    for _ in range(n_iter):
        mid = 0.5 * (a + b)
        s = np.clip(V - mid[:, None], lo, hi).sum(axis=1)
        over = s > 1.0
        a = np.where(over, mid, a)
        b = np.where(over, b, mid)
    tau = 0.5 * (a + b)
    return np.clip(V - tau[:, None], lo, hi)


def hold_every(W_daily: np.ndarray, every: int = REBALANCE_EVERY) -> np.ndarray:
    """Recompute the target every ``every`` days and hold it in between."""
    W = np.empty_like(W_daily)
    current = W_daily[0]
    for t in range(len(W_daily)):
        if t % every == 0:
            current = W_daily[t]
        W[t] = current
    return W


def hold_with_threshold(W_daily: np.ndarray, threshold: float = MIN_CHANGE) -> np.ndarray:
    """Trade only when the L1 change vs the held target exceeds ``threshold``."""
    W = np.empty_like(W_daily)
    current = W_daily[0]
    for t in range(len(W_daily)):
        if np.abs(W_daily[t] - current).sum() >= threshold:
            current = W_daily[t]
        W[t] = current
    return W


def w_prob(P: np.ndarray, eps: float = PROBW_EPS) -> np.ndarray:
    W = np.maximum(P - 0.5, eps)
    return W / W.sum(axis=1, keepdims=True)


def variant_weights(P: np.ndarray) -> dict[str, np.ndarray]:
    n = P.shape[1]
    Z = cross_sectional_z(P)
    # With too few names the [W_MIN, W_MAX] box cannot contain a simplex point.
    lo, hi = (W_MIN, W_MAX) if (n * W_MIN <= 1.0 <= n * W_MAX) else (0.0, 1.0)
    out: dict[str, np.ndarray] = {"ew": np.full_like(P, 1.0 / n)}
    for lam in TILT_LAMBDAS:
        daily = project_bounded_simplex((1.0 / n) * (1.0 + lam * Z), lo, hi)
        out[f"tilt_{lam}_daily"] = daily
        out[f"tilt_{lam}_weekly"] = hold_every(daily)
    tilt_half = project_bounded_simplex((1.0 / n) * (1.0 + 0.5 * Z), lo, hi)
    out["tilt_0.5_threshold"] = hold_with_threshold(tilt_half)
    out["tilt_ls_1.0_weekly"] = hold_every(
        project_bounded_simplex(1.0 / n + 1.0 * Z / n, 0.0, 2.0 / n)
    )
    out["probw_daily"] = w_prob(P)
    out["probw_weekly"] = hold_every(w_prob(P))
    return out


# ---------------------------------------------------------------------------
# Accounting
# ---------------------------------------------------------------------------

def evaluate_weights(W: np.ndarray, R: np.ndarray, cost_per_side: float) -> dict[str, Any]:
    """Gross/net/cost/turnover and per-ticker gross of one fold (starts flat)."""
    T, n = W.shape
    prev = np.vstack([np.zeros((1, n)), W[:-1]])
    dW = W - prev
    gross_d = (W * R).sum(axis=1)
    cost_d = np.abs(dW).sum(axis=1) * float(cost_per_side)
    net_d = gross_d - cost_d
    gross_i = (W * R).sum(axis=0)
    return {
        "gross": float(gross_d.sum()),
        "cost": float(cost_d.sum()),
        "net": float(net_d.sum()),
        "turnover": float(np.abs(dW).sum()),
        "daily_net": net_d,
        "gross_i": gross_i,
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
# Cross-sectional diagnostic: is there ANY ranking signal?
# ---------------------------------------------------------------------------

def row_spearman(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """Per-row Spearman across columns (rank each row, then Pearson of ranks)."""
    ra = pd.DataFrame(A).rank(axis=1).to_numpy(dtype=float)
    rb = pd.DataFrame(B).rank(axis=1).to_numpy(dtype=float)
    ca = ra - ra.mean(axis=1, keepdims=True)
    cb = rb - rb.mean(axis=1, keepdims=True)
    num = (ca * cb).sum(axis=1)
    den = np.sqrt((ca ** 2).sum(axis=1) * (cb ** 2).sum(axis=1))
    out = np.full(len(A), np.nan)
    ok = den > 0
    out[ok] = num[ok] / den[ok]
    return out


def t_stat(values: np.ndarray) -> float:
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    if len(v) < 2 or v.std(ddof=1) == 0:
        return float("nan")
    return float(v.mean() / (v.std(ddof=1) / np.sqrt(len(v))))


def cross_section_diagnostics(Z: np.ndarray, P: np.ndarray, R: np.ndarray) -> dict[str, Any]:
    rho = row_spearman(Z, R)
    rho_p = row_spearman(P, R)
    order = np.argsort(-Z, axis=1, kind="stable")
    rows = np.arange(len(Z))[:, None]
    top2 = R[rows, order[:, :2]].mean(axis=1)
    bot2 = R[rows, order[:, -2:]].mean(axis=1)
    spread = top2 - bot2
    valid = np.isfinite(rho) & np.isfinite(R).all(axis=1)
    return {
        "n_days": int(valid.sum()),
        "rho_mean": float(np.nanmean(rho)),
        "rho_std": float(np.nanstd(rho, ddof=1)),
        "rho_t": t_stat(rho),
        "rho_pos_share": float(np.nanmean(rho > 0)),
        "rho_p_mean": float(np.nanmean(rho_p)),
        "rho_p_t": t_stat(rho_p),
        "spread_mean": float(spread.mean()),
        "spread_t": t_stat(spread),
        "spread_hit": float(np.mean(spread > 0)),
    }


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def parse_canonical_summary(path: Path) -> dict[str, dict[str, float]]:
    """Parse the per-ticker summary table of the current canonical report."""
    out: dict[str, dict[str, float]] = {}
    if not path.exists():
        return out
    text = path.read_text(encoding="utf-8")
    match = re.search(r"## Resumen por ticker.*?\n(.*?)\n## ", text, flags=re.S)
    if not match:
        return out
    for line in match.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 16 or not re.fullmatch(r"[A-Z]+", cells[0]):
            continue
        try:
            out[cells[0]] = {
                "folds": float(cells[1]),
                "net_mean": float(cells[8]),
                "bh_mean": float(cells[11]),
            }
        except ValueError:
            continue
    return out


def build_report(
    *,
    fold_df: pd.DataFrame,
    attr_df: pd.DataFrame,
    bh_df: pd.DataFrame,
    canonical_check: list[dict[str, Any]],
    diag: dict[str, Any],
    span: dict[str, Any],
    fold_span: pd.DataFrame,
    notes: list[str],
    runtime_s: float,
    cost_per_side: float,
    n_estimators: int,
    max_folds: int | None,
    tickers: list[str],
    n_features: dict[str, int],
    n_rows: dict[str, int],
    canonical_ref_found: bool,
) -> str:
    lines: list[str] = []
    net_wide = fold_df.pivot(index="fold", columns="variant", values="net")[VARIANTS]
    gross_wide = fold_df.pivot(index="fold", columns="variant", values="gross")[VARIANTS]
    ew = net_wide["ew"]
    ew_mean = float(ew.mean())
    ew_std = float(ew.std(ddof=1))
    bh_comp_mean = float(bh_df["bh_ew_comp"].mean())
    bh_arith_mean = float(bh_df["bh_ew_arith"].mean())
    bh_hold_mean = float(bh_df["bh_ew_hold"].mean())

    daily_by_variant = {
        v: np.concatenate(fold_df.loc[fold_df["variant"] == v].sort_values("fold")["daily_net"].to_list())
        for v in VARIANTS
    }
    sharpe = {v: float(d.mean() / d.std(ddof=1) * np.sqrt(252)) if d.std(ddof=1) > 0 else float("nan") for v, d in daily_by_variant.items()}

    lines.append("# Probability tilt on an always-invested portfolio (fair B&H A/B)")
    lines.append("")
    lines.append(
        "> **Real data**, one shared OOF probability pass per ticker on the canonical folds of "
        "`reports/walk_forward_canonical.md` (train=500, test=63, step=63, embargo=5, "
        "RF(100, `class_weight='balanced')` per fold, seed=42). Experiment only: no production code was changed."
    )
    lines.append("")
    lines.append("## Question")
    lines.append("")
    lines.append(
        "The probability-band strategy spends 83-86 % of decision days in cash, so in a bull market it cannot "
        "compete with buy & hold and it is unclear whether that is the signal's fault or abstention's. Here the "
        "portfolio is **always fully invested**: the probability only tilts the allocation around 1/n. The fair "
        "benchmark is equal weight (`ew`) on the same dates, so a positive delta means the probability allocates "
        "better than B&H, not merely that it is invested more often."
    )
    lines.append("")
    lines.append("## Timeline and accounting")
    lines.append("")
    lines.append(
        f"- OOF intersection of {len(tickers)} tickers: {span['start'].date()} .. {span['end'].date()} "
        f"({span['n_dates']} common dates); {span['n_dec']} decision days with a next-day return, cut into "
        f"{span['n_folds']} non-overlapping {FOLD_LEN}-trading-day portfolio folds ({span['remainder']} trailing "
        "days not scored). Each fold starts flat."
    )
    lines.append(
        f"- Decision at close t from p_t sets target weights w_t earning the t -> t+1 return. Cost = "
        f"{cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps/side) x sum_i |w_t,i - w_{{t-1,i}}|, w_{{t-1}} from "
        "the previous day of the fold (zero at the fold start, so the initial entry is charged once). No fold-end "
        "liquidation cost. Weights are targets: drift between rebalances is not charged (same convention as the "
        "canonical framework and `topk_allocation_ab.py`)."
    )
    lines.append(
        "- Net/fold = sum_t sum_i w_t,i r_{t+1,i} - cost. All comparisons (including the paired t) use this "
        "arithmetic P&L for both sides; the compounded and no-rebalance B&H readings are reported separately "
        "as context because they are not on the same accounting axis."
    )
    lines.append("")
    lines.append("## Variant definitions")
    lines.append("")
    lines.append("| variant | rule |")
    lines.append("|---|---|")
    lines.append("| `ew` (B&H benchmark) | w_i = 1/n every day; daily-rebalanced equal weight |")
    lines.append(
        "| `tilt_{lam}_daily` | z_i = (p_i - mean_j p_j)/sd_j p_j that day; v_i = (1/n)(1 + lam z_i); "
        "w = projection of v onto {sum w = 1, 0.05 <= w <= 0.25} |"
    )
    lines.append("| `tilt_{lam}_weekly` | same target, recomputed every 5 trading days and held in between |")
    lines.append("| `tilt_0.5_threshold` | same daily target, traded only when L1 change vs the held target >= 0.25 |")
    lines.append("| `tilt_ls_1.0_weekly` | v_i = 1/n + z_i/n, bounds [0, 2/n] (underweight allowed, no shorts), weekly |")
    lines.append("| `probw_daily` / `probw_weekly` | w_i proportional to max(p_i - 0.5, 0.001), renormalized |")
    lines.append("")
    lines.append(
        "The projection is the exact Euclidean projection (bisection on the dual variable), not clip+renormalize, "
        "so the cap still holds after normalization. PRIMARY variant: `tilt_0.5_weekly`."
    )
    lines.append("")
    lines.append("## Reproduction check vs the current canonical WF report")
    lines.append("")
    if canonical_ref_found:
        lines.append("Reference parsed at runtime from `reports/walk_forward_canonical.md`.")
    else:
        lines.append("Reference table could not be parsed from the canonical report; diffs are not shown.")
    lines.append("")
    lines.append("| ticker | folds run | folds published | canonical net mean (this run) | published | diff | B&H mean (this run) | published |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for c in canonical_check:
        lines.append(
            f"| {c['ticker']} | {c['n']} | {fmt(c['pub_folds'], 0)} | {fmt(c['net_mean'])} | {fmt(c['pub_net'])} "
            f"| {fmt(c['net_diff'])} | {fmt(c['bh_mean'])} | {fmt(c['pub_bh'])} |"
        )
    max_diff = max((abs(c["net_diff"]) for c in canonical_check if np.isfinite(c["net_diff"])), default=float("nan"))
    lines.append("")
    if max_folds is None:
        lines.append(
            f"Max |diff| on canonical net mean across tickers: {fmt(max_diff)}. A 0.0000 max diff confirms this OOF "
            "pass is the same folds/model as the canonical report."
        )
    else:
        lines.append(
            f"Max |diff| on canonical net mean across tickers: {fmt(max_diff)} (partial run with max_folds={max_folds}; "
            "a nonzero diff is expected and is not a reproduction failure)."
        )
    lines.append("")
    lines.append("## Headline: always-invested variants vs equal-weight B&H")
    lines.append("")
    lines.append(
        f"Folds: {len(net_wide)} | `ew` net mean/std/worst: {fmt(ew_mean)} / {fmt(ew_std)} / {fmt(float(ew.min()))} "
        f"| `ew` gross (arithmetic B&H) mean: {fmt(bh_arith_mean)} | compounded EW B&H mean: {fmt(bh_comp_mean)} "
        f"| no-rebalance B&H mean: {fmt(bh_hold_mean)}"
    )
    lines.append("")
    lines.append(
        "Sharpe proxy = annualized from the pooled daily net returns (mean/std x sqrt(252)); it includes the cost "
        "spikes of rebalance days. Turnover = mean sum_i |dw| per fold (1.0 = one full portfolio side)."
    )
    lines.append("")
    lines.append(
        "| variant | net mean/fold | net std | worst fold | Sharpe proxy | turnover/fold | cost/fold | gross mean "
        "| Δ vs ew (mean, t, win%) | bar (Δ>=50bps & t>=2) |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
    primary_delta = paired_delta(net_wide[PRIMARY], ew)
    for v in VARIANTS:
        s = stats(net_wide[v])
        turn = float(fold_df.loc[fold_df["variant"] == v, "turnover"].mean())
        cost = float(fold_df.loc[fold_df["variant"] == v, "cost"].mean())
        gross_m = float(gross_wide[v].mean())
        if v == "ew":
            delta_txt = "— (benchmark)"
            bar_txt = "—"
        else:
            d = paired_delta(net_wide[v], ew)
            delta_txt = f"{fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, {pct(d['win_rate'])})"
            bar_txt = "PASS" if (d["mean_delta"] >= DELTA_BAR and d["t_stat"] >= T_BAR) else "fail"
        lines.append(
            f"| {v} | {fmt(s['mean'])} | {fmt(s['std'])} | {fmt(s['min'])} | {fmt(sharpe[v], 2)} | {fmt(turn, 2)} "
            f"| {fmt(cost)} | {fmt(gross_m)} | {delta_txt} | {bar_txt} |"
        )
    lines.append("")
    lines.append("## Cross-sectional signal diagnostic (z vs next-day return)")
    lines.append("")
    lines.append(
        f"Per day, Spearman across the {len(tickers)} names between z_t (equivalently p_t: z is affine in p within "
        "a day) and r_{t+1}; then mean over days and the t-stat of the daily series. Top-2-minus-bottom-2 is the "
        "next-day return spread of the two highest-z names minus the two lowest-z names."
    )
    lines.append("")
    lines.append("| diagnostic | value |")
    lines.append("|---|---:|")
    lines.append(f"| days | {diag['n_days']} |")
    lines.append(f"| mean daily Spearman(z, r_next) | {fmt(diag['rho_mean'])} |")
    lines.append(f"| std of daily Spearman | {fmt(diag['rho_std'])} |")
    lines.append(f"| t-stat of mean Spearman | {fmt(diag['rho_t'], 2)} |")
    lines.append(f"| share of days with positive Spearman | {pct(diag['rho_pos_share'])} |")
    lines.append(f"| mean daily Spearman(p, r_next) | {fmt(diag['rho_p_mean'])} |")
    lines.append(f"| t-stat of mean Spearman(p, r_next) | {fmt(diag['rho_p_t'], 2)} |")
    lines.append(f"| top2-minus-bottom2 next-day spread | {fmt(diag['spread_mean'])} |")
    lines.append(f"| t-stat of that spread | {fmt(diag['spread_t'], 2)} |")
    lines.append(f"| share of days with positive spread | {pct(diag['spread_hit'])} |")
    lines.append("")
    lines.append("## Primary variant fold by fold")
    lines.append("")
    lines.append(f"`ew` vs `{PRIMARY}` net per fold (same accounting; Δ = primary - ew).")
    lines.append("")
    lines.append("| fold | start | end | ew net | primary net | Δ |")
    lines.append("|---:|---|---|---:|---:|---:|")
    for _, row in fold_span.iterrows():
        f = int(row["fold"])
        lines.append(
            f"| {f} | {row['start'].date()} | {row['end'].date()} | {fmt(float(net_wide.loc[f, 'ew']))} "
            f"| {fmt(float(net_wide.loc[f, PRIMARY]))} | {fmt(float(net_wide.loc[f, PRIMARY] - net_wide.loc[f, 'ew']))} |"
        )
    lines.append("")
    lines.append("## Where the tilt puts its weight")
    lines.append("")
    lines.append("Mean target weight per ticker over all decision days, and the primary variant's gross contribution delta vs ew per fold.")
    lines.append("")
    header = "| ticker | ew weight | tilt_0.5_weekly weight | probw_weekly weight | Δ gross/fold (primary - ew) |"
    lines.append(header)
    lines.append("|---|---:|---:|---:|---:|")
    for t in tickers:
        a_ew = float(attr_df.loc[(attr_df["variant"] == "ew") & (attr_df["ticker"] == t), "w"].mean())
        a_tilt = float(attr_df.loc[(attr_df["variant"] == PRIMARY) & (attr_df["ticker"] == t), "w"].mean())
        a_probw = float(attr_df.loc[(attr_df["variant"] == "probw_weekly") & (attr_df["ticker"] == t), "w"].mean())
        dg = float(attr_df.loc[(attr_df["variant"] == PRIMARY) & (attr_df["ticker"] == t), "gross"].mean()) - float(
            attr_df.loc[(attr_df["variant"] == "ew") & (attr_df["ticker"] == t), "gross"].mean()
        )
        lines.append(f"| {t} | {fmt(a_ew, 3)} | {fmt(a_tilt, 3)} | {fmt(a_probw, 3)} | {fmt(dg)} |")
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        f"Pre-stated bar for the primary (`{PRIMARY}`): paired mean Δ net vs `ew` >= +{DELTA_BAR:.3f}/fold "
        f"(50 bps) AND paired t >= {T_BAR:.0f}."
    )
    lines.append("")
    primary_gross_d = paired_delta(gross_wide[PRIMARY], gross_wide["ew"])
    primary_pass = primary_delta["mean_delta"] >= DELTA_BAR and primary_delta["t_stat"] >= T_BAR
    lines.append(
        f"- **Primary**: Δ net {fmt(primary_delta['mean_delta'])}/fold (t={fmt(primary_delta['t_stat'], 2)}, win "
        f"{pct(primary_delta['win_rate'])} of folds); gross Δ {fmt(primary_gross_d['mean_delta'])} "
        f"(t={fmt(primary_gross_d['t_stat'], 2)}); turnover/fold "
        f"{fmt(float(fold_df.loc[fold_df['variant'] == PRIMARY, 'turnover'].mean()), 2)} vs "
        f"{fmt(float(fold_df.loc[fold_df['variant'] == 'ew', 'turnover'].mean()), 2)} for ew -> "
        + ("**PASSES the bar: the tilt beats always-invested EW after costs.**"
           if primary_pass else
           "**fails the bar: the tilt does not beat always-invested EW after costs.**")
    )
    if diag["rho_t"] >= T_BAR and diag["rho_mean"] > 0:
        diag_txt = (
            f"there is a detectable positive cross-sectional rank signal (mean Spearman {fmt(diag['rho_mean'])}, "
            f"t={fmt(diag['rho_t'], 2)}), so the ranking carries some information"
        )
    elif diag["rho_t"] <= -T_BAR and diag["rho_mean"] < 0:
        diag_txt = (
            f"the cross-sectional ranking is significantly *inverted* (mean Spearman {fmt(diag['rho_mean'])}, "
            f"t={fmt(diag['rho_t'], 2)}): higher p predicted lower next-day returns"
        )
    else:
        diag_txt = (
            f"no detectable cross-sectional rank signal (mean Spearman {fmt(diag['rho_mean'])}, "
            f"t={fmt(diag['rho_t'], 2)}): the probability does not order these 7 names better than chance"
        )
    lines.append(f"- **Signal diagnostic**: {diag_txt}.")
    best = max((v for v in VARIANTS if v != "ew"), key=lambda v: float(net_wide[v].mean()))
    best_mean = float(net_wide[best].mean())
    lines.append(
        f"- **Best non-EW variant**: `{best}` at {fmt(best_mean)}/fold vs ew {fmt(ew_mean)} "
        f"(Δ {fmt(best_mean - ew_mean)}, B&H EW compounded {fmt(bh_comp_mean)})."
    )
    cost_primary = float(fold_df.loc[fold_df["variant"] == PRIMARY, "cost"].mean())
    tick_delta = {
        t: float(attr_df.loc[(attr_df["variant"] == PRIMARY) & (attr_df["ticker"] == t), "gross"].mean())
        - float(attr_df.loc[(attr_df["variant"] == "ew") & (attr_df["ticker"] == t), "gross"].mean())
        for t in tickers
    }
    pos = sorted(((v, t) for t, v in tick_delta.items() if v > 0), reverse=True)
    pos_sum = sum(v for v, _ in pos)
    top_txt = (
        f"The positive gross attribution is carried by {pos[0][1]} (+{fmt(pos[0][0])}/fold, "
        f"{pct(pos[0][0] / pos_sum)} of the positive total)."
        if pos and pos_sum > 0 else "No ticker contributes positively."
    )
    if primary_gross_d["mean_delta"] > 0 and primary_delta["mean_delta"] <= 0:
        read = (
            f"gross Δ is {fmt(primary_gross_d['mean_delta'])} (t={fmt(primary_gross_d['t_stat'], 2)}) but "
            f"rebalancing costs {fmt(cost_primary)}/fold turn it into {fmt(primary_delta['mean_delta'])} net: "
            "the apparent edge is smaller than the cost of trading it."
        )
    elif primary_gross_d["mean_delta"] <= 0:
        read = (
            f"gross Δ is {fmt(primary_gross_d['mean_delta'])} (t={fmt(primary_gross_d['t_stat'], 2)}): the tilt "
            "does not even earn a gross edge, so there is nothing for costs to eat."
        )
    else:
        read = (
            f"gross Δ {fmt(primary_gross_d['mean_delta'])} (t={fmt(primary_gross_d['t_stat'], 2)}) survives costs "
            f"to {fmt(primary_delta['mean_delta'])} net."
        )
    spearman_note = (
        "this is consistent with noise rather than a harvestable ranking edge"
        if abs(diag["rho_t"]) < T_BAR else
        "the ranking diagnostic is itself significant, so the tilt's edge is not pure noise"
    )
    lines.append(
        f"- **Honest read**: {read} {top_txt} With a cross-sectional Spearman t of {fmt(diag['rho_t'], 2)}, "
        f"{spearman_note}."
    )
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    for t in tickers:
        lines.append(f"- {t}: {n_features.get(t, '?')} features, {n_rows.get(t, '?')} usable rows.")
    for n in notes:
        lines.append(f"- {n}")
    lines.append(
        f"- Runtime (single OOF pass per ticker, all portfolio variants analytic): {runtime_s:.1f}s. "
        f"n_estimators={n_estimators}, seed={SEED}, max_folds={max_folds}, cost/side={cost_per_side:.4f}."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/tilt_exposure_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probability tilt on an always-invested portfolio (fair B&H A/B).")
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
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Probability tilt on an always-invested portfolio (fair B&H A/B)\n\n"
            f"**NO REAL DATA**: no `features_*_ml_ready.csv` found in `{args.interim_dir}`. "
            "No numbers are reported (honest no-data state; nothing was fabricated).\n",
            encoding="utf-8",
        )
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
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Probability tilt on an always-invested portfolio (fair B&H A/B)\n\n"
            "**NOT ENOUGH TICKERS**: the cross-sectional portfolio needs at least 2 tickers with OOF data.\n\n"
            + "\n".join(f"- {n}" for n in notes) + "\n",
            encoding="utf-8",
        )
        print(f"not enough tickers; report written to {args.output}")
        return 0

    long = pd.concat(long_parts, ignore_index=True)
    checks = pd.concat(check_parts, ignore_index=True)
    tickers = sorted(long["ticker"].unique())
    proba, close = align_oof(long, tickers)
    if len(proba) < FOLD_LEN + 2:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Probability tilt on an always-invested portfolio (fair B&H A/B)\n\n"
            f"**NO COMMON SPAN**: the OOF date sets intersect in only {len(proba)} dates.\n\n"
            + "\n".join(f"- {n}" for n in notes) + "\n",
            encoding="utf-8",
        )
        print(f"no common span; report written to {args.output}")
        return 0

    fwd = close.shift(-1) / close - 1.0
    P_all = proba.to_numpy(dtype=float)[:-1]
    R_all = fwd.to_numpy(dtype=float)[:-1]
    dates_all = proba.index[:-1]
    n_dec = len(P_all)
    n_folds = n_dec // FOLD_LEN
    remainder = n_dec - n_folds * FOLD_LEN
    if n_folds == 0:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Probability tilt on an always-invested portfolio (fair B&H A/B)\n\n"
            "**NO FULL FOLD**: not enough common decision days.\n",
            encoding="utf-8",
        )
        print(f"no full fold; report written to {args.output}")
        return 0

    Z_all = cross_sectional_z(P_all)
    diag = cross_section_diagnostics(Z_all, P_all, R_all)

    fold_records: list[dict[str, Any]] = []
    attr_records: list[dict[str, Any]] = []
    bh_records: list[dict[str, Any]] = []
    fold_span_rows: list[dict[str, Any]] = []
    for f in range(n_folds):
        sl = slice(f * FOLD_LEN, (f + 1) * FOLD_LEN)
        P = P_all[sl]
        R = R_all[sl]
        weights = variant_weights(P)
        for v in VARIANTS:
            ev = evaluate_weights(weights[v], R, args.cost_per_side)
            fold_records.append({
                "variant": v, "fold": f,
                "net": ev["net"], "gross": ev["gross"], "cost": ev["cost"],
                "turnover": ev["turnover"], "daily_net": ev["daily_net"],
            })
            for j, t in enumerate(tickers):
                attr_records.append({
                    "variant": v, "fold": f, "ticker": t,
                    "w": float(weights[v][:, j].mean()),
                    "gross": float(ev["gross_i"][j]),
                })
        ew_daily = R.mean(axis=1)
        bh_records.append({
            "fold": f,
            "bh_ew_arith": float(ew_daily.sum()),
            "bh_ew_comp": float(np.prod(1.0 + ew_daily) - 1.0),
            "bh_ew_hold": float(np.mean(np.prod(1.0 + R, axis=0) - 1.0)),
        })
        fold_span_rows.append({
            "fold": f,
            "start": dates_all[f * FOLD_LEN],
            "end": dates_all[(f + 1) * FOLD_LEN - 1],
        })

    fold_df = pd.DataFrame(fold_records)
    attr_df = pd.DataFrame(attr_records)
    bh_df = pd.DataFrame(bh_records)
    fold_span = pd.DataFrame(fold_span_rows)

    canonical_ref = parse_canonical_summary(CANONICAL_REPORT)
    canonical_check: list[dict[str, Any]] = []
    for ticker in tickers:
        sub = checks[checks["ticker"] == ticker]
        if sub.empty:
            continue
        ref = canonical_ref.get(ticker, {})
        pub_net = float(ref.get("net_mean", float("nan")))
        pub_bh = float(ref.get("bh_mean", float("nan")))
        pub_folds = float(ref.get("folds", float("nan")))
        canonical_check.append({
            "ticker": ticker,
            "n": int(len(sub)),
            "net_mean": float(sub["canonical_net"].mean()),
            "pub_net": pub_net,
            "net_diff": float(sub["canonical_net"].mean()) - pub_net if np.isfinite(pub_net) else float("nan"),
            "bh_mean": float(sub["buy_hold"].mean()),
            "pub_bh": pub_bh,
            "pub_folds": pub_folds,
        })

    span = {
        "start": proba.index[0],
        "end": proba.index[-1],
        "n_dates": int(len(proba)),
        "n_dec": int(n_dec),
        "n_folds": int(n_folds),
        "remainder": int(remainder),
    }
    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        fold_df=fold_df,
        attr_df=attr_df,
        bh_df=bh_df,
        canonical_check=canonical_check,
        diag=diag,
        span=span,
        fold_span=fold_span,
        notes=notes,
        runtime_s=runtime_s,
        cost_per_side=args.cost_per_side,
        n_estimators=args.n_estimators,
        max_folds=args.max_folds,
        tickers=tickers,
        n_features=n_features,
        n_rows=n_rows,
        canonical_ref_found=bool(canonical_ref),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    print(f"tickers={tickers} folds={n_folds} days={n_dec} runtime={runtime_s:.1f}s")
    net_wide = fold_df.pivot(index="fold", columns="variant", values="net")[VARIANTS]
    for v in VARIANTS:
        print(f"{v}: net mean/fold={float(net_wide[v].mean()):.4f}")
    print(f"primary Δ vs ew: {float((net_wide[PRIMARY] - net_wide['ew']).mean()):.4f}")
    print(f"spearman(z, r_next): mean={diag['rho_mean']:.4f} t={diag['rho_t']:.2f} (n={diag['n_days']})")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
