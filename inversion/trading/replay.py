"""Historical Replay y reconstrucción de decisiones (AUDIT-009).

Permite reproducir una sesión histórica con datos originales,
snapshot exacto de features, código/commit, modelo, configuración,
dependencias, semillas y parámetros registrados.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from inversion.utils.lineage import LineageStore
from inversion.utils.provenance import get_git_commit

REPLAY_SCHEMA_VERSION = 1


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@dataclass
class ReplaySession:
    """Sesión de replay con todos los inputs necesarios."""

    session_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=_now_iso)
    schema_version: int = REPLAY_SCHEMA_VERSION

    # Referencias
    execution_id: str = ""
    decision_ids: list[str] = field(default_factory=list)
    event_ids: list[str] = field(default_factory=list)

    # Inputs para reproducción
    data_cutoff: str = ""
    git_commit: str = field(default_factory=get_git_commit)
    model_name: str = ""
    model_version: str = ""
    config: dict[str, Any] = field(default_factory=dict)
    seed: int | None = None
    simulation_params: dict[str, Any] = field(default_factory=dict)

    # Resultados
    original_events: list[str] = field(default_factory=list)
    replayed_events: list[str] = field(default_factory=list)
    divergences: list[dict[str, Any]] = field(default_factory=list)

    # Estado
    status: str = "pending"  # pending, running, completed, failed
    reproducible: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReplaySession":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class ReplayEngine:
    """Motor de replay histórico."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        if base_dir is None:
            from inversion.utils.paths import REPORTS_DIR

            base_dir = REPORTS_DIR
        self.base_dir = Path(base_dir) if not isinstance(base_dir, Path) else base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.base_dir / "replay_sessions.json"
        self._sessions: list[ReplaySession] = self._load()

    def _load(self) -> list[ReplaySession]:
        import json
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text())
        except (json.JSONDecodeError, OSError):
            return []
        sessions = data.get("sessions", []) if isinstance(data, dict) else []
        return [ReplaySession.from_dict(s) for s in sessions if isinstance(s, dict)]

    def create_session(
        self,
        execution_id: str = "",
        decision_ids: list[str] | None = None,
        event_ids: list[str] | None = None,
        data_cutoff: str = "",
        model_name: str = "",
        model_version: str = "",
        config: dict[str, Any] | None = None,
        seed: int | None = None,
        simulation_params: dict[str, Any] | None = None,
    ) -> ReplaySession:
        """Crea una sesión de replay."""
        session = ReplaySession(
            execution_id=execution_id,
            decision_ids=decision_ids or [],
            event_ids=event_ids or [],
            data_cutoff=data_cutoff,
            model_name=model_name,
            model_version=model_version,
            config=config or {},
            seed=seed,
            simulation_params=simulation_params or {},
        )
        self._sessions.append(session)
        self._persist()
        return session

    def run_replay(
        self,
        session_id: str,
        event_provider: Callable[[str], list[str]] | None = None,
        replay_provider: Callable[[str], list[str]] | None = None,
    ) -> ReplaySession:
        """Ejecuta el replay y compara resultados."""
        session = self._find_session(session_id)
        if session is None:
            raise ValueError(f"session {session_id} no encontrada")

        session.status = "running"

        # Get original events
        if event_provider:
            original = event_provider(session.session_id)
        else:
            original = session.original_events
        session.original_events = original

        # Replay
        if replay_provider:
            replayed = replay_provider(session.session_id)
        else:
            replayed = session.replayed_events
        session.replayed_events = replayed

        # Compare
        divergences = []
        max_len = max(len(original), len(replayed))
        for i in range(max_len):
            orig_item = original[i] if i < len(original) else None
            repl_item = replayed[i] if i < len(replayed) else None
            if orig_item != repl_item:
                divergences.append({
                    "index": i,
                    "original": orig_item,
                    "replayed": repl_item,
                })

        session.divergences = divergences
        session.reproducible = len(divergences) == 0
        session.status = "completed"

        self._persist()
        return session

    def _find_session(self, session_id: str) -> ReplaySession | None:
        for s in self._sessions:
            if s.session_id == session_id:
                return s
        return None

    def get_session(self, session_id: str) -> ReplaySession | None:
        return self._find_session(session_id)

    def list_sessions(self) -> list[ReplaySession]:
        return list(self._sessions)

    def _persist(self) -> None:
        import json

        data = {
            "schema_version": REPLAY_SCHEMA_VERSION,
            "updated_at": _now_iso(),
            "sessions": [s.to_dict() for s in self._sessions],
        }
        self.base_dir.mkdir(parents=True, exist_ok=True)
        path = self.base_dir / "replay_sessions.json"
        path.write_text(json.dumps(data, indent=2, default=str))

    def verify_no_future_data(self, data_cutoff: str, data_timestamps: list[str]) -> bool:
        """Verifica que no se consultan datos posteriores al cutoff."""
        for ts in data_timestamps:
            if ts > data_cutoff:
                return False
        return True


__all__ = [
    "REPLAY_SCHEMA_VERSION",
    "ReplaySession",
    "ReplayEngine",
]
