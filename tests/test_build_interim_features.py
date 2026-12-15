"""Tests de FEAT-PIPE-001: builder interim de mercado reproducible.

Schema smoke sobre frames sintéticos pequeños: columnas comunes del contrato
(constants.FEATURE_COLS sin macro) presentes, target coherente con
make_dataset, macro ausente declarado por defecto y cableada solo con
fuentes reales locales. Sin red.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from inversion.data.build_interim_features import (
    COMMON_FEATURE_COLS,
    SENTIMENT_FEATURE_COLS,
    build_interim_features,
    macro_status,
    main,
    sentiment_status,
)
from inversion.data.make_dataset import TARGET_HORIZON_DAYS, TARGET_THRESHOLD
from inversion.features.macro_features import MACRO_COLUMNS
from inversion.models.constants import FEATURE_COLS, SENTIMENT_COLS
from inversion.sentiment.pipeline import DAILY_SENTIMENT_COLUMNS
from inversion.utils import paths as utils_paths

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SPECIFIC_COMMON = ["bb_upper", "atr_14", "month", "rolling_max"]


def synthetic_prices(n: int = 300, *, with_target: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    df = pd.DataFrame(
        {
            "timestamp": pd.date_range("2020-01-01", periods=n, freq="B"),
            "open": close + rng.normal(0, 0.1, n),
            "high": close + 1 + np.abs(rng.normal(0, 0.5, n)),
            "low": close - 1 - np.abs(rng.normal(0, 0.5, n)),
            "close": close,
            "volume": rng.integers(1_000_000, 5_000_000, n).astype(float),
        }
    )
    if with_target:
        df["target"] = (df["close"].pct_change().fillna(0) > 0).astype(int)
    return df


def synthetic_macro(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    n = len(df)
    dates = df["timestamp"]
    t = np.arange(n, dtype=float)
    return {
        "vix": pd.DataFrame({"timestamp": dates, "vix_close": 20 + 0.1 * np.sin(t / 5)}),
        "sector": pd.DataFrame(
            {
                "timestamp": dates,
                "XLK": 100 + np.cumsum(np.full(n, 0.1)),
                "XLF": 50 + np.cumsum(np.full(n, 0.05)),
                "XLE": 80 + np.cumsum(np.full(n, -0.02)),
            }
        ),
        "treasury": pd.DataFrame({"timestamp": dates, "treasury_yield": 3 + 0.01 * np.sin(t / 7)}),
        "usd": pd.DataFrame({"timestamp": dates, "usd_index": 100 + 0.05 * np.cos(t / 3)}),
    }


def synthetic_daily_sentiment(entries: list[tuple[pd.Timestamp, float, int]], ticker: str = "AAPL") -> pd.DataFrame:
    """Frame diario sintético con el esquema del pipeline live (DAILY_SENTIMENT_COLUMNS)."""
    rows = []
    for timestamp, compound, count in entries:
        row: dict[str, object] = {col: 0.0 for col in DAILY_SENTIMENT_COLUMNS}
        row["date"] = timestamp
        row["ticker"] = ticker
        row["sentiment_compound"] = compound
        row["sentiment_news_count"] = float(count)
        rows.append(row)
    return pd.DataFrame(rows, columns=DAILY_SENTIMENT_COLUMNS)


def test_common_schema_contract() -> None:
    # El contrato común es FEATURE_COLS sin las 10 macro opcionales.
    assert COMMON_FEATURE_COLS == [c for c in FEATURE_COLS if c not in MACRO_COLUMNS]
    assert len(MACRO_COLUMNS) == 10
    for col in SPECIFIC_COMMON:
        assert col in COMMON_FEATURE_COLS


@pytest.mark.smoke
def test_build_interim_schema_and_specific_columns() -> None:
    out = build_interim_features(synthetic_prices(with_target=True))
    for col in COMMON_FEATURE_COLS:
        assert col in out.columns, f"Falta columna común: {col}"


def test_target_present_is_preserved() -> None:
    df = synthetic_prices(with_target=True)
    out = build_interim_features(df)
    assert len(out) == len(df)
    pd.testing.assert_series_equal(out["target"].reset_index(drop=True), df["target"].reset_index(drop=True))


def test_target_computed_like_make_dataset() -> None:
    df = synthetic_prices(with_target=False)
    out = build_interim_features(df)
    future = df["close"].shift(-TARGET_HORIZON_DAYS) / df["close"] - 1
    expected = (future > TARGET_THRESHOLD).astype(int).rename("target")
    expected = expected[future.notna()].reset_index(drop=True)
    assert len(out) == len(expected)  # últimas TARGET_HORIZON_DAYS sin futuro, fuera
    pd.testing.assert_series_equal(out["target"].reset_index(drop=True), expected)


def test_macro_absent_by_default_and_declared() -> None:
    out = build_interim_features(synthetic_prices(with_target=True))
    for col in MACRO_COLUMNS:
        assert col not in out.columns
    status = macro_status(out)
    assert "absent" in status and "available_feature_cols" in status


def test_macro_wired_with_real_local_sources() -> None:
    df = synthetic_prices(with_target=True)
    out = build_interim_features(df, macro=synthetic_macro(df))
    for col in MACRO_COLUMNS:
        assert col in out.columns, f"Falta macro cableada: {col}"
    assert "present (10/10)" in macro_status(out)
    # Datos reales sintéticos, no ceros de relleno.
    assert out["vix_level"].nunique() > 1
    assert out["sector_xlk"].nunique() > 1


def test_macro_partial_source_does_not_fake_missing_groups() -> None:
    df = synthetic_prices(with_target=True)
    macro = synthetic_macro(df)
    out = build_interim_features(df, macro={"vix": macro["vix"], "sector": None, "treasury": None, "usd": None})
    assert "vix_level" in out.columns
    assert "usd_index" not in out.columns
    assert "sector_xlk" not in out.columns
    assert "partial" in macro_status(out)


def test_missing_required_columns_raises() -> None:
    df = synthetic_prices(with_target=True).drop(columns=["close"])
    with pytest.raises(ValueError, match="close"):
        build_interim_features(df)


def test_deterministic_rebuild() -> None:
    df = synthetic_prices(with_target=True)
    pd.testing.assert_frame_equal(build_interim_features(df), build_interim_features(df))


def test_cli_builds_interim_from_processed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    processed = tmp_path / "processed"
    interim = tmp_path / "interim"
    processed.mkdir()
    synthetic_prices(with_target=True).to_csv(processed / "AAPL_ml_ready.csv", index=False)

    assert main(["--input-dir", str(processed), "--output-dir", str(interim)]) == 0

    written = interim / "features_AAPL_ml_ready.csv"
    assert written.exists()
    out = pd.read_csv(written, parse_dates=["timestamp"])
    for col in SPECIFIC_COMMON + ["target"]:
        assert col in out.columns
    assert "macro: absent" in capsys.readouterr().out


def test_cli_with_macro_dir(tmp_path: Path) -> None:
    processed = tmp_path / "processed"
    interim = tmp_path / "interim"
    macro_dir = tmp_path / "macro"
    processed.mkdir()
    macro_dir.mkdir()
    df = synthetic_prices(with_target=True)
    df.to_csv(processed / "NVDA_ml_ready.csv", index=False)
    for name, frame in synthetic_macro(df).items():
        frame.to_csv(macro_dir / f"{name}.csv", index=False)

    assert main(["--input-dir", str(processed), "--output-dir", str(interim), "--macro-dir", str(macro_dir)]) == 0

    out = pd.read_csv(interim / "features_NVDA_ml_ready.csv")
    for col in MACRO_COLUMNS:
        assert col in out.columns


def test_cli_without_inputs_fails_cleanly(tmp_path: Path) -> None:
    assert main(["--input-dir", str(tmp_path / "empty"), "--output-dir", str(tmp_path / "interim")]) == 1


def test_makefile_features_points_to_interim_builder() -> None:
    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "$(PY) -m inversion.data.build_interim_features" in makefile
    assert "$(PY) $(MODULE)/features/build_features.py" not in makefile


# --- Sentiment opcional (OFF por defecto): sin param, salida idéntica ---


def test_sentiment_off_by_default_adds_no_columns() -> None:
    out = build_interim_features(synthetic_prices(with_target=True))
    for col in SENTIMENT_FEATURE_COLS + SENTIMENT_COLS:
        assert col not in out.columns, f"Sentiment OFF pero aparece: {col}"
    assert "absent" in sentiment_status(out)


def test_sentiment_dir_merges_daily_and_neutral_fills(tmp_path: Path) -> None:
    df = synthetic_prices(with_target=True)
    daily = synthetic_daily_sentiment([(df["timestamp"].iloc[0], 0.5, 3), (df["timestamp"].iloc[2], -0.25, 1)])
    daily.to_csv(tmp_path / "news_AAPL_daily_sentiment.csv", index=False)

    out = build_interim_features(df, sentiment_dir=tmp_path, ticker="AAPL")
    base = build_interim_features(df)

    assert len(out) == len(base)
    for col in SENTIMENT_FEATURE_COLS + SENTIMENT_COLS:
        assert col in out.columns, f"Falta columna de sentimiento: {col}"
    assert out["sentiment_compound"].iloc[0] == pytest.approx(0.5)
    assert out["sentiment_score"].iloc[0] == pytest.approx(0.5)
    assert out["sentiment_news_count"].iloc[0] == 3
    # Fecha sin noticias: neutro 0.
    assert out["sentiment_compound"].iloc[1] == 0.0
    assert out["sentiment_news_count"].iloc[1] == 0
    assert out["sentiment_score"].iloc[1] == 0.0
    assert out["sentiment_compound"].iloc[2] == pytest.approx(-0.25)
    # ma5/vol miran solo el pasado estricto (shift 1): en la fila 2 promedia 0.5 y 0.
    assert out["sentiment_ma5"].iloc[2] == pytest.approx(0.25)
    assert out["sentiment_vol"].notna().all()
    assert "present" in sentiment_status(out)


def test_sentiment_absent_file_leaves_frame_unchanged(tmp_path: Path) -> None:
    df = synthetic_prices(with_target=True)
    out = build_interim_features(df, sentiment_dir=tmp_path, ticker="AAPL")
    pd.testing.assert_frame_equal(out, build_interim_features(df))


def test_sentiment_daily_frame_param_merges_without_ticker_arg() -> None:
    df = synthetic_prices(with_target=True)
    daily = synthetic_daily_sentiment([(df["timestamp"].iloc[0], 0.8, 2)])
    out = build_interim_features(df, sentiment_daily=daily)
    assert out["sentiment_score"].iloc[0] == pytest.approx(0.8)
    assert out["sentiment_score"].iloc[1] == 0.0


def test_cli_with_sentiment_dir_merges_and_declares(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    processed = tmp_path / "processed"
    interim = tmp_path / "interim"
    sentiment_dir = tmp_path / "sentiment"
    processed.mkdir()
    sentiment_dir.mkdir()
    df = synthetic_prices(with_target=True)
    df.to_csv(processed / "AAPL_ml_ready.csv", index=False)
    synthetic_daily_sentiment([(df["timestamp"].iloc[0], 0.5, 3)]).to_csv(sentiment_dir / "news_AAPL_daily_sentiment.csv", index=False)

    assert main(["--input-dir", str(processed), "--output-dir", str(interim), "--sentiment-dir", str(sentiment_dir)]) == 0

    out = pd.read_csv(interim / "features_AAPL_ml_ready.csv", parse_dates=["timestamp"])
    assert len(out) == len(df)
    for col in SENTIMENT_FEATURE_COLS + SENTIMENT_COLS:
        assert col in out.columns, f"Falta columna de sentimiento: {col}"
    assert out["sentiment_compound"].iloc[0] == pytest.approx(0.5)
    assert "sentiment: present (merged news_AAPL_daily_sentiment.csv)" in capsys.readouterr().out


def test_cli_sentiment_absent_file_declared_and_output_unchanged(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    processed = tmp_path / "processed"
    interim_off = tmp_path / "interim_off"
    interim_sent = tmp_path / "interim_sent"
    sentiment_dir = tmp_path / "sentiment"
    processed.mkdir()
    sentiment_dir.mkdir()
    synthetic_prices(with_target=True).to_csv(processed / "AAPL_ml_ready.csv", index=False)

    assert main(["--input-dir", str(processed), "--output-dir", str(interim_off)]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                "--input-dir",
                str(processed),
                "--output-dir",
                str(interim_sent),
                "--sentiment-dir",
                str(sentiment_dir),
            ]
        )
        == 0
    )
    assert "sentiment: absent/skipped" in capsys.readouterr().out

    off = pd.read_csv(interim_off / "features_AAPL_ml_ready.csv", parse_dates=["timestamp"])
    sent = pd.read_csv(interim_sent / "features_AAPL_ml_ready.csv", parse_dates=["timestamp"])
    pd.testing.assert_frame_equal(sent, off)


def test_cli_enrich_sentiment_flag_uses_raw_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    processed = tmp_path / "processed"
    interim = tmp_path / "interim"
    raw_dir = tmp_path / "raw"
    processed.mkdir()
    raw_dir.mkdir()
    df = synthetic_prices(with_target=True)
    df.to_csv(processed / "AAPL_ml_ready.csv", index=False)
    synthetic_daily_sentiment([(df["timestamp"].iloc[0], -0.4, 1)]).to_csv(raw_dir / "news_AAPL_daily_sentiment.csv", index=False)
    monkeypatch.setattr(utils_paths, "RAW_DATA_DIR", raw_dir)

    assert main(["--input-dir", str(processed), "--output-dir", str(interim), "--enrich-sentiment"]) == 0

    out = pd.read_csv(interim / "features_AAPL_ml_ready.csv")
    assert out["sentiment_score"].iloc[0] == pytest.approx(-0.4)
    assert "merged news_AAPL_daily_sentiment.csv" in capsys.readouterr().out
