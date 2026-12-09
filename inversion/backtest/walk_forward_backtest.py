"""
walk_forward_backtest.py — Walk-forward backtesting para estrategias de trading.

Adaptado de edgebet para trading/inversión.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from typing import Optional, Callable


def walk_forward_backtest(
    df: pd.DataFrame,
    train_size: int = 252,  # 1 año de datos diarios
    test_size: int = 21,    # 1 mes de test
    step_size: int = 21,    # Paso de 1 mes
    model_factory: Optional[Callable] = None,
    signal_generator: Optional[Callable] = None,
) -> pd.DataFrame:
    """
    Ejecuta walk-forward backtesting.
    
    Args:
        df: DataFrame con datos históricos y columnas de features
        train_size: Tamaño de la ventana de entrenamiento
        test_size: Tamaño de la ventana de test
        step_size: Paso entre ventanas
        model_factory: Función para crear modelos
        signal_generator: Función para generar señales
    
    Returns:
        DataFrame con resultados del backtesting
    """
    results = []
    
    n = len(df)
    train_start = 0
    
    while train_start + train_size + test_size <= n:
        train_end = train_start + train_size
        test_end = train_end + test_size
        
        train_df = df.iloc[train_start:train_end]
        test_df = df.iloc[train_end:test_end]
        
        # Entrenar modelo
        if model_factory:
            model = model_factory(train_df)
        else:
            model = None
        
        # Generar señales
        if signal_generator:
            signals = signal_generator(model, test_df)
        else:
            signals = pd.DataFrame(index=test_df.index)
            signals['signal'] = 0
        
        # Guardar resultados
        for i, date in enumerate(test_df.index):
            results.append({
                'date': date,
                'actual_return': test_df.iloc[i].get('returns', 0),
                'signal': signals.iloc[i].get('signal', 0) if len(signals) > i else 0,
                'train_period': f"{train_start}-{train_end}",
                'test_period': f"{train_end}-{test_end}",
            })
        
        train_start += step_size
    
    return pd.DataFrame(results)


def evaluate_signals(signals_df: pd.DataFrame) -> dict:
    """
    Evalúa el rendimiento de las señales generadas.
    
    Args:
        signals_df: DataFrame con 'signal' y 'actual_return'
    
    Returns:
        dict con métricas de evaluación
    """
    if len(signals_df) == 0:
        return {"n_signals": 0, "win_rate": 0.0, "avg_return": 0.0}
    
    # Filtrar señales no nulas
    active = signals_df[signals_df['signal'] != 0]
    
    if len(active) == 0:
        return {"n_signals": len(signals_df), "win_rate": 0.0, "avg_return": 0.0}
    
    # Calcular métricas
    correct_signals = (active['signal'] * active['actual_return'] > 0).sum()
    win_rate = correct_signals / len(active)
    avg_return = active['actual_return'].mean()
    
    # Retorno acumulado
    cumulative_return = (1 + active['actual_return']).prod() - 1
    
    return {
        "n_signals": len(signals_df),
        "active_signals": len(active),
        "win_rate": win_rate,
        "avg_return": avg_return,
        "cumulative_return": cumulative_return,
    }
