"""Tests del pipeline forward señal→resolución (signal_tracking).

Deterministas: ledger real sobre ``tmp_path``, precios sintéticos y resúmenes
fabricados a mano para probar la lógica de la puerta sin reclamar rendimiento
real alguno.
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import pytest

from inversion.trading.signal_ledger import SignalLedger
from inversion.trading.signal_tracking import (
    SUMMARY_TICKER_ALL,
    promotion_check,
    resolve_pending,
    tracking_summary,
)

TRADING_TICKERS = ("AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NVDA")


def _ledger(tmp_path) -> SignalLedger:
    return SignalLedger(tmp_path / "signal_ledger.jsonl")


def _append(
    ledger: SignalLedger,
    *,
    trade_date: str,
    ticker: str = "AAPL",
    probability: float = 0.6,
    position_target: float = 0.2,
    strategy: str = "top2_weekly",
    timestamp: str | None = None,
):
    return ledger.append(
        trade_date=trade_date,
        ticker=ticker,
        probability=probability,
        position_target=position_target,
        strategy=strategy,
        model_hash="model-abc123",
        data_hash="data-xyz789",
        timestamp_utc=timestamp or f"{trade_date}T19:30:00+00:00",
    )


def _series(start: str = "2026-06-01", periods: int = 20, base: float = 100.0, step: float = 1.0) -> pd.Series:
    index = pd.bdate_range(start, periods=periods)
    return pd.Series([base + step * position for position in range(periods)], index=index)


def _ledger_lines(ledger: SignalLedger) -> list[dict[str, Any]]:
    return [json.loads(line) for line in ledger.path.read_text(encoding="utf-8").splitlines()]


# ── resolve_pending ───────────────────────────────────────────────────
def test_resolve_pending_resolves_exactly_horizon_and_is_idempotent(tmp_path):
    ledger = _ledger(tmp_path)
    aapl = _series()  # 1 jun = 100, 8 jun = 105, 9 jun = 106
    msft = _series(base=200.0, step=2.0)
    first = _append(ledger, trade_date="2026-06-01", ticker="AAPL", timestamp="2026-06-01T19:30:00+00:00")
    second = _append(ledger, trade_date="2026-06-01", ticker="MSFT", timestamp="2026-06-01T19:31:00+00:00")
    third = _append(ledger, trade_date="2026-06-02", ticker="AAPL", strategy="band", timestamp="2026-06-02T19:30:00+00:00")

    resolved = resolve_pending(ledger, {"AAPL": aapl, "MSFT": msft})

    assert resolved == [first.record_hash, second.record_hash, third.record_hash]
    resolutions = [line for line in _ledger_lines(ledger) if line["record_type"] == "resolution"]
    assert [line["resolves"] for line in resolutions] == resolved
    assert resolutions[0]["realized_return_5d"] == pytest.approx(105.0 / 100.0 - 1.0)
    assert resolutions[1]["realized_return_5d"] == pytest.approx(210.0 / 200.0 - 1.0)
    assert resolutions[2]["realized_return_5d"] == pytest.approx(106.0 / 101.0 - 1.0)
    assert ledger.verify()["valid"] is True

    assert resolve_pending(ledger, {"AAPL": aapl, "MSFT": msft}) == []
    assert ledger.verify()["n_records"] == 6


def test_resolve_pending_leaves_price_gap_unresolved_until_price_exists(tmp_path):
    ledger = _ledger(tmp_path)
    _append(ledger, trade_date="2026-06-01")
    gapped = _series().drop(pd.Timestamp("2026-06-08"))

    assert resolve_pending(ledger, {"AAPL": gapped}) == []
    summary = tracking_summary(ledger)
    assert summary.loc["AAPL", "n_unresolved"] == 1
    assert summary.loc["AAPL", "n_resolved"] == 0

    assert len(resolve_pending(ledger, {"AAPL": _series()})) == 1
    assert tracking_summary(ledger).loc["AAPL", "n_resolved"] == 1


def test_resolve_pending_accepts_wide_dataframe(tmp_path):
    ledger = _ledger(tmp_path)
    _append(ledger, trade_date="2026-06-01", ticker="AAPL")
    _append(ledger, trade_date="2026-06-01", ticker="MSFT", timestamp="2026-06-01T19:31:00+00:00")
    frame = pd.DataFrame({"AAPL": _series(), "MSFT": _series(base=50.0)})

    assert len(resolve_pending(ledger, frame)) == 2


def test_resolve_pending_skips_already_resolved_signal(tmp_path):
    ledger = _ledger(tmp_path)
    signal = _append(ledger, trade_date="2026-06-01")
    ledger.resolve(signal.record_hash, realized_return_5d=0.01, resolved_at="2026-06-08T22:00:00+00:00")

    assert resolve_pending(ledger, {"AAPL": _series()}) == []
    assert ledger.verify()["n_records"] == 2


# ── tracking_summary ─────────────────────────────────────────────────
def _resolved_ledger(tmp_path) -> SignalLedger:
    """4 señales AAPL resueltas + 1 MSFT resuelta (probabilidades y netos conocidos)."""
    ledger = _ledger(tmp_path)
    outcomes = [
        (0.8, 0.02, 0.1, "2026-06-08T22:00:00+00:00"),
        (0.6, 0.001, 0.2, "2026-06-09T22:00:00+00:00"),
        (0.4, -0.01, 0.3, "2026-06-10T22:00:00+00:00"),
        (0.9, 0.05, 0.4, "2026-06-11T22:00:00+00:00"),
    ]
    # Primero todas las señales: el ledger es append-only y una resolución no
    # puede ir seguida de una señal con fecha anterior.
    signals = [
        _append(
            ledger,
            trade_date="2026-06-01",
            probability=probability,
            position_target=position,
            strategy=f"s{index}",
            timestamp=f"2026-06-01T19:3{index}:00+00:00",
        )
        for index, (probability, _, position, _) in enumerate(outcomes)
    ]
    msft = _append(ledger, trade_date="2026-06-02", ticker="MSFT", probability=0.5, position_target=0.5, timestamp="2026-06-02T19:30:00+00:00")
    for signal, (_, realized, _, resolved_at) in zip(signals, outcomes):
        ledger.resolve(signal.record_hash, realized_return_5d=realized, resolved_at=resolved_at)
    ledger.resolve(msft.record_hash, realized_return_5d=-0.02, resolved_at="2026-06-12T22:00:00+00:00")
    return ledger


def test_tracking_summary_hand_computed_metrics(tmp_path):
    summary = tracking_summary(_resolved_ledger(tmp_path))
    row = summary.loc["AAPL"]

    assert row["n_signals"] == 4
    assert row["n_resolved"] == 4
    assert row["n_unresolved"] == 0
    # netos: +0.017, -0.002, -0.013, +0.047 → 2 hits de 4
    assert row["hit_rate"] == pytest.approx(0.5)
    assert row["mean_net_return"] == pytest.approx(0.01225)
    assert row["median_net_return"] == pytest.approx(0.0075)
    assert row["brier_score"] == pytest.approx(0.1425)
    assert row["mean_position_target"] == pytest.approx(0.25)

    pooled = summary.loc[SUMMARY_TICKER_ALL]
    assert pooled["n_signals"] == 5
    assert pooled["n_resolved"] == 5
    assert pooled["hit_rate"] == pytest.approx(0.4)
    assert pooled["mean_net_return"] == pytest.approx(0.0052)


def test_tracking_summary_calibration_bins(tmp_path):
    row = tracking_summary(_resolved_ledger(tmp_path)).loc["AAPL"]
    bins = {(entry["bin_low"], entry["bin_high"]): entry for entry in row["calibration_bins"]}

    assert len(bins) == 5
    assert bins[(0.2, 0.4)]["n"] == 0
    assert bins[(0.4, 0.6)]["n"] == 1
    assert bins[(0.4, 0.6)]["hit_rate"] == pytest.approx(0.0)
    assert bins[(0.6, 0.8)]["n"] == 1
    assert bins[(0.8, 1.0)]["n"] == 2
    assert bins[(0.8, 1.0)]["mean_probability"] == pytest.approx(0.85)
    assert bins[(0.8, 1.0)]["hit_rate"] == pytest.approx(1.0)


def test_tracking_summary_counts_unresolved_separately(tmp_path):
    ledger = _ledger(tmp_path)
    signal = _append(ledger, trade_date="2026-06-01")
    _append(ledger, trade_date="2026-06-02", strategy="band", timestamp="2026-06-02T19:30:00+00:00")
    ledger.resolve(signal.record_hash, realized_return_5d=0.01, resolved_at="2026-06-08T22:00:00+00:00")

    row = tracking_summary(ledger).loc["AAPL"]
    assert row["n_signals"] == 2
    assert row["n_resolved"] == 1
    assert row["n_unresolved"] == 1


# ── promotion_check: resúmenes fabricados (sin rendimiento real) ─────
def _summary_row(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "n_signals": 700,
        "n_resolved": 600,
        "n_unresolved": 100,
        "hit_rate": 0.55,
        "mean_net_return": 0.01,
        "median_net_return": 0.01,
        "std_net_return": 0.05,
        "brier_score": 0.2,
        "auc": 0.65,
        "mean_position_target": 0.2,
        "first_resolved": pd.Timestamp("2026-01-05"),
        "last_resolved": pd.Timestamp("2026-04-06"),
        "span_weeks": 13.0,
        "calibration_bins": [
            {"bin_low": 0.4, "bin_high": 0.6, "n": 300, "mean_probability": 0.5, "hit_rate": 0.45},
            {"bin_low": 0.6, "bin_high": 0.8, "n": 300, "mean_probability": 0.7, "hit_rate": 0.65},
        ],
    }
    row.update(overrides)
    return row


def _summary(*, ticker_aucs: dict[str, float] | None = None, **overrides: Any) -> pd.DataFrame:
    ticker_aucs = ticker_aucs if ticker_aucs is not None else {"AAPL": 0.65}
    rows = {ticker: _summary_row(auc=auc) for ticker, auc in ticker_aucs.items()}
    rows[SUMMARY_TICKER_ALL] = _summary_row(**overrides)
    return pd.DataFrame.from_dict(rows, orient="index")


def _auc_map(**overrides: float) -> dict[str, float]:
    base = {ticker: 0.58 for ticker in TRADING_TICKERS}
    base.update(overrides)
    return base


def test_promotion_check_passes_computable_criteria():
    report = promotion_check(_summary(ticker_aucs=_auc_map(**{ticker: 0.65 for ticker in TRADING_TICKERS})))

    assert report["criteria"]["resolved"]["status"] == "pass"
    assert report["criteria"]["signals"]["status"] == "pass"
    assert report["criteria"]["weeks"]["status"] == "pass"
    assert report["criteria"]["calibration_slope"]["status"] == "pass"
    assert report["criteria"]["auc_4_of_7"]["status"] == "pass"
    assert report["criteria"]["sharpe"]["status"] == "not_evaluated"
    # Sharpe sin benchmark → no hay promoción aunque el resto pase.
    assert report["promotable"] is False


def test_promotion_check_small_ledger_is_insufficient_data(tmp_path):
    report = promotion_check(tracking_summary(_resolved_ledger(tmp_path)))

    assert report["promotable"] is False
    for key in ("resolved", "signals", "weeks", "calibration_slope", "auc_4_of_7"):
        assert report["criteria"][key]["status"] == "insufficient-data"
    assert report["criteria"]["sharpe"]["status"] == "not_evaluated"


def test_promotion_check_fails_slope_outside_range():
    bins = [
        {"bin_low": 0.4, "bin_high": 0.6, "n": 300, "mean_probability": 0.5, "hit_rate": 0.45},
        {"bin_low": 0.6, "bin_high": 0.8, "n": 300, "mean_probability": 0.7, "hit_rate": 0.55},
    ]
    report = promotion_check(_summary(calibration_bins=bins))

    assert report["criteria"]["calibration_slope"]["status"] == "fail"
    assert report["criteria"]["calibration_slope"]["value"] == pytest.approx(0.5)


def test_promotion_check_slope_requires_min_resolved():
    report = promotion_check(_summary(n_resolved=100))

    assert report["criteria"]["resolved"]["status"] == "insufficient-data"
    assert report["criteria"]["calibration_slope"]["status"] == "insufficient-data"


def test_promotion_check_slope_needs_two_bins():
    one_bin = [{"bin_low": 0.4, "bin_high": 0.6, "n": 600, "mean_probability": 0.5, "hit_rate": 0.5}]
    report = promotion_check(_summary(calibration_bins=one_bin))

    assert report["criteria"]["calibration_slope"]["status"] == "insufficient-data"
    assert report["criteria"]["calibration_slope"]["value"] is None


def test_promotion_check_auc_rules():
    passing = _auc_map(AAPL=0.65, MSFT=0.65, GOOGL=0.65, AMZN=0.65)
    assert promotion_check(_summary(ticker_aucs=passing))["criteria"]["auc_4_of_7"]["status"] == "pass"

    floor_breach = _auc_map(AAPL=0.65, MSFT=0.65, GOOGL=0.65, AMZN=0.5)
    assert promotion_check(_summary(ticker_aucs=floor_breach))["criteria"]["auc_4_of_7"]["status"] == "fail"

    only_three = _auc_map(AAPL=0.65, MSFT=0.65, GOOGL=0.65)
    assert promotion_check(_summary(ticker_aucs=only_three))["criteria"]["auc_4_of_7"]["status"] == "fail"

    too_few_tickers = {"AAPL": 0.65, "MSFT": 0.65, "GOOGL": 0.65}
    assert promotion_check(_summary(ticker_aucs=too_few_tickers))["criteria"]["auc_4_of_7"]["status"] == "insufficient-data"


def test_promotion_check_sharpe_needs_external_benchmark():
    assert promotion_check(_summary())["criteria"]["sharpe"]["status"] == "not_evaluated"


def test_promotion_check_sharpe_compares_against_benchmark():
    flat_benchmark = pd.Series([0.001] * 50 + [-0.001] * 50)  # Sharpe ≈ 0
    report = promotion_check(_summary(), benchmark=flat_benchmark)
    assert report["criteria"]["sharpe"]["status"] == "pass"
    assert report["evidence"]["strategy_sharpe"] == pytest.approx(0.2 * (252 / 5) ** 0.5)

    strong_benchmark = pd.Series([0.003] * 50 + [-0.001] * 50)  # Sharpe ≈ 7.9
    assert promotion_check(_summary(), benchmark=strong_benchmark)["criteria"]["sharpe"]["status"] == "fail"

    # Sharpe de estrategia por debajo del suelo absoluto 0,80.
    assert promotion_check(_summary(mean_net_return=0.002), benchmark=flat_benchmark)["criteria"]["sharpe"]["status"] == "fail"

    # Benchmark sin dispersión → no evaluable.
    assert promotion_check(_summary(), benchmark=pd.Series([0.01]))["criteria"]["sharpe"]["status"] == "insufficient-data"
