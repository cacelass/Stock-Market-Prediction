"""Tests for ADD causal discovery."""

import numpy as np
import pandas as pd

from inversion.features.causal_add import (
    causal_parents,
    directional_dependence_matrix,
    enforce_acyclic,
    infer_dag,
)


def _series(n=200, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    x = pd.Series(rng.normal(size=n), index=idx)
    y = pd.Series(0.8 * x.shift(1).fillna(0).values + rng.normal(scale=0.2, size=n), index=idx)
    z = pd.Series(rng.normal(size=n), index=idx)
    return {"x": x, "y": y, "z": z}


def test_directional_matrix_shape():
    s = _series()
    M = directional_dependence_matrix(s, max_lag=3)
    assert M.shape == (3, 3)
    assert list(M.index) == list(s.keys())


def test_infer_dag_shape_and_acyclic():
    s = _series()
    dag = infer_dag(s, max_lag=3, threshold=0.05)
    assert dag.shape == (3, 3)
    # acyclic check
    adj = dag.values
    # Kahn
    indeg = adj.sum(axis=0).copy()
    q = [i for i in range(3) if indeg[i] == 0]
    cnt = 0
    while q:
        u = q.pop()
        cnt += 1
        for v in range(3):
            if adj[u, v] == 1:
                indeg[v] -= 1
                if indeg[v] == 0:
                    q.append(v)
    assert cnt == 3


def test_no_self_loops():
    s = _series()
    dag = infer_dag(s, max_lag=3, threshold=0.0)
    for i in range(3):
        assert dag.iloc[i, i] == 0


def test_causal_parents_list():
    s = _series()
    dag = infer_dag(s, max_lag=3, threshold=0.05)
    cp = causal_parents(dag, "y")
    assert isinstance(cp, list)


def test_enforce_acyclic():
    A = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], dtype=int)
    out = enforce_acyclic(A.astype(float))
    # should break cycle
    indeg = out.sum(axis=0).copy()
    q = [i for i in range(3) if indeg[i] == 0]
    cnt = 0
    while q:
        u = q.pop()
        cnt += 1
        for v in range(3):
            if out[u, v] == 1:
                indeg[v] -= 1
                if indeg[v] == 0:
                    q.append(v)
    assert cnt == 3
