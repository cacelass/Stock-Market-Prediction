"""AI trading strategies benchmarking by market phase (paper 2208.07168).

Compara modelos (LSTM, RF, SVM, kNN, ...) en distintas fases de mercado
(alta/baja volatilidad) y frente a estrategias clásicas (cross-signal, ARMA).
Provee utilidades para etiquetar fases por volatilidad y calcular métricas por
fase, de modo que la robustez de cada modelo sea comparable.

Implementación pandas/numpy autocontenida.
"""

from __future__ import annotations

from typing import Dict, Iterable

import numpy as np
import pandas as pd


def volatility_phases(returns: pd.Series, window: int = 20, high_quantile: float = 0.7) -> pd.Series:
    """Etiqueta cada fecha como 'high' o 'low' vol según volatilidad rodante."""
    vol = returns.rolling(window, min_periods=5).std()
    thr = vol.quantile(high_quantile)
    phases = pd.Series(index=returns.index, dtype=object)
    phases[vol >= thr] = "high"
    phases[vol < thr] = "low"
    return phases


def phase_metrics(
    y_true: pd.Series,
    predictions: Dict[str, pd.Series],
    phases: pd.Series,
) -> pd.DataFrame:
    """Calcula accuracy por estrategia y fase.

    y_true: serie binaria (1 sube, 0 baja) alineada.
    predictions: dict nombre -> serie de probabilidades o señales.
    phases: serie 'high'/'low' alineada.
    """
    rows = []
    for name, pred in predictions.items():
        # convertir a señal binaria si es probabilidad
        signal = (pred >= 0.5).astype(int) if pred.dtype.kind == "f" else pred.astype(int)
        aligned = pd.concat([y_true, signal, phases], axis=1).dropna()
        aligned.columns = ["y", "sig", "phase"]
        for phase in ["high", "low"]:
            sub = aligned[aligned["phase"] == phase]
            if len(sub) == 0:
                acc = float("nan")
            else:
                acc = float((sub["sig"] == sub["y"]).mean())
            rows.append({"strategy": name, "phase": phase, "accuracy": acc, "n": len(sub)})
    # global
    for name, pred in predictions.items():
        signal = (pred >= 0.5).astype(int) if pred.dtype.kind == "f" else pred.astype(int)
        aligned = pd.concat([y_true, signal], axis=1).dropna()
        aligned.columns = ["y", "sig"]
        acc = float((aligned["sig"] == aligned["y"]).mean()) if len(aligned) else float("nan")
        rows.append({"strategy": name, "phase": "all", "accuracy": acc, "n": len(aligned)})
    return pd.DataFrame(rows)


def trading_returns(
    prices: pd.Series,
    signals: pd.Series,
) -> pd.Series:
    """Retorno de una estrategia long/flat a partir de señales (+1/-1/0)."""
    rets = prices.pct_change().fillna(0.0)
    # señal del día anterior para evitar look-ahead
    pos = signals.shift(1).fillna(0.0)
    return pos * rets


def summarize_by_phase(returns_by_strategy: Dict[str, pd.Series], phases: pd.Series) -> pd.DataFrame:
    rows = []
    for name, r in returns_by_strategy.items():
        aligned = pd.concat([r, phases], axis=1).dropna()
        aligned.columns = ["ret", "phase"]
        for phase in ["high", "low", "all"]:
            sub = aligned if phase == "all" else aligned[aligned["phase"] == phase]
            if len(sub) == 0:
                continue
            rows.append(
                {
                    "strategy": name,
                    "phase": phase,
                    "mean_return": float(sub["ret"].mean()),
                    "std_return": float(sub["ret"].std()),
                    "sharpe": float(sub["ret"].mean() / (sub["ret"].std() + 1e-9) * np.sqrt(252)),
                    "n": len(sub),
                }
            )
    return pd.DataFrame(rows)

def slice_metrics(
    y_true: pd.Series,
    predictions: Dict[str, pd.Series],
    slices: pd.Series,
    *,
    min_n: int = 1,
) -> pd.DataFrame:
    """Métricas por slice para detectar hidden stratification (p. ej. por ticker/régimen).

    Cada slice se evalúa por separado además del agregado ``all``. Esto evita que un
    modelo "bueno" en promedio oculte fallos clínicamente/operativamente relevantes en
    un subgrupo (idea adaptada de hidden-stratification audits).
    """
    rows = []
    for name, pred in predictions.items():
        signal = (pred >= 0.5).astype(int) if pred.dtype.kind == "f" else pred.astype(int)
        aligned = pd.concat([y_true, signal, slices], axis=1).dropna()
        aligned.columns = ["y", "sig", "slice"]
        for sl, sub in aligned.groupby("slice"):
            if len(sub) < min_n:
                continue
            tp = int(((sub["sig"] == 1) & (sub["y"] == 1)).sum())
            fp = int(((sub["sig"] == 1) & (sub["y"] == 0)).sum())
            fn = int(((sub["sig"] == 0) & (sub["y"] == 1)).sum())
            precision = tp / (tp + fp) if (tp + fp) else float("nan")
            recall = tp / (tp + fn) if (tp + fn) else float("nan")
            rows.append(
                {
                    "strategy": name,
                    "slice": str(sl),
                    "accuracy": float((sub["sig"] == sub["y"]).mean()),
                    "precision": float(precision),
                    "recall": float(recall),
                    "support_pos": int((sub["y"] == 1).sum()),
                    "n": int(len(sub)),
                }
            )
        if len(aligned) >= min_n:
            rows.append(
                {
                    "strategy": name,
                    "slice": "all",
                    "accuracy": float((aligned["sig"] == aligned["y"]).mean()),
                    "precision": float("nan"),
                    "recall": float("nan"),
                    "support_pos": int((aligned["y"] == 1).sum()),
                    "n": int(len(aligned)),
                }
            )
    return pd.DataFrame(rows)


def cost_adjusted_returns(
    prices: pd.Series,
    signals: pd.Series,
    *,
    cost_bps: float = 0.0,
) -> pd.Series:
    """Retorno long/flat neto de costes de transacción por cambio de posición.

    ``cost_bps`` se aplica sobre el turnover absoluto (|pos_t - pos_{t-1}|). Esto
    hace comparable el rendimiento bruto vs neto (idea de evaluación ajustada a costes).
    """
    gross = trading_returns(prices, signals)
    pos = signals.shift(1).fillna(0.0)
    turnover = pos.diff().abs().fillna(pos.abs())
    cost = turnover * (float(cost_bps) / 10000.0)
    return gross - cost


def break_even_hit_rate(
    avg_win: float,
    avg_loss: float,
    *,
    cost_per_trade: float = 0.0,
) -> float:
    """Hit rate mínimo para no perder en expectation (paper 1712.05031v1).

    Con payoff asimétrico, ``p* = (avg_loss + cost) / (avg_win + avg_loss)``.
    Útil para traducir el objetivo ">2% en 5 días" a una precisión mínima
    exigible dado el tamaño medio de ganancia/pérdida y costes.
    """
    if avg_win <= 0:
        raise ValueError("avg_win debe ser > 0")
    if avg_loss < 0:
        raise ValueError("avg_loss debe ser >= 0")
    denom = avg_win + avg_loss
    if denom <= 0:
        raise ValueError("avg_win + avg_loss debe ser > 0")
    p = (avg_loss + cost_per_trade) / denom
    return float(np.clip(p, 0.0, 1.0))


def timing_expected_value(
    hit_rate: float,
    avg_win: float,
    avg_loss: float,
    *,
    cost_per_trade: float = 0.0,
) -> float:
    """Valor esperado por operación de una señal de timing (paper 1712.05031v1).

    ``EV = p * avg_win - (1-p) * avg_loss - cost``. Positivo implica edge;
    combinado con ``break_even_hit_rate`` hace explícita la asimetría de payoff.
    """
    if not (0.0 <= hit_rate <= 1.0):
        raise ValueError("hit_rate debe estar en [0, 1]")
    if avg_win <= 0 or avg_loss < 0:
        raise ValueError("avg_win debe ser > 0 y avg_loss >= 0")
    return float(hit_rate * avg_win - (1.0 - hit_rate) * avg_loss - cost_per_trade)


def _validated_equity(equity: pd.Series) -> pd.Series:
    """Equity como float, sin NaN; exige valores estrictamente positivos."""
    s = pd.Series(equity, dtype=float).dropna()
    if (s <= 0).any():
        raise ValueError("la curva de equity debe ser estrictamente positiva")
    return s


def drawdown_series(equity: pd.Series) -> pd.Series:
    """Drawdown (<= 0) de una curva de equity frente a su máximo histórico.

    ``dd_t = equity_t / max_{s<=t}(equity_s) - 1``; vale 0 en cada máximo.
    Se descartan los NaN. Una entrada vacía devuelve una serie vacía.
    Lanza ``ValueError`` si algún valor de equity es <= 0.
    """
    s = _validated_equity(equity)
    if s.empty:
        return pd.Series(dtype=float, index=s.index)
    return s / s.cummax() - 1.0


def max_drawdown(equity: pd.Series) -> float:
    """Máximo drawdown como fracción positiva (0.20 equivale a un -20 %).

    Un solo punto devuelve 0.0 (aún no se ha observado caída). Lanza
    ``ValueError`` si la equity está vacía (tras descartar NaN) o tiene
    valores <= 0.
    """
    s = _validated_equity(equity)
    if s.empty:
        raise ValueError("equity vacío: no hay drawdown que calcular")
    return float(-drawdown_series(s).min())


def _annualized_return(s: pd.Series, periods_per_year: float) -> float:
    """CAGR de una equity ya validada con >= 2 puntos."""
    intervals = len(s) - 1
    return float((s.iloc[-1] / s.iloc[0]) ** (periods_per_year / intervals) - 1.0)


def calmar_ratio(equity: pd.Series, *, periods_per_year: float = 252) -> float:
    """Ratio de Calmar: retorno anualizado (CAGR) / máximo drawdown.

    Convenciones: el primer punto de ``equity`` es la base y hay
    ``len(equity) - 1`` intervalos, así que el retorno anualizado es
    ``(equity[-1] / equity[0]) ** (periods_per_year / (len(equity) - 1)) - 1``
    y el denominador es ``max_drawdown(equity)`` (fracción positiva).

    Guardia de drawdown cero: si el máximo drawdown es 0 (curva plana o
    monótona creciente) el ratio es indefinido y se devuelve ``nan``
    (nunca ``inf``), para que el valor no se propague como un número
    gigante en agregaciones posteriores.

    Lanza ``ValueError`` si quedan < 2 puntos tras descartar NaN, si hay
    valores <= 0 o si ``periods_per_year`` <= 0.
    """
    if periods_per_year <= 0:
        raise ValueError("periods_per_year debe ser > 0")
    s = _validated_equity(equity)
    if len(s) < 2:
        raise ValueError("se necesitan >= 2 puntos de equity para el ratio de Calmar")
    mdd = max_drawdown(s)
    if mdd == 0.0:
        return float("nan")
    return float(_annualized_return(s, periods_per_year) / mdd)


def calmar_ratio_from_returns(returns: pd.Series, *, periods_per_year: float = 252) -> float:
    """Ratio de Calmar a partir de retornos por periodo.

    La equity equivalente es ``(1 + returns).cumprod()`` con una base
    implícita de 1.0 antes del primer retorno, así que el número de
    intervalos anualizados es ``len(returns)``. Misma guardia de
    drawdown cero (``nan``) y mismos ``ValueError`` que
    :func:`calmar_ratio`; un retorno <= -1 deja la equity en <= 0 y
    también lanza ``ValueError``.
    """
    r = pd.Series(returns, dtype=float).dropna()
    equity_values = np.concatenate([[1.0], np.cumprod(1.0 + r.to_numpy(dtype=float))])
    return calmar_ratio(pd.Series(equity_values), periods_per_year=periods_per_year)


def drawdown_summary(equity: pd.Series, *, periods_per_year: float = 252) -> Dict[str, float]:
    """Resumen de drawdown y Calmar de una curva de equity.

    Devuelve ``max_drawdown`` (fracción positiva), ``current_drawdown``
    (último valor de :func:`drawdown_series`, <= 0), ``annualized_return``
    (CAGR según las convenciones de :func:`calmar_ratio`) y
    ``calmar_ratio`` (``nan`` si el drawdown máximo es 0). Lanza
    ``ValueError`` en las mismas condiciones que :func:`calmar_ratio`.
    """
    if periods_per_year <= 0:
        raise ValueError("periods_per_year debe ser > 0")
    s = _validated_equity(equity)
    if len(s) < 2:
        raise ValueError("se necesitan >= 2 puntos de equity para el resumen")
    dd = drawdown_series(s)
    mdd = float(-dd.min())
    calmar = float("nan") if mdd == 0.0 else float(_annualized_return(s, periods_per_year) / mdd)
    return {
        "max_drawdown": mdd,
        "current_drawdown": float(dd.iloc[-1]),
        "annualized_return": _annualized_return(s, periods_per_year),
        "calmar_ratio": calmar,
    }

