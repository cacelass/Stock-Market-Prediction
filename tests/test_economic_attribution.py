"""Tests para Economic Attribution (AUDIT-012)."""

from __future__ import annotations

import pytest

from inversion.attribution.economic_attribution import (
    EconomicAttributionEngine,
    ECONOMIC_ATTRIBUTION_SCHEMA_VERSION,
)


@pytest.fixture
def engine():
    return EconomicAttributionEngine()


def test_add_attribution(engine):
    attr = engine.add_attribution(strategy_id="s1", asset_id="AAPL", pnl=100.0, cost=10.0)
    assert attr.net_pnl == 90.0
    report = engine.generate_report()
    assert report.total_pnl == 100.0
    assert report.total_cost == 10.0
    assert report.total_net_pnl == 90.0


def test_marginal_contribution(engine):
    mc = engine.compute_marginal_contribution(100.0, 60.0)
    assert mc == 40.0


def test_alpha_decay(engine):
    decay = engine.compute_alpha_decay(0.02, 0.05)
    assert decay == pytest.approx(-0.03)


def test_capacity_decay(engine):
    decay = engine.compute_capacity_decay(1000.0, 1500.0)
    assert decay == -500.0


def test_detect_shared_risk(engine):
    result = engine.detect_shared_risk({"s1": 0.3, "s2": 0.3})
    assert result["s1"] == 0.3


def test_diversification_warning(engine):
    msg = engine.check_diversification(n_trades=200, n_independent_alpha_sources=1)
    assert "NO implica" in msg
    msg2 = engine.check_diversification(n_trades=200, n_independent_alpha_sources=5)
    assert msg2 == "OK"


def test_verify_conciliation(engine):
    engine.add_attribution(strategy_id="s1", pnl=100.0, cost=10.0)
    assert engine.verify_conciliation(90.0) is True
    assert engine.verify_conciliation(100.0) is False


def test_report_has_attributions(engine):
    engine.add_attribution(strategy_id="s1", pnl=50.0, cost=5.0)
    engine.add_attribution(strategy_id="s2", pnl=30.0, cost=3.0)
    report = engine.generate_report()
    assert len(report.attributions) == 2
    assert report.total_net_pnl == 72.0


def test_schema_version():
    assert ECONOMIC_ATTRIBUTION_SCHEMA_VERSION == 1
