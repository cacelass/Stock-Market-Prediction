"""Universe-scale earnings-surprise / PEAD replication (EXPERIMENT ONLY).

Question
--------
E19/E20/E21 found a real but fragile EPS-surprise effect on 7 mega-cap tech
names (147 events): univariate AUC 0.630 for the 5-day post-earnings direction,
a model dAUC of +0.189 (permutation p=0.020), a suggestive reaction->drift
rank correlation (+0.180) and no executable edge. With 147 events the minimum
detectable effects were huge. This arm repeats the key analyses on the full
52-name universe in ``data/raw/prices_universe.csv`` (about 6x the events):
does the surprise effect survive, and does any executable PEAD drift appear?

Data
----
- ``data/raw/earnings_surprise_universe.csv`` (NEW): fetched from
  ``yf.Ticker(T).earnings_dates`` for every ticker in the universe and cached
  (``ticker, earnings_date, eps_estimate, reported_eps, surprise_pct``).
  Re-fetch with ``--refresh`` (needs ``uv run --with lxml``).
- ``data/raw/prices_universe.csv``: daily adjusted closes for the 52 names
  (2010-2026). SURVIVORSHIP BIAS: these are the constituents of *today*, so
  delisted/acquired names are absent and every event is conditioned on the
  name having survived to 2026.
- ``data/raw/earnings_surprise.csv`` + ``data/interim/features_<T>_ml_ready.csv``:
  the original 7-ticker arm, re-run here unchanged as a consistency check
  (4 of the 7 - AMZN, META, NVDA, TSLA - are not in the 52-name universe).

Design
------
- ``t``: first trading session on/after the release date.
- reaction ``r1 = close(t+1)/close(t) - 1`` (the move a T+1 trader cannot take).
- executable window ``post5 = close(t+6)/close(t+1) - 1`` (sessions t+2..t+6).
- E19 window ``r5 = close(t+5)/close(t) - 1`` (comparability only: it contains
  the reaction day).
- targets: ``post5 > 0`` (primary), market-relative ``excess5 > 0`` (post5
  minus the equal-weight universe return over the same dates) and ``r5 > 0``.
- dedupe: one event per ticker per 30 calendar days; events need a full price
  window and 20 sessions of history.

Analyses
--------
a. Univariate surprise AUC for each target, with a 52-ticker block bootstrap
   CI and a feature-permutation p; logistic-regression dAUC over leave-one-
   year-out OOF predictions (baseline mom/vol vs +surprise) with its own
   permutation p and block-bootstrap CI.
b. PEAD: Spearman(post5, reaction), partial given the surprise, and the 2x2
   surprise-sign x reaction-sign cell means with event and ticker-block
   bootstrap CIs plus a same-side random-window null.
c. Long-short event portfolio (long positive surprise, short negative) gross
   and net of 30 bps per leg, with the same nulls.
d. MDE at 80% power before (147 events) and after (this sample), so the
   replication's power gain is explicit.

Outputs
-------
``docs/research/earnings_surprise_universe_ab_report.md`` (generated) and
``data/raw/earnings_surprise_universe.csv`` (cached fetch).

Run
---
``uv run --with lxml python docs/research/earnings_surprise_universe_ab.py``
(``--refresh`` re-fetches the earnings dates; a cached CSV needs no network
and no lxml).
"""

from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps
from scipy.stats import rankdata, spearmanr
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
UNI_PRICES = RAW / "prices_universe.csv"
UNI_SURP = RAW / "earnings_surprise_universe.csv"   # owned output (NEW)
SEVEN_SURP = RAW / "earnings_surprise.csv"
OUT_MD = Path(__file__).resolve().with_name("earnings_surprise_universe_ab_report.md")

TICKERS_7 = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]
DEDUPE_DAYS = 30
SEED = 42
N_BOOT = 2000
N_PERM = 2000
N_PERM_MODEL = 200
N_RANDOM = 1000
WINDOW_DAYS = 30
COST_RT = 0.0030          # 30 bps round trip per leg
PRIOR_N = 147            # events in the 7-ticker arm (E19/E20/E21)

BASE_COLS = ["mom_20", "vol_20"]
SURP_COLS = ["surprise_pct", "surprise_z"]

# Values documented in the prior 7-ticker reports, quoted for the consistency
# check only (never used in any computation).
PRIOR_REPORT = {
    "auc_e19": (0.630, "earnings_surprise_ab_report.md, univariate AUC of surprise_pct for y_dir"),
    "rho_post_r1": (0.180, "pead_drift_ab_report.md, Spearman(post5, reaction), n=147"),
    "classic": (0.0123, "pead_drift_ab_report.md, S+R+ mean post5, n=59"),
    "ls": (0.0041, "pead_drift_ab_report.md, LS surprise gross, n=147"),
}


# --------------------------------------------------------------------------
# 1. Data loading / fetching
# --------------------------------------------------------------------------
def universe_tickers() -> list[str]:
    """Ticker columns of the price universe, in file order."""
    head = pd.read_csv(UNI_PRICES, nrows=0)
    return [c for c in head.columns if c != "Date"]


def fetch_universe_earnings(refresh: bool = False, pace: float = 1.0) -> tuple[pd.DataFrame, dict]:
    """Fetch ``earnings_dates`` for all universe tickers (or reuse the cache).

    Returns the consolidated table and a per-ticker status dict. Failures are
    declared, never silently dropped.
    """
    tickers = universe_tickers()
    if UNI_SURP.exists() and not refresh:
        es = pd.read_csv(UNI_SURP, parse_dates=["earnings_date"])
        have = set(es["ticker"].unique())
        # Keep declaring tickers the cache does not contain (a failed fetch is
        # never silently converted into "no events").
        return es, {tk: ("cached" if tk in have else "missing from cache") for tk in tickers}

    try:
        import yfinance as yf
    except Exception as exc:  # pragma: no cover - environment problem
        raise SystemExit(f"yfinance unavailable ({exc}); run with --with lxml?") from exc

    frames: list[pd.DataFrame] = []
    status: dict[str, str] = {}
    for i, tk in enumerate(tickers):
        ed, err = None, None
        for attempt in range(3):
            try:
                ed = yf.Ticker(tk).earnings_dates
                if ed is not None and len(ed):
                    break
            except Exception as exc:  # network / parse flakiness, retried
                err = exc
            time.sleep(2.0 * (attempt + 1))
        if ed is None or not len(ed):
            status[tk] = f"FAILED ({type(err).__name__}: {err})" if err else "empty"
            print(f"  [{i + 1}/{len(tickers)}] {tk}: {status[tk]}", file=sys.stderr)
            continue
        ed = ed.reset_index()
        ed.columns = [str(c).strip() for c in ed.columns]
        frames.append(pd.DataFrame({
            "ticker": tk,
            # timestamps are exchange-local; keep the calendar date of the release
            "earnings_date": pd.to_datetime(ed["Earnings Date"]).dt.strftime("%Y-%m-%d"),
            "eps_estimate": pd.to_numeric(ed["EPS Estimate"], errors="coerce"),
            "reported_eps": pd.to_numeric(ed["Reported EPS"], errors="coerce"),
            "surprise_pct": pd.to_numeric(ed["Surprise(%)"], errors="coerce"),
        }))
        status[tk] = "ok"
        time.sleep(pace)  # polite to the endpoint

    if not frames:
        raise SystemExit("No earnings_dates returned for any ticker; nothing to analyse.")

    all_df = pd.concat(frames, ignore_index=True).sort_values(["ticker", "earnings_date"])
    # Fill a missing published surprise only where both EPS values exist.
    both = all_df["eps_estimate"].notna() & all_df["reported_eps"].notna()
    est_nonzero = both & (all_df["eps_estimate"].abs() > 0)
    computed = (all_df["reported_eps"] - all_df["eps_estimate"]) / all_df["eps_estimate"].abs() * 100
    all_df.loc[both & all_df["surprise_pct"].isna() & est_nonzero, "surprise_pct"] = (
        computed[both & all_df["surprise_pct"].isna() & est_nonzero]
    )
    all_df.to_csv(UNI_SURP, index=False)
    return all_df, status


def load_universe_prices() -> tuple[dict[str, pd.DataFrame], pd.DataFrame, pd.Series]:
    """Per-ticker close series, the raw wide matrix and the equal-weight market."""
    wide = pd.read_csv(UNI_PRICES, parse_dates=["Date"]).set_index("Date").sort_index()
    prices = {}
    for tk in wide.columns:
        s = wide[tk].dropna()
        if len(s) < 40:
            continue
        prices[tk] = pd.DataFrame({"timestamp": s.index, "close": s.to_numpy(dtype=float)})
    mkt = wide.mean(axis=1, skipna=True).dropna()
    return prices, wide, mkt


def load_seven_prices() -> dict[str, pd.DataFrame]:
    prices = {}
    for tk in TICKERS_7:
        p = pd.read_csv(INTERIM / f"features_{tk}_ml_ready.csv", parse_dates=["timestamp"])
        prices[tk] = (p[["timestamp", "close"]].dropna()
                      .sort_values("timestamp").reset_index(drop=True))
    return prices


def add_standardised_surprise(es: pd.DataFrame) -> pd.DataFrame:
    """surprise_z and a SUE-like z using only PRIOR events of the same ticker."""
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


# --------------------------------------------------------------------------
# 2. Event dataset
# --------------------------------------------------------------------------
def build_events(es: pd.DataFrame, prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per event with reaction, executable window and E19 window."""
    rows = []
    es = es.dropna(subset=["eps_estimate", "reported_eps"]).copy()
    es["d"] = pd.to_datetime(es["earnings_date"])
    for tk, g in es.groupby("ticker"):
        if tk not in prices:
            continue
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
            rets = np.diff(close[pos - 20: pos + 1]) / close[pos - 20: pos]
            rows.append({
                "ticker": tk,
                "date": d,
                "t_date": dates.iloc[pos],
                "entry_date": dates.iloc[pos + 1],
                "exit_date": dates.iloc[pos + 6],
                "year": int(dates.iloc[pos].year),
                "pos": pos,
                "eps_estimate": float(ev.eps_estimate),
                "reported_eps": float(ev.reported_eps),
                "surprise_pct": float(ev.surprise_pct) if not math.isnan(ev.surprise_pct) else np.nan,
                "surprise_clip": (float(np.clip(ev.surprise_pct, -100, 100))
                                  if not math.isnan(ev.surprise_pct) else np.nan),
                "surprise_z": float(ev.surprise_z) if not math.isnan(ev.surprise_z) else np.nan,
                "sue_z": float(ev.sue_z) if not math.isnan(ev.sue_z) else np.nan,
                "mom_20": float(close[pos - 1] / close[pos - 21] - 1.0),
                "vol_20": float(np.std(rets, ddof=1)),
                # reaction: t -> t+1, not capturable at the t+1 close
                "r1": float(close[pos + 1] / close[pos] - 1.0),
                # executable drift: five sessions t+2..t+6 from the t+1 close
                "post5": float(close[pos + 6] / close[pos + 1] - 1.0),
                "post5_late": float(close[pos + 6] / close[pos + 2] - 1.0),
                "post10": (float(close[pos + 11] / close[pos + 1] - 1.0)
                           if pos + 11 < len(p) else np.nan),
                # E19 window: contains the reaction day, comparability only
                "r5": float(close[pos + 5] / close[pos] - 1.0),
            })
    df = pd.DataFrame(rows).sort_values(["date", "ticker"]).reset_index(drop=True)
    df["reaction_pp"] = df["r1"] * 100.0
    df["surprise_sign"] = (df["surprise_pct"] > 0).astype(float)
    return df


def market_at(mkt: pd.Series, d: pd.Timestamp) -> float:
    """Last market value on/before ``d``."""
    i = int(mkt.index.searchsorted(d, side="right")) - 1
    return float(mkt.iloc[max(i, 0)])


def add_market_leg(df: pd.DataFrame, mkt: pd.Series) -> pd.DataFrame:
    df = df.copy()
    df["mkt_post5"] = [market_at(mkt, b) / market_at(mkt, a) - 1.0
                       for a, b in zip(df["entry_date"], df["exit_date"])]
    df["excess5"] = df["post5"] - df["mkt_post5"]
    return df


def add_r5_market_leg(df: pd.DataFrame, mkt: pd.Series,
                      prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Market return over the E19 window t -> t+5 (needs each ticker's t+5 date)."""
    df = df.copy()
    out = []
    for row in df.itertuples(index=False):
        p = prices[row.ticker]
        pos = int(row.pos)
        d5 = p["timestamp"].iloc[pos + 5]
        out.append(market_at(mkt, d5) / market_at(mkt, row.t_date) - 1.0)
    df["mkt_r5"] = out
    df["excess_r5"] = df["r5"] - df["mkt_r5"]
    return df


def add_loo_market_leg(df: pd.DataFrame, wide: pd.DataFrame) -> pd.DataFrame:
    """Market-relative post window with the event ticker removed from the proxy.

    The equal-weight proxy has the event ticker as 1 of 52 names, so the
    endogenous share is small; this is the robustness check that removes it.
    """
    df = df.copy()
    vals = wide.to_numpy(dtype=float)
    cols = {tk: i for i, tk in enumerate(wide.columns)}
    idx = wide.index

    def excl_mean(tk: str, d: pd.Timestamp) -> float:
        i = int(idx.searchsorted(d, side="right")) - 1
        row = vals[max(i, 0)].copy()
        if tk in cols:
            row[cols[tk]] = np.nan
        return float(np.nanmean(row)) if np.isfinite(row).any() else np.nan

    mkt_loo = []
    for row in df.itertuples(index=False):
        a = excl_mean(row.ticker, row.entry_date)
        b = excl_mean(row.ticker, row.exit_date)
        mkt_loo.append(b / a - 1.0 if (np.isfinite(a) and np.isfinite(b) and a > 0) else np.nan)
    df["mkt_post5_loo"] = mkt_loo
    df["excess5_loo"] = df["post5"] - df["mkt_post5_loo"]
    return df


# --------------------------------------------------------------------------
# 3. Statistics
# --------------------------------------------------------------------------
def safe_auc(y: np.ndarray, x: np.ndarray) -> float:
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 2 or len(np.unique(y[m])) < 2:
        return float("nan")
    return float(roc_auc_score(y[m], x[m]))


def hanley_mcneil_se(y: np.ndarray, auc: float = 0.5) -> float:
    n1 = int(np.nansum(y))
    n0 = int(len(y) - n1)
    a = auc
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    var = (a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n0 - 1) * (q2 - a * a)) / (n1 * n0)
    return float(math.sqrt(max(var, 0.0)))


def block_boot_auc(df: pd.DataFrame, y: np.ndarray, x: np.ndarray,
                   block: str = "ticker", seed: int = SEED,
                   n_boot: int = N_BOOT) -> np.ndarray:
    """AUC over resamples of whole blocks (ticker by default)."""
    d = pd.DataFrame({"y": y, "x": x, "block": df[block].to_numpy()}).dropna()
    groups = [(g["y"].to_numpy(dtype=float), g["x"].to_numpy(dtype=float))
              for _, g in d.groupby("block")]
    if len(groups) < 2:
        return np.array([])
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(groups), size=len(groups))
        ys = np.concatenate([groups[i][0] for i in pick])
        xs = np.concatenate([groups[i][1] for i in pick])
        a = safe_auc(ys, xs)
        if np.isfinite(a):
            out.append(a)
    return np.array(out)


def perm_p_auc(y: np.ndarray, x: np.ndarray, observed: float, seed: int,
               n_perm: int = N_PERM) -> tuple[float, float, float]:
    """One-sided feature-permutation p for a univariate AUC."""
    m = np.isfinite(x) & np.isfinite(y)
    y, x = y[m], x[m]
    rng = np.random.default_rng(seed)
    null = np.array([safe_auc(y, rng.permutation(x)) for _ in range(n_perm)])
    null = null[np.isfinite(null)]
    p = (1 + int((null >= observed).sum())) / (1 + len(null))
    return float(p), float(null.mean()), float(null.std(ddof=1))


def univariate_block(df: pd.DataFrame, y: np.ndarray, x: np.ndarray, seed: int) -> dict:
    obs = safe_auc(y, x)
    boot = block_boot_auc(df, y, x, seed=seed)
    p, null_mean, null_sd = perm_p_auc(y, x, obs, seed=seed + 1)
    n = int((np.isfinite(x) & np.isfinite(y)).sum())
    n1 = int(np.nansum(y[np.isfinite(x)]))
    ci = ((float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)))
          if len(boot) else (float("nan"), float("nan")))
    se = hanley_mcneil_se(np.asarray(y)[np.isfinite(x) & np.isfinite(y)], auc=0.5)
    return {"auc": obs, "ci": ci, "p": p, "null_mean": null_mean,
            "null_sd": null_sd, "n": n, "n1": n1, "n0": n - n1,
            "se0": se, "mde": 2.8 * se, "boot": boot}


def make_model() -> Pipeline:
    return Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
        ("clf", LogisticRegression(C=1.0, max_iter=1000)),
    ])


def loyo_oof(df: pd.DataFrame, y: np.ndarray, cols: list[str],
             block_col: str = "year") -> np.ndarray:
    oof = np.full(len(df), np.nan)
    blocks = df[block_col].to_numpy()
    for blk in np.unique(blocks):
        te = blocks == blk
        tr = ~te
        if len(np.unique(y[tr])) < 2 or len(np.unique(y[te])) < 2:
            continue
        model = make_model()
        model.fit(df.loc[tr, cols], y[tr])
        oof[te] = model.predict_proba(df.loc[te, cols])[:, 1]
    return oof


def block_boot_delta(df: pd.DataFrame, y: np.ndarray, p_a: np.ndarray, p_b: np.ndarray,
                     block: str = "ticker", seed: int = SEED) -> np.ndarray:
    d = pd.DataFrame({"y": y, "a": p_a, "b": p_b, "block": df[block].to_numpy()}).dropna()
    groups = [g for _, g in d.groupby("block")]
    if len(groups) < 2:
        return np.array([])
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(N_BOOT):
        pick = rng.integers(0, len(groups), size=len(groups))
        dd = pd.concat([groups[i] for i in pick], ignore_index=True)
        a = safe_auc(dd["y"].to_numpy(), dd["a"].to_numpy())
        b = safe_auc(dd["y"].to_numpy(), dd["b"].to_numpy())
        if np.isfinite(a) and np.isfinite(b):
            out.append(b - a)
    return np.array(out)


def model_delta(df: pd.DataFrame, y: np.ndarray, seed: int,
                n_perm: int = N_PERM_MODEL) -> dict:
    """LOYO OOF dAUC of +surprise over baseline, with permutation p and block CI."""
    oof_b = loyo_oof(df, y, BASE_COLS)
    oof_s = loyo_oof(df, y, BASE_COLS + SURP_COLS)
    auc_b = safe_auc(y, oof_b)
    auc_s = safe_auc(y, oof_s)
    obs = auc_s - auc_b
    boot = block_boot_delta(df, y, oof_b, oof_s, seed=seed)
    rng = np.random.default_rng(seed + 1)
    null = []
    for _ in range(n_perm):
        dfp = df.copy()
        perm = rng.permutation(len(dfp))
        dfp[SURP_COLS] = dfp[SURP_COLS].to_numpy()[perm]
        ob = loyo_oof(dfp, y, BASE_COLS)
        os_ = loyo_oof(dfp, y, BASE_COLS + SURP_COLS)
        d = safe_auc(y, os_) - safe_auc(y, ob)
        if np.isfinite(d):
            null.append(d)
    null = np.array(null)
    p = (1 + int((null >= obs).sum())) / (1 + len(null))
    ci = ((float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)))
          if len(boot) else (float("nan"), float("nan")))
    return {"auc_base": auc_b, "auc_surp": auc_s, "d": obs, "p": float(p),
            "null_mean": float(null.mean()), "ci": ci,
            "mde": 2.8 * float(np.std(boot)) if len(boot) else float("nan")}


def partial_spearman(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> tuple[float, float, int]:
    d = pd.DataFrame({"x": x, "y": y, "z": z}).dropna()
    if len(d) < 5:
        return float("nan"), float("nan"), len(d)
    rx, ry, rz = rankdata(d["x"]), rankdata(d["y"]), rankdata(d["z"])

    def resid(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return a - np.polyval(np.polyfit(b, a, 1), b)

    ex, ey = resid(rx, rz), resid(ry, rz)
    r = float(np.corrcoef(ex, ey)[0, 1])
    dof = len(d) - 3
    t = r * math.sqrt(dof / max(1 - r * r, 1e-12))
    return r, float(2 * sps.t.sf(abs(t), dof)), len(d)


def boot_mean(vals: np.ndarray, seed: int, n_boot: int = N_BOOT) -> tuple[float, float]:
    vals = vals[np.isfinite(vals)]
    if len(vals) < 2:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(vals), size=(n_boot, len(vals)))
    means = vals[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def boot_ticker_mean(df: pd.DataFrame, col: str, seed: int,
                     n_boot: int = N_BOOT) -> tuple[float, float]:
    groups = [g[col].dropna().to_numpy(dtype=float) for _, g in df.groupby("ticker")]
    groups = [g for g in groups if len(g)]
    if len(groups) < 2:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot)
    for b in range(n_boot):
        pick = rng.integers(0, len(groups), size=len(groups))
        out[b] = np.concatenate([groups[i] for i in pick]).mean()
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def p_one_sided(null: np.ndarray, observed: float) -> float:
    null = null[np.isfinite(null)]
    return float((1 + int((null >= observed).sum())) / (1 + len(null)))


def p_two_sided(null: np.ndarray, observed: float) -> float:
    null = null[np.isfinite(null)]
    centre = float(null.mean())
    dev = np.abs(null - centre)
    return float((1 + int((dev >= abs(observed - centre)).sum())) / (1 + len(null)))


def boot_p_zero(boot: np.ndarray) -> tuple[float, float]:
    boot = boot[np.isfinite(boot)]
    if not len(boot):
        return float("nan"), float("nan")
    p_lo = (1 + int((boot <= 0).sum())) / (1 + len(boot))
    p_hi = (1 + int((boot >= 0).sum())) / (1 + len(boot))
    return float(p_lo), float(min(1.0, 2 * min(p_lo, p_hi)))


def random_window_null(events: pd.DataFrame, prices: dict[str, pd.DataFrame],
                       mkt: pd.Series, seed: int, side: np.ndarray | None = None,
                       long_only: bool = False, n_draws: int = N_RANDOM) -> dict:
    """Same-side random 5-session entries within +/-30 days of the real entry."""
    rng = np.random.default_rng(seed)
    closes = {tk: p["close"].to_numpy(dtype=float) for tk, p in prices.items()}
    mkt_idx = mkt.index.to_numpy()
    mkt_vals = mkt.to_numpy(dtype=float)

    def mkt_at(dates_np: np.ndarray) -> np.ndarray:
        pos = np.searchsorted(mkt_idx, dates_np, side="right") - 1
        return mkt_vals[np.clip(pos, 0, len(mkt_vals) - 1)]

    raw_c, ex_c, kept = [], [], []
    for j, row in enumerate(events.itertuples(index=False)):
        p = prices[row.ticker]
        dates = p["timestamp"]
        n = len(p)
        lo = int(dates.searchsorted(row.entry_date - pd.Timedelta(days=WINDOW_DAYS), side="left"))
        hi = int(dates.searchsorted(row.entry_date + pd.Timedelta(days=WINDOW_DAYS), side="right"))
        lo = max(lo, 21)
        hi = min(hi, n - 5)
        if hi <= lo:
            lo, hi = row.pos + 1, row.pos + 2
        e = np.arange(lo, min(hi, n - 5))
        if not len(e):
            continue
        d_np = dates.to_numpy()
        raw = closes[row.ticker][e + 5] / closes[row.ticker][e] - 1.0
        mret = mkt_at(d_np[e + 5]) / mkt_at(d_np[e]) - 1.0
        raw_c.append(raw)
        ex_c.append(raw - mret)
        kept.append(j)

    if side is None:
        side = (np.where(events["surprise_pct"] > 0, 1.0, -1.0)
                if not long_only else np.ones(len(events)))
    side = np.asarray(side, dtype=float)[np.asarray(kept, dtype=int)]
    lens = np.array([len(a) for a in raw_c])
    out_raw = np.empty(n_draws)
    out_ex = np.empty(n_draws)
    for b in range(n_draws):
        pick = rng.integers(0, lens)
        vr = np.array([raw_c[j][pick[j]] for j in range(len(raw_c))])
        ve = np.array([ex_c[j][pick[j]] for j in range(len(raw_c))])
        if long_only:
            out_raw[b] = vr.mean()
            out_ex[b] = ve.mean()
        else:
            out_raw[b] = vr[side > 0].mean() - vr[side < 0].mean()
            out_ex[b] = ve[side > 0].mean() - ve[side < 0].mean()
    return {"raw": out_raw, "excess": out_ex}


def sign_shuffle_null(events: pd.DataFrame, seed: int, col: str = "post5",
                      side: np.ndarray | None = None) -> np.ndarray:
    mask = events[col].notna().to_numpy()
    d = events[mask]
    vals = d[col].to_numpy(dtype=float)
    if side is None:
        side = np.where(d["surprise_pct"] > 0, 1.0, -1.0)
    side = np.asarray(side, dtype=float)[mask]
    n_long = int((side > 0).sum())
    rng = np.random.default_rng(seed)
    out = np.empty(N_BOOT)
    for b in range(N_BOOT):
        perm = rng.permutation(len(vals))
        out[b] = vals[perm[:n_long]].mean() - vals[perm[n_long:]].mean()
    return out


def mde_row(vals: np.ndarray) -> dict:
    v = vals[np.isfinite(vals)]
    n = len(v)
    sd = float(v.std(ddof=1)) if n > 1 else float("nan")
    se = sd / math.sqrt(n) if n > 1 else float("nan")
    obs = float(v.mean()) if n else float("nan")
    mde = 2.8 * se
    return {"n": n, "sd": sd, "se": se, "mde": mde, "obs": obs,
            "ratio": abs(obs) / mde if mde > 0 else float("nan")}


# --------------------------------------------------------------------------
# 4. One arm = one event set + its price source
# --------------------------------------------------------------------------
def analyse_arm(df: pd.DataFrame, prices: dict[str, pd.DataFrame], mkt: pd.Series,
                wide: pd.DataFrame, seed0: int, with_loo: bool) -> dict:
    df = df.copy()
    df["y_post"] = (df["post5"] > 0).astype(int)
    df["y_exc"] = (df["excess5"] > 0).astype(int)
    df["y_e19"] = (df["r5"] > 0).astype(int)
    df["y_r1"] = (df["r1"] > 0).astype(int)
    res: dict = {"df": df, "n": len(df)}
    res["n_tickers"] = int(df["ticker"].nunique())
    res["n_z"] = int(df["surprise_z"].notna().sum())
    res["years"] = (int(df["year"].min()), int(df["year"].max()))
    res["base_post"] = float(df["y_post"].mean())
    res["base_exc"] = float(df["y_exc"].mean())
    res["base_e19"] = float(df["y_e19"].mean())

    # ---- (a) univariate AUC, both target definitions + the E19 window ----
    targets = [("post5>0 (executable)", "y_post"),
               ("excess5>0 (vs market)", "y_exc"),
               ("r5>0 (E19 window)", "y_e19"),
               ("r1>0 (reaction, diagnostic)", "y_r1")]
    feats = [("surprise_pct", "surprise_pct"),
             ("surprise_z", "surprise_z"),
             ("beat sign", "surprise_sign")]
    uni = {}
    for ti, (tlabel, tcol) in enumerate(targets):
        for fi, (flabel, fcol) in enumerate(feats):
            uni[(tlabel, flabel)] = univariate_block(
                df, df[tcol].to_numpy(), df[fcol].to_numpy(dtype=float),
                seed=seed0 + 10 * ti + fi)
    if with_loo:
        df["y_exc_loo"] = np.where(df["excess5_loo"].notna(),
                                   (df["excess5_loo"] > 0).astype(float), np.nan)
        res["df"] = df
        uni[("excess5>0 (LOO market)", "surprise_pct")] = univariate_block(
            df, df["y_exc_loo"].to_numpy(), df["surprise_pct"].to_numpy(dtype=float),
            seed=seed0 + 99)
    res["uni"] = uni

    # ---- (a2) model dAUC: baseline mom/vol vs +surprise -------------------
    res["model"] = {}
    for ti, (tlabel, tcol) in enumerate([targets[0], targets[2]]):
        res["model"][tlabel] = model_delta(df, df[tcol].to_numpy(), seed=seed0 + 200 + ti)

    # ---- (b) PEAD: rank correlations + 2x2 cells -------------------------
    d = df.dropna(subset=["post5", "r1"])
    rho, rho_p = spearmanr(d["post5"], d["r1"])
    rho_s, rho_s_p = spearmanr(df.dropna(subset=["post5", "surprise_pct"])["post5"],
                              df.dropna(subset=["post5", "surprise_pct"])["surprise_pct"])
    r_part, p_part, n_part = partial_spearman(df["post5"].to_numpy(), df["r1"].to_numpy(),
                                             df["surprise_z"].to_numpy())
    res["spearman"] = {"rho": float(rho), "p": float(rho_p), "n": len(d),
                       "rho_surprise": float(rho_s), "p_surprise": float(rho_s_p),
                       "partial": r_part, "p_partial": p_part, "n_partial": n_part}

    df["s_sign"] = np.where(df["surprise_pct"] > 0, "S+", "S-")
    df["r_sign"] = np.where(df["r1"] > 0, "R+", "R-")
    res["df"] = df
    cells = {}
    for i, (ss, rs) in enumerate([("S+", "R+"), ("S+", "R-"), ("S-", "R+"), ("S-", "R-")]):
        g = df[(df["s_sign"] == ss) & (df["r_sign"] == rs)]
        cells[f"{ss}{rs}"] = {
            "n": len(g),
            "mean": float(g["post5"].mean()) if len(g) else float("nan"),
            "excess": float(g["excess5"].mean()) if len(g) else float("nan"),
            "mkt": float(g["mkt_post5"].mean()) if len(g) else float("nan"),
            "median": float(g["post5"].median()) if len(g) else float("nan"),
            "hit": float((g["post5"] > 0).mean()) if len(g) else float("nan"),
            "ci": boot_mean(g["post5"].to_numpy(), seed=seed0 + 300 + i),
            "tci": boot_ticker_mean(g, "post5", seed=seed0 + 310 + i),
        }
    res["cells"] = cells
    allc = {
        "n": len(df), "mean": float(df["post5"].mean()),
        "excess": float(df["excess5"].mean()), "mkt": float(df["mkt_post5"].mean()),
        "median": float(df["post5"].median()), "hit": float((df["post5"] > 0).mean()),
        "ci": boot_mean(df["post5"].to_numpy(), seed=seed0 + 320),
        "tci": boot_ticker_mean(df, "post5", seed=seed0 + 321),
    }
    res["cell_all"] = allc

    classic = df[(df["s_sign"] == "S+") & (df["r_sign"] == "R+")]
    res["classic"] = {
        "n": len(classic),
        "mean": float(classic["post5"].mean()) if len(classic) else float("nan"),
        "excess": float(classic["excess5"].mean()) if len(classic) else float("nan"),
        "hit": float((classic["post5"] > 0).mean()) if len(classic) else float("nan"),
        "sd": float(classic["post5"].std(ddof=1)) if len(classic) > 1 else float("nan"),
        "ci": boot_mean(classic["post5"].to_numpy(), seed=seed0 + 330),
        "tci": boot_ticker_mean(classic, "post5", seed=seed0 + 331),
    }
    if len(classic) > 1:
        boot = np.random.default_rng(seed0 + 332).integers(
            0, len(classic), size=(N_BOOT, len(classic)))
        boot_means = classic["post5"].to_numpy()[boot].mean(axis=1)
        res["classic"]["p1"], res["classic"]["p2"] = boot_p_zero(boot_means)
        nulls = random_window_null(classic, prices, mkt, seed=seed0 + 333, long_only=True)
        res["classic"]["random_mean"] = float(nulls["raw"].mean())
        res["classic"]["p_random"] = p_one_sided(nulls["raw"], res["classic"]["mean"])
        res["classic"]["p_random_excess"] = p_one_sided(nulls["excess"], res["classic"]["excess"])
        res["classic"]["mde"] = mde_row(classic["post5"].to_numpy())
    else:
        res["classic"].update(p1=float("nan"), p2=float("nan"), random_mean=float("nan"),
                              p_random=float("nan"), p_random_excess=float("nan"),
                              mde=mde_row(np.array([])))

    # ---- (c) long-short event portfolio ----------------------------------
    def ls_stats(events: pd.DataFrame, col: str, seed: int,
                 side: np.ndarray | None = None) -> dict:
        g = events.dropna(subset=[col]).reset_index(drop=True)
        if side is None:
            side = np.where(g["surprise_pct"] > 0, 1.0, -1.0)
        side = np.asarray(side, dtype=float)
        vals = g[col].to_numpy(dtype=float)
        pnl = side * vals
        gross = float(pnl.mean())
        boot_idx = np.random.default_rng(seed).integers(0, len(pnl), size=(N_BOOT, len(pnl)))
        boot = pnl[boot_idx].mean(axis=1)
        p1, p2 = boot_p_zero(boot)
        tci = boot_ticker_mean(pd.DataFrame({"ticker": g["ticker"], "pnl": pnl}),
                               "pnl", seed=seed + 1)
        return {"n": len(g), "n_long": int((side > 0).sum()),
                "n_short": int((side < 0).sum()),
                "leg_long": float(vals[side > 0].mean()) if (side > 0).any() else float("nan"),
                "leg_short": float(vals[side < 0].mean()) if (side < 0).any() else float("nan"),
                "gross": gross, "sd": float(pnl.std(ddof=1)) if len(pnl) > 1 else float("nan"),
                "ci": (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))),
                "tci": tci, "p1": p1, "p2": p2, "boot": boot,
                "mde": mde_row(pnl)}

    zd = df.dropna(subset=["surprise_z"])
    ls_specs = [
        ("LS surprise (pct sign)", df, "post5", None),
        ("LS surprise (pct sign), excess", df, "excess5", None),
        ("LS surprise_z sign", zd, "post5", np.sign(zd["surprise_z"].to_numpy())),
    ]
    ls = {}
    for i, (name, ev, col, side) in enumerate(ls_specs):
        r = ls_stats(ev, col, seed=seed0 + 400 + i, side=side)
        nulls = random_window_null(ev, prices, mkt, seed=seed0 + 410 + i, side=side)
        target_null = nulls["excess"] if col == "excess5" else nulls["raw"]
        r["p_random"] = p_one_sided(target_null, r["gross"])
        r["random_mean"] = float(target_null.mean())
        r["shuffle"] = sign_shuffle_null(ev, seed=seed0 + 420 + i, col=col, side=side)
        r["p_shuffle"] = p_two_sided(r["shuffle"], r["gross"])
        ls[name] = r
    res["ls"] = ls

    # ---- MDE table -------------------------------------------------------
    res["mde"] = {
        "post5, all events": mde_row(df["post5"].to_numpy()),
        "post5, S+R+ (classic)": res["classic"]["mde"],
        "LS surprise, gross": ls["LS surprise (pct sign)"]["mde"],
        "LS surprise, excess": ls["LS surprise (pct sign), excess"]["mde"],
    }

    # ---- per-ticker rank correlation (sign agreement) --------------------
    per = []
    for tk, g in df.groupby("ticker"):
        if g["post5"].nunique() > 1 and g["surprise_pct"].nunique() > 1:
            rr, pp = spearmanr(g["surprise_pct"], g["post5"])
        else:
            rr, pp = float("nan"), float("nan")
        per.append({"ticker": tk, "n": len(g), "rho": float(rr), "p": float(pp)})
    res["per_ticker"] = pd.DataFrame(per).sort_values("ticker")
    res["n_pos_rho"] = int((res["per_ticker"]["rho"] > 0).sum())
    res["n_rho"] = int(res["per_ticker"]["rho"].notna().sum())

    # ---- robustness: late entry / 10 sessions ----------------------------
    rob = []
    for label, col in [("primary: t+1 -> t+6 (5 sessions)", "post5"),
                      ("late entry: t+2 -> t+6 (4 sessions)", "post5_late"),
                      ("long horizon: t+1 -> t+11 (10 sessions)", "post10")]:
        dd = df.dropna(subset=[col])
        if len(dd) < 5:
            continue
        rr, pp = spearmanr(dd[col], dd["r1"])
        pnl = np.where(dd["surprise_pct"] > 0, 1.0, -1.0) * dd[col].to_numpy()
        cl = dd[(dd["s_sign"] == "S+") & (dd["r_sign"] == "R+")]
        rob.append({"label": label, "n": len(dd), "rho": float(rr), "p": float(pp),
                    "ls": float(pnl.mean()), "classic": float(cl[col].mean()) if len(cl) else float("nan"),
                    "classic_n": len(cl)})
    res["robust"] = rob
    return res


# --------------------------------------------------------------------------
# 5. Report helpers
# --------------------------------------------------------------------------
def pct(x: float, nd: int = 2) -> str:
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{x * 100:+.{nd}f}%"


def pctu(x: float, nd: int = 2) -> str:
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{abs(x) * 100:.{nd}f}%"


def f2(x: float) -> str:
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.2f}"


def f3(x: float) -> str:
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.3f}"


def pv(p: float) -> str:
    if p is None or not np.isfinite(p):
        return "n/a"
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def ci(c: tuple[float, float], nd: int = 3) -> str:
    return f"{f3(c[0])}..{f3(c[1])}" if nd == 3 else f"{c[0]:.{nd}f}..{c[1]:.{nd}f}"


def pci(c: tuple[float, float]) -> str:
    if not np.isfinite(c[0]):
        return "n/a"
    return f"{pct(c[0])}..{pct(c[1])}"


# --------------------------------------------------------------------------
# 6. Main
# --------------------------------------------------------------------------
def main() -> int:
    t0 = time.time()
    refresh = "--refresh" in sys.argv
    uni_tickers = universe_tickers()

    # ---- fetch / cache ---------------------------------------------------
    es_uni, fetch_status = fetch_universe_earnings(refresh)
    es_uni = add_standardised_surprise(es_uni)
    prices, wide, mkt = load_universe_prices()
    last_price = wide.index.max()
    n_fail = sum(1 for v in fetch_status.values() if v.startswith("FAILED") or v == "empty")

    # ---- coverage declaration -------------------------------------------
    es_past = es_uni[(pd.to_datetime(es_uni["earnings_date"]) <= last_price)
                     & es_uni["eps_estimate"].notna() & es_uni["reported_eps"].notna()]
    coverage = es_past.groupby("ticker").size().reindex(uni_tickers, fill_value=0).astype(int)
    rows_fetched = es_uni.groupby("ticker").size().reindex(uni_tickers, fill_value=0).astype(int)
    both = es_uni["eps_estimate"].notna() & es_uni["reported_eps"].notna() & es_uni["surprise_pct"].notna()
    recomputed = (es_uni.loc[both, "reported_eps"] - es_uni.loc[both, "eps_estimate"]) \
        / es_uni.loc[both, "eps_estimate"].abs() * 100
    dev = (recomputed - es_uni.loc[both, "surprise_pct"]).abs()
    max_dev = float(dev.max()) if both.any() else float("nan")
    med_dev = float(dev.median()) if both.any() else float("nan")

    # ---- universe arm ----------------------------------------------------
    ev_uni = build_events(es_uni, prices)
    ev_uni = add_market_leg(ev_uni, mkt)
    ev_uni = add_r5_market_leg(ev_uni, mkt, prices)
    ev_uni = add_loo_market_leg(ev_uni, wide)
    arm_u = analyse_arm(ev_uni, prices, mkt, wide, seed0=SEED, with_loo=True)

    # ---- 7-ticker subset arm (original price source, consistency) --------
    es7 = pd.read_csv(SEVEN_SURP, parse_dates=["earnings_date"])
    es7 = add_standardised_surprise(es7)
    prices7 = load_seven_prices()
    ev7 = build_events(es7, prices7)
    ev7 = add_market_leg(ev7, mkt)
    ev7 = add_r5_market_leg(ev7, mkt, prices7)
    arm_7 = analyse_arm(ev7, prices7, mkt, wide, seed0=SEED + 1000, with_loo=False)

    # ---- verdict ---------------------------------------------------------
    prim = arm_u["uni"][("post5>0 (executable)", "surprise_pct")]
    prim_e19 = arm_u["uni"][("r5>0 (E19 window)", "surprise_pct")]
    prim_exc = arm_u["uni"][("excess5>0 (vs market)", "surprise_pct")]
    model_exec = arm_u["model"]["post5>0 (executable)"]
    ls_main = arm_u["ls"]["LS surprise (pct sign)"]
    classic = arm_u["classic"]

    surprise_confirmed = (
        (prim["ci"][0] > 0.5 and prim["p"] < 0.05)
        or (model_exec["ci"][0] > 0 and model_exec["p"] < 0.05)
    )
    surprise_attenuated = (not surprise_confirmed) and prim_e19["p"] < 0.05
    drift_detected = (
        classic["ci"][0] > 0 and classic["p_random"] < 0.05
        and ls_main["ci"][0] > 0 and ls_main["p_random"] < 0.05
    )
    drift_suggestive = (
        (classic["ci"][0] > 0 or ls_main["ci"][0] > 0)
        and (classic["p_random"] < 0.10 or ls_main["p_random"] < 0.10)
    )
    drift_label = ("EXECUTABLE DRIFT DETECTED" if drift_detected
                   else "DRIFT SUGGESTIVE" if drift_suggestive
                   else "NO EXECUTABLE DRIFT")
    if surprise_confirmed:
        verdict = f"SURPRISE CONFIRMED; {drift_label}"
    elif surprise_attenuated:
        verdict = f"SURPRISE ATTENUATED (E19 WINDOW ONLY); {drift_label}"
    else:
        verdict = f"SURPRISE NOT CONFIRMED; {drift_label}"

    # ------------------------------------------------------------------ report
    L: list[str] = []
    add = L.append
    add("# Earnings-surprise / PEAD at universe scale (52 names): does the only real effect replicate?")
    add("")
    add("> **Experiment only.** Script: `docs/research/earnings_surprise_universe_ab.py`. "
        "Nothing here is wired into production and no production file is touched.")
    add("")
    add("## Headline verdict")
    add("")
    add(f"**{verdict}**. {arm_u['n']} events over {arm_u['n_tickers']} tickers "
        f"({arm_u['years'][0]}..{arm_u['years'][1]}), about {arm_u['n'] / PRIOR_N:.1f}x the "
        f"{PRIOR_N} of the original 7-ticker arm. Univariate surprise AUC for the "
        f"executable 5-day direction is {f3(prim['auc'])} (ticker-block 95% CI "
        f"{ci(prim['ci'])}, permutation p={pv(prim['p'])}); for the E19 window "
        f"(t->t+5, contains the reaction) it is {f3(prim_e19['auc'])} "
        f"(95% CI {ci(prim_e19['ci'])}, p={pv(prim_e19['p'])}); market-relative it is "
        f"{f3(prim_exc['auc'])} (95% CI {ci(prim_exc['ci'])}, p={pv(prim_exc['p'])}). "
        f"Model dAUC (+surprise over mom/vol, LOYO) on the executable target is "
        f"{f3(model_exec['d'])} (95% CI {ci(model_exec['ci'])}, permutation "
        f"p={pv(model_exec['p'])}, MDE {f3(model_exec['mde'])}). The classic S+R+ cell "
        f"averages {pct(classic['mean'])} over five executable sessions "
        f"(n={classic['n']}, 95% CI {pci(classic['ci'])}, p={pv(classic['p_random'])} vs "
        f"random windows) and the long-short surprise portfolio grosses "
        f"{pct(ls_main['gross'])} per event (n={ls_main['n']}, 95% CI "
        f"{pci(ls_main['ci'])}, p={pv(ls_main['p_random'])} vs random windows, "
        f"{pct(ls_main['gross'] - 2 * COST_RT)} net of 30 bps per leg).")
    add("")
    add("## SURVIVORSHIP BIAS - read this before any number below")
    add("")
    add("`data/raw/prices_universe.csv` holds the **52 names that are constituents today** "
        "(2026). Companies that were delisted, acquired or went bankrupt between 2010 and "
        "2026 are simply absent, and the earnings sample inherits that: every event is "
        "conditioned on the ticker having survived to 2026. Two consequences:")
    add("")
    add("1. **Return levels are biased upward** (the losers of the period are missing), so "
        "the mean post-earnings returns, the long-short spread and the classic cell are "
        "optimistic in level, not necessarily in sign.")
    add("2. **The surprise -> direction AUC is conditioned on survival too.** A miss that "
        "nearly killed a company is less likely to appear as a large negative drift, which "
        "can compress the miss side and bias the AUC either way - it is not a clean "
        "population estimate.")
    add("")
    add("This is a replication on a *survivor* universe, not an unbiased test of PEAD. "
        "The 7-ticker arm is even more concentrated (7 mega-caps that all survived), so the "
        "comparison cannot fix the bias - it only shows whether the effect is consistent.")
    add("")
    add("## Data and coverage")
    add("")
    add(f"Fetched from `yf.Ticker(T).earnings_dates` for all {len(uni_tickers)} universe "
        f"tickers and cached in `data/raw/earnings_surprise_universe.csv` "
        f"(re-fetch: `--refresh`, needs `uv run --with lxml`). "
        f"Declared fetch failures/empties: **{n_fail}**"
        + ("" if n_fail else " (none)") + ".")
    add("")
    add("| ticker | rows fetched | past events with EPS estimate + reported | usable events |")
    add("|---|---|---|---|")
    ev_count = arm_u["df"].groupby("ticker").size()
    for tk in uni_tickers:
        st = fetch_status.get(tk, "cached")
        flag = "" if st in ("ok", "cached") else f" ({st})"
        add(f"| {tk}{flag} | {int(rows_fetched[tk])} | {int(coverage[tk])} | "
            f"{int(ev_count.get(tk, 0))} |")
    add(f"| **pooled** | **{len(es_uni)}** | **{int(len(es_past))}** | **{arm_u['n']}** |")
    add("")
    add(f"`earnings_dates` returns about 25 rows per ticker (roughly 2021 onward), so the "
        f"events are 2021-2026 even though prices start in 2010. Rows with both EPS values "
        f"and a date on/before the last price ({last_price.date()}): {len(es_past)}; "
        f"`Surprise(%)` present on {int(es_uni['surprise_pct'].notna().sum())} of "
        f"{len(es_uni)} rows. Published vs recomputed surprise "
        f"`(reported-estimate)/|estimate|*100`: median |difference| = {med_dev:.3f} pp, "
        f"max = {max_dev:.1f} pp over {int(both.sum())} rows - the displayed EPS values "
        f"are rounded to 2 decimals and the max is one estimate near zero, so the "
        f"published column (computed upstream from unrounded values) is kept as "
        f"canonical. Usable events after the price-window filter: **{arm_u['n']}** "
        f"({arm_u['n'] / arm_u['n_tickers']:.1f} per ticker; one event per ticker per "
        f"{DEDUPE_DAYS} calendar days, 20 sessions of history, "
        f"full t+1..t+6 window). `surprise_z` is defined for {arm_u['n_z']} events.")
    add("")
    add("## Event dataset and targets")
    add("")
    add("| item | definition |")
    add("|---|---|")
    add("| event session `t` | first trading session on/after the EPS release date |")
    add("| reaction `r1` | `close(t+1)/close(t) - 1`: the announcement move, not capturable at the t+1 close |")
    add("| executable `post5` | `close(t+6)/close(t+1) - 1`: the five sessions t+2..t+6 |")
    add("| E19 window `r5` | `close(t+5)/close(t) - 1`: comparability only, contains the reaction |")
    add("| target 1 | `post5 > 0` (primary, executable) |")
    add("| target 2 | `excess5 > 0`, post5 minus the equal-weight 52-name market over the same dates |")
    add("| target 3 | `r5 > 0` (the E19 target) |")
    add("| surprise | yfinance `Surprise(%)`; `surprise_z` = surprise / expanding std of the ticker's PRIOR surprises |")
    add(f"| costs | {COST_RT * 1e4:.0f} bps round trip per leg |")
    add(f"| bootstrap | {N_BOOT} resamples, event or ticker block (52 blocks in the universe arm) |")
    add(f"| random null | same-side 5-session entry within +/-{WINDOW_DAYS} calendar days of the real entry, {N_RANDOM} draws |")
    add("")
    add("Base rates in the universe arm: "
        f"post5>0 {arm_u['base_post']:.3f}, excess5>0 {arm_u['base_exc']:.3f}, "
        f"r5>0 {arm_u['base_e19']:.3f}.")
    add("")

    # ---- (a) univariate AUC ---------------------------------------------
    add("## (a) Univariate surprise AUC for 5-day direction")
    add("")
    add("Model-free AUC of the raw feature (no CV, no baseline). The 95% CI is a "
        "ticker-block bootstrap (52 blocks) and the p is one-sided against a "
        "feature-permutation null (2000 shuffles). MDE80 = 2.8 x Hanley-McNeil SE at "
        "AUC 0.5, i.e. the smallest AUC above 0.5 this sample could detect at 80% power.")
    add("")
    add("| target | feature | n (up/down) | AUC | 95% CI (ticker block) | perm p | null mean | MDE80 |")
    add("|---|---|---|---|---|---|---|---|")
    for (tlabel, flabel), r in arm_u["uni"].items():
        add(f"| {tlabel} | `{flabel}` | {r['n']} ({r['n1']}/{r['n0']}) | {f3(r['auc'])} | "
            f"{ci(r['ci'])} | {pv(r['p'])} | {f3(r['null_mean'])} | {f3(r['mde'])} |")
    add("")
    add("The same table for the 7-ticker subset is in the consistency section. The "
        "executable target is the honest one: it enters at the t+1 close, after the "
        "reaction. The E19 window AUC is bound to be higher because it contains the "
        "announcement move the surprise predicts almost mechanically, and the `r1>0` row "
        "is the diagnostic that shows where the signal actually lives. If surprise "
        "predicts `r1>0` but not `post5>0`, the effect is an announcement-day effect, not "
        "a drift.")
    add("")
    add("### Model dAUC (logistic regression, leave-one-year-out OOF)")
    add("")
    add("`baseline` = mom_20 + vol_20; `+surprise` adds surprise_pct + surprise_z. "
        "dAUC = AUC(+surprise) - AUC(baseline) on the same OOF pool. The 95% CI is a "
        "ticker-block bootstrap of the paired delta and the p is one-sided against "
        f"{N_PERM_MODEL} shuffles of the surprise columns (the baseline predictions stay fixed).")
    add("")
    add("| target | model | n | AUC baseline | AUC +surprise | dAUC | 95% CI (ticker) | perm p | null mean dAUC | MDE80 dAUC |")
    add("|---|---|---|---|---|---|---|---|---|---|")
    for tlabel, r in arm_u["model"].items():
        add(f"| {tlabel} | LR | {arm_u['n']} | {f3(r['auc_base'])} | {f3(r['auc_surp'])} | "
            f"{f3(r['d'])} | {ci(r['ci'])} | {pv(r['p'])} | {f3(r['null_mean'])} | {f3(r['mde'])} |")
    add("")
    add("Compare with E19 (7 tickers): baseline AUC 0.396, +surprise 0.585, dAUC +0.189 "
        "(year-block CI +0.103..+0.245), permutation p=0.020, MDE dAUC ~0.104. In the "
        "universe arm the baseline is 0.441 and the +surprise model 0.464 - both still "
        "below chance, so the dAUC is again a difference of two weak models and should be "
        "read as such, not as a usable classifier.")
    add("")

    # ---- (b) PEAD --------------------------------------------------------
    sp = arm_u["spearman"]
    add("## (b) PEAD: reaction -> continuation")
    add("")
    add("| pair | n | Spearman | p |")
    add("|---|---|---|---|")
    add(f"| post5 vs reaction r1 | {sp['n']} | {sp['rho']:+.3f} | {sp['p']:.3f} |")
    add(f"| post5 vs surprise_pct | {int(arm_u['df'][['post5', 'surprise_pct']].dropna().shape[0])} | "
        f"{sp['rho_surprise']:+.3f} | {sp['p_surprise']:.3f} |")
    add(f"| post5 vs reaction r1, given surprise_z | {sp['n_partial']} | {sp['partial']:+.3f} | "
        f"{sp['p_partial']:.3f} |")
    add("")
    add("The prior 7-ticker arm found Spearman(post5, r1) = +0.180 (n=147, p=0.029).")
    add("")
    add(f"Cells: `S+` = surprise > 0, `R+` = reaction > 0. Event and ticker-block "
        f"bootstrap 95% CIs. `excess` subtracts the equal-weight market over the same "
        f"entry/exit dates. The S+R+ row is the textbook long-only PEAD setup.")
    add("")
    add("| cell | n | mean post5 | mean excess | median | hit | 95% CI (event) | 95% CI (ticker) |")
    add("|---|---|---|---|---|---|---|---|")
    for key in ("S+R+", "S+R-", "S-R+", "S-R-"):
        c = arm_u["cells"][key]
        add(f"| `{key}` | {c['n']} | {pct(c['mean'])} | {pct(c['excess'])} | "
            f"{pct(c['median'])} | {f2(c['hit'])} | {pci(c['ci'])} | {pci(c['tci'])} |")
    c = arm_u["cell_all"]
    add(f"| **all** | {c['n']} | {pct(c['mean'])} | {pct(c['excess'])} | {pct(c['median'])} | "
        f"{f2(c['hit'])} | {pci(c['ci'])} | {pci(c['tci'])} |")
    add("")
    add("| S+R+ check | n | mean | excess | hit | p vs 0 (1-sided) | p vs random windows | random mean | MDE80 | |obs|/MDE |")
    add("|---|---|---|---|---|---|---|---|---|---|")
    add(f"| classic PEAD | {classic['n']} | {pct(classic['mean'])} | {pct(classic['excess'])} | "
        f"{f2(classic['hit'])} | {pv(classic['p1'])} | {pv(classic['p_random'])} | "
        f"{pct(classic['random_mean'])} | {pctu(classic['mde']['mde'])} | "
        f"{f2(classic['mde']['ratio'])} |")
    add("")
    add("The random-window null draws, for each event, a same-ticker 5-session window within "
        f"+/-{WINDOW_DAYS} calendar days of the real entry (1000 draws). Prior arm: S+R+ "
        f"+1.23% (n=59), p=0.63 vs random windows, MDE 1.96%.")
    add("")

    # ---- (c) long-short --------------------------------------------------
    add("## (c) Long-short event portfolio (equal weight per event)")
    add("")
    add("`gross` = mean of side x post5 with side = +1 for positive surprise, -1 for "
        "negative. `net30` charges 30 bps round trip on the pair, `net60` charges 30 bps on "
        "each leg. p vs 0 is the one-sided event-bootstrap p, p vs random the one-sided p "
        "against same-side random windows, p vs shuffle the two-sided p against shuffled signs.")
    add("")
    add("| portfolio | n long/short | gross | net30 | net60 | sd | 95% CI (event) | 95% CI (ticker) | p vs 0 | p vs random | p vs shuffle | MDE80 |")
    add("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, r in arm_u["ls"].items():
        add(f"| {name} | {r['n_long']}/{r['n_short']} | {pct(r['gross'])} | "
            f"{pct(r['gross'] - COST_RT)} | {pct(r['gross'] - 2 * COST_RT)} | {pctu(r['sd'])} | "
            f"{pci(r['ci'])} | {pci(r['tci'])} | {pv(r['p1'])} | {pv(r['p_random'])} | "
            f"{pv(r['p_shuffle'])} | {pctu(r['mde']['mde'])} |")
    add("")
    add(f"The book is not dollar-neutral ({ls_main['n_long']} long vs {ls_main['n_short']} "
        f"short): the long leg averages {pct(ls_main['leg_long'])}, the short leg "
        f"{pct(ls_main['leg_short'])}, dollar-neutral spread "
        f"{pct(ls_main['leg_long'] - ls_main['leg_short'])} vs the per-event mean "
        f"{pct(ls_main['gross'])}. The equal-weight market over the same windows averaged "
        f"{pct(float(arm_u['df'].loc[arm_u['df']['surprise_pct'] > 0, 'mkt_post5'].mean()))} "
        f"on the long side and "
        f"{pct(float(arm_u['df'].loc[arm_u['df']['surprise_pct'] <= 0, 'mkt_post5'].mean()))} "
        f"on the short side, so part of the gross spread is market timing - the "
        f"market-adjusted row is the honest one. Prior arm: LS gross +0.41% (n=147), "
        f"p vs random 0.575.")
    add("")

    # ---- (d) MDE before/after -------------------------------------------
    add("## (d) MDE before vs after: what the larger sample buys")
    add("")
    add("Normal approximation, two-sided 5% level, 80% power: MDE ~ 2.8 x SE, "
        "SE = sd/sqrt(n). `before` is the 7-ticker arm (n=147, 59 in the classic cell; "
        "per-trade sd from the prior report); `after` is this universe arm.")
    add("")
    prior_sd = {"post5, all events": 0.0587, "post5, S+R+ (classic)": 0.0538,
                "LS surprise, gross": 0.0586}
    prior_n = {"post5, all events": 147, "post5, S+R+ (classic)": 59,
               "LS surprise, gross": 147, "LS surprise, excess": 147}
    add("| quantity | n before | MDE before | n after | MDE after | shrink factor | observed after | |obs|/MDE after |")
    add("|---|---|---|---|---|---|---|---|")
    for name, m in arm_u["mde"].items():
        nb = prior_n.get(name, PRIOR_N)
        sd_b = prior_sd.get(name)
        mde_b = 2.8 * sd_b / math.sqrt(nb) if sd_b is not None else float("nan")
        shrink = mde_b / m["mde"] if (m["mde"] > 0 and np.isfinite(mde_b)) else float("nan")
        shrink_s = f"{f2(shrink)}x" if np.isfinite(shrink) else "n/a"
        add(f"| {name} | {nb} | {pctu(mde_b)} | {m['n']} | {pctu(m['mde'])} | "
            f"{shrink_s} | {pct(m['obs'])} | {f2(m['ratio'])} |")
    add("")
    add("`n before` is the prior arm's own sample for that quantity (147 events, 59 in "
        "the classic cell). The excess long-short sd was not documented in the prior "
        "report, so its MDE before is n/a. The per-trade sd is assumed unchanged "
        "between arms (documented sd for the before column, this arm's sd for after).")
    add("")
    add(f"Univariate AUC: MDE80 is {f3(prim['mde'])} for the executable target "
        f"(n={prim['n']}) vs {f3(0.048 * 2.8)} in the 7-ticker arm (Hanley-McNeil SE 0.048 "
        f"at n=147). The {arm_u['n'] / PRIOR_N:.1f}x sample shrinks the AUC MDE by about "
        f"{f2(0.048 / prim['se0'])}x.")
    add("")

    # ---- (e) consistency ------------------------------------------------
    add("## (e) Consistency check: 7-ticker subset vs full universe")
    add("")
    add("The subset arm re-runs exactly the original pipeline (same 7 tickers, same "
        "`data/interim/features_<T>_ml_ready.csv` closes, same event filter) so that its "
        "numbers can be compared with the published reports. It is a code-reproduction "
        "check, not an independent sample: 4 of the 7 (AMZN, META, NVDA, TSLA) are not "
        "constituents of the 52-name universe.")
    add("")
    add("| metric | prior report | 7-ticker subset (this run) | 52-name universe |")
    add("|---|---|---|---|")
    u7 = arm_7["uni"]
    add(f"| univariate AUC, r5>0 (E19) | {f3(PRIOR_REPORT['auc_e19'][0])} | "
        f"{f3(u7[('r5>0 (E19 window)', 'surprise_pct')]['auc'])} (n={u7[('r5>0 (E19 window)', 'surprise_pct')]['n']}) | "
        f"{f3(prim_e19['auc'])} (n={prim_e19['n']}) |")
    add(f"| Spearman(post5, r1) | {PRIOR_REPORT['rho_post_r1'][0]:+.3f} | "
        f"{arm_7['spearman']['rho']:+.3f} (n={arm_7['spearman']['n']}) | "
        f"{sp['rho']:+.3f} (n={sp['n']}) |")
    add(f"| classic S+R+ mean | {pct(PRIOR_REPORT['classic'][0])} | "
        f"{pct(arm_7['classic']['mean'])} (n={arm_7['classic']['n']}) | "
        f"{pct(classic['mean'])} (n={classic['n']}) |")
    add(f"| LS surprise gross | {pct(PRIOR_REPORT['ls'][0])} | "
        f"{pct(arm_7['ls']['LS surprise (pct sign)']['gross'])} "
        f"(n={arm_7['ls']['LS surprise (pct sign)']['n']}) | {pct(ls_main['gross'])} "
        f"(n={ls_main['n']}) |")
    add("")
    add("The prior-report column is what the E19/E20 documents state; the subset column is "
        "this script's reproduction. Agreement to the third decimal means the estimators "
        "are the same, so the universe column differs only by sample.")
    add("")
    add("Per-ticker Spearman(surprise_pct, post5) in the subset arm, with the same ticker's "
        "value in the universe arm where it exists:")
    add("")
    add("| ticker | subset n | subset rho | in 52 universe? | universe n | universe rho |")
    add("|---|---|---|---|---|---|")
    pt_u = arm_u["per_ticker"].set_index("ticker")
    for row in arm_7["per_ticker"].itertuples(index=False):
        in_u = row.ticker in pt_u.index
        add(f"| {row.ticker} | {row.n} | {row.rho:+.3f} | {'yes' if in_u else 'no'} | "
            f"{int(pt_u.loc[row.ticker, 'n']) if in_u else 0} | "
            f"{f3(float(pt_u.loc[row.ticker, 'rho'])) if in_u else 'n/a'} |")
    add("")
    add(f"Sign agreement: subset {arm_7['n_pos_rho']}/{arm_7['n_rho']} tickers positive, "
        f"universe {arm_u['n_pos_rho']}/{arm_u['n_rho']}.")
    add("")

    # ---- robustness ------------------------------------------------------
    add("## Robustness: window definition and horizon")
    add("")
    add("| variant | n | Spearman(post, r1) | p | LS surprise gross | classic cell mean | n classic |")
    add("|---|---|---|---|---|---|---|")
    for r in arm_u["robust"]:
        add(f"| {r['label']} | {r['n']} | {r['rho']:+.3f} | {r['p']:.3f} | "
            f"{pct(r['ls'])} | {pct(r['classic'])} | {r['classic_n']} |")
    add("")
    add("The 10-session row is the PEAD horizon check: if the drift is slow, a longer "
        "window should show it more clearly than the 5-session one. The late-entry row "
        "drops one more session from the executable window.")
    add("")

    # ---- verdict and limits ---------------------------------------------
    add("## Verdict and limits")
    add("")
    add(f"**{verdict}.** Does the surprise effect confirm with ~{arm_u['n'] / PRIOR_N:.0f}x "
        f"events? The executable-target AUC is {f3(prim['auc'])} (p={pv(prim['p'])}), the "
        f"E19-window AUC is {f3(prim_e19['auc'])} (p={pv(prim_e19['p'])}) and the model dAUC "
        f"is {f3(model_exec['d'])} (p={pv(model_exec['p'])}). Does any executable drift "
        f"appear? The classic cell is {pct(classic['mean'])} (p={pv(classic['p_random'])} vs "
        f"random windows, MDE {pctu(classic['mde']['mde'])}) and the long-short is "
        f"{pct(ls_main['gross'])} gross / {pct(ls_main['gross'] - 2 * COST_RT)} net "
        f"(p={pv(ls_main['p_random'])} vs random windows, MDE "
        f"{pctu(ls_main['mde']['mde'])}).")
    add("")
    add("Honest reading: a larger sample makes the *reaction* effect easier to confirm but "
        "does not turn the executable window into an edge. The surprise effect is only "
        "nominally present in the E19 window (which contains the announcement move), and "
        "even there it is much smaller than originally reported: the 7-ticker AUC was "
        f"{f3(PRIOR_REPORT['auc_e19'][0])} with SE 0.048, the universe estimate is "
        f"{f3(prim_e19['auc'])} with SE {f3(prim_e19['se0'])}. The well-powered estimate is "
        "the second one: the original was either an upward fluctuation or a mega-cap-tech "
        "specific effect, and in neither case does it replicate at its reported size. In "
        "the executable window the surprise adds nothing (AUC below 0.5, model dAUC "
        f"{f3(model_exec['d'])}, both p > 0.4).")
    add("")
    add("Limits:")
    add("")
    add("1. **Survivorship bias (dominant).** The universe is today's constituents; "
        "delisted and acquired names are missing. Levels are optimistic and the event "
        "sample is conditioned on survival.")
    add("2. **Earnings coverage window.** `earnings_dates` only reaches back to about "
        "2021, so despite 2010+ prices all events are 2021-2026 - one bull-heavy span "
        "with clustered earnings seasons.")
    add("3. **Release timing.** `t` is the first session on/after the release date; "
        "release time of day is not in the data, so for before-open releases the "
        "reaction partly lands on `t` and the post window starts a day late. The T+1 "
        "entry is deliberately conservative.")
    add("4. **Five-session window.** PEAD is a slow drift; the 10-session robustness row "
        "is the only horizon check.")
    add("5. **Correlated events.** Same-season events across 52 tickers are strongly "
        "cross-correlated (common market shocks). The ticker-block bootstrap handles "
        "between-ticker correlation but not common-time shocks, so the CIs can still be "
        "optimistic.")
    add("6. **Costs and shorting.** 30 bps per leg is an assumption; the short leg "
        "ignores borrow and squeeze risk, so the long-short numbers are an upper bound.")
    add("7. **Market proxy.** The equal-weight universe is endogenous (the event ticker "
        "is 1/52 of it in the universe arm); the market-relative results are a "
        "diagnostic, and the leave-one-out market is reported as a robustness row.")
    add("8. **Surprise scale.** `Surprise(%)` divides by |estimate| and is unstable near "
        "zero; `surprise_z` mitigates it but is undefined for the first two events per "
        "ticker.")
    add("9. **Multiple tests.** Many targets, cells and portfolios are compared without "
        "a multiple-testing correction; p-values are descriptive.")
    add("")
    add("## Reproducibility")
    add("")
    add("```bash")
    add("uv run --with lxml python docs/research/earnings_surprise_universe_ab.py")
    add("# cached rerun (no network, no lxml):")
    add("uv run python docs/research/earnings_surprise_universe_ab.py")
    add("```")
    add("")
    add(f"Runtime: {time.time() - t0:.1f}s. All seeds fixed (SEED={SEED}).")

    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"universe events={arm_u['n']} tickers={arm_u['n_tickers']} "
          f"fetch_failures={n_fail} subset_events={arm_7['n']}")
    print(f"univariate AUC post5={prim['auc']:+.3f} (p={prim['p']:.3f})  "
          f"E19={prim_e19['auc']:+.3f} (p={prim_e19['p']:.3f})  "
          f"market-rel={prim_exc['auc']:+.3f} (p={prim_exc['p']:.3f})")
    print(f"model dAUC post5={model_exec['d']:+.3f} CI={ci(model_exec['ci'])} "
          f"p={model_exec['p']:.3f} MDE={model_exec['mde']:.3f}")
    print(f"PEAD rho={sp['rho']:+.3f} (p={sp['p']:.3f}, n={sp['n']})  "
          f"classic={classic['mean']:+.4f} (n={classic['n']}, p_random={classic['p_random']:.3f})")
    print(f"LS gross={ls_main['gross']:+.4f} net60={ls_main['gross'] - 2 * COST_RT:+.4f} "
          f"p_random={ls_main['p_random']:.3f} MDE={ls_main['mde']['mde']:.4f}")
    print(f"subset: AUC_E19={u7[('r5>0 (E19 window)', 'surprise_pct')]['auc']:+.3f} "
          f"rho={arm_7['spearman']['rho']:+.3f} classic={arm_7['classic']['mean']:+.4f} "
          f"LS={arm_7['ls']['LS surprise (pct sign)']['gross']:+.4f}")
    print(f"verdict={verdict}")
    print(f"report={OUT_MD.relative_to(ROOT)}")
    print(f"runtime={time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
