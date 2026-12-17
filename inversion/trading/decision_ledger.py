"""Decision Ledger con reason codes y evidencia (AUDIT-003).

Persiste cada decisión de trading con referencias completas a los inputs
que la originaron, reason codes estructurados y motivo de aprobación/rechazo.
Las correcciones generan un nuevo registro sin alterar el historial.
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

from inversion.utils.provenance import _locked_update, _read_json
from inversion.utils.provenance import get_git_commit

DECISION_SCHEMA_VERSION = 1


class ReasonCode(StrEnum):
    """Reason codes estructurados del addendum."""

    # Aprobación
    APPROVED = "APPROVED"
    APPROVED_WITH_CONSTRAINTS = "APPROVED_WITH_CONSTRAINTS"

    # Rechazo por datos
    NO_VALID_SNAPSHOT = "NO_VALID_SNAPSHOT"
    STALE_DATA = "STALE_DATA"
    MISSING_FEATURES = "MISSING_FEATURES"

    # Rechazo por modelo
    NO_MODEL_VERSION = "NO_MODEL_VERSION"
    MODEL_DRIFT = "MODEL_DRIFT"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"

    # Rechazo por riesgo
    RISK_LIMIT_EXCEEDED = "RISK_LIMIT_EXCEEDED"
    INSUFFICIENT_CAPITAL = "INSUFFICIENT_CAPITAL"
    CONCENTRATION_LIMIT = "CONCENTRATION_LIMIT"

    # Rechazo por guardrails
    GUARDRAIL_REJECTED = "GUARDRAIL_REJECTED"
    KILL_SWITCH_ACTIVE = "KILL_SWITCH_ACTIVE"

    # Rechazo por mercado
    MARKET_CLOSED = "MARKET_CLOSED"
    LIQUIDITY_INSUFFICIENT = "LIQUIDITY_INSUFFICIENT"

    # Otros
    NO_SIGNAL = "NO_SIGNAL"
    MANUAL_OVERRIDE = "MANUAL_OVERRIDE"
    CORRECTION = "CORRECTION"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@dataclass
class DecisionRecord:
    """Registro de una decisión de trading con referencias completas."""

    decision_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=_now_iso)
    schema_version: int = DECISION_SCHEMA_VERSION

    # Referencias obligatorias
    asset_id: str = ""
    market: str = ""
    strategy_id: str = ""

    # Snapshot y modelo
    data_snapshot_id: str = ""
    feature_snapshot_id: str = ""
    model_version: str = ""
    model_name: str = ""

    # Predicción y distribución
    prediction: dict[str, Any] = field(default_factory=dict)
    distribution: dict[str, Any] = field(default_factory=dict)
    intervals: dict[str, Any] = field(default_factory=dict)

    # Incertidumbres
    uncertainties: dict[str, Any] = field(default_factory=dict)

    # Régimen
    regime: str = ""

    # Retorno y costes
    expected_return: float | None = None
    costs: dict[str, Any] = field(default_factory=dict)

    # Riesgo
    risk_metrics: dict[str, Any] = field(default_factory=dict)

    # Capital
    capital_requested: float | None = None
    capital_authorized: float | None = None

    # Restricciones y guardrails
    constraints: list[str] = field(default_factory=list)
    guardrail_results: dict[str, Any] = field(default_factory=dict)

    # Versiones
    git_commit: str = field(default_factory=get_git_commit)
    feature_version: str = ""

    # Reason code y motivo
    reason_code: str = ""
    approved: bool = False
    reason: str = ""

    # Corrección
    corrects_decision_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DecisionRecord":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class DecisionLedger:
    """Almacén append-only de decisiones de trading."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        if base_dir is None:
            from inversion.utils.paths import REPORTS_DIR

            base_dir = REPORTS_DIR
        self.base_dir = Path(base_dir) if not isinstance(base_dir, Path) else base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.base_dir / "decision_ledger.json"

    def record_decision(
        self,
        asset_id: str,
        market: str = "",
        strategy_id: str = "",
        data_snapshot_id: str = "",
        feature_snapshot_id: str = "",
        model_version: str = "",
        model_name: str = "",
        prediction: dict[str, Any] | None = None,
        distribution: dict[str, Any] | None = None,
        intervals: dict[str, Any] | None = None,
        uncertainties: dict[str, Any] | None = None,
        regime: str = "",
        expected_return: float | None = None,
        costs: dict[str, Any] | None = None,
        risk_metrics: dict[str, Any] | None = None,
        capital_requested: float | None = None,
        capital_authorized: float | None = None,
        constraints: list[str] | None = None,
        guardrail_results: dict[str, Any] | None = None,
        feature_version: str = "",
        reason_code: str = "",
        approved: bool = False,
        reason: str = "",
        corrects_decision_id: str | None = None,
    ) -> DecisionRecord:
        """Registra una decisión. Rechaza si no hay snapshot ni versión de modelo."""
        if not data_snapshot_id:
            raise ValueError("data_snapshot_id es obligatorio (ninguna decisión sin snapshot válido)")
        if not model_version:
            raise ValueError("model_version es obligatorio (ninguna decisión sin versión identificable del modelo)")

        record = DecisionRecord(
            asset_id=asset_id,
            market=market,
            strategy_id=strategy_id,
            data_snapshot_id=data_snapshot_id,
            feature_snapshot_id=feature_snapshot_id,
            model_version=model_version,
            model_name=model_name,
            prediction=prediction or {},
            distribution=distribution or {},
            intervals=intervals or {},
            uncertainties=uncertainties or {},
            regime=regime,
            expected_return=expected_return,
            costs=costs or {},
            risk_metrics=risk_metrics or {},
            capital_requested=capital_requested,
            capital_authorized=capital_authorized,
            constraints=constraints or [],
            guardrail_results=guardrail_results or {},
            feature_version=feature_version,
            reason_code=reason_code or ("APPROVED" if approved else "NO_SIGNAL"),
            approved=approved,
            reason=reason,
            corrects_decision_id=corrects_decision_id,
        )

        def _updater(data: Any) -> dict[str, Any]:
            data = data if isinstance(data, dict) else {}
            decisions = data.get("decisions", [])
            if not isinstance(decisions, list):
                decisions = []
            decisions.append(record.to_dict())
            return {
                "schema_version": DECISION_SCHEMA_VERSION,
                "updated_at": _now_iso(),
                "decisions": decisions,
            }

        _locked_update(self.path, _updater)
        return record

    def get_decision(self, decision_id: str) -> DecisionRecord | None:
        """Recupera una decisión por ID."""
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return None
        decisions = data.get("decisions", [])
        if not isinstance(decisions, list):
            return None
        for entry in decisions:
            if isinstance(entry, dict) and entry.get("decision_id") == decision_id:
                return DecisionRecord.from_dict(entry)
        return None

    def list_decisions(self, asset_id: str | None = None, approved: bool | None = None) -> list[DecisionRecord]:
        """Lista decisiones, opcionalmente filtradas."""
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return []
        decisions = data.get("decisions", [])
        if not isinstance(decisions, list):
            return []
        result = []
        for entry in decisions:
            if not isinstance(entry, dict):
                continue
            rec = DecisionRecord.from_dict(entry)
            if asset_id is not None and rec.asset_id != asset_id:
                continue
            if approved is not None and rec.approved != approved:
                continue
            result.append(rec)
        return result

    def why_not_traded(self, asset_id: str) -> list[DecisionRecord]:
        """Devuelve las decisiones rechazadas para un activo."""
        return [d for d in self.list_decisions(asset_id=asset_id) if not d.approved]

    def corrections_for(self, decision_id: str) -> list[DecisionRecord]:
        """Devuelve las correcciones de una decisión."""
        return [d for d in self.list_decisions() if d.corrects_decision_id == decision_id]

    def verify_integrity(self) -> list[str]:
        """Verifica integridad del ledger (sin duplicados, snapshots válidos)."""
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return []
        decisions = data.get("decisions", [])
        if not isinstance(decisions, list):
            return ["formato inválido"]
        problems = []
        seen = set()
        for entry in decisions:
            if not isinstance(entry, dict):
                problems.append("entrada no es dict")
                continue
            did = entry.get("decision_id")
            if did in seen:
                problems.append(f"duplicate decision_id: {did}")
            seen.add(did)
            if not entry.get("data_snapshot_id"):
                problems.append(f"{did}: sin data_snapshot_id")
            if not entry.get("model_version"):
                problems.append(f"{did}: sin model_version")
        return problems


__all__ = [
    "DECISION_SCHEMA_VERSION",
    "ReasonCode",
    "DecisionRecord",
    "DecisionLedger",
]
