"""
backtest_engine.py — Motor de backtesting para estrategias de trading.

Adaptado de edgebet para trading/inversión.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from typing import Optional


class BacktestEngine:
    """
    Motor de backtesting para evaluar estrategias de trading.
    
    Args:
        initial_capital: Capital inicial (default 10000)
        commission: Comisión por operación (default 0.001 = 0.1%)
        slippage: Slippage estimado (default 0.0005 = 0.05%)
    """
    
    def __init__(
        self,
        initial_capital: float = 10000.0,
        commission: float = 0.001,
        slippage: float = 0.0005,
    ):
        self.initial_capital = initial_capital
        self.commission = commission
        self.slippage = slippage
        self.capital = initial_capital
        self.positions = []
        self.trades = []
    
    def execute_signal(
        self,
        signal: dict,
        price: float,
        date: str,
    ) -> dict:
        """
        Ejecuta una señal de trading.
        
        Args:
            signal: dict con 'action', 'weight', 'confidence'
            price: Precio de ejecución
            date: Fecha de la operación
        
        Returns:
            dict con resultado de la operación
        """
        action = signal.get("action", "hold")
        weight = signal.get("weight", 0.0)
        confidence = signal.get("confidence", 0.5)
        
        # Calcular tamaño de posición
        position_size = self.capital * weight
        
        # Aplicar comisión y slippage
        execution_price = price * (1 + self.slippage if action == "buy" else 1 - self.slippage)
        commission_cost = position_size * self.commission
        
        if action == "buy":
            self.capital -= position_size + commission_cost
            self.positions.append({
                "asset": signal.get("asset", "unknown"),
                "entry_price": execution_price,
                "size": position_size,
                "date": date,
                "confidence": confidence,
            })
            trade = {
                "date": date,
                "action": "buy",
                "price": execution_price,
                "size": position_size,
                "commission": commission_cost,
                "confidence": confidence,
            }
        elif action == "sell":
            self.capital += position_size - commission_cost
            trade = {
                "date": date,
                "action": "sell",
                "price": execution_price,
                "size": position_size,
                "commission": commission_cost,
                "confidence": confidence,
            }
        else:
            trade = {
                "date": date,
                "action": "hold",
                "price": price,
                "size": 0,
                "commission": 0,
                "confidence": confidence,
            }
        
        self.trades.append(trade)
        return trade
    
    def get_performance(self) -> dict:
        """
        Calcula métricas de rendimiento del backtest.
        
        Returns:
            dict con métricas de rendimiento
        """
        if not self.trades:
            return {"n_trades": 0, "total_return": 0.0, "sharpe_ratio": 0.0}
        
        # Calcular retornos
        returns = []
        for trade in self.trades:
            if trade["action"] == "buy":
                returns.append(-trade["commission"] / self.initial_capital)
            elif trade["action"] == "sell":
                returns.append(trade["commission"] / self.initial_capital)
        
        if not returns:
            return {"n_trades": len(self.trades), "total_return": 0.0, "sharpe_ratio": 0.0}
        
        total_return = (self.capital - self.initial_capital) / self.initial_capital
        mean_return = np.mean(returns)
        std_return = np.std(returns)
        sharpe_ratio = mean_return / std_return if std_return > 0 else 0.0
        
        # Calcular drawdown
        cumulative = np.cumprod([1 + r for r in returns])
        peak = np.maximum.accumulate(cumulative)
        drawdown = (peak - cumulative) / peak
        max_drawdown = np.max(drawdown)
        
        return {
            "n_trades": len(self.trades),
            "total_return": total_return,
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": max_drawdown,
            "final_capital": self.capital,
        }
    
    def reset(self):
        """Reinicia el motor de backtesting."""
        self.capital = self.initial_capital
        self.positions = []
        self.trades = []
