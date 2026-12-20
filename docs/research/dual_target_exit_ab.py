"""Dual-target exit A/B: does a second RF on P(r_5d > 0) fix the exit band?

Audit P1-1 (docs, fix committed in ``inversion/trading/signals.py``): the
binary target is ``1 if close(t+5)/close(t) - 1 > 2% else 0``, so class 0
("NOT >2% in 5d") also contains +1% rises, flat days and mild gains. The exit
band ``p2 <= 0.4`` therefore fires on "not strongly bullish", not on
"bearish". The untested fix idea: train a SECOND RF on ``r_5d > 0`` (positive
return, base rate ~55%) and drive the EXIT decision with P(r>0) instead of
``1 - P(>2%)``.

Experiment (walk-forward, same folds for every arm, paired comparison):

- Data: ``data/interim/features_<TICKER>_ml_ready.csv`` (36 known features,
  ``inversion.models.constants.available_feature_cols``).
- Windows (canonical ``scripts/walk_forward_canonical.py``): rolling
  train=500 / test=63 / step=63, **embargo=5 rows** (>= 5-day label horizon),
  RF100 ``class_weight="balanced"`` retrained per fold, **15 bps per side**,
  positions shifted 1 day (decided at close t, earn t -> t+1).
- Fold cap: **16 folds per ticker** (7 tickers -> up to 112 folds), documented
  to keep runtime sane. Rolling only looks backwards, so these are exactly the
  first 16 folds of the full run.
- Three RFs per fold, same X, different labels:
    * p2      : target (r_5d > 2%)
    * p_pos   : (r_5d > 0)
    * p_up / p_down : 3-class label, down = r_5d < 0, neutral = 0 <= r_5d <= 2%,
      up = r_5d > 2% (up is exactly target=1; down+neutral = target=0).

Arms (state machine with hysteresis, flat at fold start; entry on day 1 is
not charged because the canonical cost convention only counts changes between
consecutive days inside the fold):

1. base       : enter p2 >= 0.6, exit p2 <= 0.4  (signals.py default band)
2. dual-exit  : enter p2 >= 0.6, exit p_pos <= T (T = 0.40 / 0.45 / 0.50;
                primary pre-registered T = 0.45)
3. dual-both  : enter p_pos >= 0.55 AND p2 >= 0.55, exit p_pos <= 0.45
4. three-class: enter p_up >= 0.6, exit p_down >= 0.45 (primary; the point of
                the 3-class model is separating down from neutral), plus the
                "equivalent" variant enter p_up >= 0.6, exit p_up <= 0.4.

Pre-registration (written before running): the primary arm is
``dual_exit_045``; the fix idea passes only with **net delta >= +50 bps/fold
AND paired t >= 2 AND >= 4/7 tickers with positive delta**. Threshold
sensitivity (0.40/0.45/0.50) is reported but never replaces the primary.

Metrics per fold: net return, std, worst fold, position changes ("trades"),
cash fraction, paired t vs base, AUC of each model, per-ticker table.

Read-only imports only. Writes exactly one file: the markdown report next to
this script. Exit code 0 on success.

Usage:
    uv run python docs/research/dual_target_exit_ab.py
    uv run python docs/research/dual_target_exit_ab.py --tickers AAPL MSFT --max-folds 8
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy import stats as sps
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.models.constants import available_feature_cols  # noqa: E402

# ---------------------------------------------------------------------------
# Canonical knobs (scripts/walk_forward_canonical.py) + pre-registered arms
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
EXIT_POS_PRIMARY = 0.45
EXIT_POS_GRID = (0.40, 0.45, 0.50)
ENTER_POS_BOTH = 0.55
ENTER_P2_BOTH = 0.55
EXIT_POS_BOTH = 0.45
ENTER_UP_3C = 0.6
EXIT_DOWN_3C_PRIMARY = 0.45
EXIT_DOWN_3C_GRID = (0.40, 0.45, 0.50)

# Pre-stated bar for "the fix idea works".
BAR_DELTA = 0.005  # +50 bps per fold
BAR_T = 2.0
BAR_TICKERS = 4  # of 7

INTERIM_DIR = ROOT / "data" / "interim"
CANONICAL_PATH = ROOT / "scripts" / "walk_forward_canonical.py"
DEFAULT_OUTPUT = Path(__file__).with_name("dual_target_exit_ab_report.md")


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


ArmFn = Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray], np.ndarray]


def arm_base(p2: np.ndarray, _pp: np.ndarray, _pu: np.ndarray, _pd: np.ndarray) -> np.ndarray:
    return band_positions(p2 >= ENTER_P2, p2 <= EXIT_P2)


def arm_dual_exit(threshold: float) -> ArmFn:
    def run(p2: np.ndarray, pp: np.ndarray, _pu: np.ndarray, _pd: np.ndarray) -> np.ndarray:
        return band_positions(p2 >= ENTER_P2, pp <= threshold)

    return run


def arm_dual_both(p2: np.ndarray, pp: np.ndarray, _pu: np.ndarray, _pd: np.ndarray) -> np.ndarray:
    return band_positions((pp >= ENTER_POS_BOTH) & (p2 >= ENTER_P2_BOTH), pp <= EXIT_POS_BOTH)


def arm_three_class_down(threshold: float) -> ArmFn:
    def run(_p2: np.ndarray, _pp: np.ndarray, pu: np.ndarray, pdwn: np.ndarray) -> np.ndarray:
        return band_positions(pu >= ENTER_UP_3C, pdwn >= threshold)

    return run


def arm_three_class_equiv(_p2: np.ndarray, _pp: np.ndarray, pu: np.ndarray, _pd: np.ndarray) -> np.ndarray:
    return band_positions(pu >= ENTER_UP_3C, pu <= EXIT_P2)


def build_arms() -> dict[str, ArmFn]:
    arms: dict[str, ArmFn] = {"base": arm_base}
    for t in EXIT_POS_GRID:
        arms[f"dual_exit_{int(round(t * 100)):02d}"] = arm_dual_exit(t)
    arms["dual_both"] = arm_dual_both
    for t in EXIT_DOWN_3C_GRID:
        arms[f"three_class_down_{int(round(t * 100)):02d}"] = arm_three_class_down(t)
    arms["three_class_equiv"] = arm_three_class_equiv
    return arms


PRIMARY_ARM = "dual_exit_45"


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
        return {"net": 0.0, "gross": 0.0, "cost": 0.0, "changes": 0.0, "cash_frac": 1.0}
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


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def load_prepared(canonical: Any, path: Path) -> tuple[pd.DataFrame, list[str], pd.Series]:
    """Canonical frame prep + exact r_5d reconstruction for every retained row.

    The interim CSV fills the last 5 ``target`` values with 0 even though the
    5-day future is unknowable there, so canonical ``_prepare_frame`` keeps
    them. ``r_5d`` cannot be reconstructed for those rows and they are
    dropped here (at most the final 5 rows; the fold cap never reaches them,
    and the reproduction check verifies the fold spans against canonical).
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


def three_class_label(r5: pd.Series) -> np.ndarray:
    """0=down (r<0), 1=neutral (0<=r<=2%), 2=up (r>2%)."""
    return np.where(r5 < 0.0, 0, np.where(r5 <= 0.02, 1, 2)).astype(int)


# ---------------------------------------------------------------------------
# Walk-forward loop (same splits as the canonical framework)
# ---------------------------------------------------------------------------
def run_ticker(
    ticker: str,
    prep: pd.DataFrame,
    feature_cols: list[str],
    r5: pd.Series,
    arms: dict[str, ArmFn],
    *,
    train_size: int,
    test_size: int,
    step_size: int,
    embargo: int,
    cost_per_side: float,
    n_estimators: int,
    seed: int,
    max_folds: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    n = len(prep)
    y_pos = (r5 > 0).astype(int).to_numpy()
    y_3c = three_class_label(r5)
    arm_rows: list[dict[str, Any]] = []
    model_rows: list[dict[str, Any]] = []
    start = 0
    fold = 0
    while fold < max_folds and start + train_size + embargo + test_size <= n:
        train = prep.iloc[start : start + train_size]
        test = prep.iloc[start + train_size + embargo : start + train_size + embargo + test_size]
        Xtr, Xte = train[feature_cols], test[feature_cols]
        y2_tr = train["target"].to_numpy()
        yp_tr = y_pos[start : start + train_size]
        y3_tr = y_3c[start : start + train_size]

        rf2 = RandomForestClassifier(
            n_estimators=n_estimators, random_state=seed, n_jobs=-1, class_weight="balanced"
        ).fit(Xtr, y2_tr)
        rfp = RandomForestClassifier(
            n_estimators=n_estimators, random_state=seed, n_jobs=-1, class_weight="balanced"
        ).fit(Xtr, yp_tr)
        rf3 = RandomForestClassifier(
            n_estimators=n_estimators, random_state=seed, n_jobs=-1, class_weight="balanced"
        ).fit(Xtr, y3_tr)

        p2 = _pos_proba(rf2, Xte, 1)
        ppos = _pos_proba(rfp, Xte, 1)
        pup = _pos_proba(rf3, Xte, 2)
        pdown = _pos_proba(rf3, Xte, 0)
        close = test["close"].to_numpy(dtype=float)

        for name, fn in arms.items():
            positions = fn(p2, ppos, pup, pdown)
            m = strategy_metrics(positions, close, cost_per_side)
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

        # Canonical-argmax arm, for the exact reproduction check.
        preds2 = np.asarray(rf2.predict(Xte))
        m_argmax = strategy_metrics(preds2, close, cost_per_side)
        y2_te = test["target"].to_numpy()
        yp_te = y_pos[start + train_size + embargo : start + train_size + embargo + test_size]
        y3_te = y_3c[start + train_size + embargo : start + train_size + embargo + test_size]
        model_rows.append(
            {
                "ticker": ticker,
                "fold": fold,
                "test_start": test.index[0],
                "test_end": test.index[-1],
                "accuracy_argmax": float(np.mean(preds2 == y2_te)),
                "auc_p2_target": _safe_auc(y2_te, p2),
                "auc_ppos_pos": _safe_auc(yp_te, ppos),
                "auc_pup_target": _safe_auc(y2_te, pup),
                "auc_pdown_down": _safe_auc((yp_te == 0).astype(int), pdown),
                "net_argmax": m_argmax["net"],
                "cost_argmax": m_argmax["cost"],
                "changes_argmax": m_argmax["changes"],
            }
        )
        fold += 1
        start += step_size
    return arm_rows, model_rows


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
def paired_stats(net_wide: pd.DataFrame, arm: str, base: str = "base") -> dict[str, float]:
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
    s = fold_df.loc[fold_df["arm"] == arm, "net"]
    return {
        "mean": float(s.mean()),
        "std": float(s.std(ddof=1)),
        "worst": float(s.min()),
        "median": float(s.median()),
        "trades": float(fold_df.loc[fold_df["arm"] == arm, "changes"].mean()),
        "cash": float(fold_df.loc[fold_df["arm"] == arm, "cash_frac"].mean()),
        "folds": int(len(s)),
    }


def per_ticker_delta(net_wide: pd.DataFrame, arm: str) -> pd.Series:
    d = (net_wide[arm] - net_wide["base"]).dropna()
    return d.groupby(level="ticker").mean()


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
    arms: dict[str, ArmFn],
    repro: pd.DataFrame,
    label_rates: pd.DataFrame,
    tickers: list[str],
    folds_per_ticker: dict[str, int],
    args: argparse.Namespace,
    runtime_s: float,
) -> str:
    lines: list[str] = []
    lines.append("# Dual-target exit A/B — P(r_5d > 0) for the exit band")
    lines.append("")
    lines.append(
        "> Audit P1-1: class 0 of the canonical target is *'NOT >2% in 5d'* (it includes +1% rises), "
        "so exiting at `p2 <= 0.4` fires on *not strongly bullish*, not on *bearish*. This report "
        "tests the never-tested fix idea: a second RF on `r_5d > 0` whose P(r>0) drives the exit."
    )
    lines.append("")
    lines.append("## Method")
    lines.append("")
    lines.append(
        f"- Walk-forward identical to `scripts/walk_forward_canonical.py`: rolling train={args.train_size}, "
        f"test={args.test_size}, step={args.step_size}, **embargo={args.embargo}** (>= 5-day label horizon), "
        f"RF{args.n_estimators} `class_weight='balanced'` retrained per fold, **{args.cost_per_side * 10000:.0f} bps per side**, "
        "positions shifted 1 day (close t -> return t+1)."
    )
    lines.append(
        f"- Fold cap **{args.max_folds} per ticker** (documented runtime cap; rolling only looks backwards so these are "
        f"the first folds of the full run). Tickers: {', '.join(tickers)}."
    )
    lines.append(
        "- Three RFs per fold on the same X: `p2` on target (r>2%), `p_pos` on (r>0), and a 3-class RF with "
        "down = r<0, neutral = 0<=r<=2%, up = r>2% (`p_up` = P(up), `p_down` = P(down))."
    )
    lines.append(
        "- Arms are hysteresis state machines (enter when flat, exit when long, hold otherwise), flat at each fold "
        "start. Cost counts position changes between consecutive days inside the fold, the canonical framework "
        "convention (an entry on the fold's first day is not charged)."
    )
    lines.append("")
    lines.append("### Arms and pre-registration")
    lines.append("")
    lines.append("| arm | enter | exit | role |")
    lines.append("|---|---|---|---|")
    lines.append("| base | p2 >= 0.6 | p2 <= 0.4 | canonical signals.py band |")
    lines.append("| dual_exit_40/45/50 | p2 >= 0.6 | p_pos <= 0.40/0.45/0.50 | **primary = 0.45, pre-registered** |")
    lines.append("| dual_both | p_pos >= 0.55 AND p2 >= 0.55 | p_pos <= 0.45 | both models must agree to enter |")
    lines.append("| three_class_down_40/45/50 | p_up >= 0.6 | p_down >= 0.40/0.45/0.50 | **primary = 0.45** |")
    lines.append("| three_class_equiv | p_up >= 0.6 | p_up <= 0.4 | same band logic, 3-class p_up |")
    lines.append("")
    lines.append(
        f"**Pre-stated bar** (written before running, never moved): the fix idea passes only if the primary arm "
        f"(`{PRIMARY_ARM}`) reaches **net delta >= {BAR_DELTA * 10000:+.0f} bps/fold AND paired t >= {BAR_T:.0f} AND "
        f">= {BAR_TICKERS}/7 tickers positive**. Threshold sensitivity is descriptive only."
    )
    lines.append("")
    lines.append("## Data and label base rates")
    lines.append("")
    lines.append("| ticker | rows (prepared) | folds run | P(r>2%) | P(r>0) | P(r<0) | P(0<=r<=2%) |")
    lines.append("|---|---|---|---|---|---|---|")
    for t in tickers:
        r = label_rates.loc[t]
        lines.append(
            f"| {t} | {int(r['rows'])} | {folds_per_ticker.get(t, 0)} | {_f(r['p_up'], 3)} | {_f(r['p_pos'], 3)} "
            f"| {_f(r['p_down'], 3)} | {_f(r['p_neutral'], 3)} |"
        )
    lines.append("")
    lines.append(
        "The ~55% base rate of `r>0` (vs ~35% for `r>2%`) is why class weighting matters and why `p_pos` is a "
        "very different signal from `p2`."
    )
    lines.append("")
    lines.append("## Exact reproduction of the canonical runner")
    lines.append("")
    lines.append(
        "My rolling loop is re-run with the canonical argmax strategy and compared, fold by fold, against "
        "`scripts/walk_forward_canonical.run_walk_forward_for_frame` (same data prep, windows and cost) on the same "
        "ticker and fold cap. This verifies the fold structure that arm 1 builds on; arm 1 itself uses the "
        "0.6/0.4 band instead of argmax, so its numbers legitimately differ from the canonical argmax strategy."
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
        "| arm | net mean/fold | net std | worst fold | median | Δ vs base | paired t (p) | tickers Δ>0 | trades/fold | cash frac |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for name in arms:
        s = summarize_arm(arm_folds, name)
        ps = paired_stats(net_wide, name)
        td = per_ticker_delta(net_wide, name)
        n_pos = int((td > 0).sum())
        t_cell = f"{_f(ps['t'])} ({_f(ps['p'], 4)})" if name != "base" else "—"
        ticker_cell = f"{n_pos}/{len(td)}" if name != "base" else "—"
        lines.append(
            f"| {name} | {_f(s['mean'])} | {_f(s['std'])} | {_f(s['worst'])} | {_f(s['median'])} "
            f"| {_bps(ps['delta_mean'] if name != 'base' else 0.0)} | {t_cell} | {ticker_cell} "
            f"| {_f(s['trades'], 2)} | {_f(s['cash'], 3)} |"
        )
    lines.append("")
    lines.append(
        "Δ is the mean paired per-fold difference (arm − base) on the same folds, in return units per fold; "
        "`tickers Δ>0` counts tickers whose mean paired delta is positive."
    )
    lines.append("")
    lines.append("> Caveat: folds overlap in time across tickers, so the pooled paired t treats correlated folds as "
    "independent and is optimistic. The ticker count and the per-ticker table are the stricter read.")
    lines.append("")
    lines.append("## Model AUC (mean over folds with both classes in test)")
    lines.append("")
    lines.append("| model | score | label | AUC mean | folds |")
    lines.append("|---|---|---|---|---|")
    for col, score, label in [
        ("auc_p2_target", "p2", "r>2%"),
        ("auc_ppos_pos", "p_pos", "r>0"),
        ("auc_pup_target", "p_up", "r>2%"),
        ("auc_pdown_down", "p_down", "r<0"),
    ]:
        s = model_folds[col].dropna()
        lines.append(f"| {score} | {score} | {label} | {_f(s.mean())} | {len(s)} |")
    lines.append("")
    lines.append("## Per-ticker mean net per fold")
    lines.append("")
    header = "| ticker | " + " | ".join(arms) + " |"
    lines.append(header)
    lines.append("|---" * (len(arms) + 1) + "|")
    per_ticker_net = net_wide.groupby(level="ticker").mean()
    for t in per_ticker_net.index:
        cells = " | ".join(_f(per_ticker_net.loc[t, a]) for a in arms)
        lines.append(f"| {t} | {cells} |")
    lines.append("")
    lines.append("## Per-ticker Δ vs base (mean paired net difference)")
    lines.append("")
    lines.append("| ticker | " + " | ".join(a for a in arms if a != "base") + " |")
    lines.append("|---" * len(arms) + "|")
    for t in per_ticker_net.index:
        cells = []
        for a in arms:
            if a == "base":
                continue
            d = (net_wide[a] - net_wide["base"]).dropna()
            cells.append(_bps(float(d.loc[t].mean())) if t in d.index.get_level_values(0) else "—")
        lines.append(f"| {t} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("## Threshold sensitivity (descriptive, not the primary)")
    lines.append("")
    lines.append("| exit rule | threshold | net mean/fold | Δ vs base | paired t | tickers Δ>0 |")
    lines.append("|---|---|---|---|---|---|")
    for family, grid in (("dual_exit", EXIT_POS_GRID), ("three_class_down", EXIT_DOWN_3C_GRID)):
        for t in grid:
            name = f"{family}_{int(round(t * 100)):02d}"
            s = summarize_arm(arm_folds, name)
            ps = paired_stats(net_wide, name)
            td = per_ticker_delta(net_wide, name)
            tag = " (primary)" if t == 0.45 else ""
            lines.append(
                f"| {family} | {t:.2f}{tag} | {_f(s['mean'])} | {_bps(ps['delta_mean'])} | {_f(ps['t'])} | "
                f"{int((td > 0).sum())}/{len(td)} |"
            )
    lines.append("")

    # Verdict
    ps_primary = paired_stats(net_wide, PRIMARY_ARM)
    td_primary = per_ticker_delta(net_wide, PRIMARY_ARM)
    n_pos = int((td_primary > 0).sum())
    cond_delta = ps_primary["delta_mean"] >= BAR_DELTA
    cond_t = ps_primary["t"] >= BAR_T
    cond_tickers = n_pos >= BAR_TICKERS
    passed = cond_delta and cond_t and cond_tickers
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        f"Primary arm `{PRIMARY_ARM}`: Δ = {_bps(ps_primary['delta_mean'])}/fold (bar: >= {BAR_DELTA * 10000:+.0f} bps → "
        f"{'PASS' if cond_delta else 'FAIL'}), paired t = {_f(ps_primary['t'])} (bar: >= {BAR_T:.0f} → "
        f"{'PASS' if cond_t else 'FAIL'}), tickers positive = {n_pos}/{len(td_primary)} (bar: >= {BAR_TICKERS} → "
        f"{'PASS' if cond_tickers else 'FAIL'})."
    )
    lines.append("")
    if passed:
        lines.append(
            "**The pre-stated bar is met.** The dual-target exit is validated as a candidate; it still needs an "
            "independent period or ticker set before any production change."
        )
    else:
        lines.append(
            "**The pre-stated bar is NOT met: the dual-target exit is not validated by this A/B.** The idea is "
            "not proven wrong, but nothing here justifies replacing the exit band in production, and no threshold "
            "from the sensitivity grid is promoted post hoc."
        )
    lines.append("")
    lines.append("## Runtime")
    lines.append("")
    n_folds = len(net_wide)
    lines.append(
        f"{runtime_s:.1f}s for {n_folds} folds x {len(arms)} arms x 3 RFs "
        f"(RF{args.n_estimators}, {args.n_jobs} jobs), including the canonical reproduction re-run."
    )
    lines.append("")
    lines.append("## Reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python docs/research/dual_target_exit_ab.py")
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
    p.add_argument("--skip-repro", action="store_true", help="Skip the canonical reproduction check (slower without it).")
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

    arms = build_arms()
    arm_folds: list[dict[str, Any]] = []
    model_folds: list[dict[str, Any]] = []
    repro_rows: list[dict[str, Any]] = []
    label_rows: list[dict[str, Any]] = []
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
                "p_neutral": float(((r5 >= 0) & (r5 <= 0.02)).mean()),
            }
        )
        a_rows, m_rows = run_ticker(
            ticker,
            prep,
            feature_cols,
            r5,
            arms,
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
                ("AUC", ref["auc"].to_numpy(), mine["auc_p2_target"].to_numpy()),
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
    net_wide = net_wide[[a for a in arms if a in net_wide.columns]]
    repro_df = pd.DataFrame(repro_rows)
    if not repro_df.empty:
        # One row per check, aggregated over every ticker.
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

    runtime = time.perf_counter() - t0
    report = render_report(
        arm_folds=arm_df,
        model_folds=model_df,
        net_wide=net_wide,
        arms=arms,
        repro=repro_df,
        label_rates=label_df,
        tickers=tickers,
        folds_per_ticker=folds_per_ticker,
        args=args,
        runtime_s=runtime,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"folds/ticker={folds_per_ticker} arms={len(arms)} runtime={runtime:.1f}s")
    print(f"report written to {args.output}")
    ps = paired_stats(net_wide, PRIMARY_ARM)
    print(f"primary {PRIMARY_ARM}: delta={ps['delta_mean']:+.4f}/fold t={ps['t']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
