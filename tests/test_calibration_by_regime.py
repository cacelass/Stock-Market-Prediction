"""CAL-009: tests deterministas de la calibración condicional por régimen.

Datos sintéticos con pendiente conocida: un segmento sobreconfiado (a<1) y otro
infraconfiado (a>1) deben recuperarse, y el bootstrap clusterizado debe ser
reproducible con la misma seed.
"""

import numpy as np
import pandas as pd

from inversion.calibration.regime_calibration import (
    apply_recalibration,
    bootstrap_slope_distribution,
    cross_fold_compare,
    fit_recalibration,
    summarize_slope,
)


def _synthetic_segment(n: int = 4000, slope_true: float = 1.0, intercept_true: float = 0.0, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """p = sigmoide(z) pero el outcome real sigue sigmoide(a·z + b)."""
    rng = np.random.default_rng(seed)
    z = rng.normal(0.0, 1.5, n)
    p = 1.0 / (1.0 + np.exp(-z))
    q = 1.0 / (1.0 + np.exp(-(slope_true * z + intercept_true)))
    y = rng.binomial(1, q)
    return p, y


def test_recovers_overconfident_segment() -> None:
    p, y = _synthetic_segment(slope_true=0.5, seed=1)
    a, _ = fit_recalibration(p, y)
    assert a < 1.0
    assert abs(a - 0.5) < 0.1


def test_recovers_underconfident_segment() -> None:
    p, y = _synthetic_segment(slope_true=2.0, seed=2)
    a, _ = fit_recalibration(p, y)
    assert a > 1.0
    assert abs(a - 2.0) < 0.15


def test_identity_recalibration() -> None:
    p = np.array([0.1, 0.4, 0.7, 0.9])
    np.testing.assert_allclose(apply_recalibration(p, 1.0, 0.0), p)


def test_bootstrap_reproducible_with_seed() -> None:
    p, y = _synthetic_segment(n=600, slope_true=1.5, seed=3)
    clusters = np.repeat(np.arange(60), 10)
    boot_a = bootstrap_slope_distribution(p, y, clusters, n_boot=100, seed=7)
    boot_b = bootstrap_slope_distribution(p, y, clusters, n_boot=100, seed=7)
    np.testing.assert_array_equal(boot_a, boot_b)
    boot_c = bootstrap_slope_distribution(p, y, clusters, n_boot=100, seed=8)
    assert not np.array_equal(boot_a, boot_c, equal_nan=True)


def test_significant_slope_excludes_one() -> None:
    p, y = _synthetic_segment(n=4000, slope_true=0.5, seed=4)
    dates = np.repeat(np.arange(200), 20)
    tickers = np.repeat(["AAA", "BBB"], 2000)
    summary = summarize_slope(p, y, dates, tickers, n_boot=100, seed=5)
    assert summary.slope < 1.0
    assert summary.significant
    assert summary.ci_hi < 1.0


def test_cross_fold_compare_never_uses_fold_zero() -> None:
    rng = np.random.default_rng(0)
    rows = []
    for fold in range(3):
        n = 300
        p = rng.uniform(0.2, 0.8, n)
        y = rng.binomial(1, p)
        rows.append(
            pd.DataFrame(
                {
                    "timestamp": [f"2020-{fold}-{i:04d}" for i in range(n)],
                    "ticker": "AAA",
                    "fold": fold,
                    "p": p,
                    "y": y,
                    "segment": "bull|liquid",
                }
            )
        )
    oos = pd.concat(rows, ignore_index=True)
    result = cross_fold_compare(oos, min_fit_n=50, n_boot=20, seed=0)
    assert set(result.per_fold["fold"].unique()) == {1, 2}
    assert set(result.pooled["method"]) == {"raw", "platt", "segment"}
