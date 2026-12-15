"""test_neutralized_features.py — Neutralización cross-sectional (PAPER-0632).

Panel sintético determinista: 2 días x 3 tickers. Propiedades probadas:
media cross-sectional ~0 por día tras demean, std ~1 tras zscore, orden de
filas preservado, columnas originales intactas por defecto, días de un solo
ticker zero-safe y NaN preservados. Sin walk-forward AUC: eso es del caller.
"""

from __future__ import annotations

import inspect

import numpy as np
import pandas as pd
import pytest

from inversion.features.neutralization import neutralize_cross_section
from inversion.models import pooled


@pytest.fixture()
def panel() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": ["2024-01-02"] * 3 + ["2024-01-03"] * 3,
            "ticker": ["AAPL", "MSFT", "NVDA"] * 2,
            # day1 mean=3, day2 mean=20
            "momentum": [1.0, 2.0, 6.0, 10.0, 20.0, 30.0],
            # day1 mean=50, day2 constant (mean=40, std=0)
            "rsi": [30.0, 50.0, 70.0, 40.0, 40.0, 40.0],
            "target": [0, 1, 0, 1, 0, 1],
        }
    )


def test_demean_per_day_mean_is_zero(panel):
    out = neutralize_cross_section(panel, ["momentum", "rsi"], method="demean")
    expected = {
        "momentum_neut": [-2.0, -1.0, 3.0, -10.0, 0.0, 10.0],
        "rsi_neut": [-20.0, 0.0, 20.0, 0.0, 0.0, 0.0],
    }
    for col, values in expected.items():
        assert out[col].tolist() == pytest.approx(values, abs=1e-12)
        daily_mean = out.groupby("date")[col].mean()
        assert daily_mean.abs().max() == pytest.approx(0.0, abs=1e-12)


def test_zscore_per_day_std_is_one_and_constant_day_is_zero(panel):
    out = neutralize_cross_section(panel, ["momentum", "rsi"], method="zscore")
    for col in ("momentum_neut", "rsi_neut"):
        grouped = out.groupby("date")[col]
        assert grouped.mean().abs().max() == pytest.approx(0.0, abs=1e-12)
    # Momentum varies both days -> sample std 1 per day; rsi day 2 is
    # constant -> z-scores are all (finite) zero, asserted below.
    assert out.groupby("date")["momentum_neut"].std().tolist() == pytest.approx([1.0, 1.0])
    assert out.loc[out["date"] == "2024-01-03", "rsi_neut"].tolist() == [0.0, 0.0, 0.0]
    assert out["rsi_neut"].notna().all()


def test_original_columns_untouched_by_default_and_input_not_mutated(panel):
    before = panel.copy(deep=True)
    out = neutralize_cross_section(panel, ["momentum"], method="demean")
    assert out is not panel
    pd.testing.assert_frame_equal(panel, before)
    assert out["momentum"].tolist() == before["momentum"].tolist()
    assert "momentum_neut" in out.columns


def test_replace_overwrites_feature_cols_without_suffix_cols(panel):
    out = neutralize_cross_section(panel, ["momentum"], method="demean", replace=True)
    assert "momentum_neut" not in out.columns
    assert out["momentum"].tolist() == pytest.approx([-2.0, -1.0, 3.0, -10.0, 0.0, 10.0], abs=1e-12)
    # The caller's frame is still untouched: replace acts on the copy.
    assert panel["momentum"].tolist() == [1.0, 2.0, 6.0, 10.0, 20.0, 30.0]


def test_row_order_and_index_preserved(panel):
    shuffled = panel.iloc[[4, 0, 5, 1, 3, 2]].copy()
    out = neutralize_cross_section(shuffled, ["momentum"], method="demean")
    assert out.index.tolist() == shuffled.index.tolist()
    assert out["date"].tolist() == shuffled["date"].tolist()
    assert out["ticker"].tolist() == shuffled["ticker"].tolist()
    # Values travel with their row, not with their position in the frame.
    merged = out.set_index(["date", "ticker"])["momentum_neut"]
    assert merged.loc[("2024-01-03", "NVDA")] == pytest.approx(10.0)
    assert merged.loc[("2024-01-02", "AAPL")] == pytest.approx(-2.0)


def test_single_ticker_day_is_zero_safe(panel):
    one_day = pd.DataFrame(
        {"date": ["2024-01-04"], "ticker": ["AAPL"], "momentum": [7.0], "target": [1]}
    )
    df = pd.concat([panel, one_day], ignore_index=True)
    for method in ("demean", "zscore"):
        out = neutralize_cross_section(df, ["momentum"], method=method)
        value = out.loc[out["date"] == "2024-01-04", "momentum_neut"].iloc[0]
        assert value == pytest.approx(0.0)
        assert not np.isnan(value)


def test_nan_preserved_and_stats_use_non_nan_peers(panel):
    df = panel.copy()
    df.loc[0, "momentum"] = np.nan  # AAPL day1 missing
    out = neutralize_cross_section(df, ["momentum"], method="demean")
    assert pd.isna(out.loc[0, "momentum_neut"])
    # Remaining day1 peers: 2 and 6, mean 4 -> -2, +2.
    assert out.loc[1, "momentum_neut"] == pytest.approx(-2.0)
    assert out.loc[2, "momentum_neut"] == pytest.approx(2.0)
    assert out.groupby("date")["momentum_neut"].mean().abs().max() == pytest.approx(0.0, abs=1e-12)

    out_z = neutralize_cross_section(df, ["momentum"], method="zscore")
    assert pd.isna(out_z.loc[0, "momentum_neut"])
    # Two peers -> sample std of the z-scores is 1.
    day1 = out_z.loc[out_z["date"] == "2024-01-02", "momentum_neut"].dropna()
    assert day1.std() == pytest.approx(1.0)


def test_missing_ticker_col_raises(panel):
    with pytest.raises(ValueError, match="ticker"):
        neutralize_cross_section(panel.drop(columns=["ticker"]), ["momentum"])


def test_missing_group_or_feature_col_raises(panel):
    with pytest.raises(ValueError, match="date"):
        neutralize_cross_section(panel.drop(columns=["date"]), ["momentum"])
    with pytest.raises(ValueError, match="does_not_exist"):
        neutralize_cross_section(panel, ["does_not_exist"])


def test_invalid_method_and_empty_features_raise(panel):
    with pytest.raises(ValueError, match="method"):
        neutralize_cross_section(panel, ["momentum"], method="median")
    with pytest.raises(ValueError, match="feature_cols"):
        neutralize_cross_section(panel, [])


def _write_pool_csvs(interim_dir) -> None:
    days = ["2024-01-02", "2024-01-03"]
    values = {  # ticker -> (return per day, rsi per day)
        "aapl": ([0.01, 0.04], [30.0, 60.0]),
        "msft": ([0.02, 0.05], [50.0, 55.0]),
        "nvda": ([0.06, 0.03], [70.0, 45.0]),
    }
    for ticker, (returns, rsi) in values.items():
        pd.DataFrame(
            {"timestamp": days, "target": [0, 1], "return": returns, "rsi": rsi}
        ).to_csv(interim_dir / f"features_{ticker}_ml_ready.csv", index=False)


def test_pooled_default_unchanged_but_neutralize_adds_variants(patch_paths):
    _write_pool_csvs(patch_paths["INTERIM_DATA_DIR"])

    default = pooled.load_pooled()
    assert not any(c.endswith("_neut") for c in default.columns)

    neutralized = pooled.load_pooled(neutralize=True)
    assert "return_neut" in neutralized.columns and "rsi_neut" in neutralized.columns
    # Originals stay alongside the neutralized variants.
    assert neutralized["return"].notna().all()
    daily_mean = neutralized.groupby("timestamp")["return_neut"].mean()
    assert daily_mean.abs().max() == pytest.approx(0.0, abs=1e-12)

    zscored = pooled.load_pooled(neutralize=True, neutralize_method="zscore")
    assert zscored.groupby("timestamp")["return_neut"].std().tolist() == pytest.approx([1.0, 1.0])


def test_pooled_signatures_default_to_no_neutralization():
    assert inspect.signature(pooled.load_pooled).parameters["neutralize"].default is False
    assert inspect.signature(pooled.train_and_save).parameters["neutralize"].default is False
    assert inspect.signature(pooled.load_pooled).parameters["neutralize_method"].default == "demean"
    assert inspect.signature(pooled.train_and_save).parameters["neutralize_method"].default == "demean"
