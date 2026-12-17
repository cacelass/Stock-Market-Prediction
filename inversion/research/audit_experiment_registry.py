"""Experiment Registry inmutable y comparación de baselines (AUDIT-004).

Registra experimentos con todos los campos obligatorios del addendum.
Los resultados previos son inmutables; los experimentos fallidos no se
eliminan ni sobrescriben. Permite comparar candidatos contra baselines
y reproducir experimentos usando artifacts versionados.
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

EXPERIMENT_SCHEMA_VERSION = 1


class ExperimentStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PROMOTED = "promoted"
    REJECTED = "rejected"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@dataclass
class BaselineComparison:
    """Comparación de un candidato contra un baseline."""

    baseline_name: str
    candidate_metric: float
    baseline_metric: float
    delta: float
    improvement_pct: float


@dataclass
class AuditExperiment:
    """Registro de un experimento con todos los campos obligatorios."""

    experiment_id: str = field(default_factory=lambda: str(uuid4()))
    hypothesis_id: str = ""
    timestamp: str = field(default_factory=_now_iso)
    schema_version: int = EXPERIMENT_SCHEMA_VERSION

    # Datos
    data_hash: str = ""
    universe: list[str] = field(default_factory=list)
    split_temporal: dict[str, Any] = field(default_factory=dict)

    # Features y modelo
    features: list[str] = field(default_factory=list)
    feature_version: str = ""
    model_name: str = ""
    model_version: str = ""
    hyperparameters: dict[str, Any] = field(default_factory=dict)
    seed: int | None = None

    # Entorno y código
    git_commit: str = field(default_factory=get_git_commit)
    environment: str = ""
    dependencies: dict[str, str] = field(default_factory=dict)

    # Métricas
    metrics: dict[str, float] = field(default_factory=dict)

    # Baselines
    baselines: dict[str, float] = field(default_factory=dict)
    baseline_comparisons: list[dict[str, Any]] = field(default_factory=list)

    # Costes y limitaciones
    costs: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)

    # Estado
    status: str = "running"
    n_strategies_evaluated: int = 0
    n_hyperparams_evaluated: int = 0

    # Artifacts
    artifact_ids: list[str] = field(default_factory=list)

    # Inmutabilidad
    immutable: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AuditExperiment":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class AuditExperimentRegistry:
    """Registro inmutable de experimentos con comparación de baselines."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        if base_dir is None:
            from inversion.utils.paths import REPORTS_DIR

            base_dir = REPORTS_DIR
        self.base_dir = Path(base_dir) if not isinstance(base_dir, Path) else base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.base_dir / "audit_experiments.json"

    def register(self, experiment: AuditExperiment) -> AuditExperiment:
        """Registra un experimento. Rechaza duplicados."""
        if not experiment.hypothesis_id:
            raise ValueError("hypothesis_id es obligatorio")

        def _updater(data: Any) -> dict[str, Any]:
            data = data if isinstance(data, dict) else {}
            experiments = data.get("experiments", [])
            if not isinstance(experiments, list):
                experiments = []
            # Check for duplicate
            for existing in experiments:
                if isinstance(existing, dict) and existing.get("experiment_id") == experiment.experiment_id:
                    raise ValueError(f"experiment {experiment.experiment_id} ya existe (inmutable)")
            experiments.append(experiment.to_dict())
            return {
                "schema_version": EXPERIMENT_SCHEMA_VERSION,
                "updated_at": _now_iso(),
                "experiments": experiments,
            }

        _locked_update(self.path, _updater)
        return experiment

    def get(self, experiment_id: str) -> AuditExperiment | None:
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return None
        experiments = data.get("experiments", [])
        if not isinstance(experiments, list):
            return None
        for entry in experiments:
            if isinstance(entry, dict) and entry.get("experiment_id") == experiment_id:
                return AuditExperiment.from_dict(entry)
        return None

    def list_all(self, status: str | None = None) -> list[AuditExperiment]:
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return []
        experiments = data.get("experiments", [])
        if not isinstance(experiments, list):
            return []
        result = []
        for entry in experiments:
            if isinstance(entry, dict):
                exp = AuditExperiment.from_dict(entry)
                if status is None or exp.status == status:
                    result.append(exp)
        return result

    def update_status(self, experiment_id: str, new_status: str) -> AuditExperiment:
        """Actualiza solo el estado (no los resultados). Crea nueva entrada."""
        exp = self.get(experiment_id)
        if exp is None:
            raise ValueError(f"experiment {experiment_id} no encontrado")
        # Create a new record (immutable original stays)
        new_exp = AuditExperiment.from_dict(exp.to_dict())
        new_exp.experiment_id = str(uuid4())
        new_exp.status = new_status
        new_exp.hypothesis_id = exp.hypothesis_id
        self.register(new_exp)
        return new_exp

    def compare_to_baselines(
        self,
        experiment: AuditExperiment,
        candidate_metric: float,
        baseline_metrics: dict[str, float] | None = None,
    ) -> list[BaselineComparison]:
        """Compara un candidato contra baselines estándar."""
        baselines = baseline_metrics or experiment.baselines
        comparisons = []
        for name, baseline_val in baselines.items():
            delta = candidate_metric - baseline_val
            improvement = (delta / abs(baseline_val) * 100) if baseline_val != 0 else 0.0
            comparisons.append(
                BaselineComparison(
                    baseline_name=name,
                    candidate_metric=candidate_metric,
                    baseline_metric=baseline_val,
                    delta=delta,
                    improvement_pct=improvement,
                )
            )
        return comparisons

    def standard_baselines(self) -> list[str]:
        """Baselines estándar del addendum."""
        return [
            "buy_and_hold",
            "benchmark",
            "reference_strategy",
            "no_signal_strategy",
            "cash_risk_free",
        ]

    def verify_integrity(self) -> list[str]:
        """Verifica integridad del registry."""
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return []
        experiments = data.get("experiments", [])
        if not isinstance(experiments, list):
            return ["formato inválido"]
        problems = []
        seen = set()
        for entry in experiments:
            if not isinstance(entry, dict):
                problems.append("entrada no es dict")
                continue
            eid = entry.get("experiment_id")
            if eid in seen:
                problems.append(f"duplicate experiment_id: {eid}")
            seen.add(eid)
            if not entry.get("hypothesis_id"):
                problems.append(f"{eid}: sin hypothesis_id")
            if not entry.get("data_hash"):
                problems.append(f"{eid}: sin data_hash")
        return problems


__all__ = [
    "EXPERIMENT_SCHEMA_VERSION",
    "ExperimentStatus",
    "BaselineComparison",
    "AuditExperiment",
    "AuditExperimentRegistry",
]
