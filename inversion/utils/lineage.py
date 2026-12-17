"""Data lineage y artifacts reproducibles (AUDIT-002).

Registra snapshots de datos y features y versiona artifacts para reproducir
decisiones sin consultar datos futuros. Construye sobre `provenance.py`
(manifests de datasets y provenance de modelos) y `event_store.py`
(cadena de eventos auditable).

Artefactos:
    reports/lineage_manifest.json  — un registro por artifact/snapshot
    reports/execution_records.json — un registro por ejecución con metadatos
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from inversion.utils.provenance import (
    PROVENANCE_SCHEMA_VERSION,
    _atomic_write_json,
    _locked_update,
    _read_json,
    get_git_commit,
    library_versions,
)

LINEAGE_SCHEMA_VERSION = 1


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _sha256_file(path: Path) -> str:
    """SHA-256 de un fichero (streaming para ficheros grandes)."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_data(data: Any) -> str:
    """SHA-256 de datos serializables."""
    canonical = json.dumps(data, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class LineageArtifact:
    """Snapshot o artifact versionado con metadatos de procedencia."""

    artifact_id: str = field(default_factory=lambda: str(uuid4()))
    artifact_type: str = ""  # dataset, features, model, config, report
    name: str = ""
    path: str = ""
    sha256: str = ""
    schema_version: int = LINEAGE_SCHEMA_VERSION
    timestamp: str = field(default_factory=_now_iso)
    source_ref: str = ""  # referencia a la fuente (dataset name, model name, etc.)
    feature_version: str = ""  # versión de features usada
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LineageArtifact":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class ExecutionRecord:
    """Metadatos de una ejecución para reproducibilidad."""

    execution_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=_now_iso)
    git_commit: str = field(default_factory=get_git_commit)
    model_name: str = ""
    model_version: str = ""
    config: dict[str, Any] = field(default_factory=dict)
    config_hash: str = ""
    dependencies: dict[str, str] = field(default_factory=library_versions)
    seed: int | None = None
    simulation_params: dict[str, Any] = field(default_factory=dict)
    artifact_ids: list[str] = field(default_factory=list)
    data_cutoff: str = ""  # ISO timestamp: datos disponibles hasta este instante

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExecutionRecord":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class LineageStore:
    """Almacén de lineage con persistencia en JSON."""

    def __init__(self, base_dir: Path | None = None) -> None:
        if base_dir is None:
            from inversion.utils.paths import REPORTS_DIR

            base_dir = REPORTS_DIR
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.base_dir / "lineage_manifest.json"
        self.executions_path = self.base_dir / "execution_records.json"

    def register_artifact(
        self,
        artifact_type: str,
        name: str,
        path: str | Path,
        source_ref: str = "",
        feature_version: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> LineageArtifact:
        """Registra un artifact/snapshot con hash SHA-256."""
        p = Path(path)
        if p.exists() and p.is_file():
            sha = _sha256_file(p)
        else:
            sha = _sha256_data({"name": name, "path": str(path)})

        artifact = LineageArtifact(
            artifact_type=artifact_type,
            name=name,
            path=str(path),
            sha256=sha,
            source_ref=source_ref,
            feature_version=feature_version,
            metadata=metadata or {},
        )

        def _updater(data: Any) -> dict[str, Any]:
            data = data if isinstance(data, dict) else {}
            artifacts = data.get("artifacts", {})
            if not isinstance(artifacts, dict):
                artifacts = {}
            artifacts[artifact.artifact_id] = artifact.to_dict()
            return {
                "schema_version": LINEAGE_SCHEMA_VERSION,
                "updated_at": _now_iso(),
                "artifacts": artifacts,
            }

        _locked_update(self.manifest_path, _updater)
        return artifact

    def register_execution(
        self,
        model_name: str = "",
        model_version: str = "",
        config: dict[str, Any] | None = None,
        seed: int | None = None,
        simulation_params: dict[str, Any] | None = None,
        artifact_ids: list[str] | None = None,
        data_cutoff: str = "",
    ) -> ExecutionRecord:
        """Registra una ejecución con todos los metadatos para reproducibilidad."""
        import json as _json

        config = config or {}
        record = ExecutionRecord(
            model_name=model_name,
            model_version=model_version,
            config=config,
            config_hash=_sha256_data(config),
            seed=seed,
            simulation_params=simulation_params or {},
            artifact_ids=artifact_ids or [],
            data_cutoff=data_cutoff,
        )

        def _updater(data: Any) -> dict[str, Any]:
            data = data if isinstance(data, dict) else {}
            executions = data.get("executions", [])
            if not isinstance(executions, list):
                executions = []
            executions.append(record.to_dict())
            return {
                "schema_version": LINEAGE_SCHEMA_VERSION,
                "updated_at": _now_iso(),
                "executions": executions,
            }

        _locked_update(self.executions_path, _updater)
        return record

    def get_artifact(self, artifact_id: str) -> LineageArtifact | None:
        """Recupera un artifact por ID."""
        data = _read_json(self.manifest_path)
        if not isinstance(data, dict):
            return None
        artifacts = data.get("artifacts", {})
        if not isinstance(artifacts, dict):
            return None
        entry = artifacts.get(artifact_id)
        if not isinstance(entry, dict):
            return None
        return LineageArtifact.from_dict(entry)

    def list_artifacts(self, artifact_type: str | None = None) -> list[LineageArtifact]:
        """Lista artifacts, opcionalmente filtrados por tipo."""
        data = _read_json(self.manifest_path)
        if not isinstance(data, dict):
            return []
        artifacts = data.get("artifacts", {})
        if not isinstance(artifacts, dict):
            return []
        result = []
        for entry in artifacts.values():
            if isinstance(entry, dict):
                art = LineageArtifact.from_dict(entry)
                if artifact_type is None or art.artifact_type == artifact_type:
                    result.append(art)
        return result

    def get_execution(self, execution_id: str) -> ExecutionRecord | None:
        """Recupera un registro de ejecución por ID."""
        data = _read_json(self.executions_path)
        if not isinstance(data, dict):
            return None
        executions = data.get("executions", [])
        if not isinstance(executions, list):
            return None
        for entry in executions:
            if isinstance(entry, dict) and entry.get("execution_id") == execution_id:
                return ExecutionRecord.from_dict(entry)
        return None

    def list_executions(self) -> list[ExecutionRecord]:
        """Lista todos los registros de ejecución."""
        data = _read_json(self.executions_path)
        if not isinstance(data, dict):
            return []
        executions = data.get("executions", [])
        if not isinstance(executions, list):
            return []
        return [ExecutionRecord.from_dict(e) for e in executions if isinstance(e, dict)]

    def verify_artifact(self, artifact_id: str) -> tuple[bool, str]:
        """Verifica que un artifact no ha sido alterado (hash check)."""
        artifact = self.get_artifact(artifact_id)
        if artifact is None:
            return False, f"artifact {artifact_id} no encontrado"
        p = Path(artifact.path)
        if not p.exists():
            return False, f"fichero no existe: {artifact.path}"
        if p.is_file():
            current_hash = _sha256_file(p)
        else:
            current_hash = _sha256_data({"name": artifact.name, "path": artifact.path})
        if current_hash != artifact.sha256:
            return False, f"hash mismatch: {current_hash} != {artifact.sha256}"
        return True, "ok"

    def reproduce(self, execution_id: str) -> dict[str, Any]:
        """Intenta reproducir una ejecución verificando sus artifacts.

        Devuelve un dict con:
        - reproducible: bool
        - verified_artifacts: list of artifact_ids verificados
        - failed_artifacts: list of (artifact_id, reason)
        - execution: ExecutionRecord o None
        """
        record = self.get_execution(execution_id)
        if record is None:
            return {"reproducible": False, "error": f"execution {execution_id} no encontrada"}

        verified = []
        failed = []
        for aid in record.artifact_ids:
            ok, reason = self.verify_artifact(aid)
            if ok:
                verified.append(aid)
            else:
                failed.append((aid, reason))

        return {
            "reproducible": len(failed) == 0,
            "execution": record.to_dict(),
            "verified_artifacts": verified,
            "failed_artifacts": failed,
            "data_cutoff": record.data_cutoff,
        }


__all__ = [
    "LINEAGE_SCHEMA_VERSION",
    "LineageArtifact",
    "ExecutionRecord",
    "LineageStore",
]
