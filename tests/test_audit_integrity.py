"""Tests para Audit Integrity (AUDIT-007)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from inversion.trading.audit_integrity import (
    RBACManager,
    BackupManager,
    SecretScanner,
    Role,
    Permission,
    AUDIT_INTEGRITY_SCHEMA_VERSION,
)


@pytest.fixture
def rbac():
    return RBACManager()


def test_rbac_viewer_cannot_write(rbac):
    assert rbac.has_permission(Role.VIEWER, Permission.WRITE_EVENTS) is False
    assert rbac.has_permission(Role.VIEWER, Permission.READ_EVENTS) is True


def test_rbac_admin_can_do_everything(rbac):
    for perm in Permission:
        assert rbac.has_permission(Role.ADMIN, perm) is True


def test_rbac_auditor_can_backup(rbac):
    assert rbac.has_permission(Role.AUDITOR, Permission.BACKUP_RESTORE) is True
    assert rbac.has_permission(Role.AUDITOR, Permission.WRITE_EVENTS) is False


def test_rbac_check_access_logs(rbac):
    granted = rbac.check_access("user1", Role.VIEWER, Permission.READ_EVENTS, "events")
    assert granted is True
    denied = rbac.check_access("user1", Role.VIEWER, Permission.WRITE_EVENTS, "events")
    assert denied is False
    log = rbac.get_access_log()
    assert len(log) == 2


def test_backup_create_and_restore(tmp_path):
    bm = BackupManager(base_dir=tmp_path)
    source = tmp_path / "data.json"
    source.write_text('{"key": "value"}')
    backup = bm.create_backup(source)
    assert backup.sha256
    assert backup.size_bytes > 0
    # Tamper original
    source.write_text('{"key": "tampered"}')
    # Restore
    ok = bm.restore(backup)
    assert ok is True
    assert source.read_text() == '{"key": "value"}'


def test_backup_restore_verifies_hash(tmp_path):
    bm = BackupManager(base_dir=tmp_path)
    source = tmp_path / "data.json"
    source.write_text('{"key": "value"}')
    backup = bm.create_backup(source)
    # Tamper backup
    bp = Path(backup.backup_path)
    bp.write_text('{"key": "tampered"}')
    ok = bm.restore(backup)
    assert ok is False


def test_secret_scanner_detects_password():
    found = SecretScanner.scan_text("password=secret123")
    assert "password" in found


def test_secret_scanner_scan_dict():
    data = {"username": "admin", "password": "secret", "api_key": "12345"}
    found = SecretScanner.scan_dict(data)
    assert "password" in found
    assert "api_key" in found


def test_secret_scanner_redact():
    data = {"username": "admin", "password": "secret", "nested": {"token": "abc"}}
    redacted = SecretScanner.redact_dict(data)
    assert redacted["password"] == "[REDACTED]"
    assert redacted["nested"]["token"] == "[REDACTED]"
    assert redacted["username"] == "admin"


def test_secret_scanner_no_false_positives():
    data = {"name": "test", "value": 42}
    found = SecretScanner.scan_dict(data)
    assert found == []


def test_schema_version():
    assert AUDIT_INTEGRITY_SCHEMA_VERSION == 1
