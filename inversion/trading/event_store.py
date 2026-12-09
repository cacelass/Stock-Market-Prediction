"""Versioned append-only event log for trading and research operations."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

from agents.redaction import MARCA, redactar

SCHEMA_VERSION = 1
GENESIS_HASH = "0" * 64
_SENSITIVE_KEY_PARTS = ("secret", "password", "passwd", "token", "credential", "authorization", "apikey", "accesskey", "privatekey")


class EventType(StrEnum):
    """Required lifecycle, market-data, modeling, risk, and execution events."""

    MARKET_DATA_RECEIVED = "MARKET_DATA_RECEIVED"
    DATA_VALIDATED = "DATA_VALIDATED"
    FEATURE_GENERATED = "FEATURE_GENERATED"
    MODEL_LOADED = "MODEL_LOADED"
    MODEL_PREDICTION = "MODEL_PREDICTION"
    UNCERTAINTY_ESTIMATED = "UNCERTAINTY_ESTIMATED"
    REGIME_CHANGED = "REGIME_CHANGED"
    ALPHA_SIGNAL_GENERATED = "ALPHA_SIGNAL_GENERATED"
    PORTFOLIO_OPTIMIZED = "PORTFOLIO_OPTIMIZED"
    RISK_CHECK_PASSED = "RISK_CHECK_PASSED"
    RISK_CHECK_REJECTED = "RISK_CHECK_REJECTED"
    TRADE_PROPOSED = "TRADE_PROPOSED"
    TRADE_APPROVED = "TRADE_APPROVED"
    TRADE_REJECTED = "TRADE_REJECTED"
    ORDER_SUBMITTED = "ORDER_SUBMITTED"
    ORDER_ACKNOWLEDGED = "ORDER_ACKNOWLEDGED"
    ORDER_PARTIALLY_FILLED = "ORDER_PARTIALLY_FILLED"
    ORDER_FILLED = "ORDER_FILLED"
    ORDER_CANCELLED = "ORDER_CANCELLED"
    POSITION_OPENED = "POSITION_OPENED"
    POSITION_UPDATED = "POSITION_UPDATED"
    POSITION_CLOSED = "POSITION_CLOSED"
    COST_RECORDED = "COST_RECORDED"
    PNL_RECONCILED = "PNL_RECONCILED"
    MODEL_DRIFT_DETECTED = "MODEL_DRIFT_DETECTED"
    STRATEGY_DISABLED = "STRATEGY_DISABLED"
    KILL_SWITCH_ACTIVATED = "KILL_SWITCH_ACTIVATED"


class Environment(StrEnum):
    """Execution environment to which an event belongs."""

    RESEARCH = "research"
    BACKTEST = "backtest"
    MONTE_CARLO = "monte_carlo"
    SANDBOX = "sandbox"
    PAPER = "paper"
    SHADOW = "shadow"
    LIVE = "live"


class EventValidationError(ValueError):
    """The event does not conform to the common event schema."""


class SequenceError(EventValidationError):
    """The supplied event sequence does not follow the stored history."""


class IntegrityError(ValueError):
    """The event log contains a malformed record or a broken hash chain."""


class AppendOnlyError(RuntimeError):
    """An operation attempted to modify existing event history."""


@dataclass(frozen=True)
class AuditEvent:
    """Common versioned schema used for new events and persisted records."""

    event_type: EventType | str
    environment: Environment | str
    operation_id: str
    correlation_id: str
    causation_id: str | None = None
    event_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    schema_version: int = SCHEMA_VERSION
    sequence_number: int | None = None
    strategy_id: str | None = None
    asset_id: str | None = None
    model_version: str | None = None
    snapshot_id: str | None = None
    config_hash: str | None = None
    payload: Mapping[str, Any] = field(default_factory=dict)
    previous_event_hash: str | None = None
    event_hash: str | None = None


def _redact_value(value: Any, key: str | None = None) -> Any:
    if key is not None:
        normalized_key = re.sub(r"[^a-z0-9]", "", key.lower())
        if any(part in normalized_key for part in _SENSITIVE_KEY_PARTS):
            return MARCA
    if isinstance(value, Mapping):
        if any(not isinstance(item_key, str) for item_key in value):
            raise EventValidationError("payload object keys must be strings")
        return {item_key: _redact_value(item, item_key) for item_key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_value(item) for item in value]
    if isinstance(value, str):
        return redactar(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    raise EventValidationError(f"unsupported payload value: {type(value).__name__}")


def _validate_event(event: AuditEvent) -> AuditEvent:
    if not isinstance(event.schema_version, int) or isinstance(event.schema_version, bool) or event.schema_version != SCHEMA_VERSION:
        raise EventValidationError(f"unsupported schema version: {event.schema_version!r}")
    try:
        event_type = EventType(event.event_type)
    except (ValueError, TypeError) as exc:
        raise EventValidationError(f"unsupported event type: {event.event_type!r}") from exc
    try:
        environment = Environment(event.environment)
    except (ValueError, TypeError) as exc:
        raise EventValidationError(f"unsupported environment: {event.environment!r}") from exc

    for field_name in ("event_id", "operation_id", "correlation_id"):
        value = getattr(event, field_name)
        if not isinstance(value, str) or not value.strip():
            raise EventValidationError(f"{field_name} must be a non-empty string")
    if event.causation_id is not None and (not isinstance(event.causation_id, str) or not event.causation_id.strip()):
        raise EventValidationError("causation_id must be a non-empty string when provided")
    if not isinstance(event.timestamp, datetime) or event.timestamp.tzinfo is None or event.timestamp.utcoffset() != timedelta(0):
        raise EventValidationError("timestamp must be timezone-aware UTC")
    if event.sequence_number is not None and (not isinstance(event.sequence_number, int) or isinstance(event.sequence_number, bool) or event.sequence_number < 1):
        raise SequenceError("sequence_number must be a positive integer")
    for field_name in ("strategy_id", "asset_id", "model_version", "snapshot_id", "config_hash"):
        value = getattr(event, field_name)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise EventValidationError(f"{field_name} must be a non-empty string when provided")
    if not isinstance(event.payload, Mapping):
        raise EventValidationError("payload must be an object")

    try:
        payload = _redact_value(event.payload)
        # Validate JSON shape and reject NaN/Infinity before any persistence.
        json.dumps(payload, allow_nan=False)
    except (TypeError, ValueError) as exc:
        if isinstance(exc, EventValidationError):
            raise
        raise EventValidationError("payload must contain finite JSON values") from exc
    return replace(event, event_type=event_type, environment=environment, timestamp=event.timestamp.astimezone(timezone.utc), payload=payload)


def _timestamp_text(timestamp: datetime) -> str:
    return timestamp.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _record(event: AuditEvent) -> dict[str, Any]:
    return {
        "schema_version": event.schema_version,
        "event_id": event.event_id,
        "event_type": str(event.event_type),
        "timestamp": _timestamp_text(event.timestamp),
        "sequence_number": event.sequence_number,
        "correlation_id": event.correlation_id,
        "causation_id": event.causation_id,
        "operation_id": event.operation_id,
        "environment": str(event.environment),
        "strategy_id": event.strategy_id,
        "asset_id": event.asset_id,
        "model_version": event.model_version,
        "snapshot_id": event.snapshot_id,
        "config_hash": event.config_hash,
        "payload": event.payload,
        "previous_event_hash": event.previous_event_hash,
        "event_hash": event.event_hash,
    }


def _canonical_json(value: Mapping[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def _event_hash(record: Mapping[str, Any]) -> str:
    hashable = {key: value for key, value in record.items() if key != "event_hash"}
    return hashlib.sha256(_canonical_json(hashable)).hexdigest()


def _event_from_record(record: Any) -> AuditEvent:
    if not isinstance(record, dict):
        raise IntegrityError("each event record must be a JSON object")
    try:
        timestamp = datetime.fromisoformat(record["timestamp"])
        event = AuditEvent(
            schema_version=record["schema_version"],
            event_id=record["event_id"],
            event_type=record["event_type"],
            timestamp=timestamp,
            sequence_number=record["sequence_number"],
            correlation_id=record["correlation_id"],
            causation_id=record["causation_id"],
            operation_id=record["operation_id"],
            environment=record["environment"],
            strategy_id=record["strategy_id"],
            asset_id=record["asset_id"],
            model_version=record["model_version"],
            snapshot_id=record["snapshot_id"],
            config_hash=record["config_hash"],
            payload=record["payload"],
            previous_event_hash=record["previous_event_hash"],
            event_hash=record["event_hash"],
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise IntegrityError("event record does not match the common schema") from exc
    normalized = _validate_event(event)
    if _record(normalized) != record:
        raise IntegrityError("event record is not in canonical schema form")
    return normalized


class EventStore:
    """File-backed JSONL event store with sequence and SHA-256 chain checks."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def append(self, event: AuditEvent) -> AuditEvent:
        """Validate, redact, hash, and append one event without altering history."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_APPEND, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            existing = self._read_descriptor(descriptor)
            validated = _validate_event(event)
            if any(stored.event_id == validated.event_id for stored in existing):
                raise EventValidationError(f"duplicate event_id: {validated.event_id}")
            if validated.causation_id is not None and not any(stored.event_id == validated.causation_id for stored in existing):
                raise EventValidationError(f"unknown causation_id: {validated.causation_id}")
            expected_sequence = len(existing) + 1
            if validated.sequence_number is not None and validated.sequence_number != expected_sequence:
                raise SequenceError(f"expected sequence_number {expected_sequence}, got {validated.sequence_number}")
            if validated.previous_event_hash is not None or validated.event_hash is not None:
                raise EventValidationError("hash fields are generated by the store and cannot be supplied")

            previous_hash = existing[-1].event_hash if existing else GENESIS_HASH
            stored = replace(validated, sequence_number=expected_sequence, previous_event_hash=previous_hash)
            stored = replace(stored, event_hash=_event_hash(_record(stored)))
            encoded = _canonical_json(_record(stored)) + b"\n"
            written = 0
            while written < len(encoded):
                written += os.write(descriptor, encoded[written:])
            os.fsync(descriptor)
            directory_descriptor = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_descriptor)
            finally:
                os.close(directory_descriptor)
            return stored
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            os.close(descriptor)

    def read_all(self) -> list[AuditEvent]:
        """Return the full validated event history in sequence order."""
        if not self.path.exists():
            return []
        descriptor = os.open(self.path, os.O_RDONLY)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_SH)
            return self._read_descriptor(descriptor)
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            os.close(descriptor)

    def for_operation(self, operation_id: str) -> list[AuditEvent]:
        """Return one operation's events by event timestamp, then append sequence."""
        if not operation_id:
            raise ValueError("operation_id must be non-empty")
        return sorted(
            (event for event in self.read_all() if event.operation_id == operation_id),
            key=lambda event: (event.timestamp, event.sequence_number or 0),
        )

    def causal_chain(self, event_id: str) -> list[AuditEvent]:
        """Return the event's causal tree from its root, ordered by sequence."""
        events = self.read_all()
        by_id = {event.event_id: event for event in events}
        if event_id not in by_id:
            raise KeyError(event_id)
        root = by_id[event_id]
        while root.causation_id is not None:
            root = by_id[root.causation_id]
        included = {root.event_id}
        changed = True
        while changed:
            changed = False
            for event in events:
                if event.causation_id in included and event.event_id not in included:
                    included.add(event.event_id)
                    changed = True
        return [event for event in events if event.event_id in included]

    def overwrite(self, event_id: str, event: AuditEvent) -> None:
        """Reject attempts to replace an event in append-only history."""
        raise AppendOnlyError(f"cannot overwrite event {event_id}")

    def delete(self, event_id: str) -> None:
        """Reject attempts to remove an event from append-only history."""
        raise AppendOnlyError(f"cannot delete event {event_id}")

    def _read_descriptor(self, descriptor: int) -> list[AuditEvent]:
        os.lseek(descriptor, 0, os.SEEK_SET)
        chunks: list[bytes] = []
        while chunk := os.read(descriptor, 65536):
            chunks.append(chunk)
        contents = b"".join(chunks)
        if not contents:
            return []
        try:
            text = contents.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise IntegrityError("event log is not valid UTF-8") from exc
        if not text.endswith("\n"):
            raise IntegrityError("event log ends with an incomplete record")

        events: list[AuditEvent] = []
        previous_hash = GENESIS_HASH
        for expected_sequence, line in enumerate(text.splitlines(), start=1):
            try:
                raw_record = json.loads(line)
                event = _event_from_record(raw_record)
            except (json.JSONDecodeError, EventValidationError) as exc:
                raise IntegrityError(f"invalid event record at sequence {expected_sequence}") from exc
            if event.sequence_number != expected_sequence:
                raise IntegrityError(f"inconsistent sequence_number at sequence {expected_sequence}")
            if event.previous_event_hash != previous_hash:
                raise IntegrityError(f"broken previous_event_hash at sequence {expected_sequence}")
            if event.event_hash != _event_hash(raw_record):
                raise IntegrityError(f"invalid event_hash at sequence {expected_sequence}")
            if any(stored.event_id == event.event_id for stored in events):
                raise IntegrityError(f"duplicate event_id at sequence {expected_sequence}")
            if event.causation_id is not None and not any(stored.event_id == event.causation_id for stored in events):
                raise IntegrityError(f"unknown causation_id at sequence {expected_sequence}")
            events.append(event)
            previous_hash = event.event_hash
        return events
