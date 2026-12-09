from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

import pytest

from inversion.trading.event_store import (
    AppendOnlyError,
    AuditEvent,
    Environment,
    EventStore,
    EventType,
    EventValidationError,
    IntegrityError,
    SequenceError,
)


def _event(
    *,
    event_type: EventType | str = EventType.ALPHA_SIGNAL_GENERATED,
    operation_id: str = "operation-1",
    correlation_id: str = "correlation-1",
    causation_id: str | None = None,
    **kwargs,
) -> AuditEvent:
    return AuditEvent(
        event_type=event_type,
        environment=Environment.PAPER,
        operation_id=operation_id,
        correlation_id=correlation_id,
        causation_id=causation_id,
        **kwargs,
    )


def test_append_versions_hashes_and_persists_required_references(tmp_path):
    store = EventStore(tmp_path / "events.jsonl")
    event = _event(
        timestamp=datetime(2026, 12, 8, 12, 30, tzinfo=timezone.utc),
        strategy_id="strategy-1",
        asset_id="AAPL",
        model_version="model-v2",
        snapshot_id="snapshot-1",
        config_hash="config-sha",
        payload={"signal": "buy"},
    )

    persisted = store.append(event)

    assert persisted.schema_version == 1
    assert persisted.sequence_number == 1
    assert persisted.event_id == event.event_id
    assert persisted.timestamp.utcoffset() == timedelta(0)
    assert persisted.previous_event_hash == "0" * 64
    assert persisted.event_hash is not None
    assert len(persisted.event_hash) == 64
    assert persisted.strategy_id == "strategy-1"
    assert persisted.asset_id == "AAPL"
    assert persisted.model_version == "model-v2"
    assert persisted.snapshot_id == "snapshot-1"
    assert persisted.config_hash == "config-sha"

    raw_record = json.loads((tmp_path / "events.jsonl").read_text().splitlines()[0])
    canonical = json.dumps(
        {key: value for key, value in raw_record.items() if key != "event_hash"},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    assert persisted.event_hash == hashlib.sha256(canonical).hexdigest()


def test_query_by_operation_is_chronological_and_causal_chain_reconstructs_events(tmp_path):
    store = EventStore(tmp_path / "events.jsonl")
    first = store.append(
        _event(
            event_type=EventType.MARKET_DATA_RECEIVED,
            timestamp=datetime(2026, 12, 8, 12, 1, tzinfo=timezone.utc),
        )
    )
    child = store.append(
        _event(
            event_type=EventType.ALPHA_SIGNAL_GENERATED,
            causation_id=first.event_id,
            timestamp=datetime(2026, 12, 8, 12, 2, tzinfo=timezone.utc),
        )
    )
    final = store.append(
        _event(
            event_type=EventType.ORDER_SUBMITTED,
            causation_id=child.event_id,
            timestamp=datetime(2026, 12, 8, 12, 3, tzinfo=timezone.utc),
        )
    )
    store.append(_event(operation_id="operation-2"))

    assert [event.sequence_number for event in store.for_operation("operation-1")] == [1, 2, 3]
    assert [event.event_id for event in store.causal_chain(final.event_id)] == [
        first.event_id,
        child.event_id,
        final.event_id,
    ]


def test_appends_monotonic_sequence_and_chained_hashes(tmp_path):
    store = EventStore(tmp_path / "events.jsonl")

    first = store.append(_event())
    second = store.append(_event(event_type=EventType.TRADE_PROPOSED, causation_id=first.event_id))

    assert first.sequence_number is not None
    assert second.sequence_number == first.sequence_number + 1
    assert second.previous_event_hash == first.event_hash
    assert store.read_all() == [first, second]


def test_rejects_unknown_event_invalid_timestamp_and_unknown_cause(tmp_path):
    store = EventStore(tmp_path / "events.jsonl")

    with pytest.raises(EventValidationError):
        store.append(_event(event_type="not-an-event"))
    with pytest.raises(EventValidationError):
        store.append(_event(schema_version=2))
    with pytest.raises(EventValidationError):
        store.append(_event(timestamp=datetime(2026, 12, 8, 12, 0)))
    with pytest.raises(EventValidationError):
        store.append(_event(causation_id="missing-event"))
    assert store.read_all() == []


def test_rejects_duplicate_ids_and_inconsistent_sequence(tmp_path):
    store = EventStore(tmp_path / "events.jsonl")
    first = store.append(_event())

    with pytest.raises(EventValidationError):
        store.append(_event(event_id=first.event_id))
    with pytest.raises(SequenceError):
        store.append(_event(sequence_number=4))
    assert len(store.read_all()) == 1


def test_redacts_secrets_recursively_before_persistence(tmp_path):
    store = EventStore(tmp_path / "events.jsonl")
    event = _event(
        payload={
            "auth": {
                "password": "short",
                "api_key": "safe-to-mask",
                "apiKey": "camel-case-secret-123",
                "clientSecret": "client-secret-456",
                "access-key": "access-secret-789",
            },
            "message": "API_KEY=abcdef123456",
        }
    )

    persisted = store.append(event)
    content = (tmp_path / "events.jsonl").read_text()

    assert persisted.payload == {
        "auth": {
            "password": "[REDACTADO]",
            "api_key": "[REDACTADO]",
            "apiKey": "[REDACTADO]",
            "clientSecret": "[REDACTADO]",
            "access-key": "[REDACTADO]",
        },
        "message": "API_KEY=[REDACTADO]",
    }
    assert "short" not in content
    assert "safe-to-mask" not in content
    assert "camel-case-secret-123" not in content
    assert "client-secret-456" not in content
    assert "access-secret-789" not in content
    assert "abcdef123456" not in content


def test_rejects_overwrite_and_delete_without_changing_history(tmp_path):
    store = EventStore(tmp_path / "events.jsonl")
    event = store.append(_event())
    before = (tmp_path / "events.jsonl").read_bytes()

    with pytest.raises(AppendOnlyError):
        store.overwrite(event.event_id, _event())
    with pytest.raises(AppendOnlyError):
        store.delete(event.event_id)
    assert (tmp_path / "events.jsonl").read_bytes() == before


def test_operation_query_sorts_late_arriving_events_by_timestamp(tmp_path):
    store = EventStore(tmp_path / "events.jsonl")
    jan_2 = store.append(_event(event_type=EventType.MARKET_DATA_RECEIVED, timestamp=datetime(2026, 1, 2, tzinfo=timezone.utc)))
    jan_1_late = store.append(_event(event_type=EventType.DATA_VALIDATED, timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc)))

    events = store.for_operation("operation-1")

    assert [event.event_id for event in events] == [jan_1_late.event_id, jan_2.event_id]
    assert [event.sequence_number for event in store.read_all()] == [1, 2]


def test_append_fsyncs_event_before_return(tmp_path, monkeypatch):
    store = EventStore(tmp_path / "events.jsonl")
    fsynced_descriptors: list[int] = []
    monkeypatch.setattr("inversion.trading.event_store.os.fsync", fsynced_descriptors.append)

    event = store.append(_event())

    assert event.sequence_number == 1
    assert len(fsynced_descriptors) == 2  # event contents and containing directory


def test_event_type_catalog_matches_required_names():
    assert {event_type.value for event_type in EventType} == {
        "MARKET_DATA_RECEIVED",
        "DATA_VALIDATED",
        "FEATURE_GENERATED",
        "MODEL_LOADED",
        "MODEL_PREDICTION",
        "UNCERTAINTY_ESTIMATED",
        "REGIME_CHANGED",
        "ALPHA_SIGNAL_GENERATED",
        "PORTFOLIO_OPTIMIZED",
        "RISK_CHECK_PASSED",
        "RISK_CHECK_REJECTED",
        "TRADE_PROPOSED",
        "TRADE_APPROVED",
        "TRADE_REJECTED",
        "ORDER_SUBMITTED",
        "ORDER_ACKNOWLEDGED",
        "ORDER_PARTIALLY_FILLED",
        "ORDER_FILLED",
        "ORDER_CANCELLED",
        "POSITION_OPENED",
        "POSITION_UPDATED",
        "POSITION_CLOSED",
        "COST_RECORDED",
        "PNL_RECONCILED",
        "MODEL_DRIFT_DETECTED",
        "STRATEGY_DISABLED",
        "KILL_SWITCH_ACTIVATED",
    }


def test_detects_tampered_history_before_query_or_append(tmp_path):
    path = tmp_path / "events.jsonl"
    store = EventStore(path)
    store.append(_event())
    raw_event = json.loads(path.read_text())
    raw_event["payload"] = {"signal": "sell"}
    path.write_text(json.dumps(raw_event) + "\n")

    with pytest.raises(IntegrityError):
        store.read_all()
    with pytest.raises(IntegrityError):
        store.append(_event(event_type=EventType.TRADE_PROPOSED))


def test_rejects_non_json_payload(tmp_path):
    store = EventStore(tmp_path / "events.jsonl")

    with pytest.raises(EventValidationError):
        store.append(_event(payload={"not_json": object()}))
