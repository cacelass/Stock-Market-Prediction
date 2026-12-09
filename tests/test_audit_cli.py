"""Tests para Audit CLI (AUDIT-013)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from inversion.trading.audit_cli import AuditCLI
from inversion.trading.decision_ledger import DecisionLedger


@pytest.fixture
def cli(tmp_path):
    return AuditCLI(base_dir=tmp_path)


def test_query_decisions_empty(cli):
    assert cli.query_decisions() == []


def test_query_decisions_with_data(cli, tmp_path):
    ledger = DecisionLedger(base_dir=tmp_path)
    ledger.record_decision(asset_id="AAPL", data_snapshot_id="s1", model_version="v1", approved=True)
    decisions = cli.query_decisions()
    assert len(decisions) == 1


def test_get_decision(cli, tmp_path):
    ledger = DecisionLedger(base_dir=tmp_path)
    rec = ledger.record_decision(asset_id="AAPL", data_snapshot_id="s1", model_version="v1")
    result = cli.get_decision(rec.decision_id)
    assert result is not None
    assert result["asset_id"] == "AAPL"


def test_why_not_traded(cli, tmp_path):
    ledger = DecisionLedger(base_dir=tmp_path)
    ledger.record_decision(asset_id="AAPL", data_snapshot_id="s1", model_version="v1", approved=False, reason_code="NO_SIGNAL")
    rejected = cli.why_not_traded("AAPL")
    assert len(rejected) == 1


def test_verify_hash_chain_empty(cli):
    result = cli.verify_hash_chain()
    assert result["valid"] is True


def test_export_report(cli, tmp_path):
    path = cli.export_report()
    assert Path(path).exists()
    data = json.loads(Path(path).read_text())
    assert "decisions" in data
    assert "hash_chain" in data
