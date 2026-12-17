"""Paper trading: cartera en papel que aplica las señales diarias (TRADE-002).

Reutiliza signals.signal_from_probability para convertir probabilidades en
señales y portfolio.allocate_capital para repartir el capital inicial entre
los tickers (long/out independiente por ticker con su presupuesto):

- BUY  → comprar con todo el presupuesto del ticker si no hay posición.
- SELL → vender toda la posición.
- HOLD → mantener (posición o cash).

Ejecución T+1 (mismo criterio que backtest.py): la señal se decide con el
cierre t y se ejecuta en la sesión t+1 (apertura si se pasa `opens`, si no el
cierre siguiente). `execution="same_close"` reproduce el comportamiento
antiguo, que es lookahead y solo se conserva para reproducir resultados
previos.

Cada operación se registra con fecha, ticker, señal, precio, cantidad y
capital implicado. El estado final (cash + tenencias valoradas al último
cierre) devuelve la valoración de la cartera.

CLI: .venv/bin/python inversion/trading/paper.py [--ticker T [T ...]]
"""

import argparse
import sys
from dataclasses import dataclass, field

import pandas as pd

from inversion.models.predict_model import _load_ticker_data, predict_future
from inversion.trading.portfolio import allocate_capital, load_catalog
from inversion.trading.signals import DEFAULT_THRESHOLD, Signal, signal_from_probability


@dataclass
class Trade:
    """Operación registrada por la cartera en papel."""

    date: pd.Timestamp
    ticker: str
    signal: Signal
    price: float
    shares: float
    capital: float


@dataclass
class PaperState:
    """Estado final de la cartera tras la simulación."""

    cash: float
    holdings: dict[str, float]
    equity: float
    trades: list[Trade] = field(default_factory=list)


class PaperPortfolio:
    """Cartera en papel multi-ticker con presupuesto por ticker.

    `probas` (fechas x tickers, P(subida)) activa el reparto top-k promovido
    al asignar el capital inicial; sin él (None) el reparto es a pesos
    iguales, como siempre.
    """

    def __init__(
        self,
        initial_capital: float = 100_000.0,
        weights: dict[str, float] | None = None,
        threshold: float = DEFAULT_THRESHOLD,
        probas: pd.DataFrame | None = None,
    ) -> None:
        self.initial_capital = float(initial_capital)
        self.weights = weights
        self.threshold = threshold
        self.probas = probas
        self.cash = self.initial_capital
        self.holdings: dict[str, float] = {}
        self.trades: list[Trade] = []

    def run(
        self,
        data: dict[str, tuple[pd.Series, pd.Series]],
        n_days: int | None = None,
        opens: dict[str, pd.Series] | None = None,
        execution: str = "next_open",
    ) -> PaperState:
        """Aplica las señales diarias sobre el histórico de cada ticker.

        Args:
            data : {ticker: (prices, probs)} alineados por índice.
            n_days : si se indica, solo se usan los últimos n_days días.
            opens : {ticker: serie de aperturas} opcional, alineada con prices.
                En "next_open", si falta (o hay NaN en un día), se usa el
                cierre de esa sesión.
            execution : "next_open" (por defecto, sin lookahead) ejecuta la
                señal del cierre t en la sesión t+1; "same_close" (legacy)
                opera al mismo cierre que produjo la señal.

        Returns:
            PaperState con cash, tenencias, valoración y el registro de
            operaciones (también accesible en self.trades).
        """
        if execution not in ("next_open", "same_close"):
            raise ValueError(f"execution debe ser 'next_open' o 'same_close', no {execution!r}")
        tickers = list(data)
        budgets = allocate_capital(self.initial_capital, tickers=tickers, weights=self.weights, probas=self.probas)
        self.cash = self.initial_capital
        self.holdings = {}
        self.trades = []
        last_prices: dict[str, float] = {}

        for ticker in tickers:
            budget = budgets.get(ticker, 0.0)
            if budget <= 0.0:
                continue  # no seleccionado por el top-k: sin presupuesto
            prices, probs = data[ticker]
            common = prices.index.intersection(probs.index)
            prices = prices.reindex(common)
            probs = probs.reindex(common)
            if n_days is not None:
                prices = prices.iloc[-n_days:]
                probs = probs.iloc[-n_days:]
            if len(prices) == 0:
                continue
            ticker_opens = opens.get(ticker) if opens is not None else None
            self._run_ticker(ticker, prices, probs, budget, opens=ticker_opens, execution=execution)
            last_prices[ticker] = float(prices.iloc[-1])

        equity = self.cash + sum(sh * last_prices[t] for t, sh in self.holdings.items())
        return PaperState(
            cash=self.cash,
            holdings=dict(self.holdings),
            equity=equity,
            trades=list(self.trades),
        )

    def _run_ticker(
        self,
        ticker: str,
        prices: pd.Series,
        probs: pd.Series,
        budget: float,
        opens: pd.Series | None = None,
        execution: str = "next_open",
    ) -> None:
        """Long/out sobre un ticker con su presupuesto, registrando operaciones.

        En "next_open" (por defecto) la señal del cierre t se ejecuta en t+1:
        a la apertura de `opens` si la hay, si no al cierre siguiente. Una
        señal en la última sesión no se ejecuta.
        """
        exec_prices = prices if opens is None else opens.reindex(prices.index).fillna(prices)
        ticker_cash = budget
        shares = 0.0
        pending: Signal | None = None  # orden decidida al cierre t-1, ejecutada en t
        for date, price, prob, exec_price in zip(prices.index, prices.values, probs.values, exec_prices.values):
            sig = signal_from_probability(float(prob), self.threshold)
            if execution == "same_close":
                # Legacy (lookahead): se opera al cierre que produjo la señal.
                if sig is Signal.BUY and shares == 0.0:
                    shares = ticker_cash / float(price)
                    self.trades.append(Trade(date, ticker, sig, float(price), shares, ticker_cash))
                    self.cash -= ticker_cash
                    ticker_cash = 0.0
                elif sig is Signal.SELL and shares > 0.0:
                    proceeds = shares * float(price)
                    self.trades.append(Trade(date, ticker, sig, float(price), shares, proceeds))
                    self.cash += proceeds
                    ticker_cash = proceeds
                    shares = 0.0
                continue

            # T+1: ejecuta a precio de hoy la orden decidida al cierre de ayer.
            if pending is Signal.BUY and shares == 0.0:
                shares = ticker_cash / float(exec_price)
                self.trades.append(Trade(date, ticker, pending, float(exec_price), shares, ticker_cash))
                self.cash -= ticker_cash
                ticker_cash = 0.0
            elif pending is Signal.SELL and shares > 0.0:
                proceeds = shares * float(exec_price)
                self.trades.append(Trade(date, ticker, pending, float(exec_price), shares, proceeds))
                self.cash += proceeds
                ticker_cash = proceeds
                shares = 0.0
            pending = None

            # Decisión con la información del cierre t, para la sesión t+1.
            if sig is Signal.BUY and shares == 0.0:
                pending = Signal.BUY
            elif sig is Signal.SELL and shares > 0.0:
                pending = Signal.SELL
        if shares > 0.0:
            self.holdings[ticker] = shares


def today_signal(
    ticker: str,
    threshold: float = DEFAULT_THRESHOLD,
) -> tuple[Signal | None, float | None, float | None]:
    """Señal de hoy para un ticker: (señal, prob_subida, último cierre).

    Devuelve (None, None, None) si el ticker no tiene modelo entrenado.
    """
    df = _load_ticker_data(ticker)
    _, _, prob_sube, close = predict_future(df, ticker=ticker)
    if prob_sube is None or close is None:
        return None, None, None
    return signal_from_probability(prob_sube, threshold), float(prob_sube), float(close)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Paper trading: señales de hoy.")
    parser.add_argument("--ticker", nargs="*", default=None, help="Ticker(s); por defecto todo el catálogo")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD, help="Umbral de señal")
    args = parser.parse_args(argv)

    tickers = [t.upper() for t in args.ticker] if args.ticker else load_catalog()
    print("▶ Señales de hoy (paper trading)")
    for ticker in tickers:
        try:
            sig, prob, close = today_signal(ticker, args.threshold)
        except FileNotFoundError as exc:
            print(f"   ✘ {ticker}: {exc}")
            continue
        if sig is None:
            print(f"   ✘ {ticker}: sin modelo entrenado — ejecuta make train")
            continue
        print(f"   {ticker:<6} {sig.value:<5} (p_subida={prob:.2%}, cierre={close:.4f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
