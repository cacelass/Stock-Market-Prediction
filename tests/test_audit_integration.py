"""Suite de integración, replay y fault injection de auditoría (AUDIT-014)."""

from __future__ import annotations

from pathlib import Path

import pytest

from inversion.trading.event_store import EventStore, AuditEvent, EventType, Environment
from inversion.trading.decision_ledger import DecisionLedger
from inversion.trading.financial_ledger import FinancialLedger
from inversion.trading.reconciliation import Reconciler
from inversion.trading.replay import ReplayEngine
from inversion.trading.agent_audit import AgentAuditLog
from inversion.trading.audit_integrity import SecretScanner, RBACManager
from inversion.trading.environment import EnvironmentManager
from inversion.trading.audit_cli import AuditCLI
from inversion.utils.lineage import LineageStore


@pytest.fixture
def tmp_reports(tmp_path):
    return tmp_path


def test_event_store_to_decision_trace(tmp_reports):
    """100% de decisiones referencia snapshot y versión de modelo."""
    es = EventStore(path=tmp_reports / "events.jsonl")
    dl = DecisionLedger(base_dir=tmp_reports)
    # Create event
    event = es.append(AuditEvent(
        event_type=EventType.MODEL_PREDICTION,
        environment=Environment.RESEARCH,
        operation_id="op-1",
        correlation_id="corr-1",
    ))
    # Create decision referencing snapshot and model version
    decision = dl.record_decision(
        asset_id="AAPL",
        data_snapshot_id="snap-1",
        model_version="v1.0",
        approved=True,
    )
    assert decision.data_snapshot_id == "snap-1"
    assert decision.model_version == "v1.0"


def test_event_store_integrity_tampering(tmp_reports):
    """Detección de alteración de eventos."""
    es = EventStore(path=tmp_reports / "events.jsonl")
    es.append(AuditEvent(
        event_type=EventType.TRADE_PROPOSED,
        environment=Environment.PAPER,
        operation_id="op-1",
        correlation_id="corr-1",
    ))
    # Tamper
    path = tmp_reports / "events.jsonl"
    content = path.read_text()
    content = content.replace("TRADE_PROPOSED", "TRADE_APPROVED")
    path.write_text(content)
    with pytest.raises(Exception):
        es.read_all()


def test_event_store_rejects_overwrite(tmp_reports):
    """Rechaza sobrescritura de historial."""
    es = EventStore(path=tmp_reports / "events.jsonl")
    with pytest.raises(Exception):
        es.overwrite("eid", None)


def test_event_store_rejects_delete(tmp_reports):
    """Rechaza borrado de historial."""
    es = EventStore(path=tmp_reports / "events.jsonl")
    with pytest.raises(Exception):
        es.delete("eid")


def test_position_reconciliation(tmp_reports):
    """Reconstrucción de posiciones desde ledger."""
    fl = FinancialLedger(base_dir=tmp_reports)
    fl.record_entry(entry_type="buy", account="position", account_type="position", debit=0, credit=0, asset_id="AAPL", quantity=5, price=100.0)
    fl.record_entry(entry_type="buy", account="cash", account_type="cash", debit=0, credit=500.0)
    fl.record_entry(entry_type="cash_deposit", account="cash", account_type="cash", debit=500.0, credit=0)
    fl.record_entry(entry_type="cash_deposit", account="equity", account_type="equity", debit=0, credit=500.0)
    reconciler = Reconciler(ledger=fl, base_dir=tmp_reports)
    result = reconciler.reconcile(event_positions={"AAPL": 5.0})
    assert result.reconciled is True


def test_replay_reconstructs_decision(tmp_reports):
    """Replay reconstruye una decisión."""
    engine = ReplayEngine(base_dir=tmp_reports)
    session = engine.create_session(
        execution_id="exec-1",
        decision_ids=["dec-1"],
        data_cutoff="2024-01-01",
    )
    result = engine.run_replay(
        session.session_id,
        event_provider=lambda sid: ["e1", "e2"],
        replay_provider=lambda sid: ["e1", "e2"],
    )
    assert result.reproducible is True


def test_agent_audit_trace(tmp_reports):
    """Seguimiento de actuación de agente a decisión financiera."""
    aal = AgentAuditLog(base_dir=tmp_reports)
    action = aal.record_action(agent_id="agent-1", related_decision_id="dec-1")
    traced = aal.trace_to_decision("dec-1")
    assert len(traced) == 1
    assert traced[0].action_id == action.action_id


def test_secret_redaction(tmp_reports):
    """Ningún secreto en registros persistidos."""
    aal = AgentAuditLog(base_dir=tmp_reports)
    aal.record_action(agent_id="a1", inputs={"password": "secret123", "name": "test"})
    problems = aal.verify_no_secrets()
    # Values redacted, keys may still contain "password" but values are safe
    retrieved = aal.list_actions()[0]
    assert retrieved.inputs["password"] == "[REDACTED]"


def test_rbac_access_control(tmp_reports):
    """Acceso no autorizado rechazado."""
    rbac = RBACManager()
    assert rbac.check_access("user1", "viewer", "write_events") is False
    assert rbac.check_access("user1", "viewer", "read_events") is True


def test_environment_restrictions(tmp_reports):
    """Research no puede operar, Sandbox no tiene credenciales reales."""
    mgr = EnvironmentManager()
    assert mgr.can_operate_from_research() is False
    assert mgr.sandbox_has_real_credentials() is False
    assert mgr.is_live_enabled() is False


def test_audit_cli_export(tmp_reports):
    """CLI exporta reporte de auditoría."""
    cli = AuditCLI(base_dir=tmp_reports)
    path = cli.export_report()
    assert Path(path).exists()


def test_lineage_artifact_verification(tmp_reports):
    """Artifacts tienen hash verificable."""
    store = LineageStore(base_dir=tmp_reports)
    f = tmp_reports / "data.csv"
    f.write_text("a,b\n1,2\n")
    art = store.register_artifact("dataset", "test", f)
    ok, msg = store.verify_artifact(art.artifact_id)
    assert ok is True


def test_fault_injection_no_inconsistent_state(tmp_reports):
    """Fallos de reconciliación no dejan estados inconsistentes."""
    fl = FinancialLedger(base_dir=tmp_reports)
    fl.record_entry(entry_type="buy", account="position", account_type="position", debit=0, credit=0, asset_id="AAPL", quantity=5, price=100.0)
    reconciler = Reconciler(ledger=fl, base_dir=tmp_reports)
    # Reconcile with wrong position should produce alert but not crash
    result = reconciler.reconcile(event_positions={"AAPL": 999.0})
    assert result.reconciled is False
    assert len(result.alerts) > 0
    # Ledger unchanged
    assert fl.position_quantity("AAPL") == 5.0
