import numpy as np
import pandas as pd

from inversion.features.technical_analysis import (
    TA_FEATURE_COLUMNS,
    add_pivot_features,
    add_support_resistance_features,
    add_technical_analysis_features,
    add_trend_structure_features,
)


def _sample_ohlcv(n: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    high = close + np.abs(rng.normal(0.5, 0.2, n))
    low = close - np.abs(rng.normal(0.5, 0.2, n))
    open_ = close + rng.normal(0, 0.2, n)
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=n, freq="B"),
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": rng.integers(100, 1000, size=n).astype(float),
        }
    )


def test_support_resistance_are_past_only():
    df = _sample_ohlcv(80)
    out = add_support_resistance_features(df, windows=(20,))

    # support_20 en la fila i debe ser el min de low de las 20 barras ANTERIORES (sin incluir i)
    i = 40
    expected_support = df["low"].iloc[i - 20 : i].min()
    expected_resistance = df["high"].iloc[i - 20 : i].max()
    assert np.isclose(out.loc[i, "support_20"], expected_support)
    assert np.isclose(out.loc[i, "resistance_20"], expected_resistance)

    # Si el mínimo "futuro" apareciera en i, NO debe cambiar el soporte de i (past-only)
    df2 = df.copy()
    df2.loc[i, "low"] = -999.0
    out2 = add_support_resistance_features(df2, windows=(20,))
    assert np.isclose(out2.loc[i, "support_20"], expected_support)


def test_distance_and_breakout_signals():
    df = _sample_ohlcv(80)
    out = add_support_resistance_features(df, windows=(20,), proximity_pct=0.01)

    valid = out["support_20"].notna()
    # distancia al soporte: close - support
    assert np.allclose(
        out.loc[valid, "dist_to_support_20"],
        out.loc[valid, "close"] - out.loc[valid, "support_20"],
    )
    # distancia a resistencia: resistance - close
    assert np.allclose(
        out.loc[valid, "dist_to_resistance_20"],
        out.loc[valid, "resistance_20"] - out.loc[valid, "close"],
    )

    # breakout solo cuando cruza el nivel previo
    # fuerza un breakout alcista claro en una fila con nivel válido
    j = 60
    res_prev = out.loc[j, "resistance_20"]
    df3 = df.copy()
    df3.loc[j, "close"] = res_prev * 1.05
    out3 = add_support_resistance_features(df3, windows=(20,))
    assert out3.loc[j, "resistance_breakout_20"] == 1.0


def test_pivot_levels_use_previous_bar_only():
    df = _sample_ohlcv(10)
    out = add_pivot_features(df)
    # pivots de la fila 5 usan la barra 4
    i = 5
    h, low, c = df.loc[i - 1, ["high", "low", "close"]]
    pp = (h + low + c) / 3.0
    r1 = 2 * pp - low
    s1 = 2 * pp - h
    assert np.isclose(out.loc[i, "pivot_pp"], pp)
    assert np.isclose(out.loc[i, "pivot_r1"], r1)
    assert np.isclose(out.loc[i, "pivot_s1"], s1)
    # la primera fila no tiene barra previa
    assert np.isnan(out.loc[0, "pivot_pp"])


def test_trend_structure_higher_highs_lows():
    # Serie con tendencia alcista clara para forzar HH/HL
    n = 120
    close = np.linspace(100, 200, n)
    df = pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=n, freq="B"),
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "open": close,
            "volume": np.ones(n) * 1000,
        }
    )
    out = add_trend_structure_features(df, window=20)
    # al final de una tendencia alcista sostenida debe verse estructura up
    tail = out.dropna(subset=["trend_structure_score_20"]).tail(10)
    assert (tail["hh_20"] == 1.0).all()
    assert (tail["hl_20"] == 1.0).all()
    assert (tail["trend_structure_up_20"] == 1.0).all()
    assert (tail["trend_structure_score_20"] > 0).all()


def test_add_technical_analysis_features_adds_columns():
    df = _sample_ohlcv(120)
    out = add_technical_analysis_features(df)
    # todas las columnas del esquema TA deben estar presentes
    missing = [c for c in TA_FEATURE_COLUMNS if c not in out.columns]
    assert missing == []
    # no modifica filas
    assert len(out) == len(df)


def test_no_lookahead_future_change_does_not_affect_past():
    """Cambiar el futuro no debe alterar features pasadas."""
    df = _sample_ohlcv(120)
    out1 = add_technical_analysis_features(df)

    df2 = df.copy()
    # Modificamos el futuro (últimas 30 filas) de forma extrema
    df2.loc[df2.index[-30:], "close"] = 9999.0
    df2.loc[df2.index[-30:], "high"] = 10050.0
    df2.loc[df2.index[-30:], "low"] = 9950.0
    out2 = add_technical_analysis_features(df2)

    # Las filas anteriores a la zona modificada deben ser idénticas
    safe = out1.index[:80]
    cols = [c for c in TA_FEATURE_COLUMNS if c in out1.columns]
    pd.testing.assert_frame_equal(out1.loc[safe, cols], out2.loc[safe, cols])
