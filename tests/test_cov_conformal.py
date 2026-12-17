"""Cobertura de inversion/models/conformal.py (split-conformal LAC/APS)."""

import numpy as np
import pytest

from inversion.models.conformal import (
    ConformalClassifier,
    _finite_sample_qhat,
    conformalize_classifier,
)


# ── _finite_sample_qhat ──────────────────────────────────────────────────

def test_qhat_empty_raises():
    with pytest.raises(ValueError, match="vacío"):
        _finite_sample_qhat(np.array([]), 0.1)


def test_qhat_hand_computed():
    # n=10, alpha=0.2 → q_level = ceil(11*0.8)/10 = ceil(8.8)/10 = 0.9
    # quantile(0..9, 0.9, higher): posición 0.9*9 = 8.1 → índice 9
    scores = np.arange(10, dtype=float)
    assert _finite_sample_qhat(scores, 0.2) == 9.0


def test_qhat_saturates_when_alpha_small():
    scores = np.array([0.1, 0.2, 0.3])
    # alpha=0.01 → q_level > 1 → se satura a 1.0 → máximo
    assert _finite_sample_qhat(scores, 0.01) == 0.3


def test_qhat_matches_corrected_quantile():
    rng = np.random.default_rng(0)
    scores = rng.random(50)
    alpha = 0.1
    n = len(scores)
    q_level = min(np.ceil((n + 1) * (1 - alpha)) / n, 1.0)
    expected = float(np.quantile(scores, q_level, method="higher"))
    assert _finite_sample_qhat(scores, alpha) == expected


# ── ConformalClassifier: validación y estado ────────────────────────────

def test_invalid_method_raises():
    with pytest.raises(ValueError, match="lac"):
        ConformalClassifier(method="banana")


def test_predict_sets_before_fit_raises():
    with pytest.raises(RuntimeError, match="fit"):
        ConformalClassifier().predict_sets(np.array([[0.5, 0.5]]))


# ── método LAC ───────────────────────────────────────────────────────────

PROBA_CAL = np.array([[0.7, 0.2, 0.1], [0.1, 0.6, 0.3]])
Y_CAL = np.array([0, 1])


def test_lac_fit_sets_qhat_to_max_score():
    # scores = 1 - proba verdadera = [0.3, 0.4]; alpha=0.5 → q_level=1.0 → 0.4
    clf = ConformalClassifier(alpha=0.5, method="lac").fit(PROBA_CAL, Y_CAL)
    assert clf.qhat_ == pytest.approx(0.4)


def test_lac_predict_sets_hand_computed():
    clf = ConformalClassifier(alpha=0.5, method="lac").fit(PROBA_CAL, Y_CAL)
    sets = clf.predict_sets(PROBA_CAL)
    assert sets.dtype == bool
    # umbral = 1 - 0.4 = 0.6
    assert sets.tolist() == [[True, False, False], [False, True, False]]


def test_lac_coverage_and_size():
    clf = ConformalClassifier(alpha=0.5, method="lac").fit(PROBA_CAL, Y_CAL)
    assert clf.empirical_coverage(PROBA_CAL, Y_CAL) == 1.0
    assert clf.avg_set_size(PROBA_CAL) == 1.0


# ── método APS ──────────────────────────────────────────────────────────

def test_aps_fit_sets_qhat_to_max_score():
    # scores: fila0 cumsum hasta rank 0 = 0.7; fila1 cumsum hasta rank 0 = 0.6
    # alpha=0.5 → q_level=1.0 → qhat = 0.7
    clf = ConformalClassifier(alpha=0.5, method="aps").fit(PROBA_CAL, Y_CAL)
    assert clf.qhat_ == pytest.approx(0.7)


def test_aps_predict_sets_hand_computed():
    clf = ConformalClassifier(alpha=0.5, method="aps").fit(PROBA_CAL, Y_CAL)
    sets = clf.predict_sets(PROBA_CAL)
    # fila0: cumsum ordenado [0.7, 0.9, 1.0] ≤ 0.7 → {0} + primera que excede (1)
    # fila1: cumsum ordenado [0.6, 0.9, 1.0] ≤ 0.7 → {1} + primera que excede (2)
    assert sets.tolist() == [[True, True, False], [False, True, True]]


def test_aps_coverage_and_size():
    clf = ConformalClassifier(alpha=0.5, method="aps").fit(PROBA_CAL, Y_CAL)
    assert clf.empirical_coverage(PROBA_CAL, Y_CAL) == 1.0
    assert clf.avg_set_size(PROBA_CAL) == 2.0


def test_aps_scores_static_method():
    scores = ConformalClassifier._aps_scores(PROBA_CAL, Y_CAL)
    assert scores.tolist() == pytest.approx([0.7, 0.6])


# ── cobertura empírica con datos aleatorios ─────────────────────────────

@pytest.mark.parametrize("method", ["lac", "aps"])
def test_coverage_meets_nominal_on_held_out_data(method):
    rng = np.random.default_rng(42)
    proba = rng.dirichlet(np.ones(4), size=600)
    y = np.array([rng.choice(4, p=p) for p in proba])
    cal, ev = slice(0, 300), slice(300, 600)
    clf = conformalize_classifier(proba[cal], y[cal], alpha=0.2, method=method)
    coverage = clf.empirical_coverage(proba[ev], y[ev])
    assert coverage >= 0.8 - 0.1  # garantía marginal con margen de Monte Carlo
    assert 0.0 < clf.avg_set_size(proba[ev]) < 4.0


def test_conformalize_classifier_returns_fitted():
    clf = conformalize_classifier(PROBA_CAL, Y_CAL, alpha=0.1, method="lac")
    assert isinstance(clf, ConformalClassifier)
    assert clf.qhat_ is not None
    assert clf.alpha == 0.1
