"""Cobertura de inversion/risk/multi_asset_kelly.py (Kelly multi-activo)."""

import numpy as np
import pytest

from inversion.risk.multi_asset_kelly import (
    MultiAssetKellyResult,
    _get_field,
    _match_key,
    build_covariance_matrix,
    multi_asset_kelly,
)


# ── _get_field ───────────────────────────────────────────────────────────────

def test_get_field_first_present_key():
    assert _get_field({"b": 2, "a": 1}, ("a", "b")) == 1


def test_get_field_skips_none_values():
    assert _get_field({"a": None, "b": 2}, ("a", "b")) == 2


def test_get_field_default_when_missing():
    assert _get_field({}, ("a", "b"), default=7) == 7


# ── _match_key ──────────────────────────────────────────────────────────────

def test_match_key_uses_known_key():
    assert _match_key({"match_id": "m1"}, 0) == "m1"
    assert _match_key({"game": "g2"}, 0) == "g2"


def test_match_key_falls_back_to_home_away():
    assert _match_key({"home": "A", "away": "B"}, 0) == ("A", "B")


def test_match_key_falls_back_to_sector_asset():
    assert _match_key({"sector": "X", "asset": "Y"}, 0) == ("X", "Y")


def test_match_key_falls_back_to_index():
    assert _match_key({}, 5) == 5


# ── multi_asset_kelly ───────────────────────────────────────────────────────

def test_multi_asset_single_asset_hand_computed():
    # mu=0.1, sigma=0.04, lam=1 → w_raw=2.5; max_exposure=1 → w=[1.0]
    res = multi_asset_kelly(np.array([0.1]), np.array([[0.04]]))
    assert isinstance(res, MultiAssetKellyResult)
    assert res.weights == [pytest.approx(1.0)]
    assert res.total_exposure == pytest.approx(1.0)
    assert res.expected_growth == pytest.approx(0.1 - 0.5 * 0.04)
    assert res.max_drawdown_est == pytest.approx(0.2)
    assert res.is_feasible is True
    assert res.n_bets == 1


def test_multi_asset_scales_to_max_exposure():
    # w_raw = [0.05/0.01, 0.08/0.04] = [5, 2]; total 7 → escala a 0.5
    res = multi_asset_kelly(
        np.array([0.05, 0.08]),
        np.diag([0.01, 0.04]),
        max_exposure=0.5,
    )
    assert res.total_exposure == pytest.approx(0.5)
    assert res.weights[0] == pytest.approx(0.5 * 5 / 7)
    assert res.weights[1] == pytest.approx(0.5 * 2 / 7)
    assert res.is_feasible is True


def test_multi_asset_negative_returns_clamped_to_zero():
    res = multi_asset_kelly(np.array([-0.2, -0.1]), np.diag([0.01, 0.01]))
    assert res.weights == [0.0, 0.0]
    assert res.total_exposure == 0.0
    assert res.expected_growth == 0.0
    assert res.max_drawdown_est == 0.0
    assert res.is_feasible is True


def test_multi_asset_singular_covariance_uses_pinv():
    # inv falla → pinv([[1,1],[1,1]]) = [[0.25,0.25],[0.25,0.25]]
    res = multi_asset_kelly(np.array([0.2, 0.2]), np.array([[1.0, 1.0], [1.0, 1.0]]))
    assert res.weights[0] == pytest.approx(0.1)
    assert res.weights[1] == pytest.approx(0.1)
    assert res.total_exposure == pytest.approx(0.2)


def test_multi_asset_reshapes_flat_covariance():
    res = multi_asset_kelly(np.array([0.1]), np.array([0.04]))
    assert res.n_bets == 1
    assert res.weights == [pytest.approx(1.0)]


def test_multi_asset_zero_risk_aversion_falls_back_to_one():
    a = multi_asset_kelly(np.array([0.1]), np.array([[0.04]]), risk_aversion=0.0)
    b = multi_asset_kelly(np.array([0.1]), np.array([[0.04]]), risk_aversion=1.0)
    assert a.weights == b.weights


def test_multi_asset_non_finite_inverse_falls_back_to_pinv():
    # inv(diag(1e-320, 1)) desborda a inf → LinAlgError → pinv descarta el
    # eigenvalor ínfimo y devuelve diag(0, 1) → pesos finitos [0, 1].
    res = multi_asset_kelly(
        np.array([1.0, 1.0]), np.diag([1e-320, 1.0])
    )
    assert all(np.isfinite(w) for w in res.weights)
    assert res.weights == [pytest.approx(0.0), pytest.approx(1.0)]


# ── build_covariance_matrix ────────────────────────────────────────────────

def test_cov_matrix_same_match_has_correlation():
    # var = p(1-p)odds² = 0.5*0.5*4 = 1; cov = 0.7*sqrt(1*1) = 0.7
    cov = build_covariance_matrix([
        {"match_id": "m1", "p": 0.5, "odds": 2.0},
        {"match_id": "m1", "p": 0.5, "odds": 2.0},
    ])
    assert cov.shape == (2, 2)
    assert cov[0, 0] == pytest.approx(1.0)
    assert cov[0, 1] == pytest.approx(0.7)
    assert cov[1, 0] == pytest.approx(0.7)


def test_cov_matrix_different_matches_are_uncorrelated():
    cov = build_covariance_matrix([
        {"match_id": "m1", "p": 0.5, "odds": 2.0},
        {"match_id": "m2", "p": 0.5, "odds": 2.0},
    ])
    assert cov[0, 1] == 0.0


def test_cov_matrix_no_match_info_each_bet_separate():
    cov = build_covariance_matrix([{"p": 0.5, "odds": 2.0}, {"p": 0.5, "odds": 2.0}])
    assert cov[0, 1] == 0.0
    assert cov[0, 0] == pytest.approx(1.0)


def test_cov_matrix_home_away_fallback_groups_bets():
    cov = build_covariance_matrix([
        {"home": "A", "away": "B", "p": 0.5, "odds": 2.0},
        {"home": "A", "away": "B", "p": 0.5, "odds": 2.0},
    ])
    assert cov[0, 1] == pytest.approx(0.7)


def test_cov_matrix_invalid_fields_use_defaults():
    cov = build_covariance_matrix([{"p": "bad", "odds": object()}])
    # fallback p=0.5, odds=2.0 → var = 1.0
    assert cov[0, 0] == pytest.approx(1.0)


def test_cov_matrix_n_larger_than_signals_pads_with_defaults():
    cov = build_covariance_matrix([{"p": 0.6, "odds": 3.0}], n=3)
    assert cov.shape == (3, 3)
    # var señal = 0.6*0.4*9 = 2.16; huecos → 1.0
    assert cov[0, 0] == pytest.approx(2.16)
    assert cov[1, 1] == pytest.approx(1.0)
    assert cov[2, 2] == pytest.approx(1.0)


def test_cov_matrix_custom_probabilities():
    cov = build_covariance_matrix([
        {"match_id": "x", "p": 0.6, "odds": 3.0},
        {"match_id": "x", "p": 0.6, "odds": 3.0},
    ])
    var = 0.6 * 0.4 * 9.0
    assert cov[0, 0] == pytest.approx(var)
    assert cov[0, 1] == pytest.approx(0.7 * var)
