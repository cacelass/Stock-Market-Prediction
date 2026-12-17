"""Audit CLI y documentación operativa (AUDIT-013).

Proporciona funciones para consultar decisiones, experimentos, replay,
reconciliación y verificación de hash chain desde línea de comandos.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from inversion.trading.decision_ledger import DecisionLedger
from inversion.trading.event_store import EventStore
from inversion.utils.lineage import LineageStore


class AuditCLI:
    """CLI de auditoría."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        if base_dir is None:
            from inversion.utils.paths import REPORTS_DIR

            base_dir = REPORTS_DIR
        self.base_dir = Path(base_dir) if not isinstance(base_dir, Path) else base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def query_decisions(self, asset_id: str | None = None, approved: bool | None = None) -> list[dict[str, Any]]:
        """Consulta decisiones y reason codes."""
        ledger = DecisionLedger(base_dir=self.base_dir)
        decisions = ledger.list_decisions(asset_id=asset_id, approved=approved)
        return [d.to_dict() for d in decisions]

    def get_decision(self, decision_id: str) -> dict[str, Any] | None:
        ledger = DecisionLedger(base_dir=self.base_dir)
        d = ledger.get_decision(decision_id)
        return d.to_dict() if d else None

    def why_not_traded(self, asset_id: str) -> list[dict[str, Any]]:
        ledger = DecisionLedger(base_dir=self.base_dir)
        decisions = ledger.why_not_traded(asset_id)
        return [d.to_dict() for d in decisions]

    def verify_hash_chain(self, event_log_path: Path | None = None) -> dict[str, Any]:
        """Verifica la cadena de hash del event store."""
        if event_log_path is None:
            event_log_path = self.base_dir / "events.jsonl"
        store = EventStore(path=event_log_path)
        try:
            events = store.read_all()
            return {"valid": True, "n_events": len(events), "message": "hash chain válida"}
        except Exception as e:
            return {"valid": False, "n_events": 0, "message": str(e)}

    def verify_artifacts(self) -> list[dict[str, Any]]:
        """Verifica todos los artifacts registrados."""
        store = LineageStore(base_dir=self.base_dir)
        results = []
        for art in store.list_artifacts():
            ok, msg = store.verify_artifact(art.artifact_id)
            results.append({"artifact_id": art.artifact_id, "name": art.name, "valid": ok, "message": msg})
        return results

    def run_reconciliation(self) -> dict[str, Any]:
        from inversion.trading.reconciliation import Reconciler
        from inversion.trading.financial_ledger import FinancialLedger

        ledger = FinancialLedger(base_dir=self.base_dir)
        reconciler = Reconciler(ledger=ledger, base_dir=self.base_dir)
        result = reconciler.reconcile()
        return result.to_dict()

    def export_report(self, output_path: Path | None = None) -> str:
        """Exporta un reporte de auditoría."""
        if output_path is None:
            output_path = self.base_dir / "audit_report.json"
        report = {
            "decisions": self.query_decisions(),
            "hash_chain": self.verify_hash_chain(),
            "artifacts": self.verify_artifacts(),
            "reconciliation": self.run_reconciliation(),
        }
        output_path.write_text(json.dumps(report, indent=2, default=str))
        return str(output_path)


__all__ = ["AuditCLI"]
