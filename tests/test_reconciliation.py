"""Tests para Reconciliation (AUDIT-010)."""

from __future__ import annotations

import pytest

from inversion.trading.reconciliation import (
    Reconciler,
    ReconciliationResult,
    RECONCILIATION_SCHEMA_VERSION,
)
from inversion.trading.financial_ledger import FinancialLedger


@pytest.fixture
def reconciler(tmp_path):
    ledger = FinancialLedger(base_dir=tmp_path)
    return Reconciler(ledger=ledger, base_dir=tmp_path)


def test_reconcile_empty(reconciler):
    result = reconciler.reconcile()
    assert result.reconciled is True
    assert result.cash_diff == 0.0


def test_reconcile_position_mismatch(reconciler):
    result = reconciler.reconcile(event_positions={"AAPL": 10.0})
    assert result.reconciled is False
    assert "position mismatch" in result.alerts[0]


def test_reconcile_cash_mismatch(reconciler):
    result = reconciler.reconcile(event_cash=100.0)
    assert result.reconciled is False
    assert "cash mismatch" in result.alerts[0]


def test_reconcile_with_matching_positions(reconciler):
    reconciler.ledger.record_entry(
        entry_type="buy", account="position", account_type="position",
        debit=0, credit=0, asset_id="AAPL", quantity=5, price=100.0,
    )
    result = reconciler.reconcile(event_positions={"AAPL": 5.0})
    assert result.reconciled is True


def test_reconcile_result_has_id(reconciler):
    result = reconciler.reconcile()
    assert result.reconciliation_id


def test_correction_entry(reconciler):
    original = reconciler.ledger.record_entry(
        entry_type="buy", account="cash", account_type="cash", debit=0, credit=100.0,
    )
    correction = reconciler.correction_entry(original.entry_id, "wrong", entry_type="correction", account="cash", account_type="cash", debit=100.0, credit=0)
    assert correction.corrects_entry_id == original.entry_id


def test_schema_version():
    assert RECONCILIATION_SCHEMA_VERSION == 1
