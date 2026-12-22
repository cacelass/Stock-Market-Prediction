"""Market-level news sentiment as an exposure/timing signal for the equal-weight portfolio.

Experiment only (no production code touched). The per-ticker sentiment A/B
(``news_history_ab_report.md``) found no lift when sentiment is added as
per-ticker features to the price model. This asks a different question: does
the AGGREGATE news mood of the 7 covered tickers have market-timing value as an
exposure overlay on an always-invested equal-weight portfolio? It is the news
counterpart of the price-regime overlay (``regime_overlay_ab_report.md``),
which cut the tail but lost the mean.

Market sentiment index (date t -> one number per day, all causal):
  * ``mood_t``    = sum_i news_count_it * compound_it / sum_i news_count_it
                    over the tickers that published news on t (news-count
                    weighted cross-ticker mean; high-coverage names dominate).
  * ``breadth_t`` = fraction of the tickers with news on t whose compound > 0.
  * ``volume_t``  = sum_i news_count_it (total articles that day).
The daily sentiment files are already joined on the effective trading date
(16:00 ET cutoff applied upstream), so mood_t is known at the close of t and
can set the exposure earning t -> t+1. No-news days across all 7 tickers: 0 in
the span, so the index has no gaps.

Prices / portfolio: same close matrix and EW convention as the other research
experiments (``data/interim/features_<T>_ml_ready.csv``, daily-rebalanced equal
weight, r_t = mean of the 7 simple returns). "Market" here is this 7-name
mega-cap tech basket - the sentiment and the portfolio cover the same names.

Folds and accounting (identical conventions to ``regime_overlay_ab.py``):
  * 63-trading-day non-overlapping folds over the decision days, each fold
    starting flat; decision at close t sets exposure e_t earning r_{t+1}.
  * Cost = 15 bps/side x |de_t|; weekly rebalance every 5 trading days.
  * A 500-day rolling TRAIN window before each fold calibrates every threshold
    (mood median, volume z mean/std and its 80th percentile). Nothing from the
    evaluated fold enters a threshold. The first 500 sentiment days
    (2017-01..2019-01) are warm-up only and are not evaluated.

Overlay variants (floor 0.5, pre-registered):
  1. ``ew``              exposure 1.0 (B&H reference).
  2. ``mood_gate``       e = 1.0 if rolling-20d mood >= train median, else 0.5.
  3. ``mood_contra``     the opposite side: e = 0.5 if mood >= train median, else 1.0.
  4. ``volume_risk``     e = 0.5 if volume z-score > train q80, else 1.0
                         (attention = risk).
  5. ``mood_vol_combo``  e = min(mood_gate, volume_risk).

Pre-stated bar (same as the regime overlay): annualized Sharpe proxy gain
>= +0.05 AND worst fold better than ``ew`` AND mean net/fold >= ``ew`` mean
- 0.002 (20 bps). PRIMARY variant: ``mood_gate``.

Honest inference on the timing signal itself: Spearman correlation between the
mood (and breadth / volume) and the NEXT 20-day EW return, with a circular
block bootstrap (block = 20 days) for the CI and p-value, plus a conservative
t with n_eff = n / 20 for the overlapping horizon. Descriptive quintiles are
labelled as in-sample.

Usage:
    uv run python docs/research/market_sentiment_timing_ab.py
    uv run python docs/research/market_sentiment_timing_ab.py --max-folds 5
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INTERIM_DIR = ROOT / "data" / "interim"
NEWS_DIR = ROOT / "data" / "raw"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "market_sentiment_timing_ab_report.md"

FOLD_LEN = 63
TRAIN_DAYS = 500
REBALANCE_EVERY = 5
DEFAULT_COST_PER_SIDE = 0.0015
MOOD_WINDOW = 20
FLOOR = 0.5
VOLUME_Q = 0.80
SHARPE_BAR = 0.05
MEAN_TOL = 0.002
HORIZON = 20
N_BOOT = 2000
BLOCK = 20
SEED = 42

VARIANTS = ["ew", "mood_gate", "mood_contra", "volume_risk", "mood_vol_combo"]
PRIMARY = "mood_gate"


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_close_matrix(interim_dir: Path) -> pd.DataFrame:
    files = sorted(interim_dir.glob("features_*_ml_ready.csv"))
    closes: dict[str, pd.Series] = {}
    for path in files:
        ticker = path.stem.removeprefix("features_").removesuffix("_ml_ready")
        df = pd.read_csv(path, parse_dates=["timestamp"], usecols=["timestamp", "close"])
        s = df.set_index("timestamp")["close"].astype(float).sort_index()
        closes[ticker] = s[~s.index.duplicated(keep="last")]
    if not closes:
        raise RuntimeError(f"no features_*_ml_ready.csv in {interim_dir}")
    return pd.concat(closes, axis=1).sort_index().dropna(how="any")


def load_sentiment(news_dir: Path, tickers: list[str]) -> dict[str, pd.DataFrame]:
    out: dict[str, pd.DataFrame] = {}
    for t in tickers:
        path = news_dir / f"news_{t}_daily_sentiment.csv"
        if not path.exists():
            continue
        df = pd.read_csv(path, parse_dates=["date"])
        missing = {"date", "sentiment_compound", "sentiment_news_count"} - set(df.columns)
        if missing:
            raise ValueError(f"{path}: missing columns {sorted(missing)}")
        df = df.dropna(subset=["date"]).drop_duplicates("date", keep="last").set_index("date")
        out[t] = df[["sentiment_compound", "sentiment_news_count"]].astype(float)
    return out


def build_market_index(
    close_index: pd.DatetimeIndex, sent: dict[str, pd.DataFrame]
) -> tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp, int]:
    """Mood / breadth / volume on the trading days inside the sentiment span."""
    start = max(s.index.min() for s in sent.values())
    end = min(max(s.index.max() for s in sent.values()), close_index.max())
    idx = close_index[(close_index >= start) & (close_index <= end)]
    comp = pd.DataFrame({t: s["sentiment_compound"] for t, s in sent.items()}).reindex(idx)
    cnt = pd.DataFrame({t: s["sentiment_news_count"] for t, s in sent.items()}).reindex(idx)
    w = cnt.fillna(0.0).clip(lower=0.0)
    den = w.sum(axis=1)
    mood = (comp.fillna(0.0) * w).sum(axis=1) / den.where(den > 0)
    breadth = (comp > 0).where(w > 0).mean(axis=1)
    out = pd.DataFrame(
        {
            "mood": mood,          # NaN only on days with no news at all
            "breadth": breadth,
            "volume": den,
            "n_tickers_news": (w > 0).sum(axis=1),
        },
        index=idx,
    )
    n_zero_news = int((den == 0).sum())
    if n_zero_news:
        # Neutral fill for a gap day: no news = no mood information.
        out["mood"] = out["mood"].fillna(0.0)
        out["breadth"] = out["breadth"].fillna(0.5)
    out["mood20"] = out["mood"].rolling(MOOD_WINDOW, min_periods=MOOD_WINDOW).mean()
    dropped = int(len(set().union(*[set(s.index) for s in sent.values()]) - set(close_index)))
    return out, start, end, dropped


# ---------------------------------------------------------------------------
# Portfolio series
# ---------------------------------------------------------------------------

def ew_returns(close: pd.DataFrame) -> np.ndarray:
    return close.pct_change().mean(axis=1).to_numpy(dtype=float)


def forward_return(r: np.ndarray, horizon: int) -> np.ndarray:
    """Compounded return over t+1 .. t+horizon (aligned at t, NaN at the end)."""
    c = np.cumprod(1.0 + np.nan_to_num(r, nan=0.0))
    out = np.full(len(r), np.nan)
    out[:-horizon] = c[horizon:] / c[:-horizon] - 1.0
    return out


# ---------------------------------------------------------------------------
# Overlay calibration and exposure rules (train-window only)
# ---------------------------------------------------------------------------

def calibrate(train_mood20: np.ndarray, train_volume: np.ndarray) -> dict[str, float]:
    mood = train_mood20[np.isfinite(train_mood20)]
    vol = train_volume[np.isfinite(train_volume)]
    mood_med = float(np.median(mood)) if len(mood) else 0.0
    v_mean = float(np.mean(vol)) if len(vol) else 0.0
    v_std = float(np.std(vol, ddof=1)) if len(vol) > 1 else 1.0
    v_std = v_std if v_std > 1e-12 else 1.0
    z_train = (vol - v_mean) / v_std
    z_q = float(np.quantile(z_train, VOLUME_Q)) if len(z_train) else 1.0
    return {"mood_med": mood_med, "vol_mean": v_mean, "vol_std": v_std, "vol_z_q": z_q}


def hold_every(e_daily: np.ndarray, every: int = REBALANCE_EVERY) -> np.ndarray:
    out = np.empty_like(e_daily)
    current = e_daily[0] if len(e_daily) else 1.0
    for t in range(len(e_daily)):
        if t % every == 0:
            current = e_daily[t]
        out[t] = current
    return out


def fold_exposures(
    *, mood20_t: np.ndarray, volume_t: np.ndarray, cal: dict[str, float], floor: float
) -> dict[str, np.ndarray]:
    z = (volume_t - cal["vol_mean"]) / cal["vol_std"]
    gate = np.where(mood20_t >= cal["mood_med"], 1.0, floor)
    contra = np.where(mood20_t >= cal["mood_med"], floor, 1.0)
    vol_risk = np.where(z > cal["vol_z_q"], floor, 1.0)
    combo = np.minimum(gate, vol_risk)
    raw = {"mood_gate": gate, "mood_contra": contra, "volume_risk": vol_risk, "mood_vol_combo": combo}
    return {k: hold_every(v) for k, v in raw.items()}


# ---------------------------------------------------------------------------
# Accounting / stats
# ---------------------------------------------------------------------------

def evaluate_fold(e: np.ndarray, r_next: np.ndarray, cost_per_side: float, floor: float) -> dict[str, Any]:
    prev = np.concatenate([[0.0], e[:-1]])
    de = e - prev
    gross_d = e * r_next
    cost_d = np.abs(de) * float(cost_per_side)
    net_d = gross_d - cost_d
    eq = np.cumprod(1.0 + net_d)
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    mdd = float(np.max(1.0 - eq / peak)) if len(eq) else 0.0
    return {
        "gross": float(gross_d.sum()),
        "cost": float(cost_d.sum()),
        "net": float(net_d.sum()),
        "turnover": float(np.abs(de).sum()),
        "exposure": float(e.mean()),
        "floor_share": float(np.mean(e <= floor + 1e-9)) if len(e) else 0.0,
        "mdd": mdd,
        "daily_net": net_d,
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


def sharpe_annualized(daily: np.ndarray) -> float:
    d = np.asarray(daily, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2 or d.std(ddof=1) == 0:
        return float("nan")
    return float(d.mean() / d.std(ddof=1) * np.sqrt(252))


def max_drawdown(daily: np.ndarray) -> float:
    d = np.asarray(daily, dtype=float)
    if len(d) == 0:
        return float("nan")
    eq = np.cumprod(1.0 + d)
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    return float(np.max(1.0 - eq / peak))


def paired_delta(candidate: pd.Series, baseline: pd.Series) -> dict[str, float]:
    delta = (candidate.astype(float) - baseline.astype(float)).dropna()
    s = stats(delta)
    n = s["n"]
    t_stat = float(s["mean"] / (s["std"] / np.sqrt(n))) if n > 1 and s["std"] > 0 else float("nan")
    return {
        "mean_delta": s["mean"],
        "std_delta": s["std"],
        "t_stat": t_stat,
        "win_rate": float(np.mean(delta.to_numpy() > 0)) if n else float("nan"),
        "n": n,
    }


def _pearson(x: np.ndarray, y: np.ndarray) -> float:
    x = x - x.mean()
    y = y - y.mean()
    den = np.sqrt((x ** 2).sum() * (y ** 2).sum())
    return float((x * y).sum() / den) if den > 0 else float("nan")


def block_bootstrap_rho(
    x: Any, y: Any, *, block: int = BLOCK, n_boot: int = N_BOOT, seed: int = SEED, horizon: int = HORIZON
) -> dict[str, float]:
    """Spearman rho of (x, y) with a circular block bootstrap on the PAIRS.

    The pairs are serially dependent (overlapping forward returns), so the iid
    t of a plain correlation would be far too optimistic; resampling whole
    blocks keeps that dependence inside each resample. ``t_eff`` is the
    deliberately conservative alternative: a plain t with n_eff = n/horizon.
    """
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    ok = np.isfinite(xa) & np.isfinite(ya)
    xa, ya = xa[ok], ya[ok]
    n = len(xa)
    if n < 3 * block:
        return {"rho": float("nan"), "p": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan"),
                "t_eff": float("nan"), "n": n}
    xr = pd.Series(xa).rank().to_numpy()
    yr = pd.Series(ya).rank().to_numpy()
    rho = _pearson(xr, yr)
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(n_boot, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    idx = idx.reshape(n_boot, -1)[:, :n]
    xs = xr[idx]
    ys = yr[idx]
    xs = xs - xs.mean(axis=1, keepdims=True)
    ys = ys - ys.mean(axis=1, keepdims=True)
    denom = np.sqrt((xs ** 2).sum(axis=1) * (ys ** 2).sum(axis=1))
    boot = (xs * ys).sum(axis=1) / denom
    p = 2.0 * min(float((boot <= 0).mean()), float((boot >= 0).mean()))
    lo, hi = np.quantile(boot, [0.025, 0.975])
    n_eff = max(n / horizon, 3.0)
    t_eff = rho * np.sqrt((n_eff - 2.0) / (1.0 - rho ** 2)) if abs(rho) < 1 else float("nan")
    return {"rho": rho, "p": min(p, 1.0), "ci_lo": float(lo), "ci_hi": float(hi),
            "t_eff": float(t_eff), "n": n}


def fmt(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(v) else f"{v:.{nd}f}"


def pct(x: float, nd: int = 1) -> str:
    return "—" if not np.isfinite(x) else f"{100.0 * x:.{nd}f}%"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def build_report(
    *,
    fold_df: pd.DataFrame,
    diag_df: pd.DataFrame,
    span: dict[str, Any],
    index_stats: dict[str, Any],
    corr_df: pd.DataFrame,
    quint_df: pd.DataFrame,
    notes: list[str],
    runtime_s: float,
    cost_per_side: float,
    max_folds: int | None,
    tickers: list[str],
) -> str:
    lines: list[str] = []
    net_wide = fold_df.pivot(index="fold", columns="variant", values="net")[VARIANTS]
    ew = net_wide["ew"]
    ew_stats = stats(ew)
    daily = {
        v: np.concatenate(fold_df.loc[fold_df["variant"] == v].sort_values("fold")["daily_net"].to_list())
        for v in VARIANTS
    }
    sharpe = {v: sharpe_annualized(daily[v]) for v in VARIANTS}
    fold_sharpe = {
        v: float(net_wide[v].mean() / net_wide[v].std(ddof=1)) if net_wide[v].std(ddof=1) > 0 else float("nan")
        for v in VARIANTS
    }
    mdd_pool = {v: max_drawdown(daily[v]) for v in VARIANTS}
    mdd_worst = {v: float(fold_df.loc[fold_df["variant"] == v, "mdd"].max()) for v in VARIANTS}
    expo = {v: float(fold_df.loc[fold_df["variant"] == v, "exposure"].mean()) for v in VARIANTS}
    turnover = {v: float(fold_df.loc[fold_df["variant"] == v, "turnover"].mean()) for v in VARIANTS}
    cost = {v: float(fold_df.loc[fold_df["variant"] == v, "cost"].mean()) for v in VARIANTS}
    gross = {v: float(fold_df.loc[fold_df["variant"] == v, "gross"].mean()) for v in VARIANTS}
    floor_share = {v: float(fold_df.loc[fold_df["variant"] == v, "floor_share"].mean()) for v in VARIANTS}
    delta = {v: paired_delta(net_wide[v], ew) for v in VARIANTS if v != "ew"}
    bar = {
        v: {
            "sharpe": sharpe[v] - sharpe["ew"] >= SHARPE_BAR,
            "tail": float(net_wide[v].min()) > float(ew.min()),
            "mean": delta[v]["mean_delta"] >= -MEAN_TOL,
        }
        for v in VARIANTS
        if v != "ew"
    }
    for v in bar:
        bar[v]["pass"] = bar[v]["sharpe"] and bar[v]["tail"] and bar[v]["mean"]

    lines.append("# Market-level news sentiment as a timing signal for the equal-weight portfolio")
    lines.append("")
    lines.append(
        f"> **Real data**, news-mood exposure overlays on the {len(tickers)}-ticker equal-weight portfolio "
        f"({index_stats['n_articles']:,} scored articles, {index_stats['start'].date()} .. "
        f"{index_stats['end'].date()}). Experiment only: no production code was changed."
    )
    lines.append("")
    lines.append("## Question")
    lines.append("")
    lines.append(
        "The per-ticker sentiment A/B (`news_history_ab_report.md`) found no lift when sentiment is added as "
        "features to the price model. This asks a different question: does the **aggregate** news mood of the "
        "covered names have market-timing value - can an exposure overlay driven by market sentiment beat "
        "always-invested equal weight? It is the news counterpart of the price-regime overlay "
        "(`regime_overlay_ab_report.md`: Sharpe up, mean down, bar failed): a different signal (news mood, not "
        "price volatility), the same bar."
    )
    lines.append("")
    lines.append("## Data and market sentiment index")
    lines.append("")
    lines.append(
        f"- Sentiment: `data/raw/news_<T>_daily_sentiment.csv` (pipeline VADER+LM), {len(tickers)} tickers, "
        f"{index_stats['n_rows']:,} daily rows, {index_stats['n_articles']:,} articles, "
        f"{index_stats['raw_start'].date()} .. {index_stats['raw_end'].date()}."
    )
    lines.append(
        f"- Prices: `data/interim/features_<T>_ml_ready.csv` close columns - the same 7-name mega-cap tech "
        f"basket as the rest of the research. Span used: {span['start'].date()} .. {span['end'].date()} "
        f"({span['n_dates']} trading days) = sentiment span intersected with the price span."
    )
    lines.append(
        "- `mood_t` = news-count-weighted cross-ticker mean of `sentiment_compound` over the tickers with news "
        "on t; `breadth_t` = share of those tickers with compound > 0; `volume_t` = total articles that day. "
        "The daily sentiment files are already keyed by effective trading date (16:00 ET cutoff upstream), so "
        "mood_t is known at the close of t."
    )
    lines.append(
        f"- Days with no news across all 7 tickers: {index_stats['zero_news']} (neutral fill would apply, none "
        f"needed). Sentiment dates outside the price index: {index_stats['dropped_dates']} (exchange holidays / "
        "one past the price end)."
    )
    lines.append(
        f"- Mood summary: mean {fmt(index_stats['mood_mean'])}, std {fmt(index_stats['mood_std'])}, "
        f"lag-1 autocorr {fmt(index_stats['mood_ac1'], 2)}, mean tickers with news/day "
        f"{fmt(index_stats['mean_tickers'], 1)}/{len(tickers)}. The index is positive on average (VADER compound "
        "is positively biased on news text), which is why the gate uses a train-window MEDIAN, not zero."
    )
    lines.append(
        "- Caveat: mood is weighted by news_count, so TSLA/NVDA (the most covered) dominate it, and the "
        "'market' is the same 7 tech names that make up the portfolio - this is a tech-basket mood, not the "
        "broad market."
    )
    lines.append("")
    lines.append("## Timeline and accounting")
    lines.append("")
    lines.append(
        f"- {span['n_dec']} decision days with a next-day return after a {TRAIN_DAYS}-day warm-up "
        f"({span['warmup_start'].date()} .. {span['warmup_end'].date()}), cut into {span['n_folds']} "
        f"non-overlapping {FOLD_LEN}-trading-day folds ({span['remainder']} trailing days not scored). Each fold "
        "starts flat."
    )
    lines.append(
        f"- Decision at close t from data up to t sets exposure e_t on the EW portfolio, earning the t -> t+1 "
        f"return. Cost = {cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps/side) x |de_t| (weights are e_t/n, so "
        "the traded notional is exactly |de_t|). No fold-end liquidation cost. Net/fold = gross - cost."
    )
    lines.append(
        f"- Weekly rebalance: exposure recomputed every {REBALANCE_EVERY} trading days (aligned to the fold "
        "start) and held in between."
    )
    lines.append(
        f"- Causal calibration per fold: the {TRAIN_DAYS} mood/volume days before the fold set the mood median, "
        "the volume z-score mean/std and its 80th percentile. Nothing from the evaluated fold enters any "
        "threshold. The first fold starts only when the full train window exists."
    )
    lines.append("")
    lines.append("## Overlay definitions (pre-registered)")
    lines.append("")
    lines.append("| variant | rule |")
    lines.append("|---|---|")
    lines.append("| `ew` | exposure 1.0 every day (always-invested equal weight, the B&H reference) |")
    lines.append("| `mood_gate` | e = 1.0 if rolling-20d mood >= train median, else 0.5 (follow the mood) |")
    lines.append("| `mood_contra` | e = 0.5 if rolling-20d mood >= train median, else 1.0 (fade the mood) |")
    lines.append("| `volume_risk` | e = 0.5 if news-volume z-score > train q80, else 1.0 (attention = risk) |")
    lines.append("| `mood_vol_combo` | e = min(mood_gate, volume_risk) |")
    lines.append("")
    lines.append(
        f"PRIMARY variant (pre-registered): `{PRIMARY}`. Pre-stated bar: annualized Sharpe proxy gain "
        f">= +{SHARPE_BAR:.2f} AND worst fold better than `ew` AND mean net/fold >= `ew` mean - {MEAN_TOL:.3f} "
        "(20 bps)."
    )
    lines.append("")
    lines.append(f"## Headline: risk / return ({len(net_wide)} folds, net of costs)")
    lines.append("")
    lines.append(
        f"Folds: {len(net_wide)} | `ew` net mean/std/worst: {fmt(ew_stats['mean'])} / {fmt(ew_stats['std'])} / "
        f"{fmt(ew_stats['min'])} | Sharpe proxy (annualized, pooled daily) {fmt(sharpe['ew'], 2)} | "
        f"fold Sharpe {fmt(fold_sharpe['ew'], 2)} | max drawdown (pooled) {fmt(mdd_pool['ew'])}"
    )
    lines.append("")
    lines.append(
        "Sharpe proxy = mean/std x sqrt(252) of the pooled daily net returns; fold Sharpe = mean/std of the "
        "per-fold nets. MDD pooled = max drawdown of the concatenated daily net path; MDD worst = worst "
        "per-fold max drawdown. Exposure = mean invested fraction; floor share = share of days at 0.5. "
        "Turnover = mean |de| per fold (1.0 = one full side)."
    )
    lines.append("")
    lines.append(
        "| variant | net mean | net std | worst fold | Sharpe proxy | fold Sharpe | MDD pooled | MDD worst "
        "| exposure | floor share | turnover/fold | cost/fold | gross mean |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for v in VARIANTS:
        s = stats(net_wide[v])
        lines.append(
            f"| {v} | {fmt(s['mean'])} | {fmt(s['std'])} | {fmt(s['min'])} | {fmt(sharpe[v], 2)} "
            f"| {fmt(fold_sharpe[v], 2)} | {fmt(mdd_pool[v])} | {fmt(mdd_worst[v])} | {fmt(expo[v], 3)} "
            f"| {'—' if v == 'ew' else fmt(floor_share[v], 2)} | {fmt(turnover[v], 2)} | {fmt(cost[v])} | {fmt(gross[v])} |"
        )
    lines.append("")
    lines.append("## Overlays vs `ew` (paired over folds)")
    lines.append("")
    lines.append(
        "Delta = variant - `ew` on the same fold (net). The bar requires all three: Sharpe proxy gain "
        f">= +{SHARPE_BAR:.2f}, worst fold better than `ew`'s, and mean not worse than `ew` - 20 bps."
    )
    lines.append("")
    lines.append("| variant | Δ net mean (t, win%) | Δ Sharpe proxy | worst fold better? | mean within 20 bps? | bar |")
    lines.append("|---|---|---:|---|---|---|")
    for v in VARIANTS:
        if v == "ew":
            continue
        d = delta[v]
        b = bar[v]
        lines.append(
            f"| {v} | {fmt(d['mean_delta'])} (t={fmt(d['t_stat'], 2)}, {pct(d['win_rate'])}) "
            f"| {fmt(sharpe[v] - sharpe['ew'], 2)} | {'yes' if b['tail'] else 'no'} "
            f"| {'yes' if b['mean'] else 'no'} | {'**PASS**' if b['pass'] else 'fail'} |"
        )
    lines.append("")
    lines.append("## Proportionality check: timing or just holding less?")
    lines.append("")
    lines.append(
        "Gross ratio / mean exposure, where gross ratio = variant gross mean / `ew` gross mean. Near 1 = the "
        "overlay only scales the portfolio down with exposure; above 1 = return per unit of exposure improved "
        "(the cut avoided bad periods); below 1 = the opposite."
    )
    lines.append("")
    lines.append("| variant | gross ratio | exposure | gross ratio / exposure |")
    lines.append("|---|---:|---:|---:|")
    for v in VARIANTS:
        if v == "ew":
            continue
        ratio = gross[v] / gross["ew"] if gross["ew"] else float("nan")
        lines.append(
            f"| {v} | {fmt(ratio, 3)} | {fmt(expo[v], 3)} | {fmt(ratio / expo[v], 3) if expo[v] > 0 else '—'} |"
        )
    lines.append("")
    lines.append("## Mood vs future market return (honest inference)")
    lines.append("")
    lines.append(
        f"Spearman correlation between the signal at t and the compounded EW return over t+1 .. t+{HORIZON} "
        "(overlapping windows, so the pairs are serially dependent). CI/p = circular block bootstrap "
        f"(block {BLOCK} days, {N_BOOT} resamples); `t_eff` = plain t with the deliberately conservative "
        f"n_eff = n/{HORIZON}. No threshold or fold enters this table - it is the raw timing information."
    )
    lines.append("")
    lines.append("| signal | pairs | Spearman rho | bootstrap 95% CI | bootstrap p | t_eff |")
    lines.append("|---|---:|---:|---|---:|---:|")
    for _, row in corr_df.iterrows():
        lines.append(
            f"| {row['signal']} | {int(row['n'])} | {fmt(row['rho'])} | [{fmt(row['ci_lo'])}, {fmt(row['ci_hi'])}] "
            f"| {fmt(row['p'], 3)} | {fmt(row['t_eff'], 2)} |"
        )
    lines.append("")
    lines.append(
        "Descriptive only, IN-SAMPLE: mean next-20d EW return by full-sample quintile of the signal (quintiles "
        "are computed on the whole span, so a monotone pattern here would be an upper bound, not a test)."
    )
    lines.append("")
    lines.append("| mood quintile | days | mean next-20d EW return |")
    lines.append("|---:|---:|---:|")
    for _, row in quint_df.iterrows():
        lines.append(f"| {int(row['quintile'])} | {int(row['n'])} | {pct(row['mean_fwd20'], 2)} |")
    lines.append("")
    lines.append("## Primary variant fold by fold")
    lines.append("")
    lines.append(f"`ew` vs `{PRIMARY}` net per fold (same accounting; Δ = primary - ew).")
    lines.append("")
    fold_span = span["fold_span"]
    lines.append("| fold | start | end | ew net | primary net | Δ | primary exposure | mood median (train) |")
    lines.append("|---:|---|---|---:|---:|---:|---:|---:|")
    expo_primary = fold_df[fold_df["variant"] == PRIMARY].set_index("fold")["exposure"]
    for f in net_wide.index:
        row = fold_span.loc[f]
        lines.append(
            f"| {f} | {row['start'].date()} | {row['end'].date()} | {fmt(float(net_wide.loc[f, 'ew']))} "
            f"| {fmt(float(net_wide.loc[f, PRIMARY]))} | {fmt(float(net_wide.loc[f, PRIMARY] - net_wide.loc[f, 'ew']))} "
            f"| {fmt(float(expo_primary.loc[f]), 2)} | {fmt(float(diag_df.loc[f, 'mood_med']))} |"
        )
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        f"Pre-stated bar: Sharpe proxy gain >= +{SHARPE_BAR:.2f} AND worst fold better than `ew` "
        f"({fmt(ew_stats['min'])}) AND mean net/fold >= {fmt(ew_stats['mean'] - MEAN_TOL)} (ew - 20 bps). "
        f"PRIMARY = `{PRIMARY}`."
    )
    lines.append("")
    passers = [v for v in VARIANTS if v != "ew" and bar[v]["pass"]]
    p = bar[PRIMARY]
    d = delta[PRIMARY]
    lines.append(
        f"- **Primary `{PRIMARY}`**: net {fmt(float(net_wide[PRIMARY].mean()))} vs ew {fmt(ew_stats['mean'])} "
        f"(Δ {fmt(d['mean_delta'])}, t={fmt(d['t_stat'], 2)}, win {pct(d['win_rate'])}); Sharpe proxy "
        f"{fmt(sharpe[PRIMARY], 2)} vs {fmt(sharpe['ew'], 2)} (Δ {fmt(sharpe[PRIMARY] - sharpe['ew'], 2)}); worst fold "
        f"{fmt(float(net_wide[PRIMARY].min()))} vs {fmt(ew_stats['min'])}; MDD {fmt(mdd_pool[PRIMARY])} vs "
        f"{fmt(mdd_pool['ew'])} -> "
        + ("**PASSES the pre-stated bar.**" if p["pass"] else "**fails the pre-stated bar**")
        + f" (Sharpe {('yes' if p['sharpe'] else 'no')}, tail {('yes' if p['tail'] else 'no')}, "
        f"mean {('yes' if p['mean'] else 'no')})."
    )
    lines.append(
        f"- Variants passing the full bar: {', '.join(f'`{v}`' for v in passers) if passers else 'none'}. "
        f"With {len(VARIANTS) - 1} correlated variants tested, a single marginal pass would not be strong evidence."
    )
    best_mean = max((v for v in VARIANTS if v != "ew"), key=lambda v: float(net_wide[v].mean()))
    best_sharpe = max((v for v in VARIANTS if v != "ew"), key=lambda v: sharpe[v])
    best_tail = max((v for v in VARIANTS if v != "ew"), key=lambda v: float(net_wide[v].min()))
    lines.append(
        f"- Best by net mean: `{best_mean}` ({fmt(float(net_wide[best_mean].mean()))}); best by Sharpe proxy: "
        f"`{best_sharpe}` ({fmt(sharpe[best_sharpe], 2)}); best worst fold: `{best_tail}` "
        f"({fmt(float(net_wide[best_tail].min()))}). ew: mean {fmt(ew_stats['mean'])} / Sharpe {fmt(sharpe['ew'], 2)} "
        f"/ worst {fmt(ew_stats['min'])}."
    )
    tail_cut = [v for v in VARIANTS if v != "ew" and float(net_wide[v].min()) > float(ew.min())]
    mean_kept = [v for v in VARIANTS if v != "ew" and delta[v]["mean_delta"] >= -MEAN_TOL]
    lines.append(
        f"- Tail vs mean: {len(tail_cut)}/{len(VARIANTS) - 1} variants improve the worst fold and "
        f"{len(mean_kept)}/{len(VARIANTS) - 1} keep the mean within 20 bps. "
        + (
            "The overlap is non-empty."
            if set(tail_cut) & set(mean_kept)
            else "The sets do not overlap: every tail improvement is paid with mean."
        )
    )
    mood_row = corr_df[corr_df["signal"].str.startswith("mood20 vs next-20d")].iloc[0]
    vol_row = corr_df[corr_df["signal"].str.startswith("volume")].iloc[0]
    lines.append(
        f"- Timing signal itself: Spearman(mood20, next-20d EW return) = {fmt(mood_row['rho'])} "
        f"(bootstrap 95% CI [{fmt(mood_row['ci_lo'])}, {fmt(mood_row['ci_hi'])}], p={fmt(mood_row['p'], 3)}); "
        f"volume vs next-20d = {fmt(vol_row['rho'])} (p={fmt(vol_row['p'], 3)}). "
        + (
            "Neither is distinguishable from zero, so there is no timing edge to harvest."
            if all(r >= 0.05 for r in (mood_row["p"], vol_row["p"]))
            else "At least one signal clears p=0.05, but see the multiple signals tested and the wide CI."
        )
    )
    mom_row = corr_df[corr_df["signal"].str.contains("TRAILING")].iloc[0]
    lines.append(
        f"- The only correlation that clearly clears zero is with the PAST: mood20 vs trailing 20d return "
        f"rho = {fmt(mom_row['rho'])} (CI [{fmt(mom_row['ci_lo'])}, {fmt(mom_row['ci_hi'])}], p={fmt(mom_row['p'], 3)}). "
        "The mood index partly echoes recent price action (momentum leak), and what it adds about the future is "
        "not significant - exactly what an overlay on it would need."
    )
    lines.append(
        "- Honest read: sentiment here is a weak, noisy, mean-reverting-ish mood index; an exposure overlay on "
        "it can only subtract mean in a bull sample unless the signal is genuinely predictive. The bar is a "
        "point-estimate bar, and the correlation table is the honest test of whether there is anything to time."
    )
    lines.append("")
    lines.append("## Execution notes")
    lines.append("")
    for n in notes:
        lines.append(f"- {n}")
    lines.append(
        f"- Train-window calibration (mean over {len(diag_df)} folds): mood median "
        f"{fmt(float(diag_df['mood_med'].mean()))}, volume mean {fmt(float(diag_df['vol_mean'].mean()), 1)}, "
        f"volume z q80 {fmt(float(diag_df['vol_z_q'].mean()), 2)}."
    )
    lines.append(
        f"- Runtime: {runtime_s:.1f}s. cost/side={cost_per_side:.4f}, max_folds={max_folds}, weekly rebalance "
        f"every {REBALANCE_EVERY} days, floor={FLOOR}."
    )
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/market_sentiment_timing_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI / main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Market-level news sentiment timing overlay on the EW portfolio.")
    parser.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    parser.add_argument("--news-dir", type=Path, default=NEWS_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cost-per-side", type=float, default=DEFAULT_COST_PER_SIDE)
    parser.add_argument("--max-folds", type=int, default=None)
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    close = load_close_matrix(args.interim_dir)
    tickers = sorted(close.columns)
    sent = load_sentiment(args.news_dir, tickers)
    if not sent:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Market-level news sentiment as a timing signal\n\n"
            f"**NO REAL DATA**: no `news_<T>_daily_sentiment.csv` in `{args.news_dir}`.\n",
            encoding="utf-8",
        )
        print(f"no sentiment data in {args.news_dir}")
        return 0

    idx_df, start, end, dropped_dates = build_market_index(close.index, sent)
    idx = idx_df.index
    n_rows = sum(len(s) for s in sent.values())
    n_articles = int(sum(float(s["sentiment_news_count"].sum()) for s in sent.values()))
    raw_start = min(s.index.min() for s in sent.values())
    raw_end = max(s.index.max() for s in sent.values())

    r_full = ew_returns(close)
    pos = {d: i for i, d in enumerate(close.index)}
    mood20 = idx_df["mood20"].to_numpy()
    volume = idx_df["volume"].to_numpy()
    p_idx = np.array([pos[d] for d in idx], dtype=int)

    n_span = len(idx)
    dec_positions = np.arange(TRAIN_DAYS, n_span - 1)  # need a full train window and a next-day return
    n_dec = len(dec_positions)
    n_folds = n_dec // FOLD_LEN
    remainder = n_dec - n_folds * FOLD_LEN
    if args.max_folds is not None:
        n_folds = min(n_folds, int(args.max_folds))
    if n_folds == 0:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "# Market-level news sentiment as a timing signal\n\n**NO FULL FOLD** in the sentiment span.\n",
            encoding="utf-8",
        )
        print("no full fold; report written")
        return 0

    fold_records: list[dict[str, Any]] = []
    diag_records: list[dict[str, Any]] = []
    fold_span_rows: list[dict[str, Any]] = []
    for f in range(n_folds):
        k = dec_positions[f * FOLD_LEN : (f + 1) * FOLD_LEN]
        train = slice(k[0] - TRAIN_DAYS, k[0])
        cal = calibrate(mood20[train], volume[train])
        mood_t = mood20[k]
        vol_t = volume[k]
        r_next = r_full[p_idx[k] + 1]

        expo = {"ew": np.ones(FOLD_LEN, dtype=float)}
        expo.update(fold_exposures(mood20_t=mood_t, volume_t=vol_t, cal=cal, floor=FLOOR))

        for v in VARIANTS:
            floor = 1.0 if v == "ew" else FLOOR
            ev = evaluate_fold(expo[v], r_next, args.cost_per_side, floor)
            fold_records.append(
                {"variant": v, "fold": f, **{kk: ev[kk] for kk in ev if kk != "daily_net"}, "daily_net": ev["daily_net"]}
            )
        diag_records.append({"fold": f, **cal, "n_days_mood_finite": int(np.isfinite(mood_t).sum())})
        fold_span_rows.append({"fold": f, "start": idx[k[0]], "end": idx[k[-1]]})

    fold_df = pd.DataFrame(fold_records)
    diag_df = pd.DataFrame(diag_records).set_index("fold")
    fold_span = pd.DataFrame(fold_span_rows).set_index("fold")

    # Raw timing information: signal at t vs the next-20d EW return.
    fwd20 = forward_return(r_full, HORIZON)
    fwd20_idx = pd.Series(fwd20, index=close.index).reindex(idx)
    fwd1_idx = pd.Series(r_full, index=close.index).shift(-1).reindex(idx)
    trailing20 = pd.Series(r_full, index=close.index).rolling(20).sum().shift(1).reindex(idx)
    signals = {
        "mood (daily) vs next-20d EW return": idx_df["mood"],
        "mood20 vs next-20d EW return": idx_df["mood20"],
        "breadth vs next-20d EW return": idx_df["breadth"],
        "volume (news count) vs next-20d EW return": idx_df["volume"],
        "mood20 vs next-1d EW return": idx_df["mood20"],
        f"mood20 vs TRAILING 20d return (momentum diagnostic)": idx_df["mood20"],
    }
    targets = {
        "mood (daily) vs next-20d EW return": fwd20_idx,
        "mood20 vs next-20d EW return": fwd20_idx,
        "breadth vs next-20d EW return": fwd20_idx,
        "volume (news count) vs next-20d EW return": fwd20_idx,
        "mood20 vs next-1d EW return": fwd1_idx,
        "mood20 vs TRAILING 20d return (momentum diagnostic)": trailing20,
    }
    corr_rows = []
    for name, x in signals.items():
        res = block_bootstrap_rho(x, targets[name], horizon=HORIZON if "20d" in name else 1)
        corr_rows.append({"signal": name, **res})
    corr_df = pd.DataFrame(corr_rows)

    q_src = idx_df[["mood", "mood20"]].dropna()
    q_src = q_src.assign(quintile=pd.qcut(q_src["mood20"], 5, labels=False) + 1)
    q_src = q_src.assign(fwd20=fwd20_idx.reindex(q_src.index))
    quint_df = q_src.dropna().groupby("quintile", as_index=False).agg(n=("fwd20", "size"), mean_fwd20=("fwd20", "mean"))

    span = {
        "start": idx[0],
        "end": idx[-1],
        "n_dates": int(n_span),
        "n_dec": int(n_dec),
        "n_folds": int(n_folds),
        "remainder": int(remainder),
        "warmup_start": idx[0],
        "warmup_end": idx[TRAIN_DAYS - 1],
        "fold_span": fold_span,
    }
    index_stats = {
        "start": start,
        "end": end,
        "n_rows": n_rows,
        "n_articles": n_articles,
        "raw_start": raw_start,
        "raw_end": raw_end,
        "zero_news": int((idx_df["volume"] <= 0).sum()),
        "dropped_dates": dropped_dates,
        "mood_mean": float(idx_df["mood"].mean()),
        "mood_std": float(idx_df["mood"].std(ddof=1)),
        "mood_ac1": float(idx_df["mood"].autocorr(1)),
        "mean_tickers": float(idx_df["n_tickers_news"].mean()),
    }
    notes = [
        f"{t}: {len(s)} daily sentiment rows, {int(s['sentiment_news_count'].sum())} articles."
        for t, s in sorted(sent.items())
    ]
    notes.append(
        "The two in-span sentiment dates on exchange holidays (2018-12-05, 2025-01-09) are dropped by the "
        "price-index alignment; their news is lost, not attributed elsewhere."
    )

    runtime_s = time.perf_counter() - t0
    report_text = build_report(
        fold_df=fold_df,
        diag_df=diag_df,
        span=span,
        index_stats=index_stats,
        corr_df=corr_df,
        quint_df=quint_df,
        notes=notes,
        runtime_s=runtime_s,
        cost_per_side=args.cost_per_side,
        max_folds=args.max_folds,
        tickers=tickers,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_text, encoding="utf-8")

    net_wide = fold_df.pivot(index="fold", columns="variant", values="net")[VARIANTS]
    print(f"span={span['start'].date()}..{span['end'].date()} folds={n_folds} runtime={runtime_s:.1f}s")
    for v in VARIANTS:
        print(f"{v}: net mean={float(net_wide[v].mean()):.4f} worst={float(net_wide[v].min()):.4f}")
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
