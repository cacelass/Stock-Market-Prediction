"""Separación de entornos y gates de promoción (AUDIT-008).

Define los siete entornos con identidad explícita, gates de promoción
y restricciones por entorno.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

from inversion.trading.event_store import Environment

ENVIRONMENT_SCHEMA_VERSION = 1


class PromotionStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass
class PromotionRecord:
    """Registro de una promoción entre entornos."""

    promotion_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="microseconds"))
    source_env: str = ""
    target_env: str = ""
    artifact_id: str = ""
    criteria: list[str] = field(default_factory=list)
    result: str = ""
    responsible: str = ""
    status: str = "pending"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EnvironmentManager:
    """Gestor de entornos y gates de promoción."""

    ENVIRONMENTS = [e.value for e in Environment]

    # Live no puede habilitarse en la primera versión
    LIVE_ENABLED = False

    # Sandbox no recibe credenciales reales
    SANDBOX_REAL_CREDENTIALS = False

    def __init__(self) -> None:
        self._promotions: list[PromotionRecord] = []

    def is_live_enabled(self) -> bool:
        return self.LIVE_ENABLED

    def can_send_orders(self, environment: str) -> bool:
        """Live no puede enviar órdenes en la primera versión."""
        if environment == Environment.LIVE.value:
            return self.LIVE_ENABLED
        if environment == Environment.RESEARCH.value:
            return False
        if environment == Environment.SANDBOX.value:
            return False  # Sandbox no envía órdenes reales
        return True

    def can_operate_from_research(self) -> bool:
        """Research no puede operar."""
        return False

    def sandbox_has_real_credentials(self) -> bool:
        return self.SANDBOX_REAL_CREDENTIALS

    def promote(
        self,
        source_env: str,
        target_env: str,
        artifact_id: str,
        criteria: list[str] | None = None,
        responsible: str = "",
    ) -> PromotionRecord:
        """Registra una promoción entre entornos."""
        # Validate environments
        if source_env not in self.ENVIRONMENTS:
            raise ValueError(f"entorno origen inválido: {source_env}")
        if target_env not in self.ENVIRONMENTS:
            raise ValueError(f"entorno destino inválido: {target_env}")

        # Research artifacts cannot be promoted directly to execution
        execution_envs = {Environment.PAPER.value, Environment.SHADOW.value, Environment.LIVE.value}
        if source_env == Environment.RESEARCH.value and target_env in execution_envs:
            raise ValueError("artifacts de Research no se promocionan directamente a ejecución sin gates")

        record = PromotionRecord(
            source_env=source_env,
            target_env=target_env,
            artifact_id=artifact_id,
            criteria=criteria or [],
            responsible=responsible,
            status=PromotionStatus.PENDING.value,
        )
        self._promotions.append(record)
        return record

    def approve_promotion(self, promotion_id: str, result: str = "approved") -> PromotionRecord:
        for p in self._promotions:
            if p.promotion_id == promotion_id:
                p.status = PromotionStatus.APPROVED.value
                p.result = result
                return p
        raise ValueError(f"promotion {promotion_id} no encontrada")

    def reject_promotion(self, promotion_id: str, result: str = "rejected") -> PromotionRecord:
        for p in self._promotions:
            if p.promotion_id == promotion_id:
                p.status = PromotionStatus.REJECTED.value
                p.result = result
                return p
        raise ValueError(f"promotion {promotion_id} no encontrada")

    def list_promotions(self) -> list[PromotionRecord]:
        return list(self._promotions)

    def environment_identity(self, environment: str) -> dict[str, Any]:
        """Devuelve la identidad explícita de un entorno."""
        if environment not in self.ENVIRONMENTS:
            raise ValueError(f"entorno inválido: {environment}")
        return {
            "environment": environment,
            "live_enabled": self.LIVE_ENABLED if environment == Environment.LIVE.value else None,
            "can_send_orders": self.can_send_orders(environment),
            "real_credentials": self.sandbox_has_real_credentials() if environment == Environment.SANDBOX.value else None,
        }


__all__ = [
    "ENVIRONMENT_SCHEMA_VERSION",
    "PromotionStatus",
    "PromotionRecord",
    "EnvironmentManager",
]
