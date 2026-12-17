"""
SAMTE validation: Sentiment-Adaptive Markov Transition Engine.

Evaluates whether conditioning Markov transition probabilities on sentiment
improves next-state prediction vs a conventional transition matrix.

No future info / no test-set tuning:
- States defined by fixed return thresholds (a priori, not learned).
- Transition matrix M0 fit on TRAIN only (Laplace smoothing).
- M1 sentiment coefficients fit on TRAIN only (log-loss minimization).
- Sentiment S_t is aligned to day t (known at t); missing -> 0 (neutral).
- Walk-forward expanding-window evaluation.

Usage:
    uv run python docs/research/samte_validation.py
"""
from __future__ import annotations

import os
import numpy as np
import pandas as pd

TICKERS = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]
DATA_DIR = "data/processed"

# 5-state discretization by fixed return thresholds (a priori).
STATE_NAMES = ["STRONG_BEARISH", "BEARISH", "NEUTRAL", "BULLISH", "STRONG_BULLISH"]
STATE_DIR = np.array([-2.0, -1.0, 0.0, 1.0, 2.0])  # direction for sentiment modulation
N_STATES = len(STATE_NAMES)
THRESHOLDS = (-0.02, -0.005, 0.005, 0.02)  # fixed


def discretize_return(r: float) -> int:
    if r < THRESHOLDS[0]:
        return 0
    if r < THRESHOLDS[1]:
        return 1
    if r < THRESHOLDS[2]:
        return 2
    if r < THRESHOLDS[3]:
        return 3
    return 4


def load_ticker(ticker: str) -> pd.DataFrame:
    price = pd.read_csv(
        os.path.join(DATA_DIR, f"{ticker}_ml_ready.csv"), parse_dates=["timestamp"]
    )
    price = price.sort_values("timestamp").reset_index(drop=True)
    price["date"] = pd.to_datetime(price["timestamp"]).dt.normalize()
    price["state"] = price["return"].astype(float).apply(discretize_return)

    sent_path = os.path.join(DATA_DIR, f"sentimiento_diario_{ticker}.csv")
    if os.path.exists(sent_path):
        sent = pd.read_csv(sent_path, parse_dates=["dia"])
        sent["date"] = pd.to_datetime(sent["dia"]).dt.normalize()
        sent = sent.sort_values("date").drop_duplicates("date", keep="last")
        sent = sent[["date", "sentiment_real", "n_noticias"]]
        price = price.merge(sent, on="date", how="left")
    else:
        price["sentiment_real"] = np.nan
        price["n_noticias"] = 0
    price["sentiment"] = price["sentiment_real"].fillna(0.0).astype(float).clip(-1, 1)
    price["has_sentiment"] = price["sentiment_real"].notna().astype(int)
    return price


def build_transitions(df: pd.DataFrame) -> pd.DataFrame:
    """Rows are transitions t -> t+1. sentiment is S_t (known at t)."""
    out = df[["date", "state", "sentiment", "has_sentiment", "return"]].copy()
    out["next_state"] = out["state"].shift(-1)
    out = out.dropna(subset=["next_state"]).copy()
    out["next_state"] = out["next_state"].astype(int)
    out["state"] = out["state"].astype(int)
    return out


def fit_m0(transitions: pd.DataFrame, alpha: float = 1.0) -> np.ndarray:
    """Empirical transition matrix with Laplace smoothing. rows=origin, cols=dest."""
    counts = np.full((N_STATES, N_STATES), alpha, dtype=float)
    for i, j in zip(transitions["state"], transitions["next_state"]):
        counts[int(i), int(j)] += 1.0
    probs = counts / counts.sum(axis=1, keepdims=True)
    return probs


def predict_m0(P0: np.ndarray, states: np.ndarray) -> np.ndarray:
    return P0[states]


def softmax(x: np.ndarray) -> np.ndarray:
    x = x - np.max(x, axis=-1, keepdims=True)
    e = np.exp(x)
    return e / e.sum(axis=-1, keepdims=True)


def predict_m1(P0: np.ndarray, states: np.ndarray, sentiments: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """P(i,j|S) = softmax_j(log(P0(i,j)+eps) + beta_i * S * direction_j)."""
    eps = 1e-12
    base = np.log(P0[states] + eps)  # (n, K)
    mod = (beta[states] * sentiments)[:, None] * STATE_DIR[None, :]  # (n,K)
    logits = base + mod
    return softmax(logits)


def log_loss(y_true: np.ndarray, probs: np.ndarray, eps: float = 1e-12) -> float:
    p = probs[np.arange(len(y_true)), y_true]
    return float(-np.mean(np.log(np.clip(p, eps, 1.0))))


def brier_multiclass(y_true: np.ndarray, probs: np.ndarray) -> float:
    onehot = np.zeros_like(probs)
    onehot[np.arange(len(y_true)), y_true] = 1.0
    return float(np.mean(np.sum((probs - onehot) ** 2, axis=1)))


def accuracy(y_true: np.ndarray, probs: np.ndarray) -> float:
    return float(np.mean(np.argmax(probs, axis=1) == y_true))


def fit_m1_beta(
    P0: np.ndarray,
    states: np.ndarray,
    sentiments: np.ndarray,
    y_true: np.ndarray,
    l2: float = 1.0,
    max_iter: int = 500,
    lr: float = 0.1,
) -> np.ndarray:
    """Fit beta (one scalar per origin state) by minimizing train log loss + L2.

    Simple gradient descent; small problem (5 params).
    """
    beta = np.zeros(N_STATES, dtype=float)
    eps = 1e-12
    base = np.log(P0[states] + eps)  # (n,K)
    for _ in range(max_iter):
        mod = (beta[states] * sentiments)[:, None] * STATE_DIR[None, :]
        logits = base + mod
        probs = softmax(logits)
        grad_logits = probs.copy()
        grad_logits[np.arange(len(y_true)), y_true] -= 1.0
        grad_logits /= len(y_true)
        sample_contrib = sentiments * (grad_logits * STATE_DIR[None, :]).sum(axis=1)
        grad = np.zeros(N_STATES, dtype=float)
        for i in range(N_STATES):
            mask = states == i
            if mask.any():
                grad[i] = sample_contrib[mask].sum() + l2 * beta[i] / max(mask.sum(), 1)
        new_beta = beta - lr * grad
        if not np.all(np.isfinite(new_beta)):
            lr *= 0.5
            continue
        beta = new_beta
    return beta


def evaluate_split(train: pd.DataFrame, test: pd.DataFrame, shuffle_sentiment: bool = False) -> dict:
    P0 = fit_m0(train)
    states_tr = train["state"].to_numpy()
    sent_tr = train["sentiment"].to_numpy().copy()
    y_tr = train["next_state"].to_numpy()
    if shuffle_sentiment:
        rng = np.random.default_rng(42)
        sent_tr = rng.permutation(sent_tr)

    beta = fit_m1_beta(P0, states_tr, sent_tr, y_tr)

    states_te = test["state"].to_numpy()
    sent_te = test["sentiment"].to_numpy()
    y_te = test["next_state"].to_numpy()

    p0 = predict_m0(P0, states_te)
    p1 = predict_m1(P0, states_te, sent_te, beta)
    p1_zero = predict_m1(P0, states_te, np.zeros_like(sent_te), beta)
    rng = np.random.default_rng(123)
    p1_shuf = predict_m1(P0, states_te, rng.permutation(sent_te), beta)

    return {
        "n_train": len(train),
        "n_test": len(test),
        "m0_logloss": log_loss(y_te, p0),
        "m1_logloss": log_loss(y_te, p1),
        "m0_brier": brier_multiclass(y_te, p0),
        "m1_brier": brier_multiclass(y_te, p1),
        "m0_acc": accuracy(y_te, p0),
        "m1_acc": accuracy(y_te, p1),
        "m1_zero_logloss": log_loss(y_te, p1_zero),
        "m1_shuf_logloss": log_loss(y_te, p1_shuf),
        "m1_zero_brier": brier_multiclass(y_te, p1_zero),
        "m1_shuf_brier": brier_multiclass(y_te, p1_shuf),
        "beta_norm": float(np.linalg.norm(beta)),
        "beta": beta.tolist(),
        "test_sent_nonzero_pct": float((sent_te != 0).mean() * 100),
        "train_sent_nonzero_pct": float((train["sentiment"].to_numpy() != 0).mean() * 100),
    }


def walk_forward(transitions: pd.DataFrame, min_train: int = 500, test_size: int = 252, step: int = 252) -> list[dict]:
    """Expanding walk-forward. ~1 year test windows, step 1 year."""
    n = len(transitions)
    results = []
    train_end = min_train
    fold = 0
    while train_end + test_size <= n:
        train = transitions.iloc[:train_end]
        test = transitions.iloc[train_end:train_end + test_size]
        if len(test) < 50:
            break
        res = evaluate_split(train, test)
        res["fold"] = fold
        res["train_end_date"] = str(train["date"].iloc[-1].date())
        res["test_start_date"] = str(test["date"].iloc[0].date())
        res["test_end_date"] = str(test["date"].iloc[-1].date())
        results.append(res)
        fold += 1
        train_end += step
    if train_end < n - 100 and train_end >= min_train:
        train = transitions.iloc[:train_end]
        test = transitions.iloc[train_end:]
        if len(test) >= 50:
            res = evaluate_split(train, test)
            res["fold"] = fold
            res["train_end_date"] = str(train["date"].iloc[-1].date())
            res["test_start_date"] = str(test["date"].iloc[0].date())
            res["test_end_date"] = str(test["date"].iloc[-1].date())
            results.append(res)
    return results


def aggregate(results: list[dict]) -> dict:
    if not results:
        return {}
    keys = ["m0_logloss", "m1_logloss", "m0_brier", "m1_brier", "m0_acc", "m1_acc",
            "m1_zero_logloss", "m1_shuf_logloss", "m1_zero_brier", "m1_shuf_brier",
            "beta_norm", "test_sent_nonzero_pct", "train_sent_nonzero_pct"]
    agg = {k: float(np.mean([r[k] for r in results])) for k in keys}
    agg["n_folds"] = len(results)
    agg["n_test_total"] = int(sum(r["n_test"] for r in results))
    agg["m1_better_logloss_folds"] = int(sum(r["m1_logloss"] < r["m0_logloss"] for r in results))
    agg["m1_better_brier_folds"] = int(sum(r["m1_brier"] < r["m0_brier"] for r in results))
    return agg


def main():
    print("=" * 80)
    print("SAMTE VALIDATION")
    print("=" * 80)
    print(f"States: {STATE_NAMES}")
    print(f"Thresholds: {THRESHOLDS}")
    print("Walk-forward: expanding, min_train=500, test=252, step=252")
    print()

    all_rows = []
    per_ticker = {}
    for ticker in TICKERS:
        df = load_ticker(ticker)
        trans = build_transitions(df)
        nonzero = (trans["sentiment"] != 0).sum()
        print(f"[{ticker}] rows={len(df)} transitions={len(trans)} sentiment_nonzero={nonzero} ({100*nonzero/len(trans):.2f}%)")
        folds = walk_forward(trans)
        per_ticker[ticker] = folds
        for r in folds:
            row = {"ticker": ticker, **r}
            all_rows.append(row)

    print()
    print("=== PER-TICKER AGGREGATE (mean across folds) ===")
    header = (
        f"{'ticker':<6} {'folds':>5} {'M0_LL':>8} {'M1_LL':>8} {'dLL':>8} {'M0_Brier':>9} "
        f"{'M1_Brier':>9} {'dBrier':>9} {'M0_acc':>7} {'M1_acc':>7} {'sent%':>7} {'b|beta|':>8}"
    )
    print(header)
    print("-" * len(header))
    summary_rows = []
    for ticker in TICKERS:
        agg = aggregate(per_ticker[ticker])
        if not agg:
            continue
        dLL = agg["m1_logloss"] - agg["m0_logloss"]
        dB = agg["m1_brier"] - agg["m0_brier"]
        print(
            f"{ticker:<6} {agg['n_folds']:>5} {agg['m0_logloss']:>8.4f} {agg['m1_logloss']:>8.4f} "
            f"{dLL:>+8.4f} {agg['m0_brier']:>9.4f} {agg['m1_brier']:>9.4f} {dB:>+9.4f} "
            f"{agg['m0_acc']:>7.4f} {agg['m1_acc']:>7.4f} {agg['test_sent_nonzero_pct']:>6.2f}% "
            f"{agg['beta_norm']:>8.4f}"
        )
        summary_rows.append({"ticker": ticker, **agg, "dLL": dLL, "dBrier": dB})

    print()
    print("=== OVERALL (pooled across all folds/tickers) ===")
    if all_rows:
        all_df = pd.DataFrame(all_rows)
        for col in [
            "m0_logloss", "m1_logloss", "m0_brier", "m1_brier", "m0_acc", "m1_acc",
            "m1_zero_logloss", "m1_shuf_logloss", "m1_zero_brier", "m1_shuf_brier",
            "beta_norm", "test_sent_nonzero_pct",
        ]:
            print(f"  {col}: {all_df[col].mean():.6f}")
        print(f"  dLL (M1-M0): {(all_df['m1_logloss']-all_df['m0_logloss']).mean():+.6f}")
        print(f"  dBrier (M1-M0): {(all_df['m1_brier']-all_df['m0_brier']).mean():+.6f}")
        print(f"  folds where M1 better logloss: {(all_df['m1_logloss'] < all_df['m0_logloss']).sum()} / {len(all_df)}")
        print(f"  folds where M1 better brier:   {(all_df['m1_brier'] < all_df['m0_brier']).sum()} / {len(all_df)}")
        print(f"  total test transitions: {all_df['n_test'].sum()}")

    print()
    print("=== ABLATION CHECK (means) ===")
    if all_rows:
        all_df = pd.DataFrame(all_rows)
        print(f"  M0 logloss:         {all_df['m0_logloss'].mean():.6f}")
        print(f"  M1 logloss:         {all_df['m1_logloss'].mean():.6f}")
        print(f"  M1 (sent=0) logloss:{all_df['m1_zero_logloss'].mean():.6f}  (should ~ M0)")
        print(f"  M1 (shuffled) logloss:{all_df['m1_shuf_logloss'].mean():.6f}")
        print(f"  M0 brier:           {all_df['m0_brier'].mean():.6f}")
        print(f"  M1 brier:           {all_df['m1_brier'].mean():.6f}")
        print(f"  M1 (sent=0) brier:  {all_df['m1_zero_brier'].mean():.6f}")
        print(f"  M1 (shuffled) brier:{all_df['m1_shuf_brier'].mean():.6f}")

    print()
    print("=== SENTIMENT DATA QUALITY ===")
    for ticker in TICKERS:
        df = load_ticker(ticker)
        trans = build_transitions(df)
        nz = trans[trans['sentiment'] != 0]
        print(f"  {ticker}: total_transitions={len(trans)} sentiment_nonzero={len(nz)} ({100*len(nz)/len(trans):.2f}%) coverage_days={df['has_sentiment'].sum()}")

    if all_rows:
        out = pd.DataFrame(all_rows)
        os.makedirs('docs/research', exist_ok=True)
        out.to_csv('docs/research/samte_validation_folds.csv', index=False)
        print()
        print("Saved fold results to docs/research/samte_validation_folds.csv")

    print()
    print("=== VERDICT ===")
    if all_rows:
        all_df = pd.DataFrame(all_rows)
        dLL = (all_df['m1_logloss'] - all_df['m0_logloss']).mean()
        dB = (all_df['m1_brier'] - all_df['m0_brier']).mean()
        better_ll = (all_df['m1_logloss'] < all_df['m0_logloss']).sum()
        better_b = (all_df['m1_brier'] < all_df['m0_brier']).sum()
        n = len(all_df)
        sent_cov = all_df['test_sent_nonzero_pct'].mean()
        print(f"Mean dLL (M1-M0): {dLL:+.6f}  (negative=better)")
        print(f"Mean dBrier (M1-M0): {dB:+.6f}  (negative=better)")
        print(f"Folds better (logloss): {better_ll}/{n}")
        print(f"Folds better (brier):   {better_b}/{n}")
        print(f"Mean sentiment coverage on test: {sent_cov:.3f}%")
        if sent_cov < 1.0:
            print("VERDICT: REJECTED / IMPLEMENTED_NOT_VALIDATED")
            print("Reason: sentiment data is too sparse/misaligned (<1% coverage) to test hypothesis. M1 collapses to M0 by construction.")
        elif dLL < -0.005 and dB < -0.001 and better_ll > n*0.6 and better_b > n*0.6:
            print("VERDICT: STATISTICALLY_VALIDATED (pending stronger test)")
        else:
            print("VERDICT: REJECTED (no consistent measurable improvement)")

if __name__ == "__main__":
    main()
