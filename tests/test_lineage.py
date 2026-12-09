"""Tests para data lineage y artifacts reproducibles (AUDIT-002)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from inversion.utils.lineage import (
    ExecutionRecord,
    LineageArtifact,
    LineageStore,
    LINEAGE_SCHEMA_VERSION,
)


@pytest.fixture
def store(tmp_path):
    return LineageStore(base_dir=tmp_path)


def test_register_artifact_creates_entry_with_hash(store, tmp_path):
    f = tmp_path / "data.csv"
    f.write_text("a,b\n1,2\n")
    art = store.register_artifact("dataset", "test_data", f, source_ref="raw")
    assert art.artifact_id
    assert art.sha256
    assert art.artifact_type == "dataset"
    assert art.name == "test_data"
    retrieved = store.get_artifact(art.artifact_id)
    assert retrieved is not None
    assert retrieved.sha256 == art.sha256


def test_verify_artifact_detects_tampering(store, tmp_path):
    f = tmp_path / "data.csv"
    f.write_text("a,b\n1,2\n")
    art = store.register_artifact("dataset", "test_data", f)
    ok, msg = store.verify_artifact(art.artifact_id)
    assert ok is True
    # Tamper
    f.write_text("a,b\n9,9\n")
    ok, msg = store.verify_artifact(art.artifact_id)
    assert ok is False
    assert "mismatch" in msg


def test_list_artifacts_filters_by_type(store, tmp_path):
    f = tmp_path / "data.csv"
    f.write_text("x")
    store.register_artifact("dataset", "d1", f)
    store.register_artifact("model", "m1", f)
    datasets = store.list_artifacts("dataset")
    assert len(datasets) == 1
    assert datasets[0].artifact_type == "dataset"
    all_arts = store.list_artifacts()
    assert len(all_arts) == 2


def test_register_execution_persists_metadata(store):
    rec = store.register_execution(
        model_name="rf",
        model_version="1.0",
        config={"n_estimators": 100},
        seed=42,
        simulation_params={"n_sims": 1000},
        data_cutoff="2024-01-01T00:00:00",
    )
    assert rec.execution_id
    assert rec.config_hash
    assert rec.seed == 42
    retrieved = store.get_execution(rec.execution_id)
    assert retrieved is not None
    assert retrieved.model_name == "rf"
    assert retrieved.config == {"n_estimators": 100}


def test_reproduce_verifies_artifacts(store, tmp_path):
    f = tmp_path / "data.csv"
    f.write_text("a,b\n1,2\n")
    art = store.register_artifact("dataset", "test_data", f)
    rec = store.register_execution(
        model_name="rf",
        artifact_ids=[art.artifact_id],
        data_cutoff="2024-01-01T00:00:00",
    )
    result = store.reproduce(rec.execution_id)
    assert result["reproducible"] is True
    assert art.artifact_id in result["verified_artifacts"]
    assert len(result["failed_artifacts"]) == 0


def test_reproduce_detects_tampered_artifact(store, tmp_path):
    f = tmp_path / "data.csv"
    f.write_text("a,b\n1,2\n")
    art = store.register_artifact("dataset", "test_data", f)
    rec = store.register_execution(
        model_name="rf",
        artifact_ids=[art.artifact_id],
    )
    # Tamper
    f.write_text("tampered")
    result = store.reproduce(rec.execution_id)
    assert result["reproducible"] is False
    assert len(result["failed_artifacts"]) == 1


def test_reproduce_unknown_execution(store):
    result = store.reproduce("nonexistent-id")
    assert result["reproducible"] is False
    assert "no encontrada" in result["error"]


def test_execution_record_config_hash_deterministic(store):
    r1 = store.register_execution(config={"a": 1, "b": 2})
    r2 = store.register_execution(config={"b": 2, "a": 1})
    # Config hash should be the same for same config (key order doesn't matter)
    assert r1.config_hash == r2.config_hash


def test_artifact_schema_version(store, tmp_path):
    f = tmp_path / "data.csv"
    f.write_text("x")
    art = store.register_artifact("dataset", "d1", f)
    assert art.schema_version == LINEAGE_SCHEMA_VERSION
    retrieved = store.get_artifact(art.artifact_id)
    assert retrieved.schema_version == LINEAGE_SCHEMA_VERSION


def test_list_executions(store):
    store.register_execution(model_name="m1")
    store.register_execution(model_name="m2")
    execs = store.list_executions()
    assert len(execs) == 2


def test_artifact_for_nonexistent_file(store):
    art = store.register_artifact("config", "cfg1", "/nonexistent/path.json")
    assert art.sha256  # should still have a hash
    ok, msg = store.verify_artifact(art.artifact_id)
    assert ok is False
