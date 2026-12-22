#!/usr/bin/env python
"""Monte Carlo: at what gain threshold should capital be permanently withdrawn?

Question (user): "a partir de que umbral convendria retirar dinero para siempre
para asegurar una ganancia?" -- i.e. lock in a gain instead of letting it ride.

Return process
--------------
Equal-weight daily portfolio of the 7 tickers in
``data/interim/features_<T>_ml_ready.csv`` (daily simple returns,
2007-10-18 .. 2026-03-25, weights renormalised over the tickers alive on each
day).  This is an upward-biased process (mega-cap survivors), see the report.

Generators (2000 paths x 20 years of daily returns; the 10-year main analysis
is a prefix of the same paths, so horizon comparisons reuse identical paths)
--------------------------------------------------------------------------
G1 ``block``      circular block bootstrap of the empirical daily returns,
                  block = 20 trading days (keeps volatility clustering).
                  Nonparametric: no distributional assumption.
G2 ``markov``     Gaussian HMM on daily returns, Baum-Welch implemented in
                  numpy (batched over series), k in {2,3} selected by BIC,
                  simulated through the fitted Markov chain.
G3 ``sentiment``  news conditioning: 2-state Markov chain on
                  sign(mean sentiment_compound across tickers)
                  (``data/raw/news_<T>_daily_sentiment.csv``, 2017+); at each
                  block start the sign state picks the pool of historical
                  block starts, the block itself is copied from the full return
                  series (joint dynamics inside the block are preserved).

Policies (start capital 1.0, no contributions, horizon 10y unless stated)
------------------------------------------------------------------------
``hold``            never withdraw.
``thresh_X``        first time equity >= 1+X: withdraw ALL capital and keep it
                    in cash at 0% forever ("retirar para siempre" = the gain is
                    locked, never reinvested).
``partial_X_0.5``   first touch of 1+X: withdraw 50% permanently, keep 50%
                    invested (withdrawn cash at 0% / 4%).
``ratchet_0.25``    every new high of +20% above the previous high: withdraw
                    25% of the gain above that high.
``periodic_f``      at each year end withdraw f of the year's profit (if > 0).

Metrics per policy: P(secured) = P(total wealth >= 1), median / mean / P5 of
terminal total wealth, regret = P(terminal < 50% of the path's running peak),
and certainty equivalents (CE) of total wealth = invested + withdrawn, with
withdrawn cash compounded at 0%/yr and 4%/yr, under log utility and CRRA
gamma in GAMMAS.

Parameter uncertainty
---------------------
200 bootstrap refits of each generator (block-resample the return series,
refit mean/vol/HMM/sentiment-pool parameters), 200 paths each, 10y horizon.
For every refit the best policy by CE (gamma = 1, 2, 5, cash at 4%) is
recorded -> "% of refits where each policy is best".

Determinism: every stage uses a fixed child seed of SEED; no wall-clock input
affects the numbers (runtime is printed but not used).

Usage:
    uv run python docs/research/withdrawal_policy_mc.py

Writes: docs/research/withdrawal_policy_mc_report.md
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- config
SEED = 42
N_PATHS = 2000
BLOCK = 20
TRADING_DAYS = 252
HORIZON_YEARS = 20
HORIZONS = (2, 5, 10, 20)
MAIN_YEARS = 10
RF_ANNUAL = 0.04
N_REFITS = 200
REFIT_PATHS = 200
REFIT_CHUNK = 50
GAMMAS = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 7.0, 10.0)
X_GRID = (0.25, 0.5, 1.0, 2.0, 5.0)
PARTIAL_F = 0.5
RATCHET_TRIGGER = 0.2
RATCHET_F = 0.25
PERIODIC_F = (0.25, 0.5)
TICKERS = ("AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA")
ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs" / "research" / "withdrawal_policy_mc_report.md"

THRESH = [f"thresh_{x:g}" for x in X_GRID]
PARTIAL = [f"partial_{x:g}_{PARTIAL_F:g}" for x in X_GRID]
RATCHET = f"ratchet_{RATCHET_F:g}"
PERIODIC = [f"periodic_{f:g}" for f in PERIODIC_F]
POLICIES = ["hold"] + THRESH + PARTIAL + [RATCHET] + PERIODIC
GEN_NAMES = ("block", "markov", "sentiment")
GEN_LABEL = {
    "block": "G1 block bootstrap",
    "markov": "G2 HMM Markov",
    "sentiment": "G3 sentiment-conditioned",
}


# --------------------------------------------------------------------------- data
def load_ew_returns() -> pd.Series:
    frames = {}
    for t in TICKERS:
        df = pd.read_csv(
            ROOT / "data" / "interim" / f"features_{t}_ml_ready.csv",
            usecols=["timestamp", "close"],
        )
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        frames[t] = df.set_index("timestamp")["close"].pct_change(fill_method=None)
    R = pd.DataFrame(frames).sort_index()
    return R.mean(axis=1, skipna=True).dropna()


def load_sentiment(idx: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """Positions in ``idx`` with a sentiment observation, and the sign (+1/-1)."""
    parts = []
    for t in TICKERS:
        p = ROOT / "data" / "raw" / f"news_{t}_daily_sentiment.csv"
        if not p.exists():
            continue
        s = pd.read_csv(p, usecols=["date", "sentiment_compound"])
        s["date"] = pd.to_datetime(s["date"])
        parts.append(s.set_index("date")["sentiment_compound"])
    s = pd.concat(parts).groupby(level=0).mean().sort_index()
    s = s.reindex(idx).ffill()
    valid = s.notna().to_numpy()
    pos = np.flatnonzero(valid)
    signs = np.where(s.to_numpy()[valid] > 0, 1, -1)
    return pos, signs


# ------------------------------------------------------------------- generators
def gen_block(r: np.ndarray, n_paths: int, horizon: int, rng, block: int = BLOCK) -> np.ndarray:
    """Circular block bootstrap. r may be (n,) or (n, d)."""
    n = len(r)
    n_blocks = int(np.ceil(horizon / block))
    starts = rng.integers(0, n, size=(n_paths, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    idx = idx.reshape(n_paths, -1)[:, :horizon]
    return r[idx]


def _gauss_pdf(x, mu, sigma):
    return np.exp(-0.5 * ((x - mu) / sigma) ** 2) / (sigma * np.sqrt(2 * np.pi))


def fit_hmm_batch(X: np.ndarray, k: int, n_iter: int = 35, tol: float = 1e-4) -> dict:
    """Gaussian HMM (Baum-Welch) for a batch of 1-D series, X: (B, T).

    Scaling-based forward-backward; deterministic quantile initialisation.
    Returns arrays of shape (B, ...) plus loglik / bic.
    """
    X = np.atleast_2d(X).astype(float)
    B, T = X.shape
    sd = X.std(axis=1, keepdims=True) + 1e-12
    qs = np.quantile(X, np.linspace(0.5 / k, 1 - 0.5 / k, k), axis=1).T
    mu = np.sort(qs, axis=1)
    sigma = np.repeat(sd * 0.8, k, axis=1)
    A = np.full((B, k, k), 0.1 / max(k - 1, 1))
    for b in range(B):
        np.fill_diagonal(A[b], 0.9)
    pi = np.full((B, k), 1.0 / k)
    ll_old = np.full(B, -np.inf)
    ll = ll_old
    for _ in range(n_iter):
        b = _gauss_pdf(X[:, :, None], mu[:, None, :], sigma[:, None, :])  # (B,T,k)
        alpha = np.empty((B, T, k))
        c = np.empty((B, T))
        a = pi * b[:, 0]
        c[:, 0] = a.sum(axis=1)
        alpha[:, 0] = a / c[:, 0, None]
        for t in range(1, T):
            a = np.einsum("bk,bkj->bj", alpha[:, t - 1], A) * b[:, t]
            c[:, t] = a.sum(axis=1)
            alpha[:, t] = a / c[:, t, None]
        ll = np.log(c).sum(axis=1)
        beta = np.empty_like(alpha)
        beta[:, -1] = 1.0
        for t in range(T - 2, -1, -1):
            beta[:, t] = (
                np.einsum("bkj,bj->bk", A, b[:, t + 1] * beta[:, t + 1]) / c[:, t + 1, None]
            )
        gamma = alpha * beta
        gamma /= gamma.sum(axis=2, keepdims=True)
        A = np.einsum(
            "bti,bij,btj->bij", alpha[:, :-1], A, b[:, 1:] * beta[:, 1:] / c[:, 1:, None]
        ) / gamma[:, :-1].sum(axis=1)[:, :, None]
        pi = gamma[:, 0] / gamma[:, 0].sum(axis=1, keepdims=True)
        mu = (gamma * X[:, :, None]).sum(axis=1) / gamma.sum(axis=1)
        var = (gamma * (X[:, :, None] - mu[:, None, :]) ** 2).sum(axis=1) / gamma.sum(axis=1)
        sigma = np.sqrt(np.maximum(var, 1e-12))
        if np.all(np.abs(ll - ll_old) < tol * np.maximum(1.0, np.abs(ll_old))):
            break
        ll_old = ll
    order = np.argsort(mu, axis=1)
    mu = np.take_along_axis(mu, order, axis=1)
    sigma = np.take_along_axis(sigma, order, axis=1)
    A = np.take_along_axis(A, order[:, :, None], axis=1)
    A = np.take_along_axis(A, order[:, None, :], axis=2)
    pi = np.take_along_axis(pi, order, axis=1)
    pi /= pi.sum(axis=1, keepdims=True)
    p = (k - 1) + k * (k - 1) + 2 * k
    bic = -2.0 * ll + p * np.log(T)
    return dict(A=A, mu=mu, sigma=sigma, pi=pi, loglik=ll, bic=bic, k=k)


def fit_hmm(x: np.ndarray, k: int, **kw) -> dict:
    out = fit_hmm_batch(x[None, :], k, **kw)
    return {key: (val[0] if isinstance(val, np.ndarray) and val.ndim > 0 and val.shape[0] == 1 else val)
            for key, val in out.items()}


def stationary(A: np.ndarray) -> np.ndarray:
    vals, vecs = np.linalg.eig(A.T)
    v = np.real(vecs[:, np.argmin(np.abs(vals - 1.0))])
    v = np.abs(v)
    return v / v.sum()


def simulate_hmm(params: dict, n_paths: int, horizon: int, rng) -> np.ndarray:
    A, mu, sigma = params["A"], params["mu"], params["sigma"]
    k = len(mu)
    pi = stationary(A)
    C = np.cumsum(A, axis=1)
    C[:, -1] = 1.0
    states = np.empty((n_paths, horizon), dtype=np.int16)
    states[:, 0] = rng.choice(k, size=n_paths, p=pi)
    U = rng.random((n_paths, horizon))
    for t in range(1, horizon):
        states[:, t] = (U[:, t][:, None] > C[states[:, t - 1]]).sum(axis=1)
    return mu[states] + sigma[states] * rng.standard_normal((n_paths, horizon))


def sign_chain(signs: np.ndarray) -> np.ndarray:
    """2x2 transition matrix over states 0 = negative, 1 = positive."""
    s = (signs > 0).astype(int)
    A = np.ones((2, 2))  # add-one smoothing
    for a, b in zip(s[:-1], s[1:]):
        A[a, b] += 1
    return A / A.sum(axis=1, keepdims=True)


def gen_sentiment(
    r_full: np.ndarray,
    pos_in_full: np.ndarray,
    signs: np.ndarray,
    n_paths: int,
    horizon: int,
    rng,
    block: int = BLOCK,
) -> np.ndarray:
    """Block starts drawn from the pool matching a simulated sentiment-sign state.

    ``pos_in_full`` are positions in ``r_full`` where sentiment exists; ``signs``
    their sign.  The sign Markov chain advances by ``block`` days between block
    starts (A^block), the block content keeps the empirical joint dynamics.
    """
    A = sign_chain(signs)
    A_block = np.linalg.matrix_power(A, block)
    C = np.cumsum(A_block, axis=1)
    C[:, -1] = 1.0
    pi = stationary(A_block)
    pools = [pos_in_full[signs < 0], pos_in_full[signs > 0]]
    n = len(r_full)
    n_blocks = int(np.ceil(horizon / block))
    out = np.empty((n_paths, horizon))
    st = rng.choice(2, size=n_paths, p=pi)
    U = rng.random((n_paths, n_blocks))
    for bi in range(n_blocks):
        starts = np.empty(n_paths, dtype=int)
        for s in (0, 1):
            m = st == s
            if m.any():
                starts[m] = rng.choice(pools[s], size=int(m.sum()))
        idx = (starts[:, None] + np.arange(block)[None, :]) % n
        lo, hi = bi * block, min((bi + 1) * block, horizon)
        out[:, lo:hi] = r_full[idx][:, : hi - lo]
        st = (U[:, bi][:, None] > C[st]).sum(axis=1)
    return out


# ---------------------------------------------------------------------- policies
def apply_policies(R: np.ndarray, rf_daily: float) -> dict[str, dict[str, np.ndarray]]:
    """All policies on the same return matrix R: (n_paths, T).

    Returns {policy: {total0, total4, peak}} where total = invested + withdrawn
    (cash at 0% / 4% respectively) and peak is the running max of total at 0%.
    """
    n, T = R.shape
    E = np.cumprod(1.0 + R, axis=1)
    final = E[:, -1]
    cummax = np.maximum.accumulate(E, axis=1)
    rows = np.arange(n)
    out: dict[str, dict[str, np.ndarray]] = {}

    out["hold"] = dict(total0=final, total4=final, peak=cummax[:, -1])

    for x in X_GRID:
        hit = E >= 1.0 + x
        any_hit = hit.any(axis=1)
        idx = np.where(any_hit, hit.argmax(axis=1), T - 1)
        val = E[rows, idx]
        growth = (1.0 + rf_daily) ** (T - 1 - idx)
        out[f"thresh_{x:g}"] = dict(
            total0=np.where(any_hit, val, final),
            total4=np.where(any_hit, val * growth, final),
            peak=np.where(any_hit, val, cummax[:, -1]),
        )
        f = PARTIAL_F
        out[f"partial_{x:g}_{f:g}"] = dict(
            total0=np.where(any_hit, (1.0 - f) * final + f * val, final),
            total4=np.where(any_hit, (1.0 - f) * final + f * val * growth, final),
            peak=np.where(any_hit, (1.0 - f) * cummax[:, -1] + f * val, cummax[:, -1]),
        )

    # ratchet: withdraw RATCHET_F of the gain above the previous high whenever
    # equity is >= 1.2 x that high.  Withdrawals move wealth to cash, so the
    # running peak of TOTAL wealth is untouched by the withdrawal itself.
    eq = np.ones(n)
    hwm = np.ones(n)
    cash0 = np.zeros(n)
    cash4 = np.zeros(n)
    peak = np.ones(n)
    for t in range(T):
        eq *= 1.0 + R[:, t]
        cash4 *= 1.0 + rf_daily
        peak = np.maximum(peak, eq + cash0)
        trig = eq >= hwm * (1.0 + RATCHET_TRIGGER)
        if trig.any():
            wd = np.where(trig, RATCHET_F * (eq - hwm), 0.0)
            eq -= wd
            cash0 += wd
            cash4 += wd
            hwm = np.where(trig, eq, hwm)
    out[RATCHET] = dict(total0=eq + cash0, total4=eq + cash4, peak=peak)

    # periodic: at each year end withdraw f of the profit since the last mark.
    for f in PERIODIC_F:
        eq = np.ones(n)
        basis = np.ones(n)
        cash0 = np.zeros(n)
        cash4 = np.zeros(n)
        peak = np.ones(n)
        t = 0
        while t < T:
            end = min(t + TRADING_DAYS, T)
            cash4 *= 1.0 + RF_ANNUAL  # annual approximation for the cash leg
            path = eq[:, None] * np.cumprod(1.0 + R[:, t:end], axis=1)
            peak = np.maximum(peak, (path + cash0[:, None]).max(axis=1))
            eq = path[:, -1]
            wd = f * np.maximum(eq - basis, 0.0)
            eq -= wd
            cash0 += wd
            cash4 += wd
            basis = eq
            t = end
        out[f"periodic_{f:g}"] = dict(total0=eq + cash0, total4=eq + cash4, peak=peak)
    return out


# ----------------------------------------------------------------------- metrics
def ce(W: np.ndarray, gamma: float) -> float:
    if gamma == 1.0:
        return float(np.exp(np.mean(np.log(W))))
    return float(np.mean(W ** (1.0 - gamma)) ** (1.0 / (1.0 - gamma)))


def eval_policy(res: dict[str, np.ndarray], regret_level: float = 0.5) -> dict:
    W0, W4, peak = res["total0"], res["total4"], res["peak"]
    m = dict(
        secured=float((W0 >= 1.0).mean()),
        median=float(np.median(W0)),
        mean=float(W0.mean()),
        p5=float(np.quantile(W0, 0.05)),
        regret=float((W0 < regret_level * peak).mean()),
    )
    for g in GAMMAS:
        m[f"ce{g:g}_0"] = ce(W0, g)
        m[f"ce{g:g}_4"] = ce(W4, g)
    return m


# ------------------------------------------------------------------------- main
def main() -> None:
    t_start = time.perf_counter()
    rng = np.random.default_rng(SEED)
    ew = load_ew_returns()
    r = ew.to_numpy()
    n = len(r)
    rf_daily = (1.0 + RF_ANNUAL) ** (1.0 / TRADING_DAYS) - 1.0
    pos_in_full, signs = load_sentiment(ew.index)
    HMAX = HORIZON_YEARS * TRADING_DAYS

    # ---- main generators
    P_block = gen_block(r, N_PATHS, HMAX, np.random.default_rng(SEED + 1))

    fits = {k: fit_hmm(r, k) for k in (2, 3)}
    k_best = min(fits, key=lambda k: fits[k]["bic"])
    P_markov = simulate_hmm(fits[k_best], N_PATHS, HMAX, np.random.default_rng(SEED + 2))

    P_sent = gen_sentiment(
        r, pos_in_full, signs, N_PATHS, HMAX, np.random.default_rng(SEED + 3)
    )
    paths = {"block": P_block, "markov": P_markov, "sentiment": P_sent}

    # ---- policy evaluation at every horizon (prefixes of the same paths)
    results: dict[str, dict[int, dict[str, dict]]] = {}
    for g in GEN_NAMES:
        results[g] = {}
        for years in HORIZONS:
            pol = apply_policies(paths[g][:, : years * TRADING_DAYS], rf_daily)
            results[g][years] = {name: eval_policy(d) for name, d in pol.items()}

    # ---- generator fidelity (annualised mean / vol of the simulated returns)
    fidelity = {}
    for g in GEN_NAMES:
        x = paths[g][:, : MAIN_YEARS * TRADING_DAYS]
        fidelity[g] = dict(
            ann_mean=float(x.mean() * TRADING_DAYS),
            ann_vol=float(x.std() * np.sqrt(TRADING_DAYS)),
            kurt=float(pd.Series(x.ravel()).kurt()),
        )

    # ---- parameter uncertainty: N_REFITS bootstrap refits per generator
    t_unc = time.perf_counter()
    rng_u = np.random.default_rng(SEED + 10)
    H = MAIN_YEARS * TRADING_DAYS
    un_gammas = (1.0, 2.0, 5.0)
    best_policy = {g: {gm: [] for gm in un_gammas} for g in GEN_NAMES}
    paired = np.column_stack([pos_in_full, signs])  # refit pool of sentiment days
    for b in range(N_REFITS):
        r_b = gen_block(r, 1, n, rng_u)[0]
        P_b = gen_block(r_b, REFIT_PATHS, H, rng_u)
        h_b = fit_hmm(r_b, k_best)
        P_m = simulate_hmm(h_b, REFIT_PATHS, H, rng_u)
        pair_b = gen_block(paired, 1, len(paired), rng_u)[0]
        P_s = gen_sentiment(
            r, pair_b[:, 0].astype(int), pair_b[:, 1].astype(int),
            REFIT_PATHS, H, rng_u,
        )
        for g, P in (("block", P_b), ("markov", P_m), ("sentiment", P_s)):
            pol = apply_policies(P, rf_daily)
            for gm in un_gammas:
                ces = {name: ce(d["total4"], gm) for name, d in pol.items()}
                best_policy[g][gm].append(max(ces, key=ces.get))
    unc_runtime = time.perf_counter() - t_unc

    # ---- crossover analysis (main horizon)
    def crossover(g: str, years: int = MAIN_YEARS) -> dict:
        res = results[g][years]
        out = dict(gamma_star_thresh=None, x_star=None, gamma_star_any=None,
                   best_any=None, per_x={})
        for x in X_GRID:
            name = f"thresh_{x:g}"
            star = next((gm for gm in GAMMAS if res[name][f"ce{gm:g}_0"] > res["hold"][f"ce{gm:g}_0"]), None)
            out["per_x"][x] = star
            if star is not None and (out["gamma_star_thresh"] is None or star < out["gamma_star_thresh"]):
                out["gamma_star_thresh"] = star
        if out["gamma_star_thresh"] is not None:
            at = out["gamma_star_thresh"]
            cand = {x: res[f"thresh_{x:g}"][f"ce{at:g}_0"] for x in X_GRID}
            out["x_star"] = max(cand, key=cand.get)
            out["ratio_at_star"] = cand[out["x_star"]] / res["hold"][f"ce{at:g}_0"]
        for gm in GAMMAS:
            best = max(POLICIES, key=lambda p: res[p][f"ce{gm:g}_0"])
            if best != "hold" and out["gamma_star_any"] is None:
                out["gamma_star_any"] = gm
                out["best_any"] = best
        return out

    crossovers = {g: crossover(g) for g in GEN_NAMES}

    # flip matrix: per generator/horizon the best policy at gamma = 1, 5, 10.
    # A policy must beat hold by >1% in CE to count as a flip, otherwise the
    # cell reads "hold (tie)" -- MC noise on 2000 paths is of that order.
    FLIP_MARGIN = 0.01
    flip = {}
    for g in GEN_NAMES:
        flip[g] = {}
        for years in HORIZONS:
            flip[g][years] = {}
            for gm in (1.0, 5.0, 10.0):
                res = results[g][years]
                key = f"ce{gm:g}_0"
                best = max(POLICIES, key=lambda p: res[p][key])
                if best != "hold" and res[best][key] <= res["hold"][key] * (1 + FLIP_MARGIN):
                    best = "hold (tie)"
                flip[g][years][gm] = best

    runtime = time.perf_counter() - t_start

    # ------------------------------------------------------------------ report
    def fmt(x: float, d: int = 3) -> str:
        return f"{x:.{d}f}"

    def md_table(header, rows) -> str:
        lines = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
        lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
        return "\n".join(lines)

    md = []
    add = md.append
    add("# Withdrawal policy Monte Carlo - at what gain threshold should capital be locked?\n")
    add("_Generated by `docs/research/withdrawal_policy_mc.py` (deterministic seeds, "
        f"SEED={SEED}). Runtime: {runtime:.1f}s._\n")
    add("## Question\n")
    add("At what gain threshold is it worth withdrawing capital forever (locking the gain) "
        "instead of staying invested? Answered with numbers on the equal-weight portfolio of "
        f"{len(TICKERS)} tickers, under three return generators and parameter uncertainty.\n")

    add("## Data and return process\n")
    add(md_table(
        ["item", "value"],
        [
            ["tickers", ", ".join(TICKERS)],
            ["days", f"{n} ({ew.index[0].date()} .. {ew.index[-1].date()})"],
            ["mean daily return", f"{r.mean():.5f}  ({r.mean() * TRADING_DAYS:.1%}/yr arithmetic)"],
            ["daily vol", f"{r.std():.5f}  ({r.std() * np.sqrt(TRADING_DAYS):.1%}/yr)"],
            ["skew / excess kurtosis", f"{pd.Series(r).skew():.2f} / {pd.Series(r).kurt():.2f}"],
            ["min / max daily", f"{r.min():.4f} / {r.max():.4f}"],
        ],
    ))
    add("\n**Survivorship warning.** These 7 tickers are the survivors of a much larger "
        "universe; the process has a ~29%/yr arithmetic drift and only ~29%/yr vol, which is far "
        "more favourable than a random stock. A withdrawal policy is worth more on a process with "
        "real bust risk - the numbers below are optimistic for holding.\n")

    add("## Method\n")
    add("- **G1 block**: circular block bootstrap, block = 20 days, 2000 paths x 20 years.")
    add("- **G2 markov**: Gaussian HMM (Baum-Welch in numpy), k in {2,3} by BIC, paths from the fitted chain.")
    add("- **G3 sentiment**: block starts drawn from the pool matching a simulated sign state of "
        "the mean news sentiment (2017+, 2-state Markov chain, A^block between starts).")
    add("- **Parameter uncertainty**: "
        f"{N_REFITS} bootstrap refits per generator x {REFIT_PATHS} paths, 10y, best policy by CE recorded.")
    add("- **Policies**: hold; thresh_X = withdraw ALL at first touch of 1+X (cash 0% forever); "
        "partial_X_0.5 = withdraw half at first touch; ratchet_0.25 = at each +20% new high withdraw 25% "
        "of the gain above the previous high; periodic_f = withdraw f of each year's profit at year end.")
    add("- **Metrics**: total wealth = invested + withdrawn, withdrawn cash compounded at 0% and 4%/yr. "
        "CE = certainty equivalent (log for gamma=1, CRRA otherwise). Regret = P(terminal < 50% of the path's peak).\n")

    add("### HMM fits (G2)\n")
    rows = []
    for k, h in fits.items():
        rows.append([
            k,
            fmt(h["bic"], 1),
            fmt(h["loglik"], 1),
            ", ".join(f"{m * 100:+.3f}%" for m in h["mu"]),
            ", ".join(f"{s * 100:.3f}%" for s in h["sigma"]),
            ", ".join(f"{1 / (1 - h['A'][i, i]):.1f}d" for i in range(k)),
            "chosen" if k == k_best else "",
        ])
    add(md_table(["k", "BIC", "loglik", "state means (daily)", "state sigmas", "expected durations", ""], rows))
    hb = fits[k_best]
    add(f"\nChosen k = {k_best} (lowest BIC). Transition matrix of the chosen fit:\n")
    add(md_table([""] + [f"to s{j}" for j in range(k_best)],
                 [[f"from s{i}"] + [fmt(hb["A"][i, j], 4) for j in range(k_best)] for i in range(k_best)]))

    add("\n### Sentiment sign chain (G3)\n")
    A_s = sign_chain(signs)
    add(md_table(
        ["", "P(next neg)", "P(next pos)"],
        [["P(neg)", fmt(A_s[0, 0], 3), fmt(A_s[0, 1], 3)],
         ["P(pos)", fmt(A_s[1, 0], 3), fmt(A_s[1, 1], 3)]],
    ))
    add(f"\n{len(signs)} sentiment days (2017+), {np.mean(signs > 0):.1%} positive. "
        "Limitations: 7 mega-cap survivors only, sentiment is contemporaneous (not causal), "
        "and the sign conditioning only changes which historical blocks are drawn - it cannot "
        "invent a return-sentiment link that the data does not have. Because block starts are "
        "confined to the sentiment-covered period, G3 is drawn from the post-2017 sample and is "
        f"even more bull-heavy than G1 ({fidelity['sentiment']['ann_mean']:.1%}/yr vs "
        f"{fidelity['block']['ann_mean']:.1%}/yr arithmetic mean).\n")

    add("### Generator fidelity (10y paths, annualised)\n")
    add(md_table(
        ["generator", "ann. mean", "ann. vol", "kurtosis"],
        [[GEN_LABEL[g], fmt(fidelity[g]["ann_mean"], 3), fmt(fidelity[g]["ann_vol"], 3),
          fmt(fidelity[g]["kurt"], 2)] for g in GEN_NAMES]
        + [["empirical (10y sample)", fmt(r.mean() * TRADING_DAYS, 3),
            fmt(r.std() * np.sqrt(TRADING_DAYS), 3), fmt(pd.Series(r).kurt(), 2)]],
    ))

    add("\n## Main results - 10y horizon, all policies\n")
    for g in GEN_NAMES:
        add(f"### {GEN_LABEL[g]}\n")
        rows = []
        for p in POLICIES:
            m = results[g][MAIN_YEARS][p]
            rows.append([p, f"{m['secured']:.1%}", fmt(m["median"], 2), fmt(m["mean"], 2),
                         fmt(m["p5"], 2), f"{m['regret']:.1%}", fmt(m["ce1_0"], 3),
                         fmt(m["ce1_4"], 3), fmt(m["ce2_4"], 3), fmt(m["ce5_4"], 3)])
        add(md_table(["policy", "P(secured)", "median", "mean", "P5", "regret", "CE log (0%)",
                      "CE log (4%)", "CE γ2 (4%)", "CE γ5 (4%)"], rows))
        add("")

    add("## Crossover: does withdrawing ever beat holding on a CE basis?\n")
    add("CE of total wealth, withdrawn cash at 0% (the 4% variant only helps withdrawal). "
        "γ* = first risk aversion on the grid where a policy beats hold.\n")
    rows = []
    for g in GEN_NAMES:
        c = crossovers[g]
        per_x = ", ".join(f"X={x:g}: " + ("never" if c["per_x"][x] is None else f"γ≥{c['per_x'][x]:g}")
                         for x in X_GRID)
        rows.append([GEN_LABEL[g],
                     "never" if c["gamma_star_thresh"] is None else f"{c['gamma_star_thresh']:g}",
                     "-" if c["x_star"] is None else f"{c['x_star']:g}",
                     "never" if c["gamma_star_any"] is None else f"{c['gamma_star_any']:g}",
                     "-" if c["best_any"] is None else c["best_any"],
                     per_x])
    add(md_table(["generator", "γ* (thresh family)", "X* at γ*", "γ* (any policy)", "best at γ*", "per-X crossover"], rows))
    add("")

    add("### CE by risk aversion (10y)\n")
    for g in GEN_NAMES:
        res = results[g][MAIN_YEARS]
        rows = []
        for gm in GAMMAS:
            best = max(POLICIES, key=lambda p: res[p][f"ce{gm:g}_0"])
            rows.append([fmt(gm, 1), fmt(res["hold"][f"ce{gm:g}_0"], 3),
                         fmt(res[f"thresh_0.5"][f"ce{gm:g}_0"], 3),
                         fmt(res[f"thresh_1"][f"ce{gm:g}_0"], 3),
                         fmt(res[f"thresh_2"][f"ce{gm:g}_0"], 3),
                         f"{best} ({fmt(res[best][f'ce{gm:g}_0'], 3)})",
                         fmt(res["hold"][f"ce{gm:g}_0"] - res[f"thresh_0.5"][f"ce{gm:g}_0"], 3)])
        add(f"**{GEN_LABEL[g]}**\n")
        add(md_table(["γ", "CE hold", "CE thresh_0.5", "CE thresh_1", "CE thresh_2", "best policy (CE)", "hold - thresh_0.5"], rows))
        add("")

    add("## Horizon x risk aversion flip (best policy, CE at 0% cash)\n")
    add("A policy counts as a flip only if its CE beats hold by more than 1% "
        "(otherwise `hold (tie)`): on 2000 paths the MC noise of the CE is of that order.\n")
    for g in GEN_NAMES:
        add(f"**{GEN_LABEL[g]}**\n")
        rows = [[fmt(gm, 1)] + [flip[g][years][gm] for years in HORIZONS] for gm in (1.0, 5.0, 10.0)]
        add(md_table(["γ"] + [f"{years}y" for years in HORIZONS], rows))
        add("")

    add("## Parameter uncertainty - policy ranking stability\n")
    add(f"{N_REFITS} bootstrap refits per generator, {REFIT_PATHS} paths each, 10y, CE with cash at 4%. "
        "Cell = % of refits where the policy is the best of all policies.\n")
    for g in GEN_NAMES:
        add(f"**{GEN_LABEL[g]}**\n")
        rows = []
        for p in POLICIES:
            share = [np.mean([bp == p for bp in best_policy[g][gm]]) for gm in un_gammas]
            if max(share) >= 0.005 or p in ("hold", "thresh_0.5"):
                rows.append([p] + [f"{s:.1%}" for s in share])
        add(md_table(["policy", "γ=1", "γ=2", "γ=5"], rows))
        add("")
    add("Policies not listed were best in <0.5% of refits at every γ.\n")

    add("## Verdict\n")
    c10 = crossovers["block"]
    add(f"- At γ=1 (log utility) holding wins under every generator: CE(hold) = "
        f"{results['block'][MAIN_YEARS]['hold']['ce1_0']:.2f} vs the best threshold "
        f"{max((results['block'][MAIN_YEARS][p]['ce1_0'], p) for p in THRESH)[1]} = "
        f"{max(results['block'][MAIN_YEARS][p]['ce1_0'] for p in THRESH):.2f} (G1).")
    for g in GEN_NAMES:
        c = crossovers[g]
        if c["gamma_star_thresh"] is not None:
            add(f"- {GEN_LABEL[g]}: the threshold family first beats hold at γ* = {c['gamma_star_thresh']:g} "
                f"(best X* = {c['x_star']:g}, CE only {c['ratio_at_star'] - 1:+.1%} vs hold); "
                f"the best policy overall at γ* is {c['best_any'] or 'a threshold'}.")
        else:
            add(f"- {GEN_LABEL[g]}: no threshold policy beats hold anywhere on the γ grid (up to 10).")
    add("- The crossings are marginal: at γ=5 hold is still the best policy in "
        + ", ".join(f"{np.mean([bp == 'hold' for bp in best_policy[g][5.0]]):.0%} of refits ({GEN_LABEL[g]})"
                    for g in GEN_NAMES)
        + ". What is robust is the γ=1 side: never lock a gain if you are close to log utility.")
    add("- Locking gains **reduces expected terminal wealth** under a positive-drift process "
        f"(mean hold = {results['block'][MAIN_YEARS]['hold']['mean']:.2f} vs "
        f"{results['block'][MAIN_YEARS]['thresh_0.5']['mean']:.2f} for thresh_0.5, G1). "
        "It only wins when risk aversion is high enough that the variance of the terminal "
        "outcome outweighs the lost drift - the numeric crossover is in the table above.")
    add("- The one metric where locking clearly wins is regret = P(terminal < 50% of the peak): "
        f"hold {results['block'][MAIN_YEARS]['hold']['regret']:.1%} / "
        f"{results['markov'][MAIN_YEARS]['hold']['regret']:.1%} (G1/G2) vs "
        f"{results['block'][MAIN_YEARS]['thresh_0.5']['regret']:.1%} / "
        f"{results['markov'][MAIN_YEARS]['thresh_0.5']['regret']:.1%} for thresh_0.5.")
    add("- With withdrawal, P(secured) is 100% by construction for small X (the policy fires), "
        "while holding also secures a gain most of the time on this process "
        f"(P = {results['block'][MAIN_YEARS]['hold']['secured']:.1%}, G1) - so 'securing' buys little here.")
    add("")

    add("## Limitations\n")
    add("- Survivorship-biased, bull-heavy 7-stock sample: the drift is unusually high, so the "
        "case for locking gains is understated compared with a wider universe or a bust regime.")
    add("- The HMM is Gaussian: it understates fat tails; the block bootstrap is the nonparametric "
        "counterpart, and the two agree or not in the tables above (that is the model-form uncertainty).")
    add("- Withdrawals are frictionless and permanent; no taxes, no transaction costs, no "
        "reinvestment of the locked cash (as specified).")
    add("- The sentiment generator is exploratory (contemporaneous signal, short sample, "
        "block-start conditioning only).")
    add("- periodic_f compounds the cash leg annually (approximation); threshold policies compound daily.")
    add(f"- Runtime: {runtime:.1f}s total ({unc_runtime:.1f}s in the {N_REFITS} refits).")

    REPORT.write_text("\n".join(md) + "\n")
    print(f"report -> {REPORT}")
    print(f"runtime {runtime:.1f}s (uncertainty {unc_runtime:.1f}s)")
    for g in GEN_NAMES:
        m = results[g][MAIN_YEARS]
        print(f"{g:9s} hold: secured={m['hold']['secured']:.3f} median={m['hold']['median']:.2f} "
              f"CElog={m['hold']['ce1_0']:.3f} CEg5={m['hold']['ce5_4']:.3f} | "
              f"thresh_0.5: secured={m['thresh_0.5']['secured']:.3f} CElog={m['thresh_0.5']['ce1_0']:.3f} "
              f"CEg5={m['thresh_0.5']['ce5_4']:.3f} | gamma*_thresh={crossovers[g]['gamma_star_thresh']}")
    print("k_best", k_best, "BIC", {k: round(float(fits[k]["bic"]), 1) for k in fits})


if __name__ == "__main__":
    main()
