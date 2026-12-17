"""Backtesting de sistemas de trading sobre velas (OHLC).

Implementa la metodología del paper "Backtest of Trading Systems on Candle
Charts" (Maier-Paape & Platen, 1412.5558): cómo simular operaciones cuando
solo se dispone de datos de vela (open/high/low/close) y no del tick a tick,
incluyendo los casos que no son (o no son unívocamente) decidibles — una vela
cuyo rango toca tanto el stop-loss como el take-profit, o un gap que salta
ambos niveles en la apertura.

Convención de signos:
    side = +1 (largo):  SL < entrada < TP.
    side = -1 (corto):  TP < entrada < SL.

Políticas de resolución de ambigüedad (intra-vela):
    - "conservative": asume que el nivel adverso (SL) se toca primero.
    - "optimistic":   asume que el nivel favorable (TP) se toca primero.
    - "midpoint":     sale al punto medio entre SL y TP.
    - "close":        usa el cierre de la vela (no decide, difiere).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal, Any
import pandas as pd


class AmbiguityPolicy(str, Enum):
    conservative = "conservative"
    optimistic = "optimistic"
    midpoint = "midpoint"
    close = "close"


Side = Literal[1, -1]


@dataclass(frozen=True)
class Candle:
    open: float
    high: float
    low: float
    close: float

    @classmethod
    def from_row(cls, row: pd.Series | dict[str, Any]) -> "Candle":
        return cls(
            open=float(row["open"]),
            high=float(row["high"]),
            low=float(row["low"]),
            close=float(row["close"]),
        )


def _sl_hit(c: Candle, side: int, sl: float) -> bool:
    if side > 0:  # largo: SL por debajo
        return c.low <= sl
    return c.high >= sl  # corto: SL por encima


def _tp_hit(c: Candle, side: int, tp: float) -> bool:
    if side > 0:
        return c.high >= tp
    return c.low <= tp


def candle_ambiguous(c: Candle, side: int, sl: float, tp: float) -> bool:
    """True si la vela toca tanto SL como TP (caso no decidible)."""
    return _sl_hit(c, side, sl) and _tp_hit(c, side, tp)


def gap_exit(c: Candle, side: int, sl: float, tp: float) -> float | None:
    """Si la apertura ya está más allá de SL o TP, devuelve el precio de salida
    por gap (la apertura). None si no hay gap."""
    if side > 0:
        if c.open <= sl:
            return float(c.open)
        if c.open >= tp:
            return float(c.open)
    else:
        if c.open >= sl:
            return float(c.open)
        if c.open <= tp:
            return float(c.open)
    return None


def resolve_exit(
    candle: Candle | dict[str, Any],
    side: int,
    sl: float,
    tp: float,
    policy: AmbiguityPolicy | str = AmbiguityPolicy.conservative,
) -> float | None:
    """Resuelve el precio de salida de una posición en una vela.

    Devuelve None si ningún nivel se toca (la posición sigue abierta).
    """
    c = candle if isinstance(candle, Candle) else Candle(**{k: float(v) for k, v in candle.items()})
    policy = AmbiguityPolicy(policy)

    # Gap en la apertura tiene prioridad: ya se salió antes de que la vela se forme.
    g = gap_exit(c, side, sl, tp)
    if g is not None:
        return g

    sl_h = _sl_hit(c, side, sl)
    tp_h = _tp_hit(c, side, tp)

    if not sl_h and not tp_h:
        return None
    if sl_h and not tp_h:
        return float(sl)
    if tp_h and not sl_h:
        return float(tp)
    # ambiguo: ambos
    if policy == AmbiguityPolicy.conservative:
        return float(sl)
    if policy == AmbiguityPolicy.optimistic:
        return float(tp)
    if policy == AmbiguityPolicy.midpoint:
        return float((sl + tp) / 2.0)
    # close: difiere la decisión al cierre
    return float(c.close)


def simulate_trades(
    candles: pd.DataFrame,
    entries: list[tuple[int, int, float, float]],
    policy: AmbiguityPolicy | str = AmbiguityPolicy.conservative,
) -> list[dict[str, Any]]:
    """Simula una lista de operaciones sobre un DataFrame OHLC.

    Args:
        candles: DataFrame con columnas open/high/low/close (index = fechas).
        entries: lista de (idx_entrada, side, sl, tp). idx_entrada es la
            posición (iloc) de la vela de entrada; el SL/TP se evalúan a partir
            de la vela SIGUIENTE (no se puede salir en la misma vela de entrada
            salvo gap, que aquí se ignora por simplicidad).
        policy: política de ambigüedad.

    Devuelve una lista de dicts con keys: entry_idx, exit_idx, side, sl, tp,
    exit_price, pnl_sign (None si no cerró).
    """
    results: list[dict[str, Any]] = []
    n = len(candles)
    for entry_idx, side, sl, tp in entries:
        exit_idx = None
        exit_price = None
        for j in range(entry_idx + 1, n):
            row = candles.iloc[j]
            c = Candle.from_row(row)
            price = resolve_exit(c, side, sl, tp, policy)
            if price is not None:
                exit_idx = j
                exit_price = price
                break
        entry_price = float(candles.iloc[entry_idx]["close"]) if entry_idx < n else None
        if entry_price is not None and exit_price is not None:
            if side > 0:
                pnl = exit_price / entry_price - 1.0
            else:
                pnl = entry_price / exit_price - 1.0
        else:
            pnl = None
        results.append(
            {
                "entry_idx": entry_idx,
                "exit_idx": exit_idx,
                "side": side,
                "sl": sl,
                "tp": tp,
                "entry_price": entry_price,
                "exit_price": exit_price,
                "pnl": pnl,
            }
        )
    return results
