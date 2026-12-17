"""Procedencia de datasets: manifest SHA256 en reports/ + log de ingesta.

Cubre los gates 9/11 de CRITERIOS_FIABILIDAD (hash del dataset y versionado
del modelo). Este módulo NO reimplementa el hashing: reutiliza
`edgebet.utils.dataset_hash.hash_dataset` y solo se encarga de persistir
el manifest y los eventos de ingesta (p. ej. fallos de red) en `reports/`.

Artefactos:
    reports/dataset_manifest.json  — una entrada por dataset procesado
                                     (liga, ruta, sha256, fecha, commit, flags).
    reports/ingestion_log.json     — lista de eventos de ingesta (fallos de red,
                                     fuentes degradadas) con marca temporal.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.metadata
import json
import logging
import os
import platform
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, cast

from inversion.utils.dataset_hash import hash_dataset
from inversion.utils.paths import REPORTS_DIR

PROVENANCE_SCHEMA_VERSION = 1

logger = logging.getLogger(__name__)

def get_git_commit(short: bool = True) -> str:
    """Devuelve el commit HEAD de git (short por defecto) o "" si no hay repo."""
    try:
        import subprocess

        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0:
            commit = result.stdout.strip()
            return commit[:8] if short else commit
    except Exception:
        logger.debug('silenced exception in edgebet/utils/provenance.py:47')
        pass
    return ""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def manifest_path() -> Path:
    """Ruta del manifest de datasets (reports/dataset_manifest.json)."""
    return REPORTS_DIR / "dataset_manifest.json"


def ingestion_log_path() -> Path:
    """Ruta del log de ingesta (reports/ingestion_log.json)."""
    return REPORTS_DIR / "ingestion_log.json"


def _read_json(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return None


def _atomic_write_json(path: Path, data: Any) -> None:
    """Escribe `data` como JSON y lo publica con `os.replace` (atómico).

    El fichero temporal lleva pid + hilo en el nombre. Con un nombre fijo,
    dos escritores concurrentes comparten el mismo `.tmp`: el primero que hace
    `replace` lo mueve y el segundo se queda sin origen y revienta con
    FileNotFoundError, perdiendo además su contenido. El manifiesto se escribe
    desde un ProcessPoolExecutor (`edgebet/cli/data.py`), así que no es
    hipotético.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        tmp.replace(path)
    finally:
        with contextlib.suppress(Exception):
            tmp.unlink(missing_ok=True)


def _locked_update(path: Path, updater: Callable[[Any], Any]) -> None:
    """Read-modify-write atómico y con lock de fichero (Linux/POSIX).

    `task_features` persiste varios datasets en paralelo (ProcessPoolExecutor),
    así que el manifest necesita un lock para no perder entradas.

    El fichero `.lock` NO se borra al terminar. Si el que lo creó lo unlinka
    justo después de soltar el flock, un proceso que ya estaba esperando se
    queda con un descriptor al inodo borrado y un tercero abre un inodo NUEVO:
    los dos dejan de excluirse y se pierden escrituras (el fallo original). Un
    `.lock` vacío que persiste es el precio de que el lock sea de verdad.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_suffix(path.suffix + ".lock")
    try:
        import fcntl
    except ImportError:
        # Windows / entornos sin fcntl: best-effort sin lock.
        _atomic_write_json(path, updater(_read_json(path)))
        return
    with open(lock_path, "a+") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        try:
            _atomic_write_json(path, updater(_read_json(path)))
        finally:
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def _liga_from_name(name: str) -> str:
    """Deriva la liga desde el nombre del dataset: matches_laliga_features -> laliga."""
    if name.startswith("matches_"):
        sector = name[len("metrics_"):]
        if sector.endswith("_features"):
            sector = sector[: -len("_features")]
        return sector
    return name


def record_dataset(
    name: str,
    path: str | Path,
    liga: str | None = None,
    source_flags: dict[str, Any] | None = None,
    rows: int | None = None,
    cols: int | None = None,
) -> dict[str, Any]:
    """Registra/actualiza la entrada de un dataset en reports/dataset_manifest.json.

    Computa el SHA256 del parquet (reutilizando `hash_dataset`) y hace upsert
    por nombre: las entradas de otros datasets no se tocan.

    Args:
        name:         Nombre del dataset sin extensión (p. ej. "matches_laliga").
        path:         Ruta del parquet generado.
        liga:         Liga asociada. Si no se pasa, se infiere del nombre.
        source_flags: Flags de fuente (p. ej. {"fdco": True, "understat_xg": ...}).
        rows/cols:    Dimensiones registradas para diagnóstico rápido.

    Returns:
        La entrada tal y como queda persistida en el manifest.
    """
    path = Path(path)
    try:
        from inversion.utils.paths import PROJECT_ROOT

        _rel = path.relative_to(PROJECT_ROOT)
        _path_str = str(_rel)
    except ValueError:
        _path_str = str(path)
    entry = {
        "name": name,
        "liga": liga or _liga_from_name(name),
        "path": _path_str,
        "sha256": hash_dataset(path),
        "generated_at": _now_iso(),
        "git_commit": get_git_commit(),
        "rows": rows,
        "cols": cols,
        "source_flags": source_flags or {},
    }

    def _updater(data: Any) -> dict[str, Any]:
        data = data if isinstance(data, dict) else {}
        datasets = data.get("datasets", {})
        if not isinstance(datasets, dict):
            datasets = {}
        datasets[name] = entry
        return {
            "generated_at": entry["generated_at"],
            "git_commit": entry["git_commit"],
            "datasets": datasets,
        }

    _locked_update(manifest_path(), _updater)
    return entry


def load_dataset_manifest() -> dict[str, Any]:
    """Carga reports/dataset_manifest.json (dict vacío si no existe)."""
    data = _read_json(manifest_path())
    return data if isinstance(data, dict) else {}


def dataset_hash_from_manifest(name: str) -> str:
    """Devuelve el sha256 registrado en el manifest para un dataset, o ""."""
    return cast(str, load_dataset_manifest().get("datasets", {}).get(name, {}).get("sha256", ""))


def log_ingestion_event(
    stage: str,
    sector: str,
    status: str = "error",
    error: str = "",
    detail: str = "",
) -> dict[str, Any]:
    """Añade un evento de ingesta a reports/ingestion_log.json.

    Se usa para persistir fallos de red y fuentes degradadas (p. ej. FDCO no
    disponible por temporada, Understat sin xG) además del log de consola.

    Args:
        stage:        Etapa de la ingesta (p. ej. "fdco_fetch", "understat_xg").
        sector:  Sector afectado.
        status:       "error" (aborta) o "warning" (continúa degradado).
        error:        Tipo/mensaje de la excepción.
        detail:       Contexto adicional (p. ej. temporada afectada).
    """
    event = {
        "timestamp": _now_iso(),
        "stage": stage,
        "sector": sector,
        "status": status,
        "error": error,
        "detail": detail,
        "git_commit": get_git_commit(),
    }

    def _updater(data: Any) -> dict[str, Any]:
        data = data if isinstance(data, dict) else {}
        events = data.get("events", [])
        if not isinstance(events, list):
            events = []
        events.append(event)
        return {"events": events}

    _locked_update(ingestion_log_path(), _updater)
    return event


def load_ingestion_log() -> list[dict[str, Any]]:
    """Carga la lista de eventos de ingesta (vacía si no existe)."""
    data = _read_json(ingestion_log_path())
    events = data.get("events", []) if isinstance(data, dict) else []
    return events if isinstance(events, list) else []


# ── Procedencia de artefactos ML ─────────────────────────────────────────────

_DIST_NAMES = {
    "numpy": "numpy",
    "pandas": "pandas",
    "scipy": "scipy",
    "sklearn": "scikit-learn",
    "lightgbm": "lightgbm",
    "xgboost": "xgboost",
    "joblib": "joblib",
}

_MAJOR_CHECK_KEYS = ("python", "numpy", "sklearn", "lightgbm", "xgboost")


def library_versions() -> dict[str, str]:
    """Versiones de las librerías relevantes; omite las que no están instaladas."""
    versions = {"python": platform.python_version()}
    for key, dist_name in _DIST_NAMES.items():
        try:
            versions[key] = importlib.metadata.version(dist_name)
        except importlib.metadata.PackageNotFoundError:
            continue
    return versions


def config_fingerprint(config: object) -> str:
    """SHA256 del JSON canónico de `config` (orden de claves estable)."""
    canonical = json.dumps(config, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_model_provenance(
    dataset_name: str | None,
    seed: int,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construye el bloque `provenance` que se guarda en el meta del modelo."""
    data_hash = dataset_hash_from_manifest(dataset_name) if dataset_name else ""
    return {
        "schema_version": PROVENANCE_SCHEMA_VERSION,
        "created_at": _now_iso(),
        "seed": seed,
        "git_commit": get_git_commit(),
        "dataset": dataset_name,
        "data_hash": data_hash,
        "config_hash": config_fingerprint(config or {}),
        "config": config or {},
        "versions": library_versions(),
    }


class IncompatibleArtifactError(RuntimeError):
    """El artefacto guardado no es compatible con el entorno/datos actuales."""


def _major(version: str) -> str:
    return str(version).split(".", 1)[0]


def check_model_compatibility(
    meta: dict[str, Any],
    current_data_hash: str | None = None,
) -> list[str]:
    """Lista de problemas de compatibilidad; vacía si el artefacto es aceptable.

    Los artefactos legacy (sin `provenance`) se aceptan. Los problemas duros
    (schema o major de librería) no llevan prefijo; el desajuste de datos es
    blando y lleva prefijo "data_hash:".
    """
    provenance = meta.get("provenance")
    if not isinstance(provenance, dict):
        return []

    problems: list[str] = []
    schema = provenance.get("schema_version")
    if schema != PROVENANCE_SCHEMA_VERSION:
        problems.append(
            f"schema_version: {schema!r} != {PROVENANCE_SCHEMA_VERSION}"
        )

    stored_versions = provenance.get("versions") or {}
    current_versions = library_versions()
    for key in _MAJOR_CHECK_KEYS:
        stored = stored_versions.get(key)
        current = current_versions.get(key)
        if stored and current and _major(stored) != _major(current):
            problems.append(f"library_major: {key} {stored} != {current}")

    if current_data_hash is not None:
        stored_hash = provenance.get("data_hash") or ""
        if current_data_hash != stored_hash:
            problems.append(
                f"data_hash: {current_data_hash} != {stored_hash}"
            )
    return problems


def assert_model_compatible(
    meta: dict[str, Any],
    name: str = "",
    current_data_hash: str | None = None,
) -> None:
    """Lanza `IncompatibleArtifactError` solo ante problemas duros."""
    problems = check_model_compatibility(meta, current_data_hash=current_data_hash)
    hard = [p for p in problems if not p.startswith("data_hash:")]
    soft = [p for p in problems if p.startswith("data_hash:")]
    logger = logging.getLogger(__name__)
    for problem in soft:
        logger.warning("Artefacto %s: %s", name or "<sin nombre>", problem)
    if hard:
        label = f" {name}" if name else ""
        raise IncompatibleArtifactError(
            f"Artefacto incompatible{label}: " + "; ".join(hard)
        )


__all__ = [
    "PROVENANCE_SCHEMA_VERSION",
    "IncompatibleArtifactError",
    "get_git_commit",
    "manifest_path",
    "ingestion_log_path",
    "record_dataset",
    "load_dataset_manifest",
    "dataset_hash_from_manifest",
    "log_ingestion_event",
    "load_ingestion_log",
    "library_versions",
    "config_fingerprint",
    "build_model_provenance",
    "check_model_compatibility",
    "assert_model_compatible",
]
