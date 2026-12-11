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

