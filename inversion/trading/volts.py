"""volts.py — Volatility-based trading system (VolTS, paper 2307.13422).

Implements the core building blocks of VolTS:
  - rolling volatility per asset
  - k-means++ clustering of assets by mean volatility
  - Granger causality test (manual OLS, no statsmodels dependency)
  - a simple trend-indicator strategy based on a predictor asset
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import KMeans


def rolling_volatility(prices: pd.Series, window: int = 20) -> pd.Series:
    """Annualized-ish rolling standard deviation of log returns."""
    rets = np.log(prices / prices.shift(1))
    return rets.rolling(window).std()


def mean_volatility(prices_df: pd.DataFrame, window: int = 20) -> pd.Series:
    """Mean rolling volatility per column (asset)."""
    vol = prices_df.apply(lambda c: rolling_volatility(c, window))
    return vol.mean()


def cluster_volatility(
    prices_df: pd.DataFrame,
    n_clusters: int = 3,
    window: int = 20,
    random_state: int = 42,
) -> pd.Series:
    """Cluster assets by their mean volatility using k-means++.

    Returns a Series mapping asset -> cluster label.
    """
    mv = mean_volatility(prices_df, window).values.reshape(-1, 1)
    km = KMeans(n_clusters=n_clusters, init="k-means++", n_init=10, random_state=random_state)
    labels = km.fit_predict(mv)
    return pd.Series(labels, index=prices_df.columns, name="cluster")


def _ols_rss(y: np.ndarray, X: np.ndarray) -> float:
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ beta
    return float(resid @ resid)


def granger_causality(
    x: pd.Series,
    y: pd.Series,
    max_lag: int = 5,
) -> Tuple[float, float]:
    """Granger causality test: does x help predict y?

    Returns (F_statistic, p_value). Small p-value => x Granger-causes y.
    """
    df = pd.concat([x, y], axis=1).dropna()
    df.columns = ["x", "y"]
    n = len(df)
    if n < max_lag + 5:
        return 0.0, 1.0
    # build lag matrices
    Y = df["y"].values
    # restricted: lags of y only
    # unrestricted: lags of y + lags of x
    def make_lags(series: np.ndarray, L: int) -> np.ndarray:
        out = np.zeros((n - L, L))
        for lag in range(1, L + 1):
            out[:, lag - 1] = series[L - lag : n - lag]
        return out

    L = max_lag
    m = n - L
    y_target = Y[L:]
    # restricted design
    Xr = np.column_stack([np.ones(m), make_lags(Y, L)])
    # unrestricted design
    Xu = np.column_stack([np.ones(m), make_lags(Y, L), make_lags(df["x"].values, L)])
    rss_r = _ols_rss(y_target, Xr)
    rss_u = _ols_rss(y_target, Xu)
    # F test
    k = Xu.shape[1] - Xr.shape[1]
    denom_df = m - Xu.shape[1]
    if denom_df <= 0 or rss_u <= 0:
        return 0.0, 1.0
    F = ((rss_r - rss_u) / k) / (rss_u / denom_df)
    p = 1 - stats.f.cdf(F, k, denom_df)
    return float(F), float(p)


def granger_matrix(
    series: Dict[str, pd.Series],
    max_lag: int = 5,
    alpha: float = 0.05,
) -> pd.DataFrame:
    """Pairwise Granger causality p-values: rows predictor (x), cols target (y)."""
    names = list(series.keys())
    mat = pd.DataFrame(np.nan, index=names, columns=names)
    for xi in names:
        for yi in names:
            if xi == yi:
                mat.loc[xi, yi] = 1.0
                continue
            _, p = granger_causality(series[xi], series[yi], max_lag=max_lag)
            mat.loc[xi, yi] = p
    return mat


def significant_predictors(
    gm: pd.DataFrame, alpha: float = 0.05
) -> Dict[str, List[str]]:
    """For each target, list predictors x with p < alpha."""
    out: Dict[str, List[str]] = {}
    for target in gm.columns:
        preds = [p for p in gm.index if p != target and gm.loc[p, target] < alpha]
        out[target] = preds
    return out


def trend_signal(
    predictor: pd.Series,
    target: pd.Series,
    threshold: float = 0.0,
) -> pd.Series:
    """Simple trend indicator: sign of predictor's return applied to target."""
    pred_ret = predictor.pct_change()
    sig = np.where(pred_ret > threshold, 1, np.where(pred_ret < -threshold, -1, 0))
    return pd.Series(sig, index=target.index, name="signal")


__all__ = [
    "rolling_volatility",
    "mean_volatility",
    "cluster_volatility",
    "granger_causality",
    "granger_matrix",
    "significant_predictors",
    "trend_signal",
]
