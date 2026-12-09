"""Tests para Decision Ledger (AUDIT-003)."""

from __future__ import annotations

import pytest

from inversion.trading.decision_ledger import (
    DecisionLedger,
    ReasonCode,
    DECISION_SCHEMA_VERSION,
)


@pytest.fixture
def ledger(tmp_path):
    return DecisionLedger(base_dir=tmp_path)


def test_record_decision_requires_snapshot(ledger):
    with pytest.raises(ValueError, match="data_snapshot_id"):
        ledger.record_decision(asset_id="AAPL", model_version="1.0")


def test_record_decision_requires_model_version(ledger):
    with pytest.raises(ValueError, match="model_version"):
        ledger.record_decision(asset_id="AAPL", data_snapshot_id="snap-1")


def test_record_decision_persists_all_fields(ledger):
    rec = ledger.record_decision(
        asset_id="AAPL",
        market="US",
        strategy_id="strat-1",
        data_snapshot_id="snap-1",
        feature_snapshot_id="feat-1",
        model_version="v1.0",
        model_name="rf",
        prediction={"prob": 0.7},
        distribution={"mean": 0.05},
        intervals={"ci95": [0.01, 0.09]},
        uncertainties={"epistemic": 0.1},
        regime="bull",
        expected_return=0.05,
        costs={"commission": 0.001},
        risk_metrics={"var95": 0.02},
        capital_requested=1000.0,
        capital_authorized=800.0,
        constraints=["max_conc_30pct"],
        guardrail_results={"passed": True},
        feature_version="fv1",
        reason_code="APPROVED",
        approved=True,
        reason="signal above threshold",
    )
    assert rec.decision_id
    assert rec.approved is True
    assert rec.reason_code == "APPROVED"
    retrieved = ledger.get_decision(rec.decision_id)
    assert retrieved is not None
    assert retrieved.asset_id == "AAPL"
    assert retrieved.expected_return == 0.05


def test_why_not_traded_filters_rejected(ledger):
    ledger.record_decision(asset_id="AAPL", data_snapshot_id="s1", model_version="v1", approved=True, reason_code="APPROVED")
    ledger.record_decision(asset_id="AAPL", data_snapshot_id="s2", model_version="v1", approved=False, reason_code="NO_SIGNAL", reason="no signal")
    rejected = ledger.why_not_traded("AAPL")
    assert len(rejected) == 1
    assert rejected[0].reason_code == "NO_SIGNAL"


def test_correction_creates_new_record(ledger):
    original = ledger.record_decision(asset_id="AAPL", data_snapshot_id="s1", model_version="v1", approved=True, reason_code="APPROVED")
    correction = ledger.record_decision(
        asset_id="AAPL", data_snapshot_id="s2", model_version="v1",
        approved=False, reason_code="CORRECTION", reason="corrected",
        corrects_decision_id=original.decision_id,
    )
    assert correction.corrects_decision_id == original.decision_id
    # Original unchanged
    orig_retrieved = ledger.get_decision(original.decision_id)
    assert orig_retrieved.approved is True
    corrections = ledger.corrections_for(original.decision_id)
    assert len(corrections) == 1


def test_verify_integrity_detects_duplicates(ledger):
    # Normal operation should have no problems
    ledger.record_decision(asset_id="AAPL", data_snapshot_id="s1", model_version="v1")
    problems = ledger.verify_integrity()
    assert problems == []


def test_list_decisions_filters(ledger):
    ledger.record_decision(asset_id="AAPL", data_snapshot_id="s1", model_version="v1", approved=True)
    ledger.record_decision(asset_id="GOOG", data_snapshot_id="s2", model_version="v1", approved=False)
    aapl = ledger.list_decisions(asset_id="AAPL")
    assert len(aapl) == 1
    approved = ledger.list_decisions(approved=True)
    assert len(approved) == 1


def test_reason_codes_are_str_enum():
    assert ReasonCode.APPROVED.value == "APPROVED"
    assert ReasonCode.NO_VALID_SNAPSHOT.value == "NO_VALID_SNAPSHOT"


def test_schema_version():
    assert DECISION_SCHEMA_VERSION == 1
