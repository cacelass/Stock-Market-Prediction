"""tsfm_baseline.py — Time Series Foundation Model style baseline (paper 2511.18578).

A lightweight, dependency-free surrogate for TSFM zero-shot forecasting:
  - seasonal naive (lag-1, lag-7, lag-30)
  - rolling mean/median/std features
  - expanding mean (historical average)
Provides a `TSFMBaseline` forecaster with fit/predict for univariate series.
"""

from __future__ import annotations

from typing import Optional, Any
import numpy as np
import pandas as pd


def tsfm_features(series: pd.Series, lags: tuple[Any, ...] = (1, 7, 14, 30)) -> pd.DataFrame:
    s = series.astype(float)
    out = pd.DataFrame(index=s.index)
    for lag in lags:
        out[f"lag_{lag}"] = s.shift(lag)
    out["roll_mean_7"] = s.rolling(7).mean()
    out["roll_std_7"] = s.rolling(7).std()
    out["roll_mean_30"] = s.rolling(30).mean()
    out["expanding_mean"] = s.expanding().mean().shift(1)
    return out


class TSFMBaseline:
    """Zero-shot style forecaster: seasonal naive + historical mean blend."""

    def __init__(self, season: int = 7, blend: float = 0.5) -> None:
        self.season = season
        self.blend = blend
        self._history: Optional[pd.Series] = None

    def fit(self, series: pd.Series) -> "TSFMBaseline":
        self._history = series.astype(float).copy()
        return self

    def predict(self, horizon: int = 1) -> np.ndarray:
        if self._history is None or len(self._history) == 0:
            return np.zeros(horizon)
        s = self._history
        # seasonal naive: last season value
        naive = s.iloc[-self.season] if len(s) >= self.season else s.iloc[-1]
        hist_mean = s.mean()
        val = self.blend * float(naive) + (1 - self.blend) * float(hist_mean)
        return np.full(horizon, val)

    def predict_series(self, series: pd.Series) -> pd.Series:
        """One-step-ahead rolling forecast for a series."""
        out = pd.Series(index=series.index, dtype=float)
        hist: list[float] = []
        for i, v in enumerate(series):
            if i == 0 or len(hist) < self.season:
                out.iloc[i] = series.iloc[: i + 1].mean() if i >= 0 else 0.0
            else:
                naive = hist[-self.season]
                hm = np.mean(hist)
                out.iloc[i] = self.blend * naive + (1 - self.blend) * hm
            hist.append(float(v))
        return out


__all__ = ["TSFMBaseline", "tsfm_features"]
