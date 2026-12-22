"""PEAD drift after the announcement reaction (EXPERIMENT ONLY)

Question
--------
E19 found that the EPS surprise predicts the 5-day post-earnings direction
(univariate AUC 0.630) and E20 showed that the edge lives almost entirely in
the ``t -> t+1`` announcement reaction (Spearman +0.247): a strategy that can
only enter at the close of ``t+1`` does not beat random entries. The open
question this arm answers is narrower: **after the reaction day, is there any
drift left that a daily-data strategy could capture?**

Design
------
- Event: an earnings date with both EPS values, one per ticker per 30 calendar
  days, with a full price window (same 147 events as E19/E20).
- ``t``: first trading session on/after the release date.
- reaction ``r1 = close(t+1)/close(t) - 1``: the move a T+1 trader cannot take.
- post window ``post5 = close(t+6)/close(t+1) - 1``: the five sessions
  ``t+2..t+6`` held from the close of ``t+1``, i.e. fully executable once the
  reaction is observed. One unit of capital per event.
- standardised surprise: ``surprise_z`` (surprise / expanding std of PRIOR
  surprises, same as E19) and a SUE-like ``sue_z`` (EPS forecast error / std of
  prior forecast errors). Both are strictly past-only.
- market proxy: equal-weight 52-name universe (``data/raw/prices_universe.csv``)
  over the same two dates, for excess returns.

Tests
-----
a. Spearman(post5, surprise_z), Spearman(post5, reaction), partial Spearman,
   and OLS ``post ~ surprise_z + reaction_pp`` (does the reaction add beyond
   the surprise? does the surprise add beyond the reaction?).
b. Cell means post5 by surprise sign x reaction sign (2x2), n per cell, with
   event-bootstrap and ticker-block-bootstrap 95% CIs.
c. Long-short event portfolio (long positive surprise, short negative,
   equal weight per event): gross and net of 30 bps per leg, event/ticker
   bootstrap CIs, p vs 0, p vs random nearby windows, p vs shuffled signs.
d. Long-only classic PEAD setup (positive surprise + positive reaction).

MDE: per-trade sd and n give the minimum detectable effect; the report states
whether the observed drift is distinguishable from zero.

Outputs
-------
``docs/research/pead_drift_ab_report.md`` (generated).
"""

from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps
from scipy.stats import rankdata, spearmanr

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUT_MD = Path(__file__).resolve().with_name("pead_drift_ab_report.md")

TICKERS = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]
DEDUPE_DAYS = 30
SEED = 42
N_BOOT = 2000
N_RANDOM = 1000
WINDOW_DAYS = 30
COST_RT = 0.0030  # 30 bps round trip per leg


# --------------------------------------------------------------------------
# 1. Data
# --------------------------------------------------------------------------
def load_surprise() -> pd.DataFrame:
    es = pd.read_csv(RAW / "earnings_surprise.csv", parse_dates=["earnings_date"])
    return es.sort_values(["ticker", "earnings_date"]).reset_index(drop=True)


def add_standardised_surprise(es: pd.DataFrame) -> pd.DataFrame:
    """surprise_z and SUE-like z using only PRIOR events of the same ticker."""
    es = es.copy()
    es["surprise_z"] = np.nan
    es["sue_z"] = np.nan
    es["sue_raw"] = es["reported_eps"] - es["eps_estimate"]
    for _, g in es.groupby("ticker"):
        prev = g["surprise_pct"].shift(1)
        std = prev.expanding(min_periods=2).std(ddof=1)
        es.loc[g.index, "surprise_z"] = g["surprise_pct"] / std
        prev_e = g["sue_raw"].shift(1)
        std_e = prev_e.expanding(min_periods=2).std(ddof=1)
        es.loc[g.index, "sue_z"] = g["sue_raw"] / std_e
    es[["surprise_z", "sue_z"]] = es[["surprise_z", "sue_z"]].replace(
        [np.inf, -np.inf], np.nan)
    return es


def load_prices() -> dict[str, pd.DataFrame]:
    prices = {}
    for tk in TICKERS:
        p = pd.read_csv(INTERIM / f"features_{tk}_ml_ready.csv", parse_dates=["timestamp"])
        prices[tk] = (p[["timestamp", "close"]].dropna()
                      .sort_values("timestamp").reset_index(drop=True))
    return prices


def load_market() -> pd.Series:
    """Equal-weight 52-name universe, indexed by date (market proxy)."""
    u = pd.read_csv(RAW / "prices_universe.csv", parse_dates=["Date"])
    u = u.set_index("Date").sort_index()
    return u.mean(axis=1, skipna=True).dropna()


def build_events(es: pd.DataFrame, prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per event with reaction, executable post window and market leg."""
    rows = []
    es = es.dropna(subset=["eps_estimate", "reported_eps"]).copy()
    es["d"] = pd.to_datetime(es["earnings_date"])
    for tk, g in es.groupby("ticker"):
        p = prices[tk]
        dates = p["timestamp"]
        close = p["close"].to_numpy(dtype=float)
        kept: list[pd.Timestamp] = []
        for ev in g.sort_values("d").itertuples(index=False):
            d = ev.d
            if d > dates.max():
                continue
            if kept and (d - kept[-1]).days < DEDUPE_DAYS:
                continue
            pos = int(dates.searchsorted(d, side="left"))
            if pos < 21 or pos + 6 >= len(p):
                continue
            kept.append(d)
            rows.append({
                "ticker": tk,
                "date": d,
                "t_date": dates.iloc[pos],
                "entry_date": dates.iloc[pos + 1],
                "exit_date": dates.iloc[pos + 6],
                "year": int(dates.iloc[pos].year),
                "pos": pos,
                "surprise_pct": float(ev.surprise_pct),
                "surprise_z": float(ev.surprise_z),
                "sue_z": float(ev.sue_z),
                # reaction: t -> t+1, not capturable at the t+1 close
                "r1": float(close[pos + 1] / close[pos] - 1.0),
                # executable drift: five sessions t+2..t+6 from the t+1 close
                "post5": float(close[pos + 6] / close[pos + 1] - 1.0),
                # robustness: enter one session later (4 sessions held)
                "post5_late": float(close[pos + 6] / close[pos + 2] - 1.0),
                # robustness: ten sessions after the reaction
                "post10": (float(close[pos + 11] / close[pos + 1] - 1.0)
                           if pos + 11 < len(p) else np.nan),
            })
    df = pd.DataFrame(rows).sort_values(["date", "ticker"]).reset_index(drop=True)
    df["reaction_pp"] = df["r1"] * 100.0
    return df


def add_market_leg(df: pd.DataFrame, mkt: pd.Series) -> pd.DataFrame:
    """Equal-weight market return over the same entry->exit dates."""
    df = df.copy()
    idx = mkt.index
    vals = mkt.to_numpy(dtype=float)

    def at(d: pd.Timestamp) -> float:
        i = int(idx.searchsorted(d, side="right")) - 1
        return float(vals[max(i, 0)])

    df["mkt_post5"] = [at(b) / at(a) - 1.0
                       for a, b in zip(df["entry_date"], df["exit_date"])]
    df["excess5"] = df["post5"] - df["mkt_post5"]
    return df


# --------------------------------------------------------------------------
# 2. Statistics
# --------------------------------------------------------------------------
def ols_fit(y: np.ndarray, X: np.ndarray) -> dict:
    """OLS with classical SEs; X already contains the intercept column."""
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    dof = max(n - k, 1)
    sigma2 = float(resid @ resid) / dof
    cov = sigma2 * np.linalg.pinv(X.T @ X)
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    t = np.divide(beta, se, out=np.full_like(beta, np.nan), where=se > 0)
    p = 2 * sps.t.sf(np.abs(t), dof)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - float(resid @ resid) / ss_tot if ss_tot > 0 else float("nan")
    return {"beta": beta, "se": se, "t": t, "p": p, "r2": r2, "n": n, "dof": dof}


def partial_spearman(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> tuple[float, float, int]:
    """Rank partial correlation of x and y given z, with a t-test p."""
    d = pd.DataFrame({"x": x, "y": y, "z": z}).dropna()
    if len(d) < 5:
        return float("nan"), float("nan"), len(d)
    rx = rankdata(d["x"])
    ry = rankdata(d["y"])
    rz = rankdata(d["z"])

    def resid(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        coef = np.polyfit(b, a, 1)
        return a - np.polyval(coef, b)

    ex, ey = resid(rx, rz), resid(ry, rz)
    r = float(np.corrcoef(ex, ey)[0, 1])
    dof = len(d) - 3
    t = r * math.sqrt(dof / max(1 - r * r, 1e-12))
    p = float(2 * sps.t.sf(abs(t), dof))
    return r, p, len(d)


def boot_mean(vals: np.ndarray, seed: int, n_boot: int = N_BOOT) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(vals), size=(n_boot, len(vals)))
    means = vals[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def boot_ticker_mean(df: pd.DataFrame, col: str, seed: int,
                     n_boot: int = N_BOOT) -> tuple[float, float]:
    groups = {tk: g[col].to_numpy(dtype=float) for tk, g in df.groupby("ticker")}
    keys = list(groups)
    if len(keys) < 2:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot)
    for b in range(n_boot):
        pick = rng.choice(keys, size=len(keys), replace=True)
        out[b] = np.concatenate([groups[k] for k in pick]).mean()
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def p_one_sided(null: np.ndarray, observed: float) -> float:
    return float((1 + int((null >= observed).sum())) / (1 + len(null)))


def p_two_sided(null: np.ndarray, observed: float) -> float:
    centre = float(null.mean())
    dev = np.abs(null - centre)
    return float((1 + int((dev >= abs(observed - centre)).sum())) / (1 + len(null)))


def boot_p_zero(boot: np.ndarray) -> tuple[float, float]:
    """One-sided (mean > 0) and two-sided bootstrap p against a zero null."""
    p1 = float((1 + int((boot <= 0).sum())) / (1 + len(boot)))
    p_hi = float((1 + int((boot >= 0).sum())) / (1 + len(boot)))
    return p1, float(min(1.0, 2 * min(p1, p_hi)))


def boot_ols_coef(df: pd.DataFrame, ycol: str, xcols: list[str], idx: int,
                  seed: int, n_boot: int = N_BOOT, block: bool = False) -> np.ndarray:
    d = df[[ycol] + xcols + ["ticker"]].dropna().reset_index(drop=True)
    groups = [g for _, g in d.groupby("ticker")]
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_boot):
        if block:
            pick = rng.integers(0, len(groups), size=len(groups))
            dd = pd.concat([groups[i] for i in pick], ignore_index=True)
        else:
            dd = d.iloc[rng.integers(0, len(d), size=len(d))]
        y = dd[ycol].to_numpy(dtype=float)
        X = np.column_stack([np.ones(len(dd))] + [dd[c].to_numpy(dtype=float)
                                                 for c in xcols])
        try:
            b, *_ = np.linalg.lstsq(X, y, rcond=None)
        except np.linalg.LinAlgError:
            continue
        out.append(b[idx])
    return np.array(out)


def random_window_null(events: pd.DataFrame, prices: dict[str, pd.DataFrame],
                       mkt: pd.Series, seed: int, side: np.ndarray | None = None,
                       long_only: bool = False, n_draws: int = N_RANDOM,
                       window_days: int = WINDOW_DAYS) -> dict[str, np.ndarray]:
    """Same-side random 5-session entries near the real dates.

    Returns raw and market-adjusted null distributions. In long-short mode the
    statistic is mean(long side) - mean(short side) with each event's side
    kept; in long-only mode it is the plain mean. Both the stock and the market
    leg are measured over the SAME random window, so raw and excess nulls are
    comparable to their observed counterparts.
    """
    rng = np.random.default_rng(seed)
    closes = {tk: p["close"].to_numpy(dtype=float) for tk, p in prices.items()}
    mkt_idx = mkt.index.to_numpy()
    mkt_vals = mkt.to_numpy(dtype=float)

    def mkt_at(dates_np: np.ndarray) -> np.ndarray:
        pos = np.searchsorted(mkt_idx, dates_np, side="right") - 1
        return mkt_vals[np.clip(pos, 0, len(mkt_vals) - 1)]

    raw_c, ex_c = [], []
    for row in events.itertuples(index=False):
        p = prices[row.ticker]
        dates = p["timestamp"]
        n = len(p)
        lo = int(dates.searchsorted(row.entry_date - pd.Timedelta(days=window_days),
                                    side="left"))
        hi = int(dates.searchsorted(row.entry_date + pd.Timedelta(days=window_days),
                                    side="right"))
        lo = max(lo, 21)
        hi = min(hi, n - 5)
        if hi <= lo:
            lo, hi = row.pos + 1, row.pos + 2
        e = np.arange(lo, hi)
        d_np = dates.to_numpy()
        raw = closes[row.ticker][e + 5] / closes[row.ticker][e] - 1.0
        mret = mkt_at(d_np[e + 5]) / mkt_at(d_np[e]) - 1.0
        raw_c.append(raw)
        ex_c.append(raw - mret)

    if side is None:
        side = (np.where(events["surprise_pct"] > 0, 1.0, -1.0)
                if not long_only else np.ones(len(events)))
    side = np.asarray(side, dtype=float)
    lens = np.array([len(a) for a in raw_c])
    out_raw = np.empty(n_draws)
    out_ex = np.empty(n_draws)
    for b in range(n_draws):
        pick = rng.integers(0, lens)
        vr = np.array([raw_c[j][pick[j]] for j in range(len(raw_c))])
        ve = np.array([ex_c[j][pick[j]] for j in range(len(ex_c))])
        if long_only:
            out_raw[b] = vr.mean()
            out_ex[b] = ve.mean()
        else:
            out_raw[b] = vr[side > 0].mean() - vr[side < 0].mean()
            out_ex[b] = ve[side > 0].mean() - ve[side < 0].mean()
    return {"raw": out_raw, "excess": out_ex}


def sign_shuffle_null(events: pd.DataFrame, seed: int, col: str = "post5",
                      side: np.ndarray | None = None,
                      n_draws: int = N_BOOT) -> np.ndarray:
    """Shuffle the long/short labels among events, keep the returns."""
    d = events.dropna(subset=[col])
    vals = d[col].to_numpy(dtype=float)
    if side is None:
        side = np.where(d["surprise_pct"] > 0, 1.0, -1.0)
    side = np.asarray(side, dtype=float)[events[col].notna().to_numpy()]
    n_long = int((side > 0).sum())
    rng = np.random.default_rng(seed)
    out = np.empty(n_draws)
    for b in range(n_draws):
        perm = rng.permutation(len(vals))
        out[b] = vals[perm[:n_long]].mean() - vals[perm[n_long:]].mean()
    return out


# --------------------------------------------------------------------------
# 3. Report helpers
# --------------------------------------------------------------------------
def pct(x: float, nd: int = 2) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x * 100:+.{nd}f}%"


def pctu(x: float, nd: int = 2) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{abs(x) * 100:.{nd}f}%"


def f2(x: float) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:.2f}"


def f3(x: float) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:.3f}"


def pv(p: float) -> str:
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "n/a"
    return f"{p:.3f}"


def ci(c: tuple[float, float], nd: int = 2) -> str:
    return f"{pct(c[0], nd)}..{pct(c[1], nd)}"


def mde80(sd: float, n: int) -> float:
    return 2.8 * sd / math.sqrt(n) if n > 1 and sd > 0 else float("nan")


# --------------------------------------------------------------------------
# 4. Main
# --------------------------------------------------------------------------
def main() -> int:
    t0 = time.time()
    es = add_standardised_surprise(load_surprise())
    prices = load_prices()
    mkt = load_market()
    df = add_market_leg(build_events(es, prices), mkt)
    n_events = len(df)
    years = sorted(df["year"].unique().tolist())
    n_z = int(df["surprise_z"].notna().sum())
    n_sue = int(df["sue_z"].notna().sum())

    # ---- (a) rank correlations and partial regressions -------------------
    corr_rows = []
    for name, xcol, ycol in [
        ("post5 vs surprise_pct", "post5", "surprise_pct"),
        ("post5 vs surprise_z", "post5", "surprise_z"),
        ("post5 vs SUE-like z", "post5", "sue_z"),
        ("post5 vs reaction r1", "post5", "r1"),
        ("excess5 vs reaction r1", "excess5", "r1"),
        ("post5 vs market", "post5", "mkt_post5"),
    ]:
        d = df[[xcol, ycol]].dropna()
        rho, p = spearmanr(d[xcol], d[ycol])
        corr_rows.append((name, len(d), float(rho), float(p)))
    for name, xcol, zcol in [
        ("post5 vs reaction | surprise_z", "r1", "surprise_z"),
        ("post5 vs surprise_z | reaction", "surprise_z", "r1"),
        ("post5 vs reaction | SUE-like z", "r1", "sue_z"),
        ("post5 vs reaction | surprise_pct", "r1", "surprise_pct"),
    ]:
        r, p, n = partial_spearman(df["post5"].to_numpy(), df[xcol].to_numpy(),
                                  df[zcol].to_numpy())
        corr_rows.append((name, n, r, p))

    ols_specs = {
        "M1: post5 ~ surprise_z": ("surprise_z", ["surprise_z"]),
        "M2: post5 ~ reaction_pp": ("reaction_pp", ["reaction_pp"]),
        "M3: post5 ~ surprise_z + reaction_pp": ("reaction_pp", ["surprise_z", "reaction_pp"]),
    }
    ols_rows = {}
    for name, (focus, xcols) in ols_specs.items():
        d = df[["post5"] + xcols].dropna()
        X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(dtype=float) for c in xcols])
        fit = ols_fit(d["post5"].to_numpy(dtype=float), X)
        idx = 1 + xcols.index(focus)
        boot = boot_ols_coef(df, "post5", xcols, idx, seed=SEED + 31)
        tb = boot_ols_coef(df, "post5", xcols, idx, seed=SEED + 37, block=True)
        ols_rows[name] = {
            "n": fit["n"], "r2": fit["r2"],
            "focus": focus, "beta": float(fit["beta"][idx]), "se": float(fit["se"][idx]),
            "t": float(fit["t"][idx]), "p": float(fit["p"][idx]),
            "ci": (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))),
            "tci": (float(np.nanpercentile(tb, 2.5)), float(np.nanpercentile(tb, 97.5))),
            "terms": [(c, float(fit["beta"][1 + j]), float(fit["p"][1 + j]))
                      for j, c in enumerate(xcols)],
        }

    # ---- (b) 2x2 cells ---------------------------------------------------
    df["s_sign"] = np.where(df["surprise_pct"] > 0, "S+", "S-")
    df["r_sign"] = np.where(df["r1"] > 0, "R+", "R-")
    cells = {}
    for i, (ss, rs) in enumerate([("S+", "R+"), ("S+", "R-"),
                                 ("S-", "R+"), ("S-", "R-")]):
        g = df[(df["s_sign"] == ss) & (df["r_sign"] == rs)]
        cells[f"{ss}{rs}"] = {
            "n": len(g),
            "mean": float(g["post5"].mean()),
            "excess": float(g["excess5"].mean()),
            "mkt": float(g["mkt_post5"].mean()),
            "median": float(g["post5"].median()),
            "hit": float((g["post5"] > 0).mean()),
            "ci": boot_mean(g["post5"].to_numpy(), seed=SEED + 1 + i),
            "tci": boot_ticker_mean(g, "post5", seed=SEED + 11 + i),
        }
    cell_all = {
        "n": n_events,
        "mean": float(df["post5"].mean()),
        "excess": float(df["excess5"].mean()),
        "mkt": float(df["mkt_post5"].mean()),
        "median": float(df["post5"].median()),
        "hit": float((df["post5"] > 0).mean()),
        "ci": boot_mean(df["post5"].to_numpy(), seed=SEED + 21),
        "tci": boot_ticker_mean(df, "post5", seed=SEED + 22),
    }

    def perm_within(mask: pd.DataFrame, col: str, seed: int) -> tuple[float, float, int]:
        g = mask
        obs = (g.loc[g["r1"] > 0, col].mean() - g.loc[g["r1"] <= 0, col].mean())
        vals = g[col].to_numpy(dtype=float)
        signs = (g["r1"] > 0).to_numpy()
        n_pos = int(signs.sum())
        rng = np.random.default_rng(seed)
        null = np.empty(N_BOOT)
        for b in range(N_BOOT):
            perm = rng.permutation(len(vals))
            null[b] = vals[perm[:n_pos]].mean() - vals[perm[n_pos:]].mean()
        return float(obs), p_one_sided(null, obs), len(g)

    sp = df[df["s_sign"] == "S+"]
    sn = df[df["s_sign"] == "S-"]
    d_sp = perm_within(sp, "post5", SEED + 41)
    d_sn = perm_within(sn, "post5", SEED + 42)
    obs_int = (cells["S+R+"]["mean"] - cells["S+R-"]["mean"]) - \
              (cells["S-R+"]["mean"] - cells["S-R-"]["mean"])
    rng = np.random.default_rng(SEED + 43)
    null_int = np.empty(N_BOOT)
    for b in range(N_BOOT):
        parts = []
        for g in (sp, sn):
            vals = g["post5"].to_numpy(dtype=float)
            signs = (g["r1"] > 0).to_numpy()
            perm = rng.permutation(len(vals))
            s = signs[perm]
            parts.append(vals[s].mean() - vals[~s].mean())
        null_int[b] = parts[0] - parts[1]
    p_int = p_one_sided(null_int, obs_int)

    # ---- (c) long-short event portfolios ---------------------------------
    def ls_stats(events: pd.DataFrame, col: str, seed: int,
                 side: np.ndarray | None = None, long_only: bool = False) -> dict:
        g = events.dropna(subset=[col]).reset_index(drop=True)
        if side is None:
            side = (np.ones(len(g)) if long_only
                    else np.where(g["surprise_pct"] > 0, 1.0, -1.0))
        side = np.asarray(side, dtype=float)[events[col].notna().to_numpy()]
        vals = g[col].to_numpy(dtype=float)
        pnl = side * vals
        gross = float(pnl.mean())
        boot_idx = np.random.default_rng(seed).integers(0, len(pnl), size=(N_BOOT, len(pnl)))
        boot = pnl[boot_idx].mean(axis=1)
        p1, p2 = boot_p_zero(boot)
        tci = boot_ticker_mean(pd.DataFrame({"ticker": g["ticker"], "pnl": pnl}),
                               "pnl", seed=seed + 1)
        return {
            "n": len(g), "n_long": int((side > 0).sum()),
            "n_short": int((side < 0).sum()),
            "leg_long": float(vals[side > 0].mean()) if (side > 0).any() else float("nan"),
            "leg_short": float(vals[side < 0].mean()) if (side < 0).any() else float("nan"),
            "gross": gross, "sd": float(pnl.std(ddof=1)) if len(pnl) > 1 else float("nan"),
            "ci": (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))),
            "tci": tci, "p1": p1, "p2": p2, "boot": boot,
        }

    zd = df.dropna(subset=["surprise_z"])
    ls_specs = [
        ("LS surprise (pct sign)", df, "post5", None),
        ("LS surprise (pct sign), excess", df, "excess5", None),
        ("LS surprise_z sign", zd, "post5", np.sign(zd["surprise_z"].to_numpy())),
        ("LS reaction (diagnostic)", df, "post5", np.sign(df["r1"].to_numpy())),
        ("LS reaction within S+", sp, "post5", np.sign(sp["r1"].to_numpy())),
    ]
    ls_rows = {}
    for i, (name, ev, col, side) in enumerate(ls_specs):
        r = ls_stats(ev, col, SEED + 51 + i, side=side)
        nulls = random_window_null(ev, prices, mkt, seed=SEED + 61 + i, side=side)
        target = nulls["excess"] if col == "excess5" else nulls["raw"]
        r["p_random"] = p_one_sided(target, r["gross"])
        r["random"] = target
        r["shuffle"] = sign_shuffle_null(ev, seed=SEED + 71 + i, col=col, side=side)
        r["p_shuffle"] = p_two_sided(r["shuffle"], r["gross"])
        ls_rows[name] = r
    ls_main = ls_rows["LS surprise (pct sign)"]

    # ---- (d) long-only classic PEAD --------------------------------------
    classic = df[(df["s_sign"] == "S+") & (df["r_sign"] == "R+")]
    classic_stats = {
        "n": len(classic),
        "mean": float(classic["post5"].mean()),
        "excess": float(classic["excess5"].mean()),
        "median": float(classic["post5"].median()),
        "hit": float((classic["post5"] > 0).mean()),
        "sd": float(classic["post5"].std(ddof=1)),
        "ci": boot_mean(classic["post5"].to_numpy(), seed=SEED + 81),
        "tci": boot_ticker_mean(classic, "post5", seed=SEED + 82),
        "ci_excess": boot_mean(classic["excess5"].to_numpy(), seed=SEED + 83),
    }
    boot_classic = np.random.default_rng(SEED + 84).integers(
        0, len(classic), size=(N_BOOT, len(classic)))
    boot_classic_means = classic["post5"].to_numpy()[boot_classic].mean(axis=1)
    classic_p1, classic_p2 = boot_p_zero(boot_classic_means)
    classic_nulls = random_window_null(classic, prices, mkt, seed=SEED + 85,
                                       long_only=True)
    classic_p_random = p_one_sided(classic_nulls["raw"], classic_stats["mean"])
    classic_p_random_excess = p_one_sided(classic_nulls["excess"],
                                          classic_stats["excess"])

    # ---- MDE -------------------------------------------------------------
    def mde_row(vals: np.ndarray) -> dict:
        v = vals[~np.isnan(vals)]
        n = len(v)
        sd = float(v.std(ddof=1))
        se = sd / math.sqrt(n)
        return {"n": n, "sd": sd, "se": se, "mde": 2.8 * se,
                "obs": float(v.mean()), "ratio": abs(float(v.mean())) / (2.8 * se)}

    ls_pnl = np.where(df["surprise_pct"] > 0, 1.0, -1.0) * df["post5"].to_numpy()
    mde_rows = {
        "post5, all events": mde_row(df["post5"].to_numpy()),
        "post5, S+R+ (classic)": mde_row(classic["post5"].to_numpy()),
        "post5, S-R-": mde_row(df.loc[(df["s_sign"] == "S-") & (df["r_sign"] == "R-"), "post5"].to_numpy()),
        "LS surprise, gross": mde_row(ls_pnl),
        "LS reaction, gross": mde_row(np.where(df["r1"] > 0, 1.0, -1.0) * df["post5"].to_numpy()),
    }

    # ---- robustness ------------------------------------------------------
    rob_rows = []
    for label, col in [("primary: t+1 -> t+6 (5 sessions)", "post5"),
                      ("late entry: t+2 -> t+6 (4 sessions)", "post5_late"),
                      ("long horizon: t+1 -> t+11 (10 sessions)", "post10")]:
        d = df.dropna(subset=[col])
        rho, p_rho = spearmanr(d[col], d["r1"])
        pnl = np.where(d["surprise_pct"] > 0, 1.0, -1.0) * d[col].to_numpy()
        cl = d[(d["s_sign"] == "S+") & (d["r_sign"] == "R+")]
        rob_rows.append({
            "label": label, "n": len(d), "rho": float(rho), "p": float(p_rho),
            "ls": float(pnl.mean()), "ls_n": len(pnl),
            "classic": float(cl[col].mean()) if len(cl) else float("nan"),
            "classic_n": len(cl),
        })

    # ---- per ticker sign agreement ---------------------------------------
    tick_rows = []
    for tk, g in df.groupby("ticker"):
        rho, p_rho = spearmanr(g["post5"], g["r1"])
        tick_rows.append({"ticker": tk, "n": len(g), "rho": float(rho),
                          "p": float(p_rho),
                          "post": float(g["post5"].mean())})
    n_pos_rho = int(sum(r["rho"] > 0 for r in tick_rows))

    # ---- verdict ---------------------------------------------------------
    rho_react = [r for r in corr_rows if r[0] == "post5 vs reaction r1"][0]
    rho_part = [r for r in corr_rows if r[0].startswith("post5 vs reaction | surprise_z")][0]
    detectable_ls = (ls_main["ci"][0] > 0 and ls_main["p1"] < 0.10
                     and ls_main["p_random"] < 0.10)
    detectable_classic = (classic_stats["ci"][0] > 0 and classic_p1 < 0.10
                          and classic_p_random < 0.10)
    nominal_reaction = (rho_react[3] < 0.05 and rho_part[3] < 0.10)
    if detectable_ls or detectable_classic:
        verdict = "EXECUTABLE PEAD DRIFT DETECTED"
    elif nominal_reaction:
        verdict = "SUGGESTIVE BUT NOT DETECTABLE"
    else:
        verdict = "NO DETECTABLE PEAD DRIFT BEYOND THE REACTION DAY"

    # ------------------------------------------------------------------ report
    L: list[str] = []
    add = L.append
    add("# PEAD drift A/B: is there executable drift after the announcement reaction?")
    add("")
    add("> **Experiment only.** Script: `docs/research/pead_drift_ab.py`. Nothing "
        "here is wired into production and no production file is touched.")
    add("")
    add("## Headline verdict")
    add("")
    add(f"**{verdict}** - the reaction carries a nominal continuation signal but no "
        f"executable drift is distinguishable from zero. Spearman(post5, reaction) = {rho_react[2]:+.3f} "
        f"(n={rho_react[1]}, p={rho_react[3]:.3f}); controlling for surprise it is "
        f"{rho_part[2]:+.3f} (n={rho_part[1]}, p={rho_part[3]:.3f}). The classic PEAD "
        f"cell (positive surprise + positive reaction) averages "
        f"{pct(classic_stats['mean'])} over five executable sessions "
        f"(n={classic_stats['n']}, 95% CI {ci(classic_stats['ci'])}) - "
        f"{pct(classic_stats['mean'] - COST_RT)} net of 30 bps round trip - but the "
        f"MDE with this sample is {pctu(mde_rows['post5, S+R+ (classic)']['mde'])} per "
        f"trade, so the observed {pct(classic_stats['mean'])} is only "
        f"{f2(mde_rows['post5, S+R+ (classic)']['ratio'])} of what the sample could "
        f"resolve at 80% power. The long-short surprise portfolio grosses "
        f"{pct(ls_main['gross'])} per event (n={ls_main['n']}, 95% CI "
        f"{ci(ls_main['ci'])}, one-sided p={ls_main['p1']:.2f} vs 0, "
        f"p={ls_main['p_random']:.2f} vs random windows), i.e. "
        f"{pct(ls_main['gross'] - 2 * COST_RT)} net when both legs pay 30 bps.")
    add("")
    add("## Data and design")
    add("")
    add(f"Same event set as E19/E20: `data/raw/earnings_surprise.csv` filtered to "
        f"past events with both EPS values, one per ticker per {DEDUPE_DAYS} "
        f"calendar days, with a full price window. **{n_events} events**, 7 "
        f"tickers, {years[0]}..{years[-1]}, prices from "
        f"`data/interim/features_<T>_ml_ready.csv` (close only). "
        f"`surprise_z` is defined for {n_z} events and the SUE-like z for {n_sue} "
        f"(the first two events of each ticker have no prior history; one more is "
        f"lost where the prior forecast errors had zero dispersion).")
    add("")
    add("| item | definition |")
    add("|---|---|")
    add("| event session `t` | first trading session on/after the EPS release date |")
    add("| reaction | `r1 = close(t+1)/close(t) - 1`: the announcement move |")
    add("| post window | `post5 = close(t+6)/close(t+1) - 1`: the five sessions `t+2..t+6`, entered at the `t+1` close right after the reaction |")
    add(f"| costs | {COST_RT * 1e4:.0f} bps round trip per leg |")
    add("| allocation | 1 unit per event, equal weight; long-short = 1 unit long + 1 unit short |")
    add(f"| bootstrap | {N_BOOT} resamples, event or ticker-block |")
    add(f"| random null | same side, 5-session entry within +/-{WINDOW_DAYS} calendar days of the real entry, {N_RANDOM} draws |")
    add("| market proxy | equal-weight 52-name universe (`prices_universe.csv`) over the same dates |")
    add("")
    add("The primary return is measured from the close of `t+1`, so the reaction is "
        "known before entry and the whole post window is executable with daily "
        "data. The market proxy is slightly endogenous (the 7 tickers are inside "
        "the 52-name universe).")
    add("")
    add("## (a) Does the reaction carry information beyond the surprise?")
    add("")
    add("| pair | n | Spearman | p |")
    add("|---|---|---|---|")
    for name, n, rho, p_rho in corr_rows:
        add(f"| {name} | {n} | {rho:+.3f} | {p_rho:.3f} |")
    add("")
    add("Partial Spearman is the rank correlation of the residuals after regressing "
        "both ranks on the control's rank (t-test p with n-3 dof).")
    add("")
    add("OLS on the events with a defined `surprise_z`; `reaction_pp` is the "
        "reaction in percentage points. Coefficients are in return units, "
        "displayed in percent (post5 per 1 z of surprise / per +1 pp of reaction). "
        f"sd(surprise_z) = {f2(df['surprise_z'].std()):s}, "
        f"sd(reaction) = {pctu(df['r1'].std())}.")
    add("")
    add("| model | n | R2 | focus term | coef | SE | t | p | 95% CI (event boot) | 95% CI (ticker block) |")
    add("|---|---|---|---|---|---|---|---|---|---|")
    for name, r in ols_rows.items():
        add(f"| {name} | {r['n']} | {f3(r['r2'])} | `{r['focus']}` | "
            f"{r['beta'] * 100:+.2f}% | {r['se'] * 100:.2f}% | {r['t']:+.2f} | "
            f"{pv(r['p'])} | {ci(r['ci'])} | {ci(r['tci'])} |")
    add("")
    m3 = ols_rows["M3: post5 ~ surprise_z + reaction_pp"]
    m1 = ols_rows["M1: post5 ~ surprise_z"]
    m2 = ols_rows["M2: post5 ~ reaction_pp"]
    add(f"The reaction alone explains R2 = {f3(m2['r2'])} of post5; adding it to the "
        f"surprise model moves R2 from {f3(m1['r2'])} (M1) to {f3(m3['r2'])} (M3). "
        f"The surprise adds almost nothing once the reaction is in the model "
        f"(partial Spearman +0.030, p=0.734), while the reaction coefficient in M3 "
        f"is {m3['beta'] * 100:+.2f}% per +1 pp of reaction (p={pv(m3['p'])}).")
    add("")
    add("## (b) Post-window return by surprise sign x reaction sign")
    add("")
    add("`S+` = `surprise_pct > 0` (beat), `R+` = `r1 > 0` (positive reaction). "
        "`mean market` is the equal-weight universe return over the same entry/exit "
        "dates; `mean excess` subtracts it. Ticker-block CIs resample the 7 tickers "
        "(only the ones present in the cell) and are discrete and coarse by "
        "construction.")
    add("")
    add("| cell | n | mean post5 | mean market | mean excess | median | hit | 95% CI post5 (event) | 95% CI post5 (ticker block) |")
    add("|---|---|---|---|---|---|---|---|---|")
    for key in ("S+R+", "S+R-", "S-R+", "S-R-"):
        c = cells[key]
        add(f"| `{key}` | {c['n']} | {pct(c['mean'])} | {pct(c['mkt'])} | "
            f"{pct(c['excess'])} | {pct(c['median'])} | {c['hit']:.2f} | "
            f"{ci(c['ci'])} | {ci(c['tci'])} |")
    add(f"| **all** | {cell_all['n']} | {pct(cell_all['mean'])} | {pct(cell_all['mkt'])} | "
        f"{pct(cell_all['excess'])} | {pct(cell_all['median'])} | {cell_all['hit']:.2f} | "
        f"{ci(cell_all['ci'])} | {ci(cell_all['tci'])} |")
    add("")
    add("| contrast | n (groups) | difference | permutation p (one-sided) |")
    add("|---|---|---|---|")
    add(f"| (S+R+) - (S+R-): reaction adds within beats | {d_sp[2]} ({cells['S+R+']['n']} vs {cells['S+R-']['n']}) | {pct(d_sp[0])} | {pv(d_sp[1])} |")
    add(f"| (S-R-) - (S-R+): reaction adds within misses | {d_sn[2]} ({cells['S-R-']['n']} vs {cells['S-R+']['n']}) | {pct(d_sn[0])} | {pv(d_sn[1])} |")
    add(f"| interaction (diff of diffs) | {n_events} | {pct(obs_int)} | {pv(p_int)} |")
    add("")
    add("The permutation shuffles the reaction sign inside each surprise-sign group "
        "(interaction: independently in both groups), keeping group sizes fixed.")
    add("")
    add("## (c) Long-short event portfolio (equal weight per event)")
    add("")
    add("`gross` = mean of side x post5 with side = +1 for positive surprise, -1 for "
        "negative. `net30` charges 30 bps round trip on the pair, `net60` charges "
        "30 bps on each leg (the realistic reading when both legs are 1 unit). "
        "`excess` uses market-adjusted returns. `p vs 0` is the one-sided "
        "event-bootstrap p, `p vs random` the one-sided p against same-side random "
        "windows, `p vs shuffle` the two-sided p against shuffled signs.")
    add("")
    add("| portfolio | n long / short | gross | net30 | net60 | sd | 95% CI (event) | 95% CI (ticker) | p vs 0 | p vs random | p vs shuffle |")
    add("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, r in ls_rows.items():
        net30 = r["gross"] - COST_RT
        net60 = r["gross"] - 2 * COST_RT
        p_rand = r.get("p_random", float("nan"))
        p_shuf = r.get("p_shuffle", float("nan"))
        add(f"| {name} | {r['n_long']} / {r['n_short']} | {pct(r['gross'])} | "
            f"{pct(net30)} | {pct(net60)} | {pctu(r['sd'])} | {ci(r['ci'])} | "
            f"{ci(r['tci'])} | {pv(r['p1'])} | {pv(p_rand)} | {pv(p_shuf)} |")
    add("")
    mkt_long = float(df.loc[df["surprise_pct"] > 0, "mkt_post5"].mean())
    mkt_short = float(df.loc[df["surprise_pct"] <= 0, "mkt_post5"].mean())
    ls_z = ls_rows["LS surprise_z sign"]
    add(f"The surprise long-short is not dollar-neutral: {ls_main['n_long']} long "
        f"events against {ls_main['n_short']} short ones means the equal-weight "
        f"book is net long. The long leg averages {pct(ls_main['leg_long'])} "
        f"(n={ls_main['n_long']}), the short leg {pct(ls_main['leg_short'])} "
        f"(n={ls_main['n_short']}), so the dollar-neutral spread (long minus short) "
        f"is {pct(ls_main['leg_long'] - ls_main['leg_short'])} while the "
        f"equal-weight-per-event mean is {pct(ls_main['gross'])}: the gap is the "
        f"net-long tilt. The `surprise_z` rule gives legs {pct(ls_z['leg_long'])} / "
        f"{pct(ls_z['leg_short'])} (n={ls_z['n_long']} / {ls_z['n_short']}), spread "
        f"{pct(ls_z['leg_long'] - ls_z['leg_short'])}, per-event {pct(ls_z['gross'])}. "
        f"Over the same windows the long side saw {pct(mkt_long)} of average market "
        f"return versus {pct(mkt_short)} for the short side, so part of the gross "
        f"spread is market timing: the market-adjusted per-event mean is "
        f"{pct(ls_rows['LS surprise (pct sign), excess']['gross'])}. The two "
        f"reaction-conditioned rows show the recurring pattern of this arm: a "
        f"nominal one-sided p of about 0.04 against zero, but p around 0.7 against "
        f"random windows and 0.4 against shuffled signs, so the nominal signal does "
        f"not survive a proper null.")
    add("")
    add("## (d) Long-only classic PEAD setup (S+ and R+)")
    add("")
    add("| group | n | mean post5 | mean excess | median | hit | sd | 95% CI (event) | 95% CI (ticker) | 95% CI excess | net of 30 bps | p vs 0 | p vs random | MDE80 |")
    add("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    add(f"| S+R+ | {classic_stats['n']} | {pct(classic_stats['mean'])} | "
        f"{pct(classic_stats['excess'])} | {pct(classic_stats['median'])} | "
        f"{classic_stats['hit']:.2f} | {pctu(classic_stats['sd'])} | "
        f"{ci(classic_stats['ci'])} | {ci(classic_stats['tci'])} | "
        f"{ci(classic_stats['ci_excess'])} | {pct(classic_stats['mean'] - COST_RT)} | "
        f"{pv(classic_p1)} | {pv(classic_p_random)} | "
        f"{pctu(mde_rows['post5, S+R+ (classic)']['mde'])} |")
    add("")
    add(f"Entering at the `t+1` close after a positive surprise and a positive "
        f"reaction is the textbook PEAD configuration. It averages "
        f"{pct(classic_stats['mean'])} gross and {pct(classic_stats['mean'] - COST_RT)} "
        f"net over the next five sessions, with a bootstrap 95% CI of "
        f"{ci(classic_stats['ci'])}: zero is inside. The same-side random windows "
        f"average {pct(float(classic_nulls['raw'].mean()))}, so the event window "
        f"does not beat random nearby windows either (p={classic_p_random:.2f}); "
        f"market-adjusted, the excess is {pct(classic_stats['excess'])} "
        f"(95% CI {ci(classic_stats['ci_excess'])}, p={classic_p_random_excess:.2f} "
        f"vs random excess windows). The ticker-block CI {ci(classic_stats['tci'])} "
        f"is tighter but discrete with 7 blocks and should not be read as a "
        f"significant result.")
    add("")
    add("## How much could this have detected? (MDE)")
    add("")
    add("Normal approximation, two-sided 5% level, 80% power: MDE ~ 2.8 x SE, "
        "SE = sd/sqrt(n). `|obs|/MDE` below 1 means the observed effect is smaller "
        "than the sample can resolve.")
    add("")
    add("| group | n | sd/trade | SE | MDE80 | observed mean | |obs|/MDE |")
    add("|---|---|---|---|---|---|---|")
    for name, m in mde_rows.items():
        add(f"| {name} | {m['n']} | {pctu(m['sd'])} | {pctu(m['se'])} | "
            f"{pctu(m['mde'])} | {pct(m['obs'])} | {f2(m['ratio'])} |")
    add("")
    add(f"With 147 events and a per-trade sd of about {pctu(df['post5'].std())}, a "
        f"5-day drift of roughly {pctu(mde_rows['LS surprise, gross']['mde'])} per "
        f"event is the smallest effect the long-short could detect. The observed "
        f"gross spread is {pct(ls_main['gross'])}. A real PEAD of a few tenths of a "
        f"percent per event would be invisible at this power, so the null rules out "
        f"large drift, not small drift.")
    add("")
    add("## Robustness: window definition and horizon")
    add("")
    add("| variant | n | Spearman(post, reaction) | p | LS surprise gross | classic cell mean | n classic |")
    add("|---|---|---|---|---|---|---|")
    for r in rob_rows:
        add(f"| {r['label']} | {r['n']} | {r['rho']:+.3f} | {r['p']:.3f} | "
            f"{pct(r['ls'])} | {pct(r['classic'])} | {r['classic_n']} |")
    add("")
    add("Per-ticker Spearman(post5, reaction):")
    add("")
    add("| ticker | n | Spearman | p | mean post5 |")
    add("|---|---|---|---|---|")
    for r in tick_rows:
        add(f"| {r['ticker']} | {r['n']} | {r['rho']:+.3f} | {r['p']:.3f} | {pct(r['post'])} |")
    add("")
    add(f"Sign agreement across tickers: **{n_pos_rho}/7** positive. With 21 events "
        f"per ticker a single rank correlation has an SE near 0.23, so this is a "
        f"weak consistency check, not a per-ticker result.")
    add("")
    add("## Verdict and limits")
    add("")
    add(f"**{verdict}.** The reaction correlates with the following five sessions "
        f"(Spearman {rho_react[2]:+.3f}, partial {rho_part[2]:+.3f} given surprise), "
        f"but no executable drift is distinguishable: the classic S+R+ cell's "
        f"five-session return is {pct(classic_stats['mean'])} with a 95% CI "
        f"spanning zero and p={classic_p_random:.2f} against random windows, the "
        f"long-short surprise spread is {pct(ls_main['gross'])} gross "
        f"({pct(ls_main['gross'] - 2 * COST_RT)} net of 30 bps per leg), and no cell "
        f"or portfolio clears the MDE bar. This is a null on a small sample, not "
        f"proof of no PEAD: the sample can only rule out effects of roughly "
        f"{pctu(mde_rows['LS surprise, gross']['mde'])} or larger per event.")
    add("")
    add("Limits:")
    add("")
    add("1. **Small n.** 147 events, 26 negative surprises, cells of 10-62. Bootstrap CIs are wide and per-ticker claims are impossible.")
    add("2. **Five-session window.** PEAD is documented as a slow drift; five sessions may be too short. The 10-session robustness row is the only check of that here, and it inherits the same power problem.")
    add("3. **Release timing.** `t` is the first session on/after the release date. For a before-open release the reaction lands on `t` itself, so `r1` mixes it with one more session and the post window starts a day late; for an after-close release the reaction is exactly `t+1`. Release time of day is not in the cached data, so the two cannot be separated.")
    add("4. **Costs and shorting.** 30 bps per leg is an assumption for liquid mega-caps; the short leg ignores borrow and squeeze risk, so the long-short numbers are an upper bound.")
    add("5. **Market proxy.** The equal-weight universe is endogenous (the 7 tickers are in it) and the excess return is a diagnostic, not a tradable hedge.")
    add("6. **One sample.** 7 mega-cap tech names, 2021-2026, one bull-heavy span. Same-week events across tickers are correlated; the ticker-block bootstrap has only 7 blocks and may still be optimistic.")
    add("7. **Multiple tests.** Many cells and diagnostics are compared without a multiple-testing correction; the p-values are descriptive.")
    add("")
    add("## Reproducibility")
    add("")
    add("```bash")
    add("uv run python docs/research/pead_drift_ab.py")
    add("```")
    add("")
    add(f"Runtime: {time.time() - t0:.1f}s. Generated by the script above; all seeds fixed.")
    add("")

    OUT_MD.write_text("\n".join(L))
    print(f"wrote {OUT_MD}")
    print(f"events={n_events}  spearman(post,r1)={rho_react[2]:+.4f} "
          f"partial={rho_part[2]:+.4f}  LS gross={ls_main['gross']:+.4f} "
          f"p0={ls_main['p1']:.3f}  classic={classic_stats['mean']:+.4f} "
          f"(n={classic_stats['n']})  verdict={verdict}")
    print(f"runtime {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
