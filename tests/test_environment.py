"""Tests para Environment (AUDIT-008)."""

from __future__ import annotations

import pytest

from inversion.trading.environment import (
    EnvironmentManager,
    Environment,
    PromotionStatus,
    ENVIRONMENT_SCHEMA_VERSION,
)


@pytest.fixture
def mgr():
    return EnvironmentManager()


def test_seven_environments(mgr):
    assert len(mgr.ENVIRONMENTS) == 7


def test_live_disabled(mgr):
    assert mgr.is_live_enabled() is False


def test_live_cannot_send_orders(mgr):
    assert mgr.can_send_orders("live") is False


def test_research_cannot_send_orders(mgr):
    assert mgr.can_send_orders("research") is False


def test_research_cannot_operate(mgr):
    assert mgr.can_operate_from_research() is False


def test_sandbox_no_real_credentials(mgr):
    assert mgr.sandbox_has_real_credentials() is False


def test_research_to_execution_blocked(mgr):
    with pytest.raises(ValueError, match="no se promocionan"):
        mgr.promote("research", "paper", "art-1")


def test_promote_valid(mgr):
    promo = mgr.promote("backtest", "paper", "art-1", criteria=["accuracy>0.8"], responsible="user")
    assert promo.promotion_id
    assert promo.status == "pending"


def test_approve_promotion(mgr):
    promo = mgr.promote("backtest", "paper", "art-1")
    approved = mgr.approve_promotion(promo.promotion_id, "all criteria met")
    assert approved.status == "approved"


def test_reject_promotion(mgr):
    promo = mgr.promote("backtest", "paper", "art-1")
    rejected = mgr.reject_promotion(promo.promotion_id, "failed criteria")
    assert rejected.status == "rejected"


def test_invalid_environment(mgr):
    with pytest.raises(ValueError, match="inválido"):
        mgr.promote("invalid", "paper", "art-1")


def test_environment_identity(mgr):
    identity = mgr.environment_identity("sandbox")
    assert identity["environment"] == "sandbox"
    assert identity["real_credentials"] is False


def test_schema_version():
    assert ENVIRONMENT_SCHEMA_VERSION == 1
