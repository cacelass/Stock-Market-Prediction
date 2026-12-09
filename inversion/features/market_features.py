"""
market_features.py — Features de mercado para predicción de acciones.

Adaptado de edgebet para trading/inversión.
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def add_market_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features de mercado basadas en datos de trading.
    
    Args:
        df: DataFrame con columnas 'close', 'volume', 'returns'
    
    Returns:
        DataFrame con features añadidas
    """
    df = df.copy()
    
    # Media móvil de rendimientos
    df['returns_ma_5'] = df['returns'].rolling(5).mean()
    df['returns_ma_20'] = df['returns'].rolling(20).mean()
    
    # Volatilidad rolling
    df['volatility_5'] = df['returns'].rolling(5).std()
    df['volatility_20'] = df['returns'].rolling(20).std()
    
    # Ratio volumen relativo
    df['volume_ma_20'] = df['volume'].rolling(20).mean()
    df['volume_ratio'] = df['volume'] / df['volume_ma_20']
    
    return df


def add_technical_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features técnicas (RSI, MACD, Bollinger Bands).
    
    Args:
        df: DataFrame con columna 'close'
    
    Returns:
        DataFrame con features técnicas añadidas
    """
    df = df.copy()
    
    # RSI (Relative Strength Index)
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # MACD
    ema_12 = df['close'].ewm(span=12).mean()
    ema_26 = df['close'].ewm(span=26).mean()
    df['macd'] = ema_12 - ema_26
    df['macd_signal'] = df['macd'].ewm(span=9).mean()
    df['macd_histogram'] = df['macd'] - df['macd_signal']
    
    # Bollinger Bands
    df['bb_middle'] = df['close'].rolling(20).mean()
    df['bb_std'] = df['close'].rolling(20).std()
    df['bb_upper'] = df['bb_middle'] + 2 * df['bb_std']
    df['bb_lower'] = df['bb_middle'] - 2 * df['bb_std']
    df['bb_position'] = (df['close'] - df['bb_lower']) / (df['bb_upper'] - df['bb_lower'])
    
    return df


def add_fundamental_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features fundamentales (P/E, P/B, etc.).
    
    Args:
        df: DataFrame con columnas fundamentales
    
    Returns:
        DataFrame con features fundamentales añadidas
    """
    df = df.copy()
    
    # Ratio P/E relativo
    if 'pe_ratio' in df.columns and 'sector_pe' in df.columns:
        df['pe_relative'] = df['pe_ratio'] / df['sector_pe']
    
    # Ratio P/B relativo
    if 'pb_ratio' in df.columns and 'sector_pb' in df.columns:
        df['pb_relative'] = df['pb_ratio'] / df['sector_pb']
    
    # Yield relativo
    if 'dividend_yield' in df.columns and 'sector_yield' in df.columns:
        df['yield_relative'] = df['dividend_yield'] / df['sector_yield']
    
    return df
