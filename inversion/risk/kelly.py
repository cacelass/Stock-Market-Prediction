"""
Kelly fraccional, control de exposicion y Kelly con restriccion de riesgo (Boyd).

Adaptado de edgebet para trading/inversion.

GROWTH-003: kelly_risk_constrained() implementa el marco de Busseti & Boyd
(2016) para optimizar la fraccion de Kelly con restriccion de riesgo:
  max_f  G(f) − λ · R(f)
donde G(f) = E[log(1 + f·X)] es la tasa de crecimiento logaritmico y
R(f) es una medida de riesgo del drawdown del bankroll. λ controla la
aversion al riesgo: λ → 0 recupera Kelly puro; λ → ∞ tiende a f=0.
"""

from __future__ import annotations
import logging
from dataclasses import dataclass
from typing import Literal, cast

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Configuracion de tamano de posicion
KELLY_FRACTION:    float = 0.10   # 10% — fraccion conservadora de Kelly
MAX_POSITION_PCT:  float = 0.03   # max 3% bankroll por posicion
MIN_POSITION_PCT:  float = 0.005  # minimo 0.5% bankroll
MAX_EXPOSURE_PCT:  float = 0.15   # max 15% bankroll expuesto total

# Stakes de apuesta consumidos por kelly_market.py. Restaurados con los
# valores vigentes desde 5c653c4 (ver docstring de kelly_market.py):
MAX_STAKE_PCT:     float = 0.03   # cap 3% bankroll por apuesta
MIN_STAKE_PCT:     float = 0.005  # minimo 0.5% bankroll por apuesta activa


def kelly_position_pct(
    p_model: float,
    price_ratio: float,
    fraction: float = KELLY_FRACTION,
    confidence: str = "MEDIA",
) -> float:
    """
    Porcentaje del bankroll para una posicion segun Kelly fraccional.

    En trading: price_ratio = (1 + retorno_esperado). Si p_model=0.6 y
    el retorno esperado es +10%, price_ratio=1.1, y b=0.1.

    Args:
        p_model: probabilidad modelo de ganancia (0-1)
        price_ratio: ratio precio/retorno (equivalente a odds decimal)
        fraction: fraccion de Kelly (default 0.10 = quarter Kelly)
        confidence: nivel de confianza (ALTA/MEDIA/BAJA)

    Returns:
        fraccion del bankroll para la posicion (0 si no hay edge)
    """
    if price_ratio <= 1.0:
        return 0.0
    b = price_ratio - 1.0
    f_full = (p_model * b - (1.0 - p_model)) / b
    if f_full <= 0:
        return 0.0
    conf_mult = {"ALTA": 1.0, "MEDIA": 0.85, "BAJA": 0.50}
    adjusted = f_full * fraction * conf_mult.get(confidence, 0.85)
    return float(np.clip(adjusted, MIN_POSITION_PCT, MAX_POSITION_PCT))


def kelly_position_abs(
    p_model: float,
    price_ratio: float,
    bankroll: float,
    fraction: float = KELLY_FRACTION,
    confidence: str = "MEDIA",
) -> float:
    """Tamano absoluto de la posicion en euros."""
    return kelly_position_pct(p_model, price_ratio, fraction, confidence) * bankroll


def apply_kelly_to_positions(
    positions_df: pd.DataFrame,
    bankroll: float,
    fraction: float = KELLY_FRACTION,
    confidence_col: str = "confidence",
) -> pd.DataFrame:
    """
    Aplica Kelly fraccional a un DataFrame de senales de trading.

    Args:
        positions_df: DataFrame con columnas p_model, price_ratio, signal
        bankroll: bankroll actual en euros
        fraction: fraccion de Kelly (default: KELLY_FRACTION=0.10)
        confidence_col: columna con nivel de confianza (ALTA/MEDIA/BAJA)
    """
    df = positions_df.copy()

    def _compute_kelly(row: pd.Series) -> float:
        if not row.get("signal", False):
            return 0.0
        p_use = row.get("p_conservative", row.get("p_model", 0.0))
        conf = row.get(confidence_col, "MEDIA")
        return kelly_position_pct(p_use, row.get("price_ratio", 0.0), fraction, conf)

    df["kelly_pct"] = df.apply(_compute_kelly, axis=1)
    df["position_size"] = df["kelly_pct"] * bankroll

    # Control de exposicion total del portfolio
    total = df["position_size"].sum()
    max_exp = bankroll * MAX_EXPOSURE_PCT
    if total > max_exp:
        logger.warning(
            "Exposicion portfolio %.2f€ > limite %.2f€ (%.0f%% bankroll) — escalando.",
            total, max_exp, MAX_EXPOSURE_PCT * 100
        )
        scale = max_exp / total
        df["kelly_pct"] = df["kelly_pct"] * scale
        df["position_size"] = df["position_size"] * scale

    # ev_per_unit calculado DESPUES del posible reescalado
    ev_col = df["ev"] if "ev" in df.columns else pd.Series(0.0, index=df.index)
    df["ev_per_unit"] = df["position_size"] * ev_col
    return df


# ═════════════════════════════════════════════════════════════════════════════
# GROWTH-003 — Risk-Constrained Kelly (Busseti, Ryu & Boyd 2016)
# ═════════════════════════════════════════════════════════════════════════════

@dataclass
class RiskConstrainedResult:
    """Resultado de kelly_risk_constrained()."""
    fraction_opt: float
    """Fraccion optima del bankroll por posicion."""
    growth: float
    """Tasa de crecimiento logaritmico: mean(log(1 + f·X))."""
    risk: float
    """Medida de riesgo usada (CVaR del drawdown o max drawdown)."""
    max_drawdown: float
    """Maximo drawdown de la trayectoria del bankroll."""
    full_kelly: float
    """Kelly fraccional sin restriccion de riesgo (λ=0)."""
    lambda_risk: float
    """Parametro λ usado."""
    risk_measure_name: str
    """Nombre de la medida de riesgo: 'cvar_drawdown' o 'max_drawdown'."""


def build_trading_returns(positions_df: pd.DataFrame) -> np.ndarray:
    """
    Construye vector de retornos por unidad apostada desde un DataFrame.

    Retorno neto por unidad = won * return_factor - 1.0
    (gana return_factor-1 si gana, pierde 1 si pierde).

    Args:
        positions_df: DataFrame con columnas 'return_factor' y 'won' (bool/int/str).

    Returns:
        np.ndarray con los retornos netos por posicion, en orden de fila.
    """
    if positions_df.empty:
        raise ValueError("positions_df esta vacio; no se pueden calcular retornos.")

    for col in ("return_factor", "won"):
        if col not in positions_df.columns:
            raise ValueError(f"Columna '{col}' requerida no encontrada en positions_df.")

    ret_factor = positions_df["return_factor"].to_numpy(dtype=float)
    won_raw = positions_df["won"]

    if won_raw.dtype == object or won_raw.dtype.name == "str":
        won = won_raw.astype(str).str.lower().isin({"true", "1", "yes"})
    else:
        won = won_raw.to_numpy(dtype=bool)

    if np.any(ret_factor <= 1.0):
        raise ValueError(
            f"Hay retornos factor <= 1.0 en el DataFrame (minimo {ret_factor.min():.2f}). "
            "Los retornos deben ser > 1.0."
        )

    return cast(np.ndarray, won * ret_factor - 1.0)


def _growth_rate(f: float, ret: np.ndarray) -> float:
    """G(f) = mean(log(1 + f * ret)) — tasa de crecimiento logaritmico."""
    vals = 1.0 + f * ret
    if np.any(vals <= 0):
        return -1e20
    return float(np.mean(np.log(vals)))


def _bankroll_trajectory(ret: np.ndarray, f: float,
                         initial: float = 1000.0) -> np.ndarray:
    """Simula la trayectoria del bankroll con fraccion f constante.

    Cada posicion: stake = f * bankroll; si gana: +stake*(return-1); si pierde: -stake.
    Equivalente: bankroll *= (1 + f * ret_i).
    """
    traj = np.empty(len(ret) + 1, dtype=np.float64)
    traj[0] = initial
    for i, r in enumerate(ret):
        traj[i + 1] = traj[i] * (1.0 + f * r)
        if traj[i + 1] <= 0:
            traj[i + 1] = 1e-12
    return traj


def _max_drawdown(traj: np.ndarray) -> float:
    """Maximo drawdown de una trayectoria de bankroll."""
    peak = np.maximum.accumulate(traj)
    dd = (peak - traj) / np.maximum(peak, 1e-12)
    return float(np.max(dd))


def _cvar_drawdown(ret: np.ndarray, f: float, alpha: float = 0.10,
                   initial: float = 1000.0, n_bootstrap: int = 1000,
                   seed: int = 42) -> float:
    """CVaR (Expected Shortfall) del max drawdown por bootstrap.

    Para una secuencia fija de retornos, el drawdown de la trayectoria es
    determinista dado f. Con bootstrap (remuestreo con reemplazo) simulamos
    trayectorias alternativas para estimar la distribucion del drawdown y
    calculamos su CVaR al nivel alpha.

    Si n_bootstrap <= 1, retorna el max drawdown determinista (sin incertidumbre).
    """
    if n_bootstrap <= 1:
        return _max_drawdown(_bankroll_trajectory(ret, f, initial))

    rng = np.random.default_rng(seed)
    n = len(ret)
    max_dds = np.empty(n_bootstrap, dtype=np.float64)
    for i in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        sampled = ret[idx]
        max_dds[i] = _max_drawdown(_bankroll_trajectory(sampled, f, initial))

    var_threshold = np.percentile(max_dds, (1.0 - alpha) * 100)
    tail = max_dds[max_dds >= var_threshold]
    if len(tail) == 0:
        return float(var_threshold)
    return float(np.mean(tail))


def kelly_risk_constrained(
    positions_df: pd.DataFrame | np.ndarray | None = None,
    returns: np.ndarray | None = None,
    lambda_risk: float = 0.5,
    risk_measure: Literal["cvar_drawdown", "max_drawdown"] = "max_drawdown",
    cvar_alpha: float = 0.10,
    n_bootstrap: int = 500,
    initial_bankroll: float = 1000.0,
    f_bounds: tuple[float, float] = (0.0, 0.15),
    seed: int = 42,
) -> RiskConstrainedResult:
    """
    Kelly con restriccion de riesgo (Busseti, Ryu & Boyd 2016).

    Resuelve:  max_f  G(f) − λ · R(f)
    donde G(f) = E[log(1 + f·X)] es la tasa de crecimiento logaritmico
    y R(f) es la medida de riesgo del drawdown del bankroll.

    Normalizacion de riesgo:
      R_norm(f) = R(f) / R(f_kelly), donde f_kelly es la fraccion de
      Kelly clasica de la secuencia observada. Asi R_norm(f_kelly) = 1.0
      y R_norm(0) = 0. Esto hace que λ sea adimensional con significado
      claro: λ=0 → Kelly puro; λ=1 → riesgo = crecimiento; λ>1 → riesgo
      domina.

    Referencia: Busseti, Ryu & Boyd (2016), "Risk-Constrained Kelly Gambling".
    Implementacion numerica via scipy.optimize.minimize_scalar (bounded).

    Args:
        positions_df: DataFrame con columnas 'return_factor' y 'won'. Alternativa a returns.
        returns: Vector de retornos netos por unidad (won*return_factor - 1).
        lambda_risk: Parametro de aversion al riesgo (λ ≥ 0, default 0.5).
                        λ=0 → Kelly puro; λ=0.5 → equilibrio moderado;
                        λ=1.0 → riesgo igual de importante que crecimiento;
                        λ>1.0 → muy conservador.
        risk_measure: 'max_drawdown' (determinista, rapido) o
                        'cvar_drawdown' (CVaR por bootstrap, como Boyd §4.1).
        cvar_alpha: Nivel de confianza para CVaR (default 0.10 = 90% CVaR).
        n_bootstrap: Replicas bootstrap para CVaR (0 o 1 = exacto).
        initial_bankroll: Bankroll inicial para simulacion.
        f_bounds: Rango de busqueda para f (min, max). Default (0.5%, 15%).
        seed: Semilla para reproducibilidad del bootstrap.

    Returns:
        RiskConstrainedResult con fraccion optima y metricas asociadas.

    Raises:
        ValueError: Si no se proporcionan datos o λ < 0.
    """
    from scipy.optimize import minimize_scalar

    if lambda_risk < 0:
        raise ValueError(f"lambda_risk debe ser >= 0, recibido: {lambda_risk}")

    # Construir vector de retornos
    if returns is not None:
        ret = np.asarray(returns, dtype=np.float64)
    elif positions_df is not None:
        ret = build_trading_returns(positions_df)
    else:
        raise ValueError("Se requiere 'positions_df' o 'returns'.")

    if len(ret) == 0:
        raise ValueError("El vector de retornos esta vacio.")

    # Kelly clasico de la secuencia observada (λ=0)
    full_kelly_res = minimize_scalar(
        lambda f: -_growth_rate(f, ret),
        bounds=f_bounds,
        method="bounded",
    )
    full_kelly = float(full_kelly_res.x)

    if lambda_risk == 0.0:
        # Sin restriccion de riesgo: Kelly puro
        traj = _bankroll_trajectory(ret, full_kelly, initial_bankroll)
        md = _max_drawdown(traj)
        g = _growth_rate(full_kelly, ret)
        return RiskConstrainedResult(
            fraction_opt=full_kelly,
            growth=g,
            risk=0.0,
            max_drawdown=md,
            full_kelly=full_kelly,
            lambda_risk=0.0,
            risk_measure_name=risk_measure,
        )

    # Pre-computar G(f_kelly) y R(f_kelly) para normalizar
    g_kelly = _growth_rate(full_kelly, ret)
    if risk_measure == "max_drawdown":
        r_kelly = _max_drawdown(
            _bankroll_trajectory(ret, full_kelly, initial_bankroll)
        )
    else:
        r_kelly = _cvar_drawdown(
            ret, full_kelly, alpha=cvar_alpha,
            initial=initial_bankroll, n_bootstrap=n_bootstrap, seed=seed,
        )

    def _objective(f: float) -> float:
        """min -(G_norm(f) - λ·R_norm(f)) = λ·R_norm(f) - G_norm(f).

        G_norm(f) = G(f) / G(f_kelly); R_norm(f) = R(f) / R(f_kelly).
        Asi ambas medidas estan en [0, ~1] y λ es adimensional.
        """
        g = _growth_rate(f, ret)
        if g_kelly < 1e-15:
            g_norm = 0.0
        else:
            g_norm = g / g_kelly

        if risk_measure == "max_drawdown":
            r_f = _max_drawdown(_bankroll_trajectory(ret, f, initial_bankroll))
        else:
            r_f = _cvar_drawdown(
                ret, f, alpha=cvar_alpha,
                initial=initial_bankroll, n_bootstrap=n_bootstrap, seed=seed,
            )
        r_norm = r_f / r_kelly if r_kelly > 1e-12 else 0.0

        return lambda_risk * r_norm - g_norm

    res = minimize_scalar(_objective, bounds=f_bounds, method="bounded")

    f_opt = float(res.x)
    g_opt = _growth_rate(f_opt, ret)

    if risk_measure == "max_drawdown":
        r_opt_raw = _max_drawdown(_bankroll_trajectory(ret, f_opt, initial_bankroll))
    else:
        r_opt_raw = _cvar_drawdown(
            ret, f_opt, alpha=cvar_alpha,
            initial=initial_bankroll, n_bootstrap=n_bootstrap, seed=seed,
        )
    r_opt = r_opt_raw / r_kelly if r_kelly > 1e-12 else 0.0

    traj_opt = _bankroll_trajectory(ret, f_opt, initial_bankroll)
    md_opt = _max_drawdown(traj_opt)

    return RiskConstrainedResult(
        fraction_opt=f_opt,
        growth=g_opt,
        risk=r_opt,
        max_drawdown=md_opt,
        full_kelly=full_kelly,
        lambda_risk=lambda_risk,
        risk_measure_name=risk_measure,
    )
