"""
Cross-validated shrinkage covariance for minimum-variance portfolios.

PAPER-0213 (Husmann, Shivarova & Steinert, arXiv:1910.13960): in the
high-dimensional regime (assets comparable to / exceeding observations)
the sample covariance is ill-conditioned and its global minimum-variance
(GMV) portfolio performs poorly out of sample.  This module adapts that
idea narrowly to the risk/portfolio layer only: no signal, feature or
model code is touched.

Estimator
---------
Shrinkage of the sample covariance ``S`` toward its diagonal::

    Sigma(delta) = (1 - delta) * S + delta * diag(S),   delta in [0, 1]

``delta = 0`` is the sample covariance, ``delta = 1`` keeps only the
asset variances (correlations shrunk to zero).

Selection criterion (picked and documented)
-------------------------------------------
The intensity is chosen by expanding-window time-series (block)
cross-validation minimizing the **out-of-sample variance of the GMV
portfolio** built from each fold's training block::

    score(delta) = mean over folds of  Var( w(delta)' r_test )

i.e. the quantity the GMV portfolio actually optimizes, rather than a
Gaussian negative log-likelihood of the covariance itself.  The same
``min_variance_weights`` helper is used inside the folds and for the
final portfolio, so selection and deployment are consistent.

Long-only weights are obtained without any QP/cvxpy dependency: the
unconstrained GMV solution ``w ~ Sigma^{-1} 1`` is computed with
escalating ridge jitter (singular inputs fall back gracefully), then
negative weights are clipped to zero and the remainder renormalized to
sum to one.  This is a documented fallback, not a constrained optimizer.

Only numpy/pandas are used.  Research/offline risk tool, like
``portfolio.py``: not wired into the production Kelly sizing path.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike
from typing import Any
__all__ = [
    "DEFAULT_CANDIDATES",
    "shrinkage_covariance",
    "min_variance_weights",
    "select_shrinkage_intensity",
    "cross_validated_covariance",
]

#: Default shrinkage intensities searched by the CV: 0.00, 0.05, ..., 1.00.
DEFAULT_CANDIDATES: tuple[float, ...] = tuple(float(v) for v in np.linspace(0.0, 1.0, 21))

_JITTER_SCHEDULE: tuple[float, ...] = (0.0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4)


def _as_returns_array(returns: pd.DataFrame | ArrayLike) -> np.ndarray:
    """Coerce a (T, N) array/DataFrame of returns to a finite float array."""
    values: np.ndarray
    if isinstance(returns, pd.DataFrame):
        values = returns.to_numpy(dtype=float)
    else:
        values = np.asarray(returns, dtype=float)
    if values.ndim != 2:
        raise ValueError(f"returns must be 2-D (observations x assets), got shape {values.shape}")
    if values.shape[0] < 2:
        raise ValueError("need at least 2 observations to estimate a covariance")
    if values.shape[1] < 1:
        raise ValueError("need at least 1 asset")
    if not np.all(np.isfinite(values)):
        raise ValueError("returns must be finite (no NaN/inf)")
    return values


def _ensure_psd(cov: np.ndarray) -> np.ndarray:
    """Symmetrize and clip (numerically) negative eigenvalues to zero."""
    sym: np.ndarray = 0.5 * (cov + cov.T)
    eigvals, eigvecs = np.linalg.eigh(sym)
    if eigvals.min() < 0.0:
        clipped = np.maximum(eigvals, 0.0)
        sym = (eigvecs * clipped) @ eigvecs.T
        sym = 0.5 * (sym + sym.T)
    return sym


def _sample_covariance(x: np.ndarray) -> np.ndarray:
    if x.shape[0] == 1:
        return np.zeros((x.shape[1], x.shape[1]))
    # np.cov handles the single-asset case returning a scalar-like 0-d/1x1.
    cov = np.atleast_2d(np.cov(x, rowvar=False, ddof=1))
    return _ensure_psd(cov)


def shrinkage_covariance(returns: pd.DataFrame | ArrayLike, intensity: float) -> np.ndarray:
    """
    Sample covariance of ``returns`` shrunk toward its diagonal.

    ``intensity`` delta in [0, 1]: 0 -> sample covariance,
    1 -> diagonal matrix of asset variances.  The result is symmetric
    positive semidefinite (up to numerical precision), including for
    constant assets (zero-variance rows/columns) and singular inputs.
    """
    delta = float(intensity)
    if not (0.0 <= delta <= 1.0):
        raise ValueError(f"shrinkage intensity must lie in [0, 1], got {delta}")
    x = _as_returns_array(returns)
    sample = _sample_covariance(x)
    target = np.diag(np.diag(sample))
    return _ensure_psd((1.0 - delta) * sample + delta * target)


def min_variance_weights(cov: ArrayLike, long_only: bool = True) -> np.ndarray:
    """
    Global minimum-variance weights for a covariance matrix.

    Unconstrained solution ``w = Sigma^{-1} 1 / (1' Sigma^{-1} 1)`` via
    ``numpy.linalg.solve`` with escalating ridge jitter (pseudo-inverse
    as last resort), which keeps singular/constant-asset inputs finite.
    With ``long_only=True`` (default) negative weights are clipped to
    zero and the rest renormalized to sum to 1 — a simple fallback in
    lieu of a QP solver.  Degenerate inputs (all-zero covariance,
    vanishing denominator) yield equal weights.

    Always returns weights summing to 1 (within tolerance).
    """
    sigma = np.asarray(cov, dtype=float)
    if sigma.ndim != 2 or sigma.shape[0] != sigma.shape[1]:
        raise ValueError(f"cov must be a square 2-D matrix, got shape {sigma.shape}")
    if sigma.shape[0] < 1:
        raise ValueError("cov must have at least one asset")
    if not np.all(np.isfinite(sigma)):
        raise ValueError("cov must be finite (no NaN/inf)")

    n = sigma.shape[0]
    if n == 1:
        return np.array([1.0])

    sigma = _ensure_psd(sigma)
    scale = float(np.mean(np.diag(sigma)))
    if scale <= 0.0:
        # All-zero covariance: every portfolio has zero variance.
        return np.full(n, 1.0 / n)

    ones = np.ones(n)
    raw = None
    for jitter_rel in _JITTER_SCHEDULE:
        try:
            candidate = np.linalg.solve(sigma + (jitter_rel * scale) * np.eye(n), ones)
        except np.linalg.LinAlgError:
            continue
        if np.all(np.isfinite(candidate)) and candidate.sum() != 0.0:
            raw = candidate
            break
    if raw is None:
        raw = np.linalg.pinv(sigma) @ ones

    denom = float(raw.sum())
    if not np.isfinite(denom) or denom == 0.0:
        return np.full(n, 1.0 / n)
    weights = raw / denom

    if long_only:
        weights = np.clip(weights, 0.0, None)
        total = float(weights.sum())
        if total <= 0.0 or not np.isfinite(total):
            return np.full(n, 1.0 / n)
        weights = weights / total
    return weights


def _expanding_splits(n_obs: int, n_folds: int) -> list[tuple[slice, slice]]:
    """
    Expanding-window time-series splits: an initial training block, then
    consecutive test blocks of (roughly) equal size, each fold training
    on everything strictly before its test block.  ``n_folds`` is reduced
    automatically when the series is too short to keep every block >= 2.
    """
    if n_folds < 1:
        raise ValueError(f"n_folds must be >= 1, got {n_folds}")
    folds = int(n_folds)
    while folds > 1 and n_obs // (folds + 1) < 2:
        folds -= 1
    block = n_obs // (folds + 1)
    if block < 2:
        raise ValueError(
            f"need at least {2 * (folds + 1)} observations for {folds}-fold "
            f"expanding-window CV, got {n_obs}"
        )
    splits: list[tuple[slice, slice]] = []
    train_end = block
    for k in range(folds):
        test_end = n_obs if k == folds - 1 else train_end + block
        splits.append((slice(0, train_end), slice(train_end, test_end)))
        train_end = test_end
    return splits


def _validate_candidates(candidates: Iterable[float]) -> tuple[float, ...]:
    values = tuple(sorted({float(c) for c in candidates}))
    if not values:
        raise ValueError("at least one candidate intensity is required")
    if any(not (0.0 <= v <= 1.0) for v in values):
        raise ValueError(f"candidate intensities must lie in [0, 1], got {values}")
    return values


def _cv_scores(x: np.ndarray, candidates: tuple[float, ...], n_folds: int,
               long_only: bool) -> dict[float, float]:
    """Mean OOS GMV-portfolio variance per candidate over expanding folds."""
    splits = _expanding_splits(x.shape[0], n_folds)
    scores: dict[float, float] = {}
    for delta in candidates:
        fold_scores = []
        for train_slice, test_slice in splits:
            cov_train = shrinkage_covariance(x[train_slice], delta)
            w = min_variance_weights(cov_train, long_only=long_only)
            test_returns = x[test_slice]
            portfolio = test_returns @ w
            fold_scores.append(float(np.var(portfolio, ddof=1)) if portfolio.size > 1 else 0.0)
        scores[delta] = float(np.mean(fold_scores))
    return scores


def select_shrinkage_intensity(returns: pd.DataFrame | ArrayLike, candidates: Iterable[float] | None = None,
                               n_folds: int = 5,
                               long_only: bool = True) -> float:
    """
    CV-selected shrinkage intensity in [0, 1].

    Expanding-window time-series CV (see module docstring); the winner
    minimizes the mean out-of-sample variance of the long-only
    minimum-variance portfolio.  Ties go to the smallest candidate
    (least shrinkage), deterministically.
    """
    x = _as_returns_array(returns)
    cand = _validate_candidates(DEFAULT_CANDIDATES if candidates is None else candidates)
    scores = _cv_scores(x, cand, n_folds, long_only)
    best = min(cand, key=lambda d: scores[d])  # cand is sorted: deterministic tie-break
    return float(best)


def cross_validated_covariance(returns: pd.DataFrame | ArrayLike, candidates: Iterable[float] | None = None,
                               n_folds: int = 5,
                               long_only: bool = True) -> dict[str, Any]:
    """
    Full-sample shrinkage covariance at the CV-selected intensity, with
    its minimum-variance weights.

    Returns a dict with keys:

    - ``covariance``: PSD ndarray shrunk at the selected intensity
    - ``intensity``: selected delta in [0, 1]
    - ``weights``: long-only GMV weights (sum to 1) for ``covariance``
    - ``scores``: ``{candidate intensity: mean OOS portfolio variance}``
    - ``candidates``: the candidate intensities that were searched
    """
    x = _as_returns_array(returns)
    cand = _validate_candidates(DEFAULT_CANDIDATES if candidates is None else candidates)
    scores = _cv_scores(x, cand, n_folds, long_only)
    intensity = float(min(cand, key=lambda d: scores[d]))
    covariance = shrinkage_covariance(x, intensity)
    weights = min_variance_weights(covariance, long_only=long_only)
    return {
        "covariance": covariance,
        "intensity": intensity,
        "weights": weights,
        "scores": scores,
        "candidates": cand,
    }
