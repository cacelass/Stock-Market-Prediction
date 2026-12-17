"""Sellado y lectura tolerante a corrupción de informes de producción.

Los informes de producción (`reports/signals_log.jsonl`,
`reports/drift_history*.json`) son evidencia de auditoría: una entrada no se
puede reescribir y una línea corrupta no debe tumbar la lectura del resto.
Este módulo concentra las tres garantías:

- ``schema_version`` en cada entrada nueva.
- ``checksum`` SHA256 del contenido canónico (JSON con claves ordenadas).
- append-only para JSONL y recuperación por backup para los historiales JSON,
  sin borrar nunca las entradas válidas.

Las entradas antiguas sin ``schema_version``/``checksum`` se aceptan como
legacy, para no invalidar el historial ya escrito.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CHECKSUM_FIELD = "checksum"
SCHEMA_FIELD = "schema_version"


def canonical_json(payload: Any) -> str:
    """JSON canónico: claves ordenadas y sin espacios innecesarios."""
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


def compute_checksum(payload: dict[str, Any]) -> str:
    """SHA256 del contenido canónico, excluyendo el propio checksum."""
    body = {k: v for k, v in payload.items() if k != CHECKSUM_FIELD}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def seal_entry(payload: dict[str, Any], *, schema_version: int) -> dict[str, Any]:
    """Devuelve una copia de `payload` con esquema y checksum."""
    sealed = {**payload, SCHEMA_FIELD: schema_version}
    sealed[CHECKSUM_FIELD] = compute_checksum(sealed)
    return sealed


def verify_entry(entry: Any, *, allow_legacy: bool = True) -> bool:
    """Valida esquema y checksum de una entrada.

    ``allow_legacy`` acepta entradas sin ninguno de los dos campos (historial
    anterior a esta feature). Si están a medias o el checksum no cuadra, la
    entrada se considera corrupta.
    """
    if not isinstance(entry, dict):
        return False
    has_schema = SCHEMA_FIELD in entry
    has_checksum = CHECKSUM_FIELD in entry
    if not has_schema and not has_checksum:
        return allow_legacy
    if not has_schema or not has_checksum:
        return False
    stored = entry.get(CHECKSUM_FIELD)
    if not isinstance(stored, str) or not stored:
        return False
    return stored == compute_checksum(entry)


def append_jsonl(path: str | Path, payload: dict[str, Any], *, schema_version: int) -> dict[str, Any]:
    """Añade una entrada sellada al final de un JSONL.

    Si el fichero termina a mitad de línea (corte durante una escritura
    anterior), se inserta el ``\\n`` que falta para que la nueva entrada no se
    pegue al JSON incompleto. La línea parcial queda como línea corrupta y el
    lector la saltará, pero no se reescribe el fichero.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sealed = seal_entry(payload, schema_version=schema_version)

    needs_newline = False
    if path.exists() and path.stat().st_size > 0:
        with path.open("rb") as f:
            f.seek(-1, os.SEEK_END)
            needs_newline = f.read(1) != b"\n"

    with path.open("a", encoding="utf-8") as f:
        if needs_newline:
            f.write("\n")
        f.write(canonical_json(sealed) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return sealed


def read_jsonl(path: str | Path, *, allow_legacy: bool = True) -> list[dict[str, Any]]:
    """Lee las entradas válidas de un JSONL; ignora líneas corruptas."""
    path = Path(path)
    if not path.exists():
        return []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        logger.warning("No se pudo leer %s: %s", path, e)
        return []

    entries: list[dict[str, Any]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            logger.warning("Línea corrupta en %s:%d — ignorada", path, lineno)
            continue
        if not verify_entry(entry, allow_legacy=allow_legacy):
            logger.warning("Checksum inválido en %s:%d — entrada ignorada", path, lineno)
            continue
        entries.append(entry)
    return entries


def backup_corrupt_file(path: str | Path, *, move: bool) -> Path:
    """Guarda una copia del fichero corrupto junto a él.

    ``move=True`` lo renombra (el historial se reinicia); ``move=False`` deja
    el original intacto y guarda una copia de las entradas corruptas.
    """
    path = Path(path)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = path.with_name(f"{path.name}.corrupt-{stamp}")
    try:
        if move:
            path.replace(backup)
        else:
            backup.write_bytes(path.read_bytes())
    except OSError as e:
        logger.warning("No se pudo respaldar %s: %s", path, e)
        return backup
    logger.warning("Informe corrupto respaldado en %s", backup)
    return backup


def read_json_history(path: str | Path, *, allow_legacy: bool = True) -> list[dict[str, Any]]:
    """Lee un historial JSON (lista) saltando entradas corruptas.

    - Fichero ilegible o que no es una lista: se renombra a
      ``<nombre>.corrupt-<timestamp>`` y se devuelve una lista vacía.
    - Entradas con checksum inválido: se saltan y se guarda una copia del
      fichero original; las válidas se conservan.
    """
    path = Path(path)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        backup_corrupt_file(path, move=True)
        return []
    if not isinstance(data, list):
        backup_corrupt_file(path, move=True)
        return []

    valid = [entry for entry in data if verify_entry(entry, allow_legacy=allow_legacy)]
    if len(valid) != len(data):
        logger.warning("%s: %d entradas corruptas ignoradas de %d", path, len(data) - len(valid), len(data))
        backup_corrupt_file(path, move=False)
    return valid


def write_json_history(path: str | Path, entries: list[dict[str, Any]]) -> None:
    """Publica un historial JSON de forma atómica (tmp + ``os.replace``)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        tmp.write_text(
            json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


__all__ = [
    "CHECKSUM_FIELD",
    "SCHEMA_FIELD",
    "append_jsonl",
    "backup_corrupt_file",
    "canonical_json",
    "compute_checksum",
    "read_json_history",
    "read_jsonl",
    "seal_entry",
    "verify_entry",
    "write_json_history",
]
