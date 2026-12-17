"""sarf.py — Sentiment-Augmented Random Forest (SARF, paper 2410.07143).

Wraps a RandomForest classifier augmented with sentiment features derived from
text (VADER-like score + counts). The sentiment column is merged into the
feature matrix along with optional lagged sentiment.
"""

from __future__ import annotations

from typing import Optional, Sequence, Any, cast
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier


def sentiment_features(
    sentiment: pd.Series,
    lags: Sequence[int] = (1, 2, 5),
) -> pd.DataFrame:
    """Build sentiment feature block: score, abs score, lags, rolling mean."""
    s = sentiment.astype(float)
    out = pd.DataFrame(index=s.index)
    out["sent_score"] = s
    out["sent_abs"] = s.abs()
    out["sent_pos"] = (s > 0).astype(int)
    out["sent_neg"] = (s < 0).astype(int)
    for lag in lags:
        out[f"sent_lag_{lag}"] = s.shift(lag)
    out["sent_roll5"] = s.rolling(5).mean()
    return out


class SARF:
    """Sentiment-Augmented Random Forest classifier."""

    def __init__(
        self,
        n_estimators: int = 200,
        max_depth: Optional[int] = None,
        random_state: int = 42,
        sentiment_lags: Sequence[int] = (1, 2, 5),
    ) -> None:
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.random_state = random_state
        self.sentiment_lags = sentiment_lags
        self.model = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            random_state=random_state,
            n_jobs=-1,
        )
        self.feature_names_: Optional[list[Any]] = None

    def _build(self, X: pd.DataFrame, sentiment: Optional[pd.Series]) -> pd.DataFrame:
        X = X.copy()
        if sentiment is not None:
            sf = sentiment_features(sentiment, lags=self.sentiment_lags)
            sf = sf.reindex(X.index)
            X = pd.concat([X, sf], axis=1)
        return X

    def fit(self, X: pd.DataFrame, y: pd.Series, sentiment: Optional[pd.Series] = None) -> "SARF":
        Xb = self._build(X, sentiment)
        # drop rows with NaNs introduced by lags
        mask = ~Xb.isna().any(axis=1)
        Xb = Xb.loc[mask]
        yb = y.loc[mask]
        self.feature_names_ = list(Xb.columns)
        self.model.fit(Xb, yb)
        self._mask_cols = list(Xb.columns)
        return self

    def predict(self, X: pd.DataFrame, sentiment: Optional[pd.Series] = None) -> np.ndarray:
        Xb = self._build(X, sentiment)
        Xb = Xb[self._mask_cols]
        # fill remaining NaNs
        Xb = Xb.fillna(0.0)
        return cast(np.ndarray, self.model.predict(Xb))

    def predict_proba(self, X: pd.DataFrame, sentiment: Optional[pd.Series] = None) -> np.ndarray:
        Xb = self._build(X, sentiment)
        Xb = Xb[self._mask_cols].fillna(0.0)
        return cast(np.ndarray, self.model.predict_proba(Xb))

    def feature_importances(self) -> pd.Series:
        return pd.Series(self.model.feature_importances_, index=self._mask_cols)


__all__ = ["SARF", "sentiment_features"]
