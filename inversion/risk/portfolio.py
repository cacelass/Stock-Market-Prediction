"""
Optimización de portafolio Markowitz para gestión de posiciones.
Maximiza Sharpe ratio con restricciones de concentración y VaR.

Adaptado de edgebet para trading/inversión.

ESTADO: herramienta SOLO investigación/offline.
NO está cableada al pipeline de producción: el sistema de trading usa
kelly.py (KELLY_FRACTION=0.10, MAX_EXPOSURE_PCT=0.15) con Kelly fraccional.
Unicos importers: tests y módulos de optimización.
NO activar en producción sin comparación OOS vs Kelly — el enfoque
Markowitz con covarianza no siempre supera al Kelly conservador OOS.
"""

from __future__ import annotations
import logging
import numpy as np
import pandas as pd
from scipy.optimize import minimize

logger = logging.getLogger(__name__)

# Restricciones del portafolio
MAX_CONCENTRATION: float = 0.30  # max 30% en un solo activo
MIN_EDGE_PORTFOLIO: float = 0.02  # edge minimo para entrar (2%)
RISK_FREE_RATE: float = 0.0  # tasa libre de riesgo


def _portfolio_stats(weights: np.ndarray, mu: np.ndarray, cov: np.ndarray) -> tuple:
    """Calcula rendimiento, volatilidad y Sharpe del portafolio."""
    ret = weights @ mu
    vol = float(np.sqrt(weights @ cov @ weights))
    sharpe = (ret - RISK_FREE_RATE) / vol if vol > 1e-8 else 0.0
    return ret, vol, sharpe


def _neg_sharpe(weights: np.ndarray, mu: np.ndarray, cov: np.ndarray) -> float:
    return -_portfolio_stats(weights, mu, cov)[2]


def optimal_portfolio(
    expected_returns: np.ndarray,
    cov_matrix: np.ndarray,
    max_concentration: float = MAX_CONCENTRATION,
    allow_short: bool = False,
) -> dict:
    """
    Calcula el portafolio óptimo que maximiza Sharpe ratio.
    
    Args:
        expected_returns: array de rendimientos esperados por activo
        cov_matrix: matriz de covarianza de rendimientos
        max_concentration: peso máximo por activo (default 0.30)
        allow_short: si permite ventas en corto (default False)
    
    Returns:
        dict con weights, expected_return, volatility, sharpe_ratio
    """
    n = len(expected_returns)
    if n == 1:
        vol = float(np.sqrt(cov_matrix[0, 0]))
        return {
            "weights": np.array([1.0]),
            "expected_return": float(expected_returns[0]),
            "volatility": vol,
            "sharpe_ratio": float(expected_returns[0] / max(vol, 1e-8)),
            "converged": True,
            "n_assets": 1,
        }
    if expected_returns.max() <= 0:
        w = np.zeros(n)
        # No normalizar: respetar max_concentration incluso cuando todos los
        # retornos son <=0 (evitar concentración del 100% en un solo activo).
        w[np.argmax(expected_returns)] = min(1.0, max_concentration)
        ret, vol, sharpe = _portfolio_stats(w, expected_returns, cov_matrix)
        return {"weights": w, "expected_return": ret, "volatility": vol, 
                "sharpe_ratio": sharpe, "converged": True, "n_assets": n}
    
    mc = max(max_concentration, 1.0 / n + 0.01)
    constraints = [
        {"type": "eq", "fun": lambda w: w.sum() - 1.0},
    ]
    bounds = [(0.0, mc)] * n if not allow_short else [(0.0, 1.0)] * n
    
    best_result = None
    best_sharpe = -np.inf
    
    for seed in range(5):
        w0 = np.random.default_rng(seed).dirichlet(np.ones(n), 1)[0]
        w0 = np.clip(w0, 0.0, mc)
        w0 /= w0.sum()
        result = minimize(
            _neg_sharpe, w0, args=(expected_returns, cov_matrix),
            method="SLSQP", bounds=bounds, constraints=constraints,
            options={"maxiter": 2000, "ftol": 1e-9},
        )
        if result is None:
            continue
        _, _, sharpe = _portfolio_stats(result.x, expected_returns, cov_matrix)
        if sharpe > best_sharpe:
            best_sharpe = sharpe
            best_result = result
    
    w = best_result.x if best_result is not None else np.ones(n) / n
    ret, vol, sharpe = _portfolio_stats(w, expected_returns, cov_matrix)
    return {
        "weights": w,
        "expected_return": ret,
        "volatility": vol,
        "sharpe_ratio": sharpe,
        "converged": best_result is not None and best_result.success,
        "n_assets": n,
    }


def efficient_frontier(
    expected_returns: np.ndarray,
    cov_matrix: np.ndarray,
    n_points: int = 20,
    max_concentration: float = MAX_CONCENTRATION,
) -> list[dict]:
    """
    Calcula la frontera eficiente del portafolio.
    
    Args:
        expected_returns: array de rendimientos esperados por activo
        cov_matrix: matriz de covarianza de rendimientos
        n_points: numero de puntos en la frontera (default 20)
        max_concentration: peso máximo por activo (default 0.30)
    
    Returns:
        lista de dicts con return, volatility, sharpe, weights
    """
    n = len(expected_returns)
    if n <= 1:
        return []
    
    mc = max(max_concentration, 1.0 / n + 0.01)
    ret_min = expected_returns.min()
    ret_max = expected_returns.max()
    target_returns = np.linspace(ret_min, ret_max, n_points)
    
    frontier = []
    bounds = [(0.0, mc)] * n
    
    for target in target_returns:
        constraints = [
            {"type": "eq", "fun": lambda w: w.sum() - 1.0},
            {"type": "eq", "fun": lambda w, t=target: float(w @ expected_returns - t)},
        ]
        best_result = None
        best_vol = np.inf
        
        for seed in range(5):
            w0 = np.random.default_rng(seed + 42).dirichlet(np.ones(n), 1)[0]
            w0 = np.clip(w0, 0.0, mc)
            w0 /= w0.sum()
            result = minimize(
                lambda w: float(np.sqrt(w @ cov_matrix @ w)),
                w0, method="SLSQP", bounds=bounds, constraints=constraints,
                options={"maxiter": 2000, "ftol": 1e-9},
            )
            if result.success:
                vol = float(np.sqrt(result.x @ cov_matrix @ result.x))
                if vol < best_vol:
                    best_vol = vol
                    best_result = result
        
        if best_result is not None:
            w = best_result.x
            vol = best_vol
            sharpe = (target - RISK_FREE_RATE) / vol if vol > 1e-8 else 0.0
            frontier.append({"return": target, "volatility": vol, 
                           "sharpe": sharpe, "weights": w})
    
    return frontier


def portfolio_from_signals(
    signals: list[dict],
    bankroll: float = 10000.0,
    max_concentration: float = MAX_CONCENTRATION,
    std_scale: float = 1.5,
    same_sector_corr: float = 0.10,
    max_exposure_pct: float = 0.15,
) -> dict:
    """
    Calcula asignación de capital basada en señales de trading.
    
    Args:
        signals: lista de dicts con 'name', 'edge', 'p_modelo', 'price_ratio',
                 'sector' y 'date' de cada señal
        bankroll: capital disponible (default 10000)
        max_concentration: peso máximo por activo (default 0.30)
        std_scale: factor de escala para volatilidad (default 1.5)
        same_sector_corr: correlación intra-sector (default 0.10)
        max_exposure_pct: exposicion maxima total (default 0.15)
    
    Returns:
        dict con n_signals, weights, position_sizes, expected_return, volatility
    """
    if not signals:
        return {"n_signals": 0, "weights": np.array([]), 
                "position_sizes": {}, "expected_return": 0.0, 
                "volatility": 0.0, "sharpe_ratio": 0.0}
    
    n = len(signals)
    names = [s.get("name", f"asset_{i}") for i, s in enumerate(signals)]
    edges = np.array([max(s.get("edge", 0.0), 0.001) for s in signals], dtype=float)
    
    # Volatilidad por activo a partir de p y ratio de precio
    p_arr = np.array([float(s.get("p_modelo", 0.5) or 0.5) for s in signals], dtype=float)
    o_arr = np.array([float(s.get("price_ratio", 1.1) or 1.1) for s in signals], dtype=float)
    stds = np.sqrt(np.maximum(p_arr * (o_arr - 1.0) ** 2 + (1.0 - p_arr), 1e-6)) * std_scale
    
    mu = edges
    cov = np.diag(stds ** 2)
    
    for i in range(n):
        for j in range(i + 1, n):
            same_sector = (signals[i].get("sector") and signals[j].get("sector") and 
                         signals[i]["sector"] == signals[j]["sector"])
            same_day = (signals[i].get("date") and signals[j].get("date") and 
                       signals[i]["date"] == signals[j]["date"])
            corr = same_sector_corr if (same_sector and same_day) else 0.0
            cov[i, j] = corr * stds[i] * stds[j]
            cov[j, i] = cov[i, j]
    
    opt = optimal_portfolio(mu, cov, max_concentration)
    
    position_sizes = {names[i]: float(opt["weights"][i] * bankroll * max_exposure_pct) 
                     for i in range(n)}
    
    return {
        "n_signals": n,
        "weights": opt["weights"],
        "position_sizes": position_sizes,
        "expected_return": opt["expected_return"],
        "volatility": opt["volatility"],
        "sharpe_ratio": opt["sharpe_ratio"],
        "converged": opt["converged"],
    }


def allocate_positions(
    signals_df: pd.DataFrame,
    bankroll: float,
    max_concentration: float = MAX_CONCENTRATION,
) -> pd.DataFrame:
    """
    Asigna posiciones a un DataFrame de senales basado en Markowitz.
    
    Args:
        signals_df: DataFrame con columnas 'signal' y 'edge'
        bankroll: capital disponible
        max_concentration: peso máximo por activo (default 0.30)
    
    Returns:
        DataFrame con columnas markowitz_weight y markowitz_position_size
    """
    if signals_df.empty or "signal" not in signals_df.columns:
        return signals_df
    
    active = signals_df[signals_df["signal"]].copy()
    if active.empty:
        signals_df["markowitz_weight"] = 0.0
        signals_df["markowitz_position_size"] = 0.0
        return signals_df
    
    # Build signals dict from columns directly — no iterrows overhead
    match_ids = [str(idx) for idx in active.index]
    edges = active["edge"].values if "edge" in active.columns else np.full(len(active), 0.0)
    price_ratios = active["price_ratio"].values if "price_ratio" in active.columns else np.full(len(active), 1.1)
    sectors = active["sector"].values if "sector" in active.columns else np.full(len(active), "")
    dates = active["date"].values if "date" in active.columns else np.full(len(active), "")
    
    signals = [
        {"name": n, "edge": float(e), "price_ratio": float(p), 
         "sector": str(sector), "date": str(d)}
        for n, e, p, sector, d in zip(match_ids, edges, price_ratios, sectors, dates)
    ]
    
    result = portfolio_from_signals(signals, bankroll, max_concentration)
    active["markowitz_weight"] = result["weights"]
    active["markowitz_position_size"] = result["position_sizes"].values()
    
    signals_df["markowitz_weight"] = 0.0
    signals_df["markowitz_position_size"] = 0.0
    signals_df.loc[active.index, "markowitz_weight"] = active["markowitz_weight"]
    signals_df.loc[active.index, "markowitz_position_size"] = active["markowitz_position_size"]
    return signals_df
