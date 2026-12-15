"""Tests for the canonical walk-forward runner (EVAL-WF-001).

Synthetic/small cases only: aggregation & baseline math, embargo
enforcement, an end-to-end small walk-forward, and the CLI contract.
Real-data numbers live in reports/walk_forward_canonical.md, not here.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "walk_forward_canonical.py"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import walk_forward_canonical as wf  # noqa: E402


def test_aggregate_mean_std_min():
    folds = pd.DataFrame(
        {
            "ticker": ["AAA", "AAA", "AAA"],
            "accuracy": [0.5, 0.75, 1.0],
            "auc": [0.4, 0.6, 0.8],
            "strategy_return_net": [0.0, 0.1, -0.1],
            "buy_hold_return": [0.0, 0.2, 0.4],
            "cash_return": [0.0, 0.0, 0.0],
            "cost": [0.0, 0.01, 0.02],
        }
    )
    agg = wf.aggregate_folds(folds)
    assert len(agg) == 1
    row = agg.iloc[0]
    assert row["ticker"] == "AAA"
    assert int(row["n_folds"]) == 3
    assert row["accuracy_mean"] == pytest.approx(0.75)
    assert row["accuracy_std"] == pytest.approx(0.25)  # ddof=1
    assert row["accuracy_min"] == pytest.approx(0.5)
    assert row["auc_mean"] == pytest.approx(0.6)
    assert row["auc_std"] == pytest.approx(0.2)
    assert row["auc_min"] == pytest.approx(0.4)
    assert row["strategy_return_net_min"] == pytest.approx(-0.1)
    assert row["buy_hold_return_mean"] == pytest.approx(0.2)
    assert row["cash_return_mean"] == 0.0
    assert row["cash_return_std"] == 0.0
    assert row["cash_return_min"] == 0.0


def test_baselines_on_constant_price():
    constant = [100.0, 100.0, 100.0, 100.0]
    assert wf.buy_and_hold_return(constant) == 0.0
    assert wf.cash_return(constant) == 0.0
    assert wf.buy_and_hold_return([100.0, 110.0]) == pytest.approx(0.1)
    assert wf.buy_and_hold_return([100.0]) == 0.0


def test_strategy_return_long_cash_shifted_and_cost():
    # Always long, price +10% then flat: gross = 0.1 + 0.0, no cost.
    assert wf.strategy_return_net([1, 1, 1], [100.0, 110.0, 110.0], cost=0.0) == pytest.approx(0.1)
    # Always cash: gross 0 minus cost.
    assert wf.strategy_return_net([0, 0, 0], [100.0, 110.0, 110.0], cost=0.03) == pytest.approx(-0.03)
    # Shifted: day-1 cash misses the +10% jump; the day-2 long earns day-3 (flat) = 0.
    assert wf.strategy_return_net([0, 1, 1], [100.0, 110.0, 110.0], cost=0.0) == pytest.approx(0.0)


def test_embargo_must_cover_horizon():
    assert wf.enforce_embargo(5, horizon=5) == 5
    assert wf.enforce_embargo(10, horizon=5) == 10
    with pytest.raises(ValueError, match="embargo"):
        wf.enforce_embargo(3, horizon=5)


def test_run_walk_forward_rejects_short_embargo():
    df = wf.make_synthetic_df(n=300, seed=1)
    with pytest.raises(ValueError, match="embargo"):
        wf.run_walk_forward_for_frame(df, ["x1", "x2"], ticker="SYNTH", train_size=100, test_size=30, step_size=30, embargo=2, horizon=5, n_estimators=5)


def test_synthetic_end_to_end_folds():
    df = wf.make_synthetic_df(n=300, seed=1)
    folds = wf.run_walk_forward_for_frame(df, ["x1", "x2"], ticker="SYNTH", train_size=100, test_size=30, step_size=30, embargo=5, horizon=5, n_estimators=10)
    assert len(folds) > 0
    assert set(folds["ticker"]) == {"SYNTH"}
    for col in ("accuracy", "auc", "strategy_return_net", "buy_hold_return", "cash_return", "cost"):
        assert col in folds.columns
    assert folds["cash_return"].eq(0.0).all()
    # Embargo gap in rows between train_end and test_start is >= 5 on every fold.
    pos = {ts: i for i, ts in enumerate(df.index)}
    for _, r in folds.iterrows():
        gap = pos[pd.Timestamp(r["test_start"])] - pos[pd.Timestamp(r["train_end"])] - 1
        assert gap >= 5
    agg = wf.aggregate_folds(folds)
    assert len(agg) == 1
    assert np.isfinite(agg.iloc[0]["accuracy_mean"])


def test_max_folds_limits_training():
    df = wf.make_synthetic_df(n=900, seed=2)
    folds = wf.run_walk_forward_for_frame(df, ["x1", "x2"], ticker="SYNTH", train_size=100, test_size=30, step_size=30, embargo=5, n_estimators=5, max_folds=2)
    assert len(folds) == 2


def test_cli_help_works():
    proc = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0
    assert "--embargo" in proc.stdout
    assert "--cost-per-side" in proc.stdout
    assert "--synthetic" in proc.stdout


def test_cli_rejects_embargo_below_horizon(tmp_path):
    out = tmp_path / "report.md"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--synthetic", "--embargo", "3", "--horizon", "5", "--output", str(out)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode != 0
    assert "embargo" in (proc.stdout + proc.stderr).lower()
    assert not out.exists()
