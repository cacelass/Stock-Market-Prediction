"""Tests para Historical Replay (AUDIT-009)."""

from __future__ import annotations

import pytest

from inversion.trading.replay import (
    ReplayEngine,
    ReplaySession,
    REPLAY_SCHEMA_VERSION,
)


@pytest.fixture
def engine(tmp_path):
    return ReplayEngine(base_dir=tmp_path)


def test_create_session(engine):
    session = engine.create_session(
        execution_id="exec-1",
        data_cutoff="2024-01-01T00:00:00",
        model_name="rf",
        model_version="1.0",
        seed=42,
    )
    assert session.session_id
    assert session.data_cutoff == "2024-01-01T00:00:00"
    assert session.seed == 42


def test_run_replay_no_divergences(engine):
    session = engine.create_session(execution_id="exec-1")
    result = engine.run_replay(
        session.session_id,
        event_provider=lambda sid: ["e1", "e2", "e3"],
        replay_provider=lambda sid: ["e1", "e2", "e3"],
    )
    assert result.reproducible is True
    assert len(result.divergences) == 0


def test_run_replay_with_divergences(engine):
    session = engine.create_session(execution_id="exec-1")
    result = engine.run_replay(
        session.session_id,
        event_provider=lambda sid: ["e1", "e2", "e3"],
        replay_provider=lambda sid: ["e1", "e2_modified", "e3"],
    )
    assert result.reproducible is False
    assert len(result.divergences) == 1
    assert result.divergences[0]["index"] == 1


def test_verify_no_future_data(engine):
    assert engine.verify_no_future_data("2024-01-01", ["2023-12-01", "2023-12-15"]) is True
    assert engine.verify_no_future_data("2024-01-01", ["2023-12-01", "2024-02-01"]) is False


def test_list_sessions(engine):
    engine.create_session(execution_id="e1")
    engine.create_session(execution_id="e2")
    sessions = engine.list_sessions()
    assert len(sessions) == 2


def test_get_session(engine):
    session = engine.create_session(execution_id="e1")
    retrieved = engine.get_session(session.session_id)
    assert retrieved is not None
    assert retrieved.execution_id == "e1"


def test_replay_session_persisted(engine, tmp_path):
    session = engine.create_session(execution_id="e1")
    engine2 = ReplayEngine(base_dir=tmp_path)
    assert len(engine2.list_sessions()) == 1


def test_schema_version():
    assert REPLAY_SCHEMA_VERSION == 1
