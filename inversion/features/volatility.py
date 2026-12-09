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
