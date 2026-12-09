"""Tests para Observability (AUDIT-011)."""

from __future__ import annotations

import pytest

from inversion.monitoring.observability import (
    ObservabilityHub,
    DASHBOARDS,
    OBSERVABILITY_SCHEMA_VERSION,
)


@pytest.fixture
def hub():
    return ObservabilityHub()


def test_log_with_correlation(hub):
    log = hub.log("test message", correlation_id="corr-1", component="api")
    assert log.correlation_id == "corr-1"
    assert log.component == "api"
    logs = hub.get_logs(correlation_id="corr-1")
    assert len(logs) == 1


def test_metric(hub):
    m = hub.metric("latency_ms", 42.0, labels={"endpoint": "/api"}, correlation_id="corr-1")
    assert m.name == "latency_ms"
    assert m.value == 42.0
    metrics = hub.get_metrics(name="latency_ms")
    assert len(metrics) == 1


def test_trace(hub):
    t = hub.trace("process_order", correlation_id="corr-1")
    assert t.operation == "process_order"
    assert t.trace_id
    traces = hub.get_traces(correlation_id="corr-1")
    assert len(traces) == 1


def test_filter_logs_by_correlation(hub):
    hub.log("msg1", correlation_id="corr-1")
    hub.log("msg2", correlation_id="corr-2")
    assert len(hub.get_logs(correlation_id="corr-1")) == 1
    assert len(hub.get_logs()) == 2


def test_dashboards_defined():
    assert "system_health" in DASHBOARDS
    assert "strategy_performance" in DASHBOARDS
    assert "portfolio_risk" in DASHBOARDS
    assert "model_intelligence" in DASHBOARDS
    assert "execution_quality" in DASHBOARDS
    assert len(DASHBOARDS) == 5


def test_dashboard_panels(hub):
    sh = DASHBOARDS["system_health"]
    assert "services" in sh["panels"]
    assert "latency" in sh["panels"]


def test_schema_version():
    assert OBSERVABILITY_SCHEMA_VERSION == 1
