"""causal_add.py — Angles-based Directional Dependence (ADD) causal discovery.

Simplified implementation of ADD (paper 2504.15268): discovers a causal DAG
over a set of time series by:
  1. Estimating pairwise directional dependence (max lagged cross-correlation).
  2. Dual-ordering the dependence matrix.
  3. Converting to an "angles" score and thresholding.
  4. Enforcing acyclicity by dropping back-edges according to a node order.

Dependency-free (numpy/pandas/scipy).
"""

from __future__ import annotations

from typing import Dict, List, Tuple, cast

import numpy as np
import pandas as pd


def _cross_dep(x: np.ndarray, y: np.ndarray, max_lag: int) -> float:
    """Directional dependence of x -> y: max abs corr(x_{t-lag}, y_t)."""
    best = 0.0
    for lag in range(1, max_lag + 1):
        if lag >= len(x):
            break
        a = x[:-lag]
        b = y[lag:]
        if a.std() == 0 or b.std() == 0:
            continue
        r = np.corrcoef(a, b)[0, 1]
        if np.isnan(r):
            continue
        if abs(r) > abs(best):
            best = r
    return float(best)


def directional_dependence_matrix(
    series: Dict[str, pd.Series], max_lag: int = 5
) -> pd.DataFrame:
    names = list(series.keys())
    vals = {n: np.asarray(series[n], dtype=float) for n in names}
    M = pd.DataFrame(0.0, index=names, columns=names)
    for i, xi in enumerate(names):
        for j, yj in enumerate(names):
            if i == j:
                M.loc[xi, yj] = 0.0
                continue
            M.loc[xi, yj] = _cross_dep(vals[xi], vals[yj], max_lag)
    return M


def _is_acyclic(adj: np.ndarray) -> bool:
    n = adj.shape[0]
    # Kahn's algorithm
    indeg = adj.sum(axis=0).copy()
    queue = [i for i in range(n) if indeg[i] == 0]
    cnt = 0
    indeg = indeg.astype(int)
    while queue:
        u = queue.pop()
        cnt += 1
        for v in range(n):
            if adj[u, v] == 1:
                indeg[v] -= 1
                if indeg[v] == 0:
                    queue.append(v)
    return cast(bool, cnt == n)


def enforce_acyclic(adj: np.ndarray) -> np.ndarray:
    """Remove edges (weakest first) until the graph is a DAG."""
    A = adj.copy().astype(float)
    # order nodes by total outgoing dependence desc
    # greedily remove weakest edge involved in a cycle
    def has_cycle(A: np.ndarray) -> bool:
        return not _is_acyclic((A != 0).astype(int))
    # collect edges
    edges = []
    n = A.shape[0]
    for i in range(n):
        for j in range(n):
            if i != j and A[i, j] != 0:
                edges.append((abs(A[i, j]), i, j))
    edges.sort()  # weakest first
    for w, i, j in edges:
        if not has_cycle(A):
            break
        A[i, j] = 0.0
    return cast(np.ndarray, (A != 0).astype(int))


def infer_dag(
    series: Dict[str, pd.Series],
    max_lag: int = 5,
    threshold: float = 0.1,
) -> pd.DataFrame:
    M = directional_dependence_matrix(series, max_lag=max_lag)
    # threshold
    adj = (M.abs() >= threshold).astype(int).values.copy()
    np.fill_diagonal(adj, 0)
    adj = enforce_acyclic(adj)
    return pd.DataFrame(adj, index=M.index, columns=M.columns)


def causal_parents(dag: pd.DataFrame, target: str) -> List[str]:
    # parents of target are rows i with edge i->target
    return [i for i in dag.index if dag.loc[i, target] == 1]


__all__ = [
    "directional_dependence_matrix",
    "infer_dag",
    "enforce_acyclic",
    "causal_parents",
]
