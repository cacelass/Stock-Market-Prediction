"""test_covariance_cv.py — CV shrinkage covariance / GMV weights (PAPER-0213)."""

import numpy as np
import pandas as pd
import pytest

from inversion.risk.covariance_cv import (
    cross_validated_covariance,
    min_variance_weights,
    select_shrinkage_intensity,
    shrinkage_covariance,
)


def _returns(seed=0, n_obs=80, n_assets=6):
    rng = np.random.default_rng(seed)
    return rng.standard_normal((n_obs, n_assets)) * 0.01


def _assert_psd(cov):
    assert np.allclose(cov, cov.T, atol=1e-12)
    assert np.linalg.eigvalsh(cov).min() >= -1e-10


def _assert_valid_weights(w):
    assert np.all(np.isfinite(w))
    assert w.min() >= 0.0  # long-only
    assert abs(w.sum() - 1.0) < 1e-8


# --- shrinkage_covariance -------------------------------------------------


def test_shrinkage_zero_is_sample_covariance():
    rets = _returns()
    expected = np.cov(rets, rowvar=False, ddof=1)
    np.testing.assert_allclose(shrinkage_covariance(rets, 0.0), expected, atol=1e-12)


def test_shrinkage_one_is_diagonal():
    rets = _returns()
    cov = shrinkage_covariance(rets, 1.0)
    np.testing.assert_allclose(cov, np.diag(np.diag(np.cov(rets, rowvar=False))), atol=1e-12)
    _assert_psd(cov)


def test_shrinkage_output_is_psd_for_intermediate_intensity():
    _assert_psd(shrinkage_covariance(_returns(), 0.37))


@pytest.mark.parametrize("bad", [-0.1, 1.1])
def test_shrinkage_rejects_intensity_outside_unit_interval(bad):
    with pytest.raises(ValueError):
        shrinkage_covariance(_returns(), bad)


def test_accepts_dataframe_input():
    frame = pd.DataFrame(_returns(), columns=[f"a{i}" for i in range(6)])
    _assert_psd(shrinkage_covariance(frame, 0.5))


# --- min_variance_weights ---------------------------------------------------


def test_weights_sum_to_one_and_are_long_only():
    cov = shrinkage_covariance(_returns(), 0.3)
    _assert_valid_weights(min_variance_weights(cov))


def test_weights_single_asset():
    np.testing.assert_allclose(min_variance_weights(np.array([[0.04]])), [1.0])


def test_weights_diagonal_cov_prefers_low_variance_asset():
    cov = np.diag([0.01, 1.0, 1.0])
    w = min_variance_weights(cov)
    _assert_valid_weights(w)
    assert w[0] > w[1] and w[0] > w[2]


def test_weights_unconstrained_may_short_but_still_sum_to_one():
    rng = np.random.default_rng(7)
    a = rng.standard_normal((10, 10))
    cov = a @ a.T / 10
    w = min_variance_weights(cov, long_only=False)
    assert abs(w.sum() - 1.0) < 1e-8


def test_weights_all_zero_covariance_fall_back_to_equal_weights():
    w = min_variance_weights(np.zeros((4, 4)))
    np.testing.assert_allclose(w, np.full(4, 0.25))


# --- constant asset / singular inputs --------------------------------------


def test_constant_asset_is_handled():
    rets = _returns()
    rets[:, 2] = 0.0  # constant (zero-variance) asset
    cov = shrinkage_covariance(rets, 0.5)
    _assert_psd(cov)
    assert cov[2, 2] == pytest.approx(0.0, abs=1e-12)
    _assert_valid_weights(min_variance_weights(cov))

    result = cross_validated_covariance(rets, n_folds=3)
    _assert_psd(result["covariance"])
    _assert_valid_weights(result["weights"])
    assert 0.0 <= result["intensity"] <= 1.0


def test_singular_duplicated_asset_is_handled():
    rets = _returns()
    rets[:, 3] = rets[:, 0]  # perfectly collinear -> singular covariance
    cov = shrinkage_covariance(rets, 0.0)
    _assert_psd(cov)
    _assert_valid_weights(min_variance_weights(cov))
    _assert_valid_weights(min_variance_weights(shrinkage_covariance(rets, 0.8)))


# --- CV selection ------------------------------------------------------------


def test_selected_intensity_lies_in_unit_interval():
    intensity = select_shrinkage_intensity(_returns(), n_folds=4)
    assert 0.0 <= intensity <= 1.0


def test_cross_validated_result_structure():
    result = cross_validated_covariance(
        _returns(), candidates=[0.0, 0.25, 0.5, 1.0], n_folds=3
    )
    assert set(result["scores"]) == {0.0, 0.25, 0.5, 1.0}
    assert int(result["intensity"] * 4) in range(5)  # one of the candidates
    assert result["intensity"] == min(result["scores"], key=result["scores"].get)
    _assert_psd(result["covariance"])
    _assert_valid_weights(result["weights"])
    # covariance is exactly the shrinkage estimator at the selected intensity
    np.testing.assert_allclose(
        result["covariance"],
        shrinkage_covariance(_returns(), result["intensity"]),
        atol=1e-12,
    )


def test_cv_beats_sample_covariance_oos_on_ill_conditioned_synthetic():
    """
    High-dimensional regime (p=30 assets, T=60 obs) with a strong factor
    structure: the sample covariance is ill-conditioned and its GMV
    portfolio is poor out of sample.  The CV-shrunk GMV portfolio must
    have OOS variance <= the sample-covariance GMV portfolio's, both
    under the true covariance and on a large independent OOS sample.
    Fixed seed -> fully deterministic.
    """
    rng = np.random.default_rng(0)
    n_obs, n_assets, n_oos = 60, 30, 5000
    beta = rng.uniform(0.5, 1.5, size=n_assets)
    idio_std = rng.uniform(0.002, 0.01, size=n_assets)
    true_cov = np.outer(beta, beta) * 0.02**2 + np.diag(idio_std**2)
    chol = np.linalg.cholesky(true_cov)
    # Same draw order as the validation experiment (train, then OOS).
    train = rng.standard_normal((n_obs, n_assets)) @ chol.T
    oos = rng.standard_normal((n_oos, n_assets)) @ chol.T

    result = cross_validated_covariance(train, n_folds=5)
    assert 0.0 <= result["intensity"] <= 1.0
    _assert_psd(result["covariance"])
    _assert_valid_weights(result["weights"])

    w_sample = min_variance_weights(shrinkage_covariance(train, 0.0))
    _assert_valid_weights(w_sample)

    var_cv_true = float(result["weights"] @ true_cov @ result["weights"])
    var_sample_true = float(w_sample @ true_cov @ w_sample)
    assert var_cv_true <= var_sample_true

    var_cv_oos = float(np.var(oos @ result["weights"], ddof=1))
    var_sample_oos = float(np.var(oos @ w_sample, ddof=1))
    assert var_cv_oos <= var_sample_oos
