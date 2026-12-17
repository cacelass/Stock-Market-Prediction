"""Bayesian Deep Learning via MC Dropout (paper 1811.10041, BDLOB).

Implementa dropout variacional en inferencia (Monte Carlo Dropout) para
cuantificar incertidumbre predictiva: se ejecuta el modelo N veces con
dropout activo y se agregan las salidas para obtener media y desviación
estándar (posterior predictiva). Útil para dimensionar posiciones y evitar
operaciones cuando la incertidumbre es alta.

Implementación numpy autocontenida (sin torch/tf), con una red densa simple.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional, Tuple, cast

import numpy as np


@dataclass
class MCDropoutPredictor:
    input_dim: int
    hidden_dim: int = 16
    output_dim: int = 1
    dropout: float = 0.2
    seed: int = 0
    # pesos
    W1: np.ndarray = field(init=False, repr=False)
    b1: np.ndarray = field(init=False, repr=False)
    W2: np.ndarray = field(init=False, repr=False)
    b2: np.ndarray = field(init=False, repr=False)

    def __post_init__(self) -> None:
        rng = np.random.default_rng(self.seed)
        self.W1 = rng.normal(0, 0.1, size=(self.hidden_dim, self.input_dim))
        self.b1 = np.zeros(self.hidden_dim)
        self.W2 = rng.normal(0, 0.1, size=(self.output_dim, self.hidden_dim))
        self.b2 = np.zeros(self.output_dim)
        self._rng = rng

    def _forward(self, X: np.ndarray, training: bool) -> np.ndarray:
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        h = X @ self.W1.T + self.b1
        h = np.tanh(h)
        if training:
            mask = (self._rng.random(h.shape) > self.dropout).astype(float)
            h = h * mask / (1.0 - self.dropout + 1e-9)
        out = h @ self.W2.T + self.b2
        return cast(np.ndarray, out)

    def predict(self, X: np.ndarray, n_samples: int = 30) -> Tuple[np.ndarray, np.ndarray]:
        """Devuelve (media, std) sobre n_samples pasadas con dropout activo."""
        samples = np.stack([self._forward(X, training=True) for _ in range(n_samples)], axis=0)
        mean = samples.mean(axis=0)
        std = samples.std(axis=0)
        return mean, std

    def predict_point(self, X: np.ndarray) -> np.ndarray:
        return self._forward(X, training=False)

    def fit_simple(self, X: np.ndarray, y: np.ndarray, epochs: int = 50, lr: float = 0.01) -> None:
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float).reshape(-1, self.output_dim)
        for _ in range(epochs):
            # forward (no dropout in training for simplicity? keep dropout)
            h = np.tanh(X @ self.W1.T + self.b1)
            mask = (self._rng.random(h.shape) > self.dropout).astype(float)
            h_d = h * mask / (1.0 - self.dropout + 1e-9)
            pred = h_d @ self.W2.T + self.b2
            err = pred - y
            # gradients
            dW2 = (err.T @ h_d) / len(X)
            db2 = err.mean(axis=0)
            dh = err @ self.W2 * (1 - h * h)
            dh = dh * mask / (1.0 - self.dropout + 1e-9)
            dW1 = (dh.T @ X) / len(X)
            db1 = dh.mean(axis=0)
            self.W2 -= lr * dW2
            self.b2 -= lr * db2
            self.W1 -= lr * dW1
            self.b1 -= lr * db1
