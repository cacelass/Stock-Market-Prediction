"""Observabilidad operativa y dashboards de Quant Engine (AUDIT-011).

Define límites entre logs estructurados, metrics y traces,
correlacionados con correlation_id. Incluye definiciones de dashboards.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

OBSERVABILITY_SCHEMA_VERSION = 1


class SignalType(StrEnum):
    LOG = "log"
    METRIC = "metric"
    TRACE = "trace"


@dataclass
class StructuredLog:
    """Log estructurado con correlation_id."""

    log_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="microseconds"))
    level: str = "info"
    message: str = ""
    correlation_id: str = ""
    component: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Metric:
    """Métrica con nombre, valor y etiquetas."""

    name: str = ""
    value: float = 0.0
    labels: dict[str, str] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="microseconds"))
    correlation_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Trace:
    """Trace con spans correlacionados."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    span_id: str = field(default_factory=lambda: str(uuid4()))
    parent_span_id: str = ""
    operation: str = ""
    start_time: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="microseconds"))
    end_time: str = ""
    duration_ms: float = 0.0
    correlation_id: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ObservabilityHub:
    """Hub central de observabilidad."""

    def __init__(self) -> None:
        self._logs: list[StructuredLog] = []
        self._metrics: list[Metric] = []
        self._traces: list[Trace] = []

    def log(self, message: str, level: str = "info", correlation_id: str = "", component: str = "", **metadata: Any) -> StructuredLog:
        entry = StructuredLog(
            level=level,
            message=message,
            correlation_id=correlation_id,
            component=component,
            metadata=metadata,
        )
        self._logs.append(entry)
        return entry

    def metric(self, name: str, value: float, labels: dict[str, Any] | None = None, correlation_id: str = "") -> Metric:
        m = Metric(name=name, value=value, labels=labels or {}, correlation_id=correlation_id)
        self._metrics.append(m)
        return m

    def trace(self, operation: str, correlation_id: str = "", parent_span_id: str = "", **metadata: Any) -> Trace:
        t = Trace(operation=operation, correlation_id=correlation_id, parent_span_id=parent_span_id, metadata=metadata)
        self._traces.append(t)
        return t

    def get_logs(self, correlation_id: str | None = None) -> list[StructuredLog]:
        if correlation_id:
            return [entry for entry in self._logs if entry.correlation_id == correlation_id]
        return list(self._logs)

    def get_metrics(self, name: str | None = None) -> list[Metric]:
        if name:
            return [m for m in self._metrics if m.name == name]
        return list(self._metrics)

    def get_traces(self, correlation_id: str | None = None) -> list[Trace]:
        if correlation_id:
            return [t for t in self._traces if t.correlation_id == correlation_id]
        return list(self._traces)


# Dashboard definitions
DASHBOARDS = {
    "system_health": {
        "name": "System Health",
        "panels": ["services", "latency", "errors", "cpu_ram", "queues", "ingestion", "connections"],
    },
    "strategy_performance": {
        "name": "Strategy Performance",
        "panels": ["returns", "sharpe", "sortino", "calmar", "drawdown", "turnover", "hit_rate", "profit_factor", "costs", "exposure", "regime"],
    },
    "portfolio_risk": {
        "name": "Portfolio Risk",
        "panels": ["exposure", "concentration", "correlation", "volatility", "var", "expected_shortfall", "liquidity", "stress"],
    },
    "model_intelligence": {
        "name": "Model Intelligence",
        "panels": ["calibration", "error", "coverage", "uncertainty", "drift"],
    },
    "execution_quality": {
        "name": "Execution Quality",
        "panels": ["slippage", "spread", "fill_ratio", "rejections", "latency", "implementation_shortfall"],
    },
}


__all__ = [
    "OBSERVABILITY_SCHEMA_VERSION",
    "SignalType",
    "StructuredLog",
    "Metric",
    "Trace",
    "ObservabilityHub",
    "DASHBOARDS",
]
