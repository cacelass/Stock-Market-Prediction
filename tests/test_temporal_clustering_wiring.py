"""Wiring de temporal clustering (PAPER-0377, arXiv 1508.04900v3) en el builder.

Cubre los dos modos documentados en add_temporal_clustering_features:
- Panel multi-activo -> market_state/state_distance reales del clusterer,
  ajustado solo en el segmento inicial ex-ante (causal).
- Single-ticker (add_derived_features habitual) -> proxies tc_* por-ticker.

Y el skip graceful si inversion.regime.temporal_clustering no se puede
importar (_TEMPORAL_CLUSTERING_AVAILABLE=False, monkeypatch).
"""

import numpy as np
import pandas as pd
import pytest

import inversion.features.build_features as bf
from inversion.features.build_features import (
    TEMPORAL_CLUSTERING_PANEL_COLUMNS,
    TEMPORAL_CLUSTERING_PROXY_COLUMNS,
    add_derived_features,
    add_temporal_clustering_features,
)

# Columnas que add_derived_features ya producía antes de PAPER-0377
# (mismo subconjunto que tests/test_build_features.py::EXPECTED_COLS).
PREVIOUS_COLS = [
    "return",
    "volatility",
    "volatility_21",
    "rsi",
    "momentum_10",
    "momentum_21",
    "momentum_63",
    "hl_range",
    "oc_range",
    "ma_50",
    "ma_200",
    "log_volume",
    "vwap_ratio",
    "lag_1",
    "lag_5",
    "lag_20",
    "day_of_week",
    "quarter",
]


def _ohlcv(n=200, seed=42):
    rng = np.random.default_rng(seed)
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2020-01-01", periods=n, freq="B"),
            "open": close + rng.normal(0, 1, n),
            "high": close + 1 + np.abs(rng.normal(0, 1, n)),
            "low": close - 1 - np.abs(rng.normal(0, 1, n)),
            "close": close,
            "volume": rng.integers(1_000_000, 5_000_000, n).astype(float),
        }
    )


def _panel(n=200, assets=4, seed=0):
    rng = np.random.default_rng(seed)
    data = rng.normal(0, 0.01, size=(n, assets))
    data[n // 2 :] *= 3  # cambio de régimen a mitad de la serie
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    return pd.DataFrame(data, index=idx, columns=[f"A{i}" for i in range(assets)])


# ── Guardarraíl: el módulo existe y el flag está activo por defecto ─────────


def test_temporal_clustering_importable():
    assert bf._TEMPORAL_CLUSTERING_AVAILABLE is True
    assert bf.TemporalMarketStateClusterer is not None
    assert bf.rolling_correlation_vectors is not None


# ── Modo single-ticker (proxy) vía add_derived_features ─────────────────────


def test_add_derived_features_adds_proxy_columns():
    out = add_derived_features(_ohlcv())
    for col in PREVIOUS_COLS:
        assert col in out.columns, f"columna previa perdida: {col}"
    for col in TEMPORAL_CLUSTERING_PROXY_COLUMNS:
        assert col in out.columns, f"falta proxy temporal: {col}"
    # Sin panel no se finge clustering cross-asset: no hay market_state.
    assert "market_state" not in out.columns
    assert "state_distance" not in out.columns


def test_proxy_columns_finite_after_warmup():
    out = add_derived_features(_ohlcv())
    after = out.iloc[30:]  # window=20 de correlación + 1 de centroide pasado
    assert np.isfinite(after[TEMPORAL_CLUSTERING_PROXY_COLUMNS].to_numpy()).all()
    # Las correlaciones rodantes están acotadas en [-1, 1].
    corr_cols = TEMPORAL_CLUSTERING_PROXY_COLUMNS[:3]
    assert after[corr_cols].min().min() >= -1.0
    assert after[corr_cols].max().max() <= 1.0
    assert (after["tc_state_distance"] >= 0).all()


def test_proxy_no_lookahead_future_tamper():
    """Cambiar precios futuros no altera las proxies pasadas."""
    df = _ohlcv()
    base = add_derived_features(df.copy())
    tampered = df.copy()
    tampered.loc[tampered.index[150:], "close"] *= 5.0
    tampered.loc[tampered.index[150:], "open"] *= 5.0
    tampered.loc[tampered.index[150:], "high"] *= 5.0
    tampered.loc[tampered.index[150:], "low"] *= 5.0
    out = add_derived_features(tampered)
    for col in TEMPORAL_CLUSTERING_PROXY_COLUMNS:
        pd.testing.assert_series_equal(
            base[col].iloc[:150],
            out[col].iloc[:150],
            check_names=False,
            obj=f"lookahead en {col}",
        )


def test_proxy_helper_on_raw_ohlcv_without_derived_cols():
    """El helper deriva return/oc/hl/volumen él mismo si no existen aún."""
    out = add_temporal_clustering_features(_ohlcv())
    for col in TEMPORAL_CLUSTERING_PROXY_COLUMNS:
        assert col in out.columns
    assert np.isfinite(out.iloc[30:][TEMPORAL_CLUSTERING_PROXY_COLUMNS].to_numpy()).all()


def test_previous_columns_unchanged_vs_module_disabled(monkeypatch):
    """Las columnas previas no cambian al activar las proxies (solo añade)."""
    df = _ohlcv()
    with_tc = add_derived_features(df.copy())
    monkeypatch.setattr(bf, "_TEMPORAL_CLUSTERING_AVAILABLE", False)
    without_tc = add_derived_features(df.copy())
    assert len(with_tc) == len(df) == len(without_tc)
    for col in PREVIOUS_COLS:
        pd.testing.assert_series_equal(with_tc[col], without_tc[col], check_names=False)


# ── Modo panel (columnas reales) ────────────────────────────────────────────


def test_panel_helper_on_wide_returns_emits_real_columns():
    panel = _panel()
    out = add_temporal_clustering_features(panel.copy(), window=15, n_states=3, min_fit_windows=40)
    for col in TEMPORAL_CLUSTERING_PANEL_COLUMNS:
        assert col in out.columns
    assert list(out.columns[:4]) == list(panel.columns)  # panel intacto + 2 columnas
    finite = out.dropna(subset=TEMPORAL_CLUSTERING_PANEL_COLUMNS)
    assert len(finite) > 100
    assert set(finite["market_state"].unique()) <= {0, 1, 2}
    assert np.isfinite(finite["state_distance"].to_numpy(dtype=float)).all()
    assert (finite["state_distance"] >= 0).all()


def test_panel_warmup_is_nan_until_calibration_segment_ends():
    panel = _panel()
    out = add_temporal_clustering_features(panel.copy(), window=15, n_states=3, min_fit_windows=40)
    # Primeras 40 ventanas válidas = calibración in-sample -> NaN emitido
    # (todo lo estrictamente anterior a la primera fila válida).
    first_valid_pos = int(out["market_state"].notna().to_numpy().argmax())
    assert out["state_distance"].iloc[:first_valid_pos].isna().all()
    assert out["state_distance"].iloc[first_valid_pos:first_valid_pos + 5].notna().all()


def test_panel_no_lookahead_future_tamper():
    """El ajuste ex-ante (solo segmento inicial) hace el pasado inmutable."""
    panel = _panel()
    kwargs = dict(window=15, n_states=3, min_fit_windows=40)
    base = add_temporal_clustering_features(panel.copy(), **kwargs)
    tampered_panel = panel.copy()
    tampered_panel.iloc[180:] *= 20.0  # futuro extremo tras la fila 180
    out = add_temporal_clustering_features(tampered_panel, **kwargs)
    for col in TEMPORAL_CLUSTERING_PANEL_COLUMNS:
        pd.testing.assert_series_equal(
            base[col].iloc[:180],
            out[col].iloc[:180],
            check_names=False,
            obj=f"lookahead en {col}",
        )


def test_panel_is_deterministic():
    panel = _panel()
    kwargs = dict(window=15, n_states=3, min_fit_windows=40)
    first = add_temporal_clustering_features(panel.copy(), **kwargs)
    second = add_temporal_clustering_features(panel.copy(), **kwargs)
    for col in TEMPORAL_CLUSTERING_PANEL_COLUMNS:
        pd.testing.assert_series_equal(first[col], second[col], check_names=False)


def test_panel_via_add_derived_features_opt_in():
    """returns_panel cablea las columnas reales en la ruta stock común."""
    df = _ohlcv(n=200)
    panel = _panel(n=200)
    panel.index = pd.to_datetime(df["timestamp"])
    out = add_derived_features(df.copy(), returns_panel=panel)
    for col in PREVIOUS_COLS:
        assert col in out.columns
    for col in TEMPORAL_CLUSTERING_PANEL_COLUMNS:
        assert col in out.columns
    assert out["market_state"].notna().sum() > 100
    assert np.isfinite(out["state_distance"].dropna().to_numpy(dtype=float)).all()
    # En modo panel no se emiten las proxies single-ticker.
    for col in TEMPORAL_CLUSTERING_PROXY_COLUMNS:
        assert col not in out.columns


def test_panel_too_short_emits_nan_columns_not_crash():
    panel = _panel(n=30)  # window por defecto -> < min_fit_windows válidas
    out = add_temporal_clustering_features(panel.copy())
    for col in TEMPORAL_CLUSTERING_PANEL_COLUMNS:
        assert col in out.columns
        assert out[col].isna().all()


def test_panel_needs_at_least_two_assets():
    one_asset = _panel(assets=1)
    with pytest.raises(ValueError, match=">= 2"):
        add_temporal_clustering_features(one_asset.copy(), returns=one_asset)


# ── Skip graceful si el módulo no está disponible ───────────────────────────


def test_missing_module_skips_gracefully(monkeypatch):
    monkeypatch.setattr(bf, "_TEMPORAL_CLUSTERING_AVAILABLE", False)
    df = _ohlcv()
    out = add_derived_features(df.copy())
    for col in PREVIOUS_COLS:
        assert col in out.columns
    for col in TEMPORAL_CLUSTERING_PROXY_COLUMNS:
        assert col not in out.columns
    # Y el helper devuelve el df sin tocar.
    raw = _ohlcv()
    untouched = add_temporal_clustering_features(raw.copy())
    pd.testing.assert_frame_equal(untouched, raw)


def test_invalid_window_raises():
    with pytest.raises(ValueError, match="window"):
        add_temporal_clustering_features(_ohlcv(), window=1)
