"""Diagnóstico de sobreajuste de backtests: PBO y Deflated Sharpe Ratio.

- **PBO** (Bailey et al., 2017): probabilidad de que la configuración elegida
  como mejor en un subconjunto de la historia quede por debajo de la mediana
  en el resto. CSCV: se parte el tiempo en S bloques y se prueban todas las
  combinaciones de S/2 bloques train / S/2 test.
- **DSR** (Bailey & López de Prado, 2014): Sharpe deflactado por el número de
  configuraciones probadas, la selección y la no normalidad.

Las entradas son retornos por periodo (no anualizados) de N configuraciones.
"""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np
from typing import Any
__all__ = ["deflated_sharpe_ratio", "probability_backtest_overfitting"]


def _sharpe(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    sd = float(np.std(x, ddof=1))
    return float(np.mean(x) / sd) if sd > 0 else 0.0


def deflated_sharpe_ratio(
    returns: np.ndarray,
    n_trials: int,
    *,
    benchmark_sr: float = 0.0,
) -> dict[str, Any]:
    """Sharpe deflactado por múltiples pruebas.

    ``returns`` es la serie de retornos por periodo de la estrategia elegida.
    ``n_trials`` es el número de configuraciones evaluadas. Devuelve el Sharpe
    observado, el Sharpe esperado del mejor bajo la nula y el DSR (0–1); un DSR
    bajo indica que el Sharpe no sobrevive a la selección.
    """
    x = np.asarray(returns, dtype=float)
    x = x[np.isfinite(x)]
    T = len(x)
    if T < 10:
        raise ValueError("se necesitan al menos 10 retornos")
    if n_trials < 1:
        raise ValueError("n_trials debe ser >=1")

    from scipy import stats as st

    sr = _sharpe(x)
    skew = float(st.skew(x, bias=False))
    kurt = float(st.kurtosis(x, fisher=False, bias=False))
    var_sr = (1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr ** 2) / (T - 1)
    var_sr = max(var_sr, 1e-18)

    if n_trials == 1:
        sr0 = 0.0
    else:
        gamma = 0.5772156649  # Euler-Mascheroni
        z1 = st.norm.ppf(1.0 - 1.0 / n_trials)
        z2 = st.norm.ppf(1.0 - 1.0 / (n_trials * math.e))
        sr0 = math.sqrt(var_sr) * ((1.0 - gamma) * z1 + gamma * z2)

    denom = math.sqrt(max(1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr ** 2, 1e-18))
    dsr = float(st.norm.cdf((sr - sr0) * math.sqrt(T - 1) / denom))
    return {
        "sharpe": round(sr, 4),
        "sr_expected_max_null": round(sr0, 4),
        "dsr": round(dsr, 4),
        "n_obs": T,
        "n_trials": int(n_trials),
        "skew": round(skew, 3),
        "kurtosis": round(kurt, 3),
    }


def probability_backtest_overfitting(
    returns: np.ndarray,
    *,
    n_splits: int = 8,
) -> dict[str, Any]:
    """PBO por CSCV.

    ``returns`` es (T, N): retornos por periodo de N configuraciones. Se parte
    el tiempo en ``n_splits`` bloques contiguos; para cada combinación de
    ``n_splits/2`` bloques de train, se elige la mejor configuración por Sharpe
    y se mira su percentil en test. PBO = fracción de combinaciones en las que
    la elegida queda por debajo de la mediana en test.
    """
    R = np.asarray(returns, dtype=float)
    if R.ndim != 2:
        raise ValueError("returns debe ser (T, N)")
    T, N = R.shape
    if N < 2:
        raise ValueError("se necesitan al menos 2 configuraciones")
    if n_splits % 2 != 0 or n_splits < 4:
        raise ValueError("n_splits debe ser par y >=4")
    if T < n_splits * 5:
        raise ValueError("muy pocos periodos para el número de bloques")

    # bloques contiguos de tamaño casi igual
    bounds = np.linspace(0, T, n_splits + 1, dtype=int)
    blocks = [np.arange(bounds[i], bounds[i + 1]) for i in range(n_splits)]
    half = n_splits // 2
    overfit = 0
    combos = 0
    chosen_count = np.zeros(N, dtype=int)

    for train_blocks in combinations(range(n_splits), half):
        test_blocks = [i for i in range(n_splits) if i not in train_blocks]
        tr = np.concatenate([blocks[i] for i in train_blocks])
        te = np.concatenate([blocks[i] for i in test_blocks])
        sr_tr = np.array([_sharpe(R[tr, j]) for j in range(N)])
        sr_te = np.array([_sharpe(R[te, j]) for j in range(N)])
        best = int(np.argmax(sr_tr))
        chosen_count[best] += 1
        # percentil del elegido en test (0 = peor, 1 = mejor)
        pct = float(np.mean(sr_te <= sr_te[best]))
        if pct < 0.5:
            overfit += 1
        combos += 1

    return {
        "pbo": round(overfit / combos, 4),
        "n_combinations": combos,
        "chosen_frequency": [round(float(c / combos), 4) for c in chosen_count],
        "n_splits": n_splits,
        "n_obs": T,
        "n_configs": N,
    }
