"""Can the EPS-surprise finding be monetised? (EXPERIMENT ONLY)

Question
--------
E19 (``earnings_surprise_ab.py``) found that the EPS surprise carries 5-day
post-earnings directional information (univariate AUC 0.630, LR +surprise
dAUC +0.189, permutation p=0.020). This arm asks the next question: if you
traded that signal, would it make money after costs?

Design
------
- Event: an earnings date with both EPS values, one per ticker per 30 calendar
  days, inside the price history. ``t`` is the first trading session on/after
  the release date.
- Entry: close of ``t+1``. The release time of day is not in the cached data,
  so acting on the close of ``t`` itself could be look-ahead; T+1 is the
  canonical conservative discipline. Exit: close of ``t+6``, i.e. exactly five
  full sessions held (``t+2 .. t+6``).
- Costs: 15 bps per side, 30 bps round trip, subtracted from every trade.
- Allocation: one unit of capital per event, cash otherwise. Trade-level
  means are therefore equal-capital-per-event means. ``ann_deployed`` is
  ``mean_net * 252/5`` (return on deployed capital, assumes continuous
  redeployment); the calendar-time equal-weight 7-sleeve portfolio is
  reported separately because capital is idle most of the time.
- Rules: all events; ``surprise_z > 0``; ``surprise_z > +0.5``; E19 LR model
  probability > 0.55 (the LR on mom_20, vol_20, surprise_pct, surprise_z,
  trained on TRAIN years only, LOYO, so every probability is out-of-fold).
- Nulls: (a) random 5-session entries on the same ticker within +/-30 calendar
  days of each real entry, matched in count (1000 draws); (b) random subsets
  of the same size drawn from all 147 event trades (does the rule select
  better trades than the average earnings trade?).
- Uncertainty: event bootstrap and ticker-block bootstrap of the mean trade.

Only long/cash is simulated. The reverse side (short after negative surprise)
is a diagnostic, not a strategy: it quantifies the long-only asymmetry.

Outputs
-------
``docs/research/earnings_surprise_strategy_ab_report.md`` (generated).
"""

from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUT_MD = Path(__file__).resolve().with_name("earnings_surprise_strategy_ab_report.md")

TICKERS = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]
HORIZON = 5          # sessions held after entry
ENTRY_LAG = 1        # enter at close of t+1
COST_SIDE = 0.0015
COST_RT = 2 * COST_SIDE
DEDUPE_DAYS = 30
SEED = 42
N_BOOT = 2000
N_RANDOM = 1000
WINDOW_DAYS = 30
MODEL_THRESHOLD = 0.55

MODEL_COLS = ["mom_20", "vol_20", "surprise_pct", "surprise_z"]


# --------------------------------------------------------------------------
# 1. Data
# --------------------------------------------------------------------------
def load_surprise() -> pd.DataFrame:
    es = pd.read_csv(RAW / "earnings_surprise.csv", parse_dates=["earnings_date"])
    return es.sort_values(["ticker", "earnings_date"]).reset_index(drop=True)


def add_trailing_surprise_z(es: pd.DataFrame) -> pd.DataFrame:
    """Standardised surprise using only PRIOR surprises (same as E19)."""
    es = es.copy()
    es["surprise_z"] = np.nan
    for _, g in es.groupby("ticker"):
        prev = g["surprise_pct"].shift(1)
        std = prev.expanding(min_periods=2).std(ddof=1)
        es.loc[g.index, "surprise_z"] = g["surprise_pct"] / std
    return es


def load_prices() -> dict[str, pd.DataFrame]:
    prices = {}
    for tk in TICKERS:
        p = pd.read_csv(INTERIM / f"features_{tk}_ml_ready.csv", parse_dates=["timestamp"])
        prices[tk] = (p[["timestamp", "close"]].dropna()
                      .sort_values("timestamp").reset_index(drop=True))
    return prices


def build_events(es: pd.DataFrame, prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per tradable event with the executable trade window."""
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
            # need sessions pos .. pos+ENTRY_LAG+HORIZON
            if pos < 21 or pos + ENTRY_LAG + HORIZON >= len(p):
                continue
            kept.append(d)
            rets = np.diff(close[pos - 20: pos + 1]) / close[pos - 20: pos]
            entry = pos + ENTRY_LAG
            exit_ = entry + HORIZON
            rows.append({
                "ticker": tk,
                "date": d,
                "t_date": dates.iloc[pos],
                "entry_date": dates.iloc[entry],
                "exit_date": dates.iloc[exit_],
                "year": int(dates.iloc[pos].year),
                "pos": pos,
                "entry_idx": entry,
                "exit_idx": exit_,
                "surprise_pct": float(ev.surprise_pct),
                "surprise_z": float(ev.surprise_z),
                "mom_20": float(close[pos - 1] / close[pos - 21] - 1.0),
                "vol_20": float(np.std(rets, ddof=1)),
                # t -> t+1: the announcement reaction, not capturable at T+1 close
                "r1": float(close[pos + 1] / close[pos] - 1.0),
                # the window E19 modelled: t -> t+5
                "r_signal": float(close[pos + HORIZON] / close[pos] - 1.0),
                # the executable trade: close t+1 -> close t+6
                "r_trade": float(close[exit_] / close[entry] - 1.0),
            })
    df = pd.DataFrame(rows).sort_values(["date", "ticker"]).reset_index(drop=True)
    df["y_dir"] = (df["r_signal"] > 0).astype(int)
    df["net"] = df["r_trade"] - COST_RT
    return df


# --------------------------------------------------------------------------
# 2. E19 model (LOYO out-of-fold probability)
# --------------------------------------------------------------------------
def make_model() -> Pipeline:
    return Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
        ("clf", LogisticRegression(C=1.0, max_iter=1000)),
    ])


def loyo_proba(df: pd.DataFrame, y: np.ndarray, cols: list[str]) -> np.ndarray:
    oof = np.full(len(df), np.nan)
    blocks = df["year"].to_numpy()
    for blk in np.unique(blocks):
        te = blocks == blk
        tr = ~te
        if len(np.unique(y[tr])) < 2:
            continue
        model = make_model()
        model.fit(df.loc[tr, cols], y[tr])
        oof[te] = model.predict_proba(df.loc[te, cols])[:, 1]
    return oof


# --------------------------------------------------------------------------
# 3. Trade statistics and nulls
# --------------------------------------------------------------------------
def trade_stats(trades: pd.DataFrame) -> dict:
    net = trades["net"].to_numpy()
    gross = trades["r_trade"].to_numpy()
    n = len(net)
    if n == 0:
        return {k: float("nan") for k in
                ("n", "hit", "mean_gross", "mean_net", "median_net", "sd",
                 "ann_deployed", "sharpe", "worst", "best", "total")}
    mean = float(net.mean())
    sd = float(net.std(ddof=1)) if n > 1 else float("nan")
    return {
        "n": n,
        "hit": float((net > 0).mean()),
        "mean_gross": float(gross.mean()),
        "mean_net": mean,
        "median_net": float(np.median(net)),
        "sd": sd,
        "ann_deployed": mean * 252 / HORIZON,
        "sharpe": mean / sd * math.sqrt(252 / HORIZON) if sd and sd > 0 else float("nan"),
        "worst": float(net.min()),
        "best": float(net.max()),
        "total": float(net.sum()),
    }


def boot_mean(vals: np.ndarray, seed: int, n_boot: int = N_BOOT) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(vals), size=(n_boot, len(vals)))
    means = vals[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def boot_ticker_mean(trades: pd.DataFrame, seed: int,
                     n_boot: int = N_BOOT) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    groups = {tk: g["net"].to_numpy() for tk, g in trades.groupby("ticker")}
    keys = list(groups)
    if len(keys) < 2:
        return float("nan"), float("nan")
    means = []
    for _ in range(n_boot):
        pick = rng.choice(keys, size=len(keys), replace=True)
        means.append(np.concatenate([groups[k] for k in pick]).mean())
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def random_entry_null(trades: pd.DataFrame, prices: dict[str, pd.DataFrame],
                      seed: int, n_draws: int = N_RANDOM,
                      window_days: int = WINDOW_DAYS) -> np.ndarray:
    """Mean net 5-session return of random entries near the real ones."""
    rng = np.random.default_rng(seed)
    cand = []
    for row in trades.itertuples(index=False):
        p = prices[row.ticker]
        dates = p["timestamp"]
        n = len(p)
        lo = int(dates.searchsorted(row.entry_date - pd.Timedelta(days=window_days),
                                    side="left"))
        hi = int(dates.searchsorted(row.entry_date + pd.Timedelta(days=window_days),
                                    side="right"))
        lo = max(lo, 21)
        hi = min(hi, n - HORIZON)  # need e + HORIZON <= n - 1
        if hi <= lo:
            lo, hi = row.entry_idx, row.entry_idx + 1
        cand.append((row.ticker, lo, hi))
    closes = {tk: p["close"].to_numpy(dtype=float) for tk, p in prices.items()}
    means = np.empty(n_draws)
    for b in range(n_draws):
        vals = np.empty(len(cand))
        for j, (tk, lo, hi) in enumerate(cand):
            e = int(rng.integers(lo, hi))
            vals[j] = closes[tk][e + HORIZON] / closes[tk][e] - 1.0 - COST_RT
        means[b] = vals.mean()
    return means


def subset_null(all_net: np.ndarray, n: int, seed: int,
                n_draws: int = N_RANDOM) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.array([rng.choice(all_net, size=n, replace=False).mean()
                     for _ in range(n_draws)])


def p_one_sided(null: np.ndarray, observed: float) -> float:
    return float((1 + int((null >= observed).sum())) / (1 + len(null)))


def p_two_sided(null: np.ndarray, observed: float) -> float:
    centre = float(null.mean())
    dev = np.abs(null - centre)
    return float((1 + int((dev >= abs(observed - centre)).sum())) / (1 + len(null)))


# --------------------------------------------------------------------------
# 4. Buy & hold and the calendar-time sleeve portfolio
# --------------------------------------------------------------------------
def buy_and_hold(events: pd.DataFrame, prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for tk in TICKERS:
        g = events[events["ticker"] == tk]
        if not len(g):
            continue
        p = prices[tk]
        dates = p["timestamp"]
        close = p["close"].to_numpy(dtype=float)
        a = int(dates.searchsorted(g["entry_date"].min(), side="left"))
        b = int(dates.searchsorted(g["exit_date"].max(), side="right")) - 1
        total = float(close[b] / close[a] - 1.0)
        n_sess = b - a
        rows.append({
            "ticker": tk, "start": dates.iloc[a], "end": dates.iloc[b],
            "total": total, "cagr": float((1 + total) ** (252 / n_sess) - 1),
            "sessions": n_sess,
        })
    return pd.DataFrame(rows)


def curve_stats(port: pd.Series) -> dict:
    eq = (1 + port).cumprod()
    n = len(port)
    sd = float(port.std())
    return {
        "cagr": float(eq.iloc[-1] ** (252 / n) - 1) if n else float("nan"),
        "vol": sd * math.sqrt(252),
        "sharpe": float(port.mean() / sd * math.sqrt(252)) if sd > 0 else float("nan"),
        "maxdd": float((eq / eq.cummax() - 1).min()),
        "total": float(eq.iloc[-1] - 1),
    }


def sleeve_portfolio(selected: pd.DataFrame, prices: dict[str, pd.DataFrame],
                     union: pd.DatetimeIndex, start: pd.Timestamp,
                     end: pd.Timestamp) -> tuple[dict, float]:
    """Equal-weight 7-sleeve portfolio: one sleeve per ticker, cash between events."""
    frames = {}
    for tk in TICKERS:
        p = prices[tk]
        dates = p["timestamp"].reset_index(drop=True)
        close = p["close"].to_numpy(dtype=float)
        ret = pd.Series(0.0, index=dates)
        for row in selected[selected["ticker"] == tk].itertuples(index=False):
            seg = (close[row.entry_idx + 1: row.exit_idx + 1]
                   / close[row.entry_idx: row.exit_idx] - 1.0)
            ret.iloc[row.entry_idx + 1: row.exit_idx + 1] += seg
            ret.iloc[row.entry_idx + 1] -= COST_SIDE   # entry
            ret.iloc[row.exit_idx] -= COST_SIDE        # exit
        frames[tk] = ret
    mat = pd.DataFrame(frames).reindex(union).fillna(0.0)
    mat = mat.loc[(mat.index >= start) & (mat.index <= end)]
    port = mat.mean(axis=1)
    exposure = float((mat.abs() > 0).sum(axis=1).div(len(TICKERS)).mean())
    return curve_stats(port), exposure


def bh_portfolio(prices: dict[str, pd.DataFrame], union: pd.DatetimeIndex,
                 start: pd.Timestamp, end: pd.Timestamp) -> dict:
    frames = {tk: p.set_index("timestamp")["close"].pct_change()
              for tk, p in prices.items()}
    mat = pd.DataFrame(frames).reindex(union).fillna(0.0)
    mat = mat.loc[(mat.index >= start) & (mat.index <= end)]
    return curve_stats(mat.mean(axis=1))


# --------------------------------------------------------------------------
# 5. Report formatting
# --------------------------------------------------------------------------
def pct(x: float, nd: int = 2) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x * 100:+.{nd}f}%"


def pctu(x: float, nd: int = 2) -> str:
    """Unsigned percentage, for magnitudes (sd, SE, MDE, vol)."""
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


# --------------------------------------------------------------------------
# 6. Main
# --------------------------------------------------------------------------
def main() -> int:
    t0 = time.time()
    es = add_trailing_surprise_z(load_surprise())
    prices = load_prices()
    df = build_events(es, prices)
    y = df["y_dir"].to_numpy()
    df["p_model"] = loyo_proba(df, y, MODEL_COLS)
    auc_check = float(roc_auc_score(y, df["p_model"].to_numpy()))
    years = sorted(df["year"].unique().tolist())
    n_events = len(df)
    span_start = df["entry_date"].min()
    span_end = df["exit_date"].max()
    union = pd.DatetimeIndex(sorted(set().union(
        *[set(p["timestamp"]) for p in prices.values()])))

    rules = {
        "ALL": (np.ones(n_events, dtype=bool),
                "long every earnings event"),
        "Z>0": ((df["surprise_z"] > 0).to_numpy(),
                "long when standardised surprise > 0 (needs 2 prior surprises)"),
        "Z>0.5": ((df["surprise_z"] > 0.5).to_numpy(),
                  "long when standardised surprise > +0.5"),
        "P>0.55": ((df["p_model"] > MODEL_THRESHOLD).to_numpy(),
                   f"long when the E19 LR OOF probability > {MODEL_THRESHOLD}"),
    }

    all_net = df["net"].to_numpy()
    res: dict[str, dict] = {}
    for i, (name, (mask, _)) in enumerate(rules.items()):
        trades = df[mask].copy()
        net = trades["net"].to_numpy()
        st = trade_stats(trades)
        null = random_entry_null(trades, prices, seed=SEED + 101 * i)
        sub = subset_null(all_net, len(trades), seed=SEED + 7 + 101 * i)
        res[name] = {
            "mask": mask, "trades": trades, "stats": st,
            "ci": boot_mean(net, seed=SEED + 11 + 101 * i) if len(net) > 1 else (float("nan"),) * 2,
            "tci": boot_ticker_mean(trades, seed=SEED + 13 + 101 * i),
            "null": null, "null_mean": float(null.mean()), "null_sd": float(null.std()),
            "p1": p_one_sided(null, st["mean_net"]),
            "p2": p_two_sided(null, st["mean_net"]),
            "psub": p_one_sided(sub, st["mean_net"]),
        }

    bh = buy_and_hold(df, prices)
    bh_pooled_total = float(bh["total"].mean())
    bh_pooled_cagr = float((1 + bh_pooled_total) ** (252 / bh["sessions"].mean()) - 1)
    bh_curve = bh_portfolio(prices, union, span_start, span_end)
    port = {name: sleeve_portfolio(df[mask], prices, union, span_start, span_end)
            for name, (mask, _) in rules.items()}

    # ---- decomposition: where does the edge live? ------------------------
    groups = {
        "ALL": np.ones(n_events, dtype=bool),
        "Z>0": (df["surprise_z"] > 0).to_numpy(),
        "Z>0.5": (df["surprise_z"] > 0.5).to_numpy(),
        "P>0.55": (df["p_model"] > MODEL_THRESHOLD).to_numpy(),
        "Z<0": (df["surprise_z"] < 0).to_numpy(),
        "MISS (surprise <= 0)": (df["surprise_pct"] <= 0).to_numpy(),
    }
    grp_rows = {}
    for name, mask in groups.items():
        g = df[mask]
        gross = g["r_trade"].to_numpy()
        grp_rows[name] = {
            "n": len(g),
            "r1": float(g["r1"].mean()),
            "r_post": float(gross.mean()),
            "r_signal": float(g["r_signal"].mean()),
            "long_net": float((gross - COST_RT).mean()),
            "short_net": float((-gross - COST_RT).mean()),
            "hit_long": float((gross - COST_RT > 0).mean()) if len(g) else float("nan"),
            "hit_short": float((-gross - COST_RT > 0).mean()) if len(g) else float("nan"),
            "worst_long": float((gross - COST_RT).min()) if len(g) else float("nan"),
        }
    rho_r1 = float(spearmanr(df["surprise_pct"], df["r1"]).statistic)
    rho_trade = float(spearmanr(df["surprise_pct"], df["r_trade"]).statistic)
    rho_signal = float(spearmanr(df["surprise_pct"], df["r_signal"]).statistic)

    # ---- MDE -------------------------------------------------------------
    mde = {}
    for name, r in res.items():
        st = r["stats"]
        se = st["sd"] / math.sqrt(st["n"]) if st["n"] > 1 else float("nan")
        mde80 = 2.8 * se
        mde[name] = {
            "se": se,
            "mde80": mde80,
            "ratio": abs(st["mean_net"]) / mde80 if mde80 and mde80 > 0 else float("nan"),
        }

    # ---- verdict ---------------------------------------------------------
    pos_rules = [k for k, r in res.items() if r["stats"]["mean_net"] > 0]
    tradeable = any(res[k]["ci"][0] > 0 and res[k]["p1"] < 0.10 for k in pos_rules)
    directional = any(res[k]["p1"] < 0.10 for k in pos_rules)
    if tradeable:
        verdict = "TRADEABLE EDGE"
    elif directional:
        verdict = "DIRECTIONAL, NOT TRADEABLE"
    else:
        verdict = "NO DETECTABLE TRADEABLE EDGE"
    best = max(res, key=lambda k: res[k]["stats"]["mean_net"])
    best_st = res[best]["stats"]

    # ------------------------------------------------------------------ report
    L: list[str] = []
    add = L.append
    add("# Earnings-surprise strategy A/B: can the EPS-surprise signal be monetised?")
    add("")
    add("> **Experiment only.** Script: `docs/research/earnings_surprise_strategy_ab.py`. "
        "Nothing here is wired into production and no production file is touched.")
    add("")
    add("## Headline verdict")
    add("")
    add(f"**{verdict}** - long/cash on the EPS-surprise signal, entered at the close of "
        f"`t+1` and held five sessions with 30 bps round-trip costs, is not "
        f"distinguishable from random entries. The best rule (`{best}`) nets "
        f"{pct(best_st['mean_net'])} per trade "
        f"(95% CI {pct(res[best]['ci'][0])}..{pct(res[best]['ci'][1])}), while random "
        f"5-session entries near the same dates average "
        f"{pct(res[best]['null_mean'])} (one-sided p = {res[best]['p1']:.2f}). "
        f"The surprise *signal* is real in the E19 sense - it predicts the "
        f"announcement reaction: Spearman(surprise, `t->t+1`) = {rho_r1:+.3f} and "
        f"mean `t->t+1` return is {pct(grp_rows['Z>0']['r1'])} after positive "
        f"`surprise_z` vs {pct(grp_rows['Z<0']['r1'])} after negative - but that "
        f"reaction happens before a T+1 close entry can act. Entering at the close "
        f"of `t` itself (not executable without release-time-of-day data) gives "
        f"{pct(grp_rows['Z>0']['r_signal'] - COST_RT)} net for `Z>0` vs "
        f"{pct(grp_rows['Z>0']['long_net'])} executable. With {n_events} events the "
        f"minimum detectable edge is about {pct(mde['ALL']['mde80'])} per trade, "
        f"several times any observed net mean.")
    add("")
    add("## Data and design")
    add("")
    add(f"Same event set as E19: `data/raw/earnings_surprise.csv` filtered to past "
        f"events with both EPS values, one per ticker per {DEDUPE_DAYS} calendar "
        f"days, with a full price window. **{n_events} events**, 7 tickers, "
        f"{years[0]}..{years[-1]} ({len(years)} LOYO blocks), prices from "
        f"`data/interim/features_<T>_ml_ready.csv` (close only).")
    add("")
    add("| item | choice |")
    add("|---|---|")
    add(f"| event session `t` | first trading session on/after the EPS release date |")
    add(f"| entry | close of `t+1` (T+1: release time of day is unknown, so `t` close could be look-ahead) |")
    add(f"| exit | close of `t+6`: exactly {HORIZON} full sessions held (`t+2..t+6`) |")
    add(f"| costs | {COST_SIDE * 1e4:.0f} bps per side = {COST_RT * 1e4:.0f} bps round trip, subtracted per trade |")
    add(f"| allocation | 1 unit per event, cash otherwise (equal capital per event) |")
    add(f"| model rule | E19 LR (mom_20, vol_20, surprise_pct, surprise_z), LOYO OOF, p > {MODEL_THRESHOLD} |")
    add(f"| random null | same ticker, +/-{WINDOW_DAYS} calendar days around each real entry, matched count, {N_RANDOM} draws |")
    add(f"| bootstrap | {N_BOOT} event resamples; ticker-block resample as a robustness check |")
    add("")
    add("News sentiment is not used here: the model rule is exactly the E19 LR on "
        "price + surprise features. The OOF probability reproduces E19's "
        f"`+surprise` AUC: **{auc_check:.3f}** (E19 reported 0.585).")
    add("")
    add("| rule | trades | share | definition |")
    add("|---|---|---|---|")
    for name, (mask, desc) in rules.items():
        add(f"| `{name}` | {int(mask.sum())} | {mask.mean() * 100:.0f}% | {desc} |")
    add("")
    add(f"`surprise_z` is undefined for the first two events of each ticker "
        f"({int(df['surprise_z'].isna().sum())} events); those events are cash under "
        f"the z-rules and get a median-imputed feature in the model rule.")
    add("")
    add("## Headline strategy table (executable: close t+1 -> close t+6, net of 30 bps)")
    add("")
    add("| rule | n | hit | gross/trade | **net/trade** | net 95% CI (event boot) | "
        "net 95% CI (ticker block) | ann. net (deployed) | Sharpe-ish | worst | total net |")
    add("|---|---|---|---|---|---|---|---|---|---|---|")
    for name in rules:
        st = res[name]["stats"]
        add(f"| `{name}` | {st['n']} | {st['hit']:.2f} | {pct(st['mean_gross'])} | "
            f"**{pct(st['mean_net'])}** | {pct(res[name]['ci'][0])}..{pct(res[name]['ci'][1])} | "
            f"{pct(res[name]['tci'][0])}..{pct(res[name]['tci'][1])} | "
            f"{pct(st['ann_deployed'], 1)} | {f2(st['sharpe'])} | {pct(st['worst'], 1)} | "
            f"{pct(st['total'], 1)} |")
    add("")
    add("`ann. net (deployed)` = mean net per trade x 252/5, i.e. the return on capital "
        "*while it is deployed*, assuming continuous redeployment. It is not a "
        "portfolio return: events are sparse. `Sharpe-ish` = mean/sd x sqrt(252/5) "
        "per trade. `total net` sums equal-capital trades (1 unit each).")
    add("")
    add("## Is it better than random entries?")
    add("")
    add(f"Each real trade is replaced by a random 5-session entry on the same ticker "
        f"within +/-{WINDOW_DAYS} calendar days, keeping the count (and the cost). "
        f"One-sided p tests whether the strategy mean exceeds the random mean; the "
        f"two-sided p is centred on the null mean. The last column draws random "
        f"subsets of the same size from all {n_events} event trades.")
    add("")
    add("| rule | observed net | random null mean | null sd | p (one-sided) | p (two-sided) | p vs all-event subsets |")
    add("|---|---|---|---|---|---|---|")
    for name in rules:
        r = res[name]
        add(f"| `{name}` | {pct(r['stats']['mean_net'])} | {pct(r['null_mean'])} | "
            f"{pctu(r['null_sd'])} | {r['p1']:.3f} | {r['p2']:.3f} | {r['psub']:.3f} |")
    add("")
    add("None of the rules clears p < 0.10 against random entries; the random null "
        "is even *higher* than the observed net for every rule, i.e. these 5-day "
        "post-event windows were slightly worse than random nearby windows in this "
        "sample. No multiple-testing correction is applied, so even a nominal p "
        "would have to be read with care.")
    add("")
    add("## Per year (n trades / mean net per trade)")
    add("")
    add("| year | " + " | ".join(f"`{n}`" for n in rules) + " |")
    add("|---" * (len(rules) + 1) + "|")
    for yr in years:
        cells = []
        for name in rules:
            tr = res[name]["trades"]
            tr = tr[tr["year"] == yr]
            cells.append(f"{len(tr)} / {pct(tr['net'].mean()) if len(tr) else 'n/a'}")
        add(f"| {yr} | " + " | ".join(cells) + " |")
    add(f"| **pooled** | " + " | ".join(
        f"**{res[n]['stats']['n']} / {pct(res[n]['stats']['mean_net'])}**" for n in rules) + " |")
    add("")
    add("2026 is a partial year (7 events, all early 2026): the price data ends "
        "2026-03-25, so later 2026 releases are excluded by the price filter.")
    add("")
    add("## Buy & hold comparison")
    add("")
    add("Buy and hold each ticker over its own event span (first entry to last exit):")
    add("")
    add("| ticker | span | total | CAGR |")
    add("|---|---|---|---|")
    for row in bh.itertuples(index=False):
        add(f"| {row.ticker} | {row.start.date()}..{row.end.date()} | {pct(row.total)} | {pct(row.cagr)} |")
    add(f"| **equal-weight pooled** | | **{pct(bh_pooled_total)}** | **{pct(bh_pooled_cagr)}** |")
    add("")
    add("Calendar-time portfolio over the same span "
        f"({span_start.date()}..{span_end.date()}), equal-weight and daily rebalanced, "
        "7 sleeves of 1/7 capital each, cash when a sleeve has no event:")
    add("")
    add("| portfolio | exposure | CAGR | ann vol | Sharpe | max DD | total |")
    add("|---|---|---|---|---|---|---|")
    for name in rules:
        st, exposure = port[name]
        add(f"| `{name}` | {exposure * 100:.0f}% | {pct(st['cagr'])} | {pctu(st['vol'])} | "
            f"{f2(st['sharpe'])} | {pct(st['maxdd'], 1)} | {pct(st['total'])} |")
    add(f"| buy & hold | 100% | {pct(bh_curve['cagr'])} | {pctu(bh_curve['vol'])} | "
        f"{f2(bh_curve['sharpe'])} | {pct(bh_curve['maxdd'], 1)} | {pct(bh_curve['total'])} |")
    add("")
    add("The strategy sleeves are in the market only a few percent of the time each, "
        "so the calendar-time returns are tiny next to buy & hold: the per-trade edge "
        "(if any) would have to be enormous to compensate for the idle capital.")
    add("")
    add("## Where the edge actually is: entry timing")
    add("")
    add("Mean returns by group over the same events, decomposing the E19 window:")
    add("")
    add("| group | n | `t -> t+1` (reaction) | `t+1 -> t+6` (executable) | `t -> t+5` (E19 window) |")
    add("|---|---|---|---|---|")
    for name, g in grp_rows.items():
        add(f"| {name} | {g['n']} | {pct(g['r1'])} | {pct(g['r_post'])} | {pct(g['r_signal'])} |")
    add("")
    add(f"Spearman(surprise_pct, `t->t+1`) = **{rho_r1:+.3f}**, "
        f"Spearman(surprise_pct, `t+1->t+6`) = {rho_trade:+.3f}, "
        f"Spearman(surprise_pct, `t->t+5`) = {rho_signal:+.3f}. The surprise predicts "
        "the announcement reaction almost entirely; the post-entry drift it also "
        "predicts (E19) is small relative to costs.")
    add("")
    add("Same rules, two entry timings (close of `t` is **not executable** without "
        "knowing whether the release was before open or after close):")
    add("")
    add("| rule | n | net at close `t` (not executable) | net at close `t+1` (executable) | gap |")
    add("|---|---|---|---|---|")
    for name in rules:
        st = res[name]["stats"]
        opt = float((res[name]["trades"]["r_signal"] - COST_RT).mean())
        add(f"| `{name}` | {st['n']} | {pct(opt)} | {pct(st['mean_net'])} | {pct(opt - st['mean_net'])} |")
    add("")
    add("The gap is the announcement-day move the T+1 discipline deliberately gives up "
        "to avoid look-ahead. It is larger than any plausible edge, which is the whole "
        "result of this arm.")
    add("")
    add("## Reverse diagnostic: short/cash after negative surprise")
    add("")
    add("Not a strategy (no borrow costs, no short modelling): it quantifies what the "
        "long-only asymmetry leaves on the table. `long net` is the executable 5-session "
        "long return; `short net` is its mirror minus the same round-trip cost.")
    add("")
    add("| group | n | mean 5d gross | long net | short net | short hit | worst long |")
    add("|---|---|---|---|---|---|---|")
    for name in ("Z>0", "Z<0", "ALL", "MISS (surprise <= 0)"):
        g = grp_rows[name]
        add(f"| {name} | {g['n']} | {pct(g['r_post'])} | {pct(g['long_net'])} | "
            f"{pct(g['short_net'])} | {g['hit_short']:.2f} | {pct(g['worst_long'], 1)} |")
    add("")
    add(f"Negative surprises drift {pct(grp_rows['Z<0']['r_post'])} over the five "
        f"sessions after T+1 entry (n={grp_rows['Z<0']['n']}), so the short leg would "
        f"have averaged {pct(grp_rows['Z<0']['short_net'])} net versus "
        f"{pct(grp_rows['Z>0']['long_net'])} for the long leg. The asymmetry is "
        "real in sign but rests on ~25 events and the same announcement-day "
        "confound; it does not make the long-only rules profitable.")
    add("")
    add("## What could this have detected? (MDE)")
    add("")
    add("Normal approximation, two-sided 5% level, 80% power: MDE ~ 2.8 x SE, "
        "SE = sd/sqrt(n) of the per-trade net return. `|obs|/MDE` < 1 means the "
        "observed effect is below what the sample can resolve.")
    add("")
    add("| rule | n | sd/trade | SE | MDE80/trade | MDE80 annualised | observed net | |obs|/MDE |")
    add("|---|---|---|---|---|---|---|---|")
    for name in rules:
        st = res[name]["stats"]
        m = mde[name]
        add(f"| `{name}` | {st['n']} | {pctu(st['sd'])} | {pctu(m['se'])} | "
            f"{pctu(m['mde80'])} | {pctu(m['mde80'] * 252 / HORIZON, 0)} | "
            f"{pct(st['mean_net'])} | {f2(m['ratio'])} |")
    add("")
    add(f"With {n_events} events and a per-trade sd of about "
        f"{pctu(df['net'].std())}, only an edge of roughly "
        f"{pctu(mde['ALL']['mde80'])} per trade (about "
        f"{pctu(mde['ALL']['mde80'] * 252 / HORIZON, 0)} annualised on deployed capital) "
        "would be detectable. A PEAD-scale edge of a few tenths of a percent per "
        "trade is far below that bar, so a null here cannot rule out a small edge - "
        "it only rules out a large one. The brief anticipated ~73 longs; the actual "
        f"rules select {res['Z>0']['stats']['n']} (`Z>0`), "
        f"{res['Z>0.5']['stats']['n']} (`Z>0.5`) and {res['P>0.55']['stats']['n']} "
        "(`P>0.55`) trades because EPS surprises are heavily skewed positive and the "
        "model inherits that skew.")
    add("")
    add("## Verdict and limits")
    add("")
    add(f"**{verdict}.** The EPS surprise predicts the *announcement reaction* "
        f"(`t->t+1`, Spearman {rho_r1:+.3f}) and, weakly, the following five days in "
        "the E19 window, but a long/cash strategy that can only act at the close of "
        "`t+1` and pays 30 bps round trip does not beat random entries. Zero sits "
        "inside every rule's bootstrap CI of the net mean and every rule is below its "
        "random-entry null. The optimistic close-`t` entry would look profitable, "
        "which is exactly the look-ahead risk the T+1 discipline removes.")
    add("")
    add("Limits:")
    add("")
    add(f"1. **Small n.** {n_events} events, 25-108 trades per rule. Per-trade sd "
        f"~{pctu(df['net'].std(), 1)} gives an MDE of several percent per trade: only "
        "a very large edge is detectable.")
    add("2. **Entry timing is the binding constraint.** Release time of day is not in "
        "the cached data; a before-open release would allow part of the reaction. "
        "The close-`t` row is an upper bound, not an implementable result.")
    add("3. **Model/strategy mismatch.** The E19 LR is trained on `t -> t+5` "
        "direction, while the trade is `t+1 -> t+6`: the target includes the "
        "reaction day the trade cannot capture. That is deliberate (it is the E19 "
        "signal), but it flatters the signal relative to the trade.")
    add("4. **Costs.** 30 bps round trip is an assumption for liquid mega-caps; "
        "slippage around earnings can be worse. Shorting is not modelled "
        "(borrow, squeeze risk) - the reverse diagnostic is descriptive only.")
    add("5. **One sample.** 7 mega-cap tech names, 2021-2026, one bull-heavy span. "
        "Same-week events across tickers are correlated; the ticker-block bootstrap "
        "is coarse with 7 blocks and may still be optimistic.")
    add("6. **Surprise scale.** yfinance `Surprise(%)` divides by |estimate| and is "
        "unstable near zero; `surprise_z` mitigates it but is undefined for the "
        "first two events per ticker.")
    add("7. **Multiple rules.** Four rules plus diagnostics were compared without a "
        "multiple-testing correction; the p-values are descriptive.")
    add("")
    add("## Reproducibility")
    add("")
    add("```bash")
    add("uv run python docs/research/earnings_surprise_strategy_ab.py")
    add("```")
    add("")
    add(f"Runtime: {time.time() - t0:.1f}s. Generated by the script above; all seeds fixed.")
    add("")

    OUT_MD.write_text("\n".join(L))
    print(f"wrote {OUT_MD}")
    print(f"events={n_events}  best_rule={best}  net={best_st['mean_net']:+.4f}  "
          f"p_random={res[best]['p1']:.3f}  verdict={verdict}")
    print(f"runtime {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
