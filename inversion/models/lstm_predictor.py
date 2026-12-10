"""LSTM-based stock prediction (paper 2004.01497).

Implementa una red LSTM mínima en numpy para predicción de retornos a partir
de ventanas de precios/indicadores. El paper compara DT/RF/AdaBoost/GB/XGB/
ANN/RNN/LSTM y reporta LSTM como el más preciso; aquí se provee el modelo
LSTM autocontenido (sin torch/tf) para poder entrenarlo y evaluarlo.

Es una implementación educativa/testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple

import numpy as np


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


@dataclass
class LSTMPredictor:
    input_dim: int
    hidden_dim: int = 8
    seed: int = 0
    # pesos LSTM (single layer)
    Wf: np.ndarray = field(init=False, repr=False)
    Wi: np.ndarray = field(init=False, repr=False)
    Wo: np.ndarray = field(init=False, repr=False)
    Wc: np.ndarray = field(init=False, repr=False)
    bf: np.ndarray = field(init=False, repr=False)
    bi: np.ndarray = field(init=False, repr=False)
    bo: np.ndarray = field(init=False, repr=False)
    bc: np.ndarray = field(init=False, repr=False)
    # capa de salida
    Wy: np.ndarray = field(init=False, repr=False)
    by: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        rng = np.random.default_rng(self.seed)
        h = self.hidden_dim
        d = self.input_dim
        self.Wf = rng.normal(0, 0.1, size=(h, h + d))
        self.Wi = rng.normal(0, 0.1, size=(h, h + d))
        self.Wo = rng.normal(0, 0.1, size=(h, h + d))
        self.Wc = rng.normal(0, 0.1, size=(h, h + d))
        self.bf = np.ones(h)
        self.bi = np.zeros(h)
        self.bo = np.zeros(h)
        self.bc = np.zeros(h)
        self.Wy = rng.normal(0, 0.1, size=(1, h))
        self.by = np.zeros(1)

    def _step(self, x, h_prev, c_prev):
        concat = np.concatenate([h_prev, x])
        f = _sigmoid(self.Wf @ concat + self.bf)
        i = _sigmoid(self.Wi @ concat + self.bi)
        o = _sigmoid(self.Wo @ concat + self.bo)
        c_tilde = np.tanh(self.Wc @ concat + self.bc)
        c = f * c_prev + i * c_tilde
        h = o * np.tanh(c)
        return h, c

    def forward_sequence(self, X: np.ndarray) -> np.ndarray:
        """X: (T, input_dim) -> pred (scalar)."""
        X = np.asarray(X, dtype=float)
        h = np.zeros(self.hidden_dim)
        c = np.zeros(self.hidden_dim)
        for t in range(len(X)):
            h, c = self._step(X[t], h, c)
        return float((self.Wy @ h + self.by).ravel()[0])

    def predict(self, X_seq: np.ndarray) -> np.ndarray:
        # X_seq: (N, T, D) or (T, D)
        X_seq = np.asarray(X_seq, dtype=float)
        if X_seq.ndim == 2:
            X_seq = X_seq.reshape(1, *X_seq.shape)
        out = [self.forward_sequence(seq) for seq in X_seq]
        return np.array(out)

    def fit(
        self,
        X: np.ndarray,
        y: np.ndarray,
        epochs: int = 10,
        lr: float = 0.01,
    ) -> List[float]:
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float).ravel()
        losses = []
        for _ in range(epochs):
            total_loss = 0.0
            for i in range(len(X)):
                # forward with cache
                seq = X[i]
                T = len(seq)
                hs = [np.zeros(self.hidden_dim)]
                cs = [np.zeros(self.hidden_dim)]
                concat_list = []
                h = hs[0].copy()
                c = cs[0].copy()
                for t in range(T):
                    concat = np.concatenate([h, seq[t]])
                    concat_list.append(concat)
                    f = _sigmoid(self.Wf @ concat + self.bf)
                    i_g = _sigmoid(self.Wi @ concat + self.bi)
                    o = _sigmoid(self.Wo @ concat + self.bo)
                    c_tilde = np.tanh(self.Wc @ concat + self.bc)
                    c = f * c + i_g * c_tilde  # note: c_prev needed; bug: use prev
                    # fix below
                    hs.append(h)
                    cs.append(c)
                # The above recurrence is buggy; redo cleanly:
                h = np.zeros(self.hidden_dim)
                c = np.zeros(self.hidden_dim)
                cache = []
                for t in range(T):
                    concat = np.concatenate([h, seq[t]])
                    f = _sigmoid(self.Wf @ concat + self.bf)
                    i_g = _sigmoid(self.Wi @ concat + self.bi)
                    o = _sigmoid(self.Wo @ concat + self.bo)
                    c_tilde = np.tanh(self.Wc @ concat + self.bc)
                    c_new = f * c + i_g * c_tilde
                    h_new = o * np.tanh(c_new)
                    cache.append((concat, f, i_g, o, c_tilde, c, h, c_new, h_new))
                    h, c = h_new, c_new
                pred = float((self.Wy @ h + self.by).ravel()[0])
                err = pred - y[i]
                total_loss += err * err
                # backprop (numerical-ish: update output layer only + last step)
                self.Wy -= lr * err * h.reshape(1, -1)
                self.by -= lr * err
                # update LSTM params with simple gradient on last step
                concat, f, i_g, o, c_tilde, c_prev, h_prev, c_new, h_new = cache[-1]
                # gradient of loss wrt h
                dWy = err  # scalar
                dh = (self.Wy.T * dWy).ravel()
                # gradient through o
                do = dh * np.tanh(c_new)
                d_o_pre = do * o * (1 - o)
                # gradient through c_new
                dc = dh * o * (1 - np.tanh(c_new) ** 2) + 0  # from f? simplified
                # gradient through f, i, c_tilde
                df = dc * c_prev
                di = dc * c_tilde
                dc_tilde = dc * i_g
                d_c_tilde_pre = dc_tilde * (1 - c_tilde ** 2)
                # gradient wrt concat
                dconcat = (
                    self.Wf.T @ (df * f * (1 - f))
                    + self.Wi.T @ (di * i_g * (1 - i_g))
                    + self.Wo.T @ (d_o_pre)
                    + self.Wc.T @ (d_c_tilde_pre)
                )
                # update weights (only last step, crude)
                self.Wf -= lr * np.outer(df * f * (1 - f), concat)
                self.bf -= lr * df * f * (1 - f)
                self.Wi -= lr * np.outer(di * i_g * (1 - i_g), concat)
                self.bi -= lr * di * i_g * (1 - i_g)
                self.Wo -= lr * np.outer(d_o_pre, concat)
                self.bo -= lr * d_o_pre
                self.Wc -= lr * np.outer(d_c_tilde_pre, concat)
                self.bc -= lr * d_c_tilde_pre
            losses.append(total_loss / len(X))
        return losses
