"""Multi-Asset Kelly — cartera de apuestas correlacionadas.

Kelly clásico es per-apuesta (cada apuesta independiente). La solución
matemáticamente correcta para una cartera de apuestas correlacionadas es

    w = (1/λ) · Σ^{-1} · μ

donde Σ es la matriz de covarianza de retornos y μ el vector de ventajas
esperadas. Coincide con la cartera tangente de Markowitz con aversión
al riesgo λ.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import numpy as np


@dataclass(frozen=True)
class MultiAssetKellyResult:
    weights: list[float]
    total_exposure: float
    expected_growth: float
    max_drawdown_est: float
    is_feasible: bool
    n_bets: int


_MATCH_KEYS = (
    "match_id", "match", "game", "game_id", "event_id", "fixture_id",
    "partido", "correlation_id", "event", "match_key",
)
_P_KEYS = ("p", "p_model", "probability", "prob", "p_win")
_ODDS_KEYS = ("odds", "odds_market", "odd", "decimal_odds", "cuota")


def _get_field(d: dict[str, Any], keys: tuple[str, ...], default: Any = None) -> Any:
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def _match_key(sig: dict[str, Any], idx: int) -> Any:
    key = _get_field(sig, _MATCH_KEYS)
    if key is None:
        # Fallback: par home/away si está disponible
        home = sig.get("home") or sig.get("sector")
        away = sig.get("away") or sig.get("asset")
        if home is not None or away is not None:
            return (home, away)
        return idx  # sin info → cada apuesta su propio partido
    return key


def multi_asset_kelly(
    expected_returns: np.ndarray,
    covariance_matrix: np.ndarray,
    risk_aversion: float = 1.0,
    max_exposure: float = 1.0,
) -> MultiAssetKellyResult:
    """Calcula pesos óptimos para una cartera de apuestas correlacionadas.

    w = (1/λ) · Σ^{-1} · μ  (Kelly multi-asset con aversión al riesgo λ)
    Si Σ es singular, usa pseudo-inversa.
    Clampa pesos negativos a 0 (no apostar en contra).
    """
    mu = np.asarray(expected_returns, dtype=float).ravel()
    sigma = np.asarray(covariance_matrix, dtype=float)
    n = len(mu)

    if sigma.shape != (n, n):
        # Intentar reshape defensivo
        sigma = np.reshape(sigma, (n, n))

    # Inversa (o pseudo-inversa si singular)
    try:
        inv = np.linalg.inv(sigma)
        if not np.all(np.isfinite(inv)):
            raise np.linalg.LinAlgError("singular / non-finite inverse")
    except np.linalg.LinAlgError:
        inv = np.linalg.pinv(sigma)

    lam = risk_aversion if risk_aversion and risk_aversion > 0 else 1.0
    w_raw = (1.0 / lam) * (inv @ mu)

    # Clampear negativos a 0
    w = np.where(w_raw < 0, 0.0, w_raw)

    # Normalizar para que sum(w) <= max_exposure
    total = float(np.sum(w))
    if total > max_exposure and total > 0:
        w = w * (max_exposure / total)

    weights = [float(x) for x in w]

    # Crecimiento esperado (aprox. delta-method): E[log(1+R)] ≈ wᵀμ - 0.5 wᵀΣw
    port_ret = float(w @ mu)
    port_var = float(w @ sigma @ w)
    expected_growth = port_ret - 0.5 * port_var

    # Drawdown máximo estimado (volatilidad del portfolio)
    max_drawdown_est = float(np.sqrt(max(port_var, 0.0)))

    total_exposure = float(np.sum(w))
    is_feasible = bool(np.all(w >= 0) and total_exposure <= 1.0 + 1e-12)

    return MultiAssetKellyResult(
        weights=weights,
        total_exposure=total_exposure,
        expected_growth=expected_growth,
        max_drawdown_est=max_drawdown_est,
        is_feasible=is_feasible,
        n_bets=n,
    )


def build_covariance_matrix(signals: list[dict[str, Any]], n: int | None = None) -> np.ndarray:
    """Construye matriz de covarianza a partir de señales de apuesta.

    Usa correlación 0.7 para apuestas del mismo partido, 0.0 para diferentes.
    Varianza por apuesta = p*(1-p)*odds^2.
    """
    if n is None:
        n = len(signals)
    n = int(n) if n is not None else len(signals)

    # Varianzas
    variances = np.zeros(n, dtype=float)
    for i in range(n):
        sig = signals[i] if i < len(signals) else {}
        p = _get_field(sig, _P_KEYS, 0.5)
        odds = _get_field(sig, _ODDS_KEYS, 2.0)
        try:
            p = float(p)
            odds = float(odds)
        except (TypeError, ValueError):
            p, odds = 0.5, 2.0
        variances[i] = p * (1.0 - p) * (odds ** 2)

    # Matriz
    cov = np.zeros((n, n), dtype=float)
    np.fill_diagonal(cov, variances)

    match_keys = [_match_key(signals[i] if i < len(signals) else {}, i) for i in range(n)]

    for i in range(n):
        for j in range(i + 1, n):
            if match_keys[i] == match_keys[j] and match_keys[i] is not None:
                cov_ij = 0.7 * np.sqrt(max(variances[i], 0.0) * max(variances[j], 0.0))
            else:
                cov_ij = 0.0
            cov[i, j] = cov_ij
            cov[j, i] = cov_ij

    return cov
