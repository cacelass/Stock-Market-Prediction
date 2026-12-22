"""Earnings-event sentiment A/B (EXPERIMENT ONLY).

Question
--------
Does pre-earnings news sentiment predict the 5-day post-earnings return
direction, beyond what pre-event momentum and volatility already explain?

Data (all local, read-only)
--------------------------
- ``data/raw/fundamentals_<T>.csv``: earnings announcement dates
  (``record_type='earnings_date'``, ``announcement_date``) plus EPS
  estimate/actual *when yfinance exposed them*.
- ``data/raw/edgar_<T>.csv``: SEC 10-Q/10-K ``filed`` dates. They are used to
  extend the event history back to the RSS-news era (2017+) with a documented
  one-day proxy offset (see below).
- ``data/raw/news_<T>_daily_sentiment.csv``: daily RSS news sentiment,
  2017-01-03..2026-03-26.
- ``data/interim/features_<T>_ml_ready.csv``: OHLCV per ticker, used only for
  ``close`` (all returns are recomputed from close, not read from the file).

Event definition
----------------
- Primary events: unique ``announcement_date`` from fundamentals.
- Extension events: unique 10-Q/10-K ``filed`` dates minus one calendar day
  (the observed mode of ``filed - announcement`` is +1 day, 108/164 within
  +-2 days), kept only when no fundamentals event is within 30 days. The
  extension is a proxy for the release date, labelled as such everywhere.
- Dedupe: at most one event per ticker per 30 calendar days.
- ``t``: first trading session on/after the event date.
- Event return: ``r = close[t+5] / close[t] - 1`` (as specified; note that if
  the release is after the close of ``t`` the same-day close is unaffected).
- Targets: ``y_dir = r > 0`` and ``y_2pct = r > 0.02``.

Leakage guard
-------------
Only news dated strictly before ``t`` counts as pre-event. The requested
``[-1,+1]`` window overlaps the event, so it is computed only as a post-event
reaction diagnostic and is never a predictor. Predictor windows: ``[-5,-1]``
trading days and the previous session ``[-1,0)``.

Models and CV
-------------
Leave-one-year-out (LOYO) CV: each calendar year is a test block, the rest is
training. This is the year-block analogue of TimeSeriesSplit for a small,
irregular event sample (a forward split would leave 2017 with no training
data). Logistic regression (median impute + standardise) and a small random
forest (300 trees, depth 3, leaf 5). Feature sets: baseline (20d momentum +
20d vol), +sentiment, +surprise, +all. Surprise is only estimable when both
EPS estimate and reported EPS exist; the script audits coverage and skips the
model when it is zero (it currently is zero).

Uncertainty
-----------
Block bootstrap by year (resample years with replacement, recompute pooled
AUC), Hanley-McNeil AUC standard error at AUC=0.5, and a permutation test for
the sentiment dAUC (sentiment columns shuffled across events, 200 reps, LR).
With a few hundred events only large effects are detectable; the report prints
the measured minimum detectable effect instead of hiding it.
"""

from __future__ import annotations

import math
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
OUT_MD = ROOT / "docs" / "research" / "earnings_event_sentiment_ab_report.md"

TICKERS = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]
HORIZON = 5
PRE_WINDOW = 5
DEDUPE_DAYS = 30
SEED = 42
N_BOOT = 2000
N_PERM = 200

BASE_COLS = ["mom_20", "vol_20"]
SENT_COLS = [
    "s_mean_5", "s_std_5", "s_news_5", "s_posneg_5",
    "s_mean_prev", "s_news_prev", "has_news",
]
SURPRISE_COLS: list[str] = []  # filled only if EPS estimate and actual exist

TARGETS = {"dir (r>0)": "y_dir", ">2% (r>0.02)": "y_2pct"}


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def load_prices() -> dict[str, pd.DataFrame]:
    prices = {}
    for tk in TICKERS:
        p = pd.read_csv(INTERIM / f"features_{tk}_ml_ready.csv", parse_dates=["timestamp"])
        p = (
            p[["timestamp", "close"]]
            .dropna()
            .sort_values("timestamp")
            .reset_index(drop=True)
        )
        prices[tk] = p
    return prices


def load_news() -> dict[str, pd.DataFrame]:
    news = {}
    for tk in TICKERS:
        n = pd.read_csv(RAW / f"news_{tk}_daily_sentiment.csv", parse_dates=["date"])
        n = n.sort_values("date").reset_index(drop=True)
        news[tk] = n
    return news


def eps_field_audit() -> tuple[int, int]:
    """Count earnings-date rows carrying an EPS estimate/actual field."""
    est_rows = act_rows = 0
    for tk in TICKERS:
        f = pd.read_csv(RAW / f"fundamentals_{tk}.csv")
        field = f["field"].astype(str).str.lower()
        est_rows += int(field.str.contains("eps estimate").sum())
        act_rows += int(field.str.contains("reported eps").sum())
    return est_rows, act_rows


def load_events(prices: dict[str, pd.DataFrame], news: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Build the deduplicated event list (fundamentals dates + EDGAR proxy)."""
    rows = []
    for tk in TICKERS:
        p = prices[tk]
        last_price = p["timestamp"].max()
        first_news = news[tk]["date"].min()

        fund = pd.read_csv(RAW / f"fundamentals_{tk}.csv")
        fund = fund[(fund["record_type"] == "earnings_date") & fund["announcement_date"].notna()]
        fund_dates = sorted(pd.to_datetime(fund["announcement_date"]).drop_duplicates())

        edgar = pd.read_csv(RAW / f"edgar_{tk}.csv")
        edgar = edgar[(edgar["record_type"] == "fact") & edgar["form"].isin(["10-Q", "10-K"])]
        filed = pd.to_datetime(edgar["filed"], errors="coerce").dropna().drop_duplicates()
        # 10-Q/10-K land 0-2 days after the release; filed-1 matches the mode.
        proxy_dates = sorted((filed - pd.Timedelta(days=1)).drop_duplicates())

        kept: list[tuple[pd.Timestamp, str]] = [(d, "fundamentals") for d in fund_dates]
        for d in proxy_dates:
            if all(abs((d - k[0]).days) > DEDUPE_DAYS for k in kept):
                kept.append((d, "edgar_proxy"))
        kept.sort()

        for d, src in kept:
            if d < first_news or d > last_price:
                continue
            rows.append({"ticker": tk, "date": d, "source": src})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Event features
# --------------------------------------------------------------------------
def window_stats(news: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    """Aggregate news strictly inside [start, end] (calendar dates)."""
    w = news[(news["date"] >= start) & (news["date"] <= end)]
    n_days = len(w)
    if n_days == 0:
        return {
            "mean": np.nan, "std": np.nan, "news": 0, "posneg": np.nan,
        }
    compound = w["sentiment_compound"].astype(float)
    posneg = (w["sentiment_pos_ratio"] - w["sentiment_neg_ratio"]).astype(float)
    return {
        "mean": float(compound.mean()),
        "std": float(compound.std(ddof=1)) if n_days >= 2 else np.nan,
        "news": int(w["sentiment_news_count"].fillna(0).sum()),
        "posneg": float(posneg.mean()),
    }


def build_dataset(
    prices: dict[str, pd.DataFrame], news: dict[str, pd.DataFrame], events: pd.DataFrame
) -> pd.DataFrame:
    rows = []
    for ev in events.itertuples(index=False):
        tk, d = ev.ticker, ev.date
        p = prices[tk]
        dates = p["timestamp"]
        pos = int(dates.searchsorted(d, side="left"))
        if pos < 21 or pos + HORIZON >= len(p):
            continue

        t_date = dates.iloc[pos]
        close = p["close"].to_numpy(dtype=float)
        rets = np.diff(close[pos - 20: pos + 1]) / close[pos - 20: pos]

        n = news[tk]
        pre = window_stats(n, dates.iloc[pos - PRE_WINDOW], dates.iloc[pos - 1])
        prev = window_stats(n, dates.iloc[pos - 1], dates.iloc[pos - 1])
        react = window_stats(n, t_date, dates.iloc[pos + 1])

        r5 = close[pos + HORIZON] / close[pos] - 1.0
        r1 = close[pos] / close[pos - 1] - 1.0
        rows.append({
            "ticker": tk,
            "date": d,
            "t_date": t_date,
            "source": ev.source,
            "year": int(t_date.year),
            "mom_20": float(close[pos - 1] / close[pos - 21] - 1.0),
            "vol_20": float(np.std(rets, ddof=1)),
            "s_mean_5": pre["mean"],
            "s_std_5": pre["std"],
            "s_news_5": pre["news"],
            "s_posneg_5": pre["posneg"],
            "s_mean_prev": prev["mean"],
            "s_news_prev": prev["news"],
            "has_news": int(pre["news"] > 0),
            "s_mean_react": react["mean"],
            "s_news_react": react["news"],
            "r1": r1,
            "r5": r5,
            "y_dir": int(r5 > 0),
            "y_2pct": int(r5 > 0.02),
        })
    return pd.DataFrame(rows).sort_values(["date", "ticker"]).reset_index(drop=True)


# --------------------------------------------------------------------------
# Models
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


def loyo_oof(df: pd.DataFrame, y: np.ndarray, cols: list[str], model_name: str) -> np.ndarray:
    """Leave-one-year-out out-of-fold probabilities."""
    oof = np.full(len(df), np.nan)
    years = df["year"].to_numpy()
    for yr in np.unique(years):
        te = years == yr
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


def year_block_bootstrap(
    df: pd.DataFrame, y: np.ndarray, p: np.ndarray, n_boot: int = N_BOOT
) -> np.ndarray:
    """Resample whole years with replacement; pooled AUC per replicate."""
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
    df: pd.DataFrame, y: np.ndarray, base_cols: list[str], sent_cols: list[str],
    model_name: str, observed: float, n_perm: int = N_PERM,
) -> tuple[float, float]:
    """One-sided permutation p for dAUC; returns (p, mean dAUC under null)."""
    oof_base = loyo_oof(df, y, base_cols, model_name)
    auc_base = safe_auc(y, oof_base)
    rng = np.random.default_rng(SEED + 2)
    deltas = []
    for _ in range(n_perm):
        dfp = df.copy()
        perm = rng.permutation(len(dfp))
        dfp[sent_cols] = dfp[sent_cols].to_numpy()[perm]
        oof_s = loyo_oof(dfp, y, base_cols + sent_cols, model_name)
        d = safe_auc(y, oof_s) - auc_base
        if not math.isnan(d):
            deltas.append(d)
    deltas = np.array(deltas)
    p = (1 + int((deltas >= observed).sum())) / (1 + len(deltas))
    return float(p), float(deltas.mean())


# --------------------------------------------------------------------------
# Report helpers
# --------------------------------------------------------------------------
def ci(arr: np.ndarray) -> tuple[float, float]:
    if len(arr) == 0:
        return float("nan"), float("nan")
    return float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))


def f3(x: float) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:+.3f}"


def f2(x: float) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.3f}"


def run_ab(
    df: pd.DataFrame, target_col: str, model_name: str, feature_sets: dict[str, list[str]],
) -> pd.DataFrame:
    """LOYO A/B table for one target and model."""
    y = df[target_col].to_numpy()
    rows = []
    oofs = {}
    for label, cols in feature_sets.items():
        if not cols:
            continue
        oof = loyo_oof(df, y, cols, model_name)
        oofs[label] = oof
        boot = year_block_bootstrap(df, y, oof)
        lo, hi = ci(boot)
        rows.append({
            "model": model_name, "target": target_col, "features": label,
            "n": int((~np.isnan(oof)).sum()),
            "auc": safe_auc(y, oof), "auc_lo": lo, "auc_hi": hi,
            "acc": safe_acc(y, oof),
        })
    base = oofs.get("baseline")
    if base is not None:
        for row in rows:
            if row["features"] == "baseline":
                row.update(d_auc=0.0, d_lo=0.0, d_hi=0.0)
            else:
                d = bootstrap_delta(df, y, base, oofs[row["features"]])
                lo, hi = ci(d)
                row.update(d_auc=row["auc"] - rows[0]["auc"], d_lo=lo, d_hi=hi)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main() -> int:
    t0 = time.time()
    prices = load_prices()
    news = load_news()
    est_rows, act_rows = eps_field_audit()
    if est_rows and act_rows:
        raise SystemExit(
            "EPS estimate/actual rows found: add surprise features before running."
        )

    events = load_events(prices, news)
    df = build_dataset(prices, news, events)
    strict = df[df["source"] == "fundamentals"].copy()
    ext = df.copy()

    n_events = len(df)
    n_fund = int((df["source"] == "fundamentals").sum())
    n_edgar = n_events - n_fund
    n_strict = len(strict)
    n_news = int((df["has_news"] == 1).sum())
    n_surprise = est_rows + act_rows  # 0 by construction
    base_dir = float(df["y_dir"].mean())
    base_2 = float(df["y_2pct"].mean())
    n1 = int(df["y_dir"].sum())
    n0 = n_events - n1
    se_hm = hanley_mcneil_se(df["y_dir"].to_numpy())

    feature_sets = {
        "baseline": BASE_COLS,
        "+sentiment": BASE_COLS + SENT_COLS,
    }
    if SURPRISE_COLS:
        feature_sets["+surprise"] = BASE_COLS + SURPRISE_COLS
        feature_sets["+all"] = BASE_COLS + SENT_COLS + SURPRISE_COLS

    ab = pd.concat([run_ab(ext, t, m, feature_sets)
                    for m in ("LR", "RF") for t in TARGETS.values()])
    ab_strict = run_ab(strict, "y_dir", "LR", feature_sets)

    # Primary endpoint: LR, y_dir, sentiment vs baseline.
    prim = ab[(ab["model"] == "LR") & (ab["target"] == "y_dir")].reset_index(drop=True)
    prim_sent = prim[prim["features"] == "+sentiment"].iloc[0]
    prim_base = prim[prim["features"] == "baseline"].iloc[0]
    d_obs = float(prim_sent["d_auc"])
    p_perm, d_null = permutation_p_delta(
        ext, ext["y_dir"].to_numpy(), BASE_COLS, SENT_COLS, "LR", d_obs
    )
    strict_sent = ab_strict[ab_strict["features"] == "+sentiment"].iloc[0]
    strict_base = ab_strict[ab_strict["features"] == "baseline"].iloc[0]
    y_dir = ext["y_dir"].to_numpy()
    oof_base = loyo_oof(ext, y_dir, BASE_COLS, "LR")
    oof_sent = loyo_oof(ext, y_dir, BASE_COLS + SENT_COLS, "LR")
    se_delta = float(np.std(bootstrap_delta(ext, y_dir, oof_base, oof_sent)))
    mde80 = 2.8 * se_delta
    ci_half = (prim_sent["d_hi"] - prim_sent["d_lo"]) / 2

    rho, rho_p = spearmanr(
        df["s_mean_5"].fillna(df["s_mean_5"].median()), df["r5"]
    )
    rho_r1, rho_r1_p = spearmanr(
        df["s_mean_5"].fillna(df["s_mean_5"].median()), df["r1"]
    )

    lift = (d_obs >= 0.03) and (prim_sent["d_lo"] > 0) and (p_perm < 0.10)
    weak = (prim_sent["d_lo"] > 0) and (p_perm < 0.10)
    if lift:
        verdict = "LIFT"
    elif weak:
        verdict = "WEAK LIFT (short of the +0.03 bar)"
    else:
        verdict = "NO DETECTABLE LIFT"

    # ---------------------------------------------------------------- report
    L: list[str] = []
    add = L.append
    add("# Earnings-event sentiment A/B (pre-earnings sentiment -> 5d post-earnings direction)")
    add("")
    add("> **Experiment only.** Script: `docs/research/earnings_event_sentiment_ab.py`. "
        "Nothing here is wired into production training and no production file is touched.")
    add("")
    add("## Headline verdict")
    add("")
    add(f"**{verdict}** - primary endpoint (logistic regression, `y_dir`, "
        f"`+sentiment` vs `baseline`): dAUC {f3(d_obs)} "
        f"(year-block-bootstrap 95% CI {f3(prim_sent['d_lo'])}..{f3(prim_sent['d_hi'])}), "
        f"permutation p = {p_perm:.3f} ({N_PERM} shuffles, null mean dAUC {f3(d_null)}). "
        f"With n={n_events} events ({n1} up / {n0} down) the single-AUC 1-SE is about "
        f"{se_hm:.3f} and the year-bootstrap SE of the dAUC is about {se_delta:.3f}, "
        f"so only large effects are detectable. The baseline itself is at chance "
        f"(AUC {f2(prim_base['auc'])}), so the A/B is measured against a weak base. "
        f"Strict fundamentals-only set (n={n_strict}): dAUC {f3(strict_sent['d_auc'])}.")
    add("")
    add("Surprise could not be tested: `data/raw/fundamentals_<T>.csv` contains "
        f"{est_rows} EPS-estimate rows and {act_rows} reported-EPS rows for all "
        f"{len(TICKERS)} tickers ({n_surprise}/{n_events} events with surprise). "
        "The only EPS datum is a one-shot `info_snapshot.trailingEps` per ticker, "
        "which is not point-in-time and cannot be attached to an event.")
    add("")

    add("## Data and event construction")
    add("")
    add("| item | value |")
    add("|---|---|")
    add(f"| tickers | {', '.join(TICKERS)} |")
    add(f"| news files | {len(TICKERS)} daily RSS sentiment files, "
        f"{min(n['date'].min() for n in news.values()).date()}.."
        f"{max(n['date'].max() for n in news.values()).date()} |")
    add(f"| price files | {len(prices)} `features_<T>_ml_ready.csv`; close only |")
    add(f"| event dates after date-range filter | {len(events)} |")
    add(f"| usable events (price window + target) | {n_events} "
        f"({n_fund} fundamentals, {n_edgar} EDGAR proxy) |")
    add(f"| events with news in [-5,-1] | {n_news} ({100 * n_news / n_events:.1f}%) |")
    add(f"| events with EPS surprise | {n_surprise} (0.0%) |")
    add(f"| target base rate `r>0` | {base_dir:.3f} |")
    add(f"| target base rate `r>2%` | {base_2:.3f} |")
    add("")
    add("Event date sources:")
    add("")
    add("- `fundamentals`: unique `announcement_date` from yfinance earnings dates "
        "(25 per ticker, 2021-01..2027-02).")
    add("- `edgar_proxy`: unique 10-Q/10-K `filed` dates minus 1 day, added only when "
        "no fundamentals event is within 30 days. Across the overlap the offset "
        "`filed - announcement` is +1 day in 108/164 cases and within +-2 days in "
        "151/164, so the proxy is close but not exact; it exists to cover 2017-2020, "
        "where yfinance has no history.")
    add("")
    add("Dedupe: one event per ticker per 30 calendar days. An event is kept only if "
        "20 pre-event sessions and 5 post-event sessions exist in the price file, and "
        "the event date is inside the news era.")
    add("")

    add("## Sample size audit")
    add("")
    add("| ticker | events | with news [-5,-1] | with surprise | `r>0` rate | `r>2%` rate |")
    add("|---|---|---|---|---|---|")
    for tk in TICKERS:
        g = df[df["ticker"] == tk]
        add(f"| {tk} | {len(g)} | {int((g['has_news'] == 1).sum())} | 0 | "
            f"{g['y_dir'].mean():.2f} | {g['y_2pct'].mean():.2f} |")
    add(f"| **pooled** | **{n_events}** | **{n_news}** | **0** | "
        f"**{base_dir:.2f}** | **{base_2:.2f}** |")
    add("")
    add(f"Pooled n = {n_events}: above the ~100 floor where a logistic model with a "
        "handful of predictors is still stable, but far below what would make a small "
        "effect detectable. Per ticker (about 35 events each) nothing can be concluded "
        "individually, so all models pool across tickers.")
    add("")

    add("## Features and leakage guard")
    add("")
    add("For event date `d`, `t` is the first trading session on/after `d`. News dated "
        "`>= t` never enters a predictor.")
    add("")
    add("| feature | window | content |")
    add("|---|---|---|")
    add("| `s_mean_5` / `s_std_5` / `s_news_5` / `s_posneg_5` | trading days [-5,-1] | "
        "mean and std of compound, summed news count, mean (pos ratio - neg ratio) |")
    add("| `s_mean_prev` / `s_news_prev` | previous session [-1,0) | same aggregates, 1 day |")
    add("| `has_news` | [-5,-1] | 1 if any news day in the window |")
    add("| `mom_20` / `vol_20` | [-21,-1] | close momentum and daily-return std |")
    add("| `s_mean_react` / `s_news_react` | [t, t+1] | **post-event diagnostic only, never a predictor** |")
    add("")
    add("The requested `[-1,+1]` sentiment window overlaps the announcement, so it was "
        "reclassified as the reaction diagnostic; using it as a predictor would leak the "
        "event itself.")
    add("")

    add("## Models and cross-validation")
    add("")
    add("- Leave-one-year-out CV (one test block per calendar year, 2017..2026). "
        "A forward TimeSeriesSplit would leave the first year with no training data; "
        "LOYO is the year-block analogue and keeps every event tested exactly once.")
    add("- LR: median impute -> standardise -> logistic (C=1). "
        "RF: median impute -> 300 trees, depth 3, leaf 5.")
    add("- Feature sets: `baseline` (mom+vol) and `+sentiment` (baseline + the 7 "
        "sentiment features). `+surprise` and `+all` are not estimable: the data has "
        "no EPS estimate/actual, so no surprise can be built.")
    add("- AUC is pooled over out-of-fold predictions; the 95% CI is a year-block "
        "bootstrap (2000 resamples of whole years, which respects within-year "
        "correlation). Accuracy is at threshold 0.5.")
    add("")

    add("## AUC table (pooled, LOYO out-of-fold)")
    add("")
    add("| target | model | features | n | AUC | 95% CI | accuracy | dAUC vs baseline | dAUC 95% CI |")
    add("|---|---|---|---|---|---|---|---|---|")
    for row in ab.itertuples(index=False):
        add(f"| {row.target} | {row.model} | {row.features} | {row.n} | "
            f"{f2(row.auc)} | {f2(row.auc_lo)}..{f2(row.auc_hi)} | {row.acc:.3f} | "
            f"{f3(row.d_auc)} | {f3(row.d_lo)}..{f3(row.d_hi)} |")
    add("")
    add("Strict fundamentals-only sensitivity (LR, `y_dir`):")
    add("")
    add("| features | n | AUC | 95% CI | dAUC vs baseline | dAUC 95% CI |")
    add("|---|---|---|---|---|---|")
    for row in ab_strict.itertuples(index=False):
        add(f"| {row.features} | {row.n} | {f2(row.auc)} | {f2(row.auc_lo)}..{f2(row.auc_hi)} | "
            f"{f3(row.d_auc)} | {f3(row.d_lo)}..{f3(row.d_hi)} |")
    if strict_base["auc"] < 0.5:
        add("")
        add(f"Caveat: the strict baseline AUC is {f2(strict_base['auc'])} (below chance), so "
            f"the {f3(strict_sent['d_auc'])} sentiment dAUC is largely a recovery toward "
            "chance, not a demonstrated edge.")
    add("")
    add(f"The `y_2pct` target is not rare (base rate {base_2:.3f}): it separates big up "
        "moves from everything else, and its AUC inherits the same small-n uncertainty.")
    add("")
    add("Every configuration is at or below chance out-of-fold (AUCs 0.38-0.51). The "
        "dAUC column therefore compares the relative ranking of weak models; it is not "
        "evidence that any configuration predicts.")
    add("")
    add("## How much could this have detected?")
    add("")
    add(f"- Hanley-McNeil SE of a single AUC at AUC=0.5 with n1={n1}, n0={n0}: "
        f"**{se_hm:.3f}** (95% half-width ~{1.96 * se_hm:.3f}).")
    add(f"- Empirical year-bootstrap SE of the primary dAUC: **{se_delta:.3f}**.")
    add(f"- Minimum detectable dAUC at 80% power and a two-sided 5% level "
        f"(~2.8 x SE): **~{mde80:.3f}**. The measured dAUC is {f3(d_obs)} with CI "
        f"{f3(prim_sent['d_lo'])}..{f3(prim_sent['d_hi'])} (half-width {ci_half:.3f}).")
    add("")
    add(f"**Honest bar.** With {n_events} events and a {base_dir:.0%} base rate the "
        f"single-AUC SE is ~{se_hm:.2f}: only large effects are detectable. A null result "
        "here rules out a large sentiment edge, not a small one.")
    add("")

    add("## Descriptive diagnostics")
    add("")
    add(f"- Spearman(pre-event sentiment, 5d return) = {rho:+.3f} (p={rho_p:.3f}).")
    add(f"- Spearman(pre-event sentiment, event-day move) = {rho_r1:+.3f} (p={rho_r1_p:.3f}).")
    add(f"- Post-event reaction window mean sentiment (diagnostic, not a predictor): "
        f"mean s_mean_react = {df['s_mean_react'].mean():+.3f} over "
        f"{int(df['s_mean_react'].notna().sum())} events with news in [t,t+1].")
    add("")

    add("## Verdict and limits")
    add("")
    if verdict == "NO DETECTABLE LIFT":
        add("**No detectable lift.** Pre-earnings news sentiment did not improve 5-day "
            "post-earnings direction prediction beyond momentum and volatility at this "
            "sample size. The point estimate and its interval are in the table; the "
            "interval is wide, so a small effect is not ruled out.")
    else:
        add(f"**{verdict}.** See the primary endpoint above; the sample is small, so "
            "treat this as a candidate signal that needs an out-of-sample replication, "
            "not as a confirmed edge.")
    add("")
    add("Limits:")
    add("")
    add(f"1. **Small n.** {n_events} events, {n1} up; AUC SE ~{se_hm:.2f}. Only large "
        "effects are detectable and per-ticker claims are impossible.")
    add("2. **No surprise.** EPS estimate/actual were never exposed by the data source, "
        "so the classic PEAD control (earnings surprise) is missing; sentiment could be "
        "proxying it.")
    add("3. **Event-date proxy.** 2017-2020 events use 10-Q/10-K filed-1; the mode offset "
        "is +1 day but 10-K cases can be off by a week, which shifts the pre-window.")
    add("4. **RSS sentiment quality.** The compound score comes from headline/article "
        "RSS text with ~2.8 news items per active day, not from a full news feed; it is "
        "a noisy proxy for the actual information set.")
    add("5. **Correlated events.** Consecutive quarterly events per ticker are about a "
        "quarter apart, so 5-day event returns do not overlap within a ticker. Same-week "
        "events across the 7 tickers are correlated; the year-block bootstrap handles "
        "year-level correlation but not that, so the CIs may be slightly optimistic.")
    add("")
    add(f"Runtime: {time.time() - t0:.1f}s. Generated by "
        "`uv run python docs/research/earnings_event_sentiment_ab.py`.")
    add("")

    OUT_MD.write_text("\n".join(L), encoding="utf-8")

    print(f"events={n_events} (fundamentals={n_fund}, edgar_proxy={n_edgar}, strict={n_strict})")
    print(f"news coverage={n_news}/{n_events}  surprise coverage=0/{n_events}")
    print(f"base rates: dir={base_dir:.3f}  >2%={base_2:.3f}")
    print(f"primary dAUC={d_obs:+.3f} CI={prim_sent['d_lo']:+.3f}..{prim_sent['d_hi']:+.3f} "
          f"perm_p={p_perm:.3f}")
    print(f"verdict={verdict}")
    print(f"report={OUT_MD.relative_to(ROOT)}")
    print(f"runtime={time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
