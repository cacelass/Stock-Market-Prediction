"""ensemble_strategy.py — Ensemble trading strategy (paper 2511.12120).

Surrogate for the PPO/A2C/DDPG ensemble: combines multiple base strategies
(momentum, mean-reversion, ML signal) into a single action via (weighted)
voting, with a load-on-demand style batch processor for large panels.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd


def momentum_signal(prices: pd.Series, lookback: int = 20) -> pd.Series:
    ret = prices.pct_change(lookback)
    return pd.Series(np.where(ret > 0, 1, np.where(ret < 0, -1, 0)), index=prices.index)


def mean_reversion_signal(prices: pd.Series, lookback: int = 20) -> pd.Series:
    ma = prices.rolling(lookback).mean()
    dev = (prices - ma) / ma
    return pd.Series(np.where(dev > 0.02, -1, np.where(dev < -0.02, 1, 0)), index=prices.index)


def ml_signal(proba: pd.Series, buy_thr: float = 0.6, sell_thr: float = 0.4) -> pd.Series:
    s = np.where(proba >= buy_thr, 1, np.where(proba <= sell_thr, -1, 0))
    return pd.Series(s, index=proba.index)


class EnsembleTrader:
    """Combines base strategy signals via weighted voting."""

    def __init__(self, weights: Optional[Dict[str, float]] = None) -> None:
        self.weights = weights or {}
        self.strategies: Dict[str, Callable[[pd.Series], pd.Series]] = {}
        self._fitted = False

    def add_strategy(self, name: str, fn: Callable[[pd.Series], pd.Series], weight: float = 1.0) -> "EnsembleTrader":
        self.strategies[name] = fn
        self.weights.setdefault(name, weight)
        return self

    def fit(self, prices: pd.Series, proba: Optional[pd.Series] = None) -> "EnsembleTrader":
        # nothing to train in surrogate; keep interface
        self._fitted = True
        self._prices = prices
        self._proba = proba
        return self

    def signals(self, prices: pd.Series, proba: Optional[pd.Series] = None) -> pd.DataFrame:
        out = pd.DataFrame(index=prices.index)
        for name, fn in self.strategies.items():
            if name == "ml" and proba is not None:
                out[name] = fn(proba)
            else:
                out[name] = fn(prices)
        return out

    def act(self, prices: pd.Series, proba: Optional[pd.Series] = None) -> pd.Series:
        sigs = self.signals(prices, proba)
        if sigs.empty:
            return pd.Series(0, index=prices.index)
        w = np.array([self.weights.get(c, 1.0) for c in sigs.columns])
        agg = (sigs.values * w).sum(axis=1)
        thr = w.sum() * 0.3
        action = np.where(agg > thr, 1, np.where(agg < -thr, -1, 0))
        return pd.Series(action, index=prices.index, name="action")

    def batch_act(self, panel: Dict[str, pd.Series]) -> Dict[str, pd.Series]:
        """Load-on-demand: process one ticker at a time."""
        out = {}
        for t, p in panel.items():
            tr = EnsembleTrader(weights=dict(self.weights))
            for n, f in self.strategies.items():
                tr.add_strategy(n, f, self.weights.get(n, 1.0))
            out[t] = tr.act(p)
        return out


__all__ = ["EnsembleTrader", "momentum_signal", "mean_reversion_signal", "ml_signal"]
