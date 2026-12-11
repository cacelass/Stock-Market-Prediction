"""Tests for incremental adapt-paper pass (pass2).

Covers:
- 2406.06518v1: tabular jittering augmentation for minority class
- 2610.20366v2: regime confirmation filter (false-alarm / detection-delay tradeoff)
"""

import numpy as np
import pandas as pd

from inversion.features.imbalance_handler import handle_class_imbalance
from inversion.features.regime_detection import confirm_regimes


def test_jitter_balances_and_preserves_shape():
    rng = np.random.default_rng(0)
    X_major = rng.normal(0, 1, size=(100, 4))
    X_minor = rng.normal(2, 1, size=(20, 4))
    X = np.vstack([X_major, X_minor])
    y = np.array([0] * 100 + [1] * 20)

    Xr, yr = handle_class_imbalance(X, y, method="jitter", noise_scale=0.02, random_state=42)

    assert len(Xr) == len(yr)
    assert (yr == 0).sum() == (yr == 1).sum() == 100
    # synthetic rows should be close to minority distribution, not identical copies
    synth = Xr[yr == 1]
    assert synth.shape == (100, 4)
    assert not np.allclose(synth[:20], synth[20:40])


def test_jitter_deterministic_and_finite():
    X = np.arange(30, dtype=float).reshape(10, 3)
    y = np.array([0, 0, 0, 0, 0, 0, 0, 1, 1, 1])
    X1, y1 = handle_class_imbalance(X, y, method="jitter", noise_scale=0.01, random_state=7)
    X2, y2 = handle_class_imbalance(X, y, method="jitter", noise_scale=0.01, random_state=7)
    np.testing.assert_array_equal(y1, y2)
    np.testing.assert_allclose(X1, X2)
    assert np.isfinite(X1).all()


def test_confirm_regimes_filters_false_alarm_flips():
    raw = pd.Series(["bull", "bear", "bull", "bull", "bull", "neutral", "bull"])
    confirmed = confirm_regimes(raw, min_run=2)
    # single-bar bear flip should be suppressed; sustained bull remains
    assert confirmed.tolist() == ["bull", "bull", "bull", "bull", "bull", "bull", "bull"]


def test_confirm_regimes_accepts_persistent_switch():
    raw = pd.Series(["bull", "bull", "bear", "bear", "bear", "bear"])
    confirmed = confirm_regimes(raw, min_run=3)
    # switch confirmed at 3rd consecutive bear
    assert confirmed.tolist() == ["bull", "bull", "bull", "bull", "bear", "bear"]


def test_confirm_regimes_min_run_one_is_identity():
    raw = pd.Series(["bull", "bear", "neutral", "bull"])
    confirmed = confirm_regimes(raw, min_run=1)
    pd.testing.assert_series_equal(confirmed, raw)
