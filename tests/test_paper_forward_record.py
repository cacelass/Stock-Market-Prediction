"""Tests for scripts/paper_forward_record.py (daily forward paper-run signing).

Deterministic: synthetic interim CSVs + tiny fitted RF/scaler saved to the
tmp models dir (the autouse ``patch_paths`` fixture isolates every path), and
a fixed ``--now`` so the pre-close gate never depends on the wall clock.
"""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import paper_forward_record as pf  # noqa: E402

from inversion.features.build_features import add_derived_features  # noqa: E402
from inversion.models.train_model import available_feature_cols  # noqa: E402
from inversion.trading.signal_ledger import SignalLedger  # noqa: E402
from inversion.trading.topk_strategy import TopKAllocator  # noqa: E402

TICKERS = ["AAPL", "MSFT", "NVDA"]
PRE_CLOSE = "2026-06-01T15:00:00-04:00"  # Monday, EDT, before 16:00 ET
AFTER_CLOSE = "2026-06-01T17:00:00-04:00"  # same session, already closed


# ── synthetic artifacts ────────────────────────────────────────────────
def _interim_frame(seed: int = 0, n_rows: int = 260) -> pd.DataFrame:
    """OHLCV passed through the real feature builder: interim-shaped, not hand-made."""
    rng = np.random.default_rng(seed)
    close = 100 + np.cumsum(rng.normal(size=n_rows))
    ohlcv = pd.DataFrame(
        {
            "timestamp": pd.date_range("2025-05-01", periods=n_rows, freq="B"),
            "open": close + rng.normal(size=n_rows),
            "high": close + 1 + np.abs(rng.normal(size=n_rows)),
            "low": close - 1 - np.abs(rng.normal(size=n_rows)),
            "close": close,
            "volume": rng.integers(1_000_000, 5_000_000, size=n_rows).astype(float),
        }
    )
    return add_derived_features(ohlcv)


def _write_interim(interim_dir: Path, ticker: str) -> Path:
    path = interim_dir / f"features_{ticker}_ml_ready.csv"
    _interim_frame().to_csv(path, index=False)
    return path


def _fit_bundle() -> tuple[RandomForestClassifier, StandardScaler]:
    frame = _interim_frame()
    feature_cols = available_feature_cols(frame)
    rows = frame.dropna(subset=feature_cols)
    scaler = StandardScaler().fit(rows[feature_cols])
    labels = np.array([0, 1] * (len(rows) // 2) + [0] * (len(rows) % 2))
    model = RandomForestClassifier(n_estimators=8, max_depth=2, random_state=0)
    model.fit(scaler.transform(rows[feature_cols]), labels)
    return model, scaler


def _write_model(models_dir: Path, ticker: str) -> None:
    model, scaler = _fit_bundle()
    joblib.dump(model, models_dir / f"rf_{ticker}.pkl")
    joblib.dump(scaler, models_dir / f"scaler_{ticker}.pkl")


def _write_model_expecting_extra(models_dir: Path, ticker: str, extra: str = "sentiment_score") -> None:
    """Saved bundle trained with one more column than the interim data carries."""
    frame = _interim_frame()
    feature_cols = available_feature_cols(frame)
    rows = frame.dropna(subset=feature_cols).copy()
    rows[extra] = 0.0
    columns = [*feature_cols, extra]
    scaler = StandardScaler().fit(rows[columns])
    labels = np.array([0, 1] * (len(rows) // 2) + [0] * (len(rows) % 2))
    model = RandomForestClassifier(n_estimators=8, max_depth=2, random_state=0)
    model.fit(scaler.transform(rows[columns]), labels)
    joblib.dump(model, models_dir / f"rf_{ticker}.pkl")
    joblib.dump(scaler, models_dir / f"scaler_{ticker}.pkl")


@pytest.fixture
def prepared(patch_paths):
    """Interim data + saved model/scaler for every ticker in TICKERS."""
    interim_dir: Path = patch_paths["INTERIM_DATA_DIR"]
    models_dir: Path = patch_paths["MODELS_DIR"]
    for ticker in TICKERS:
        _write_interim(interim_dir, ticker)
        _write_model(models_dir, ticker)
    return interim_dir, models_dir


def _argv(ledger_path: Path, now: str, *extra: str) -> list[str]:
    return ["--tickers", *TICKERS, "--ledger", str(ledger_path), "--now", now, *extra]


# ── dry-run / append ──────────────────────────────────────────────────
def test_dry_run_computes_but_writes_nothing(prepared, tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    assert pf.main(_argv(ledger_path, PRE_CLOSE, "--dry-run")) == 0
    assert not ledger_path.exists()
    out = capsys.readouterr().out
    assert "dry-run" in out
    assert out.count("(dry-run)") == 2  # top-2 printed, nothing signed


def test_append_signs_top2_and_chain_verifies(prepared, tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    assert pf.main(_argv(ledger_path, PRE_CLOSE)) == 0

    ledger = SignalLedger(ledger_path)
    assert ledger.verify()["valid"] is True
    records = ledger.latest()
    assert len(records) == 2
    assert {record.strategy for record in records} == {"top2_weekly"}
    assert sum(record.position_target for record in records) == pytest.approx(1.0)
    assert all(record.position_target == pytest.approx(0.5) for record in records)
    assert {record.trade_date for record in records} == {"2026-06-01"}
    assert all(0.0 < record.probability < 1.0 for record in records)
    assert all(len(record.model_hash) == 64 and len(record.data_hash) == 64 for record in records)
    assert all(record.meta["k"] == 2 and record.meta["rebalance"] == "weekly" for record in records)
    assert all(record.meta["forced_after_close"] is False for record in records)
    assert "signed=2 duplicates=0" in capsys.readouterr().out


def test_record_hashes_bind_the_actual_artifacts(prepared, tmp_path):
    interim_dir, models_dir = prepared
    ledger_path = tmp_path / "ledger.jsonl"
    assert pf.main(_argv(ledger_path, PRE_CLOSE)) == 0

    for record in SignalLedger(ledger_path).latest():
        assert record.data_hash == pf.sha256_file(interim_dir / f"features_{record.ticker}_ml_ready.csv")
        assert record.model_hash == pf.sha256_files(models_dir / f"rf_{record.ticker}.pkl", models_dir / f"scaler_{record.ticker}.pkl")


# ── pre-close discipline ───────────────────────────────────────────────
def test_refuses_after_close_without_force(prepared, tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    assert pf.main(_argv(ledger_path, AFTER_CLOSE)) == 2
    assert not ledger_path.exists()
    assert "not pre-close, refusing to sign" in capsys.readouterr().out


def test_force_after_close_signs_next_session(prepared, tmp_path):
    ledger_path = tmp_path / "ledger.jsonl"
    assert pf.main(_argv(ledger_path, AFTER_CLOSE, "--force-after-close")) == 0
    records = SignalLedger(ledger_path).latest()
    assert len(records) == 2
    assert {record.trade_date for record in records} == {"2026-06-02"}
    assert all(record.meta["forced_after_close"] is True for record in records)


def test_weekend_targets_next_session(prepared, tmp_path):
    ledger_path = tmp_path / "ledger.jsonl"
    assert pf.main(_argv(ledger_path, "2026-06-06T10:00:00-04:00")) == 0  # Saturday
    assert {record.trade_date for record in SignalLedger(ledger_path).latest()} == {"2026-06-08"}


# ── idempotency / declared skips ───────────────────────────────────────
def test_rerun_same_day_is_idempotent(prepared, tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    assert pf.main(_argv(ledger_path, PRE_CLOSE)) == 0
    capsys.readouterr()

    assert pf.main(_argv(ledger_path, PRE_CLOSE)) == 0
    out = capsys.readouterr().out
    assert "signed=0 duplicates=2" in out
    assert SignalLedger(ledger_path).verify()["n_records"] == 2


def test_missing_model_is_skipped_and_declared(patch_paths, tmp_path, capsys):
    interim_dir: Path = patch_paths["INTERIM_DATA_DIR"]
    models_dir: Path = patch_paths["MODELS_DIR"]
    for ticker in ("AAPL", "MSFT"):
        _write_interim(interim_dir, ticker)
    _write_model(models_dir, "AAPL")  # MSFT has data but no saved model

    ledger_path = tmp_path / "ledger.jsonl"
    argv = ["--tickers", "AAPL", "MSFT", "--ledger", str(ledger_path), "--now", PRE_CLOSE]
    assert pf.main(argv) == 0
    out = capsys.readouterr().out
    assert "MSFT" in out
    assert "skipped:no_model" in out

    records = SignalLedger(ledger_path).latest()
    assert len(records) == 1
    assert records[0].ticker == "AAPL"
    assert records[0].position_target == pytest.approx(1.0)  # only one candidate left


def test_no_data_or_model_exits_nonzero(tmp_path, capsys):
    ledger_path = tmp_path / "ledger.jsonl"
    argv = ["--tickers", "AAPL", "--ledger", str(ledger_path), "--now", PRE_CLOSE]
    assert pf.main(argv) == 1
    assert not ledger_path.exists()
    out = capsys.readouterr().out
    assert "skipped:no_data" in out
    assert "nothing to sign" in out


def test_model_expecting_missing_features_is_skipped_and_declared(patch_paths, tmp_path, capsys):
    interim_dir: Path = patch_paths["INTERIM_DATA_DIR"]
    models_dir: Path = patch_paths["MODELS_DIR"]
    _write_interim(interim_dir, "AAPL")
    _write_model_expecting_extra(models_dir, "AAPL")

    ledger_path = tmp_path / "ledger.jsonl"
    argv = ["--tickers", "AAPL", "--ledger", str(ledger_path), "--now", PRE_CLOSE]
    assert pf.main(argv) == 1
    out = capsys.readouterr().out
    assert "skipped:missing_features" in out
    assert "sentiment_score" in out
    assert not ledger_path.exists()


# ── probabilities and allocation ──────────────────────────────────────
def test_predict_proba_series_is_the_model_output():
    frame = _interim_frame(seed=1)
    model, scaler = _fit_bundle()

    series = pf.predict_proba_series(frame, model, scaler)
    feature_cols = available_feature_cols(frame)
    rows = frame.dropna(subset=feature_cols).sort_values("timestamp")
    expected = model.predict_proba(scaler.transform(rows[feature_cols]))[:, 1]
    np.testing.assert_allclose(series.to_numpy(), expected)
    assert series.index.equals(pd.DatetimeIndex(rows["timestamp"]))


def _proba_frame(rows: list[list[float]]) -> pd.DataFrame:
    return pd.DataFrame(
        rows,
        columns=["AAPL", "MSFT", "NVDA"],
        index=pd.date_range("2026-05-01", periods=len(rows), freq="B"),
    )


def test_allocation_matches_topk_allocator():
    proba = _proba_frame(
        [
            [0.90, 0.50, 0.10],
            [0.10, 0.90, 0.20],
            [0.10, 0.90, 0.20],
            [0.10, 0.90, 0.20],
            [0.10, 0.90, 0.20],
            [0.20, 0.30, 0.95],
        ]
    )
    weights = pf.latest_target_weights(proba)
    pd.testing.assert_series_equal(weights, TopKAllocator(k=2, rebalance="weekly").weights(proba).iloc[-1])
    assert (weights > 0).sum() == 2
    assert weights.sum() == pytest.approx(1.0)
    assert set(weights[weights > 0].index) == {"MSFT", "NVDA"}  # row 5 is a rebalance

    # Rows 0-4 are one week: row 4 holds the selection made at row 0.
    held = pf.latest_target_weights(proba.iloc[:5])
    assert set(held[held > 0].index) == {"AAPL", "MSFT"}
    assert held.sum() == pytest.approx(1.0)
