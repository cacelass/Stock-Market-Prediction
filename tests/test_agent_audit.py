"""Tests para AI Agent Audit (AUDIT-006)."""

from __future__ import annotations

import pytest

from inversion.trading.agent_audit import (
    AgentAuditLog,
    AGENT_AUDIT_SCHEMA_VERSION,
)


@pytest.fixture
def audit_log(tmp_path):
    return AgentAuditLog(base_dir=tmp_path)


def test_record_action_persists(audit_log):
    action = audit_log.record_action(
        agent_id="agent-1",
        agent_type="implementer",
        model_name="gpt-4",
        model_version="1.0",
        prompt_version="v1",
        inputs={"feature": "AUDIT-006"},
        documents_consulted=["doc1.md"],
        tools_used=["read", "write"],
        tool_params={"path": "/tmp/test"},
        outputs={"result": "ok"},
        hypothesis="test hypothesis",
        proposed_decisions=["dec-1"],
        validation_result={"passed": True},
        human_approval=True,
        approved_by="user",
        related_decision_id="dec-1",
    )
    assert action.action_id
    assert action.agent_id == "agent-1"
    retrieved = audit_log.get_action(action.action_id)
    assert retrieved is not None
    assert retrieved.hypothesis == "test hypothesis"


def test_trace_to_decision(audit_log):
    audit_log.record_action(agent_id="a1", related_decision_id="dec-1")
    audit_log.record_action(agent_id="a2", related_decision_id="dec-2")
    traced = audit_log.trace_to_decision("dec-1")
    assert len(traced) == 1
    assert traced[0].agent_id == "a1"


def test_verify_no_secrets(audit_log):
    audit_log.record_action(agent_id="a1", inputs={"name": "test", "value": 42})
    problems = audit_log.verify_no_secrets()
    assert problems == []


def test_redaction_in_persisted_data(audit_log):
    action = audit_log.record_action(agent_id="a1", inputs={"password": "secret123", "name": "test"})
    retrieved = audit_log.get_action(action.action_id)
    assert retrieved.inputs["password"] == "[REDACTED]"
    assert retrieved.inputs["name"] == "test"


def test_verify_integrity(audit_log):
    audit_log.record_action(agent_id="a1")
    problems = audit_log.verify_integrity()
    assert problems == []


def test_list_actions_filter(audit_log):
    audit_log.record_action(agent_id="a1")
    audit_log.record_action(agent_id="a2")
    a1_actions = audit_log.list_actions(agent_id="a1")
    assert len(a1_actions) == 1


def test_schema_version():
    assert AGENT_AUDIT_SCHEMA_VERSION == 1
