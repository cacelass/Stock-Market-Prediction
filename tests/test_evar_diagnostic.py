"""Tests de los diagnósticos EVaR entrópico y expectile (evt.py).

Papers: 1708.05713v1 (EVaR entrópico, cota coherente >= VaR/CVaR) y
2507.13391v1 (expectile como medida de cola; allí lo abrevian EVaR, aquí
``empirical_expectile`` para no chocar con el entrópico).

Convención: pérdidas positivas = pérdida (la del módulo). Los retornos se
convierten con ``empirical_evar_from_returns`` (losses = -returns). VaR/ES de
referencia se calculan sobre la MISMA muestra sin filtrar negativos, porque
``empirical_var_es`` descarta las pérdidas < 0 y no sería comparable.
ES sigue siendo la métrica primaria; esto solo verifica los diagnósticos.
"""

import numpy as np
import pytest

from inversion.risk.evt import (
    empirical_evar,
    empirical_evar_from_returns,
    empirical_expectile,
    empirical_var_es,
)


def _var_es(losses: np.ndarray, q: float) -> tuple[float, float]:
    var = float(np.quantile(losses, q))
    es = float(np.mean(losses[losses >= var]))
    return var, es


def _samples():
    rng = np.random.default_rng(42)
    normal_returns = rng.normal(0.0, 0.02, size=2000)
    heavy_returns = rng.standard_t(df=3, size=2000) * 0.01
    return {"normal": normal_returns, "heavy_t3": heavy_returns}


def test_evar_ge_es_ge_var_normal_and_heavy_tailed():
    # Orden garantizado por la cota de Chernoff: EVaR >= CVaR >= VaR.
    for name, returns in _samples().items():
        losses = -returns
        for confidence in (0.90, 0.95, 0.99):
            evar = empirical_evar(losses, confidence)
            var, es = _var_es(losses, confidence)
            assert evar >= es, f"{name}@{confidence}: EVaR {evar} < ES {es}"
            assert es >= var, f"{name}@{confidence}: ES {es} < VaR {var}"


def test_evar_from_returns_matches_negated_losses():
    for returns in _samples().values():
        for confidence in (0.90, 0.95, 0.99):
            assert empirical_evar_from_returns(returns, confidence) == \
                pytest.approx(empirical_evar(-returns, confidence), rel=1e-12)


def test_evar_monotone_in_confidence():
    losses = -_samples()["normal"]
    values = [empirical_evar(losses, c) for c in (0.80, 0.90, 0.95, 0.99)]
    assert values == sorted(values)
    assert len(set(values)) == len(values)  # estrictamente creciente aquí


def test_evar_deterministic_and_permutation_invariant():
    losses = -_samples()["heavy_t3"]
    first = empirical_evar(losses, 0.95)
    assert empirical_evar(losses, 0.95) == first
    shuffled = np.random.default_rng(7).permutation(losses)
    assert empirical_evar(shuffled, 0.95) == pytest.approx(first, rel=1e-9)


def test_evar_homogeneous_and_translation():
    losses = -_samples()["normal"]
    base = empirical_evar(losses, 0.95)
    assert empirical_evar(2.0 * losses, 0.95) == pytest.approx(2.0 * base, rel=1e-9)
    assert empirical_evar(losses + 0.01, 0.95) == pytest.approx(base + 0.01, rel=1e-9)


def test_evar_constant_returns_and_losses():
    # Degenerada: EVaR = VaR = ES = la constante, a cualquier nivel.
    for confidence in (0.90, 0.95, 0.99):
        assert empirical_evar(np.full(100, 0.03), confidence) == pytest.approx(0.03)
        assert empirical_evar_from_returns(np.full(100, 0.01), confidence) == \
            pytest.approx(-0.01)


def test_evar_small_n_and_nonfinite():
    # n=1: degenerada. Muestra pequeña repetida con máximo frecuente:
    # el ínfimo tiende al máximo (0.5) y sigue >= ES = VaR = 0.5.
    assert empirical_evar(np.array([0.02]), 0.95) == pytest.approx(0.02)
    losses = np.array([0.01, 0.02, 0.5, 0.1, 0.03] * 4)
    evar = empirical_evar(losses, 0.95)
    _, es = _var_es(losses, 0.95)
    assert evar >= es
    assert evar == pytest.approx(0.5, abs=1e-3)
    # No finitos se descartan: mismo resultado que sin ellos.
    clean = -_samples()["normal"]
    dirty = np.concatenate([clean, [np.inf, -np.inf, np.nan]])
    assert empirical_evar(dirty, 0.95) == empirical_evar(clean, 0.95)


def test_evar_invalid_input_raises():
    losses = np.array([0.01, 0.02, 0.03])
    for bad in (0.0, 1.0, 1.5, -0.1, np.nan):
        with pytest.raises(ValueError, match="confidence"):
            empirical_evar(losses, bad)
    with pytest.raises(ValueError, match="sin observaciones"):
        empirical_evar(np.array([]), 0.95)
    with pytest.raises(ValueError, match="sin observaciones"):
        empirical_evar(np.array([np.nan, np.inf]), 0.95)


def test_evar_ge_empirical_var_es_on_positive_losses():
    # Con pérdidas >= 0, empirical_var_es no filtra nada: comparación directa
    # contra la API existente (que se conserva intacta).
    rng = np.random.default_rng(3)
    losses = np.abs(rng.standard_t(df=3, size=800)) * 0.01
    emp = empirical_var_es(losses, q=0.95)
    assert emp is not None
    evar = empirical_evar(losses, 0.95)
    assert evar >= emp["es_q"] >= emp["var_q"]


def test_expectile_half_is_mean_and_monotone_in_tau():
    rng = np.random.default_rng(42)
    losses = -rng.normal(0.0, 0.02, size=2000)
    assert empirical_expectile(losses, 0.5) == pytest.approx(float(losses.mean()), abs=1e-8)
    values = [empirical_expectile(losses, tau) for tau in (0.5, 0.9, 0.95, 0.99)]
    assert values == sorted(values)
    assert values[1] > values[0]  # tau > 0.5 queda sobre la media
    assert max(values) <= float(losses.max())
    assert empirical_expectile(losses, 0.95) == empirical_expectile(losses, 0.95)


def test_expectile_heavy_tail_constant_and_invalid():
    rng = np.random.default_rng(5)
    losses = np.abs(rng.standard_t(df=3, size=1000)) * 0.01
    e95 = empirical_expectile(losses, 0.95)
    assert float(losses.mean()) < e95 <= float(losses.max())
    assert empirical_expectile(np.full(50, 0.03), 0.95) == pytest.approx(0.03)
    assert empirical_expectile(np.array([0.02]), 0.95) == pytest.approx(0.02)
    for bad in (0.0, 1.0, 2.0, np.nan):
        with pytest.raises(ValueError, match="tau"):
            empirical_expectile(losses, bad)
    with pytest.raises(ValueError, match="sin observaciones"):
        empirical_expectile(np.array([]), 0.95)
