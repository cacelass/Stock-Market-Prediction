"""Tests for RRQR common-factor features (PAPER-0665)."""

import numpy as np
import pandas as pd
import pytest

from inversion.features.factor_rrqr import RRQRFactors, compare_rrqr_pca

TICKERS = [f"TK{i}" for i in range(7)]
TRUE_LOADINGS = np.array([1.0, 0.8, 0.6, 1.2, 0.5, 0.9, 0.7])


def _one_factor_panel(n=600, seed=7, phi=0.5, noise=0.4):
    """Panel sintético de 1 factor (AR(1) si phi != 0) sobre 7 tickers."""
    rng = np.random.default_rng(seed)
    eps_factor = rng.normal(size=n)
    factor = np.empty(n)
    factor[0] = eps_factor[0]
    for t in range(1, n):
        factor[t] = phi * factor[t - 1] + np.sqrt(1 - phi**2) * eps_factor[t]
    returns = np.outer(factor, TRUE_LOADINGS) + rng.normal(scale=noise, size=(n, 7))
    panel = pd.DataFrame(returns, columns=TICKERS)
    return panel, factor


def _assert_frames_close(left, right):
    assert list(left.columns) == list(right.columns)
    assert list(left.index) == list(right.index)
    np.testing.assert_allclose(left.to_numpy(), right.to_numpy(), rtol=0, atol=1e-12)


def test_recovers_true_factor_and_loadings():
    panel, factor = _one_factor_panel()
    estimator = RRQRFactors().fit(panel)

    assert estimator.rank_ == 1
    assert estimator.loadings_.shape == (7, 1)
    # Columna ortonormal y signo saneado: todas las cargas > 0 (las true lo son).
    assert np.linalg.norm(estimator.loadings_[:, 0]) == pytest.approx(1.0)
    assert (estimator.loadings_[:, 0] > 0).all()
    # Dirección de cargas recuperada (en espacio estandarizado, salvo escala).
    # La estandarización aplana el rango de cargas, así que se exige acuerdo
    # moderado y que el ticker de mayor carga true sea el recuperado mayor.
    expected = TRUE_LOADINGS / panel.std(ddof=1).to_numpy()
    expected = expected / np.linalg.norm(expected)
    assert np.corrcoef(estimator.loadings_[:, 0], expected)[0, 1] > 0.7
    assert int(np.argmax(estimator.loadings_[:, 0])) == int(np.argmax(TRUE_LOADINGS))

    scores = estimator.factor_scores(panel).iloc[:, 0]
    corr = np.corrcoef(scores, factor)[0, 1]
    assert corr > 0.9  # positiva: la convención de signo fija el sentido

    features = estimator.transform(panel)
    assert list(features.columns[:1]) == ["rrqr_factor_0"]
    assert features["rrqr_factor_0"].corr(pd.Series(factor, index=panel.index)) > 0.9
    assert f"rrqr_common__{TICKERS[0]}" in features.columns
    assert f"rrqr_residual__{TICKERS[0]}" in features.columns
    # común + residuo reconstruye el retorno estandarizado del train
    z0 = (panel[TICKERS[0]] - estimator.mean_[0]) / estimator.scale_[0]
    rebuilt = features[f"rrqr_common__{TICKERS[0]}"] + features[f"rrqr_residual__{TICKERS[0]}"]
    pd.testing.assert_series_equal(rebuilt, z0, check_names=False)


def test_thesis_lags_only_recover_autocorrelated_factor():
    # Variante fiel a la tesis (lags >= 1): funciona porque el factor es AR(1).
    panel, factor = _one_factor_panel()
    estimator = RRQRFactors(lags=(1, 2, 3)).fit(panel)
    scores = estimator.factor_scores(panel).iloc[:, 0]
    assert abs(np.corrcoef(scores, factor)[0, 1]) > 0.85


def test_transform_uses_train_fit_only():
    panel, _ = _one_factor_panel(n=800)
    train, future = panel.iloc[:400], panel.iloc[400:]
    estimator = RRQRFactors().fit(train)
    loadings_before = estimator.loadings_.copy()
    mean_before, scale_before = estimator.mean_.copy(), estimator.scale_.copy()

    out_batch = estimator.transform(future)
    # transform no muta lo ajustado en el train
    np.testing.assert_array_equal(estimator.loadings_, loadings_before)
    np.testing.assert_array_equal(estimator.mean_, mean_before)
    np.testing.assert_array_equal(estimator.scale_, scale_before)

    # Invarianza por lote: las primeras filas no dependen de las siguientes
    # (tolerancia: el matmul puede diferir en el último bit según el lote).
    poisoned = future.copy()
    poisoned.iloc[5:] = 1e6
    out_poisoned = estimator.transform(poisoned)
    _assert_frames_close(out_batch.iloc[:5], out_poisoned.iloc[:5])
    # Una fila sola da el mismo resultado que dentro del lote.
    single = estimator.transform(future.iloc[:1])
    _assert_frames_close(single, out_batch.iloc[:1])


def test_rank_selection_bounded_and_explicit_rank():
    panel, _ = _one_factor_panel()
    capped = RRQRFactors(max_rank=1).fit(panel)
    assert 1 <= capped.rank_ <= 1

    explicit = RRQRFactors(n_factors=2).fit(panel)
    assert explicit.rank_ == 2
    gram = explicit.loadings_.T @ explicit.loadings_
    np.testing.assert_allclose(gram, np.eye(2), atol=1e-10)

    clamped = RRQRFactors(n_factors=99).fit(panel)
    assert clamped.rank_ == 7  # recortado a K, nunca por encima

    zero = RRQRFactors(n_factors=0).fit(panel)
    assert zero.rank_ == 0
    assert zero.loadings_.shape == (7, 0)
    out = zero.transform(panel)
    assert not any(c.startswith("rrqr_factor") for c in out.columns)
    assert not any(c.startswith("rrqr_common") for c in out.columns)
    assert all(c.startswith("rrqr_residual__") for c in out.columns)

    with pytest.raises(ValueError):
        RRQRFactors(n_factors=-1)


def test_constant_and_singular_panels_handled():
    constant = pd.DataFrame(0.01, index=range(50), columns=TICKERS)
    estimator = RRQRFactors().fit(constant)
    assert estimator.rank_ == 0
    out = estimator.transform(constant)
    assert np.isfinite(out.to_numpy()).all()
    np.testing.assert_allclose(out.to_numpy(), 0.0, atol=1e-12)

    panel, _ = _one_factor_panel(n=300)
    singular = panel.copy()
    singular[TICKERS[1]] = singular[TICKERS[0]]  # duplicada exacta -> singular
    est_singular = RRQRFactors().fit(singular)
    assert 0 <= est_singular.rank_ <= 7
    out_singular = est_singular.transform(singular)
    assert np.isfinite(out_singular.to_numpy()).all()


def test_pca_compare_helper():
    panel, _ = _one_factor_panel()
    result = compare_rrqr_pca(panel)
    assert result["rrqr_rank"] == 1
    assert 0 < result["pca_explained_variance"] < 1
    assert result["factor1_abs_corr"] > 0.9
    assert len(result["pca_explained_variance_ratio"]) == 7
    assert sum(result["pca_explained_variance_ratio"]) == pytest.approx(1.0)


def test_input_validation_and_column_alignment():
    panel, _ = _one_factor_panel(n=200)
    with pytest.raises(RuntimeError):
        RRQRFactors().transform(panel)

    estimator = RRQRFactors().fit(panel)
    with pytest.raises(ValueError):
        estimator.transform(panel.drop(columns=[TICKERS[0]]))
    with pytest.raises(ValueError):
        estimator.transform(panel.to_numpy().ravel())
    with pytest.raises(ValueError):
        RRQRFactors().fit(panel.iloc[:2])

    # Reordenar columnas en transform no cambia el resultado (alineación por nombre).
    shuffled = panel[list(reversed(TICKERS))]
    _assert_frames_close(estimator.transform(shuffled), estimator.transform(panel))

    # fit_transform equivale a fit + transform.
    combined = RRQRFactors().fit_transform(panel)
    _assert_frames_close(combined, estimator.transform(panel))
