"""Tests para Experiment Registry (AUDIT-004)."""

from __future__ import annotations

import pytest

from inversion.research.audit_experiment_registry import (
    AuditExperimentRegistry,
    AuditExperiment,
    ExperimentStatus,
    EXPERIMENT_SCHEMA_VERSION,
)


@pytest.fixture
def registry(tmp_path):
    return AuditExperimentRegistry(base_dir=tmp_path)


def test_register_requires_hypothesis_id(registry):
    with pytest.raises(ValueError, match="hypothesis_id"):
        registry.register(AuditExperiment())


def test_register_persists_experiment(registry):
    exp = AuditExperiment(hypothesis_id="H1", data_hash="abc123", model_name="rf")
    registered = registry.register(exp)
    assert registered.experiment_id == exp.experiment_id
    retrieved = registry.get(exp.experiment_id)
    assert retrieved is not None
    assert retrieved.hypothesis_id == "H1"
    assert retrieved.data_hash == "abc123"


def test_immutable_no_duplicate(registry):
    exp = AuditExperiment(hypothesis_id="H1", data_hash="abc")
    registry.register(exp)
    with pytest.raises(ValueError, match="ya existe"):
        registry.register(exp)


def test_list_filters_by_status(registry):
    e1 = AuditExperiment(hypothesis_id="H1", data_hash="a", status="completed")
    e2 = AuditExperiment(hypothesis_id="H2", data_hash="b", status="failed")
    registry.register(e1)
    registry.register(e2)
    completed = registry.list_all(status="completed")
    assert len(completed) == 1
    all_exps = registry.list_all()
    assert len(all_exps) == 2


def test_compare_to_baselines(registry):
    exp = AuditExperiment(
        hypothesis_id="H1", data_hash="a",
        baselines={"buy_and_hold": 0.5, "cash_risk_free": 0.0},
    )
    comparisons = registry.compare_to_baselines(exp, candidate_metric=0.6)
    assert len(comparisons) == 2
    bh = [c for c in comparisons if c.baseline_name == "buy_and_hold"][0]
    assert bh.delta == pytest.approx(0.1)
    assert bh.improvement_pct == pytest.approx(20.0)


def test_verify_integrity(registry):
    exp = AuditExperiment(hypothesis_id="H1", data_hash="a")
    registry.register(exp)
    problems = registry.verify_integrity()
    assert problems == []


def test_standard_baselines(registry):
    baselines = registry.standard_baselines()
    assert "buy_and_hold" in baselines
    assert "cash_risk_free" in baselines
    assert len(baselines) == 5


def test_schema_version():
    assert EXPERIMENT_SCHEMA_VERSION == 1


def test_update_status_creates_new_record(registry):
    exp = AuditExperiment(hypothesis_id="H1", data_hash="a", status="running")
    registry.register(exp)
    new_exp = registry.update_status(exp.experiment_id, "completed")
    assert new_exp.experiment_id != exp.experiment_id
    assert new_exp.status == "completed"
    # Original unchanged
    orig = registry.get(exp.experiment_id)
    assert orig.status == "running"
