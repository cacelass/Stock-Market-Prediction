"""exaone_finance.py — EXAONE Finance attention-free TSFM surrogate (paper 2609.04239).

Attention-free forecasting model:
  - causal 1D convolution for temporal mixing
  - group-aware pooling MLP for variate mixing
  - masked-context augmentation during training for robustness to missingness
Uses sklearn MLPRegressor; no torch dependency.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
from sklearn.neural_network import MLPRegressor


def _causal_conv1d(x: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Causal 1D convolution: output[t] = sum_{k} kernel[k]*x[t-k] (k causal)."""
    n = len(x)
    k = len(kernel)
    out = np.zeros(n)
    for t in range(n):
        acc = 0.0
        for j in range(k):
            idx = t - j
            if idx >= 0:
                acc += kernel[j] * x[idx]
        out[t] = acc
    return out


class EXAONEFinance:
    def __init__(
        self,
        seq_len: int = 20,
        kernel_size: int = 5,
        hidden: tuple = (64, 32),
        mask_prob: float = 0.2,
        mask_len: int = 5,
        random_state: int = 42,
    ) -> None:
        self.seq_len = seq_len
        self.kernel_size = kernel_size
        self.hidden = hidden
        self.mask_prob = mask_prob
        self.mask_len = mask_len
        self.random_state = random_state
        rng = np.random.default_rng(random_state)
        self.kernel = rng.normal(scale=0.1, size=kernel_size)
        self.kernel[0] += 1.0  # emphasize current
        self.model = MLPRegressor(
            hidden_layer_sizes=hidden,
            max_iter=300,
            random_state=random_state,
            early_stopping=True,
        )
        self._target_col: Optional[str] = None
        self._feature_means: Optional[np.ndarray] = None

    def _mask_context(self, X: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        X = X.copy()
        n_samples, seq, n_vars = X.shape
        for i in range(n_samples):
            if rng.random() < self.mask_prob:
                start = rng.integers(0, max(1, seq - self.mask_len))
                end = min(seq, start + self.mask_len)
                X[i, start:end, :] = 0.0  # contiguous missing span
        return X

    def _build_features(self, X: np.ndarray) -> np.ndarray:
        # X: (samples, seq, vars)
        n_samples, seq, n_vars = X.shape
        feats = np.zeros((n_samples, n_vars * seq))
        for i in range(n_samples):
            row = []
            for v in range(n_vars):
                col = X[i, :, v]
                conv = _causal_conv1d(col, self.kernel)
                # group-aware pooling: mean over time for variate mixing proxy
                pooled = np.concatenate([conv, np.array([conv.mean(), conv.std()])])
                # pad/truncate to seq
                if len(pooled) > seq:
                    pooled = pooled[:seq]
                elif len(pooled) < seq:
                    pooled = np.pad(pooled, (0, seq - len(pooled)))
                row.append(pooled)
            feats[i] = np.concatenate(row)
        return feats

    def fit(self, df: pd.DataFrame, target_col: Optional[str] = None) -> "EXAONEFinance":
        if target_col is None:
            target_col = df.columns[0]
        self._target_col = target_col
        vals = df.values.astype(float)
        n_vars = vals.shape[1]
        # standardize
        self._mean = vals.mean(axis=0)
        self._std = vals.std(axis=0)
        self._std[self._std == 0] = 1.0
        vals = (vals - self._mean) / self._std

        X_list, y_list = [], []
        for t in range(self.seq_len, len(vals)):
            X_list.append(vals[t - self.seq_len : t, :])
            y_list.append(vals[t, df.columns.get_loc(target_col)])
        X = np.array(X_list)  # (samples, seq, vars)
        y = np.array(y_list)

        rng = np.random.default_rng(self.random_state)
        X_aug = self._mask_context(X, rng)
        F = self._build_features(X_aug)
        self.model.fit(F, y)
        return self

    def predict(self, df: pd.DataFrame) -> float:
        vals = df.values.astype(float)
        vals = (vals - self._mean) / self._std
        if len(vals) < self.seq_len:
            raise ValueError("not enough history")
        X = vals[-self.seq_len:, :].reshape(1, self.seq_len, -1)
        F = self._build_features(X)
        pred_std = self.model.predict(F)[0]
        # unstandardize target
        ti = df.columns.get_loc(self._target_col)
        return float(pred_std * self._std[ti] + self._mean[ti])

    def predict_series(self, df: pd.DataFrame) -> pd.Series:
        vals = df.values.astype(float)
        vals = (vals - self._mean) / self._std
        preds = np.full(len(df), np.nan)
        for t in range(self.seq_len, len(df)):
            X = vals[t - self.seq_len : t, :].reshape(1, self.seq_len, -1)
            F = self._build_features(X)
            preds[t] = self.model.predict(F)[0]
        # unstandardize
        ti = df.columns.get_loc(self._target_col)
        preds = preds * self._std[ti] + self._mean[ti]
        return pd.Series(preds, index=df.index)


__all__ = ["EXAONEFinance"]
