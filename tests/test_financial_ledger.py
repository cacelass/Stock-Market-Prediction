"""Tests para Financial Ledger (AUDIT-005)."""

from __future__ import annotations

import pytest

from inversion.trading.financial_ledger import (
    FinancialLedger,
    EntryType,
    AccountType,
    FINANCIAL_LEDGER_SCHEMA_VERSION,
)


@pytest.fixture
def ledger(tmp_path):
    return FinancialLedger(base_dir=tmp_path)


def test_buy_sell_double_entry(ledger):
    # Buy: debit position, credit cash
    ledger.record_entry(entry_type="buy", account="position", account_type="position", debit=0, credit=0, asset_id="AAPL", quantity=10, price=100.0)
    ledger.record_entry(entry_type="buy", account="cash", account_type="cash", debit=0, credit=1000.0, asset_id="AAPL")
    # Cash balance should be -1000
    assert ledger.cash_balance() == -1000.0
    assert ledger.position_quantity("AAPL") == 10.0


def test_cash_balance_derived(ledger):
    ledger.record_entry(entry_type="cash_deposit", account="cash", account_type="cash", debit=5000.0, credit=0)
    ledger.record_entry(entry_type="cash_withdrawal", account="cash", account_type="cash", debit=0, credit=1000.0)
    assert ledger.cash_balance() == 4000.0


def test_reconcile_balanced(ledger):
    ledger.record_entry(entry_type="cash_deposit", account="cash", account_type="cash", debit=1000.0, credit=0)
    ledger.record_entry(entry_type="cash_deposit", account="equity", account_type="equity", debit=0, credit=1000.0)
    ledger.record_entry(entry_type="buy", account="position", account_type="position", debit=500.0, credit=0, asset_id="AAPL", quantity=5, price=100.0)
    ledger.record_entry(entry_type="buy", account="cash", account_type="cash", debit=0, credit=500.0)
    result = ledger.reconcile()
    assert result["balanced"] is True
    assert result["n_entries"] == 4


def test_correction_entry(ledger):
    original = ledger.record_entry(entry_type="buy", account="cash", account_type="cash", debit=0, credit=500.0, asset_id="AAPL")
    correction = ledger.correction_entry(original.entry_id, "wrong amount", entry_type="correction", account="cash", account_type="cash", debit=500.0, credit=0)
    assert correction.corrects_entry_id == original.entry_id
    assert correction.correction_reason == "wrong amount"


def test_realized_pnl(ledger):
    ledger.record_entry(entry_type="sell", account="cash", account_type="cash", debit=600.0, credit=0, asset_id="AAPL", pnl_type="realized", pnl_amount=100.0)
    assert ledger.realized_pnl("AAPL") == 100.0


def test_total_costs(ledger):
    ledger.record_entry(entry_type="commission", account="cost", account_type="cost", debit=5.0, credit=0, asset_id="AAPL")
    assert ledger.total_costs("AAPL") == 5.0


def test_verify_integrity(ledger):
    ledger.record_entry(entry_type="cash_deposit", account="cash", account_type="cash", debit=100.0, credit=0)
    problems = ledger.verify_integrity()
    assert problems == []


def test_schema_version():
    assert FINANCIAL_LEDGER_SCHEMA_VERSION == 1
