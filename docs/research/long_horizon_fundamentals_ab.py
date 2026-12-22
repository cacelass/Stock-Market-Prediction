"""Long-horizon EDGAR fundamentals A/B (EXPERIMENT ONLY).

Why this experiment
-------------------
``docs/research/edgar_fundamentals_ab.py`` found NO LIFT from point-in-time
EDGAR fundamentals on the 5-day target. That is a statement about a 5-day
tree, not about value investing: a fundamental ratio (earnings yield, book
to price, margins) is a slow signal whose natural horizon is 6-12 months.
This script re-runs the same A/B on 126d and 252d forward-direction targets,
where the value hypothesis is actually testable.

Protocol (per ticker, chronological walk-forward)
-------------------------------------------------
- Frame: ``data/interim/features_<T>.csv`` (36-column contract features,
  ``available_feature_cols``) + the PIT fundamental columns merged exactly as
  the prior script did. The prior script is main-guarded, so it is imported as
  a module here instead of duplicating its merge logic (read-only reuse):
  ``edgar.prepare_facts -> edgar.build_timeline -> edgar.add_fundamental_features``.
- Target arms: ``fwd_126d return > 0``, ``fwd_252d return > 0`` and the
  optional cross-sectional excess variant (forward return > equal-weight mean
  of the other tickers on the same date, min 3 tickers per date).
- Feature arms: contract-only (36 cols) vs contract + EDGAR fundamentals
  (5 ratios + ``fund_available``, identical to the prior run).
- Model: ``RandomForestClassifier(n_estimators=100, class_weight='balanced',
  random_state=42)``, refit from scratch per fold.
- Folds: train=500 / test=63 / step=63 rows, embargo = horizon (126 or 252).
  The embargo is not cosmetic: a 252d label at the end of the train window
  spans 252 rows ahead, so test must start at least 252 rows after train ends.
  With a 500-row train window the history yields roughly 50-60 folds per
  ticker, but consecutive folds share most of their train window and all of
  their label horizon: the effective independent sample is
  ``n_folds * step / horizon`` (~13 windows for 252d, ~27 for 126d per
  ticker), which is why the naive t is reported only as a reference.
- Money: each test-row signal is held for the full horizon, earning that
  row's h-day forward return; 15 bps round-trip is charged on 0->1 position
  entries. ``net`` is the per-signal mean, not a compounded equity curve --
  with overlapping h-day labels compounding would be fiction.
- Significance: circular block bootstrap over consecutive folds
  (block = horizon/step = 4 folds for 252d, 2 for 126d, as the task asks;
  plus a conservative block = max(horizon, train)/step = 8 that also accounts
  for the overlapping train windows). Naive paired t is shown for comparison.

Honest verdict rule
-------------------
- ``signal``: one-sided block-bootstrap p < 0.05 for dAUC AND dNet, both > 0.
- ``evidence-of-absence``: 90% bootstrap CI upper bound < +0.005 dAUC (the
  prior adopt threshold) -- the data exclude a meaningful effect.
- ``inconclusive``: anything else -- absence of evidence, not evidence of
  absence. The report states both readings explicitly.

Usage:
    uv run python docs/research/long_horizon_fundamentals_ab.py
    uv run python docs/research/long_horizon_fundamentals_ab.py --arms 126,252,excess252
    uv run python docs/research/long_horizon_fundamentals_ab.py --max-folds 20   # quick pass
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
if str(ROOT / "docs" / "research") not in sys.path:
    sys.path.insert(0, str(ROOT / "docs" / "research"))

from inversion.models.constants import available_feature_cols  # noqa: E402

# The prior experiment is a main-guarded script, not a package module. Importing
# it reuses its exact PIT construction and merge (no network: --fetch is off).
import edgar_fundamentals_ab as edgar  # noqa: E402

TICKERS = ("AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA")
DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_RAW_DIR = ROOT / "data" / "raw"
DEFAULT_OUTPUT = ROOT / "docs" / "research" / "long_horizon_fundamentals_ab_report.md"

DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_STEP_SIZE = 63
DEFAULT_N_ESTIMATORS = 100
DEFAULT_SEED = 42
DEFAULT_N_BOOT = 2000
DEFAULT_COST_ROUND_TRIP = 0.0015  # 15 bps round-trip, charged on entry
ADOPT_MIN_DELTA_AUC = 0.005  # same materiality threshold as the prior run
MIN_CROSS_SECTION = 3  # tickers needed for a cross-sectional EW mean

# arm name -> (horizon rows, target mode)
ARM_SPECS: dict[str, tuple[int, str]] = {
    "126": (126, "absolute"),
    "252": (252, "absolute"),
    "excess126": (126, "excess"),
    "excess252": (252, "excess"),
}
DEFAULT_ARMS = "126,252"

METRICS = ["auc", "accuracy", "balanced_accuracy", "strategy_return_net", "strategy_return_gross", "timing_alpha"]


# ---------------------------------------------------------------------------
# Data: interim frame + PIT fundamentals (merge reused from the prior script)
# ---------------------------------------------------------------------------


def load_featured_frame(ticker: str, interim_dir: Path, raw_dir: Path) -> pd.DataFrame:
    """Interim trading frame with the EDGAR PIT fundamental columns merged in."""
    interim_path = interim_dir / f"features_{ticker}_ml_ready.csv"
    if not interim_path.exists():
        raise FileNotFoundError(f"{ticker}: missing interim file {interim_path}")
    raw = edgar.load_raw(raw_dir, ticker)
    if raw.empty:
        raise FileNotFoundError(f"{ticker}: missing cached EDGAR CSV data/raw/edgar_{ticker}.csv (this experiment never re-fetches)")
    facts, _ = edgar.prepare_facts(raw)
    timeline = edgar.build_timeline(facts)
    interim = pd.read_csv(interim_path, parse_dates=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    featured, _, _ = edgar.add_fundamental_features(interim, timeline)
    return featured


def forward_return(frame: pd.DataFrame, horizon: int) -> pd.Series:
    """h-row forward close-to-close return (row t sees close[t+h]/close[t]-1)."""
    return frame["close"].shift(-horizon) / frame["close"] - 1.0


def build_excess_map(frames: dict[str, pd.DataFrame], horizon: int) -> pd.Series:
    """Date -> equal-weight cross-sectional mean h-day forward return.

    Only dates with at least ``MIN_CROSS_SECTION`` tickers are kept; elsewhere
    the excess target is undefined rather than measured against one peer.
    """
    parts = []
    for ticker, frame in frames.items():
        part = pd.DataFrame({"timestamp": frame["timestamp"], "fwd_ret": forward_return(frame, horizon)}).dropna()
        part["ticker"] = ticker
        parts.append(part)
    panel = pd.concat(parts, ignore_index=True)
    grouped = panel.groupby("timestamp")["fwd_ret"]
    mean = grouped.mean()
    count = grouped.count()
    return mean[count >= MIN_CROSS_SECTION]


def add_target(frame: pd.DataFrame, horizon: int, excess_map: pd.Series | None) -> pd.DataFrame:
    """Add fwd_ret (absolute) and target_h (direction of the requested signal)."""
    df = frame.copy()
    df["fwd_ret"] = forward_return(df, horizon)
    if excess_map is None:
        signal = df["fwd_ret"]
    else:
        signal = df["fwd_ret"] - df["timestamp"].map(excess_map)
    df["target_h"] = np.where(signal.notna(), (signal > 0).astype(float), np.nan)
    return df


# ---------------------------------------------------------------------------
# Walk-forward (same row geometry as the prior script: train/test/step/embargo)
# ---------------------------------------------------------------------------


def fold_starts(n_rows: int, *, train_size: int, test_size: int, embargo: int, step: int, max_folds: int | None) -> list[int]:
    starts: list[int] = []
    start = 0
    while start + train_size + embargo + test_size <= n_rows:
        starts.append(start)
        start += step
    return starts[:max_folds] if max_folds else starts


def change_rows(frame: pd.DataFrame, cols: list[str]) -> int:
    diff = frame[cols].fillna(-1e30).diff()
    return int(((diff != 0) & diff.notna()).any(axis=1).sum())


def run_walk_forward(
    frame: pd.DataFrame,
    feature_cols: list[str],
    *,
    ticker: str,
    arm: str,
    horizon: int,
    train_size: int,
    test_size: int,
    step_size: int,
    max_folds: int | None,
    cost_round_trip: float,
    n_estimators: int,
    seed: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One feature arm over the chronological folds of one ticker/target arm.

    Returns the per-fold table and the concatenated out-of-sample rows
    (``y``, ``proba``, ``ret``, ``net``). Test spans are disjoint (step ==
    test_size), so the concatenation is a contiguous OOS series without
    duplicated rows -- the input of the pooled AUC and the row-block bootstrap.
    """
    starts = fold_starts(len(frame), train_size=train_size, test_size=test_size, embargo=horizon, step=step_size, max_folds=max_folds)
    fund_cols = [c for c in edgar.FUND_RATIO_COLS if c in frame.columns]
    rows: list[dict[str, Any]] = []
    oos_parts: list[pd.DataFrame] = []
    for period, start in enumerate(starts):
        train = frame.iloc[start : start + train_size]
        test_start = start + train_size + horizon
        test = frame.iloc[test_start : test_start + test_size]
        y_train = train["target_h"].to_numpy(dtype=int)
        y_test = test["target_h"].to_numpy(dtype=int)
        # A single-class train window is kept, not skipped: sklearn fits it and
        # predicts the constant class, which is the honest behaviour of the arm.
        model = RandomForestClassifier(
            n_estimators=int(n_estimators),
            class_weight="balanced",
            random_state=int(seed),
            n_jobs=-1,
        )
        model.fit(train[feature_cols], y_train)
        proba = model.predict_proba(test[feature_cols])
        positive = list(model.classes_).index(1) if 1 in model.classes_ else proba.shape[1] - 1
        proba_pos = proba[:, positive]
        preds = (proba_pos >= 0.5).astype(float)
        auc = float(roc_auc_score(y_test, proba_pos)) if len(np.unique(y_test)) > 1 else float("nan")
        returns = test["fwd_ret"].to_numpy(dtype=float)
        entries = np.maximum(0.0, np.diff(preds, prepend=0.0))
        gross = float(np.mean(preds * returns))
        cost = float(cost_round_trip * np.mean(entries))
        exposure = float(preds.mean())
        # Timing alpha: return of the position relative to a constant exposure
        # of the same size. Removes the mechanical gain of being long more often
        # in a sample with positive drift, which is the main confound of dNet.
        alpha_rows = (preds - exposure) * returns - cost_round_trip * entries
        tn, fp = int(np.sum((preds == 0) & (y_test == 1))), int(np.sum((preds == 1) & (y_test == 0)))
        tp, fn = int(np.sum((preds == 1) & (y_test == 1))), int(np.sum((preds == 0) & (y_test == 0)))
        tpr = tp / (tp + fn) if (tp + fn) else float("nan")
        tnr = tn / (tn + fp) if (tn + fp) else float("nan")
        rows.append(
            {
                "ticker": ticker,
                "arm": arm,
                "period": period,
                "test_start": test["timestamp"].iloc[0],
                "test_end": test["timestamp"].iloc[-1],
                "n_test": int(len(test)),
                "test_fund_rows": int(test[edgar.FUND_FLAG_COL].sum()),
                "train_fund_changes": change_rows(train, fund_cols),
                "base_rate": float(y_test.mean()),
                "auc": auc,
                "accuracy": float(np.mean(preds == y_test)),
                "balanced_accuracy": float(np.nanmean([tpr, tnr])),
                "strategy_return_gross": gross,
                "strategy_return_net": float(gross - cost),
                "timing_alpha": float(np.mean(alpha_rows)),
                "position_share": exposure,
                "mean_proba": float(proba_pos.mean()),
                "entries": float(entries.sum()),
                "buy_hold_h": float(np.mean(returns)),
            }
        )
        oos_parts.append(
            pd.DataFrame(
                {
                    "timestamp": test["timestamp"].to_numpy(),
                    "y": y_test,
                    "proba": proba_pos,
                    "ret": returns,
                    "net": preds * returns - cost_round_trip * entries,
                    "alpha": alpha_rows,
                }
            )
        )
    folds = pd.DataFrame(rows)
    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame(columns=["timestamp", "y", "proba", "ret", "net"])
    return folds, oos


def paired_deltas(baseline: pd.DataFrame, treatment: pd.DataFrame) -> pd.DataFrame:
    """Pair the two feature arms fold by fold (identical fold geometry)."""
    keys = ["ticker", "arm", "period", "test_start", "test_end"]
    merged = baseline.merge(treatment, on=keys, suffixes=("_base", "_treat"), how="inner")
    out = merged[keys].copy()
    for col in ("n_test", "test_fund_rows", "train_fund_changes", "base_rate", "buy_hold_h"):
        out[col] = merged[f"{col}_base"]  # identical in both arms: same folds, same rows
    for metric in METRICS:
        out[f"base_{metric}"] = merged[f"{metric}_base"]
        out[f"treat_{metric}"] = merged[f"{metric}_treat"]
        out[f"delta_{metric}"] = merged[f"{metric}_treat"] - merged[f"{metric}_base"]
    out["pos_base"] = merged["position_share_base"]
    out["pos_treat"] = merged["position_share_treat"]
    out["proba_base"] = merged["mean_proba_base"]
    out["proba_treat"] = merged["mean_proba_treat"]
    out["entries_base"] = merged["entries_base"]
    out["entries_treat"] = merged["entries_treat"]
    return out


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------


def _mean_std(values: Any) -> tuple[float, float, int]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return float("nan"), float("nan"), 0
    return float(arr.mean()), float(arr.std(ddof=1)) if len(arr) > 1 else 0.0, int(len(arr))


def circular_block_bootstrap(
    values_by_ticker: dict[str, np.ndarray],
    *,
    block: int,
    n_boot: int,
    seed: int,
) -> dict[str, float]:
    """Block bootstrap of the ticker-balanced pooled mean delta.

    Folds are serially dependent (overlapping train windows and h-day labels),
    so resampling individual folds would understate the standard error. Blocks
    of consecutive folds are resampled circularly inside each ticker, ticker
    means are averaged, and the bootstrap distribution gives the p-values.
    """
    arrays = []
    for ticker in sorted(values_by_ticker):
        arr = np.asarray(values_by_ticker[ticker], dtype=float)
        arr = arr[np.isfinite(arr)]
        if len(arr):
            arrays.append(arr)
    if not arrays:
        return {
            "obs": float("nan"),
            "p_one": float("nan"),
            "p_two": float("nan"),
            "ci90_lo": float("nan"),
            "ci90_hi": float("nan"),
            "se": float("nan"),
            "mde": float("nan"),
        }
    rng = np.random.default_rng(int(seed))
    obs = float(np.mean([a.mean() for a in arrays]))
    draws = np.empty(int(n_boot), dtype=float)
    for b in range(int(n_boot)):
        means = []
        for arr in arrays:
            n = len(arr)
            n_blocks = int(np.ceil(n / block))
            starts = rng.integers(0, n, size=n_blocks)
            sample = np.concatenate([np.take(arr, np.arange(s, s + block), mode="wrap") for s in starts])[:n]
            means.append(float(sample.mean()))
        draws[b] = float(np.mean(means))
    p_one = float(np.mean(draws <= 0.0))
    p_two = float(min(1.0, 2.0 * min(p_one, float(np.mean(draws >= 0.0)))))
    lo, hi = np.percentile(draws, [5.0, 95.0])
    se = float(draws.std(ddof=1))
    return {
        "obs": obs,
        "p_one": p_one,
        "p_two": p_two,
        "ci90_lo": float(lo),
        "ci90_hi": float(hi),
        "se": se,
        "mde": float(1.645 * se),
    }


def naive_t(values: Any) -> tuple[float, float]:
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 3 or np.allclose(arr, arr[0]):
        return float("nan"), float("nan")
    result = scipy_stats.ttest_1samp(arr, 0.0)
    return float(result.statistic), float(result.pvalue)


def row_block_bootstrap(
    pairs_by_ticker: dict[str, dict[str, np.ndarray]],
    *,
    horizon: int,
    n_boot: int,
    seed: int,
) -> dict[str, dict[str, float]]:
    """Circular block bootstrap over concatenated OOS test rows, block = horizon.

    Per-fold AUC is undefined in most folds (a 63-row test span of an h-day
    label is usually single-class), so the AUC is computed on the whole
    concatenated OOS series and resampled in blocks of ``horizon`` rows -- the
    exact dependence length of overlapping h-day labels. The same row blocks
    are used for both feature arms, so AUC and net deltas remain paired.
    """
    rng = np.random.default_rng(int(seed))
    tickers = sorted(pairs_by_ticker)
    obs_auc: list[float] = []
    obs_net: list[float] = []
    obs_alpha: list[float] = []
    for ticker in tickers:
        d = pairs_by_ticker[ticker]
        y = d["y"]
        if len(np.unique(y)) > 1:
            obs_auc.append(float(roc_auc_score(y, d["p_treat"]) - roc_auc_score(y, d["p_base"])))
        obs_net.append(float(d["net_treat"].mean() - d["net_base"].mean()))
        obs_alpha.append(float(d["alpha_treat"].mean() - d["alpha_base"].mean()))
    draws_auc = np.full(int(n_boot), np.nan, dtype=float)
    draws_net = np.full(int(n_boot), np.nan, dtype=float)
    draws_alpha = np.full(int(n_boot), np.nan, dtype=float)
    for b in range(int(n_boot)):
        aucs: list[float] = []
        nets: list[float] = []
        alphas: list[float] = []
        for ticker in tickers:
            d = pairs_by_ticker[ticker]
            n = len(d["y"])
            n_blocks = int(np.ceil(n / horizon))
            starts = rng.integers(0, n, size=n_blocks)
            idx = np.concatenate([np.arange(s, s + horizon) % n for s in starts])[:n]
            y = d["y"][idx]
            if len(np.unique(y)) > 1:
                aucs.append(float(roc_auc_score(y, d["p_treat"][idx]) - roc_auc_score(y, d["p_base"][idx])))
            nets.append(float(d["net_treat"][idx].mean() - d["net_base"][idx].mean()))
            alphas.append(float(d["alpha_treat"][idx].mean() - d["alpha_base"][idx].mean()))
        if aucs:
            draws_auc[b] = float(np.mean(aucs))
        if nets:
            draws_net[b] = float(np.mean(nets))
        if alphas:
            draws_alpha[b] = float(np.mean(alphas))

    def summarize(draws: np.ndarray, obs: float) -> dict[str, float]:
        valid = draws[np.isfinite(draws)]
        if len(valid) == 0:
            return {
                "obs": obs,
                "p_one": float("nan"),
                "p_two": float("nan"),
                "ci90_lo": float("nan"),
                "ci90_hi": float("nan"),
                "se": float("nan"),
                "mde": float("nan"),
            }
        p_one = float(np.mean(valid <= 0.0))
        p_two = float(min(1.0, 2.0 * min(p_one, float(np.mean(valid >= 0.0)))))
        lo, hi = np.percentile(valid, [5.0, 95.0])
        se = float(valid.std(ddof=1))
        return {
            "obs": float(obs),
            "p_one": p_one,
            "p_two": p_two,
            "ci90_lo": float(lo),
            "ci90_hi": float(hi),
            "se": se,
            "mde": float(1.645 * se),
        }

    return {
        "auc": summarize(draws_auc, float(np.mean(obs_auc)) if obs_auc else float("nan")),
        "strategy_return_net": summarize(draws_net, float(np.mean(obs_net)) if obs_net else float("nan")),
        "timing_alpha": summarize(draws_alpha, float(np.mean(obs_alpha)) if obs_alpha else float("nan")),
    }


def arm_verdict(boot_auc: dict[str, float], boot_net: dict[str, float], boot_alpha: dict[str, float]) -> tuple[str, str]:
    """Signal / evidence-of-absence / inconclusive, with the reason."""
    if (
        np.isfinite(boot_auc["p_one"])
        and boot_auc["p_one"] < 0.05
        and boot_net["p_one"] < 0.05
        and boot_alpha["p_one"] < 0.05
        and boot_auc["obs"] > 0
        and boot_net["obs"] > 0
        and boot_alpha["obs"] > 0
    ):
        return "signal", (
            f"block-bootstrap p={fmt_p(boot_auc['p_one'])} (AUC), {fmt_p(boot_net['p_one'])} (net) and "
            f"{fmt_p(boot_alpha['p_one'])} (timing alpha), all deltas positive"
        )
    if np.isfinite(boot_auc["ci90_hi"]) and boot_auc["ci90_hi"] < ADOPT_MIN_DELTA_AUC:
        return "evidence-of-absence", (
            f"90% CI for dAUC is [{fmt(boot_auc['ci90_lo'], signed=True)}, {fmt(boot_auc['ci90_hi'], signed=True)}], "
            f"entirely below +{ADOPT_MIN_DELTA_AUC:.3f}"
        )
    exposure_note = ""
    if np.isfinite(boot_net["p_one"]) and boot_net["p_one"] < 0.05 and boot_net["obs"] > 0 and not (np.isfinite(boot_alpha["p_one"]) and boot_alpha["p_one"] < 0.05):
        exposure_note = (
            f" The net-return delta is positive (p={fmt_p(boot_net['p_one'])}) but the exposure-adjusted timing alpha is not "
            f"(dAlpha {fmt(boot_alpha['obs'], signed=True)}, p={fmt_p(boot_alpha['p_one'])}): the money gain is the higher long share, not timing skill."
        )
    return "inconclusive", (
        f"absence of evidence: dAUC {fmt(boot_auc['obs'], signed=True)} with 90% CI "
        f"[{fmt(boot_auc['ci90_lo'], signed=True)}, {fmt(boot_auc['ci90_hi'], signed=True)}], "
        f"block-bootstrap p={fmt_p(boot_auc['p_one'])}; the CI still covers effects of practical size.{exposure_note}"
    )


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def fmt(value: Any, signed: bool = False, digits: int = 4) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(number):
        return "—"
    return f"{number:+.{digits}f}" if signed else f"{number:.{digits}f}"


def fmt_date(value: Any) -> str:
    try:
        ts = pd.Timestamp(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if pd.isna(ts) else ts.date().isoformat()


def fmt_p(value: float) -> str:
    if not np.isfinite(value):
        return "—"
    return "<0.001" if value < 0.001 else f"{value:.3f}"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def render_report(
    *,
    elapsed_s: float,
    arms: list[str],
    tickers: list[str],
    geometry: pd.DataFrame,
    base_rates: pd.DataFrame,
    deltas: pd.DataFrame,
    boot_rows: list[dict[str, Any]],
    verdicts: dict[str, tuple[str, str]],
    coverage: pd.DataFrame,
    oos_summary: pd.DataFrame,
    notes: list[str],
    args: argparse.Namespace,
) -> str:
    lines: list[str] = []
    add = lines.append
    add("# Long-horizon EDGAR fundamentals A/B (126d / 252d) — walk-forward")
    add("")
    add(
        "> **Experiment only.** The prior 5-day EDGAR A/B found no lift; this run tests the same PIT fundamentals "
        "on 6m/12m direction targets, where a value hypothesis is actually meaningful. No production file is touched."
    )
    add("")
    add("## Headline verdict")
    add("")
    for arm in arms:
        headline = next((row for row in boot_rows if row["arm"] == arm and row["metric"] == "auc" and row["unit"].startswith("row")), None)
        net_row = next((row for row in boot_rows if row["arm"] == arm and row["metric"] == "strategy_return_net" and row["unit"].startswith("row")), None)
        alpha_row = next((row for row in boot_rows if row["arm"] == arm and row["metric"] == "timing_alpha" and row["unit"].startswith("row")), None)
        state, reason = verdicts[arm]
        if headline is None:
            add(f"- **{arm}**: no folds.")
            continue
        add(
            f"- **{arm}** (`{ARM_SPECS[arm][1]}`): dAUC {fmt(headline['boot_obs'], signed=True)} "
            f"(block-bootstrap p={fmt_p(headline['boot_p_one'])} one-sided, 90% CI "
            f"[{fmt(headline['boot_ci90_lo'], signed=True)}, {fmt(headline['boot_ci90_hi'], signed=True)}]); "
            f"dNet/fold {fmt(net_row['boot_obs'], signed=True) if net_row else '—'} "
            f"(p={fmt_p(net_row['boot_p_one']) if net_row else '—'}); "
            f"dAlpha {fmt(alpha_row['boot_obs'], signed=True) if alpha_row else '—'} "
            f"(p={fmt_p(alpha_row['boot_p_one']) if alpha_row else '—'}). **{state.upper()}**."
        )
        add(f"  - {reason}")
    add("")
    add("## Why this experiment")
    add("")
    add(
        "- The 5-day result said the 5-day tree does not improve with slow fundamental ratios; its limitations section "
        "explicitly notes this is not evidence against value investing at longer horizons."
    )
    add(
        "- A 126d/252d label is the horizon at which a fundamental ratio can plausibly change the direction of the "
        "outcome, so the same A/B protocol is repeated with embargo = horizon and a hold-for-horizon money metric."
    )
    add(
        "- The question is narrow: does adding the EDGAR fundamental block to the 36-column contract change OOS AUC / "
        "net return at long horizons, by more than the noise of a handful of independent windows?"
    )
    add("")
    add("## Data and protocol")
    add("")
    add(f"- Tickers: {', '.join(tickers)}; interim frames `data/interim/features_<T>_ml_ready.csv`.")
    add(
        "- EDGAR fundamentals: cached `data/raw/edgar_<T>.csv`, point-in-time (effective = filed + 1 day), merged with "
        "`merge_asof(direction='backward')` by importing the prior experiment's own helpers (no re-fetch, no duplicated merge logic)."
    )
    add(
        "- Feature arms: **contract-only** = `available_feature_cols(df)` (36 columns); **contract+EDGAR** = the same 36 + "
        "`fund_earnings_yield`, `fund_book_to_price`, `fund_debt_ratio`, `fund_net_margin`, `fund_revenue_growth_yoy`, `fund_available`."
    )
    add(
        f"- Folds: train={args.train_size} / test={args.test_size} / step={args.step_size} rows, "
        f"**embargo = horizon** ({' / '.join(str(ARM_SPECS[a][0]) for a in arms)} rows), max_folds={args.max_folds or 'all'}."
    )
    add(
        f"- Model: `RandomForestClassifier(n_estimators={args.n_estimators}, class_weight='balanced', random_state={args.seed})`, refit per fold."
    )
    add(
        f"- Money: hold each test-row signal for the full horizon, earning that row's h-day forward return; "
        f"{args.cost_round_trip * 10000:.0f} bps round-trip charged on 0→1 entries. `net` is the per-signal mean, not a compounded curve "
        "(h-day labels overlap, so compounding would be fiction). `alpha` is the exposure-adjusted timing component: "
        "`(position - fold exposure) * h-day return - cost`."
    )
    add(
        f"- Significance: circular block bootstrap over the OOS rows with block = horizon rows (primary; the exact overlap "
        f"length of h-day labels), over folds with block = horizon/step "
        f"({', '.join(f'{a}: {max(1, round(ARM_SPECS[a][0] / args.step_size))}' for a in arms)} folds) as a secondary check, plus a "
        f"conservative fold block = max(horizon, train)/step ({max(1, round(max(max(ARM_SPECS[a][0] for a in arms), args.train_size) / args.step_size))} folds) "
        "that also accounts for overlapping train windows. Naive paired t is reported as a reference only."
    )
    add("")
    add("## Base rates (share of positive labels)")
    add("")
    add("| arm | ticker | rows | base rate |")
    add("|---|---|---|---|")
    for _, row in base_rates.iterrows():
        add(f"| {row['arm']} | {row['ticker']} | {int(row['n_rows'])} | {row['base_rate']:.3f} |")
    add("")
    add("## Fold geometry")
    add("")
    add(
        "| arm | ticker | usable rows | first test | last test | folds | effective windows (h) | effective windows (train) | test rows with fundamentals |"
    )
    add("|---|---|---|---|---|---|---|---|---|")
    for _, row in geometry.iterrows():
        add(
            f"| {row['arm']} | {row['ticker']} | {int(row['n_rows'])} | {fmt_date(row['first_test'])} | {fmt_date(row['last_test'])} "
            f"| {int(row['n_folds'])} | {row['eff_windows_h']:.1f} | {row['eff_windows_train']:.1f} | {int(row['test_fund_rows'])}/{int(row['test_rows'])} |"
        )
    add("")
    add(
        "`effective windows (h)` = folds × step / horizon: the number of non-overlapping h-day label windows in the "
        "history. `(train)` uses train=500 instead of the horizon and is the more conservative notion, because "
        "consecutive folds also share 437/500 training rows."
    )
    add("")
    add("## Results per arm (fundamentals vs contract-only)")
    add("")
    for arm in arms:
        sub = deltas[deltas["arm"] == arm]
        add(f"### {arm} ({ARM_SPECS[arm][1]} target, horizon {ARM_SPECS[arm][0]}d)")
        add("")
        if sub.empty:
            add("_No paired folds._")
            add("")
            continue
        add(
            "| ticker | folds | base rate | AUC base | AUC fund | dAUC mean±std | acc base | acc fund | dAcc | balAcc base | balAcc fund | dBalAcc "
            "| net base | net fund | dNet mean±std | alpha base | alpha fund | dAlpha | pos base | pos fund |"
        )
        add("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for ticker, group in sub.groupby("ticker", sort=True):
            d_auc_m, d_auc_s, _ = _mean_std(group["delta_auc"])
            d_net_m, d_net_s, _ = _mean_std(group["delta_strategy_return_net"])
            add(
                f"| {ticker} | {len(group)} | {fmt(group['base_rate'].mean(), digits=3)} | {fmt(group['base_auc'].mean())} | {fmt(group['treat_auc'].mean())} "
                f"| {fmt(d_auc_m, signed=True)}±{fmt(d_auc_s)} | {fmt(group['base_accuracy'].mean())} | {fmt(group['treat_accuracy'].mean())} "
                f"| {fmt(group['delta_accuracy'].mean(), signed=True)} | {fmt(group['base_balanced_accuracy'].mean())} "
                f"| {fmt(group['treat_balanced_accuracy'].mean())} "
                f"| {fmt(group['delta_balanced_accuracy'].mean(), signed=True)} "
                f"| {fmt(group['base_strategy_return_net'].mean(), signed=True)} "
                f"| {fmt(group['treat_strategy_return_net'].mean(), signed=True)} | {fmt(d_net_m, signed=True)}±{fmt(d_net_s)} "
                f"| {fmt(group['base_timing_alpha'].mean(), signed=True)} | {fmt(group['treat_timing_alpha'].mean(), signed=True)} "
                f"| {fmt(group['delta_timing_alpha'].mean(), signed=True)} "
                f"| {fmt(group['pos_base'].mean())} | {fmt(group['pos_treat'].mean())} |"
            )
        d_auc_m, d_auc_s, _ = _mean_std(sub["delta_auc"])
        d_net_m, d_net_s, _ = _mean_std(sub["delta_strategy_return_net"])
        t_auc, p_auc = naive_t(sub["delta_auc"])
        t_net, p_net = naive_t(sub["delta_strategy_return_net"])
        add(
            f"| **POOLED** | {len(sub)} | {fmt(sub['base_rate'].mean(), digits=3)} | {fmt(sub['base_auc'].mean())} | {fmt(sub['treat_auc'].mean())} "
            f"| {fmt(d_auc_m, signed=True)}±{fmt(d_auc_s)} | {fmt(sub['base_accuracy'].mean())} | {fmt(sub['treat_accuracy'].mean())} "
            f"| {fmt(sub['delta_accuracy'].mean(), signed=True)} | {fmt(sub['base_balanced_accuracy'].mean())} | {fmt(sub['treat_balanced_accuracy'].mean())} "
            f"| {fmt(sub['delta_balanced_accuracy'].mean(), signed=True)} "
            f"| {fmt(sub['base_strategy_return_net'].mean(), signed=True)} "
            f"| {fmt(sub['treat_strategy_return_net'].mean(), signed=True)} | {fmt(d_net_m, signed=True)}±{fmt(d_net_s)} "
            f"| {fmt(sub['base_timing_alpha'].mean(), signed=True)} | {fmt(sub['treat_timing_alpha'].mean(), signed=True)} "
            f"| {fmt(sub['delta_timing_alpha'].mean(), signed=True)} "
            f"| {fmt(sub['pos_base'].mean())} | {fmt(sub['pos_treat'].mean())} |"
        )
        add("")
        add(
            f"Base rate is the share of positive h-day labels; accuracy must be read against it "
            f"(majority-class accuracy = max(rate, 1-rate)), balanced accuracy = (TPR+TNR)/2 is threshold-bound but base-rate free. "
            f"Folds with a finite AUC: {int(sub['delta_auc'].notna().sum())}/{len(sub)} (single-class test spans have no AUC, never an invented one)."
        )
        add(
            "`alpha` = timing alpha: mean of `(position - fold exposure) * h-day return - cost`, i.e. the return of the position "
            "relative to a constant exposure of the same size. In a sample with positive drift, dNet alone rewards being long more often; "
            "dAlpha is the part that needs timing skill."
        )
        add("")
        add(
            f"Naive paired t (reference only, treats overlapping folds as independent): dAUC t={fmt(t_auc, signed=True)} "
            f"p={fmt_p(p_auc)}; dNet t={fmt(t_net, signed=True)} p={fmt_p(p_net)}."
        )
        add(
            f"Buy-and-hold h-day mean over the same test rows: {fmt(sub['buy_hold_h'].mean(), signed=True)} "
            f"(the always-long benchmark the net numbers should be judged against)."
        )
        add("")
    add("## Pooled out-of-sample AUC (all concatenated test rows)")
    add("")
    add(
        "Per-fold AUC is undefined in most folds (a 63-row test span of an h-day label is usually single-class), "
        "so AUC is also computed on the whole concatenated OOS series per ticker -- the honest way to use every test row "
        "without inventing bars. The row-block bootstrap below resamples this series in blocks of h rows."
    )
    add("")
    add("| arm | ticker | OOS rows | base rate | AUC base | AUC fund | dAUC | net base | net fund | dNet | alpha base | alpha fund | dAlpha |")
    add("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for _, row in oos_summary.iterrows():
        add(
            f"| {row['arm']} | {row['ticker']} | {int(row['n_oos'])} | {row['base_rate']:.3f} | {fmt(row['base_auc'])} | {fmt(row['treat_auc'])} "
            f"| {fmt(row['delta_auc'], signed=True)} | {fmt(row['base_net'], signed=True)} | {fmt(row['treat_net'], signed=True)} "
            f"| {fmt(row['delta_net'], signed=True)} "
            f"| {fmt(row['base_alpha'], signed=True)} | {fmt(row['treat_alpha'], signed=True)} | {fmt(row['delta_alpha'], signed=True)} |"
        )
    add("")
    add(
        "Read the **delta**, not the AUC level: each fold is a separately fitted model with its own score scale, so pooling "
        "probabilities across folds mixes calibrations and the pooled level can sit far below 0.5 even when the within-fold AUC is ~0.55. "
        "The paired delta between feature arms is unaffected by that shared distortion, which is why the row bootstrap tests it. "
        "The correlation below is a partial diagnostic (fold mean probability vs fold base rate): a negative value means the model "
        "tends to be more bullish in folds with lower h-day returns, one contributor to the low pooled level."
    )
    add("")
    add("| arm | corr(fold mean proba, fold base rate) contract | corr(...) fundamentals |")
    add("|---|---|---|")
    for arm in arms:
        sub = deltas[deltas["arm"] == arm]
        if sub.empty:
            continue
        add(f"| {arm} | {fmt(sub['proba_base'].corr(sub['base_rate']), signed=True)} | {fmt(sub['proba_treat'].corr(sub['base_rate']), signed=True)} |")
    add("")
    add("## Paired-delta significance (block bootstrap)")
    add("")
    add(
        "Primary = **row** blocks of exactly h OOS rows (the label-overlap length, as requested); secondary = **fold** blocks "
        "(h/step folds) with a conservative variant of max(h, train)/step folds for the overlap of the train windows as well. "
        "`MDE` = 1.645 × bootstrap SE: the smallest positive effect this design could detect at 95% one-sided. If the MDE is "
        "several times +0.005, a null result is absence of evidence, not evidence of absence."
    )
    add("")
    add("| arm | unit | metric | pooled mean | naive t p | p one-sided | p two-sided | 90% CI | MDE |")
    add("|---|---|---|---|---|---|---|---|---|")
    for row in boot_rows:
        add(
            f"| {row['arm']} | {row['unit']} | {row['metric']} | {fmt(row['boot_obs'], signed=True)} | {fmt_p(row['naive_p'])} "
            f"| {fmt_p(row['boot_p_one'])} | {fmt_p(row['boot_p_two'])} | [{fmt(row['boot_ci90_lo'], signed=True)}, {fmt(row['boot_ci90_hi'], signed=True)}] "
            f"| {fmt(row['cons_mde'])} |"
        )
    add("")
    add("## Coverage sensitivity")
    add("")
    add(
        "Deltas restricted to folds whose test span actually contains fundamental data "
        "(the fundamentals cannot move a model when no filing exists in the test span)."
    )
    add("")
    add("| arm | folds with fundamentals | dAUC (covered) | dNet (covered) | dAUC (all) | dNet (all) | finite-AUC folds | dAUC (finite AUC) | dNet (finite AUC) |")
    add("|---|---|---|---|---|---|---|---|---|")
    for _, row in coverage.iterrows():
        add(
            f"| {row['arm']} | {int(row['n_covered'])}/{int(row['n_folds'])} | {fmt(row['d_auc_covered'], signed=True)} "
            f"| {fmt(row['d_net_covered'], signed=True)} | {fmt(row['d_auc_all'], signed=True)} | {fmt(row['d_net_all'], signed=True)} "
            f"| {int(row['n_finite'])} | {fmt(row['d_auc_finite'], signed=True)} | {fmt(row['d_net_finite'], signed=True)} |"
        )
    add("")
    add("## Verdict, stated fairly")
    add("")
    for arm in arms:
        state, reason = verdicts[arm]
        horizon = ARM_SPECS[arm][0]
        add(f"### {arm} ({horizon}d)")
        add("")
        if state == "signal":
            add(f"**The fundamentals add a measurable edge at this horizon.** {reason}")
            add("")
            add(
                "Caveat: this is one model family, 7 tickers and a few dozen effective windows; a single positive result "
                "should be replicated on other seeds/models before it is believed."
            )
        elif state == "evidence-of-absence":
            add(
                f"**Evidence of absence at this horizon.** {reason} Within the precision this design has, "
                "fundamentals do not change the long-horizon tree by a practically meaningful amount."
            )
        else:
            add(f"**Indistinguishable from noise.** {reason}")
            add("")
            geo = geometry[geometry["arm"] == arm] if not geometry.empty else pd.DataFrame()
            eff_h = float(geo["eff_windows_h"].mean()) if not geo.empty else float("nan")
            eff_train = float(geo["eff_windows_train"].mean()) if not geo.empty else float("nan")
            add(
                f"This is *absence of evidence*, not evidence of absence: with ~{eff_h:.0f} non-overlapping h-day label windows "
                f"per ticker (~{eff_train:.0f} once the overlapping train windows are counted), the design simply cannot resolve a "
                "small fundamental effect. Equally, the data do not show a value premium either; both readings remain open."
            )
        add("")
    add("## Limitations (honest)")
    add("")
    add("- Only 7 mega-cap US tech names, 2010s-2020s bull market: a value strategy on this panel is not the value universe and the sample is small.")
    add(
        "- Long-horizon labels overlap by construction; the block bootstrap mitigates but cannot fully remove the dependence, "
        "and the train windows overlap more than the labels do."
    )
    add(
        "- The 500-row train window (~2 years) contains at most 2 annual filings and ~8 quarterly filings, so the fundamental "
        "block is nearly constant inside a fold; a longer train window would give it more to learn from but fewer folds."
    )
    add(
        "- Trees are scale-invariant but cannot extrapolate: a fundamental ratio outside the train range is treated as the "
        "nearest split. This is a property of RF, not of the data."
    )
    add(
        "- The target is direction (> 0), a coarse summary of a 6-12 month return; a regression or ranking target could "
        "extract more, and is a different experiment."
    )
    add("- The cross-sectional excess arm (if run) needs >= 3 tickers per date, so the earliest rows of the panel are dropped there.")
    add(
        "- Costs are 15 bps round-trip on entries; with h-day holds the cost is negligible relative to the return scale, "
        "so the money deltas are driven by signal quality, not by turnover."
    )
    add("")
    add("## Execution notes")
    add("")
    add(
        f"- Runtime: {elapsed_s:.1f}s wall clock; folds per ticker/arm are the full geometry (no cap) unless `max_folds` is set "
        f"(max_folds={args.max_folds or 'all'})."
    )
    add(f"- Arms run: {', '.join(arms)}; seed={args.seed}; n_estimators={args.n_estimators}; bootstrap draws={args.n_boot}.")
    for note in notes:
        add(f"- {note}")
    add("")
    add("## How to reproduce")
    add("")
    add("```bash")
    add("uv run python docs/research/long_horizon_fundamentals_ab.py")
    add(f"uv run python docs/research/long_horizon_fundamentals_ab.py --arms {','.join(arms)}")
    add("```")
    add("")
    add("## Appendix: per-fold paired deltas")
    add("")
    add("| arm | ticker | fold | test_start | test_end | base rate | AUC base | AUC fund | dAUC | net base | net fund | dNet | test fund rows |")
    add("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for _, row in deltas.iterrows():
        add(
            f"| {row['arm']} | {row['ticker']} | {int(row['period'])} | {fmt_date(row['test_start'])} | {fmt_date(row['test_end'])} "
            f"| {row['base_rate']:.3f} | {fmt(row['base_auc'])} | {fmt(row['treat_auc'])} | {fmt(row['delta_auc'], signed=True)} "
            f"| {fmt(row['base_strategy_return_net'], signed=True)} | {fmt(row['treat_strategy_return_net'], signed=True)} "
            f"| {fmt(row['delta_strategy_return_net'], signed=True)} | {int(row['test_fund_rows'])} |"
        )
    add("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_arms(text: str) -> list[str]:
    arms = [token.strip() for token in text.split(",") if token.strip()]
    unknown = [arm for arm in arms if arm not in ARM_SPECS]
    if unknown:
        raise SystemExit(f"unknown arms {unknown}; choose from {sorted(ARM_SPECS)}")
    return arms


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="long_horizon_fundamentals_ab",
        description="Long-horizon (126d/252d) EDGAR PIT fundamentals A/B, experiment only.",
    )
    parser.add_argument("--tickers", nargs="*", default=list(TICKERS))
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--arms", default=DEFAULT_ARMS, help=f"comma-separated target arms from {sorted(ARM_SPECS)} (default {DEFAULT_ARMS})")
    parser.add_argument("--train-size", type=int, default=DEFAULT_TRAIN_SIZE)
    parser.add_argument("--test-size", type=int, default=DEFAULT_TEST_SIZE)
    parser.add_argument("--step-size", type=int, default=DEFAULT_STEP_SIZE)
    parser.add_argument("--max-folds", type=int, default=None, help="cap folds per ticker/arm (default: all that fit)")
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--cost-round-trip", type=float, default=DEFAULT_COST_ROUND_TRIP)
    parser.add_argument("--n-boot", type=int, default=DEFAULT_N_BOOT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)
    if args.train_size < 20 or args.test_size < 2 or args.step_size < 1:
        raise SystemExit("invalid window sizes")
    if args.max_folds is not None and args.max_folds < 1:
        raise SystemExit("--max-folds must be >= 1")
    arms = parse_arms(args.arms)
    tickers = [t.upper() for t in args.tickers]
    started = time.time()
    notes: list[str] = []

    # ---- Load every ticker once (fundamentals + trading frame) ----
    frames: dict[str, pd.DataFrame] = {}
    for ticker in tickers:
        try:
            frames[ticker] = load_featured_frame(ticker, args.interim_dir, args.raw_dir)
        except FileNotFoundError as exc:
            notes.append(f"{ticker}: skipped ({exc}).")
    if not frames:
        raise SystemExit("no ticker could be loaded")
    tickers = sorted(frames)

    # ---- Targets, base rates, folds and the paired A/B ----
    geometry_rows: list[dict[str, Any]] = []
    base_rate_rows: list[dict[str, Any]] = []
    delta_parts: list[pd.DataFrame] = []
    oos_pairs: dict[tuple[str, str], dict[str, np.ndarray]] = {}
    for arm in arms:
        horizon, mode = ARM_SPECS[arm]
        excess_map = build_excess_map(frames, horizon) if mode == "excess" else None
        for ticker in tickers:
            featured = frames[ticker]
            frame = add_target(featured, horizon, excess_map)
            baseline_cols = available_feature_cols(frame)
            needed = [*baseline_cols, "close", "target_h", "fwd_ret"]
            common = frame.dropna(subset=needed).reset_index(drop=True)
            if len(common) < args.train_size + horizon + args.test_size + 1:
                notes.append(f"{ticker}/{arm}: {len(common)} usable rows, not enough for one fold.")
                continue
            base_rate_rows.append({"arm": arm, "ticker": ticker, "n_rows": len(common), "base_rate": float(common["target_h"].mean())})
            treatment_cols = [*baseline_cols, *[c for c in edgar.FUND_COLS if c in common.columns]]
            common_kwargs = dict(
                ticker=ticker,
                arm=arm,
                horizon=horizon,
                train_size=args.train_size,
                test_size=args.test_size,
                step_size=args.step_size,
                max_folds=args.max_folds,
                cost_round_trip=args.cost_round_trip,
                n_estimators=args.n_estimators,
                seed=args.seed,
            )
            base_folds, base_oos = run_walk_forward(common, baseline_cols, **common_kwargs)
            treat_folds, treat_oos = run_walk_forward(common, treatment_cols, **common_kwargs)
            if base_folds.empty or treat_folds.empty:
                notes.append(f"{ticker}/{arm}: one feature arm produced 0 folds.")
                continue
            if not base_oos["timestamp"].equals(treat_oos["timestamp"]):
                raise RuntimeError(f"{ticker}/{arm}: OOS rows are not aligned between feature arms")
            oos_pairs[(arm, ticker)] = {
                "y": base_oos["y"].to_numpy(dtype=int),
                "p_base": base_oos["proba"].to_numpy(dtype=float),
                "p_treat": treat_oos["proba"].to_numpy(dtype=float),
                "net_base": base_oos["net"].to_numpy(dtype=float),
                "net_treat": treat_oos["net"].to_numpy(dtype=float),
                "alpha_base": base_oos["alpha"].to_numpy(dtype=float),
                "alpha_treat": treat_oos["alpha"].to_numpy(dtype=float),
            }
            paired = paired_deltas(base_folds, treat_folds)
            delta_parts.append(paired)
            geometry_rows.append(
                {
                    "arm": arm,
                    "ticker": ticker,
                    "n_rows": len(common),
                    "first_test": paired["test_start"].iloc[0],
                    "last_test": paired["test_end"].iloc[-1],
                    "n_folds": len(paired),
                    "eff_windows_h": len(paired) * args.step_size / horizon,
                    "eff_windows_train": len(paired) * args.step_size / max(horizon, args.train_size),
                    "test_rows": int(paired["n_test"].sum()),
                    "test_fund_rows": int(paired["test_fund_rows"].sum()),
                }
            )

    deltas = pd.concat(delta_parts, ignore_index=True) if delta_parts else pd.DataFrame()
    geometry = pd.DataFrame(geometry_rows)
    base_rates = pd.DataFrame(base_rate_rows)
    if deltas.empty:
        raise SystemExit("no paired folds produced; nothing to report")

    # ---- Significance ----
    boot_rows: list[dict[str, Any]] = []
    verdicts: dict[str, tuple[str, str]] = {}
    coverage_rows: list[dict[str, Any]] = []
    oos_summary_rows: list[dict[str, Any]] = []
    for arm in arms:
        sub = deltas[deltas["arm"] == arm]
        if sub.empty:
            verdicts[arm] = ("inconclusive", "no paired folds")
            continue
        block = max(1, int(round(ARM_SPECS[arm][0] / args.step_size)))
        cons_block = max(1, int(round(max(ARM_SPECS[arm][0], args.train_size) / args.step_size)))
        # Primary: row-block bootstrap over the concatenated OOS series of each ticker.
        row_pairs = {ticker: oos_pairs[(arm, ticker)] for (a, ticker) in oos_pairs if a == arm}
        row_boots = row_block_bootstrap(row_pairs, horizon=ARM_SPECS[arm][0], n_boot=max(200, args.n_boot // 4), seed=args.seed)
        for ticker, pair in sorted(row_pairs.items()):
            y = pair["y"]
            base_auc = float(roc_auc_score(y, pair["p_base"])) if len(np.unique(y)) > 1 else float("nan")
            treat_auc = float(roc_auc_score(y, pair["p_treat"])) if len(np.unique(y)) > 1 else float("nan")
            oos_summary_rows.append(
                {
                    "arm": arm,
                    "ticker": ticker,
                    "n_oos": len(y),
                    "base_rate": float(y.mean()),
                    "base_auc": base_auc,
                    "treat_auc": treat_auc,
                    "delta_auc": treat_auc - base_auc,
                    "base_net": float(pair["net_base"].mean()),
                    "treat_net": float(pair["net_treat"].mean()),
                    "delta_net": float(pair["net_treat"].mean() - pair["net_base"].mean()),
                    "base_alpha": float(pair["alpha_base"].mean()),
                    "treat_alpha": float(pair["alpha_treat"].mean()),
                    "delta_alpha": float(pair["alpha_treat"].mean() - pair["alpha_base"].mean()),
                }
            )
        for metric, boot in row_boots.items():
            boot_rows.append(
                {
                    "arm": arm,
                    "unit": "row (block=h)",
                    "metric": metric,
                    "boot_obs": boot["obs"],
                    "boot_p_one": boot["p_one"],
                    "boot_p_two": boot["p_two"],
                    "boot_ci90_lo": boot["ci90_lo"],
                    "boot_ci90_hi": boot["ci90_hi"],
                    "naive_p": float("nan"),
                    "cons_p_one": float("nan"),
                    "cons_p_two": float("nan"),
                    "cons_ci90_lo": float("nan"),
                    "cons_ci90_hi": float("nan"),
                    "cons_mde": boot["mde"],
                }
            )
        # Secondary: fold-level block bootstrap (finite-AUC folds / net per fold).
        boots: dict[str, dict[str, float]] = {}
        for metric in ("auc", "strategy_return_net", "timing_alpha"):
            by_ticker = {ticker: group[f"delta_{metric}"].to_numpy(dtype=float) for ticker, group in sub.groupby("ticker", sort=True)}
            boot = circular_block_bootstrap(by_ticker, block=block, n_boot=args.n_boot, seed=args.seed)
            cons = circular_block_bootstrap(by_ticker, block=cons_block, n_boot=args.n_boot, seed=args.seed)
            _, naive_p = naive_t(sub[f"delta_{metric}"])
            boots[metric] = boot
            boot_rows.append(
                {
                    "arm": arm,
                    "unit": "fold (block=h/step)",
                    "metric": metric,
                    "boot_obs": boot["obs"],
                    "boot_p_one": boot["p_one"],
                    "boot_p_two": boot["p_two"],
                    "boot_ci90_lo": boot["ci90_lo"],
                    "boot_ci90_hi": boot["ci90_hi"],
                    "naive_p": naive_p,
                    "cons_p_one": cons["p_one"],
                    "cons_p_two": cons["p_two"],
                    "cons_ci90_lo": cons["ci90_lo"],
                    "cons_ci90_hi": cons["ci90_hi"],
                    "cons_mde": cons["mde"],
                }
            )
        verdicts[arm] = arm_verdict(row_boots["auc"], row_boots["strategy_return_net"], row_boots["timing_alpha"])
        covered = sub[sub["test_fund_rows"] > 0]
        finite = sub[sub["delta_auc"].notna()]
        coverage_rows.append(
            {
                "arm": arm,
                "n_covered": len(covered),
                "n_folds": len(sub),
                "d_auc_covered": covered["delta_auc"].mean() if len(covered) else float("nan"),
                "d_net_covered": covered["delta_strategy_return_net"].mean() if len(covered) else float("nan"),
                "d_auc_all": sub["delta_auc"].mean(),
                "d_net_all": sub["delta_strategy_return_net"].mean(),
                "n_finite": len(finite),
                "d_auc_finite": finite["delta_auc"].mean() if len(finite) else float("nan"),
                "d_net_finite": finite["delta_strategy_return_net"].mean() if len(finite) else float("nan"),
            }
        )

    elapsed = time.time() - started
    report = render_report(
        elapsed_s=elapsed,
        arms=arms,
        tickers=tickers,
        geometry=geometry,
        base_rates=base_rates,
        deltas=deltas,
        boot_rows=boot_rows,
        verdicts=verdicts,
        coverage=pd.DataFrame(coverage_rows),
        oos_summary=pd.DataFrame(oos_summary_rows),
        notes=notes,
        args=args,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"long_horizon_fundamentals_ab elapsed={elapsed:.1f}s arms={','.join(arms)} tickers={','.join(tickers)} folds={len(deltas)}")
    for arm in arms:
        sub = deltas[deltas["arm"] == arm]
        if sub.empty:
            continue
        state, _ = verdicts.get(arm, ("inconclusive", ""))
        print(
            f"  {arm}: folds={len(sub)} dAUC={fmt(sub['delta_auc'].mean(), signed=True)} "
            f"dAcc={fmt(sub['delta_accuracy'].mean(), signed=True)} dNet={fmt(sub['delta_strategy_return_net'].mean(), signed=True)} "
            f"baseRate={sub['base_rate'].mean():.3f} verdict={state}"
        )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
