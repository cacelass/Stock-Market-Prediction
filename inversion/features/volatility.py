"""
volatility.py — Features de volatilidad para predicción de acciones.

Adaptado de edgebet para trading/inversión.
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def add_volatility_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features de volatilidad y medidas de riesgo.
    
    Args:
        df: DataFrame con columna 'returns'
    
    Returns:
        DataFrame con features de volatilidad añadidas
    """
    df = df.copy()
    
    # Volatilidades rolling
    for window in [5, 10, 20, 60]:
        df[f'vol_{window}d'] = df['returns'].rolling(window).std()
    
    # Downside volatility
    for window in [5, 20]:
        downside = df['returns'].where(df['returns'] < 0, 0)
        df[f'downside_vol_{window}d'] = downside.rolling(window).std()
    
    # Ratio de volatilidad (corto/longo)
    if 'vol_5d' in df.columns and 'vol_20d' in df.columns:
        df['vol_ratio'] = df['vol_5d'] / df['vol_20d']
    
    # Skewness y kurtosis rolling
    for window in [20, 60]:
        df[f'skew_{window}d'] = df['returns'].rolling(window).skew()
        df[f'kurtosis_{window}d'] = df['returns'].rolling(window).kurtosis()
    
    return df


def compute_realized_volatility(prices: pd.Series, window: int = 20) -> pd.Series:
    """
    Calcula volatilidad realizada.
    
    Args:
        prices: Series de precios
        window: ventana para el cálculo
    
    Returns:
        Series con volatilidad realizada
    """
    returns = prices.pct_change()
    return returns.rolling(window).std() * np.sqrt(252)


def clustering_index(returns: pd.Series, *, threshold_quantile: float = 0.8) -> float:
    """Índice simple de clustering de grandes movimientos (adaptado de Tseng & Li, 1002.0284).

    Mide cuánto se agrupan los movimientos grandes: P(large_t | large_{t-1}) / P(large).
    Valores > 1 indican clustering (colas/volatilidad persistente). Usa solo información
    de la serie pasada (no look-ahead cuando se aplica rolling).
    """
    r = pd.Series(returns).dropna()
    if len(r) < 30:
        return float("nan")
    abs_r = r.abs()
    thr = float(abs_r.quantile(threshold_quantile))
    large = (abs_r > thr).astype(int)
    p_large = float(large.mean())
    if p_large <= 0 or p_large >= 1:
        return float("nan")
    prev_large = large.shift(1)
    mask = prev_large == 1
    if mask.sum() < 5:
        return float("nan")
    p_large_given_large = float(large[mask].mean())
    return p_large_given_large / p_large


def add_clustering_features(df: pd.DataFrame, windows: tuple[int, ...] = (20, 60)) -> pd.DataFrame:
    """Añade features de clustering de volatilidad basadas en retornos absolutos.

    - `absret_autocorr_{w}d`: autocorrelación lag-1 de |returns| (persistencia).
    - `large_move_clustering_{w}d`: índice de clustering rolling de movimientos grandes.
    """
    df = df.copy()
    if "returns" not in df.columns:
        return df
    abs_ret = df["returns"].abs()
    for window in windows:
        minp = max(10, window // 2)
        df[f"absret_autocorr_{window}d"] = abs_ret.rolling(window, min_periods=minp).apply(
            lambda x: float(pd.Series(x).autocorr(lag=1)) if len(x) > 2 else np.nan,
            raw=False,
        )
        # rolling clustering index: conditional prob ratio
        thr = abs_ret.rolling(window, min_periods=minp).quantile(0.8)
        large = (abs_ret > thr).astype(float)
        large_prev = large.shift(1)
        # P(large & prev_large) / (P(large)*P(prev_large)) approximated in-window
        joint = (large * large_prev).rolling(window, min_periods=minp).mean()
        p_large = large.rolling(window, min_periods=minp).mean()
        p_prev = large_prev.rolling(window, min_periods=minp).mean()
        ratio = joint / (p_large * p_prev).replace(0.0, np.nan)
        df[f"large_move_clustering_{window}d"] = ratio
    return df
