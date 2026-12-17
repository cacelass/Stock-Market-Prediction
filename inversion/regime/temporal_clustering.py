"""Temporal clustering of intraday/daily market states (paper 1508.04900).

Detecta estados temporales del mercado agrupando matrices de correlación
estimadas sobre ventanas rodantes de retornos de un universo de activos.
Cada ventana se representa por su matriz de correlación aplanada (triángulo
superior); un KMeans de alta velocidad agrupa las ventanas en K estados.
Los centroides resultantes son los "vectores firma" (state signatures) que
permiten detectar el estado en línea: basta con computar la correlación de la
ventana más reciente y asignarla al centroide más cercano.

Adaptado a datos diarios (el paper usa microestructura intradía).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Any
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


def rolling_correlation_vectors(
    returns: pd.DataFrame,
    window: int = 20,
) -> pd.DataFrame:
    """Computa, para cada fecha t, el vector (triángulo superior) de la matriz
    de correlación de los últimos `window` retornos.

    Devuelve un DataFrame indexado por fecha (alineado con returns) con una
    columna por par de activos. Las primeras `window-1` filas son NaN.
    """
    if returns.shape[1] < 2:
        raise ValueError("Se necesitan al menos 2 activos para correlación.")
    cols = list(returns.columns)
    pairs = [(a, b) for i, a in enumerate(cols) for b in cols[i + 1 :]]
    out = pd.DataFrame(index=returns.index, columns=[f"{a}__{b}" for a, b in pairs], dtype=float)
    for t in range(window - 1, len(returns)):
        sub = returns.iloc[t - window + 1 : t + 1]
        corr = sub.corr()
        for a, b in pairs:
            out.iloc[t, out.columns.get_loc(f"{a}__{b}")] = float(corr.loc[a, b])
    return out


@dataclass
class TemporalMarketStateClusterer:
    n_states: int = 4
    window: int = 20
    random_state: int = 42
    kmeans_: KMeans | None = field(default=None, repr=False)
    scaler_: StandardScaler | None = field(default=None, repr=False)
    signatures_: np.ndarray | None = field(default=None, repr=False)
    fitted_: bool = field(default=False, repr=False)

    def fit(self, returns: pd.DataFrame) -> "TemporalMarketStateClusterer":
        vecs = rolling_correlation_vectors(returns, self.window).dropna()
        if len(vecs) < self.n_states:
            raise ValueError("No hay suficientes ventanas para ajustar.")
        self.scaler_ = StandardScaler()
        X = self.scaler_.fit_transform(vecs.values)
        self.kmeans_ = KMeans(n_clusters=self.n_states, random_state=self.random_state, n_init=10)
        self.kmeans_.fit(X)
        self.signatures_ = self.kmeans_.cluster_centers_
        self.fitted_ = True
        return self

    def predict(self, returns: pd.DataFrame) -> pd.Series:
        if not self.fitted_ or self.kmeans_ is None or self.scaler_ is None:
            raise RuntimeError("Modelo no ajustado. Llama fit() primero.")
        vecs = rolling_correlation_vectors(returns, self.window)
        # solo ventanas completas
        valid = vecs.dropna()
        X = self.scaler_.transform(valid.values)
        labels = self.kmeans_.predict(X)
        out = pd.Series(index=returns.index, dtype="Int64")
        out.loc[valid.index] = labels
        return out

    def state_signatures(self) -> dict[int, Any]:
        if self.signatures_ is None:
            return {}
        return {int(i): self.signatures_[i].tolist() for i in range(len(self.signatures_))}

    def detect_state(self, corr_vector: np.ndarray | List[float]) -> int:
        if not self.fitted_ or self.kmeans_ is None or self.scaler_ is None:
            raise RuntimeError("Modelo no ajustado.")
        x = self.scaler_.transform(np.asarray(corr_vector).reshape(1, -1))
        return int(self.kmeans_.predict(x)[0])

    def transform_to_features(self, returns: pd.DataFrame) -> pd.DataFrame:
        """Devuelve, por fecha, el estado detectado y la distancia al centroide."""
        labels = self.predict(returns)
        vecs = rolling_correlation_vectors(returns, self.window)
        valid = vecs.dropna()
        assert self.kmeans_ is not None and self.scaler_ is not None
        X = self.scaler_.transform(valid.values)
        # distancia al centroide asignado
        centers = self.kmeans_.cluster_centers_[self.kmeans_.predict(X)]
        dist = np.linalg.norm(X - centers, axis=1)
        out = pd.DataFrame(index=returns.index)
        out["market_state"] = labels
        dseries = pd.Series(index=valid.index, data=dist, dtype=float)
        out["state_distance"] = dseries
        return out
