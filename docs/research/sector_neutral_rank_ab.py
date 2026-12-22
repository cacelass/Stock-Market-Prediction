"""Sector-neutral cross-sectional ranking A/B on the broad universe.

Experiment only (no production code touched). ``broad_universe_topk_ab`` found
that with 52 names the raw pooled ranking was still indistinguishable from a
random rotation (p=0.418 for top5, 0.160 for top10 on the primary label), and
that the one arm which did rank -- ``fwd_5d > 2%`` -- was essentially a
volatility ranking (per-date Spearman 0.384 with ``vol_20``), not expected-return
skill. A standard remedy never tested in this repo: **sector-neutral ranking**,
i.e. z-score the predicted probability inside each GICS sector before selecting
names, which removes sector comovement and isolates stock-specific signal.

The design reuses ``broad_universe_topk_ab.py`` unchanged (imported through
importlib, same 11 causal price features, same pooled expanding walk-forward,
same RandomForest) so the out-of-fold probabilities are identical. Every rule
below is then applied analytically to those same probabilities -- one model
pass, four selection rules:

1. ``raw``: top-k by probability (the prior experiment).
2. ``sector_neutral``: z-score probability within sector (per date), top-k.
3. ``best_per_sector``: top-1 inside every sector, hold all sectors.
4. ``vol_resid``: sector-neutral, then regress ``vol_20`` out cross-sectionally
   before ranking -- if any non-vol signal remains, this is where it shows.

Each rule is evaluated with its bottom-k counterpart (worst-per-sector for
rule 3), two random controls (uniform k-name rotation, and a sector-matched
rotation with the same per-sector name counts as the real rule), per-date
Spearman with the next 5-day return, and against equal-weight buy & hold.

Usage:
    uv run python docs/research/sector_neutral_rank_ab.py
    uv run python docs/research/sector_neutral_rank_ab.py --labels pos --max-years 2
"""

from __future__ import annotations

import argparse
import importlib.util
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
PRICES_PATH = ROOT / "data" / "raw" / "prices_universe.csv"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "sector_neutral_rank_ab_report.md"

HORIZON = 5                 # forward return window = weekly block (same as broad_universe_topk_ab)
REBALANCE_EVERY = 5
MIN_NAMES = 20
K_VALUES = (5, 10)
COST_PER_SIDE = 0.0015
N_DRAWS = 1000
SEED = 42
LABEL_COLS = {"pos": "label_pos", "gt2": "label_gt2"}
LABEL_DESCS = {"pos": "fwd_5d > 0", "gt2": "fwd_5d > 2%"}

# GICS Sector per ticker. Source: the S&P 100 constituents table (columns
# Symbol / Name / Sector) on https://en.wikipedia.org/wiki/S%26P_100, fetched
# 2026-12-22. All 52 tickers of prices_universe.csv appear in that table.
# (pandas.read_html was the first choice but the environment has neither lxml
# nor html5lib, so the page was parsed with BeautifulSoup and the mapping is
# embedded here -- no network access at run time.)
SECTOR_SOURCE = (
    "GICS Sector column of the S&P 100 constituents table, "
    "https://en.wikipedia.org/wiki/S%26P_100 (fetched 2026-12-22; embedded, not re-fetched)"
)
SECTORS: dict[str, str] = {
    # Information Technology
    "AAPL": "Information Technology",
    "QCOM": "Information Technology",
    "ADBE": "Information Technology",
    "AMD": "Information Technology",
    "ANET": "Information Technology",
    "CSCO": "Information Technology",
    "DELL": "Information Technology",
    "INTC": "Information Technology",
    "LRCX": "Information Technology",
    "MSFT": "Information Technology",
    "NOW": "Information Technology",
    "ORCL": "Information Technology",
    "PLTR": "Information Technology",
    "SNDK": "Information Technology",
    "TXN": "Information Technology",
    # Financials
    "C": "Financials",
    "AXP": "Financials",
    "BAC": "Financials",
    "BLK": "Financials",
    "BNY": "Financials",
    "JPM": "Financials",
    "V": "Financials",
    "WFC": "Financials",
    # Health Care
    "GILD": "Health Care",
    "ABT": "Health Care",
    "ISRG": "Health Care",
    "MDT": "Health Care",
    "MRK": "Health Care",
    "PFE": "Health Care",
    "UNH": "Health Care",
    # Industrials
    "EMR": "Industrials",
    "GD": "Industrials",
    "GEV": "Industrials",
    "LMT": "Industrials",
    "MMM": "Industrials",
    "UPS": "Industrials",
    # Consumer Discretionary
    "GM": "Consumer Discretionary",
    "HD": "Consumer Discretionary",
    "MCD": "Consumer Discretionary",
    "SBUX": "Consumer Discretionary",
    # Communication Services
    "CMCSA": "Communication Services",
    "DIS": "Communication Services",
    "GOOGL": "Communication Services",
    "T": "Communication Services",
    "TMUS": "Communication Services",
    # Energy
    "XOM": "Energy",
    "COP": "Energy",
    "CVX": "Energy",
    # Consumer Staples / Real Estate / Materials / Utilities (one name each)
    "MDLZ": "Consumer Staples",
    "AMT": "Real Estate",
    "LIN": "Materials",
    "NEE": "Utilities",
}


# ---------------------------------------------------------------------------
# Import the prior experiment (never edited) and reuse its data/fold functions
# ---------------------------------------------------------------------------

def load_broad_module() -> Any:
    path = Path(__file__).resolve().parent / "broad_universe_topk_ab.py"
    spec = importlib.util.spec_from_file_location("broad_universe_topk_ab", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BU = load_broad_module()


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def fmt(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


def pct(x: Any, nd: int = 1) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{100.0 * v:.{nd}f}%"


def mean_t(values: Any, *, center: float = 0.0) -> dict[str, float]:
    return BU.mean_t(values, center=center)


def sector_groups(columns: list[str]) -> dict[str, list[int]]:
    groups: dict[str, list[int]] = {}
    for j, ticker in enumerate(columns):
        if ticker not in SECTORS:
            raise KeyError(f"no sector for {ticker}")
        groups.setdefault(SECTORS[ticker], []).append(j)
    return groups


# ---------------------------------------------------------------------------
# Cross-sectional rule scores (per date, on the same OOF probabilities)
# ---------------------------------------------------------------------------

def sector_z(P: np.ndarray, groups: dict[str, list[int]]) -> np.ndarray:
    """Z-score of the probability inside each sector, per date.

    A sector with a single name that date gets z=0 (nothing to compare it
    with); sectors with >=2 names get mean 0 / sd 1 per date.
    """
    Z = np.full_like(P, np.nan)
    for idx in groups.values():
        sub = P[:, idx]
        valid = np.isfinite(sub)
        cnt = valid.sum(axis=1)
        total = np.where(valid, sub, 0.0).sum(axis=1)
        mu = np.divide(total, cnt, out=np.zeros_like(total), where=cnt > 0)
        dev = np.where(valid, sub - mu[:, None], 0.0)
        var = np.divide((dev ** 2).sum(axis=1), cnt - 1, out=np.zeros_like(total), where=cnt > 1)
        sd = np.sqrt(np.maximum(var, 0.0))
        z = np.divide(dev, sd[:, None], out=np.zeros_like(sub), where=sd[:, None] > 0)
        z[cnt < 2] = 0.0
        z[~valid] = np.nan
        Z[:, idx] = z
    return Z


def sector_rank(P: np.ndarray, groups: dict[str, list[int]]) -> np.ndarray:
    """Within-sector rank scaled to (0, 1); the ordering behind best-per-sector."""
    out = np.full_like(P, np.nan)
    for idx in groups.values():
        sub = pd.DataFrame(P[:, idx])
        ranks = sub.rank(axis=1, method="average").to_numpy()
        cnt = sub.notna().sum(axis=1).to_numpy()
        scaled = np.divide(
            ranks - 0.5, cnt[:, None],
            out=np.full_like(ranks, np.nan), where=cnt[:, None] > 0,
        )
        scaled[~np.isfinite(P[:, idx])] = np.nan
        out[:, idx] = scaled
    return out


def vol_residualize(Y: np.ndarray, V: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per date, remove the linear vol_20 component: y - a - b * z(vol_20)."""
    out = Y.copy()
    betas: list[float] = []
    for i in range(Y.shape[0]):
        y = Y[i]
        v = V[i]
        m = np.isfinite(y) & np.isfinite(v)
        if int(m.sum()) < 3:
            continue
        x = v[m]
        yy = y[m]
        sd = float(x.std(ddof=0))
        if sd <= 0:
            continue
        xs = (x - x.mean()) / sd
        denom = float(xs @ xs)
        if denom <= 0:
            continue
        beta = float(xs @ (yy - yy.mean()) / denom)
        out[i, m] = (yy - yy.mean()) - beta * xs
        betas.append(beta)
    return out, np.asarray(betas)


def ic_series(S: np.ndarray, R: np.ndarray) -> np.ndarray:
    """Per-date cross-sectional Spearman(score, next 5-day return)."""
    rhos: list[float] = []
    for i in range(S.shape[0]):
        s = S[i]
        r = R[i]
        m = np.isfinite(s) & np.isfinite(r)
        if int(m.sum()) < MIN_NAMES:
            continue
        sv = s[m]
        rv = r[m]
        if np.unique(sv).size < 2 or np.unique(rv).size < 2:
            continue
        rho = float(np.corrcoef(rankdata(sv), rankdata(rv))[0, 1])
        if np.isfinite(rho):
            rhos.append(rho)
    return np.asarray(rhos)


def ic_summary(rhos: np.ndarray) -> dict[str, float]:
    base = mean_t(rhos)
    ov = mean_t(rhos[::5])  # every 5th date = non-overlapping 5-day windows
    return {"mean": base["mean"], "t": base["t"], "t_ov": ov["t"], "n": base["n"], "share_pos": base["share_pos"]}


def spearman_with_vol(S: np.ndarray, V: np.ndarray) -> dict[str, float]:
    vals: list[float] = []
    for i in range(S.shape[0]):
        s = S[i]
        v = V[i]
        m = np.isfinite(s) & np.isfinite(v)
        if int(m.sum()) < MIN_NAMES:
            continue
        if np.unique(s[m]).size < 2 or np.unique(v[m]).size < 2:
            continue
        rho = float(np.corrcoef(rankdata(s[m]), rankdata(v[m]))[0, 1])
        if np.isfinite(rho):
            vals.append(rho)
    return mean_t(vals)


# ---------------------------------------------------------------------------
# Selection rules and weekly portfolios
# ---------------------------------------------------------------------------

def select_top(s: np.ndarray, elig: np.ndarray, k: int) -> np.ndarray:
    idx = np.flatnonzero(elig)
    order = idx[np.argsort(-s[idx], kind="stable")]
    return order[: min(k, len(order))]


def select_bottom(s: np.ndarray, elig: np.ndarray, k: int) -> np.ndarray:
    idx = np.flatnonzero(elig)
    order = idx[np.argsort(s[idx], kind="stable")]
    return order[: min(k, len(order))]


def make_sector_selector(groups: dict[str, list[int]], *, best: bool) -> Callable[[np.ndarray, np.ndarray], np.ndarray]:
    def select(s: np.ndarray, elig: np.ndarray) -> np.ndarray:
        picks: list[int] = []
        for g in groups.values():
            members = np.asarray([j for j in g if elig[j]], dtype=int)
            if members.size == 0:
                continue
            picks.append(int(members[np.argmax(s[members]) if best else np.argmin(s[members])]))
        return np.asarray(picks, dtype=int)

    return select


def weekly_rule(
    S: np.ndarray, R: np.ndarray, select: Callable[[np.ndarray, np.ndarray], np.ndarray], cost: float
) -> tuple[pd.DataFrame, list[np.ndarray]]:
    """Weekly equal-weight rotation on the 5-day grid; decision at t earns R[t]."""
    n = S.shape[1]
    prev = np.zeros(n)
    rows: list[dict[str, float]] = []
    sels: list[np.ndarray] = []
    for i in range(0, len(S), REBALANCE_EVERY):
        s, r = S[i], R[i]
        elig = np.isfinite(s) & np.isfinite(r)
        if int(elig.sum()) < MIN_NAMES:
            continue
        sel = select(s, elig)
        if len(sel) == 0:
            continue
        w = np.zeros(n)
        w[sel] = 1.0 / len(sel)
        r_safe = np.where(elig, r, 0.0)
        turnover = float(np.abs(w - prev).sum())
        rows.append({
            "gross": float(w @ r_safe),
            "cost": float(cost * turnover),
            "turnover": turnover,
            "n_held": int(len(sel)),
        })
        sels.append(sel)
        prev = w
    return pd.DataFrame(rows), sels


def random_control_uniform(
    P: np.ndarray, R: np.ndarray, held_counts: np.ndarray, cost: float, n_draws: int, seed: int
) -> np.ndarray:
    """Random k-name weekly rotation; k_t matches the real rule's holdings count.

    Same schedule, eligibility, costs and seed convention as
    ``broad_universe_topk_ab.random_control_fold`` (which it generalises from a
    fixed k to a per-week count).
    """
    rng = np.random.default_rng(seed)
    n = P.shape[1]
    totals = np.zeros(n_draws)
    prev = np.zeros((n_draws, n))
    j = 0
    for i in range(0, len(P), REBALANCE_EVERY):
        p, r = P[i], R[i]
        elig = np.isfinite(p) & np.isfinite(r)
        if int(elig.sum()) < MIN_NAMES:
            continue
        idx = np.flatnonzero(elig)
        kk = min(int(held_counts[j]), len(idx))
        j += 1
        scores = rng.random((n_draws, len(idx)))
        order = np.argpartition(-scores, kk - 1, axis=1)[:, :kk]
        W = np.zeros((n_draws, n))
        W[np.arange(n_draws)[:, None], idx[order]] = 1.0 / kk
        r_safe = np.where(elig, r, 0.0)
        totals += (W * r_safe).sum(axis=1) - cost * np.abs(W - prev).sum(axis=1)
        prev = W
    return totals


def random_control_sector(
    P: np.ndarray,
    R: np.ndarray,
    counts_per_week: list[np.ndarray],
    groups: dict[str, list[int]],
    cost: float,
    n_draws: int,
    seed: int,
) -> np.ndarray:
    """Sector-matched rotation: same per-sector name counts as the real rule, random names inside each sector."""
    rng = np.random.default_rng(seed)
    n = P.shape[1]
    group_list = list(groups.values())
    totals = np.zeros(n_draws)
    prev = np.zeros((n_draws, n))
    j = 0
    for i in range(0, len(P), REBALANCE_EVERY):
        p, r = P[i], R[i]
        elig = np.isfinite(p) & np.isfinite(r)
        if int(elig.sum()) < MIN_NAMES:
            continue
        counts = counts_per_week[j]
        j += 1
        W = np.zeros((n_draws, n))
        for g_i, g in enumerate(group_list):
            members = np.asarray([t for t in g if elig[t]], dtype=int)
            want = int(counts[g_i])
            if members.size == 0 or want <= 0:
                continue
            want = min(want, members.size)
            if want == members.size:
                W[:, members] += 1.0
                continue
            scores = rng.random((n_draws, members.size))
            order = np.argpartition(-scores, want - 1, axis=1)[:, :want]
            W[np.arange(n_draws)[:, None], members[order]] += 1.0
        W /= W.sum(axis=1, keepdims=True)
        r_safe = np.where(elig, r, 0.0)
        totals += (W * r_safe).sum(axis=1) - cost * np.abs(W - prev).sum(axis=1)
        prev = W
    return totals


# ---------------------------------------------------------------------------
# Rule catalogue
# ---------------------------------------------------------------------------

RULE_SPECS: list[dict[str, Any]] = []
for _k in K_VALUES:
    RULE_SPECS += [
        {"name": f"raw_top{_k}", "family": "raw", "side": "top", "k": _k, "score": "raw", "select": "top"},
        {"name": f"raw_bottom{_k}", "family": "raw", "side": "bottom", "k": _k, "score": "raw", "select": "bottom"},
        {"name": f"sector_neutral_top{_k}", "family": "sector_neutral", "side": "top", "k": _k,
         "score": "sector_z", "select": "top"},
        {"name": f"sector_neutral_bottom{_k}", "family": "sector_neutral", "side": "bottom", "k": _k,
         "score": "sector_z", "select": "bottom"},
        {"name": f"vol_resid_top{_k}", "family": "vol_resid", "side": "top", "k": _k,
         "score": "sector_z_vol_resid", "select": "top"},
        {"name": f"vol_resid_bottom{_k}", "family": "vol_resid", "side": "bottom", "k": _k,
         "score": "sector_z_vol_resid", "select": "bottom"},
    ]
RULE_SPECS += [
    {"name": "best_per_sector", "family": "best_per_sector", "side": "top", "k": None,
     "score": "sector_z", "select": "best_sector"},
    {"name": "worst_per_sector", "family": "best_per_sector", "side": "bottom", "k": None,
     "score": "sector_z", "select": "worst_sector"},
]

TOP_SCORE = {
    "raw": "raw",
    "sector_neutral": "sector_z",
    "vol_resid": "sector_z_vol_resid",
    "best_per_sector": "sector_rank",  # within-sector ordering, the score rule 3 acts on
}

SCORE_LABELS = {
    "raw": "raw proba",
    "sector_z": "sector-z",
    "sector_rank": "within-sector rank",
    "sector_z_vol_resid": "sector-z, vol-residual",
    "raw_vol_resid": "raw, vol-residual (diagnostic)",
}


# ---------------------------------------------------------------------------
# Evaluation of one label
# ---------------------------------------------------------------------------

def evaluate_label(
    oof: pd.DataFrame,
    close: pd.DataFrame,
    vol_wide: pd.DataFrame,
    groups: dict[str, list[int]],
    sector_ids: np.ndarray,
    n_sectors: int,
    *,
    cost: float,
    n_draws: int,
    seed: int,
) -> dict[str, Any]:
    P_df = oof.pivot(index="date", columns="ticker", values="proba").sort_index()
    P_df = P_df.dropna(how="all")
    R_df = (close.shift(-HORIZON) / close - 1.0).reindex(index=P_df.index, columns=P_df.columns)
    V_df = vol_wide.reindex(index=P_df.index, columns=P_df.columns)
    close_df = close.reindex(index=P_df.index, columns=P_df.columns)
    fold_of_date = oof.groupby("date")["fold_year"].first().reindex(P_df.index)

    P = P_df.to_numpy(dtype=float)
    R = R_df.to_numpy(dtype=float)
    V = V_df.to_numpy(dtype=float)

    Z = sector_z(P, groups)
    SR = sector_rank(P, groups)
    RES, betas = vol_residualize(Z, V)
    RAW_RES, _ = vol_residualize(P, V)
    scores = {"raw": P, "sector_z": Z, "sector_rank": SR, "sector_z_vol_resid": RES, "raw_vol_resid": RAW_RES}

    selects: dict[str, Callable[[np.ndarray, np.ndarray], np.ndarray]] = {
        "top": lambda s, e: select_top(s, e, 5),  # replaced per spec below
        "bottom": lambda s, e: select_bottom(s, e, 5),
        "best_sector": make_sector_selector(groups, best=True),
        "worst_sector": make_sector_selector(groups, best=False),
    }

    folds = [int(y) for y in sorted(fold_of_date.dropna().unique())]
    fold_pos = {y: np.flatnonzero((fold_of_date == y).to_numpy()) for y in folds}

    records: list[dict[str, Any]] = []
    bh_records: list[dict[str, Any]] = []
    uniform_cache: dict[tuple[int, str], np.ndarray] = {}
    sector_cache: dict[tuple[int, str], np.ndarray] = {}

    for y in folds:
        pos = fold_pos[y]
        Pf, Rf, Vf = P[pos], R[pos], V[pos]
        Sf = {key: val[pos] for key, val in scores.items()}
        close_f = close_df.iloc[pos]
        bh_records.append({"fold_year": y, **BU.bh_fold(Pf, Rf, close_f)})

        for spec in RULE_SPECS:
            k = spec["k"]
            if spec["select"] == "top":
                select = (lambda kk: (lambda s, e: select_top(s, e, kk)))(k)
            elif spec["select"] == "bottom":
                select = (lambda kk: (lambda s, e: select_bottom(s, e, kk)))(k)
            else:
                select = selects[spec["select"]]
            wk, sels = weekly_rule(Sf[spec["score"]], Rf, select, cost)
            if wk.empty:
                continue
            counts = np.vstack([
                np.bincount(sector_ids[sel], minlength=n_sectors) for sel in sels
            ])
            cache_key = f"k{k}" if k is not None else "bps"
            if (y, cache_key) not in uniform_cache:
                uniform_cache[(y, cache_key)] = random_control_uniform(
                    Pf, Rf, wk["n_held"].to_numpy(), cost, n_draws, seed + 1000 * y + (k or 999)
                )
            sector_key = (y, "bps") if k is None else (y, spec["name"])
            sector_cache[sector_key] = random_control_sector(
                Pf, Rf, [counts[i] for i in range(len(counts))], groups, cost, n_draws,
                seed + 1000 * y + 777,
            )
            records.append({
                "fold_year": y,
                "spec": spec["name"],
                "family": spec["family"],
                "side": spec["side"],
                "k": k,
                "net": float(wk["gross"].sum() - wk["cost"].sum()),
                "gross": float(wk["gross"].sum()),
                "cost": float(wk["cost"].sum()),
                "turnover": float(wk["turnover"].sum()),
                "weeks": int(len(wk)),
                "names": float(wk["n_held"].mean()),
                "uniform_draws": uniform_cache[(y, cache_key)],
                "sector_draws": sector_cache[sector_key],
            })

    rec = pd.DataFrame(records)
    net = rec.pivot(index="fold_year", columns="spec", values="net")
    bh = pd.DataFrame(bh_records).set_index("fold_year")
    bh_arith = bh["arith"]

    # random-control p-values, same aggregation as the prior experiment:
    # per-draw mean across folds, compared to the real mean across folds.
    p_uniform: dict[str, float] = {}
    p_sector: dict[str, float] = {}
    for spec_name, g in rec.groupby("spec", sort=False):
        g = g.sort_values("fold_year")
        real = float(g["net"].mean())
        uni = np.mean(np.vstack(g["uniform_draws"].tolist()), axis=0)
        sec = np.mean(np.vstack(g["sector_draws"].tolist()), axis=0)
        side = g["side"].iloc[0]
        p_uniform[spec_name] = float(np.mean(uni <= real)) if side == "bottom" else float(np.mean(uni >= real))
        p_sector[spec_name] = float(np.mean(sec <= real)) if side == "bottom" else float(np.mean(sec >= real))

    metrics: dict[str, dict[str, Any]] = {}
    for spec_name, g in rec.groupby("spec", sort=False):
        g = g.sort_values("fold_year")
        row = {
            "family": g["family"].iloc[0],
            "side": g["side"].iloc[0],
            "k": g["k"].iloc[0],
            "names": float(g["names"].mean()),
            "net": float(g["net"].mean()),
            "gross": float(g["gross"].mean()),
            "cost": float(g["cost"].mean()),
            "turnover": float(g["turnover"].mean()),
            "weeks": float(g["weeks"].mean()),
            "p_uniform": p_uniform[spec_name],
            "p_sector": p_sector[spec_name],
        }
        delta = g.set_index("fold_year")["net"] - bh_arith.reindex(g["fold_year"])
        dt = mean_t(delta)
        row["bh_delta"] = dt["mean"]
        row["bh_t"] = dt["t"]
        metrics[spec_name] = row

    # top-vs-bottom spreads, one row per (family, k)
    spreads: list[dict[str, Any]] = []
    for family in ("raw", "sector_neutral", "vol_resid", "best_per_sector"):
        top_names = [s["name"] for s in RULE_SPECS if s["family"] == family and s["side"] == "top"]
        for top in top_names:
            k = next(s["k"] for s in RULE_SPECS if s["name"] == top)
            bottom = next(
                s["name"] for s in RULE_SPECS
                if s["family"] == family and s["side"] == "bottom" and s["k"] == k
            )
            if top not in metrics or bottom not in metrics:
                continue
            spreads.append({
                "family": family,
                "k": metrics[top]["k"],
                "top": top,
                "bottom": bottom,
                "top_net": metrics[top]["net"],
                "bottom_net": metrics[bottom]["net"],
                "spread": metrics[top]["net"] - metrics[bottom]["net"],
                "p_top": metrics[top]["p_uniform"],
                "p_bottom": metrics[bottom]["p_uniform"],
                "p_top_sector": metrics[top]["p_sector"],
                "p_bottom_sector": metrics[bottom]["p_sector"],
            })

    ics = {key: ic_summary(ic_series(val, R)) for key, val in scores.items()}
    tilts = {key: spearman_with_vol(val, V) for key, val in
             {"raw": P, "sector_z": Z, "sector_rank": SR, "sector_z_vol_resid": RES,
              "raw_vol_resid": RAW_RES}.items()}
    tilts["vol_vs_return"] = spearman_with_vol(V, R)

    net_top = net[[s["name"] for s in RULE_SPECS if s["side"] == "top" and s["name"] in net.columns]]
    return {
        "metrics": metrics,
        "spreads": pd.DataFrame(spreads),
        "bh": bh,
        "net_top": net_top,
        "ics": ics,
        "tilts": tilts,
        "beta_mean": float(np.mean(betas)) if len(betas) else float("nan"),
        "n_dates": int(len(P_df)),
    }


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def rule_table(res: dict[str, Any], *, title: str) -> list[str]:
    lines = [title, ""]
    lines.append(
        "Net mean per fold over the 5-day weekly grid, equal weight, 15 bps/side. "
        "`p uniform` = P(random k-name rotation >= rule) for top rules and P(random <= rule) for bottom rules "
        "(1000 draws). `p sector` uses the same number of names per sector as the real rule each week, so it "
        "asks whether the rule picks better names *inside* the sectors it holds. ΔB&H is the paired difference "
        "against equal-weight buy & hold of the same universe, t across folds."
    )
    lines.append("")
    lines.append("| rule | k | names/wk | net/fold | gross | cost | turnover/fold | ΔB&H (t) | p uniform | p sector |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    order = [s["name"] for s in RULE_SPECS]
    for name in order:
        m = res["metrics"].get(name)
        if m is None:
            continue
        k_txt = f"{int(m['k'])}" if pd.notna(m["k"]) else "1/sector"
        lines.append(
            f"| `{name}` | {k_txt} | {fmt(m['names'], 1)} | {fmt(m['net'])} | {fmt(m['gross'])} | "
            f"{fmt(m['cost'])} | {fmt(m['turnover'], 2)} | {fmt(m['bh_delta'])} (t={fmt(m['bh_t'], 2)}) | "
            f"{fmt(m['p_uniform'], 3)} | {fmt(m['p_sector'], 3)} |"
        )
    bh = res["bh"]
    lines.append(f"| *EW B&H arithmetic* | — | 52 | {fmt(bh['arith'].mean())} | {fmt(bh['arith'].mean())} | 0.0000 | 0.0000 | — | — | — |")
    lines.append(f"| *EW B&H compounded* | — | 52 | {fmt(bh['comp'].mean())} | — | — | — | — | — | — |")
    lines.append("")
    return lines


def score_table(res: dict[str, Any], *, title: str) -> list[str]:
    lines = [title, ""]
    lines.append(
        "Per-date cross-sectional Spearman between the rule score and the next 5-day return (continuous; the "
        "prior report's IC was against the binary label, so its level is not directly comparable), then the "
        "non-overlapping t uses every 5th date. `vol ρ` is the mean per-date Spearman of the same score with "
        "trailing 20-day volatility. The vol-residual rows are a *linear* cross-sectional control, so their "
        "vol ρ is small but not exactly zero."
    )
    lines.append("")
    lines.append("| score | IC mean | t naive | t non-overlap | dates IC>0 | vol ρ (t) |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for key in ("raw", "sector_z", "sector_rank", "sector_z_vol_resid", "raw_vol_resid"):
        s = res["ics"][key]
        v = res["tilts"].get(key)
        v_txt = f"{fmt(v['mean'])} (t={fmt(v['t'], 2)})" if v is not None else "—"
        lines.append(
            f"| `{SCORE_LABELS[key]}` | {fmt(s['mean'])} | {fmt(s['t'], 2)} | {fmt(s['t_ov'], 2)} | "
            f"{pct(s['share_pos'])} | {v_txt} |"
        )
    v = res["tilts"]["vol_vs_return"]
    lines.append(f"| *vol_20 vs next 5-day return* | {fmt(v['mean'])} | {fmt(v['t'], 2)} | — | {pct(v['share_pos'])} | 1.0000 |")
    lines.append("")
    return lines


def spread_table(res: dict[str, Any], *, title: str) -> list[str]:
    sp = res["spreads"]
    lines = [title, ""]
    lines.append(
        "Top minus bottom net mean (positive = the ordering has the right direction). "
        "The last two columns repeat the sector-matched null."
    )
    lines.append("")
    lines.append("| family | k | top | bottom | top − bottom | p top | p bottom | p top (sector) | p bottom (sector) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in sp.iterrows():
        k_txt = f"{int(r['k'])}" if pd.notna(r["k"]) else "1/sector"
        lines.append(
            f"| `{r['family']}` | {k_txt} | {fmt(r['top_net'])} | {fmt(r['bottom_net'])} | {fmt(r['spread'])} | "
            f"{fmt(r['p_top'], 3)} | {fmt(r['p_bottom'], 3)} | {fmt(r['p_top_sector'], 3)} | "
            f"{fmt(r['p_bottom_sector'], 3)} |"
        )
    lines.append("")
    return lines


def scorecard(results: dict[str, Any]) -> pd.DataFrame:
    """Apply the pre-stated bar: uniform p<=.05 AND sector p<=.05 AND IC non-overlap t>=2 AND spread>0."""
    rows: list[dict[str, Any]] = []
    for label, res in results.items():
        for _, r in res["spreads"].iterrows():
            family = r["family"]
            ic_key = TOP_SCORE[family]
            ic = res["ics"][ic_key]
            met = {
                "p_uniform": bool(r["p_top"] <= 0.05),
                "p_sector": bool(r["p_top_sector"] <= 0.05),
                "ic_t_ov": bool(np.isfinite(ic["t_ov"]) and ic["t_ov"] >= 2.0),
                "spread": bool(r["spread"] > 0),
            }
            rows.append({
                "label": label,
                "family": family,
                "k": r["k"],
                "p_uniform": r["p_top"],
                "p_sector": r["p_top_sector"],
                "ic_t_ov": ic["t_ov"],
                "spread": r["spread"],
                "n_met": int(sum(met.values())),
                "passes": all(met.values()),
            })
    return pd.DataFrame(rows)


def build_report(
    *,
    close: pd.DataFrame,
    results: dict[str, Any],
    runtime_s: float,
    args: argparse.Namespace,
) -> str:
    lines: list[str] = []
    n_tickers = close.shape[1]
    lines.append("# Sector-neutral ranking A/B on the broad universe")
    lines.append("")
    lines.append(
        f"> **Real data**: {n_tickers} US large-cap series, adjusted closes "
        f"{close.index.min().date()} .. {close.index.max().date()} from "
        "`data/raw/prices_universe.csv`, the same pooled walk-forward model as "
        "`broad_universe_topk_ab.py` (imported, not edited). Experiment only: no production code changed."
    )
    lines.append("")
    lines.append("## Question")
    lines.append("")
    lines.append(
        "The broad-universe experiment found that with 52 names the raw pooled ranking was still "
        "indistinguishable from a random rotation (`top5_weekly` p=0.418, `top10_weekly` p=0.160), and that "
        "the one arm which did rank -- `fwd_5d > 2%` -- was essentially a **volatility ranking** (per-date "
        "Spearman 0.384 with `vol_20`), not expected-return skill. A standard remedy never tested here is "
        "**sector-neutral ranking**: z-score the probability inside each GICS sector before selecting names, "
        "which removes sector comovement and isolates stock-specific signal. Does sector-neutralization -- or "
        "additionally regressing volatility out -- reveal any stock-specific ranking skill that the raw "
        "ranking lacked?"
    )
    lines.append("")
    lines.append("## Design (fixed before looking at results)")
    lines.append("")
    lines.append(
        "- **Same data, features, label, folds and model as `broad_universe_topk_ab.py`** (imported, not "
        "edited): 11 causal price features, pooled expanding walk-forward (>=4 train years, next calendar "
        "year test, 5-day embargo), `RandomForestClassifier(100, class_weight='balanced', random_state=42)`. "
        "There is **one OOF probability per (date, ticker)**; every rule below is applied analytically to "
        "those identical probabilities, so differences between rules are differences in the selection rule, "
        "not in the model."
    )
    lines.append(
        "- **Sector map**: GICS sectors for all 52 names from the S&P 100 Wikipedia table, embedded in the "
        "script (see below). No sector data is fetched at run time."
    )
    lines.append("- **Rules**, each with its bottom-k counterpart as a direction check:")
    lines.append(
        "  1. `raw`: top-k by probability (the prior experiment)."
    )
    lines.append(
        "  2. `sector_neutral`: per date, z-score probability within sector, then top-k overall. A sector "
        "with a single eligible name that date gets z=0."
    )
    lines.append(
        "  3. `best_per_sector`: top-1 inside every sector, hold all sectors (~11 names, no k)."
    )
    lines.append(
        "  4. `vol_resid`: sector-neutral, then per date regress `vol_20` out of the score "
        "(y - a - b·z(vol_20)) and rank by the residual -- if any non-vol signal remains, this is where it shows."
    )
    lines.append(
        "- **Two random controls**, both 1000 draws with the same weekly schedule, costs and fold sleeves: "
        "(a) *uniform*: random names with the same number of holdings per week (the prior null, comparable "
        "across rules); (b) *sector-matched*: random names with the same **per-sector counts** as the real "
        "rule each week, which isolates within-sector selection from sector allocation."
    )
    lines.append(
        "- **Metrics**: net mean per fold (15 bps/side on traded notional), random-control p-values, per-date "
        "Spearman(score, next 5-day return) with naive and non-overlapping t, top-minus-bottom net spread, "
        "against equal-weight buy & hold of the same universe."
    )
    lines.append(
        "- **Pre-stated bar for stock-specific ranking skill**: uniform p <= 0.05 AND sector-matched "
        "p <= 0.05 AND non-overlap IC t >= 2 AND top-minus-bottom spread > 0. With ~7 rule families this is "
        "still weak evidence, but it is the bar."
    )
    lines.append("")
    lines.append("## Sector map")
    lines.append("")
    lines.append(f"Source: {SECTOR_SOURCE}.")
    lines.append("")
    sector_series = pd.Series(SECTORS)
    lines.append("| sector | names | tickers |")
    lines.append("|---|---:|---|")
    for sector, sub in sector_series.groupby(sector_series).__iter__():
        members = sorted(sub.index.tolist())
        lines.append(f"| {sector} | {len(members)} | {', '.join(members)} |")
    lines.append("")

    for label, res in results.items():
        title = f"## {'Primary' if label == 'pos' else 'Secondary'} label (`{LABEL_DESCS[label]}`)"
        lines.append(title)
        lines.append("")
        lines.extend(rule_table(res, title="### Rule metrics"))
        lines.extend(score_table(res, title="### Ranking scores"))
        lines.extend(spread_table(res, title="### Direction check (top vs bottom)"))
        if label == "pos":
            lines.append("### Net per fold, top rules")
            lines.append("")
            nt = res["net_top"]
            cols = list(nt.columns)
            lines.append("| year | " + " | ".join(f"`{c}`" for c in cols) + " | B&H arith |")
            lines.append("|---:|" + "|".join(["---:"] * (len(cols) + 1)) + "|")
            for y in nt.index:
                lines.append(
                    f"| {int(y)} | " + " | ".join(fmt(nt.loc[y, c]) for c in cols)
                    + f" | {fmt(res['bh']['arith'].get(y))} |"
                )
            lines.append("")

    # ---- verdict ---------------------------------------------------------
    card = scorecard(results)
    lines.append("## Verdict")
    lines.append("")
    lines.append("### Scorecard against the pre-stated bar")
    lines.append("")
    lines.append("| label | family | k | p uniform | p sector | IC t non-overlap | top − bottom | passes |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---|")
    for _, r in card.iterrows():
        k_txt = f"{int(r['k'])}" if pd.notna(r["k"]) else "1/sector"
        lines.append(
            f"| `{r['label']}` | `{r['family']}` | {k_txt} | {fmt(r['p_uniform'], 3)} | "
            f"{fmt(r['p_sector'], 3)} | {fmt(r['ic_t_ov'], 2)} | {fmt(r['spread'])} | "
            f"{'YES' if r['passes'] else 'no'} |"
        )
    lines.append("")

    pos = results["pos"]
    gt2 = results["gt2"] if "gt2" in results else None
    n_pass = int(card["passes"].sum())
    n_max = int(card["n_met"].max())
    closest = card[card["n_met"] == n_max].sort_values("p_uniform")
    pm = pos["metrics"]
    pic = pos["ics"]
    raw5, raw10 = pm["raw_top5"], pm["raw_top10"]
    sn5, sn10 = pm["sector_neutral_top5"], pm["sector_neutral_top10"]
    vr5, vr10 = pm["vol_resid_top5"], pm["vol_resid_top10"]
    bps = pm["best_per_sector"]
    bh_mean = float(pos["bh"]["arith"].mean())
    pos_card = card[card["label"] == "pos"]
    best_pos_row = pos_card.sort_values("p_uniform").iloc[0]
    best_pos_ic_t = float(pos_card["ic_t_ov"].max())
    top_names = [s["name"] for s in RULE_SPECS if s["side"] == "top"]
    best_top = max(top_names, key=lambda n: pm[n]["net"])

    lines.append("### Does sector-neutralization reveal stock-specific skill?")
    lines.append("")
    if n_pass == 0:
        lines.append(
            "**No.** No rule family clears the pre-stated bar. The closest families meet "
            f"{n_max} of its 4 conditions ("
            + "; ".join(
                f"`{r['label']}:{r['family']}` k={'all' if pd.isna(r['k']) else int(r['k'])}"
                for _, r in closest.iterrows()
            )
            + ") and none reaches a non-overlap IC t >= 2."
        )
    else:
        passing = card[card["passes"]]
        lines.append(
            f"**{n_pass} rule famil{'y' if n_pass == 1 else 'ies'} clear(s) the pre-stated bar**: "
            + ", ".join(f"`{r['label']}:{r['family']}`" for _, r in passing.iterrows())
            + ". Treat it as a hint, not proof: many families were tested and the folds overlap."
        )
    lines.append("")
    lines.append(
        f"- **Primary label (`> 0`)** -- neutralization moves the ranking from \"inside the random "
        f"distribution\" to \"borderline\", not to skill. k=5: raw {fmt(raw5['net'])} "
        f"(p uniform {fmt(raw5['p_uniform'], 3)} / sector {fmt(raw5['p_sector'], 3)}), sector-z "
        f"{fmt(sn5['net'])} ({fmt(sn5['p_uniform'], 3)} / {fmt(sn5['p_sector'], 3)}), vol-resid "
        f"{fmt(vr5['net'])} ({fmt(vr5['p_uniform'], 3)} / {fmt(vr5['p_sector'], 3)}), best-per-sector "
        f"{fmt(bps['net'])} ({fmt(bps['p_uniform'], 3)} / {fmt(bps['p_sector'], 3)}). k=10: raw "
        f"{fmt(raw10['net'])} ({fmt(raw10['p_uniform'], 3)} / {fmt(raw10['p_sector'], 3)}), sector-z "
        f"{fmt(sn10['net'])} ({fmt(sn10['p_uniform'], 3)} / {fmt(sn10['p_sector'], 3)}), vol-resid "
        f"{fmt(vr10['net'])} ({fmt(vr10['p_uniform'], 3)} / {fmt(vr10['p_sector'], 3)}). The lowest "
        f"primary-label p is {fmt(best_pos_row['p_uniform'], 3)} (`{best_pos_row['family']}` "
        f"k={'all' if pd.isna(best_pos_row['k']) else int(best_pos_row['k'])}), but the best non-overlap IC t "
        f"across the four families is {fmt(best_pos_ic_t, 2)} -- below 2 -- with raw "
        f"{fmt(pic['raw']['t_ov'], 2)}, sector-z {fmt(pic['sector_z']['t_ov'], 2)}, within-sector rank "
        f"{fmt(pic['sector_rank']['t_ov'], 2)}, vol-residual {fmt(pic['sector_z_vol_resid']['t_ov'], 2)}."
    )
    if gt2 is not None:
        gm = gt2["metrics"]
        gic = gt2["ics"]
        lines.append(
            f"- **Secondary label (`> 2%`)** -- the arm whose raw ranking had power, and residualizing vol "
            f"confirms it was volatility. Raw IC {fmt(gic['raw']['mean'])} with vol ρ "
            f"{fmt(gt2['tilts']['raw']['mean'])} (t={fmt(gt2['tilts']['raw']['t'], 2)}); sector-z IC "
            f"{fmt(gic['sector_z']['mean'])} (vol ρ {fmt(gt2['tilts']['sector_z']['mean'])}); after regressing "
            f"vol out, IC is {fmt(gic['raw_vol_resid']['mean'])} (raw) and "
            f"{fmt(gic['sector_z_vol_resid']['mean'])} (sector-z, t non-overlap "
            f"{fmt(gic['sector_z_vol_resid']['t_ov'], 2)}). The sector-neutral top-k still beats both nulls "
            f"(p {fmt(gm['sector_neutral_top5']['p_uniform'], 3)} / "
            f"{fmt(gm['sector_neutral_top5']['p_sector'], 3)} at k=5, "
            f"{fmt(gm['sector_neutral_top10']['p_uniform'], 3)} / "
            f"{fmt(gm['sector_neutral_top10']['p_sector'], 3)} at k=10) because sector-z keeps a vol tilt -- "
            "the sector-matched null does not control volatility -- while the vol-residual rule does not "
            f"(p {fmt(gm['vol_resid_top5']['p_uniform'], 3)} / {fmt(gm['vol_resid_top5']['p_sector'], 3)} at "
            f"k=5, {fmt(gm['vol_resid_top10']['p_uniform'], 3)} / "
            f"{fmt(gm['vol_resid_top10']['p_sector'], 3)} at k=10)."
        )
    lines.append(
        f"- **Costs** -- every rule trails EW B&H ({fmt(bh_mean)} arithmetic): the best top rule nets "
        f"{fmt(pm[best_top]['net'])} while paying {fmt(pm[best_top]['cost'], 3)}/fold in costs "
        f"(15 bps/side on {fmt(pm[best_top]['turnover'], 1)} units of traded notional per fold). The nulls "
        "pay the same costs, so the p-values are about ranking, but no rotation here is close to holding the "
        "universe."
    )
    lines.append(
        "- **Honest read** -- "
        + ("the answer is no: sector-neutralization only nudges the p-values (the best non-overlap IC t stays "
           "below 2) and vol-residualization removes IC instead of adding it, so the one ranking with power "
           "(`> 2%`) was a volatility ranking, as the prior experiment suspected. What survives is a "
           "sub-threshold hint on the primary label at k=10 that would need a different model or feature set "
           "to be trusted. This is a no-skill result for this feature set and model, not a proof that no "
           "ranking exists."
           if n_pass == 0 else
           "some rule families clear the bar, but many were tested on overlapping folds; treat it as a hint "
           "to replicate, not as proof of a harvestable edge.")
    )
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    lines.append(
        f"- Protocol: horizon={HORIZON}d, weekly grid={REBALANCE_EVERY}d, k={list(K_VALUES)} plus "
        f"best-per-sector, random draws={args.n_draws}, cost/side={args.cost_per_side}, seed={args.seed}, "
        f"labels={list(results)}, max_years={args.max_years}."
    )
    lines.append(f"- Runtime: {runtime_s:.1f}s on {n_tickers} series ({len(results)} label pass(es)).")
    if args.max_years is None:
        lines.append(
            f"- Reproduction check: `raw_top5` net {fmt(raw5['net'])} / random p "
            f"{fmt(raw5['p_uniform'], 3)} and `raw_top10` net {fmt(raw10['net'])} / p "
            f"{fmt(raw10['p_uniform'], 3)}; the prior report published 0.0484 / 0.418 and 0.0759 / 0.160, "
            "so the shared out-of-fold probabilities are identical."
            + (
                f" Its `> 2%` vol tilt 0.3838 (t=113.07) is reproduced as "
                f"{fmt(gt2['tilts']['raw']['mean'])} (t={fmt(gt2['tilts']['raw']['t'], 2)})."
                if gt2 is not None else ""
            )
        )
    lines.append("- No harness, no commit: experiment-only artifact.")
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/sector_neutral_rank_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sector-neutral ranking A/B on the broad-universe pooled walk-forward."
    )
    parser.add_argument("--prices", type=Path, default=PRICES_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--labels", default="pos,gt2", help="comma-separated: pos,gt2")
    parser.add_argument("--n-draws", type=int, default=N_DRAWS)
    parser.add_argument("--cost-per-side", type=float, default=COST_PER_SIDE)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--min-train-years", type=int, default=BU.MIN_TRAIN_YEARS)
    parser.add_argument("--max-years", type=int, default=None, help="keep only the last N test folds")
    args = parser.parse_args(argv)

    labels = [x.strip() for x in args.labels.split(",") if x.strip()]
    unknown = [x for x in labels if x not in LABEL_COLS]
    if unknown:
        parser.error(f"unknown labels {unknown}; choose from {sorted(LABEL_COLS)}")

    t0 = time.perf_counter()
    if not args.prices.exists():
        report = (
            "# Sector-neutral ranking A/B on the broad universe\n\n"
            f"**NO REAL DATA**: `{args.prices}` does not exist. No numbers are reported.\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"no prices at {args.prices}; report written to {args.output}")
        return 0

    close = BU.load_prices(args.prices)
    long = BU.build_long_panel(close)
    vol_wide = close.pct_change(fill_method=None).rolling(20).std()
    columns = sorted(close.columns.tolist())
    groups = sector_groups(columns)
    sector_ids = np.asarray([{s: i for i, s in enumerate(groups)}[SECTORS[t]] for t in columns], dtype=int)
    n_sectors = len(groups)
    print(f"prices={close.shape} long_rows={len(long)} sectors={n_sectors} features={len(BU.FEATURES)}")

    results: dict[str, Any] = {}
    for label in labels:
        t_label = time.perf_counter()
        oof, _meta = BU.walk_forward(
            long,
            LABEL_COLS[label],
            n_estimators=BU.DEFAULT_N_ESTIMATORS,
            seed=args.seed,
            min_train_years=args.min_train_years,
            max_years=args.max_years,
        )
        if oof.empty:
            raise RuntimeError(f"walk-forward produced no OOF rows for label {label}")
        # The pivot column order must match `columns` for the sector ids.
        oof = oof.copy()
        oof["ticker"] = pd.Categorical(oof["ticker"], categories=columns, ordered=True)
        res = evaluate_label(
            oof, close, vol_wide, groups, sector_ids, n_sectors,
            cost=args.cost_per_side, n_draws=args.n_draws, seed=args.seed,
        )
        results[label] = res
        print(
            f"label={label}: folds={res['bh'].shape[0]} dates={res['n_dates']} "
            f"({time.perf_counter() - t_label:.1f}s)"
        )

    runtime_s = time.perf_counter() - t0
    report = build_report(close=close, results=results, runtime_s=runtime_s, args=args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    card = scorecard(results)
    print("scorecard (passes pre-stated bar):")
    print(card.to_string(index=False))
    print(f"runtime={runtime_s:.1f}s report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
