"""Regression signal A/B: does an RF regressor on the continuous 5-day forward
return add anything over the binary P(r_5d > 2%) classifier?

The production signal is a binary classifier (1[r_5d > 2%]) traded with a
0.6/0.4 band. A REGRESSION on the continuous r_5d has never been A/B'd in this
campaign: the hypothesis is that magnitude carries ordering information the
binary label throws away, and that the band exit (p2 <= 0.4) can be improved by
exiting on predicted return <= 0 instead.

Experiment (walk-forward, same folds for every arm, paired comparison):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` (known features from
  ``inversion.models.constants.available_feature_cols``).
- Windows: canonical ``scripts/walk_forward_canonical.py``: rolling
  train=500 / test=63 / step=63, embargo=5 rows (>= 5-day label horizon),
  RF100 ``class_weight='balanced'`` for the classifier, 15 bps per side,
  positions shifted 1 day (decided at close t, earn t -> t+1). Fold cap 16 per
  ticker (documented runtime cap; rolling only looks backwards, so these are
  the first folds of the full run). All arms share the exact same folds.
- Classifier: ``RandomForestClassifier(100, class_weight='balanced', seed 42)``
  on ``target = 1[r_5d > 2%]``.
- Regressor: ``RandomForestRegressor(100, min_samples_leaf=40, seed 42)`` on
  ``r_5d``. ``min_samples_leaf=40`` is what the production regression
  (``inversion/models/train_regression.py``) defines; the remaining
  hyperparameters are sklearn defaults (the task fixes only leaf size).

Arms (state machines with hysteresis unless stated, flat at fold start; an
entry on the fold's first day is not charged, the canonical cost convention):

1. ``base_cls``   : enter p2 >= 0.6, exit p2 <= 0.4 (canonical band).
2. ``reg_qmatch`` : long when predicted r_5d > train-window quantile leaving
   the same long fraction as base on the fold (threshold calibrated on the
   regressor's in-sample train predictions; the matching rate comes from
   base's fold exposure, an evaluation-time calibration, not a tradable rule).
   No hysteresis.
3. ``reg_qtest``  : diagnostic, same but the quantile comes from the test
   predictions, which forces an exact equal-exposure comparison.
4. ``reg_zero``   : long when predicted r_5d > 0 (fixed zero threshold).
5. ``hybrid``     : enter p2 >= 0.6, exit predicted r_5d <= 0 (regression
   exit instead of the 0.4 band exit).

Metrics per fold: net return, std, worst fold, trades (position changes),
cash fraction, paired t vs base; AUC of 1[r_5d > 2%] using p2 (base) and using
predicted return as score (comparable); Spearman IC of predicted return vs
r_5d; per-ticker pooled OOS R2 / Pearson / Spearman.

Read-only imports only. Writes exactly one file: the markdown report next to
this script. Exit code 0 on success.

Usage:
    uv run python docs/research/regression_signal_ab.py
    uv run python docs/research/regression_signal_ab.py --tickers AAPL MSFT --max-folds 8
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sps
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import r2_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.models.constants import available_feature_cols  # noqa: E402

# ---------------------------------------------------------------------------
# Canonical knobs + pre-registered arms
# ---------------------------------------------------------------------------
TARGET_HORIZON = 5
EMBARGO = 5
TRAIN_SIZE = 500
TEST_SIZE = 63
STEP_SIZE = 63
COST_PER_SIDE = 0.0015  # 15 bps = 0.1% commission + 0.05% slippage
N_ESTIMATORS = 100
SEED = 42
MAX_FOLDS = 16

ENTER_P2 = 0.6
EXIT_P2 = 0.4
# inversion/models/train_regression.py (production) uses min_samples_leaf=40.
REG_MIN_SAMPLES_LEAF = 40

# Pre-stated bar for "the regression adds value" (never moved post hoc).
BAR_DELTA = 0.005  # +50 bps per fold
BAR_T = 2.0
BAR_TICKERS = 4  # of 7

ARMS = ["base_cls", "reg_qmatch", "reg_qtest", "reg_zero", "hybrid"]
PRIMARY_ARM = "reg_qmatch"

INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_PATH = ROOT / "scripts" / "walk_forward_canonical.py"
DEFAULT_OUTPUT = Path(__file__).with_name("regression_signal_ab_report.md")


# ---------------------------------------------------------------------------
# Canonical module (read-only import) for the reproduction check
# ---------------------------------------------------------------------------
def _load_canonical() -> Any:
    spec = importlib.util.spec_from_file_location("walk_forward_canonical", CANONICAL_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import {CANONICAL_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# Strategy arms
# ---------------------------------------------------------------------------
def band_positions(enter: np.ndarray, exit_: np.ndarray) -> np.ndarray:
    """Hysteresis state machine: enter when flat and ``enter``, exit when long and ``exit``."""
    state = 0
    out = np.zeros(len(enter), dtype=int)
    for i, (e, x) in enumerate(zip(enter, exit_)):
        if state == 0 and bool(e):
            state = 1
        elif state == 1 and bool(x):
            state = 0
        out[i] = state
    return out


def _quantile_threshold(scores: np.ndarray, rate: float) -> float:
    """Threshold leaving fraction ``rate`` of ``scores`` above it."""
    if not np.isfinite(rate) or rate <= 0:
        return float("inf")
    if rate >= 1:
        return -float("inf")
    return float(np.quantile(scores, 1.0 - rate))


# ---------------------------------------------------------------------------
# Per-fold strategy accounting (canonical conventions)
# ---------------------------------------------------------------------------
def strategy_metrics(positions: np.ndarray, close: np.ndarray, cost_per_side: float) -> dict[str, float]:
    """Shift-1 strategy return: position of day t earns the close-to-close return t -> t+1.

    Cost is charged on position changes between consecutive days inside the
    fold (same convention as ``walk_forward_framework.walk_forward_validate``:
    the first day of a fold is not a charged change).
    """
    positions = np.asarray(positions, dtype=int)
    prices = np.asarray(close, dtype=float)
    if len(positions) < 2:
        return {"net": 0.0, "gross": 0.0, "cost": 0.0, "changes": 0.0, "cash_frac": 1.0, "long_frac": 0.0}
    held = positions[:-1]
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(held * daily))
    changes = int(np.sum(positions[1:] != positions[:-1]))
    cost = changes * cost_per_side
    return {
        "net": float(gross - cost),
        "gross": gross,
        "cost": float(cost),
        "changes": float(changes),
        "cash_frac": float(np.mean(held == 0)),
        "long_frac": float(np.mean(held == 1)),
    }


def _pos_proba(model: RandomForestClassifier, X: pd.DataFrame, cls: int) -> np.ndarray:
    classes = list(model.classes_)
    proba = np.asarray(model.predict_proba(X))
    if cls not in classes:
        return np.zeros(len(X))
    return proba[:, classes.index(cls)]


def _safe_auc(y: np.ndarray, score: np.ndarray) -> float:
    y = np.asarray(y)
    if len(np.unique(y)) < 2:
        return float("nan")
    return float(roc_auc_score(y, score))


def _safe_pearson(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def _safe_spearman(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return float("nan")
    return float(sps.spearmanr(a, b).statistic)


def _safe_r2(y: np.ndarray, pred: np.ndarray) -> float:
    y = np.asarray(y, dtype=float)
    if len(y) < 2 or np.std(y) == 0:
        return float("nan")
    return float(r2_score(y, pred))


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def load_prepared(canonical: Any, path: Path) -> tuple[pd.DataFrame, list[str], pd.Series]:
    """Canonical frame prep + exact r_5d reconstruction for every retained row.

    The interim CSV fills the last 5 ``target`` values with 0 even though the
    5-day future is unknowable there, so canonical ``_prepare_frame`` keeps
    them. ``r_5d`` cannot be reconstructed for those rows and they are dropped
    here (at most the final 5 rows; the fold cap never reaches them, and the
    reproduction check verifies the fold spans against canonical).
    """
    df, feature_cols = canonical.load_ticker_frame(path)
    prep = canonical._prepare_frame(df, feature_cols)
    full = df.copy()
    full["timestamp"] = pd.to_datetime(full["timestamp"])
    full = full.sort_values("timestamp").set_index("timestamp")
    r5_full = full["close"].shift(-TARGET_HORIZON) / full["close"] - 1.0
    r5 = r5_full.reindex(prep.index)
    keep = r5.notna()
    prep = prep.loc[keep]
    r5 = r5.loc[keep]
    mismatch = int(np.sum(((r5 > 0.02).astype(int) != prep["target"].astype(int))))
    if mismatch:
        raise RuntimeError(f"{path.name}: r_5d reconstruction disagrees with target on {mismatch} rows")
    return prep, feature_cols, r5


# ---------------------------------------------------------------------------
# Walk-forward loop (same splits as the canonical framework, all arms paired)
# ---------------------------------------------------------------------------
def run_ticker(
    ticker: str,
    prep: pd.DataFrame,
    feature_cols: list[str],
    r5: pd.Series,
    *,
    train_size: int,
    test_size: int,
    step_size: int,
    embargo: int,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    max_folds: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[np.ndarray], list[np.ndarray]]:
    n = len(prep)
    r5v = r5.to_numpy(dtype=float)
    y2 = prep["target"].to_numpy()
    ypos = (r5v > 0).astype(int)
    arm_rows: list[dict[str, Any]] = []
    model_rows: list[dict[str, Any]] = []
    pooled_pred: list[np.ndarray] = []
    pooled_r5: list[np.ndarray] = []
    start = 0
    fold = 0
    while fold < max_folds and start + train_size + embargo + test_size <= n:
        tr_lo = start
        te_lo = start + train_size + embargo
        te_hi = te_lo + test_size
        train = prep.iloc[tr_lo : tr_lo + train_size]
        test = prep.iloc[te_lo:te_hi]
        Xtr, Xte = train[feature_cols], test[feature_cols]

        rf2 = RandomForestClassifier(
            n_estimators=n_estimators, random_state=seed, n_jobs=-1, class_weight="balanced"
        ).fit(Xtr, y2[tr_lo : tr_lo + train_size])
        reg = RandomForestRegressor(
            n_estimators=n_estimators,
            min_samples_leaf=REG_MIN_SAMPLES_LEAF,
            random_state=seed,
            n_jobs=-1,
        ).fit(Xtr, r5v[tr_lo : tr_lo + train_size])

        p2 = _pos_proba(rf2, Xte, 1)
        pred_te = np.asarray(reg.predict(Xte), dtype=float)
        pred_tr = np.asarray(reg.predict(Xtr), dtype=float)  # in-sample, threshold calibration only

        base_pos = band_positions(p2 >= ENTER_P2, p2 <= EXIT_P2)
        base_rate = float(np.mean(base_pos[:-1]))  # base's long/entry rate on the fold
        thr_qmatch = _quantile_threshold(pred_tr, base_rate)
        thr_qtest = _quantile_threshold(pred_te, base_rate)

        positions = {
            "base_cls": base_pos,
            "reg_qmatch": (pred_te > thr_qmatch).astype(int),
            "reg_qtest": (pred_te > thr_qtest).astype(int),
            "reg_zero": (pred_te > 0).astype(int),
            "hybrid": band_positions(p2 >= ENTER_P2, pred_te <= 0),
        }
        close = test["close"].to_numpy(dtype=float)
        for name in ARMS:
            m = strategy_metrics(positions[name], close, cost_per_side)
            arm_rows.append(
                {
                    "ticker": ticker,
                    "fold": fold,
                    "test_start": test.index[0],
                    "test_end": test.index[-1],
                    "arm": name,
                    **m,
                }
            )

        r5_te = r5v[te_lo:te_hi]
        y2_te = y2[te_lo:te_hi]
        ypos_te = ypos[te_lo:te_hi]
        preds2 = np.asarray(rf2.predict(Xte))
        m_argmax = strategy_metrics(preds2, close, cost_per_side)
        model_rows.append(
            {
                "ticker": ticker,
                "fold": fold,
                "test_start": test.index[0],
                "test_end": test.index[-1],
                "accuracy_argmax": float(np.mean(preds2 == y2_te)),
                "auc_base2": _safe_auc(y2_te, p2),
                "auc_reg2": _safe_auc(y2_te, pred_te),
                "auc_reg0": _safe_auc(ypos_te, pred_te),
                "ic": _safe_spearman(pred_te, r5_te),
                "pearson": _safe_pearson(pred_te, r5_te),
                "r2_fold": _safe_r2(r5_te, pred_te),
                "base_rate": base_rate,
                "reg_qmatch_long": float(np.mean(positions["reg_qmatch"][:-1] == 1)),
                "reg_qtest_long": float(np.mean(positions["reg_qtest"][:-1] == 1)),
                "net_argmax": m_argmax["net"],
                "cost_argmax": m_argmax["cost"],
                "changes_argmax": m_argmax["changes"],
            }
        )
        pooled_pred.append(pred_te)
        pooled_r5.append(r5_te)
        fold += 1
        start += step_size
    return arm_rows, model_rows, pooled_pred, pooled_r5


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
def paired_stats(net_wide: pd.DataFrame, arm: str, base: str = "base_cls") -> dict[str, float]:
    pair = net_wide[[base, arm]].dropna()
    d = (pair[arm] - pair[base]).to_numpy()
    out = {
        "n": int(len(d)),
        "delta_mean": float(np.mean(d)) if len(d) else float("nan"),
        "delta_std": float(np.std(d, ddof=1)) if len(d) > 1 else float("nan"),
        "t": float("nan"),
        "p": float("nan"),
    }
    if len(d) > 1 and np.std(d, ddof=1) > 0:
        res = sps.ttest_rel(pair[arm], pair[base])
        out["t"] = float(res.statistic)
        out["p"] = float(res.pvalue)
    return out


def summarize_arm(fold_df: pd.DataFrame, arm: str) -> dict[str, float]:
    sub = fold_df.loc[fold_df["arm"] == arm]
    s = sub["net"]
    return {
        "mean": float(s.mean()),
        "std": float(s.std(ddof=1)),
        "worst": float(s.min()),
        "median": float(s.median()),
        "trades": float(sub["changes"].mean()),
        "cash": float(sub["cash_frac"].mean()),
        "long": float(sub["long_frac"].mean()),
        "folds": int(len(s)),
    }


def per_ticker_delta(net_wide: pd.DataFrame, arm: str, base: str = "base_cls") -> pd.Series:
    d = (net_wide[arm] - net_wide[base]).dropna()
    return d.groupby(level="ticker").mean()


def ic_stats(model_df: pd.DataFrame) -> dict[str, float]:
    s = model_df["ic"].dropna()
    out = {
        "mean": float(s.mean()) if len(s) else float("nan"),
        "std": float(s.std(ddof=1)) if len(s) > 1 else float("nan"),
        "n": int(len(s)),
        "frac_pos": float((s > 0).mean()) if len(s) else float("nan"),
        "t": float("nan"),
        "p": float("nan"),
    }
    if len(s) > 1 and s.std(ddof=1) > 0:
        res = sps.ttest_1samp(s, 0.0)
        out["t"] = float(res.statistic)
        out["p"] = float(res.pvalue)
    return out


def pooled_stats(preds: list[np.ndarray], r5s: list[np.ndarray]) -> dict[str, float]:
    if not preds:
        return {"n": 0, "r2": float("nan"), "pearson": float("nan"), "spearman": float("nan")}
    pred = np.concatenate(preds)
    r5 = np.concatenate(r5s)
    return {
        "n": int(len(pred)),
        "r2": _safe_r2(r5, pred),
        "pearson": _safe_pearson(pred, r5),
        "spearman": _safe_spearman(pred, r5),
    }


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def _f(x: float, nd: int = 4) -> str:
    return "—" if x is None or not np.isfinite(x) else f"{x:.{nd}f}"


def _bps(x: float) -> str:
    return "—" if not np.isfinite(x) else f"{x * 10000:+.0f} bps"


def render_report(
    *,
    arm_folds: pd.DataFrame,
    model_folds: pd.DataFrame,
    net_wide: pd.DataFrame,
    repro: pd.DataFrame,
    label_rates: pd.DataFrame,
    pooled_ticker: dict[str, dict[str, float]],
    pooled_all: dict[str, float],
    tickers: list[str],
    folds_per_ticker: dict[str, int],
    args: argparse.Namespace,
    runtime_s: float,
) -> str:
    lines: list[str] = []
    lines.append("# Regression signal A/B — continuous r_5d vs binary P(r_5d > 2%)")
    lines.append("")
    lines.append(
        "> The production signal is a binary classifier traded with a 0.6/0.4 band. A regression on the "
        "continuous 5-day forward return has never been A/B'd in this campaign. Question: does predicted "
        "magnitude order the future better than P(>2%), and does it improve the exit?"
    )
    lines.append("")
    lines.append("## Method")
    lines.append("")
    lines.append(
        f"- Walk-forward identical to `scripts/walk_forward_canonical.py`: rolling train={args.train_size}, "
        f"test={args.test_size}, step={args.step_size}, **embargo={args.embargo}** (>= 5-day label horizon), "
        f"classifier RF{args.n_estimators} `class_weight='balanced'`, **{args.cost_per_side * 10000:.0f} bps per side**, "
        "positions shifted 1 day (close t -> return t+1)."
    )
    lines.append(
        f"- Fold cap **{args.max_folds} per ticker** (runtime; rolling only looks backwards, so these are the first "
        f"folds of the full run). Same folds for every arm. Tickers: {', '.join(tickers)}."
    )
    lines.append(
        f"- Regressor: `RandomForestRegressor(n_estimators={args.n_estimators}, "
        f"min_samples_leaf={REG_MIN_SAMPLES_LEAF}, random_state={args.seed})` on `r_5d`. Leaf size 40 is what the "
        "production regression (`inversion/models/train_regression.py`) defines; the rest are sklearn defaults."
    )
    lines.append(
        "- Cost counts position changes between consecutive days inside the fold (canonical framework convention; "
        "an entry on the fold's first day is not charged)."
    )
    lines.append("")
    lines.append("### Arms and matching")
    lines.append("")
    lines.append("| arm | enter | exit | role |")
    lines.append("|---|---|---|---|")
    lines.append("| base_cls | p2 >= 0.6 | p2 <= 0.4 | canonical band |")
    lines.append("| reg_qmatch | pred_r > train-window quantile at base's long rate | pred_r <= same threshold | **primary, pre-registered** |")
    lines.append("| reg_qtest | pred_r > test-window quantile at base's long rate | pred_r <= same threshold | diagnostic: exact equal exposure |")
    lines.append("| reg_zero | pred_r > 0 | pred_r <= 0 | fixed zero threshold |")
    lines.append("| hybrid | p2 >= 0.6 | pred_r <= 0 | regression exit instead of the 0.4 band |")
    lines.append("")
    lines.append(
        "`reg_qmatch` calibrates its threshold on the regressor's in-sample train predictions; base's long rate "
        "comes from base's positions on the fold (an evaluation-time exposure match, not a tradable rule). "
        "`reg_qtest` is the same idea using the test predictions, which forces the exposure to match exactly."
    )
    lines.append("")
    lines.append(
        f"**Pre-stated bar** (written before running, never moved): the regression adds value only if the primary "
        f"arm (`{PRIMARY_ARM}`) reaches **net delta >= {BAR_DELTA * 10000:+.0f} bps/fold AND paired t >= {BAR_T:.0f} "
        f"AND >= {BAR_TICKERS}/7 tickers positive**. The IC and R2 are diagnostics, not pass/fail criteria."
    )
    lines.append("")
    lines.append("## Data and label base rates")
    lines.append("")
    lines.append("| ticker | rows (prepared) | folds run | P(r>2%) | P(r>0) | P(r<0) |")
    lines.append("|---|---|---|---|---|---|")
    for t in tickers:
        r = label_rates.loc[t]
        lines.append(
            f"| {t} | {int(r['rows'])} | {folds_per_ticker.get(t, 0)} | {_f(r['p_up'], 3)} | {_f(r['p_pos'], 3)} "
            f"| {_f(r['p_down'], 3)} |"
        )
    lines.append("")
    lines.append("## Exact reproduction of the canonical runner")
    lines.append("")
    lines.append(
        "The rolling loop is re-run with the canonical argmax strategy and compared fold by fold against "
        "`scripts/walk_forward_canonical.run_walk_forward_for_frame` (same prep, windows and cost) on the same "
        "tickers and fold cap. This verifies the fold structure that every arm builds on; `base_cls` itself uses "
        "the 0.6/0.4 band, so its numbers legitimately differ from the canonical argmax strategy."
    )
    lines.append("")
    lines.append("| check | max abs diff | folds | verdict |")
    lines.append("|---|---|---|---|")
    for _, r in repro.iterrows():
        lines.append(f"| {r['check']} | {_f(r['max_abs_diff'], 6)} | {int(r['n'])} | {r['verdict']} |")
    lines.append("")
    lines.append("## Headline (pooled over folds)")
    lines.append("")
    lines.append(
        "| arm | net mean/fold | net std | worst fold | median | Δ vs base | paired t (p) | tickers Δ>0 | trades/fold | cash frac | long frac |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name in ARMS:
        s = summarize_arm(arm_folds, name)
        ps = paired_stats(net_wide, name)
        td = per_ticker_delta(net_wide, name)
        n_pos = int((td > 0).sum())
        t_cell = f"{_f(ps['t'])} ({_f(ps['p'], 4)})" if name != "base_cls" else "—"
        ticker_cell = f"{n_pos}/{len(td)}" if name != "base_cls" else "—"
        lines.append(
            f"| {name} | {_f(s['mean'])} | {_f(s['std'])} | {_f(s['worst'])} | {_f(s['median'])} "
            f"| {_bps(ps['delta_mean'] if name != 'base_cls' else 0.0)} | {t_cell} | {ticker_cell} "
            f"| {_f(s['trades'], 2)} | {_f(s['cash'], 3)} | {_f(s['long'], 3)} |"
        )
    lines.append("")
    lines.append(
        "Δ is the mean paired per-fold difference (arm − base) on the same folds; `tickers Δ>0` counts tickers "
        "whose mean paired delta is positive. Folds are non-overlapping within a ticker but contemporaneous across "
        "tickers, so the pooled t is optimistic; the ticker count and the per-ticker table are the stricter read."
    )
    s_base = summarize_arm(arm_folds, "base_cls")
    s_qmatch = summarize_arm(arm_folds, PRIMARY_ARM)
    s_qtest = summarize_arm(arm_folds, "reg_qtest")
    lines.append(
        f"Match quality (the apples-to-apples part): base trades {s_base['trades']:.2f}/fold at {s_base['long']:.3f} "
        f"long fraction; `{PRIMARY_ARM}` trades {s_qmatch['trades']:.2f}/fold at {s_qmatch['long']:.3f}. "
        f"`reg_qtest` matches exposure exactly but, without hysteresis, trades {s_qtest['trades'] / max(s_base['trades'], 1e-9):.1f}x "
        "as often, so its cost drag is part of its result."
    )
    lines.append("")
    lines.append("## Regression diagnostics: does predicted r_5d order the future at all?")
    lines.append("")
    ic = ic_stats(model_folds)
    lines.append(
        f"- **Spearman IC per fold** (predicted return vs realized r_5d): mean **{_f(ic['mean'])}**, "
        f"std {_f(ic['std'])}, t = **{_f(ic['t'], 2)}** (p = {_f(ic['p'], 4)}), n = {ic['n']} folds, "
        f"{_f(ic['frac_pos'] * 100, 1)}% positive. A t of 2 or less means the ordering is not distinguishable from noise."
    )
    lines.append(
        f"- **Pooled OOS R2** (all test predictions): **{_f(pooled_all['r2'])}**  |  Pearson {_f(pooled_all['pearson'])}  "
        f"|  Spearman {_f(pooled_all['spearman'])}  (n = {pooled_all['n']}). Negative R2 = the regression is worse "
        "than predicting the mean in squared error; a positive Spearman would still mean the *ranking* carries signal."
    )
    r2_folds = model_folds["r2_fold"].dropna()
    lines.append(
        f"- **Per-fold R2**: mean {_f(r2_folds.mean())}, median {_f(r2_folds.median())}, "
        f"{_f(float((r2_folds > 0).mean()) * 100, 1)}% of {len(r2_folds)} folds positive. The gap between the mean "
        "per-fold IC and the pooled Spearman is expected: each fold has its own prediction scale, so pooling "
        "mixes regimes while the per-fold IC only asks whether the ordering is right inside each block."
    )
    lines.append("")
    lines.append("| model | score | label | AUC mean | folds |")
    lines.append("|---|---|---|---|---|")
    for col, score, label in [
        ("auc_base2", "p2 (base)", "r>2%"),
        ("auc_reg2", "pred_r", "r>2%"),
        ("auc_reg0", "pred_r", "r>0"),
    ]:
        s = model_folds[col].dropna()
        lines.append(f"| {score} | {score} | {label} | {_f(s.mean())} | {len(s)} |")
    lines.append("")
    lines.append(
        "`pred_r` as the score for the r>2% label is the comparable number: same label and folds as base's p2 AUC."
    )
    lines.append("")
    lines.append("## Per-ticker")
    lines.append("")
    lines.append("| ticker | folds | IC mean | AUC p2 | AUC pred_r | R2 pooled | Pearson pooled | Spearman pooled | net base | net qmatch | net qtest | net zero | net hybrid | Δ qmatch−base |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    per_ticker_net = net_wide.groupby(level="ticker").mean()
    delta_q = per_ticker_delta(net_wide, "reg_qmatch")
    for t in per_ticker_net.index:
        pp = pooled_ticker[t]
        ic_t = model_folds.loc[model_folds["ticker"] == t, "ic"].mean()
        auc_base = model_folds.loc[model_folds["ticker"] == t, "auc_base2"].mean()
        auc_reg = model_folds.loc[model_folds["ticker"] == t, "auc_reg2"].mean()
        lines.append(
            f"| {t} | {folds_per_ticker.get(t, 0)} | {_f(ic_t)} | {_f(auc_base)} | {_f(auc_reg)} | {_f(pp['r2'])} "
            f"| {_f(pp['pearson'])} | {_f(pp['spearman'])} | {_f(per_ticker_net.loc[t, 'base_cls'])} "
            f"| {_f(per_ticker_net.loc[t, 'reg_qmatch'])} | {_f(per_ticker_net.loc[t, 'reg_qtest'])} "
            f"| {_f(per_ticker_net.loc[t, 'reg_zero'])} | {_f(per_ticker_net.loc[t, 'hybrid'])} "
            f"| {_bps(delta_q.get(t, float('nan')))} |"
        )
    lines.append("")

    # Verdict
    ps_primary = paired_stats(net_wide, PRIMARY_ARM)
    td_primary = per_ticker_delta(net_wide, PRIMARY_ARM)
    n_pos = int((td_primary > 0).sum())
    cond_delta = bool(ps_primary["delta_mean"] >= BAR_DELTA)
    cond_t = bool(ps_primary["t"] >= BAR_T)
    cond_tickers = bool(n_pos >= BAR_TICKERS)
    passed = cond_delta and cond_t and cond_tickers
    ps_hybrid = paired_stats(net_wide, "hybrid")
    ps_zero = paired_stats(net_wide, "reg_zero")
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        "Prior (before running): magnitude is harder than direction, so a small positive IC is plausible but a net "
        "lift over the classifier is unlikely. The IC is reported as the diagnostic for whether a magnitude signal "
        "exists at all in this project."
    )
    lines.append("")
    lines.append(
        f"Primary `{PRIMARY_ARM}`: Δ = {_bps(ps_primary['delta_mean'])}/fold (bar >= {BAR_DELTA * 10000:+.0f} → "
        f"{'PASS' if cond_delta else 'FAIL'}), paired t = {_f(ps_primary['t'], 2)} (bar >= {BAR_T:.0f} → "
        f"{'PASS' if cond_t else 'FAIL'}), tickers positive = {n_pos}/{len(td_primary)} (bar >= {BAR_TICKERS} → "
        f"{'PASS' if cond_tickers else 'FAIL'})."
    )
    lines.append(
        f"Secondary: `reg_zero` Δ = {_bps(ps_zero['delta_mean'])} (t = {_f(ps_zero['t'], 2)}); "
        f"`hybrid` Δ = {_bps(ps_hybrid['delta_mean'])} (t = {_f(ps_hybrid['t'], 2)})."
    )
    lines.append("")
    if passed:
        lines.append(
            "**The pre-stated bar is met.** The regression signal is validated as a candidate; it still needs an "
            "independent period or ticker set before any production change."
        )
    else:
        lines.append(
            "**The pre-stated bar is NOT met: the regression does not add value over the binary classifier in "
            "this A/B.** That does not prove the idea wrong, but nothing here justifies a production change."
        )
    if np.isfinite(ic["mean"]) and ic["mean"] > 0 and np.isfinite(ic["t"]) and ic["t"] >= BAR_T:
        lines.append(
            f"The IC is the interesting part: mean {_f(ic['mean'])} with t = {_f(ic['t'], 2)} says the regression "
            "*does* order the 5-day returns out-of-sample even if trading it at these costs does not pay."
        )
    else:
        lines.append(
            f"The IC diagnostic is the honest limit: mean {_f(ic['mean'])} with t = {_f(ic['t'], 2)} is not "
            "distinguishable from noise, so there is no magnitude signal here to convert into trades."
        )
    lines.append("")
    lines.append("## Runtime")
    lines.append("")
    n_folds = len(net_wide)
    lines.append(
        f"{runtime_s:.1f}s for {n_folds} folds x {len(ARMS)} arms x 2 RFs (classifier + regressor) "
        f"(RF{args.n_estimators}, {args.n_jobs} jobs), including the canonical reproduction re-run."
    )
    lines.append("")
    lines.append("## Reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/regression_signal_ab.py")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tickers", nargs="*", default=None)
    p.add_argument("--interim-dir", type=Path, default=INTERIM_DIR)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--max-folds", type=int, default=MAX_FOLDS)
    p.add_argument("--train-size", type=int, default=TRAIN_SIZE)
    p.add_argument("--test-size", type=int, default=TEST_SIZE)
    p.add_argument("--step-size", type=int, default=STEP_SIZE)
    p.add_argument("--embargo", type=int, default=EMBARGO)
    p.add_argument("--cost-per-side", type=float, default=COST_PER_SIDE)
    p.add_argument("--n-estimators", type=int, default=N_ESTIMATORS)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--n-jobs", type=int, default=-1, help="Recorded in the report; RFs use n_jobs=-1.")
    p.add_argument("--skip-repro", action="store_true", help="Skip the canonical reproduction check (faster).")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if args.embargo < TARGET_HORIZON:
        raise SystemExit(f"embargo={args.embargo} < horizon={TARGET_HORIZON}")
    t0 = time.perf_counter()

    canonical = _load_canonical()
    files = canonical.discover_ticker_files(args.interim_dir, args.tickers)
    if not files:
        raise SystemExit(f"no features_*_ml_ready.csv in {args.interim_dir}")

    arm_folds: list[dict[str, Any]] = []
    model_folds: list[dict[str, Any]] = []
    repro_rows: list[dict[str, Any]] = []
    label_rows: list[dict[str, Any]] = []
    pooled_ticker_pred: dict[str, list[np.ndarray]] = {}
    pooled_ticker_r5: dict[str, list[np.ndarray]] = {}
    folds_per_ticker: dict[str, int] = {}
    tickers: list[str] = []

    for ticker, path in files.items():
        prep, feature_cols, r5 = load_prepared(canonical, path)
        tickers.append(ticker)
        label_rows.append(
            {
                "ticker": ticker,
                "rows": len(prep),
                "p_up": float((r5 > 0.02).mean()),
                "p_pos": float((r5 > 0).mean()),
                "p_down": float((r5 < 0).mean()),
            }
        )
        a_rows, m_rows, preds, r5s = run_ticker(
            ticker,
            prep,
            feature_cols,
            r5,
            train_size=args.train_size,
            test_size=args.test_size,
            step_size=args.step_size,
            embargo=args.embargo,
            cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators,
            seed=args.seed,
            max_folds=args.max_folds,
        )
        arm_folds.extend(a_rows)
        model_folds.extend(m_rows)
        pooled_ticker_pred[ticker] = preds
        pooled_ticker_r5[ticker] = r5s
        folds_per_ticker[ticker] = len({r["fold"] for r in a_rows})

        if not args.skip_repro:
            ref = canonical.run_walk_forward_for_frame(
                prep,
                feature_cols,
                ticker=ticker,
                train_size=args.train_size,
                test_size=args.test_size,
                step_size=args.step_size,
                embargo=args.embargo,
                horizon=TARGET_HORIZON,
                cost_per_side=args.cost_per_side,
                n_estimators=args.n_estimators,
                random_state=args.seed,
                max_folds=args.max_folds,
            )
            mine = pd.DataFrame(m_rows)
            if len(ref) != len(mine):
                raise RuntimeError(f"{ticker}: canonical {len(ref)} folds vs mine {len(mine)}")
            span_ok = bool(
                (pd.to_datetime(ref["test_start"]).to_numpy() == pd.to_datetime(mine["test_start"]).to_numpy()).all()
                and (pd.to_datetime(ref["test_end"]).to_numpy() == pd.to_datetime(mine["test_end"]).to_numpy()).all()
            )
            for check, a, b in [
                ("test span (start/end index)", 1.0 if span_ok else 0.0, 1.0),
                ("accuracy", ref["accuracy"].to_numpy(), mine["accuracy_argmax"].to_numpy()),
                ("AUC", ref["auc"].to_numpy(), mine["auc_base2"].to_numpy()),
                ("strategy net", ref["strategy_return_net"].to_numpy(), mine["net_argmax"].to_numpy()),
                ("cost", ref["cost"].to_numpy(), mine["cost_argmax"].to_numpy()),
                ("position changes", ref["position_changes"].to_numpy(), mine["changes_argmax"].to_numpy()),
            ]:
                a = np.asarray(a, dtype=float)
                b = np.asarray(b, dtype=float)
                finite = np.isfinite(a) & np.isfinite(b)
                diff = float(np.max(np.abs(a[finite] - b[finite]))) if finite.any() else float("nan")
                ok = span_ok and (diff < 1e-9)
                repro_rows.append(
                    {
                        "check": check,
                        "max_abs_diff": diff,
                        "n": int(finite.sum()),
                        "verdict": "OK" if ok else "MISMATCH",
                    }
                )

    arm_df = pd.DataFrame(arm_folds)
    model_df = pd.DataFrame(model_folds)
    net_wide = arm_df.pivot_table(index=["ticker", "fold"], columns="arm", values="net", aggfunc="first")
    net_wide = net_wide[[a for a in ARMS if a in net_wide.columns]]
    repro_df = pd.DataFrame(repro_rows)
    if not repro_df.empty:
        repro_df = (
            repro_df.groupby("check", sort=False)
            .agg(
                max_abs_diff=("max_abs_diff", "max"),
                n=("n", "sum"),
                verdict=("verdict", lambda s: "OK" if (s == "OK").all() else "MISMATCH"),
            )
            .reset_index()
        )
    label_df = pd.DataFrame(label_rows).set_index("ticker").loc[tickers]

    pooled_ticker = {
        t: pooled_stats(pooled_ticker_pred[t], pooled_ticker_r5[t]) for t in tickers
    }
    pooled_all = pooled_stats(
        [p for t in tickers for p in pooled_ticker_pred[t]],
        [r for t in tickers for r in pooled_ticker_r5[t]],
    )

    runtime = time.perf_counter() - t0
    report = render_report(
        arm_folds=arm_df,
        model_folds=model_df,
        net_wide=net_wide,
        repro=repro_df,
        label_rates=label_df,
        pooled_ticker=pooled_ticker,
        pooled_all=pooled_all,
        tickers=tickers,
        folds_per_ticker=folds_per_ticker,
        args=args,
        runtime_s=runtime,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"folds/ticker={folds_per_ticker} arms={len(ARMS)} runtime={runtime:.1f}s")
    print(f"report written to {args.output}")
    ic = ic_stats(model_df)
    print(f"reg IC mean={ic['mean']:+.4f} t={ic['t']:.2f} | pooled R2={pooled_all['r2']:+.4f} spearman={pooled_all['spearman']:+.4f}")
    ps = paired_stats(net_wide, PRIMARY_ARM)
    print(f"primary {PRIMARY_ARM}: delta={ps['delta_mean']:+.4f}/fold t={ps['t']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
