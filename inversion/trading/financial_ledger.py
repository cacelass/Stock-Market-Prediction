"""Financial Ledger de doble entrada (AUDIT-005).

Registra movimientos de cash y posiciones en doble entrada.
Los saldos se derivan de los asientos, no del resumen de backtest.
Las correcciones se registran como asientos compensatorios.
"""

from __future__ import annotations

import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

from inversion.utils.provenance import _locked_update, _read_json
from inversion.utils.provenance import get_git_commit

FINANCIAL_LEDGER_SCHEMA_VERSION = 1


class EntryType(StrEnum):
    CASH_DEPOSIT = "cash_deposit"
    CASH_WITHDRAWAL = "cash_withdrawal"
    BUY = "buy"
    SELL = "sell"
    COMMISSION = "commission"
    SPREAD = "spread"
    SLIPPAGE = "slippage"
    TAX = "tax"
    DIVIDEND = "dividend"
    SPLIT = "split"
    CORPORATE_ACTION = "corporate_action"
    FINANCING = "financing"
    FEE = "fee"


class AccountType(StrEnum):
    CASH = "cash"
    POSITION = "position"
    COST = "cost"
    REVENUE = "revenue"
    EQUITY = "equity"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@dataclass
class LedgerEntry:
    """Asiento de doble entrada."""

    entry_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=_now_iso)
    schema_version: int = FINANCIAL_LEDGER_SCHEMA_VERSION

    # Referencias
    event_id: str = ""
    execution_id: str = ""
    decision_id: str = ""

    # Asiento
    entry_type: str = ""
    account: str = ""
    account_type: str = ""
    debit: float = 0.0
    credit: float = 0.0
    currency: str = "USD"

    # Activo
    asset_id: str = ""
    quantity: float = 0.0
    price: float = 0.0

    # PnL
    pnl_type: str = ""  # realized, unrealized, gross, net
    pnl_amount: float = 0.0

    # Corrección
    corrects_entry_id: str | None = None
    correction_reason: str = ""

    # Metadatos
    git_commit: str = field(default_factory=get_git_commit)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LedgerEntry":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class FinancialLedger:
    """Ledger de doble entrada para cash y posiciones."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        if base_dir is None:
            from inversion.utils.paths import REPORTS_DIR

            base_dir = REPORTS_DIR
        self.base_dir = Path(base_dir) if not isinstance(base_dir, Path) else base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.base_dir / "financial_ledger.json"

    def record_entry(
        self,
        entry_type: str,
        account: str,
        account_type: str,
        debit: float = 0.0,
        credit: float = 0.0,
        asset_id: str = "",
        quantity: float = 0.0,
        price: float = 0.0,
        event_id: str = "",
        execution_id: str = "",
        decision_id: str = "",
        pnl_type: str = "",
        pnl_amount: float = 0.0,
        currency: str = "USD",
        corrects_entry_id: str | None = None,
        correction_reason: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> LedgerEntry:
        """Registra un asiento de doble entrada."""
        entry = LedgerEntry(
            entry_type=entry_type,
            account=account,
            account_type=account_type,
            debit=debit,
            credit=credit,
            asset_id=asset_id,
            quantity=quantity,
            price=price,
            event_id=event_id,
            execution_id=execution_id,
            decision_id=decision_id,
            pnl_type=pnl_type,
            pnl_amount=pnl_amount,
            currency=currency,
            corrects_entry_id=corrects_entry_id,
            correction_reason=correction_reason,
            metadata=metadata or {},
        )

        def _updater(data: Any) -> dict[str, Any]:
            data = data if isinstance(data, dict) else {}
            entries = data.get("entries", [])
            if not isinstance(entries, list):
                entries = []
            entries.append(entry.to_dict())
            return {
                "schema_version": FINANCIAL_LEDGER_SCHEMA_VERSION,
                "updated_at": _now_iso(),
                "entries": entries,
            }

        _locked_update(self.path, _updater)
        return entry

    def get_entries(self, asset_id: str | None = None, account: str | None = None) -> list[LedgerEntry]:
        """Recupera asientos filtrados."""
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return []
        entries = data.get("entries", [])
        if not isinstance(entries, list):
            return []
        result = []
        for e in entries:
            if not isinstance(e, dict):
                continue
            rec = LedgerEntry.from_dict(e)
            if asset_id is not None and rec.asset_id != asset_id:
                continue
            if account is not None and rec.account != account:
                continue
            result.append(rec)
        return result

    def cash_balance(self) -> float:
        """Saldo de cash derivado de los asientos."""
        entries = self.get_entries(account="cash")
        balance = 0.0
        for e in entries:
            balance += e.debit - e.credit
        return balance

    def position_quantity(self, asset_id: str) -> float:
        """Cantidad de un activo derivada de los asientos."""
        entries = self.get_entries(asset_id=asset_id, account="position")
        qty = 0.0
        for e in entries:
            qty += e.quantity  # positive for buy, negative for sell
        return qty

    def realized_pnl(self, asset_id: str | None = None) -> float:
        """PnL realizado."""
        entries = self.get_entries(asset_id=asset_id)
        total = 0.0
        for e in entries:
            if e.pnl_type == "realized":
                total += e.pnl_amount
        return total

    def total_costs(self, asset_id: str | None = None) -> float:
        """Total de costes."""
        entries = self.get_entries(asset_id=asset_id)
        total = 0.0
        for e in entries:
            if e.account_type == "cost":
                total += e.debit
        return total

    def reconcile(self) -> dict[str, Any]:
        """Concilia saldos derivados con asientos."""
        entries = self.get_entries()
        cash = self.cash_balance()
        # Check double-entry: total debits == total credits
        total_debit = sum(e.debit for e in entries)
        total_credit = sum(e.credit for e in entries)
        balanced = abs(total_debit - total_credit) < 1e-6
        return {
            "balanced": balanced,
            "total_debit": total_debit,
            "total_credit": total_credit,
            "difference": total_debit - total_credit,
            "cash_balance": cash,
            "n_entries": len(entries),
        }

    def correction_entry(self, original_entry_id: str, reason: str, **kwargs: Any) -> LedgerEntry:
        """Crea un asiento compensatorio (no edita el original)."""
        return self.record_entry(
            corrects_entry_id=original_entry_id,
            correction_reason=reason,
            **kwargs,
        )

    def verify_integrity(self) -> list[str]:
        """Verifica integridad del ledger."""
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return []
        entries = data.get("entries", [])
        if not isinstance(entries, list):
            return ["formato inválido"]
        problems = []
        seen = set()
        for e in entries:
            if not isinstance(e, dict):
                problems.append("entrada no es dict")
                continue
            eid = e.get("entry_id")
            if eid in seen:
                problems.append(f"duplicate entry_id: {eid}")
            seen.add(eid)
        return problems


__all__ = [
    "FINANCIAL_LEDGER_SCHEMA_VERSION",
    "EntryType",
    "AccountType",
    "LedgerEntry",
    "FinancialLedger",
]
