"""Reconciliation de posiciones, efectivo y PnL (AUDIT-010).

Concilia posiciones y efectivo reconstruidos desde ledger con eventos
y ejecuciones. Las correcciones se registran como asientos compensatorios.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from inversion.trading.financial_ledger import FinancialLedger

RECONCILIATION_SCHEMA_VERSION = 1


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@dataclass
class ReconciliationResult:
    """Resultado de una reconciliación."""

    reconciliation_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=_now_iso)
    schema_version: int = RECONCILIATION_SCHEMA_VERSION

    # Posiciones
    ledger_positions: dict[str, float] = field(default_factory=dict)
    event_positions: dict[str, float] = field(default_factory=dict)
    position_diffs: dict[str, float] = field(default_factory=dict)

    # Cash
    ledger_cash: float = 0.0
    event_cash: float = 0.0
    cash_diff: float = 0.0

    # PnL
    ledger_pnl: float = 0.0
    event_pnl: float = 0.0
    pnl_diff: float = 0.0

    # Costes
    ledger_costs: float = 0.0
    event_costs: float = 0.0

    # Resultado
    reconciled: bool = False
    alerts: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class Reconciler:
    """Motor de reconciliación."""

    def __init__(self, ledger: FinancialLedger | None = None, base_dir: str | Path | None = None) -> None:
        self.ledger = ledger or FinancialLedger(base_dir=base_dir)
        if base_dir is None:
            from inversion.utils.paths import REPORTS_DIR

            base_dir = REPORTS_DIR
        self.base_dir = Path(base_dir) if not isinstance(base_dir, Path) else base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.base_dir / "reconciliation_results.json"
        self._results: list[ReconciliationResult] = []

    def reconcile_positions(
        self,
        event_positions: dict[str, float],
        ledger_positions: dict[str, float] | None = None,
    ) -> dict[str, float]:
        """Compara posiciones de ledger con posiciones de eventos."""
        if ledger_positions is None:
            ledger_positions = {}
            for asset in set(list(event_positions.keys())):
                ledger_positions[asset] = self.ledger.position_quantity(asset)

        diffs = {}
        all_assets = set(ledger_positions.keys()) | set(event_positions.keys())
        for asset in all_assets:
            lp = ledger_positions.get(asset, 0.0)
            ep = event_positions.get(asset, 0.0)
            diffs[asset] = lp - ep
        return diffs

    def reconcile_cash(
        self,
        event_cash: float,
    ) -> float:
        """Compara cash de ledger con cash de eventos."""
        return self.ledger.cash_balance() - event_cash

    def reconcile(
        self,
        event_positions: dict[str, float] | None = None,
        event_cash: float = 0.0,
        event_pnl: float = 0.0,
        event_costs: float = 0.0,
    ) -> ReconciliationResult:
        """Ejecuta reconciliación completa."""
        event_positions = event_positions or {}

        ledger_positions = {}
        for asset in set(list(event_positions.keys())):
            ledger_positions[asset] = self.ledger.position_quantity(asset)

        position_diffs = self.reconcile_positions(event_positions, ledger_positions)
        cash_diff = self.reconcile_cash(event_cash)

        ledger_pnl = self.ledger.realized_pnl()
        ledger_costs = self.ledger.total_costs()

        pnl_diff = ledger_pnl - event_pnl
        costs_diff = ledger_costs - event_costs

        alerts = []
        for asset, diff in position_diffs.items():
            if abs(diff) > 1e-6:
                alerts.append(f"position mismatch for {asset}: {diff}")
        if abs(cash_diff) > 1e-6:
            alerts.append(f"cash mismatch: {cash_diff}")
        if abs(pnl_diff) > 1e-6:
            alerts.append(f"pnl mismatch: {pnl_diff}")
        if abs(costs_diff) > 1e-6:
            alerts.append(f"costs mismatch: {costs_diff}")

        result = ReconciliationResult(
            ledger_positions=ledger_positions,
            event_positions=event_positions,
            position_diffs=position_diffs,
            ledger_cash=self.ledger.cash_balance(),
            event_cash=event_cash,
            cash_diff=cash_diff,
            ledger_pnl=ledger_pnl,
            event_pnl=event_pnl,
            pnl_diff=pnl_diff,
            ledger_costs=ledger_costs,
            event_costs=event_costs,
            reconciled=len(alerts) == 0,
            alerts=alerts,
        )

        self._results.append(result)
        self._persist(result)
        return result

    def _persist(self, result: ReconciliationResult) -> None:
        import json

        data = {"results": [r.to_dict() for r in self._results]}
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2, default=str))

    def correction_entry(self, original_entry_id: str, reason: str, **kwargs: Any) -> Any:
        """Crea un asiento compensatorio."""
        return self.ledger.correction_entry(original_entry_id, reason, **kwargs)


__all__ = [
    "RECONCILIATION_SCHEMA_VERSION",
    "ReconciliationResult",
    "Reconciler",
]
