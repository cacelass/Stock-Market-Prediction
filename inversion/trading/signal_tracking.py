"""Seguimiento forward señal→resolución: el pipeline de evidencia de la puerta de promoción.

Convierte el ledger forward (:class:`~inversion.trading.signal_ledger.SignalLedger`)
en las métricas que el mandato del fondo (``docs/research/fund_mandate.md`` §4)
exige para promocionar. **Este módulo no promociona nada**: mide, y declara
criterio a criterio qué evidencia hay, cuál falta y cuál falla. La promoción la
declara el usuario tras revisión del reviewer.

Piezas
------
- :func:`resolve_pending`: resuelve las señales cuyo precio de entrada y de
  salida (a ``horizon`` días de trading) existen, contando días con el
  calendario NYSE (``inversion/utils/market_calendar.py``, solo lectura). Es
  idempotente y no reescribe el ledger: añade resoluciones enlazadas por hash.
- :func:`tracking_summary`: agrega por ticker y en pooled (fila ``ALL``) lo que
  el ledger puede sostener por sí mismo: hit rate neto, retornos netos,
  Brier, AUC, bins de calibración y exposición. Lo no resuelto se cuenta aparte.
- :func:`promotion_check`: evalúa el subconjunto del mandato §4 computable desde
  ese resumen y devuelve ``pass`` / ``fail`` / ``insufficient-data`` /
  ``not_evaluated`` por criterio.

Convenciones de medición (aproximaciones documentadas, no cifras de promoción)
-----------------------------------------------------------------------------
- Retorno neto por señal = ``realized_return_5d - 2 * cost_per_side`` (ida y
  vuelta). El ledger guarda el retorno BRUTO del precio; el coste se aplica al
  resumir, no al firmar la resolución.
- Hit = retorno neto > 0.
- Sharpe de estrategia (aproximación por señal): ``mean(net) / std(net) *
  sqrt(252 / 5)``. Trata cada señal como un periodo independiente de 5 días y
  no corrige solapes entre señales ni el calendario exacto: sirve para comparar
  contra un benchmark, no como Sharpe de cartera definitivo.
- Sharpe de benchmark: la serie externa se interpreta como retornos diarios y
  se anualiza ``mean / std * sqrt(252)``.
- El slope de calibración es una regresión (mínimos cuadrados ponderados por
  ``n`` del bin) de la hit rate realizada sobre la probabilidad media del bin.
  El intervalo de confianza del slope no se calcula aquí.
"""

from __future__ import annotations

import json
import math
import statistics
from collections.abc import Mapping, Sequence
from datetime import date, datetime, time, timezone
from typing import Any

import pandas as pd

from inversion.trading.signal_ledger import RESOLUTION, SIGNAL, SignalLedger, SignalRecord
from inversion.utils.market_calendar import next_trading_day

HORIZON_DAYS = 5
DEFAULT_COST_PER_SIDE = 0.0015
TRADING_DAYS_PER_YEAR = 252
SHARPE_MARGIN = 0.10
SHARPE_FLOOR = 0.80
AUC_TICKERS_REQUIRED = 4
AUC_TICKERS_MIN = 7
AUC_FLOOR = 0.55
CALIBRATION_BIN_EDGES = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
SUMMARY_TICKER_ALL = "ALL"
_RESOLUTION_UTC = time(22, 0)  # tras el cierre ET (20:00/21:00 UTC según DST)


# ── lectura del ledger ─────────────────────────────────────────────────
def _records(ledger: SignalLedger) -> list[SignalRecord]:
    """Todos los registros del ledger (señales y resoluciones), tolerante a líneas rotas."""
    if not ledger.path.exists():
        return []
    records: list[SignalRecord] = []
    for line in ledger.path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            try:
                records.append(SignalRecord.from_dict(entry))
            except (TypeError, ValueError):
                continue
    return records


def _resolutions_by_signal(records: list[SignalRecord]) -> dict[str, SignalRecord]:
    """Resolución vigente por hash de señal (si hubiera duplicados, gana la última)."""
    return {record.resolves: record for record in records if record.record_type == RESOLUTION and record.resolves}


# ── precios ────────────────────────────────────────────────────────────
def _price_series(prices: Mapping[str, pd.Series] | pd.DataFrame) -> dict[str, pd.Series]:
    """Normaliza el input de precios a ``{ticker: serie de cierres}``."""
    if isinstance(prices, pd.DataFrame):
        return {str(column): prices[column].dropna() for column in prices.columns}
    return {str(ticker): series.dropna() for ticker, series in prices.items()}


def _close_by_day(series: pd.Series) -> dict[date, float]:
    """``{fecha: cierre}`` desde una serie indexada por fecha (o timestamp)."""
    closes: dict[date, float] = {}
    for index, value in series.items():
        closes[pd.Timestamp(index).date()] = float(value)
    return closes


def _advance_trading_days(day: date, horizon: int) -> date:
    """``horizon`` días de trading NYSE después de ``day``."""
    if horizon < 1:
        raise ValueError(f"horizon debe ser >= 1, recibido {horizon}")
    current = day
    for _ in range(horizon):
        current = next_trading_day(current)
    return current


# ── resolución ────────────────────────────────────────────────────────
def resolve_pending(
    ledger: SignalLedger,
    prices: Mapping[str, pd.Series] | pd.DataFrame,
    horizon: int = HORIZON_DAYS,
    cost_per_side: float = DEFAULT_COST_PER_SIDE,
) -> list[str]:
    """Resuelve las señales pendientes cuyo precio a ``horizon`` días existe.

    ``prices`` es ``{ticker: serie de cierres}`` o un DataFrame ancho (índice de
    fechas, columnas por ticker). La fecha de salida se cuenta con el calendario
    NYSE desde ``trade_date``; si la fecha de entrada o la de salida no están en
    la serie de ese ticker (hueco de precios), la señal queda sin resolver.

    Devuelve los ``record_hash`` resueltos en orden. Es idempotente: las señales
    ya resueltas se saltan. ``resolved_at`` es determinista (22:00 UTC del día de
    salida) para que el resultado sea reproducible. ``cost_per_side`` se acepta
    por simetría con :func:`tracking_summary`; la resolución guarda el retorno
    bruto y el coste se descuenta al resumir.
    """
    records = _records(ledger)
    resolved = {record.resolves for record in records if record.record_type == RESOLUTION and record.resolves}
    closes = {ticker: _close_by_day(series) for ticker, series in _price_series(prices).items()}

    last = records[-1] if records else None
    last_key: tuple[str, str] | None = (last.trade_date, last.timestamp_utc) if last is not None else None

    pending = sorted(
        (record for record in records if record.record_type == SIGNAL and record.record_hash not in resolved),
        key=lambda record: (record.trade_date, record.timestamp_utc, record.record_hash),
    )

    resolved_keys: list[str] = []
    for signal in pending:
        trade_day = date.fromisoformat(signal.trade_date)
        target_day = _advance_trading_days(trade_day, horizon)
        series = closes.get(signal.ticker)
        if series is None or trade_day not in series or target_day not in series:
            continue
        entry_price = series[trade_day]
        if entry_price == 0:
            continue
        resolved_at = datetime.combine(target_day, _RESOLUTION_UTC, tzinfo=timezone.utc).isoformat(timespec="microseconds")
        key = (target_day.isoformat(), resolved_at)
        if last_key is not None and key < last_key:
            # append-only: una resolución anterior al último registro rompería la cadena
            continue
        realized = series[target_day] / entry_price - 1.0
        ledger.resolve(signal.record_hash, realized, resolved_at)
        resolved_keys.append(signal.record_hash)
        last_key = key
    return resolved_keys


# ── métricas ─────────────────────────────────────────────────────────
def _finite(value: Any) -> float | None:
    """float(value) si es un número finito; None si no se puede convertir o es NaN/inf."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _number(value: Any) -> float:
    number = _finite(value)
    return float("nan") if number is None else number


def _mean(values: list[float] | list[int]) -> float:
    return sum(values) / len(values) if values else float("nan")


def _std(values: list[float]) -> float:
    """Desviación típica muestral (ddof=1); NaN con menos de 2 valores."""
    if len(values) < 2:
        return float("nan")
    average = sum(values) / len(values)
    variance = sum((value - average) ** 2 for value in values) / (len(values) - 1)
    return math.sqrt(variance)


def _auc(scores: list[float], labels: list[int]) -> float:
    """AUC por rangos con empates promediados; NaN si solo hay una clase."""
    positives = sum(labels)
    negatives = len(labels) - positives
    if positives == 0 or negatives == 0:
        return float("nan")
    order = sorted(range(len(scores)), key=lambda position: scores[position])
    ranks = [0.0] * len(scores)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and scores[order[end + 1]] == scores[order[start]]:
            end += 1
        average_rank = (start + end) / 2 + 1
        for position in range(start, end + 1):
            ranks[order[position]] = average_rank
        start = end + 1
    rank_sum = sum(rank for rank, label in zip(ranks, labels) if label == 1)
    return (rank_sum - positives * (positives + 1) / 2) / (positives * negatives)


def _calibration_bins(probabilities: list[float], hits: list[int]) -> list[dict[str, float | int]]:
    """Bins fijos de probabilidad con n, probabilidad media y hit rate realizada."""
    edges = CALIBRATION_BIN_EDGES
    bins: list[dict[str, float | int]] = []
    for low, high in zip(edges[:-1], edges[1:]):
        members = [
            (probability, hit)
            for probability, hit in zip(probabilities, hits)
            if low <= probability < high or (probability == 1.0 and high == edges[-1])
        ]
        count = len(members)
        bins.append(
            {
                "bin_low": low,
                "bin_high": high,
                "n": count,
                "mean_probability": sum(probability for probability, _ in members) / count if count else float("nan"),
                "hit_rate": sum(hit for _, hit in members) / count if count else float("nan"),
            }
        )
    return bins


def _summary_row(signals: list[SignalRecord], resolutions: dict[str, SignalRecord], cost_per_side: float) -> dict[str, Any]:
    outcomes: list[tuple[float, float]] = []  # (probabilidad, retorno neto)
    resolved_dates: list[pd.Timestamp] = []
    for signal in signals:
        resolution = resolutions.get(signal.record_hash)
        if resolution is None or resolution.realized_return_5d is None:
            continue
        outcomes.append((float(signal.probability), float(resolution.realized_return_5d) - 2.0 * cost_per_side))
        if resolution.resolved_at:
            resolved_dates.append(pd.Timestamp(resolution.resolved_at))

    probabilities = [probability for probability, _ in outcomes]
    net_returns = [net for _, net in outcomes]
    hits = [1 if net > 0 else 0 for net in net_returns]
    span_weeks = (max(resolved_dates) - min(resolved_dates)).days / 7.0 if resolved_dates else float("nan")

    return {
        "n_signals": len(signals),
        "n_resolved": len(outcomes),
        "n_unresolved": len(signals) - len(outcomes),
        "hit_rate": _mean(hits),
        "mean_net_return": _mean(net_returns),
        "median_net_return": statistics.median(net_returns) if net_returns else float("nan"),
        "std_net_return": _std(net_returns),
        "brier_score": _mean([(probability - hit) ** 2 for probability, hit in zip(probabilities, hits)]),
        "auc": _auc(probabilities, hits),
        "mean_position_target": _mean([float(signal.position_target) for signal in signals]),
        "first_resolved": min(resolved_dates) if resolved_dates else pd.NaT,
        "last_resolved": max(resolved_dates) if resolved_dates else pd.NaT,
        "span_weeks": span_weeks,
        "calibration_bins": _calibration_bins(probabilities, hits),
    }


def tracking_summary(ledger: SignalLedger, *, cost_per_side: float = DEFAULT_COST_PER_SIDE) -> pd.DataFrame:
    """Resumen por ticker y pooled (fila ``ALL``) de las señales resueltas.

    Solo usa números ligados a resoluciones: una señal sin resolución no aporta
    a hit rate, retornos, Brier, AUC ni bins; se cuenta en ``n_unresolved``.
    ``mean_position_target`` es la exposición media de TODAS las señales
    (resueltas o no), porque es un dato de sizing, no de desenlace.

    Columnas: ``n_signals``, ``n_resolved``, ``n_unresolved``, ``hit_rate``,
    ``mean_net_return``, ``median_net_return``, ``std_net_return``,
    ``brier_score``, ``auc``, ``mean_position_target``, ``first_resolved``,
    ``last_resolved``, ``span_weeks`` y ``calibration_bins`` (lista de dicts por
    bin: ``bin_low``, ``bin_high``, ``n``, ``mean_probability``, ``hit_rate``).
    """
    records = _records(ledger)
    resolutions = _resolutions_by_signal(records)
    signals = [record for record in records if record.record_type == SIGNAL]
    tickers = sorted({record.ticker for record in signals})

    rows: dict[str, dict[str, Any]] = {}
    for ticker in [*tickers, SUMMARY_TICKER_ALL]:
        selected = signals if ticker == SUMMARY_TICKER_ALL else [record for record in signals if record.ticker == ticker]
        rows[ticker] = _summary_row(selected, resolutions, cost_per_side)

    frame = pd.DataFrame.from_dict(rows, orient="index")
    frame.index.name = "ticker"
    return frame


# ── puerta de promoción ─────────────────────────────────────────────
def _criterion(status: str, value: Any, threshold: Any, detail: str) -> dict[str, Any]:
    return {"status": status, "value": value, "threshold": threshold, "detail": detail}


def _count_criterion(value: float, minimum: float, label: str) -> dict[str, Any]:
    if math.isnan(value):
        return _criterion("insufficient-data", None, minimum, f"sin dato de {label}")
    if value >= minimum:
        return _criterion("pass", value, minimum, f"{label}: {value:g} >= {minimum:g}")
    return _criterion("insufficient-data", value, minimum, f"{label}: {value:g} < {minimum:g}; aún no hay evidencia suficiente")


def _calibration_slope(bins: Any) -> float | None:
    """Slope de la regresión de hit rate sobre probabilidad media, ponderada por n."""
    if not isinstance(bins, (list, tuple)):
        return None
    points: list[tuple[float, float, float]] = []
    for entry in bins:
        if not isinstance(entry, dict):
            continue
        count = _finite(entry.get("n"))
        probability = _finite(entry.get("mean_probability"))
        hit_rate = _finite(entry.get("hit_rate"))
        if count is None or count <= 0 or probability is None or hit_rate is None:
            continue
        points.append((count, probability, hit_rate))
    if len(points) < 2:
        return None
    total = sum(count for count, _, _ in points)
    if total <= 0:
        return None
    mean_x = sum(count * probability for count, probability, _ in points) / total
    mean_y = sum(count * hit_rate for count, _, hit_rate in points) / total
    denominator = sum(count * (probability - mean_x) ** 2 for count, probability, _ in points)
    if denominator <= 0:
        return None
    numerator = sum(count * (probability - mean_x) * (hit_rate - mean_y) for count, probability, hit_rate in points)
    return numerator / denominator


def promotion_check(
    summary: pd.DataFrame,
    *,
    min_resolved: int = 500,
    auc_min: float = 0.60,
    slope_range: tuple[float, float] = (0.7, 1.3),
    min_weeks: int = 12,
    min_signals: int = 100,
    benchmark: pd.Series | Sequence[float] | None = None,
) -> dict[str, Any]:
    """Evalúa el subconjunto del mandato §4 computable desde :func:`tracking_summary`.

    Criterios y estados:

    - ``resolved``: ``n_resolved >= min_resolved`` (el mandato pide ≥ 500 para
      el slope). Si no llega: ``insufficient-data``.
    - ``signals``: ``n_signals >= min_signals``.
    - ``weeks``: ``span_weeks >= min_weeks`` (12 semanas consecutivas).
    - ``calibration_slope``: regresión de fiabilidad; ``fail`` si hay ≥
      ``min_resolved`` resueltas y el slope cae fuera de ``slope_range``.
    - ``auc_4_of_7``: ≥ 4 de 7 tickers con AUC ≥ ``auc_min`` y ninguno < 0,55;
      con menos de 7 tickers con AUC no hay base para el 4/7 →
      ``insufficient-data``.
    - ``sharpe``: solo con ``benchmark`` (retornos diarios). Exige Sharpe
      estrategia ≥ Sharpe benchmark + 0,10 y ≥ 0,80. Sin benchmark:
      ``not_evaluated``.

    Devuelve ``{promotable, criteria, evidence}``; ``promotable`` es True solo
    si TODOS los criterios están en ``pass``. Este dict es evidencia para la
    puerta: no promociona nada por sí mismo.
    """
    if SUMMARY_TICKER_ALL not in summary.index:
        raise ValueError(f"el resumen debe incluir la fila pooled {SUMMARY_TICKER_ALL!r}")
    pooled = summary.loc[SUMMARY_TICKER_ALL]
    if isinstance(pooled, pd.DataFrame):  # índice duplicado: no hay una única fila pooled
        raise ValueError(f"la fila pooled {SUMMARY_TICKER_ALL!r} está duplicada en el resumen")
    n_resolved = _number(pooled.get("n_resolved"))
    n_signals = _number(pooled.get("n_signals"))
    span_weeks = _number(pooled.get("span_weeks"))

    resolved_criterion = _count_criterion(n_resolved, min_resolved, "resoluciones")
    signals_criterion = _count_criterion(n_signals, min_signals, "señales")
    weeks_criterion = _count_criterion(span_weeks, min_weeks, "semanas")

    slope = _calibration_slope(pooled.get("calibration_bins"))
    slope_threshold = [slope_range[0], slope_range[1]]
    if slope is None:
        slope_criterion = _criterion("insufficient-data", None, slope_threshold, "no hay bins suficientes para estimar el slope")
    elif not n_resolved >= min_resolved:
        slope_criterion = _criterion(
            "insufficient-data", slope, slope_threshold, f"slope {slope:.3f} con {n_resolved:g} resueltas < {min_resolved}"
        )
    elif slope_range[0] <= slope <= slope_range[1]:
        slope_criterion = _criterion("pass", slope, slope_threshold, f"slope {slope:.3f} dentro de [{slope_range[0]}, {slope_range[1]}]")
    else:
        slope_criterion = _criterion("fail", slope, slope_threshold, f"slope {slope:.3f} fuera de [{slope_range[0]}, {slope_range[1]}]")

    ticker_aucs: dict[str, float] = {}
    for ticker in summary.index:
        if ticker == SUMMARY_TICKER_ALL:
            continue
        row = summary.loc[ticker]
        if isinstance(row, pd.DataFrame):
            continue
        ticker_aucs[str(ticker)] = _number(row.get("auc"))
    usable_aucs = {ticker: value for ticker, value in ticker_aucs.items() if not math.isnan(value)}
    auc_threshold = {"auc_min": auc_min, "min_tickers": AUC_TICKERS_REQUIRED, "floor": AUC_FLOOR}
    if len(usable_aucs) < AUC_TICKERS_MIN:
        auc_criterion = _criterion(
            "insufficient-data", ticker_aucs, auc_threshold, f"AUC por ticker incompleto: {len(usable_aucs)}/{AUC_TICKERS_MIN}"
        )
    else:
        promotable_tickers = sum(1 for value in usable_aucs.values() if value >= auc_min)
        worst = min(usable_aucs.values())
        if promotable_tickers >= AUC_TICKERS_REQUIRED and worst >= AUC_FLOOR:
            auc_criterion = _criterion(
                "pass", ticker_aucs, auc_threshold, f"{promotable_tickers} tickers >= {auc_min}; peor AUC {worst:.3f} >= {AUC_FLOOR}"
            )
        else:
            auc_criterion = _criterion(
                "fail",
                ticker_aucs,
                auc_threshold,
                f"{promotable_tickers} tickers >= {auc_min} (mínimo {AUC_TICKERS_REQUIRED}); peor AUC {worst:.3f} (suelo {AUC_FLOOR})",
            )

    strategy_sharpe: float | None = None
    benchmark_sharpe: float | None = None
    sharpe_threshold = {"margin": SHARPE_MARGIN, "floor": SHARPE_FLOOR}
    if benchmark is None:
        sharpe_criterion = _criterion("not_evaluated", None, sharpe_threshold, "sin serie de benchmark externa")
    else:
        mean_net = _number(pooled.get("mean_net_return"))
        std_net = _number(pooled.get("std_net_return"))
        benchmark_values = pd.Series(benchmark, dtype="float64").dropna()
        if not n_resolved >= 2 or math.isnan(mean_net) or math.isnan(std_net) or std_net <= 0:
            sharpe_criterion = _criterion("insufficient-data", None, sharpe_threshold, "hacen falta ≥ 2 resoluciones con dispersión")
        elif len(benchmark_values) < 2 or float(benchmark_values.std()) <= 0:
            sharpe_criterion = _criterion("insufficient-data", None, sharpe_threshold, "la serie de benchmark no tiene dispersión")
        else:
            strategy_sharpe = mean_net / std_net * math.sqrt(TRADING_DAYS_PER_YEAR / HORIZON_DAYS)
            benchmark_sharpe = float(benchmark_values.mean()) / float(benchmark_values.std()) * math.sqrt(TRADING_DAYS_PER_YEAR)
            threshold = {"benchmark_sharpe": benchmark_sharpe, "margin": SHARPE_MARGIN, "floor": SHARPE_FLOOR}
            if strategy_sharpe >= benchmark_sharpe + SHARPE_MARGIN and strategy_sharpe >= SHARPE_FLOOR:
                sharpe_criterion = _criterion("pass", strategy_sharpe, threshold, f"Sharpe {strategy_sharpe:.3f} vs benchmark {benchmark_sharpe:.3f}")
            else:
                sharpe_criterion = _criterion(
                    "fail",
                    strategy_sharpe,
                    threshold,
                    f"Sharpe {strategy_sharpe:.3f} no supera benchmark {benchmark_sharpe:.3f} + {SHARPE_MARGIN} o el suelo {SHARPE_FLOOR}",
                )

    criteria = {
        "resolved": resolved_criterion,
        "signals": signals_criterion,
        "weeks": weeks_criterion,
        "calibration_slope": slope_criterion,
        "auc_4_of_7": auc_criterion,
        "sharpe": sharpe_criterion,
    }
    return {
        "promotable": all(criterion["status"] == "pass" for criterion in criteria.values()),
        "criteria": criteria,
        "evidence": {
            "n_signals": n_signals,
            "n_resolved": n_resolved,
            "span_weeks": span_weeks,
            "calibration_slope": slope,
            "strategy_sharpe": strategy_sharpe,
            "benchmark_sharpe": benchmark_sharpe,
            "ticker_auc": ticker_aucs,
        },
    }


__all__ = [
    "CALIBRATION_BIN_EDGES",
    "DEFAULT_COST_PER_SIDE",
    "HORIZON_DAYS",
    "SUMMARY_TICKER_ALL",
    "promotion_check",
    "resolve_pending",
    "tracking_summary",
]
