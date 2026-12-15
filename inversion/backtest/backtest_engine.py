"""
backtest_engine.py — Motor de backtesting para estrategias de trading.

Adaptado de edgebet para trading/inversión.

CLEAN-PIPE-001 (2026-12-15) — decisión: **corregir, no deprecar**.
El motor original no modelaba PnL por precio: en ``sell`` sumaba
``capital * weight`` al cash sin cerrar ninguna posición ni mirar el
``entry_price`` guardado, y ``get_performance`` derivaba los retornos solo
del signo de la comisión. El precio solo influía en el slippage registrado,
nunca en el resultado. La clase sí se prestaba a una corrección mínima
(posiciones en acciones + mark-to-market) preservando la API pública
(``__init__``/``execute_signal``/``get_performance``/``reset``), así que se
corrige en vez de aislarla. Ojo: sigue siendo un motor *legacy* de un solo
activo por señal; el camino canónico del proyecto es
``inversion/trading/backtest.py`` (ver ``docs/ENTRYPOINTS.md``).

Modelo contable
---------------
- ``capital`` es el **cash**. ``equity`` = cash + Σ acciones × último precio
  conocido del activo (precio de ejecución en buy/sell, precio bruto en hold).
- ``weight`` (señal) es la fracción del equity —revalorizado al precio de
  ejecución de esta señal— a comprar o vender; se clampea a [0, 1] y la
  compra se capa al cash disponible (nunca deja el cash negativo).
- Ejecución: buy a ``price*(1+slippage)``, sell a ``price*(1-slippage)``;
  comisión = ``commission`` × nocional en cada operación.
- Compras del mismo activo se fusionan en una posición con ``entry_price``
  medio ponderado por acciones y la comisión de compra acumulada.
- Venta: cierra hasta ``weight`` del equity en acciones del activo (sin
  posición abierta es un no-op); el PnL de la venta es
  ``acciones*(exec-entry)`` menos la comisión de venta y la parte
  proporcional de la de compra. Los dicts de ``positions``/``trades`` ganan
  claves ``shares``/``pnl`` (``size`` sigue siendo el nocional en €).
- ``get_performance``: ``total_return`` sobre el equity marcado,
  ``sharpe_ratio`` por paso sobre la curva de equity (sin anualizar, como el
  original), ``max_drawdown`` de esa curva y ``final_capital`` = equity.
"""
from __future__ import annotations

from typing import Any

import numpy as np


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
        self.positions: list[dict[str, Any]] = []
        self.trades: list[dict[str, Any]] = []
        self.realized_pnl = 0.0
        self._marks: dict[str, float] = {}
        self._equity_history: list[float] = [initial_capital]

    @property
    def equity(self) -> float:
        """Cash + posiciones valoradas al último precio conocido."""
        total = self.capital
        for pos in self.positions:
            mark = self._marks.get(pos["asset"], pos["entry_price"])
            total += pos["shares"] * mark
        return total

    def _equity_at(self, asset: str, price: float) -> float:
        """Equity revalorizando `asset` al precio dado (resto, a su marca)."""
        total = self.capital
        for pos in self.positions:
            mark = price if pos["asset"] == asset else self._marks.get(pos["asset"], pos["entry_price"])
            total += pos["shares"] * mark
        return total

    def _find_position(self, asset: str) -> dict[str, Any] | None:
        for pos in self.positions:
            if pos["asset"] == asset:
                return pos
        return None

    def execute_signal(
        self,
        signal: dict[str, Any],
        price: float,
        date: str,
    ) -> dict[str, Any]:
        """
        Ejecuta una señal de trading.

        Args:
            signal: dict con 'action', 'weight', 'confidence' (y 'asset')
            price: Precio de ejecución
            date: Fecha de la operación

        Returns:
            dict con resultado de la operación ('size' y 'commission' como
            antes, más 'shares' y 'pnl')
        """
        action = signal.get("action", "hold")
        weight = min(1.0, max(0.0, float(signal.get("weight", 0.0))))
        confidence = signal.get("confidence", 0.5)
        asset = signal.get("asset", "unknown")

        if action == "buy":
            execution_price = price * (1 + self.slippage)
        elif action == "sell":
            execution_price = price * (1 - self.slippage)
        else:
            execution_price = price
        self._marks[asset] = execution_price

        shares = 0.0
        notional = 0.0
        commission_cost = 0.0
        pnl = 0.0

        if action == "buy" and execution_price > 0:
            desired = self._equity_at(asset, execution_price) * weight
            affordable = self.capital / (1 + self.commission) if self.commission > -1 else 0.0
            notional = max(0.0, min(desired, affordable))
            shares = notional / execution_price
            commission_cost = notional * self.commission
            self.capital -= notional + commission_cost
            pos = self._find_position(asset)
            if pos is None:
                self.positions.append({
                    "asset": asset,
                    "entry_price": execution_price,
                    "shares": shares,
                    "size": notional,
                    "buy_commission": commission_cost,
                    "date": date,
                    "confidence": confidence,
                })
            else:
                total_shares = pos["shares"] + shares
                if total_shares > 0:
                    pos["entry_price"] = (
                        pos["shares"] * pos["entry_price"] + shares * execution_price
                    ) / total_shares
                pos["shares"] = total_shares
                pos["size"] = total_shares * pos["entry_price"]
                pos["buy_commission"] += commission_cost
                pos["date"] = date
                pos["confidence"] = confidence
        elif action == "sell" and execution_price > 0:
            pos = self._find_position(asset)
            if pos is not None and pos["shares"] > 0:
                desired_shares = self._equity_at(asset, execution_price) * weight / execution_price
                shares = min(pos["shares"], max(0.0, desired_shares))
                notional = shares * execution_price
                commission_cost = notional * self.commission
                allocated_buy_commission = pos["buy_commission"] * (shares / pos["shares"])
                pnl = shares * (execution_price - pos["entry_price"]) - commission_cost - allocated_buy_commission
                self.capital += notional - commission_cost
                self.realized_pnl += pnl
                pos["shares"] -= shares
                pos["buy_commission"] -= allocated_buy_commission
                pos["size"] = pos["shares"] * pos["entry_price"]
                if pos["shares"] <= 1e-12:
                    self.positions.remove(pos)

        trade = {
            "date": date,
            "action": action,
            "price": execution_price if action in ("buy", "sell") else price,
            "size": notional,
            "shares": shares,
            "commission": commission_cost,
            "pnl": pnl,
            "confidence": confidence,
        }
        self.trades.append(trade)
        self._equity_history.append(self.equity)
        return trade

    def get_performance(self) -> dict[str, Any]:
        """
        Calcula métricas de rendimiento del backtest (sobre el equity).

        Returns:
            dict con métricas de rendimiento
        """
        final_equity = self.equity
        total_return = (
            (final_equity - self.initial_capital) / self.initial_capital
            if self.initial_capital
            else 0.0
        )

        history = np.asarray(self._equity_history, dtype=float)
        if len(history) > 1 and np.all(history[:-1] != 0):
            returns = history[1:] / history[:-1] - 1.0
            mean_return = float(np.mean(returns))
            std_return = float(np.std(returns))
            sharpe_ratio = mean_return / std_return if std_return > 0 else 0.0
            peaks = np.maximum.accumulate(history)
            max_drawdown = float(np.max((peaks - history) / peaks)) if len(history) else 0.0
        else:
            sharpe_ratio = 0.0
            max_drawdown = 0.0

        return {
            "n_trades": len(self.trades),
            "total_return": float(total_return),
            "sharpe_ratio": float(sharpe_ratio),
            "max_drawdown": max_drawdown,
            "final_capital": final_equity,
            "cash": self.capital,
            "realized_pnl": self.realized_pnl,
            "open_positions": len(self.positions),
        }

    def reset(self) -> None:
        """Reinicia el motor de backtesting."""
        self.capital = self.initial_capital
        self.positions = []
        self.trades = []
        self.realized_pnl = 0.0
        self._marks = {}
        self._equity_history = [self.initial_capital]
