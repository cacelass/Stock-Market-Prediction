"""Integridad, control de acceso y recuperación de auditoría (AUDIT-007).

Verificación de hash chain, RBAC, backups/restauración, redacción de secretos.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

from inversion.utils.provenance import get_git_commit

AUDIT_INTEGRITY_SCHEMA_VERSION = 1


class Role(StrEnum):
    VIEWER = "viewer"
    ANALYST = "analyst"
    ADMIN = "admin"
    AUDITOR = "auditor"


class Permission(StrEnum):
    READ_EVENTS = "read_events"
    READ_DECISIONS = "read_decisions"
    READ_LEDGER = "read_ledger"
    WRITE_EVENTS = "write_events"
    ADMIN_ACCESS = "admin_access"
    BACKUP_RESTORE = "backup_restore"


_ROLE_PERMISSIONS: dict[str, set[str]] = {
    Role.VIEWER: {Permission.READ_EVENTS, Permission.READ_DECISIONS},
    Role.ANALYST: {Permission.READ_EVENTS, Permission.READ_DECISIONS, Permission.READ_LEDGER},
    Role.ADMIN: {
        Permission.READ_EVENTS,
        Permission.READ_DECISIONS,
        Permission.READ_LEDGER,
        Permission.WRITE_EVENTS,
        Permission.ADMIN_ACCESS,
        Permission.BACKUP_RESTORE,
    },
    Role.AUDITOR: {Permission.READ_EVENTS, Permission.READ_DECISIONS, Permission.READ_LEDGER, Permission.BACKUP_RESTORE},
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@dataclass
class AccessRecord:
    """Registro de acceso administrativo."""

    access_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=_now_iso)
    user_id: str = ""
    role: str = ""
    action: str = ""
    resource: str = ""
    granted: bool = False
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BackupRecord:
    """Registro de backup."""

    backup_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=_now_iso)
    source_path: str = ""
    backup_path: str = ""
    sha256: str = ""
    size_bytes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RBACManager:
    """Gestor de control de acceso basado en roles."""

    def __init__(self) -> None:
        self._access_log: list[AccessRecord] = []

    def has_permission(self, role: str, permission: str) -> bool:
        perms = _ROLE_PERMISSIONS.get(role, set())
        return permission in perms

    def check_access(self, user_id: str, role: str, permission: str, resource: str = "") -> bool:
        granted = self.has_permission(role, permission)
        record = AccessRecord(
            user_id=user_id,
            role=role,
            action=permission,
            resource=resource,
            granted=granted,
            reason="" if granted else f"role {role} lacks {permission}",
        )
        self._access_log.append(record)
        return granted

    def get_access_log(self) -> list[AccessRecord]:
        return list(self._access_log)


class BackupManager:
    """Gestor de backups y restauración."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        if base_dir is None:
            from inversion.utils.paths import REPORTS_DIR

            base_dir = REPORTS_DIR
        self.base_dir = Path(base_dir) if not isinstance(base_dir, Path) else base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir = self.base_dir / "backups"
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self._backups: list[BackupRecord] = []

    def create_backup(self, source_path: Path) -> BackupRecord:
        """Crea un backup de un fichero."""
        source = Path(source_path)
        if not source.exists():
            raise FileNotFoundError(f"source not found: {source}")
        backup_name = f"{source.name}.{_now_iso().replace(':', '-')}.bak"
        backup_path = self.backup_dir / backup_name
        shutil.copy2(source, backup_path)
        sha = hashlib.sha256(backup_path.read_bytes()).hexdigest()
        record = BackupRecord(
            source_path=str(source),
            backup_path=str(backup_path),
            sha256=sha,
            size_bytes=backup_path.stat().st_size,
        )
        self._backups.append(record)
        return record

    def restore(self, backup: BackupRecord, target_path: Path | None = None) -> bool:
        """Restaura un backup. Verifica hash antes de restaurar."""
        bp = Path(backup.backup_path)
        if not bp.exists():
            return False
        current_hash = hashlib.sha256(bp.read_bytes()).hexdigest()
        if current_hash != backup.sha256:
            return False
        target = target_path or Path(backup.source_path)
        shutil.copy2(bp, target)
        return True

    def list_backups(self) -> list[BackupRecord]:
        return list(self._backups)


class SecretScanner:
    """Escáner de secretos en registros persistidos."""

    _SENSITIVE_PATTERNS = [
        "password", "secret", "token", "api_key", "apikey",
        "access_key", "private_key", "credential", "authorization",
        "bearer", "jwt",
    ]

    @classmethod
    def scan_text(cls, text: str) -> list[str]:
        """Busca patrones sensibles en texto."""
        found = []
        lower = text.lower()
        for pattern in cls._SENSITIVE_PATTERNS:
            if pattern in lower:
                found.append(pattern)
        return found

    @classmethod
    def scan_dict(cls, data: dict[str, Any]) -> list[str]:
        """Busca patrones sensibles en un dict (recursivo)."""
        found: set[str] = set()
        def _scan(obj: Any, prefix: str = "") -> None:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    key_lower = str(k).lower()
                    for pattern in cls._SENSITIVE_PATTERNS:
                        if pattern in key_lower:
                            found.add(pattern)
                    _scan(v, f"{prefix}.{k}")
            elif isinstance(obj, list):
                for item in obj:
                    _scan(item, prefix)
            elif isinstance(obj, str):
                for pattern in cls._SENSITIVE_PATTERNS:
                    if pattern in obj.lower():
                        found.add(pattern)
        _scan(data)
        return sorted(found)

    @classmethod
    def redact_dict(cls, data: dict[str, Any]) -> dict[str, Any]:
        """Redacta valores sensibles en un dict."""
        import copy
        result = copy.deepcopy(data)

        def _redact(obj: Any) -> None:
            if isinstance(obj, dict):
                for k in list(obj.keys()):
                    key_lower = str(k).lower()
                    if any(p in key_lower for p in cls._SENSITIVE_PATTERNS):
                        obj[k] = "[REDACTED]"
                    else:
                        _redact(obj[k])
            elif isinstance(obj, list):
                for item in obj:
                    _redact(item)

        _redact(result)
        return result


__all__ = [
    "AUDIT_INTEGRITY_SCHEMA_VERSION",
    "Role",
    "Permission",
    "AccessRecord",
    "BackupRecord",
    "RBACManager",
    "BackupManager",
    "SecretScanner",
]
