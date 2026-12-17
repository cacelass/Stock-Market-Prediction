"""Tests for scripts/paper_forward_resolve.py (resolve matured forward paper signals).

Deterministic: real hash-chained ledgers on ``tmp_path`` and tiny
interim-shaped CSVs; no network, no models, fixed trade dates so the NYSE
horizon is reproducible.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import paper_forward_resolve as pfr  # noqa: E402

from inversion.trading.signal_ledger import SignalLedger  # noqa: E402
from inversion.trading.signal_tracking import SUMMARY_TICKER_ALL, tracking_summary  # noqa: E402

TRADE_DATE = "2026-06-01"  # Monday; 5 NYSE sessions later = 2026-06-08


# ── helpers ──────────────────────────────────────────────────────────
def _append(ledger: SignalLedger, ticker: str = "AAPL", timestamp: str = "2026-06-01T19:30:00+00:00"):
    return ledger.append(
        trade_date=TRADE_DATE,
        ticker=ticker,
        probability=0.6,
        position_target=0.5,
        strategy="top2_weekly",
        model_hash="model-abc123",
        data_hash="data-xyz789",
        timestamp_utc=timestamp,
    )


def _write_prices(prices_dir: Path, ticker: str, base: float = 100.0, step: float = 1.0, periods: int = 10) -> Path:
    """CSV con la forma del interim real (timestamp, close) y precios conocidos."""
    path = prices_dir / f"features_{ticker}_ml_ready.csv"
    frame = pd.DataFrame(
        {
            "timestamp": pd.bdate_range(TRADE_DATE, periods=periods),
            "close": [base + step * position for position in range(periods)],
        }
    )
    frame.to_csv(path, index=False)
    return path


def _resolutions(ledger_path: Path) -> list[dict]:
    lines = [json.loads(line) for line in ledger_path.read_text(encoding="utf-8").splitlines()]
    return [line for line in lines if line["record_type"] == "resolution"]


# ── resolución ───────────────────────────────────────────────────────
def test_run_resolve_resolves_matured_signals_and_is_idempotent(tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    ledger = SignalLedger(ledger_path)
    _append(ledger, "AAPL")
    _append(ledger, "MSFT", timestamp="2026-06-01T19:31:00+00:00")
    prices_dir = tmp_path / "interim"
    prices_dir.mkdir()
    _write_prices(prices_dir, "AAPL")
    _write_prices(prices_dir, "MSFT", base=200.0, step=2.0)

    assert pfr.run_resolve(ledger_path, prices_dir) == 0
    out = capsys.readouterr().out
    assert "resolved=2" in out
    assert "'valid': True" in out
    assert [entry["realized_return_5d"] for entry in _resolutions(ledger_path)] == [pytest.approx(0.05), pytest.approx(0.05)]
    assert tracking_summary(ledger).loc[SUMMARY_TICKER_ALL, "n_resolved"] == 2

    assert pfr.run_resolve(ledger_path, prices_dir) == 0
    assert "resolved=0" in capsys.readouterr().out
    assert ledger.verify()["n_records"] == 4  # 2 señales + 2 resoluciones; nada reescrito


def test_missing_ticker_is_skipped_and_declared(tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    ledger = SignalLedger(ledger_path)
    _append(ledger, "AAPL")
    _append(ledger, "TSLA", timestamp="2026-06-01T19:31:00+00:00")
    prices_dir = tmp_path / "interim"
    prices_dir.mkdir()
    _write_prices(prices_dir, "AAPL")

    assert pfr.run_resolve(ledger_path, prices_dir) == 0
    out = capsys.readouterr().out
    assert "TSLA" in out and "skipped:no_data" in out
    assert "resolved=1" in out
    summary = tracking_summary(ledger)
    assert summary.loc["TSLA", "n_unresolved"] == 1
    assert summary.loc["TSLA", "n_resolved"] == 0


def test_price_gap_leaves_signal_unresolved(tmp_path):
    ledger_path = tmp_path / "ledger.jsonl"
    ledger = SignalLedger(ledger_path)
    _append(ledger, "AAPL")
    prices_dir = tmp_path / "interim"
    prices_dir.mkdir()
    path = _write_prices(prices_dir, "AAPL")
    frame = pd.read_csv(path)
    frame[frame["timestamp"] != "2026-06-08"].to_csv(path, index=False)

    assert pfr.run_resolve(ledger_path, prices_dir) == 0
    assert _resolutions(ledger_path) == []
    assert tracking_summary(ledger).loc["AAPL", "n_unresolved"] == 1


# ── integridad / exit codes ──────────────────────────────────────────
def test_tampered_ledger_exits_2(tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    _append(SignalLedger(ledger_path), "AAPL")
    lines = ledger_path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[0])
    entry["probability"] = 0.99
    lines[0] = json.dumps(entry)
    ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    assert pfr.run_resolve(ledger_path, tmp_path) == 2
    assert "ledger inválido" in capsys.readouterr().out
    assert SignalLedger(ledger_path).verify()["valid"] is False


def test_missing_ledger_exits_1(tmp_path, capsys):
    assert pfr.run_resolve(tmp_path / "absent.jsonl", tmp_path) == 1
    assert "no encontrado" in capsys.readouterr().out


# ── carga de precios ────────────────────────────────────────────────
def test_load_prices_reads_close_series_and_declares_missing(tmp_path, capsys):
    _write_prices(tmp_path, "AAPL")
    prices = pfr.load_prices(tmp_path, ["AAPL", "ZZZZ"])

    assert list(prices) == ["AAPL"]
    assert prices["AAPL"].index[0] == pd.Timestamp(TRADE_DATE)
    assert prices["AAPL"].iloc[0] == pytest.approx(100.0)
    assert "ZZZZ" in capsys.readouterr().out


def test_load_prices_declares_csv_without_close(tmp_path, capsys):
    (tmp_path / "features_BAD_ml_ready.csv").write_text("timestamp,open\n2026-06-01,1\n", encoding="utf-8")
    assert pfr.load_prices(tmp_path, ["BAD"]) == {}
    assert "skipped:missing_columns" in capsys.readouterr().out


# ── resumen / puerta / benchmark ────────────────────────────────────
def test_summary_and_promotion_check_are_printed(tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    _append(SignalLedger(ledger_path), "AAPL")
    prices_dir = tmp_path / "interim"
    prices_dir.mkdir()
    _write_prices(prices_dir, "AAPL")

    assert pfr.run_resolve(ledger_path, prices_dir, summary=True, promotion=True) == 0
    out = capsys.readouterr().out
    assert "tracking summary" in out
    assert "promotion check" in out
    assert '"promotable": false' in out


def test_load_benchmark_returns_reads_return_column(tmp_path):
    path = tmp_path / "benchmark.csv"
    path.write_text("date,return\n2026-06-01,0.001\n2026-06-02,-0.002\n", encoding="utf-8")

    series = pfr.load_benchmark_returns(path)
    assert list(series) == [pytest.approx(0.001), pytest.approx(-0.002)]


def test_main_wires_benchmark_into_promotion_check(tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    _append(SignalLedger(ledger_path), "AAPL")
    prices_dir = tmp_path / "interim"
    prices_dir.mkdir()
    _write_prices(prices_dir, "AAPL")
    benchmark = tmp_path / "benchmark.csv"
    benchmark.write_text("date,return\n2026-06-01,0.001\n2026-06-02,-0.001\n", encoding="utf-8")

    argv = [
        "--ledger",
        str(ledger_path),
        "--prices-dir",
        str(prices_dir),
        "--promotion-check",
        "--benchmark-returns",
        str(benchmark),
    ]
    assert pfr.main(argv) == 0
    out = capsys.readouterr().out
    assert '"sharpe"' in out
    assert '"benchmark_sharpe"' in out


# ── Makefile ────────────────────────────────────────────────────────
def test_makefile_exposes_paper_targets():
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    for target in ("paper-run:", "paper-resolve:", "paper-cron:"):
        assert target in text
    phony = text.split("\n\n", 1)[0]
    for name in ("paper-run", "paper-resolve", "paper-cron"):
        assert name in phony
