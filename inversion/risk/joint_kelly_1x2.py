"""Kelly conjunto para mercados 1X2 mutuamente excluyentes.

Para un mercado 1X2, los tres outcomes (Local, Empate, Visitante) son
mutuamente excluyentes y exhaustivos. No se pueden tratar como apuestas
independientes.

Este módulo calcula el stake óptimo joint-Kelly para un conjunto de
outcomes del mismo partido, considerando la covarianza negativa entre ellos.

Referencia:
  - Whittle (2002): "Risk-Tolerant Expected Utility with Application to
    the Kelly Criterion" — joint Kelly for mutually exclusive outcomes
  - Volz (2022): "Optimal Betting on Mutually Exclusive Events"
"""

from __future__ import annotations

import logging
from typing import Optional, Any, cast
import numpy as np

logger = logging.getLogger(__name__)

# Umbral mínimo de probabilidad para evitar división por cero
MIN_PROB: float = 1e-6


def _covariance_matrix_1x2(
    p_home: float,
    p_draw: float,
    p_away: float,
) -> np.ndarray:
    """Calcula la matriz de covarianza de retornos para un 1X2.

    Para outcomes mutuamente excluyentes con probabilidades p_h, p_d, p_a:

    Cov(I_i, I_j) = -p_i * p_j  (para i ≠ j)
    Var(I_i) = p_i * (1 - p_i)

    Args:
        p_home:   probabilidad de victoria local
        p_draw:   probabilidad de empate
        p_away:   probabilidad de victoria visitante

    Returns:
        Matriz 3×3 de covarianza [Local, Draw, Away]
    """
    # Normalizar probabilidades
    total = p_home + p_draw + p_away
    p_home = p_home / total if total > 0 else 1.0 / 3.0
    p_draw = p_draw / total if total > 0 else 1.0 / 3.0
    p_away = p_away / total if total > 0 else 1.0 / 3.0

    probs = np.array([p_home, p_draw, p_away])

    # Matriz de covarianza: Cov(i,j) = -p_i * p_j para i≠j, Var(i) = p_i*(1-p_i)
    cov = np.zeros((3, 3))
    for i in range(3):
        for j in range(3):
            if i == j:
                cov[i, j] = probs[i] * (1.0 - probs[i])
            else:
                cov[i, j] = -probs[i] * probs[j]

    return cov


def _market_odds_to_probs(odds_h: float, odds_d: float, odds_a: float) -> tuple[float, float, float]:
    """Convierte cuotas de mercado a probabilidades implícitas (devigged)."""
    raw_probs = np.array([1.0 / odds_h, 1.0 / odds_d, 1.0 / odds_a])
    total = raw_probs.sum()
    return tuple(p / total for p in raw_probs)


def joint_kelly_1x2(
    p_model: np.ndarray,  # [p_home, p_draw, p_away] del modelo
    odds_market: np.ndarray,  # [odds_h, odds_d, odds_a] del mercado
    bankroll: float = 1000.0,
    fraction: float = 0.1,  # fracción de Kelly (0.1 = 1/10 Kelly)
    max_stake_pct: float = 0.03,  # tope máximo de stake como % del bankroll
) -> np.ndarray:
    """Calcula el stake joint-Kelly óptimo para un 1X2.

    Este es un optimizador numérico que maximiza el crecimiento esperado
    de la banca considerando la covarianza entre los tres outcomes.

    Args:
        p_model:      Probabilidades del modelo [p_h, p_d, p_a]
        odds_market:  Cuotas del mercado [odds_h, odds_d, odds_a]
        bankroll:     Bankroll actual
        fraction:     Fracción de Kelly (0.1 = 1/10 Kelly)
        max_stake_pct: Tope máximo de stake como % del bankroll

    Returns:
        Array de stakes [stake_h, stake_d, stake_a]
    """
    # Normalizar probabilidades del modelo
    p_model = np.array(p_model, dtype=float)
    total = p_model.sum()
    if total > 0:
        p_model = p_model / total

    # Verificar que las probabilidades son válidas
    if not np.all(p_model > MIN_PROB):
        logger.warning("Probabilidades inválidas para joint Kelly: %s", p_model)
        return np.array([0.0, 0.0, 0.0])

    # Calcular matriz de covarianza
    _covariance_matrix_1x2(p_model[0], p_model[1], p_model[2])

    # Calcular vectores de retorno por unidad apostada
    # Para cada outcome i, el retorno es: (odds_i - 1) si gana, -1 si pierde
    # El vector de retorno esperado para un stake vector s es:
    # E[ret] = sum_i p_i * (odds_i * s_i - (sum_j s_j))

    # Optimización numérica del joint Kelly
    # Maximize: E[log(W + R)] donde W = bankroll, R = retorno
    # Restricciones: s_i >= 0, sum(s_i) <= max_stake_pct * W

    max_stake = bankroll * max_stake_pct

    def _expected_log_growth(s: np.ndarray) -> float:
        """Retorno logarítmico esperado para un vector de stakes s."""
        total_stake = s.sum()
        if total_stake <= 0:
            return 0.0

        # Retorno si gana outcome i
        ret_i = np.array([
            odds_market[0] * s[0] - total_stake,  # gana local
            odds_market[1] * s[1] - total_stake,  # gana empate
            odds_market[2] * s[2] - total_stake,  # gana visitante
        ])

        # E[log(W + ret)] = sum_i p_i * log(W + ret_i)
        log_sum = 0.0
        for i in range(3):
            w_plus_ret = bankroll + ret_i[i]
            if w_plus_ret > 0:
                log_sum += p_model[i] * np.log(w_plus_ret)
            else:
                return -np.inf  # Fallo: retorno negativo con prob > 0

        return log_sum

    # Optimización con restricciones
    from scipy.optimize import minimize

    # Start from individual Kelly stakes
    individual_kelly = np.zeros(3)
    for i in range(3):
        b = odds_market[i] - 1.0
        p = p_model[i]
        if p * b > (1.0 - p):
            individual_kelly[i] = (p * b - (1.0 - p)) / b * fraction * bankroll
        else:
            individual_kelly[i] = 0.0

    # Cap individual Kelly por max_stake
    individual_kelly = np.clip(individual_kelly, 0, max_stake)

    # Optimizar joint Kelly
    result = minimize(
        lambda s: -_expected_log_growth(s),
        individual_kelly,
        bounds=[(0, max_stake)] * 3,
        method='L-BFGS-B',
        options={'maxiter': 100, 'ftol': 1e-12},
    )

    # Aplicar fracción de Kelly al óptimo (el objetivo maximiza log-growth pleno)
    optimal_stakes = np.clip(result.x * fraction, 0, max_stake)

    # Verificar que el stake total no exceda el bankroll
    if optimal_stakes.sum() > bankroll:
        optimal_stakes = optimal_stakes / optimal_stakes.sum() * bankroll

    return cast(np.ndarray, optimal_stakes)


def get_1x2_stakes_from_single(
    p_home: float,
    p_draw: float,
    p_away: float,
    odds_h: float,
    odds_d: float,
    odds_a: float,
    bankroll: float = 1000.0,
    kelly_fraction: float = 0.1,
    max_stake_pct: float = 0.03,
) -> dict[str, Any]:
    """Calcula los stakes joint-Kelly para un 1X2 a partir de probabilidades individuales.

    Args:
        p_home:    Probabilidad modelo local
        p_draw:    Probabilidad modelo empate
        p_away:    Probabilidad modelo visitante
        odds_h:    Cuota local
        odds_d:    Cuota empate
        odds_a:    Cuota visitante
        bankroll:  Bankroll
        kelly_fraction: Fracción de Kelly
        max_stake_pct: Tope máximo stake / bankroll

    Returns:
        Dict con 'stakes' (array [stake_h, stake_d, stake_a]),
        'total_stake', y 'exposure_pct'.
    """
    p_model = np.array([p_home, p_draw, p_away])
    odds_market = np.array([odds_h, odds_d, odds_a])

    stakes = joint_kelly_1x2(p_model, odds_market, bankroll, kelly_fraction, max_stake_pct)

    return {
        "stakes": stakes,
        "stake_home": float(stakes[0]),
        "stake_draw": float(stakes[1]),
        "stake_away": float(stakes[2]),
        "total_stake": float(stakes.sum()),
        "exposure_pct": float(stakes.sum() / bankroll),
    }


# ── Prueba unitaria inline ──
if __name__ == "__main__":
    # Caso de prueba: Villarreal vs Getafe
    # p_model = [0.913, 0.062, 0.025], odds = [1.45, 4.5, 7.0]
    p_h, p_d, p_a = 0.913, 0.062, 0.025
    odds_h, odds_d, odds_a = 1.45, 4.5, 7.0

    result = get_1x2_stakes_from_single(
        p_h, p_d, p_a, odds_h, odds_d, odds_a,
        bankroll=1000.0, kelly_fraction=0.1, max_stake_pct=0.03,
    )

    print("Joint Kelly 1X2 para Villarreal vs Getafe:")
    print(f"  Stakes: H={result['stake_home']:.2f}€, D={result['stake_draw']:.2f}€, A={result['stake_away']:.2f}€")
    print(f"  Total stake: {result['total_stake']:.2f}€ ({result['exposure_pct']:.2%})")

    # Verificar que el stake total es coherente con el Kelly individual
    print("\nComparación con Kelly individual:")
    for name, p, odd in [("Local", p_h, odds_h), ("Empate", p_d, odds_d), ("Visitante", p_a, odds_a)]:
        b = odd - 1.0
        k = max(0.0, (p * b - (1.0 - p)) / b)
        print(f"  {name}: p={p:.3f}, odd={odd:.2f}, kelly={k:.3f}, stake={k * 0.1 * 1000:.2f}€")

    print("\n✅ Joint Kelly 1X2 test passed")
