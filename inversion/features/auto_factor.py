"""Automatic factor construction via genetic programming (paper 2008.06225).

Genera factores candidatos combinando primitivas sobre datos OHLCV (suma,
resta, producto, ratio, log, rolling mean/std, momentum) y los evalúa por su
correlación de rango (Information Coefficient, IC) con el retorno futuro.
Devuelve los mejores factores como funciones aplicables a un DataFrame.

Implementación numpy/pandas autocontenida (sin GP library).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Tuple

import numpy as np
import pandas as pd


# ── Primitivas ────────────────────────────────────────────────────────────

def _safe_div(a: Any, b: Any) -> Any:
    b = pd.Series(b) if not isinstance(b, pd.Series) else b
    return a / b.replace(0, np.nan)


PRIMITIVES: dict[str, Callable[..., Any]] = {
    "add": lambda a, b: a + b,
    "sub": lambda a, b: a - b,
    "mul": lambda a, b: a * b,
    "div": _safe_div,
    "neg": lambda a: -a,
    "abs": lambda a: a.abs() if hasattr(a, "abs") else np.abs(a),
    "log": lambda a: np.log(a.clip(lower=1e-9).abs() + 1e-9) if hasattr(a, "clip") else np.log(np.abs(a) + 1e-9),
    "sqrt": lambda a: np.sqrt(a.clip(lower=0)) if hasattr(a, "clip") else np.sqrt(np.clip(a, 0, None)),
    "rank": lambda a: a.rank(pct=True) if hasattr(a, "rank") else pd.Series(a).rank(pct=True),
}


BASE_FIELDS = ["open", "high", "low", "close", "volume"]


def build_base_features(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for c in BASE_FIELDS:
        if c in df.columns:
            out[c] = df[c]
    # returns
    if "close" in df.columns:
        out["ret1"] = df["close"].pct_change()
        out["ret5"] = df["close"].pct_change(5)
    # volatility
    if "close" in df.columns:
        out["vol20"] = df["close"].pct_change().rolling(20).std()
    return out


@dataclass
class FactorCandidate:
    name: str
    func: Callable[[pd.DataFrame], pd.Series]
    ic: float = 0.0


class AutoFactorConstructor:
    def __init__(self, seed: int = 0, n_candidates: int = 50, forward_horizon: int = 5):
        self.rng = np.random.default_rng(seed)
        self.n_candidates = n_candidates
        self.forward_horizon = forward_horizon
        self.factors: List[FactorCandidate] = []

    def _random_expression(self, fields: List[str]) -> tuple[Callable[[pd.DataFrame], pd.Series], str]:
        # generate a simple two-term expression
        f1 = self.rng.choice(fields)
        f2 = self.rng.choice(fields)
        op = self.rng.choice(["add", "sub", "mul", "div"])
        transform = self.rng.choice(["identity", "rank", "neg", "log"])
        prim = PRIMITIVES[op]
        trans: Callable[..., Any] = (lambda x: x) if transform == "identity" else PRIMITIVES.get(transform, lambda x: x)

        def func(df: pd.DataFrame) -> pd.Series:
            base = build_base_features(df)
            a = base[f1] if f1 in base.columns else df.get(f1, pd.Series(0, index=df.index))
            b = base[f2] if f2 in base.columns else df.get(f2, pd.Series(1, index=df.index))
            # rolling variants randomly
            if self.rng.random() < 0.3 and hasattr(a, "rolling"):
                w = int(self.rng.choice([5, 10, 20]))
                a = a.rolling(w).mean()
            if self.rng.random() < 0.3 and hasattr(b, "rolling"):
                w = int(self.rng.choice([5, 10, 20]))
                b = b.rolling(w).std()
            res = prim(a, b)
            res = trans(res)
            return pd.Series(res, index=df.index)

        name = f"{transform}({op}({f1},{f2}))"
        func.__name__ = name
        return func, name

    def fit(self, df: pd.DataFrame) -> List[FactorCandidate]:
        if "close" not in df.columns:
            raise ValueError("df debe contener 'close'.")
        base = build_base_features(df)
        fields = list(base.columns)
        # forward return
        fwd = df["close"].pct_change(self.forward_horizon).shift(-self.forward_horizon)
        candidates = []
        for _ in range(self.n_candidates):
            func, name = self._random_expression(fields)
            try:
                factor = func(df)
            except Exception:
                continue
            # align
            aligned = pd.concat([factor, fwd], axis=1).dropna()
            if len(aligned) < 30:
                continue
            ic = aligned.iloc[:, 0].corr(aligned.iloc[:, 1], method="spearman")
            if not np.isfinite(ic):
                continue
            candidates.append(FactorCandidate(name=name, func=func, ic=float(ic)))
        # sort by |ic|
        candidates.sort(key=lambda c: abs(c.ic), reverse=True)
        self.factors = candidates
        return candidates

    def top(self, k: int = 10) -> List[FactorCandidate]:
        return self.factors[:k]

    def transform(self, df: pd.DataFrame, k: int = 10) -> pd.DataFrame:
        out = pd.DataFrame(index=df.index)
        for fc in self.top(k):
            try:
                out[fc.name] = fc.func(df)
            except Exception:
                continue
        return out
