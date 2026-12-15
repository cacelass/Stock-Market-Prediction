#!/usr/bin/env python3
"""PAPER-0461 (arXiv:2112.05000v1, Liu et al.) — OOD uncertainty verification check.

Question
--------
The paper shows GP uncertainty rises on out-of-distribution (OOD) data while
BNN / MC-dropout uncertainty does not. This project's adapted lesson (see
``docs/knowledge/papers/2112.05000v1.md``, decision=adapt): an uncertainty /
disagreement score must be *verified* to rise under regime shift before it is
trusted for gating/sizing. This script runs that verification empirically on
this project's own data with a clearly-labelled proxy. It changes no
production code.

Design (fixed before looking at results)
----------------------------------------
Per ticker, chronological slices of ``data/interim/features_<T>_ml_ready.csv``:

- TRAIN      first 60% of rows   — the only slice used to fit models/scalers.
- ID-holdout next 20% of rows    — unseen by the models, nearer in time.
- OOD-holdout last 20% of rows   — unseen and latest (regime-shifted proxy).

Features/target come from the production contract
``inversion.models.constants.available_feature_cols`` (read-only import).
Medians/robust scales are estimated on TRAIN only.

Scores computed per held-out row (all from TRAIN-fitted models):

1. ``rf_tree_std``          std across RandomForest trees of P(target=1).
                            Proxy for ensemble/MC-style disagreement.
2. ``rf_entropy``           binary entropy of the RF mean probability.
                            Analogue of the entropy-based conformal proxy in
                            ``inversion/confidence/uncertainty.py``.
3. ``ens_disagreement``     |P_RF - P_HGB| between two model families.
                            Binary analogue of ``variance_score`` in
                            ``inversion/backtest/uncertainty.py``
                            (for binary probs its std-formula reduces to
                            exactly |p - q|).
4. ``dist_to_train``        Euclidean distance to the TRAIN centroid in
                            robust-standardised feature space. Positive
                            control: a distance/GP-like score that *should*
                            rise if the later slice really is shifted. If
                            this also fails to rise, the last 20% may simply
                            not be very OOD and a flat disagreement score is
                            weak evidence either way.

Statistics (ID-holdout vs OOD-holdout, pooled and per ticker):
Mann-Whitney U with P(OOD > ID) effect size (0.5 = no shift), median ratio,
and Population Stability Index (PSI) of each score's distribution.
Secondary: within the unseen 40%, rows in the top quartile of
``volatility_21`` (threshold = 75th pct of the ID slice, per ticker) vs the
rest — a direct high-volatility-regime contrast.
Accuracy/AUC/Brier per period show whether performance actually degraded
while uncertainty stayed flat (the blind-spot pattern of the paper).

Verdict rule (pre-registered here): a score "flags shift" iff pooled
P(OOD>ID) >= 0.55 AND median(OOD)/median(ID) >= 1.10 AND it rises in a
majority of tickers. PSI >= 0.10 is moderate, >= 0.25 large (convention).

Caveats: rows are serially correlated and tickers share calendar dates, so
Mann-Whitney p-values are anti-conservative — effect sizes and per-ticker
consistency are the primary evidence. "Last 20%" is a *temporal* holdout, a
proxy for regime shift, not a labelled OOD set. This is an empirical check
(report only), not a production change.

Run:  uv run python docs/research/ood_uncertainty_check.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, brier_score_loss, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from inversion.models.constants import available_feature_cols  # noqa: E402  (read-only)

DATA_GLOB = "features_*_ml_ready.csv"
SEED = 42
N_TREES = 300
SCORES = ["rf_tree_std", "rf_entropy", "ens_disagreement", "dist_to_train"]


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index of `actual` vs `expected` (quantile bins)."""
    cuts = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    if len(cuts) < 3:
        return float("nan")
    cuts[0], cuts[-1] = -np.inf, np.inf
    e = np.histogram(expected, bins=cuts)[0] / len(expected)
    a = np.histogram(actual, bins=cuts)[0] / len(actual)
    e, a = np.clip(e, 1e-6, None), np.clip(a, 1e-6, None)
    return float(np.sum((a - e) * np.log(a / e)))


def compare(id_vals: np.ndarray, ood_vals: np.ndarray) -> dict:
    """Mann-Whitney shift summary: OOD vs ID for one score."""
    u, p = stats.mannwhitneyu(ood_vals, id_vals, alternative="two-sided")
    med_id, med_ood = float(np.median(id_vals)), float(np.median(ood_vals))
    return {
        "n_id": len(id_vals),
        "n_ood": len(ood_vals),
        "median_id": med_id,
        "median_ood": med_ood,
        "median_ratio": med_ood / med_id if med_id > 0 else float("nan"),
        "p_ood_gt_id": float(u / (len(id_vals) * len(ood_vals))),  # 0.5 = no shift
        "mwu_p": float(p),
        "psi": psi(id_vals, ood_vals),
    }


def binary_entropy(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return -(p * np.log(p) + (1 - p) * np.log(1 - p)) / np.log(2)


def main() -> int:
    files = sorted((ROOT / "data" / "interim").glob(DATA_GLOB))
    if not files:
        print(f"ERROR: no files match data/interim/{DATA_GLOB}", file=sys.stderr)
        return 1

    pooled: dict[str, list[np.ndarray]] = {s: {"id": [], "ood": []} for s in SCORES}
    per_ticker_rows: list[dict] = []
    unseen_frames: list[pd.DataFrame] = []  # for the high-volatility contrast
    feat_psi_all: list[float] = []

    for path in files:
        ticker = path.stem.removeprefix("features_").removesuffix("_ml_ready")
        df = pd.read_csv(path, parse_dates=["timestamp"]).sort_values("timestamp")
        df = df.dropna(subset=["target"]).reset_index(drop=True)
        feats = available_feature_cols(df)
        n = len(df)
        i_tr, i_id = int(0.60 * n), int(0.80 * n)
        train = df.iloc[:i_tr]
        id_hold = df.iloc[i_tr:i_id]
        ood_hold = df.iloc[i_id:]

        Xtr = train[feats].to_numpy(dtype=float)
        med = np.nanmedian(Xtr, axis=0)
        # robust scale from TRAIN only (IQR, fallback to std / 1)
        q75, q25 = np.nanpercentile(Xtr, [75, 25], axis=0)
        scale = q75 - q25
        scale = np.where(scale > 0, scale, np.nanstd(Xtr, axis=0))
        scale = np.where(np.isfinite(scale) & (scale > 0), scale, 1.0)

        def prep(frame: pd.DataFrame) -> np.ndarray:
            X = frame[feats].to_numpy(dtype=float)
            X = np.where(np.isfinite(X), X, med)
            return X

        def standardise(X: np.ndarray) -> np.ndarray:
            return (X - med) / scale

        ytr = train["target"].to_numpy(dtype=int)
        rf = RandomForestClassifier(
            n_estimators=N_TREES, random_state=SEED, n_jobs=-1, min_samples_leaf=2
        ).fit(prep(train), ytr)
        hgb = HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.06, random_state=SEED
        ).fit(prep(train), ytr)

        centroid = standardise(prep(train)).mean(axis=0)

        def scores(frame: pd.DataFrame) -> pd.DataFrame:
            X = prep(frame)
            tree_p = np.stack(
                [est.predict_proba(X)[:, 1] for est in rf.estimators_], axis=0
            )  # (n_trees, n_rows)
            p_rf = tree_p.mean(axis=0)
            p_hgb = hgb.predict_proba(X)[:, 1]
            return pd.DataFrame(
                {
                    "rf_tree_std": tree_p.std(axis=0),
                    "rf_entropy": binary_entropy(p_rf),
                    "ens_disagreement": np.abs(p_rf - p_hgb),
                    "dist_to_train": np.linalg.norm(
                        standardise(X) - centroid, axis=1
                    ),
                    "p_rf": p_rf,
                }
            )

        s_id, s_ood = scores(id_hold), scores(ood_hold)
        for s in SCORES:
            pooled[s]["id"].append(s_id[s].to_numpy())
            pooled[s]["ood"].append(s_ood[s].to_numpy())
            c = compare(s_id[s].to_numpy(), s_ood[s].to_numpy())
            per_ticker_rows.append({"ticker": ticker, "score": s, **c})

        for name, s, hold in (("ID", s_id, id_hold), ("OOD", s_ood, ood_hold)):
            y = hold["target"].to_numpy(dtype=int)
            per_ticker_rows.append(
                {
                    "ticker": ticker, "score": f"perf[{name}]",
                    "n_id": len(y), "n_ood": 0,
                    "median_id": accuracy_score(y, (s["p_rf"] >= 0.5).astype(int)),
                    "median_ood": roc_auc_score(y, s["p_rf"]),
                    "median_ratio": brier_score_loss(y, s["p_rf"]),
                    "p_ood_gt_id": float("nan"), "mwu_p": float("nan"),
                    "psi": float("nan"),
                }
            )

        # Feature-distribution shift (context: is the last slice really shifted?)
        Xid = standardise(prep(id_hold))
        Xood = standardise(prep(ood_hold))
        feat_psi_all += [psi(Xid[:, j], Xood[:, j]) for j in range(Xid.shape[1])]

        # Unseen rows tagged by volatility regime (threshold from ID slice)
        vol_thr = float(np.nanpercentile(id_hold["volatility_21"], 75)) \
            if "volatility_21" in id_hold else np.nan
        for hold, s in ((id_hold, s_id), (ood_hold, s_ood)):
            tag = pd.DataFrame({"ticker": ticker}, index=range(len(hold)))
            tag["high_vol"] = (
                hold["volatility_21"].to_numpy(dtype=float) > vol_thr
            ) if "volatility_21" in hold else False
            for sc in SCORES:
                tag[sc] = s[sc].to_numpy()
            tag["correct"] = (
                (s["p_rf"].to_numpy() >= 0.5).astype(int)
                == hold["target"].to_numpy(dtype=int)
            ).astype(float)
            unseen_frames.append(tag)

        print(
            f"{ticker}: n={n} feats={len(feats)} "
            f"TRAIN {train['timestamp'].min().date()}..{train['timestamp'].max().date()} | "
            f"ID {id_hold['timestamp'].min().date()}..{id_hold['timestamp'].max().date()} | "
            f"OOD {ood_hold['timestamp'].min().date()}..{ood_hold['timestamp'].max().date()}"
        )

    print("\n=== POOLED: ID-holdout (middle 20%) vs OOD-holdout (last 20%) ===")
    print(f"{'score':<20}{'med_ID':>10}{'med_OOD':>10}{'ratio':>8}"
          f"{'P(OOD>ID)':>11}{'MWU p':>11}{'PSI':>8}{'tickers_up':>12}")
    verdict: dict[str, bool] = {}
    tickers = sorted({r['ticker'] for r in per_ticker_rows})
    for s in SCORES:
        c = compare(
            np.concatenate(pooled[s]["id"]), np.concatenate(pooled[s]["ood"])
        )
        up = sum(
            1 for r in per_ticker_rows
            if r["score"] == s and r["p_ood_gt_id"] > 0.5
        )
        flags = c["p_ood_gt_id"] >= 0.55 and c["median_ratio"] >= 1.10 \
            and up > len(tickers) / 2
        verdict[s] = bool(flags)
        print(f"{s:<20}{c['median_id']:>10.4f}{c['median_ood']:>10.4f}"
              f"{c['median_ratio']:>8.3f}{c['p_ood_gt_id']:>11.3f}"
              f"{c['mwu_p']:>11.2e}{c['psi']:>8.3f}{up:>10}/{len(tickers)}"
              f"  FLAGS={'YES' if flags else 'no'} "
              f"(n_id={c['n_id']}, n_ood={c['n_ood']})")

    print(f"\nFeature PSI (ID vs OOD, standardised features): "
          f"mean={np.nanmean(feat_psi_all):.3f} "
          f"median={np.nanmedian(feat_psi_all):.3f} "
          f"max={np.nanmax(feat_psi_all):.3f} over {len(feat_psi_all)} ticker-features")

    print("\n=== Performance per period (pooled accuracy / AUC / Brier) ===")
    # Recompute pooled perf from per-ticker rows: median_id col holds accuracy,
    # median_ood holds AUC, median_ratio holds Brier (see tagging above).
    perf = [r for r in per_ticker_rows if r["score"].startswith("perf")]
    for period in ("ID", "OOD"):
        rows = [r for r in perf if r["score"] == f"perf[{period}]"]
        w = np.array([r["n_id"] for r in rows], dtype=float)
        acc = float(np.average([r["median_id"] for r in rows], weights=w))
        auc = float(np.average([r["median_ood"] for r in rows], weights=w))
        br = float(np.average([r["median_ratio"] for r in rows], weights=w))
        print(f"{period}: accuracy={acc:.3f} AUC={auc:.3f} Brier={br:.3f} "
              f"(row-weighted across {len(rows)} tickers)")

    print("\n=== Secondary: high-volatility rows within unseen 40% ===")
    unseen = pd.concat(unseen_frames, ignore_index=True)
    hi, lo = unseen[unseen["high_vol"]], unseen[~unseen["high_vol"]]
    print(f"high-vol n={len(hi)}  rest n={len(lo)}  "
          f"accuracy high-vol={hi['correct'].mean():.3f} rest={lo['correct'].mean():.3f}")
    for s in SCORES:
        c = compare(lo[s].to_numpy(), hi[s].to_numpy())
        print(f"{s:<20} median_rest={c['median_id']:.4f} "
              f"median_highvol={c['median_ood']:.4f} ratio={c['median_ratio']:.3f} "
              f"P(hi>rest)={c['p_ood_gt_id']:.3f} MWU p={c['mwu_p']:.2e} PSI={c['psi']:.3f}")

    print("\n=== VERDICT (pre-registered rule) ===")
    for s in SCORES:
        print(f"{s:<20} flags_shift={verdict[s]}")
    print("Note: MWU p-values treat rows as independent; serial/cross-ticker "
          "correlation makes them anti-conservative. Trust effect sizes + "
          "per-ticker consistency first.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
