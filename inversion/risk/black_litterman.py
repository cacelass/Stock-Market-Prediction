"""edgebet/risk/black_litterman.py — Portfolio Black-Litterman para apuestas.

Implementa el modelo Black-Litterman para optimización de cartera de apuestas.
Combina un prior del mercado (implied probabilities / retornos implícitos)
con views del modelo (p_model) ponderadas por confianza (incertidumbre Ω).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass(frozen=True)
class BlackLittermanResult:
    """Resultado del modelo Black-Litterman."""
    posterior_returns: list[float]
    posterior_covariance: list[list[float]]
    optimal_weights: list[float]
    confidence_adjusted: list[float]
    n_views: int


class BlackLittermanPortfolio:
    """Optimizador Black-Litterman para carteras de apuestas."""

    def __init__(self, tau: float = 0.05, risk_aversion: float = 1.0) -> None:
        self.tau = float(tau)
        self.risk_aversion = float(risk_aversion)

    def compute_posterior(
        self,
        prior_returns: np.ndarray,
        prior_covariance: np.ndarray,
        views: np.ndarray,
        view_confidences: np.ndarray,
        view_matrix: Optional[np.ndarray] = None,
    ) -> BlackLittermanResult:
        mu = np.asarray(prior_returns, dtype=float).ravel()
        sigma = np.asarray(prior_covariance, dtype=float)
        q = np.asarray(views, dtype=float).ravel()
        omega_diag = np.asarray(view_confidences, dtype=float).ravel()

        n = mu.shape[0]
        if view_matrix is None:
            p = np.eye(n, dtype=float)
        else:
            p = np.asarray(view_matrix, dtype=float)

        omega = np.diag(omega_diag)
        tau_sigma = self.tau * sigma
        tau_sigma_inv = np.linalg.inv(tau_sigma)

        m = p @ tau_sigma @ p.T + omega
        m_inv = np.linalg.inv(m)

        posterior_mu = mu + tau_sigma_inv @ p.T @ m_inv @ (q - p @ mu)

        posterior_sigma = (
            sigma
            + tau_sigma_inv
            - tau_sigma_inv @ p.T @ m_inv @ p @ tau_sigma_inv
        )

        confidence_adjusted = [float(1.0 / (1.0 + float(v))) for v in omega_diag]

        weights = self.optimal_weights(posterior_mu, posterior_sigma, max_exposure=1.0)

        return BlackLittermanResult(
            posterior_returns=[float(x) for x in posterior_mu],
            posterior_covariance=[[float(x) for x in row] for row in posterior_sigma],
            optimal_weights=weights,
            confidence_adjusted=confidence_adjusted,
            n_views=int(q.shape[0]),
        )

    def optimal_weights(
        self,
        posterior_returns: np.ndarray,
        posterior_covariance: np.ndarray,
        max_exposure: float = 1.0,
    ) -> list[float]:
        mu = np.asarray(posterior_returns, dtype=float).ravel()
        sigma = np.asarray(posterior_covariance, dtype=float)

        try:
            inv_sigma = np.linalg.inv(sigma)
        except np.linalg.LinAlgError:
            inv_sigma = np.linalg.pinv(sigma)

        w = (1.0 / self.risk_aversion) * (inv_sigma @ mu)
        w = np.where(w < 0, 0.0, w)

        total = float(w.sum())
        if total > 0 and max_exposure is not None:
            w = w / total * float(max_exposure)

        return [float(x) for x in w]
