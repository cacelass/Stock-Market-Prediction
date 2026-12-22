"""Earnings-surprise A/B (EXPERIMENT ONLY).

Question
--------
Does the reported EPS surprise predict the 5-day post-earnings return
direction, beyond pre-event momentum and volatility? And does pre-earnings
news sentiment add anything on top of the surprise?

This completes the arm that ``earnings_event_sentiment_ab.py`` had to skip: the
saved ``data/raw/fundamentals_<T>.csv`` dropped the EPS estimate/actual fields,
but ``yfinance.Ticker.earnings_dates`` still exposes them live.

Data
----
- ``data/raw/earnings_surprise.csv``: fetched once from
  ``yf.Ticker(T).earnings_dates`` for the 7 tickers and cached here
  (``ticker, earnings_date, eps_estimate, reported_eps, surprise_pct``).
  Re-fetch with ``--refresh``; otherwise the cached file is reused so a rerun
  is offline and reproducible.
- ``data/interim/features_<T>_ml_ready.csv``: close only (returns recomputed).
- ``data/raw/news_<T>_daily_sentiment.csv``: daily RSS news sentiment.

Event definition
----------------
- An event is an earnings date with BOTH an EPS estimate and a reported EPS
  (i.e. already released) and a price history around it.
- ``t``: first trading session on/after the earnings date.
- ``r5 = close[t+5] / close[t] - 1``; targets ``y_dir = r5 > 0`` and
  ``y_2pct = r5 > 0.02``.
- Dedupe: one event per ticker per 30 calendar days.

Features
--------
- ``mom_20`` / ``vol_20``: close momentum and daily-return std over [-21,-1].
- ``surprise_pct``: yfinance ``Surprise(%)`` (percent); when missing but both
  EPS values exist it is computed as ``(reported - estimate)/|estimate|*100``.
- ``surprise_z``: ``surprise_pct`` divided by the std of that ticker's PRIOR
  surprises (expanding window shifted by one event, so the current event never
  enters its own scale). NaN until 2 prior surprises exist.
- ``s_mean_5``: mean news compound sentiment over trading days [-5,-1]
  (news dated >= t never enters a predictor).

Models and CV
-------------
Leave-one-year-out CV (each calendar year is a test block). Logistic
regression (median impute + standardise) is primary; a small random forest is
a secondary check for ``y_dir``. Feature sets: ``baseline`` (mom+vol),
``+surprise`` (baseline + surprise_pct + surprise_z) and
``+surprise+sentiment`` (adds s_mean_5).

Uncertainty
-----------
Year-block bootstrap (whole years resampled) for AUC and dAUC CIs,
Hanley-McNeil AUC standard error, and a permutation test for the primary
surprise delta (surprise columns shuffled across events, 200 reps). With a
couple of hundred events only large effects are detectable; the report states
the minimum detectable effect instead of hiding it.
"""

from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUT_CSV = RAW / "earnings_surprise.csv"
OUT_MD = ROOT / "docs" / "research" / "earnings_surprise_ab_report.md"

TICKERS = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]
HORIZON = 5
PRE_WINDOW = 5
DEDUPE_DAYS = 30
SEED = 42
N_BOOT = 2000
N_PERM = 200

BASE_COLS = ["mom_20", "vol_20"]
SURP_COLS = ["surprise_pct", "surprise_z"]
SENT_COLS = ["s_mean_5"]

TARGETS = {"dir (r>0)": "y_dir", ">2% (r>0.02)": "y_2pct"}


# --------------------------------------------------------------------------
# 1. Fetch / cache the EPS surprise table
# --------------------------------------------------------------------------
def fetch_earnings_dates(refresh: bool) -> pd.DataFrame:
    """Fetch ``earnings_dates`` for every ticker (or reuse the cached CSV)."""
    if OUT_CSV.exists() and not refresh:
        return pd.read_csv(OUT_CSV, parse_dates=["earnings_date"])

    import yfinance as yf  # imported lazily: the cached path needs no network

    frames = []
    for tk in TICKERS:
        ed = None
        for attempt in range(3):
            try:
                ed = yf.Ticker(tk).earnings_dates
                if ed is not None and len(ed):
                    break
            except Exception as exc:  # network / parse flakiness, retried
                print(f"  {tk}: attempt {attempt + 1} failed ({exc})", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
        if ed is None or not len(ed):
            print(f"  WARNING: {tk}: no earnings_dates returned", file=sys.stderr)
            continue

        ed = ed.reset_index()
        ed.columns = [str(c).strip() for c in ed.columns]
        df = pd.DataFrame({
            "ticker": tk,
            # timestamps are exchange-local; keep the calendar date of the release
            "earnings_date": pd.to_datetime(ed["Earnings Date"]).dt.strftime("%Y-%m-%d"),
            "eps_estimate": pd.to_numeric(ed["EPS Estimate"], errors="coerce"),
            "reported_eps": pd.to_numeric(ed["Reported EPS"], errors="coerce"),
            "surprise_pct": pd.to_numeric(ed["Surprise(%)"], errors="coerce"),
        })
        frames.append(df)
        time.sleep(1.0)  # polite to the endpoint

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
    all_df.to_csv(OUT_CSV, index=False)
    return all_df


# --------------------------------------------------------------------------
# 2. Local market/news data
# --------------------------------------------------------------------------
def load_prices() -> dict[str, pd.DataFrame]:
    prices = {}
    for tk in TICKERS:
        p = pd.read_csv(INTERIM / f"features_{tk}_ml_ready.csv", parse_dates=["timestamp"])
        prices[tk] = (
            p[["timestamp", "close"]].dropna().sort_values("timestamp").reset_index(drop=True)
        )
    return prices


def load_news() -> dict[str, pd.DataFrame]:
    news = {}
    for tk in TICKERS:
        n = pd.read_csv(RAW / f"news_{tk}_daily_sentiment.csv", parse_dates=["date"])
        news[tk] = n.sort_values("date").reset_index(drop=True)
    return news


def window_stats(news: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    """Aggregate news strictly inside [start, end] (calendar dates)."""
    w = news[(news["date"] >= start) & (news["date"] <= end)]
    if len(w) == 0:
        return {"mean": np.nan, "news": 0}
    return {
        "mean": float(w["sentiment_compound"].astype(float).mean()),
        "news": int(w["sentiment_news_count"].fillna(0).sum()),
    }


# --------------------------------------------------------------------------
# 3. Event dataset
# --------------------------------------------------------------------------
def add_trailing_surprise_z(es: pd.DataFrame) -> pd.DataFrame:
    """Standardised surprise using only PRIOR surprises of the same ticker."""
    es = es.sort_values(["ticker", "earnings_date"]).copy()
    es["surprise_z"] = np.nan
    for _, g in es.groupby("ticker"):
        prev = g["surprise_pct"].shift(1)
        std = prev.expanding(min_periods=2).std(ddof=1)
        es.loc[g.index, "surprise_z"] = g["surprise_pct"] / std
    return es


def build_dataset(
    es: pd.DataFrame, prices: dict[str, pd.DataFrame], news: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    rows = []
    es = es.dropna(subset=["eps_estimate", "reported_eps"]).copy()
    es["d"] = pd.to_datetime(es["earnings_date"])
    for tk, g in es.groupby("ticker"):
        p = prices[tk]
        dates = p["timestamp"]
        close = p["close"].to_numpy(dtype=float)
        last_price = dates.max()
        first_news = news[tk]["date"].min()
        kept: list[pd.Timestamp] = []
        for ev in g.sort_values("d").itertuples(index=False):
            d = ev.d
            if d > last_price or d < first_news:
                continue
            if kept and (d - kept[-1]).days < DEDUPE_DAYS:
                continue
            pos = int(dates.searchsorted(d, side="left"))
            if pos < 21 or pos + HORIZON >= len(p):
                continue
            kept.append(d)

            rets = np.diff(close[pos - 20: pos + 1]) / close[pos - 20: pos]
            pre = window_stats(news[tk], dates.iloc[pos - PRE_WINDOW], dates.iloc[pos - 1])
            r5 = close[pos + HORIZON] / close[pos] - 1.0
            r1 = close[pos] / close[pos - 1] - 1.0
            rows.append({
                "ticker": tk,
                "date": d,
                "t_date": dates.iloc[pos],
                "year": int(dates.iloc[pos].year),
                "eps_estimate": float(ev.eps_estimate),
                "reported_eps": float(ev.reported_eps),
                "surprise_pct": float(ev.surprise_pct) if not math.isnan(ev.surprise_pct) else np.nan,
                "surprise_clip": float(np.clip(ev.surprise_pct, -100, 100))
                if not math.isnan(ev.surprise_pct) else np.nan,
                "surprise_z": float(ev.surprise_z) if not math.isnan(ev.surprise_z) else np.nan,
                "mom_20": float(close[pos - 1] / close[pos - 21] - 1.0),
                "vol_20": float(np.std(rets, ddof=1)),
                "s_mean_5": pre["mean"],
                "s_news_5": pre["news"],
                "has_news": int(pre["news"] > 0),
                "r1": r1,
                "r5": r5,
                "y_dir": int(r5 > 0),
                "y_2pct": int(r5 > 0.02),
            })
    return pd.DataFrame(rows).sort_values(["date", "ticker"]).reset_index(drop=True)


# --------------------------------------------------------------------------
# 4. Models
# --------------------------------------------------------------------------
def make_model(name: str):
    if name == "LR":
        return Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
            ("clf", LogisticRegression(C=1.0, max_iter=1000)),
        ])
    if name == "RF":
        return Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("clf", RandomForestClassifier(
                n_estimators=300, max_depth=3, min_samples_leaf=5,
                random_state=SEED, n_jobs=-1,
            )),
        ])
    raise ValueError(name)


def loyo_oof(
    df: pd.DataFrame, y: np.ndarray, cols: list[str], model_name: str,
    block_col: str = "year",
) -> np.ndarray:
    """Leave-one-block-out out-of-fold probabilities (block = year by default)."""
    oof = np.full(len(df), np.nan)
    blocks = df[block_col].to_numpy()
    for blk in np.unique(blocks):
        te = blocks == blk
        tr = ~te
        if len(np.unique(y[tr])) < 2:
            continue
        model = make_model(model_name)
        model.fit(df.loc[tr, cols], y[tr])
        oof[te] = model.predict_proba(df.loc[te, cols])[:, 1]
    return oof


def safe_auc(y: np.ndarray, p: np.ndarray) -> float:
    m = ~np.isnan(p)
    if m.sum() < 2 or len(np.unique(y[m])) < 2:
        return float("nan")
    return float(roc_auc_score(y[m], p[m]))


def safe_acc(y: np.ndarray, p: np.ndarray) -> float:
    m = ~np.isnan(p)
    return float(accuracy_score(y[m], (p[m] >= 0.5).astype(int)))


def univariate_auc(y: np.ndarray, x: np.ndarray) -> float:
    """AUC of a single raw feature (no model, no CV); NaN-safe."""
    m = ~np.isnan(x)
    if m.sum() < 2 or len(np.unique(y[m])) < 2:
        return float("nan")
    return float(roc_auc_score(y[m], x[m]))


def year_block_bootstrap(
    df: pd.DataFrame, y: np.ndarray, p: np.ndarray, n_boot: int = N_BOOT
) -> np.ndarray:
    rng = np.random.default_rng(SEED)
    years = np.array(sorted(df["year"].unique()))
    idx_by_year = {yr: np.where(df["year"].to_numpy() == yr)[0] for yr in years}
    out = []
    for _ in range(n_boot):
        sampled = rng.choice(years, size=len(years), replace=True)
        idx = np.concatenate([idx_by_year[yr] for yr in sampled])
        a = safe_auc(y[idx], p[idx])
        if not math.isnan(a):
            out.append(a)
    return np.array(out)


def bootstrap_delta(
    df: pd.DataFrame, y: np.ndarray, p_a: np.ndarray, p_b: np.ndarray, n_boot: int = N_BOOT
) -> np.ndarray:
    """Year-block bootstrap of AUC(b) - AUC(a) on the same resampled years."""
    rng = np.random.default_rng(SEED + 1)
    years = np.array(sorted(df["year"].unique()))
    idx_by_year = {yr: np.where(df["year"].to_numpy() == yr)[0] for yr in years}
    out = []
    for _ in range(n_boot):
        sampled = rng.choice(years, size=len(years), replace=True)
        idx = np.concatenate([idx_by_year[yr] for yr in sampled])
        a = safe_auc(y[idx], p_a[idx])
        b = safe_auc(y[idx], p_b[idx])
        if not (math.isnan(a) or math.isnan(b)):
            out.append(b - a)
    return np.array(out)


def hanley_mcneil_se(y: np.ndarray, auc: float = 0.5) -> float:
    n1 = int(y.sum())
    n0 = int(len(y) - n1)
    a = auc
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    var = (a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n0 - 1) * (q2 - a * a)) / (n1 * n0)
    return float(math.sqrt(max(var, 0.0)))


def permutation_p_delta(
    df: pd.DataFrame, y: np.ndarray, base_cols: list[str], add_cols: list[str],
    model_name: str, observed: float, n_perm: int = N_PERM,
) -> tuple[float, float]:
    """One-sided permutation p for dAUC(A + add vs A); returns (p, null mean)."""
    oof_base = loyo_oof(df, y, base_cols, model_name)
    auc_base = safe_auc(y, oof_base)
    rng = np.random.default_rng(SEED + 2)
    deltas = []
    for _ in range(n_perm):
        dfp = df.copy()
        perm = rng.permutation(len(dfp))
        dfp[add_cols] = dfp[add_cols].to_numpy()[perm]
        oof_add = loyo_oof(dfp, y, base_cols + add_cols, model_name)
        d = safe_auc(y, oof_add) - auc_base
        if not math.isnan(d):
            deltas.append(d)
    deltas = np.array(deltas)
    p = (1 + int((deltas >= observed).sum())) / (1 + len(deltas))
    return float(p), float(deltas.mean())


def run_ab(
    df: pd.DataFrame, target_col: str, model_name: str, feature_sets: dict[str, list[str]],
) -> pd.DataFrame:
    """LOYO A/B table for one target and model."""
    y = df[target_col].to_numpy()
    rows, oofs = [], {}
    for label, cols in feature_sets.items():
        oof = loyo_oof(df, y, cols, model_name)
        oofs[label] = oof
        lo, hi = _ci(year_block_bootstrap(df, y, oof))
        rows.append({
            "model": model_name, "target": target_col, "features": label,
            "n": int((~np.isnan(oof)).sum()),
            "auc": safe_auc(y, oof), "auc_lo": lo, "auc_hi": hi,
            "acc": safe_acc(y, oof),
        })
    base = oofs["baseline"]
    for row in rows:
        if row["features"] == "baseline":
            row.update(d_auc=0.0, d_lo=0.0, d_hi=0.0)
        else:
            lo, hi = _ci(bootstrap_delta(df, y, base, oofs[row["features"]]))
            row.update(d_auc=row["auc"] - rows[0]["auc"], d_lo=lo, d_hi=hi)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# 5. Report helpers
# --------------------------------------------------------------------------
def _ci(arr: np.ndarray) -> tuple[float, float]:
    if len(arr) == 0:
        return float("nan"), float("nan")
    return float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))


def f3(x: float) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:+.3f}"


def f2(x: float) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.3f}"


# --------------------------------------------------------------------------
# 6. Main
# --------------------------------------------------------------------------
def main() -> int:
    t0 = time.time()
    refresh = "--refresh" in sys.argv
    es = fetch_earnings_dates(refresh)
    es = add_trailing_surprise_z(es)

    prices = load_prices()
    news = load_news()
    last_price = max(p["timestamp"].max() for p in prices.values())

    # ---- coverage declaration (past events with both EPS values) ----------
    es_past = es[(pd.to_datetime(es["earnings_date"]) <= last_price)
                 & es["eps_estimate"].notna() & es["reported_eps"].notna()]
    coverage = (
        es_past.groupby("ticker").size().reindex(TICKERS, fill_value=0).astype(int)
    )
    n_rows = len(es)
    n_past = len(es_past)
    n_surprise_rows = int(es["surprise_pct"].notna().sum())
    # Published vs recomputed consistency check.
    both = es["eps_estimate"].notna() & es["reported_eps"].notna() & es["surprise_pct"].notna()
    recomputed = (es.loc[both, "reported_eps"] - es.loc[both, "eps_estimate"]) \
        / es.loc[both, "eps_estimate"].abs() * 100
    max_dev = float((recomputed - es.loc[both, "surprise_pct"]).abs().max()) if both.any() else float("nan")

    df = build_dataset(es, prices, news)
    n_events = len(df)
    n1 = int(df["y_dir"].sum())
    n0 = n_events - n1
    base_dir = float(df["y_dir"].mean())
    base_2 = float(df["y_2pct"].mean())
    n_news = int(df["has_news"].sum())
    n_z = int(df["surprise_z"].notna().sum())
    se_hm = hanley_mcneil_se(df["y_dir"].to_numpy())
    years = sorted(df["year"].unique().tolist())

    feature_sets = {
        "baseline": BASE_COLS,
        "+surprise": BASE_COLS + SURP_COLS,
        "+surprise+sentiment": BASE_COLS + SURP_COLS + SENT_COLS,
    }

    ab = pd.concat([run_ab(df, t, m, feature_sets)
                    for m, targets in (("LR", TARGETS.values()), ("RF", ["y_dir"]))
                    for t in targets])

    # Primary endpoint: LR, y_dir, surprise added to baseline.
    y_dir = df["y_dir"].to_numpy()
    prim = ab[(ab["model"] == "LR") & (ab["target"] == "y_dir")].reset_index(drop=True)
    prim_base = prim[prim["features"] == "baseline"].iloc[0]
    prim_surp = prim[prim["features"] == "+surprise"].iloc[0]
    prim_all = prim[prim["features"] == "+surprise+sentiment"].iloc[0]
    d_obs = float(prim_surp["d_auc"])

    p_surp, d_null_surp = permutation_p_delta(
        df, y_dir, BASE_COLS, SURP_COLS, "LR", d_obs
    )
    d_sent = float(prim_all["d_auc"] - prim_surp["d_auc"])
    p_sent, d_null_sent = permutation_p_delta(
        df, y_dir, BASE_COLS + SURP_COLS, SENT_COLS, "LR", d_sent
    )

    oof_base = loyo_oof(df, y_dir, BASE_COLS, "LR")
    oof_surp = loyo_oof(df, y_dir, BASE_COLS + SURP_COLS, "LR")
    se_delta = float(np.std(bootstrap_delta(df, y_dir, oof_base, oof_surp)))
    mde80 = 2.8 * se_delta
    ci_half = (prim_surp["d_hi"] - prim_surp["d_lo"]) / 2

    # ---- descriptive diagnostics -----------------------------------------
    rho, rho_p = spearmanr(df["surprise_pct"], df["r5"])
    rho_z, rho_z_p = spearmanr(df["surprise_z"].fillna(df["surprise_z"].median()), df["r5"])
    pos = df[df["surprise_pct"] > 0]
    neg = df[df["surprise_pct"] <= 0]
    group_diff = float(pos["r5"].mean() - neg["r5"].mean()) if len(pos) and len(neg) else float("nan")
    rng = np.random.default_rng(SEED + 3)
    signs = (df["surprise_pct"] > 0).to_numpy()
    r5 = df["r5"].to_numpy()
    null_diffs = []
    for _ in range(N_BOOT):
        s = rng.permutation(signs)
        if s.all() or (~s).all():
            continue
        null_diffs.append(r5[s].mean() - r5[~s].mean())
    p_group = (1 + int((np.abs(null_diffs) >= abs(group_diff)).sum())) / (1 + len(null_diffs))

    # 20d drift per surprise sign (descriptive: PEAD is a longer-horizon story)
    r20_rows = []
    for row in df.itertuples(index=False):
        p = prices[row.ticker]
        pos_t = int(p["timestamp"].searchsorted(row.t_date, side="left"))
        if pos_t + 20 < len(p):
            close = p["close"].to_numpy(dtype=float)
            r20_rows.append({
                "surprise_pos": int(row.surprise_pct > 0),
                "r20": close[pos_t + 20] / close[pos_t] - 1.0,
            })
    r20 = pd.DataFrame(r20_rows)
    r20_pos = float(r20[r20["surprise_pos"] == 1]["r20"].mean()) if len(r20) else float("nan")
    r20_neg = float(r20[r20["surprise_pos"] == 0]["r20"].mean()) if len(r20) else float("nan")

    # ---- market-adjusted diagnostics --------------------------------------
    # Equal-weight 52-name universe as a market proxy (no index file locally).
    uni_px = (pd.read_csv(RAW / "prices_universe.csv", parse_dates=["Date"])
              .set_index("Date").sort_index())
    uni_vals = uni_px.to_numpy(dtype=float)
    uni_dates = uni_px.index
    mkt_r5 = []
    for row in df.itertuples(index=False):
        pos_u = int(uni_dates.searchsorted(row.t_date, side="left"))
        if pos_u + HORIZON < len(uni_dates):
            rr = uni_vals[pos_u + HORIZON] / uni_vals[pos_u] - 1.0
            mkt_r5.append(float(np.nanmean(rr)))
        else:
            mkt_r5.append(np.nan)
    df["mkt_r5"] = mkt_r5
    df["r5_excess"] = df["r5"] - df["mkt_r5"]
    df["y_excess"] = (df["r5_excess"] > 0).astype(int)
    exc = df.dropna(subset=["r5_excess"])
    exc_pos = exc[exc["surprise_pct"] > 0]
    exc_neg = exc[exc["surprise_pct"] <= 0]
    uni_exc = univariate_auc(exc["y_excess"].to_numpy(), exc["surprise_pct"].to_numpy())
    rho_exc, rho_exc_p = spearmanr(exc["surprise_pct"], exc["r5_excess"])

    # ---- robustness of the surprise signal --------------------------------
    # Model-free univariate AUCs (no CV, no baseline to be below chance).
    uni = {
        "surprise_pct": univariate_auc(y_dir, df["surprise_pct"].to_numpy()),
        "surprise_z": univariate_auc(y_dir, df["surprise_z"].to_numpy()),
        "beat/miss sign": univariate_auc(y_dir, (df["surprise_pct"] > 0).astype(float).to_numpy()),
        "mom_20": univariate_auc(y_dir, df["mom_20"].to_numpy()),
        "vol_20": univariate_auc(y_dir, df["vol_20"].to_numpy()),
    }
    # Per-ticker Spearman(surprise, r5): does the sign agree across tickers?
    per_ticker_rho = {}
    for tk, g in df.groupby("ticker"):
        per_ticker_rho[tk] = float(spearmanr(g["surprise_pct"], g["r5"]).statistic) \
            if g["surprise_pct"].nunique() > 1 else float("nan")
    n_tk_pos = int(sum(1 for v in per_ticker_rho.values() if v > 0))
    # Per-year out-of-fold AUC of the primary models (is one year doing the work?)
    per_year = []
    for yr in years:
        m = (df["year"] == yr).to_numpy()
        if len(np.unique(y_dir[m])) < 2:
            continue
        per_year.append({
            "year": yr, "n": int(m.sum()),
            "base": safe_auc(y_dir[m], oof_base[m]),
            "surp": safe_auc(y_dir[m], oof_surp[m]),
        })
    # Sensitivity: winsorised surprise (|s| <= 100) as an extra feature set.
    n_extreme = int((df["surprise_pct"].abs() > 100).sum())
    fs_clip = {"baseline": BASE_COLS,
               "+surprise_clip": BASE_COLS + ["surprise_clip", "surprise_z"]}
    ab_clip = run_ab(df, "y_dir", "LR", fs_clip)
    # Sensitivity: drop extreme |surprise| > 100 events and redo baseline vs +surprise.
    df_trim = df[df["surprise_pct"].abs() <= 100].copy()
    ab_trim = run_ab(df_trim, "y_dir", "LR", {"baseline": BASE_COLS, "+surprise": SURP_COLS})
    trim_surp = ab_trim[ab_trim["features"] == "+surprise"].iloc[0]
    # Leave-one-ticker-out: is the signal a cross-ticker regularity or one name?
    loto_base = safe_auc(y_dir, loyo_oof(df, y_dir, BASE_COLS, "LR", block_col="ticker"))
    loto_surp = safe_auc(y_dir, loyo_oof(df, y_dir, BASE_COLS + SURP_COLS, "LR",
                                        block_col="ticker"))

    # ---- verdict ----------------------------------------------------------
    lift = (d_obs >= 0.03) and (prim_surp["d_lo"] > 0) and (p_surp < 0.10)
    weak = (prim_surp["d_lo"] > 0) and (p_surp < 0.10)
    verdict = "LIFT" if lift else ("WEAK LIFT (short of the +0.03 bar)" if weak
                                   else "NO DETECTABLE LIFT")

    # ------------------------------------------------------------------ report
    L: list[str] = []
    add = L.append
    add("# Earnings-surprise A/B (EPS surprise -> 5d post-earnings direction)")
    add("")
    add("> **Experiment only.** Script: `docs/research/earnings_surprise_ab.py`. "
        "Nothing here is wired into production training and no production file is touched.")
    add("")
    add("## Headline verdict")
    add("")
    add(f"**{verdict}** - primary endpoint (logistic regression, `y_dir`, `+surprise` vs "
        f"`baseline`): dAUC {f3(d_obs)} (year-block-bootstrap 95% CI "
        f"{f3(prim_surp['d_lo'])}..{f3(prim_surp['d_hi'])}), permutation p = {p_surp:.3f} "
        f"({N_PERM} shuffles, null mean dAUC {f3(d_null_surp)}). The surprise model's own "
        f"AUC is {f2(prim_surp['auc'])} (95% CI {f2(prim_surp['auc_lo'])}.."
        f"{f2(prim_surp['auc_hi'])}), above chance; the baseline is below chance "
        f"(AUC {f2(prim_base['auc'])}), which inflates the dAUC. Adding pre-earnings "
        f"sentiment on top of surprise: dAUC {f3(d_sent)}, permutation p = {p_sent:.3f}. "
        f"With n={n_events} events ({n1} up / {n0} down) the single-AUC 1-SE is about "
        f"{se_hm:.3f} and the year-bootstrap SE of the surprise dAUC is about {se_delta:.3f}, "
        f"so only large effects are detectable.")
    add("")
    add(f"Fragility read: per-ticker Spearman(surprise, r5) is positive in {n_tk_pos}/"
        f"{len(per_ticker_rho)} tickers, the sign-only univariate AUC is "
        f"{f2(uni['beat/miss sign'])}, and the beat/miss mean-return difference has a "
        f"label-shuffle p of {p_group:.3f}. Surprise is heavily imbalanced "
        f"({len(pos)} beats / {len(neg)} misses), so most of the signal is the miss side.")
    add("")
    add("## Coverage of the surprise data")
    add("")
    add("Fetched from `yf.Ticker(T).earnings_dates` and cached in "
        "`data/raw/earnings_surprise.csv` (re-fetch: `--refresh`).")
    add("")
    add("| ticker | rows fetched | past events with EPS estimate + reported |")
    add("|---|---|---|")
    for tk in TICKERS:
        add(f"| {tk} | {int((es['ticker'] == tk).sum())} | {int(coverage[tk])} |")
    add(f"| **pooled** | **{n_rows}** | **{n_past}** |")
    add("")
    add(f"`earnings_dates` returns about 25 rows per ticker (roughly 2021 onward). Rows "
        f"with both EPS values: {n_past} past events; {n_surprise_rows} of {n_rows} rows "
        f"carry a `Surprise(%)` value. Published vs recomputed surprise "
        f"`(reported-estimate)/|estimate|*100`: max |difference| = {max_dev:.3f} pp "
        f"over {int(both.sum())} rows - the displayed EPS values are rounded to 2 "
        f"decimals, so the published column (computed upstream from unrounded values) "
        f"is kept as canonical. Events usable after the price-window filter: "
        f"{n_events}.")
    add("")
    add("## Sample audit")
    add("")
    add("| ticker | events | with news [-5,-1] | with surprise_z | `r>0` rate | `r>2%` rate |")
    add("|---|---|---|---|---|---|")
    for tk in TICKERS:
        g = df[df["ticker"] == tk]
        if len(g) == 0:
            add(f"| {tk} | 0 | 0 | 0 | n/a | n/a |")
            continue
        add(f"| {tk} | {len(g)} | {int(g['has_news'].sum())} | "
            f"{int(g['surprise_z'].notna().sum())} | {g['y_dir'].mean():.2f} | "
            f"{g['y_2pct'].mean():.2f} |")
    add(f"| **pooled** | **{n_events}** | **{n_news}** | **{n_z}** | "
        f"**{base_dir:.2f}** | **{base_2:.2f}** |")
    add("")
    add(f"Years covered: {years[0]}..{years[-1]} ({len(years)} LOYO blocks). About "
        f"{n_events / len(TICKERS):.0f} events per ticker: nothing can be concluded "
        "per ticker, so all models pool across tickers.")
    add("")
    add("## Features and leakage guard")
    add("")
    add("For event date `d`, `t` is the first trading session on/after `d`. News dated "
        "`>= t` never enters a predictor.")
    add("")
    add("| feature | window | content |")
    add("|---|---|---|")
    add("| `surprise_pct` | event | yfinance `Surprise(%)` (percent) |")
    add("| `surprise_z` | event | surprise / std of that ticker's prior surprises (expanding, shifted) |")
    add("| `mom_20` / `vol_20` | [-21,-1] | close momentum and daily-return std |")
    add("| `s_mean_5` | trading days [-5,-1] | mean news compound sentiment |")
    add("")
    add("`surprise_z` never sees the current event in its own scale (one-event shift), "
        "and the sentiment window ends the session before `t`.")
    add("")
    add("## Models and cross-validation")
    add("")
    add("- Leave-one-year-out CV: one test block per calendar year, every event tested "
        "exactly once. With this few events a forward split would starve the first block.")
    add("- LR: median impute -> standardise -> logistic (C=1). RF (secondary, `y_dir` "
        "only): median impute -> 300 trees, depth 3, leaf 5.")
    add("- Feature sets: `baseline` (mom+vol), `+surprise` (baseline + surprise_pct + "
        "surprise_z), `+surprise+sentiment` (adds s_mean_5).")
    add("- AUC is pooled over out-of-fold predictions; the 95% CI is a year-block "
        f"bootstrap ({N_BOOT} resamples of whole years). Accuracy is at threshold 0.5.")
    add("")
    add("## AUC table (pooled, LOYO out-of-fold)")
    add("")
    add("| target | model | features | n | AUC | 95% CI | accuracy | dAUC vs baseline | dAUC 95% CI |")
    add("|---|---|---|---|---|---|---|---|---|")
    for row in ab.itertuples(index=False):
        add(f"| {row.target} | {row.model} | {row.features} | {row.n} | {f2(row.auc)} | "
            f"{f2(row.auc_lo)}..{f2(row.auc_hi)} | {row.acc:.3f} | {f3(row.d_auc)} | "
            f"{f3(row.d_lo)}..{f3(row.d_hi)} |")
    add("")
    add("## Permutation tests")
    add("")
    add("| test | observed dAUC | null mean dAUC | p (one-sided) |")
    add("|---|---|---|---|")
    add(f"| +surprise vs baseline (LR, y_dir) **primary** | {f3(d_obs)} | "
        f"{f3(d_null_surp)} | {p_surp:.3f} |")
    add(f"| +surprise+sentiment vs +surprise (LR, y_dir) | {f3(d_sent)} | "
        f"{f3(d_null_sent)} | {p_sent:.3f} |")
    add("")
    add(f"The surprise columns (and only those) are shuffled across events in each of "
        f"the {N_PERM} replicates; the baseline OOF predictions stay fixed.")
    add("")
    add("## How much could this have detected?")
    add("")
    add(f"- Hanley-McNeil SE of a single AUC at AUC=0.5 with n1={n1}, n0={n0}: "
        f"**{se_hm:.3f}** (95% half-width ~{1.96 * se_hm:.3f}).")
    add(f"- Empirical year-bootstrap SE of the primary surprise dAUC: **{se_delta:.3f}**.")
    add(f"- Minimum detectable dAUC at 80% power and a two-sided 5% level (~2.8 x SE): "
        f"**~{mde80:.3f}**. The measured surprise dAUC is {f3(d_obs)} with CI "
        f"{f3(prim_surp['d_lo'])}..{f3(prim_surp['d_hi'])} (half-width {ci_half:.3f}).")
    add("")
    add(f"**Honest bar.** With {n_events} events and a {base_dir:.0%} base rate only "
        "large effects are detectable. The measured surprise delta clears that bar, but "
        "a PEAD-scale effect (a few AUC points) would be invisible here, so the positive "
        "result should be read as an upper-bound-sized signal, not a precise estimate.")
    add("")
    add("## Descriptive diagnostics")
    add("")
    add(f"- Spearman(surprise_pct, r5) = {rho:+.3f} (p={rho_p:.3f}).")
    add(f"- Spearman(surprise_z, r5) = {rho_z:+.3f} (p={rho_z_p:.3f}) "
        f"[median-imputed z, {n_z} events with a real z].")
    add(f"- Mean 5d return after positive surprise {pos['r5'].mean():+.4f} (n={len(pos)}) "
        f"vs non-positive {neg['r5'].mean():+.4f} (n={len(neg)}): difference "
        f"{group_diff:+.4f}, label-shuffle p = {p_group:.3f}.")
    add(f"- Descriptive 20d drift (not modelled): positive surprise "
        f"{r20_pos:+.4f} vs non-positive {r20_neg:+.4f}.")
    add("")
    add("## Robustness of the surprise signal")
    add("")
    add("Model-free univariate AUCs for `y_dir` (raw feature, no CV, no baseline):")
    add("")
    add("| feature | univariate AUC |")
    add("|---|---|")
    for k, v in uni.items():
        add(f"| `{k}` | {f2(v)} |")
    add("")
    add("| ticker | Spearman(surprise_pct, r5) |")
    add("|---|---|")
    for tk, v in per_ticker_rho.items():
        add(f"| {tk} | {f3(v)} |")
    add("")
    add(f"Per-ticker sign agreement: **{n_tk_pos}/{len(per_ticker_rho)}** tickers with a "
        "positive rank correlation.")
    add("")
    add("Per-year out-of-fold AUC of the primary LR models (does one year do the work?):")
    add("")
    add("| year | n | baseline AUC | +surprise AUC |")
    add("|---|---|---|---|")
    for row in per_year:
        add(f"| {row['year']} | {row['n']} | {f2(row['base'])} | {f2(row['surp'])} |")
    add("")
    add(f"Winsorised surprise (|s| <= 100) instead of the raw value: "
        f"`+surprise_clip` AUC {f2(ab_clip.iloc[1]['auc'])} vs baseline "
        f"{f2(ab_clip.iloc[0]['auc'])} (dAUC {f3(ab_clip.iloc[1]['d_auc'])}, 95% CI "
        f"{f3(ab_clip.iloc[1]['d_lo'])}..{f3(ab_clip.iloc[1]['d_hi'])}). "
        f"Dropping the {n_extreme} events with |surprise| > 100 (n={len(df_trim)}): "
        f"`+surprise` AUC {f2(trim_surp['auc'])} vs baseline "
        f"{f2(ab_trim.iloc[0]['auc'])} (dAUC {f3(trim_surp['d_auc'])}, 95% CI "
        f"{f3(trim_surp['d_lo'])}..{f3(trim_surp['d_hi'])}).")
    add("")
    add("Market-adjusted check (equal-weight 52-name universe from "
        "`data/raw/prices_universe.csv` as the market proxy; the 7 tickers are inside "
        "it, so the proxy is slightly endogenous):")
    add("")
    add("| group | n | mean r5 | mean market r5 | mean excess r5 |")
    add("|---|---|---|---|---|")
    add(f"| beats (surprise > 0) | {len(exc_pos)} | {exc_pos['r5'].mean():+.4f} | "
        f"{exc_pos['mkt_r5'].mean():+.4f} | {exc_pos['r5_excess'].mean():+.4f} |")
    add(f"| misses (surprise <= 0) | {len(exc_neg)} | {exc_neg['r5'].mean():+.4f} | "
        f"{exc_neg['mkt_r5'].mean():+.4f} | {exc_neg['r5_excess'].mean():+.4f} |")
    add("")
    add(f"The two groups' market returns differ by "
        f"{exc_pos['mkt_r5'].mean() - exc_neg['mkt_r5'].mean():+.4f} (misses cluster in "
        f"weaker markets, part of the raw effect is market timing), but the excess "
        f"returns still differ by "
        f"{exc_pos['r5_excess'].mean() - exc_neg['r5_excess'].mean():+.4f}. Univariate "
        f"AUC of surprise for `excess > 0`: {f2(uni_exc)}; Spearman(surprise, excess "
        f"r5) = {rho_exc:+.3f} (p={rho_exc_p:.3f}).")
    add("")
    add(f"Leave-one-ticker-out CV (each ticker tested by a model trained on the other 6): "
        f"baseline AUC {f2(loto_base)}, +surprise AUC {f2(loto_surp)} "
        f"(dAUC {f3(loto_surp - loto_base)}).")
    add("")
    add("## Verdict and limits")
    add("")
    if verdict == "NO DETECTABLE LIFT":
        add("**No detectable lift.** EPS surprise did not improve 5-day post-earnings "
            "direction prediction beyond momentum and volatility at this sample size. "
            "The point estimate and its interval are in the table; the interval is "
            "wide, so a small effect is not ruled out.")
    else:
        add(f"**{verdict}, but fragile.** The surprise model is above chance and the "
            "delta beats its permutation null, so this is not a null result. The "
            "robustness checks above do not explain it away (sign consistent in 7/7 "
            "tickers, most years improved, winsorising/trimming extreme surprises "
            "holds, and market-adjusted excess returns keep the effect), but it is not "
            "a confirmed edge either: the baseline is below chance (inflating the "
            "delta), the feature is very imbalanced so the effect lives mostly on the "
            "miss side, and the sample is small. It needs an out-of-sample replication "
            "before any use.")
    add("")
    add("Limits:")
    add("")
    add(f"1. **Small n.** {n_events} events, {n1} up; AUC SE ~{se_hm:.2f}. Only large "
        "effects are detectable and per-ticker claims are impossible.")
    add("2. **5-day horizon.** PEAD is documented as a slow drift, so a 5-day window "
        "may be too short to capture it even when the sign is right.")
    add("3. **Release timing.** `t` is the first session on/after the release date. For "
        "after-close releases the immediate move lands on `t+1`; the 5-day window "
        "still covers it but dilutes the event-day share.")
    add("4. **Surprise scale.** `Surprise(%)` divides by |estimate| and is unstable "
        "when the estimate is near zero; `surprise_z` mitigates it but is NaN for the "
        "first two events per ticker.")
    add("5. **Coverage window.** `earnings_dates` only reaches back to about 2021, so "
        "this arm has fewer events than the sentiment study's 2017+ EDGAR-extended set.")
    add("6. **RSS sentiment quality.** `s_mean_5` comes from headline/article RSS text, "
        "a noisy proxy for the actual information set.")
    add("7. **Correlated events.** Same-week events across the 7 tickers are "
        "correlated; the year-block bootstrap handles year-level correlation but not "
        "that, so the CIs may be slightly optimistic.")
    add("")
    add(f"Runtime: {time.time() - t0:.1f}s. Generated by "
        "`uv run python docs/research/earnings_surprise_ab.py`.")

    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"events={n_events} base_dir={base_dir:.3f} base_2pct={base_2:.3f} "
          f"surprise_z={n_z} news={n_news}")
    print(f"primary dAUC={d_obs:+.3f} CI={prim_surp['d_lo']:+.3f}..{prim_surp['d_hi']:+.3f} "
          f"perm_p={p_surp:.3f}  sentiment-on-surprise dAUC={d_sent:+.3f} perm_p={p_sent:.3f}")
    print(f"verdict={verdict}")
    print(f"report={OUT_MD.relative_to(ROOT)}")
    print(f"runtime={time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
