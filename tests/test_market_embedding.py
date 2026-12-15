"""Tests for the dynamic market embedding (PAPER-0555, arXiv 2501.17992v1)."""

import numpy as np
import pandas as pd
import pytest

from inversion.features.market_embedding import (
    _fit_trailing_loadings,
    rolling_market_embedding,
)

TICKERS = [f"TK{i}" for i in range(7)]
TRUE_LOADINGS = np.array([1.0, 0.8, 0.6, 1.2, 0.5, 0.9, 0.7])


def _one_factor_panel(n=300, seed=7, phi=0.5, noise=0.35):
    """Panel sintético de 1 factor AR(1) sobre 7 tickers, índice de fechas."""
    rng = np.random.default_rng(seed)
    eps_factor = rng.normal(size=n)
    factor = np.empty(n)
    factor[0] = eps_factor[0]
    for t in range(1, n):
        factor[t] = phi * factor[t - 1] + np.sqrt(1 - phi**2) * eps_factor[t]
    returns = np.outer(factor, TRUE_LOADINGS) + rng.normal(scale=noise, size=(n, 7))
    index = pd.bdate_range("2020-01-01", periods=n)
    panel = pd.DataFrame(returns, columns=TICKERS, index=index)
    return panel, factor


def test_recovers_one_factor_trajectory():
    panel, factor = _one_factor_panel()

    emb = rolling_market_embedding(panel, window=60, n_components=2)

    assert list(emb.columns) == ["market_emb0", "market_emb1"]
    assert list(emb.index) == list(panel.index)
    mask = emb["market_emb0"].notna().to_numpy()
    # Positiva (no |corr|): la convención de signo fija el sentido y las
    # cargas verdaderas son todas positivas.
    corr = np.corrcoef(emb["market_emb0"].to_numpy()[mask], factor[mask])[0, 1]
    assert corr > 0.85


def test_no_lookahead_future_tampering():
    panel, _ = _one_factor_panel()
    cut = 150

    base = rolling_market_embedding(panel, window=60, n_components=2)
    tampered_panel = panel.copy()
    rng = np.random.default_rng(123)
    tampered_panel.iloc[cut:] = rng.normal(scale=5.0, size=tampered_panel.iloc[cut:].shape)
    tampered = rolling_market_embedding(tampered_panel, window=60, n_components=2)

    # Past-only por construcción: el pasado es idéntico bit a bit.
    pd.testing.assert_frame_equal(base.iloc[:cut], tampered.iloc[:cut])
    # Y el futuro realmente cambió (el test no es vacuo).
    assert not np.allclose(
        base.iloc[cut + 60].to_numpy(), tampered.iloc[cut + 60].to_numpy()
    )


def test_no_lookahead_expanding_mode():
    panel, _ = _one_factor_panel()
    cut = 150

    base = rolling_market_embedding(panel, window=60, mode="expanding")
    tampered_panel = panel.copy()
    tampered_panel.iloc[cut:] = -99.0
    tampered = rolling_market_embedding(tampered_panel, window=60, mode="expanding")

    pd.testing.assert_frame_equal(base.iloc[:cut], tampered.iloc[:cut])


def test_sign_determinism_across_refits():
    panel, _ = _one_factor_panel()

    first = rolling_market_embedding(panel, window=60, n_components=2)
    second = rolling_market_embedding(panel, window=60, n_components=2)
    pd.testing.assert_frame_equal(first, second)

    # Directo sobre las cargas: la de mayor magnitud es positiva siempre.
    window_data = panel.iloc[100:160].to_numpy()
    _, _, loadings, _ = _fit_trailing_loadings(window_data, 2, True)
    for j in range(loadings.shape[1]):
        pivot = loadings[int(np.argmax(np.abs(loadings[:, j]))), j]
        assert pivot > 0


def test_warmup_rows_are_nan():
    panel, _ = _one_factor_panel(n=120)

    emb = rolling_market_embedding(panel, window=60, n_components=2)

    assert emb.shape == (120, 2)
    assert emb.iloc[:59].isna().all().all()
    assert emb.iloc[59].notna().all()
    assert emb.iloc[59:].notna().all().all()


def test_short_panel_returns_all_nan():
    panel, _ = _one_factor_panel(n=10)

    emb = rolling_market_embedding(panel, window=60, n_components=2)

    assert emb.shape == (10, 2)
    assert emb.isna().all().all()
    assert list(emb.index) == list(panel.index)


def test_constant_panel_zero_embedding_and_zero_evr():
    index = pd.bdate_range("2020-01-01", periods=100)
    panel = pd.DataFrame(2.0, columns=TICKERS, index=index)

    emb = rolling_market_embedding(
        panel, window=40, n_components=2, include_explained_variance=True
    )

    valid = emb.iloc[39:]
    assert (valid[["market_emb0", "market_emb1"]] == 0.0).all().all()
    assert (valid[["market_emb0_evr", "market_emb1_evr"]] == 0.0).all().all()


def test_explained_variance_columns_are_optional():
    panel, _ = _one_factor_panel()

    plain = rolling_market_embedding(panel, window=60, n_components=2)
    with_evr = rolling_market_embedding(
        panel, window=60, n_components=2, include_explained_variance=True
    )

    assert "market_emb0_evr" not in plain.columns
    assert list(with_evr.columns) == [
        "market_emb0",
        "market_emb1",
        "market_emb0_evr",
        "market_emb1_evr",
    ]
    # Mismas coordenadas con y sin el extra diagnóstico.
    pd.testing.assert_frame_equal(plain, with_evr[plain.columns])
    evr = with_evr.dropna()
    assert ((evr["market_emb0_evr"] >= 0) & (evr["market_emb0_evr"] <= 1)).all()
    # Panel de 1 factor: PC1 domina la varianza de la ventana.
    assert evr["market_emb0_evr"].mean() > 0.5


def test_n_components_clipped_to_universe():
    panel, _ = _one_factor_panel(n=120)
    panel = panel.iloc[:, :3]

    emb = rolling_market_embedding(panel, window=40, n_components=5)

    assert list(emb.columns) == ["market_emb0", "market_emb1", "market_emb2"]


def test_single_ticker_panel_is_standardized_return():
    index = pd.bdate_range("2020-01-01", periods=80)
    series = pd.Series(np.sin(np.arange(80)) + 0.1 * np.arange(80), index=index)

    emb = rolling_market_embedding(series.to_frame("TK0"), window=30, n_components=2)

    assert list(emb.columns) == ["market_emb0"]
    t = 50
    window_vals = series.iloc[t - 29 : t + 1].to_numpy()
    expected = (series.iloc[t] - window_vals.mean()) / window_vals.std(ddof=1)
    assert emb["market_emb0"].iloc[t] == pytest.approx(expected)


def test_nan_row_is_nan_then_recovers():
    panel, _ = _one_factor_panel(n=220)
    panel.iloc[100, 0] = np.nan

    emb = rolling_market_embedding(panel, window=60, n_components=2)

    assert emb.iloc[100].isna().all()
    # La fila con NaN sale de la ventana rodante en t=160 y el embedding
    # vuelve a emitirse (las filas no finitas se excluyen del ajuste).
    assert emb.iloc[99].notna().all()
    assert emb.iloc[160].notna().all()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"window": 1},
        {"n_components": 0},
        {"mode": "centered"},
        {"min_periods": 1},
        {"window": 60, "min_periods": 61},
    ],
)
def test_invalid_parameters_raise(kwargs):
    panel, _ = _one_factor_panel(n=10)

    with pytest.raises(ValueError):
        rolling_market_embedding(panel, **kwargs)
