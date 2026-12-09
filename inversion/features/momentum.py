"""
momentum.py — Features de momentum para predicción de acciones.

Adaptado de edgebet para trading/inversión.
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def add_momentum_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features de momentum basadas en rendimientos.
    
    Args:
        df: DataFrame con columna 'returns'
    
    Returns:
        DataFrame con features de momentum añadidas
    """
    df = df.copy()
    
    # Momentum a diferentes horizontes
    df['momentum_5d'] = df['returns'].rolling(5).sum()
    df['momentum_10d'] = df['returns'].rolling(10).sum()
    df['momentum_20d'] = df['returns'].rolling(20).sum()
    df['momentum_60d'] = df['returns'].rolling(60).sum()
    
    # Momentum ajustado por volatilidad
    df['vol_5d'] = df['returns'].rolling(5).std()
    df['vol_20d'] = df['returns'].rolling(20).std()
    
    df['momentum_vol_adj_5d'] = df['momentum_5d'] / df['vol_5d']
    df['momentum_vol_adj_20d'] = df['momentum_20d'] / df['vol_20d']
    
    # Acceleración del momentum
    df['momentum_accel_5d'] = df['momentum_5d'].diff(5)
    df['momentum_accel_20d'] = df['momentum_20d'].diff(20)
    
    return df


def compute_momentum_score(df: pd.DataFrame, weights: dict = None) -> pd.Series:
    """
    Calcula un score de momentum combinado.
    
    Args:
        df: DataFrame con features de momentum
        weights: pesos para combinar diferentes horizontes
    
    Returns:
        Series con el score de momentum
    """
    if weights is None:
        weights = {'momentum_5d': 0.4, 'momentum_20d': 0.3, 'momentum_60d': 0.3}
    
    score = pd.Series(0.0, index=df.index)
    for col, w in weights.items():
        if col in df.columns:
            score += w * df[col].fillna(0)
    
    return score
