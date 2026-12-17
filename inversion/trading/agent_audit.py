"""AI Agent Audit de acciones y evidencias (AUDIT-006).

Registra actuaciones de agentes de IA con trazabilidad completa.
Los agentes no tienen escritura directa sobre ledgers ni eventos;
solo actúan mediante APIs controladas que emiten eventos.
"""

from __future__ import annotations

import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from inversion.trading.audit_integrity import SecretScanner
from inversion.utils.provenance import _locked_update, _read_json
from inversion.utils.provenance import get_git_commit

AGENT_AUDIT_SCHEMA_VERSION = 1


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@dataclass
class AgentAction:
    """Registro de una actuación de un agente de IA."""

    action_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=_now_iso)
    schema_version: int = AGENT_AUDIT_SCHEMA_VERSION

    # Identificación del agente
    agent_id: str = ""
    agent_type: str = ""
    model_name: str = ""
    model_version: str = ""
    prompt_version: str = ""

    # Inputs y documentos consultados
    inputs: dict[str, Any] = field(default_factory=dict)
    documents_consulted: list[str] = field(default_factory=list)

    # Herramientas y parámetros
    tools_used: list[str] = field(default_factory=list)
    tool_params: dict[str, Any] = field(default_factory=dict)

    # Outputs
    outputs: dict[str, Any] = field(default_factory=dict)
    hypothesis: str = ""
    proposed_decisions: list[str] = field(default_factory=list)

    # Validación posterior
    validation_result: dict[str, Any] = field(default_factory=dict)
    human_approval: bool | None = None
    approved_by: str = ""

    # Referencia a decisión financiera
    related_decision_id: str = ""
    related_event_id: str = ""

    # Git
    git_commit: str = field(default_factory=get_git_commit)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgentAction":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class AgentAuditLog:
    """Log append-only de actuaciones de agentes."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        if base_dir is None:
            from inversion.utils.paths import REPORTS_DIR

            base_dir = REPORTS_DIR
        self.base_dir = Path(base_dir) if not isinstance(base_dir, Path) else base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.base_dir / "agent_audit_log.json"

    def record_action(
        self,
        agent_id: str,
        agent_type: str = "",
        model_name: str = "",
        model_version: str = "",
        prompt_version: str = "",
        inputs: dict[str, Any] | None = None,
        documents_consulted: list[str] | None = None,
        tools_used: list[str] | None = None,
        tool_params: dict[str, Any] | None = None,
        outputs: dict[str, Any] | None = None,
        hypothesis: str = "",
        proposed_decisions: list[str] | None = None,
        validation_result: dict[str, Any] | None = None,
        human_approval: bool | None = None,
        approved_by: str = "",
        related_decision_id: str = "",
        related_event_id: str = "",
    ) -> AgentAction:
        """Registra una actuación. Redacta secretos antes de persistir."""
        # Redact secrets from inputs and outputs
        safe_inputs = SecretScanner.redact_dict(inputs or {})
        safe_outputs = SecretScanner.redact_dict(outputs or {})
        safe_tool_params = SecretScanner.redact_dict(tool_params or {})

        action = AgentAction(
            agent_id=agent_id,
            agent_type=agent_type,
            model_name=model_name,
            model_version=model_version,
            prompt_version=prompt_version,
            inputs=safe_inputs,
            documents_consulted=documents_consulted or [],
            tools_used=tools_used or [],
            tool_params=safe_tool_params,
            outputs=safe_outputs,
            hypothesis=hypothesis,
            proposed_decisions=proposed_decisions or [],
            validation_result=validation_result or {},
            human_approval=human_approval,
            approved_by=approved_by,
            related_decision_id=related_decision_id,
            related_event_id=related_event_id,
        )

        def _updater(data: Any) -> dict[str, Any]:
            data = data if isinstance(data, dict) else {}
            actions = data.get("actions", [])
            if not isinstance(actions, list):
                actions = []
            actions.append(action.to_dict())
            return {
                "schema_version": AGENT_AUDIT_SCHEMA_VERSION,
                "updated_at": _now_iso(),
                "actions": actions,
            }

        _locked_update(self.path, _updater)
        return action

    def get_action(self, action_id: str) -> AgentAction | None:
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return None
        actions = data.get("actions", [])
        if not isinstance(actions, list):
            return None
        for entry in actions:
            if isinstance(entry, dict) and entry.get("action_id") == action_id:
                return AgentAction.from_dict(entry)
        return None

    def list_actions(self, agent_id: str | None = None) -> list[AgentAction]:
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return []
        actions = data.get("actions", [])
        if not isinstance(actions, list):
            return []
        result = []
        for entry in actions:
            if isinstance(entry, dict):
                action = AgentAction.from_dict(entry)
                if agent_id is None or action.agent_id == agent_id:
                    result.append(action)
        return result

    def trace_to_decision(self, decision_id: str) -> list[AgentAction]:
        """Sigue una actuación desde su evidencia hasta la decisión financiera."""
        return [a for a in self.list_actions() if a.related_decision_id == decision_id]

    def verify_no_secrets(self) -> list[str]:
        """Verifica que no hay secretos en el log."""
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return []
        actions = data.get("actions", [])
        problems = []
        for entry in actions:
            if not isinstance(entry, dict):
                continue
            found = SecretScanner.scan_dict(entry)
            if found:
                problems.append(f"action {entry.get('action_id')}: secretos encontrados: {found}")
        return problems

    def verify_integrity(self) -> list[str]:
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return []
        actions = data.get("actions", [])
        if not isinstance(actions, list):
            return ["formato inválido"]
        problems = []
        seen = set()
        for entry in actions:
            if not isinstance(entry, dict):
                problems.append("entrada no es dict")
                continue
            aid = entry.get("action_id")
            if aid in seen:
                problems.append(f"duplicate action_id: {aid}")
            seen.add(aid)
        return problems


__all__ = [
    "AGENT_AUDIT_SCHEMA_VERSION",
    "AgentAction",
    "AgentAuditLog",
]
