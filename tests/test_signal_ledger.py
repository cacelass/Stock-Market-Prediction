"""Tests del Signal Ledger forward (D11): cadena de hashes, append-only y pre-cierre."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from inversion.trading.signal_ledger import (
    GENESIS_HASH,
    RESOLUTION,
    SIGNAL,
    SignalLedger,
    compute_record_hash,
    is_pre_close,
)


def _append(ledger: SignalLedger, **overrides: Any):
    fields: dict[str, Any] = {
        "trade_date": "2026-06-01",
        "ticker": "AAPL",
        "probability": 0.62,
        "position_target": 0.25,
        "strategy": "top2_weekly",
        "model_hash": "model-abc123",
        "data_hash": "data-xyz789",
        "timestamp_utc": "2026-06-01T19:30:00+00:00",
    }
    fields.update(overrides)
    return ledger.append(**fields)


def _rewrite(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


@pytest.fixture
def ledger(tmp_path):
    return SignalLedger(tmp_path / "signal_ledger.jsonl")


# ── cadena válida ────────────────────────────────────────────────────────
def test_append_and_verify_valid_chain(ledger):
    first = _append(ledger)
    second = _append(ledger, ticker="MSFT", timestamp_utc="2026-06-01T19:31:00+00:00")
    third = _append(ledger, trade_date="2026-06-02", timestamp_utc="2026-06-02T19:30:00+00:00")

    assert first.prev_hash == GENESIS_HASH
    assert second.prev_hash == first.record_hash
    assert third.prev_hash == second.record_hash
    assert ledger.verify() == {"valid": True, "n_records": 3, "first_broken_index": None, "error": None}


def test_verify_missing_file_is_valid_and_empty(tmp_path):
    assert SignalLedger(tmp_path / "nope.jsonl").verify() == {
        "valid": True,
        "n_records": 0,
        "first_broken_index": None,
        "error": None,
    }


def test_records_are_persisted_as_canonical_jsonl(ledger):
    record = _append(ledger, meta={"z": 1, "a": 2})
    line = _lines(ledger.path)[0]
    assert line == json.dumps(json.loads(line), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert json.loads(line)["record_hash"] == record.record_hash
    assert json.loads(line)["record_type"] == SIGNAL


# ── manipulación ────────────────────────────────────────────────────────
def test_tampered_field_invalidates_at_index(ledger):
    for i in range(3):
        _append(ledger, ticker=f"T{i}", timestamp_utc=f"2026-06-01T19:3{i}:00+00:00")
    lines = _lines(ledger.path)
    record = json.loads(lines[1])
    record["probability"] = 0.99
    lines[1] = json.dumps(record, sort_keys=True)
    _rewrite(ledger.path, lines)

    report = ledger.verify()
    assert report["valid"] is False
    assert report["first_broken_index"] == 1
    assert report["n_records"] == 1
    assert "alterado" in report["error"]


def test_deleted_middle_line_invalidates_at_index(ledger):
    for i in range(3):
        _append(ledger, ticker=f"T{i}", timestamp_utc=f"2026-06-01T19:3{i}:00+00:00")
    lines = _lines(ledger.path)
    _rewrite(ledger.path, [lines[0], lines[2]])

    report = ledger.verify()
    assert report["valid"] is False
    assert report["first_broken_index"] == 1
    assert "cadena rota" in report["error"]


def test_reordered_lines_invalidate_at_index(ledger):
    for i in range(3):
        _append(ledger, ticker=f"T{i}", timestamp_utc=f"2026-06-01T19:3{i}:00+00:00")
    lines = _lines(ledger.path)
    lines[1], lines[2] = lines[2], lines[1]
    _rewrite(ledger.path, lines)

    report = ledger.verify()
    assert report["valid"] is False
    assert report["first_broken_index"] == 1


def test_append_refuses_corrupt_ledger(ledger):
    ledger.path.parent.mkdir(parents=True, exist_ok=True)
    ledger.path.write_text("no soy json\n", encoding="utf-8")
    with pytest.raises(ValueError, match="corrupta"):
        _append(ledger)


# ── reglas append-only ─────────────────────────────────────────────────
def test_duplicate_signal_refused_unless_forced(ledger):
    _append(ledger)
    with pytest.raises(ValueError, match="duplicado"):
        _append(ledger, timestamp_utc="2026-06-01T19:31:00+00:00")

    forced = _append(ledger, timestamp_utc="2026-06-01T19:32:00+00:00", force=True)
    assert forced.ticker == "AAPL"
    assert ledger.verify()["n_records"] == 2


def test_different_ticker_or_strategy_is_not_duplicate(ledger):
    _append(ledger)
    _append(ledger, ticker="MSFT", timestamp_utc="2026-06-01T19:31:00+00:00")
    _append(ledger, strategy="band", timestamp_utc="2026-06-01T19:32:00+00:00")
    assert ledger.verify()["n_records"] == 3


def test_past_trade_date_refused(ledger):
    _append(ledger, trade_date="2026-06-02", timestamp_utc="2026-06-02T19:30:00+00:00")
    with pytest.raises(ValueError, match="append-only"):
        _append(ledger, trade_date="2026-06-01", timestamp_utc="2026-06-01T19:30:00+00:00")


def test_earlier_timestamp_same_day_refused(ledger):
    _append(ledger, timestamp_utc="2026-06-01T19:31:00+00:00")
    with pytest.raises(ValueError, match="append-only"):
        _append(ledger, ticker="MSFT", timestamp_utc="2026-06-01T19:30:00+00:00")


# ── resoluciones ────────────────────────────────────────────────────────
def test_resolution_is_linked_and_chain_stays_valid(ledger):
    signal = _append(ledger)
    resolution = ledger.resolve(signal.record_hash, realized_return_5d=0.012, resolved_at="2026-06-08T20:00:00+00:00")

    assert resolution.record_type == RESOLUTION
    assert resolution.resolves == signal.record_hash
    assert resolution.realized_return_5d == pytest.approx(0.012)
    assert resolution.ticker == signal.ticker
    assert resolution.prev_hash == signal.record_hash

    report = ledger.verify()
    assert report["valid"] is True
    assert report["n_records"] == 2
    # La línea original no se reescribe.
    assert json.loads(_lines(ledger.path)[0])["record_hash"] == signal.record_hash


def test_resolution_unknown_key_refused(ledger):
    _append(ledger)
    with pytest.raises(ValueError, match="record_key"):
        ledger.resolve("f" * 64, realized_return_5d=0.01, resolved_at="2026-06-08T20:00:00+00:00")


def test_resolution_before_signal_refused(ledger):
    signal = _append(ledger, timestamp_utc="2026-06-01T19:30:00+00:00")
    with pytest.raises(ValueError, match="anterior"):
        ledger.resolve(signal.record_hash, realized_return_5d=0.01, resolved_at="2026-05-31T20:00:00+00:00")


# ── latest ──────────────────────────────────────────────────────────────
def test_latest_filters_by_ticker_and_limits(ledger):
    _append(ledger, ticker="AAPL", timestamp_utc="2026-06-01T19:30:00+00:00")
    _append(ledger, ticker="MSFT", timestamp_utc="2026-06-01T19:31:00+00:00")
    _append(ledger, ticker="AAPL", trade_date="2026-06-02", timestamp_utc="2026-06-02T19:30:00+00:00")

    aapl = ledger.latest(ticker="AAPL")
    assert [record.trade_date for record in aapl] == ["2026-06-02", "2026-06-01"]
    assert [record.ticker for record in ledger.latest(n=1)] == ["AAPL"]


def test_latest_excludes_resolutions(ledger):
    signal = _append(ledger)
    ledger.resolve(signal.record_hash, realized_return_5d=-0.02, resolved_at="2026-06-08T20:00:00+00:00")
    latest = ledger.latest()
    assert len(latest) == 1
    assert latest[0].record_type == SIGNAL


# ── hash canónico ──────────────────────────────────────────────────────
def test_canonical_hash_stable_across_dict_key_order(tmp_path):
    left = SignalLedger(tmp_path / "left.jsonl")
    right = SignalLedger(tmp_path / "right.jsonl")
    record_a = _append(left, meta={"b": 2, "a": 1})
    record_b = _append(right, meta={"a": 1, "b": 2})
    assert record_a.record_hash == record_b.record_hash
    assert compute_record_hash({"a": 1, "b": 2}) == compute_record_hash({"b": 2, "a": 1})


# ── pre-cierre ────────────────────────────────────────────────────────
def test_is_pre_close_159_before_1600_after():
    # 1 jun 2026 (lunes), EDT = UTC-4.
    assert is_pre_close("2026-06-01T19:59:00+00:00") is True
    assert is_pre_close("2026-06-01T20:00:00+00:00") is False  # 16:00 ET exactas
    assert is_pre_close("2026-06-01T20:01:00+00:00") is False


def test_is_pre_close_respects_dst():
    # EST (UTC-5): 15:59 ET = 20:59 UTC.
    assert is_pre_close("2026-03-06T20:59:00+00:00") is True
    assert is_pre_close("2026-03-06T21:01:00+00:00") is False
    # EDT (UTC-4, tras el cambio del 8 mar 2026): 15:59 ET = 19:59 UTC.
    assert is_pre_close("2026-03-10T19:59:00+00:00") is True
    assert is_pre_close("2026-03-10T20:01:00+00:00") is False


def test_is_pre_close_accepts_datetime_naive_as_utc():
    assert is_pre_close(datetime(2026, 6, 1, 19, 59)) is True
    assert is_pre_close(datetime(2026, 6, 1, 20, 1)) is False


def test_is_pre_close_custom_deadline():
    # Apertura 09:30 ET: 13:29 UTC (EDT) es antes, 13:30 UTC ya no.
    assert is_pre_close("2026-06-01T13:29:00+00:00", deadline="09:30") is True
    assert is_pre_close("2026-06-01T13:30:00+00:00", deadline="09:30") is False


def test_is_pre_close_rejects_bad_deadline():
    with pytest.raises(ValueError, match="deadline"):
        is_pre_close("2026-06-01T19:00:00+00:00", deadline="cierre")
