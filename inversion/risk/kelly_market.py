"""Kelly multi-mercado con covarianza y restricción de ruina (LIT-007).

Contexto (papers de LIT-007, ya verificados por el explorer):
  - Kelly 1956 (Bell Sys Tech J 35(4):917-926): maximizar E[log(1+Σ f_i·r_i)]
    maximiza la tasa de crecimiento logarítmico de largo plazo.
  - Para mercados correlacionados del MISMO partido (AH + Over/Under comparten
    la masa de goles), el Kelly conjunto es la solución de
        max_f  E[log(1 + f·R)]          sujeto a 0 ≤ f_i ≤ MAX_STAKE_PCT
    un programa convexo (expectativa de log de afín) en la covarianza; apostar
    cada mercado por separado ignora la covarianza del factor común y
    sobreapuesta la misma información ("doble conteo").

Convención SIN LEAKAGE (misma que LIT-003/004/006):
  - Las señales (`SignalMC`) solo transportan probabilidad modelo y cuota de
    APERTURA. La covarianza se estima a APERTURA (devig de cuotas opening y un
    modelo Poisson estructural de goles del propio partido), nunca con cuotas
    de cierre; el cierre queda únicamente como CLV diagnóstico fuera de este
    módulo.
  - Restricción de ruina: probabilidad de que el bankroll toque una barrera
    (default 1% del capital inicial) en un horizonte finito de `n_bets_ruin`
    apuestas, con la fórmula exacta del movimiento browniano con deriva:
        P(τ_D ≤ T) = Φ((−D−μT)/(σ√T)) + exp(−2μD/σ²)·Φ((−D+μT)/(σ√T))
    que reduce a la fórmula de Feller cuando T → ∞ (la misma que usa
    compare_ah_hedge.py y risk/risk_of_ruin.py). El parámetro `gamma` de
    escala de riesgo escala el vector de Kelly hasta dejar la ruina < umbral.

Fallbacks (guard, según criterio 2 del ticket):
  - Sin datos para estimar la covarianza → matriz diagonal (independencia),
    sin error: las apuestas se comportan como Kelly por mercado.
  - Matriz no PSD / dimensión incorrecta → diagonal con warning.

La feature es ADITIVA: no toca kelly.py (KELLY_FRACTION=0.10,
MAX_STAKE_PCT=0.03, MIN_STAKE_PCT=0.005 siguen siendo los defaults vigentes).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares, minimize
from scipy.stats import norm

from inversion.risk.kelly import (
    KELLY_FRACTION,
    MAX_STAKE_PCT,
    MIN_STAKE_PCT,
)
from typing import cast

logger = logging.getLogger(__name__)

DEFAULT_TARGET_RUIN: float = 0.01      # 1% riesgo de ruina (LIT-007)
RUIN_BARRIER_FRAC: float = 0.01        # "ruina" = tocar 1% del bankroll inicial
DEFAULT_N_BETS_RUIN: int = 500         # horizonte tipo simulate_bankroll_trajectories
MAX_MARKETS: int = 8                   # guard de dimensión del programa convexo
GOAL_GRID_MAX: int = 14                # goles máximo por equipo en el grid Poisson


@dataclass(frozen=True)
class SignalMC:
    """Señal de UN mercado de UN partido, SOLO con datos de APERTURA.

    La decisión de stake depende únicamente de ``p`` y ``odds`` (apertura) más
    la covarianza estimada a apertura: no hay campos de cierre posibles, de
    modo que introducir cuotas de cierre en la decisión es estructuralmente
    imposible (no-leakage por construcción).

    Attributes:
        market:   nombre del mercado (p.ej. "ah_home_m05_home", "ou_over_25").
        asset_id: identificador del partido (los mercados del MISMO partido
                  comparten el factor común de goles → covarianza positiva).
        p:        probabilidad modelo (apertura) de que este lado gane.
        odds:     cuota decimal de APERTURA del lado.
    """

    market: str
    asset_id: str
    p: float
    odds: float


# ─────────────────────────────────────────────────────────────────────────────
# Momentos por mercado y muestreo copula de retornos correlacionados
# ─────────────────────────────────────────────────────────────────────────────

def _market_mu_var(p: float, odds: float) -> tuple[float, float]:
    """Media y varianza del retorno por unidad apostada de un mercado.

    Retorno R = b si gana (b = odds−1), −1 si pierde:
        μ  = p·b − (1−p)
        σ² = p·b² + (1−p) − μ² = p·(1−p)·odds²
    """
    if not 0.0 < p < 1.0:
        raise ValueError(f"p debe estar en (0,1), recibido: {p}")
    if odds <= 1.0:
        raise ValueError(f"odds debe ser > 1.0, recibido: {odds}")
    b = odds - 1.0
    mu = p * b - (1.0 - p)
    var = p * b * b + (1.0 - p) - mu * mu
    return float(mu), float(max(var, 1e-12))


def _correlation_matrix(cov_matrix: np.ndarray, variances: np.ndarray) -> np.ndarray:
    """Convierte una matriz de covarianza de retornos a matriz de correlación
    PSD con diagonal 1 (clip de eigenvalores negativos para robustez)."""
    d = np.sqrt(np.maximum(np.diag(cov_matrix), 1e-12))
    corr = cov_matrix / np.outer(d, d)
    corr = np.clip(corr, -1.0, 1.0)
    # Proyección PSD (evita eigenvalores negativos por redondeo).
    w, v = np.linalg.eigh(corr)
    w = np.clip(w, 0.0, None)
    corr_psd = (v * w) @ v.T
    d2 = np.sqrt(np.maximum(np.diag(corr_psd), 1e-12))
    return cast(np.ndarray, corr_psd / np.outer(d2, d2))


def sample_correlated_returns(
    ps: np.ndarray,
    odds: np.ndarray,
    cov_matrix: np.ndarray,
    n_samples: int = 512,
    seed: int = 42,
) -> np.ndarray:
    """Muestrea n_samples realizaciones del vector de retornos (n mercados).

    Usa una cópula gaussiana con las correlaciones de ``cov_matrix`` y
    marginales Bernoulli(p_i): las ganancias/pérdidas de mercados del mismo
    partido quedan dependientes con la correlación de su covarianza (el factor
    común de goles no se dobla: se modela en la dependencia, no sumando edges).

    Returns:
        ndarray (n_samples, n) con retornos netos por unidad apostada:
        b_i si gana, −1 si pierde.
    """
    n = len(ps)
    corr = _correlation_matrix(cov_matrix, np.diag(cov_matrix))
    rng = np.random.default_rng(seed)
    z = rng.multivariate_normal(np.zeros(n), corr, size=n_samples)
    u = norm.cdf(z)  # marginals uniformes de la cópula
    win = u < ps     # gana mercado i con probabilidad p_i
    b = odds - 1.0
    returns = np.where(win, b, -1.0)
    return returns.astype(np.float64)


def _finite_horizon_ruin(mu: float, var: float, n_bets: int,
                         barrier_frac: float = RUIN_BARRIER_FRAC) -> float:
    """P(ruina) en horizonte finito para el paseo logarítmico del bankroll.

    Modela el log-bankroll como movimiento browniano con deriva μ y varianza
    σ² por apuesta. La probabilidad de tocar la barrera D = −ln(barrier_frac)
    antes de T apuestas es (fórmula clásica de barrera del BM con deriva):

        P(τ_D ≤ T) = Φ((−D−μT)/(σ√T)) + exp(−2μD/σ²)·Φ((−D+μT)/(σ√T))

    Con T → ∞ recupera la fórmula de Feller exp(−2μD/σ²) empleada en
    compare_ah_hedge.py (LIT-004) y en risk_of_ruin.py. Usar horizonte finito
    (500 apuestas, como simulate_bankroll_trajectories) evita el artefacto de
    que una deriva nula con stake pequeño marque ruina segura a infinito.
    """
    if n_bets <= 0:
        return 0.0
    if var <= 1e-12:
        return 1.0 if mu <= 0 else 0.0
    sigma = np.sqrt(var)
    d = -np.log(max(min(barrier_frac, 1.0), 1e-9))
    t = float(n_bets)
    term1 = norm.cdf((-d - mu * t) / (sigma * np.sqrt(t)))
    term2 = np.exp(-2.0 * mu * d / var) * norm.cdf((-d + mu * t) / (sigma * np.sqrt(t)))
    return float(np.clip(term1 + term2, 0.0, 1.0))


def portfolio_log_moments(f: np.ndarray, returns: np.ndarray) -> tuple[float, float]:
    """Media y varianza del log-retorno por apuesta del portfolio con
    fracciones ``f`` sobre las realizaciones ``returns`` (empírico)."""
    port = returns @ f
    log_ret = np.log1p(np.clip(port, -0.999999999, 1e12))
    return float(np.mean(log_ret)), float(np.var(log_ret))


def ruin_scale_factor(
    f: np.ndarray,
    returns: np.ndarray,
    target_ruin: float = DEFAULT_TARGET_RUIN,
    n_bets: int = DEFAULT_N_BETS_RUIN,
    barrier_frac: float = RUIN_BARRIER_FRAC,
    iters: int = 18,
) -> float:
    """Gamma de riesgo: escala máxima s ∈ [0,1] tal que la ruina(s·f) ≤ umbral.

    Es el análogo multi-mercado del riesgo de ruina de Boyd aplicado al
    vector de Kelly conjunto: si la cartera completa supera el umbral, se
    escala TODO el vector (no se elige qué mercado recortar: la proporción
    Kelly se preserva, solo se reduce la exposición).

    Returns:
        s ∈ [0,1]; si incluso f=0 no cumpliese (imposible: ruina(0)=0),
        devuelve 0.0.
    """
    mu0, var0 = portfolio_log_moments(f, returns)
    if _finite_horizon_ruin(mu0, var0, n_bets, barrier_frac) <= target_ruin:
        return 1.0
    lo, hi = 0.0, 1.0
    best = 0.0
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        mu, var = portfolio_log_moments(mid * f, returns)
        if _finite_horizon_ruin(mu, var, n_bets, barrier_frac) <= target_ruin:
            best = mid
            lo = mid
        else:
            hi = mid
    return best


# ─────────────────────────────────────────────────────────────────────────────
# Estimación de covarianza AH+OU del mismo partido (apertura, sin leakage)
# ─────────────────────────────────────────────────────────────────────────────

def _poisson_cover_fraction(margin: int, handicap: float, side_home: bool) -> float:
    """X_ah ∈ {0, 0.5, 1}: fracción del lado AH elegido (coherente con
    SUCCESS_FRACTION de ah_calibration: win→1, void→0.5, loss→0)."""
    eff = margin + handicap
    if side_home:
        if eff > 0:
            return 1.0
        if eff == 0:
            return 0.5
        return 0.0
    if eff < 0:
        return 1.0
    if eff == 0:
        return 0.5
    return 0.0


def _poisson_ou_event(total: int, line: float, side_over: bool) -> float:
    """X_ou ∈ {0, 1}: gana el lado O/U elegido (línea 2.5 → sin push)."""
    if side_over:
        return 1.0 if total > line else 0.0
    return 1.0 if total < line else 0.0


def estimate_match_covariance(
    p_ah_side: float,
    p_ou_side: float,
    odds_ah_side: float,
    odds_ou_side: float,
    handicap: float,
    side_home: bool,
    side_over: bool,
    ou_line: float = 2.5,
) -> float:
    """Covarianza de retornos AH–OU del MISMO partido, estimada a APERTURA.

    Estructura: ambos mercados son funciones del MISMO par de goles (factor
    común compartido → covarianza positiva, no doble-conteo). Se ajusta un
    modelo Poisson independiente (λ_local, λ_visitante) cuyo momento
    P(cubre AH) = p_ah_side y P(gana OU) = p_ou_side (las dos probabilidades
    deviggedas de APERTURA), y se calcula la correlación exacta entre
    X_ah = fracción de cobertura y X_ou = evento O/U en el grid de resultados.

    Args:
        p_ah_side:  prob. de APERTURA de que el lado AH elegido cubra.
        p_ou_side:  prob. de APERTURA de que el lado O/U elegido gane.
        odds_ah_side: cuota decimal de APERTURA del lado AH elegido.
        odds_ou_side: cuota decimal de APERTURA del lado O/U elegido.
        handicap:   línea AH en perspectiva local (p.ej. -0.5, 0.0, 0.25).
        side_home:  True si el lado AH elegido es el local.
        side_over:  True si el lado O/U elegido es over (False → under).
        ou_line:    línea de totales (default 2.5).

    Returns:
        cov(J1, J2) de los retornos por unidad (flotante) o 0.0 si no hay
        datos suficientes para ajustar el modelo (guard → cov diagonal).
    """
    _, var_ah = _market_mu_var(p_ah_side, odds_ah_side)
    _, var_ou = _market_mu_var(p_ou_side, odds_ou_side)
    target_ah = float(np.clip(p_ah_side, 1e-4, 1.0 - 1e-4))
    target_ou = float(np.clip(p_ou_side, 1e-4, 1.0 - 1e-4))

    grid = np.arange(0, GOAL_GRID_MAX + 1)

    def _moments(lam_h: float, lam_a: float) -> tuple[float, float, float, float]:
        """E[X_ah], E[X_ou], E[X_ah·X_ou], E[X_ah²] bajo Poisson(lam_h,lam_a)."""
        from scipy.stats import poisson

        pmf_h = poisson.pmf(grid, lam_h)
        pmf_a = poisson.pmf(grid, lam_a)
        pmf = np.outer(pmf_h, pmf_a)  # (G, G)
        e_x = 0.0
        e_y = 0.0
        e_xy = 0.0
        e_x2 = 0.0
        for i in range(GOAL_GRID_MAX + 1):
            for j in range(GOAL_GRID_MAX + 1):
                w = pmf[i, j]
                if w <= 1e-15:
                    continue
                x = _poisson_cover_fraction(i - j, handicap, side_home)
                y = _poisson_ou_event(i + j, ou_line, side_over)
                e_x += w * x
                e_y += w * y
                e_xy += w * x * y
                e_x2 += w * x * x
        return e_x, e_y, e_xy, e_x2

    def _resid(theta: np.ndarray) -> np.ndarray:
        lam_h, lam_a = theta
        e_x, e_y, _, _ = _moments(lam_h, lam_a)
        return np.array([e_x - target_ah, e_y - target_ou])

    lam0 = np.array([1.3, 1.3])
    try:
        sol = least_squares(
            _resid, lam0, bounds=([0.01, 0.01], [12.0, 12.0]),
            xtol=1e-8, ftol=1e-8, max_nfev=60,
        )
        lam_h, lam_a = sol.x
        e_x, e_y, e_xy, e_x2 = _moments(lam_h, lam_a)
    except Exception as exc:  # pragma: no cover - guard defensivo
        logger.warning("estimate_match_covariance: ajuste Poisson falló (%s) → diag", exc)
        return 0.0

    var_x = max(e_x2 - e_x * e_x, 1e-12)
    var_y = max(e_y - e_y * e_y, 1e-12)
    denom = np.sqrt(var_x * var_y)
    if denom <= 1e-12 or not np.isfinite(e_xy):
        return 0.0
    corr = float(np.clip((e_xy - e_x * e_y) / denom, -1.0, 1.0))
    cov_ret = corr * np.sqrt(var_ah * var_ou)
    if not np.isfinite(cov_ret):
        return 0.0
    return float(np.clip(cov_ret, -np.sqrt(var_ah * var_ou), np.sqrt(var_ah * var_ou)))


def match_cov_matrix(
    p_ah_side: float,
    p_ou_side: float,
    odds_ah_side: float,
    odds_ou_side: float,
    handicap: float,
    side_home: bool,
    side_over: bool,
    ou_line: float = 2.5,
) -> np.ndarray:
    """Matriz 2×2 de covarianza de retornos AH+OU del mismo partido.

    Diagonal = varianza de retorno por mercado; fuera de diagonal = covarianza
    estimada a apertura (0.0 si no hay datos → fallback a independencia).
    """
    _, var_ah = _market_mu_var(p_ah_side, odds_ah_side)
    _, var_ou = _market_mu_var(p_ou_side, odds_ou_side)
    cov = estimate_match_covariance(
        p_ah_side, p_ou_side, odds_ah_side, odds_ou_side,
        handicap, side_home, side_over, ou_line,
    )
    return np.array([[var_ah, cov], [cov, var_ou]])


# ─────────────────────────────────────────────────────────────────────────────
# Kelly multi-mercado: programa convexo + ruina + techo
# ─────────────────────────────────────────────────────────────────────────────

def _validate_cov_matrix(cov_matrix: np.ndarray | None, variances: np.ndarray,
                         n: int) -> np.ndarray:
    """Valida/normaliza la matriz de covarianza; fallback diag sin error."""
    if cov_matrix is None:
        return np.diag(variances)
    cov = np.asarray(cov_matrix, dtype=float)
    if cov.shape != (n, n):
        logger.warning("kelly_multi_stake: cov_matrix %s != (%d,%d) → diag",
                       cov.shape, n, n)
        return np.diag(variances)
    if not np.all(np.isfinite(cov)):
        logger.warning("kelly_multi_stake: cov_matrix no finita → diag")
        return np.diag(variances)
    cov = 0.5 * (cov + cov.T)  # simetría
    w = np.linalg.eigvalsh(cov)
    if w.min() < -1e-8:
        logger.warning("kelly_multi_stake: cov_matrix no PSD (λ_min=%.2e) → diag",
                       w.min())
        return np.diag(variances)
    return cast(np.ndarray, cov)


def kelly_multi_stake(
    signals: list[SignalMC],
    cov_matrix: np.ndarray | None,
    bankroll: float,
    kelly_fraction: float = KELLY_FRACTION,
    max_stake_pct: float = MAX_STAKE_PCT,
    min_stake_pct: float = MIN_STAKE_PCT,
    target_ruin: float = DEFAULT_TARGET_RUIN,
    n_samples: int = 512,
    n_bets_ruin: int = DEFAULT_N_BETS_RUIN,
    ruin_barrier_frac: float = RUIN_BARRIER_FRAC,
    seed: int = 42,
) -> list[float]:
    """Kelly multi-mercado de un partido con restricción de ruina y techo.

    Maximiza
        max_f  E[log(1 + Σ_i f_i·r_i)]      con 0 ≤ f_i ≤ max_stake_pct
    (Kelly conjunto, programa convexo) sobre la distribución conjunta de los
    mercados del MISMO partido (cópula gaussiana con la covarianza de
    ``cov_matrix``), y aplica la restricción de ruina escalando todo el vector
    por γ ∈ [0,1] hasta que P(ruina en horizonte finito) < target_ruin.

    Convenciones:
      - ``signals`` SOLO con datos de APERTURA (ver SignalMC): sin leakage por
        construcción.
      - Sin covarianza estimable → diagonal (independencia): equivale a Kelly
        por mercado.
      - Nunca sobrepasa ``max_stake_pct`` por mercado y no dobla la masa del
        mismo partido: con correlación alta, la suma de stakes de mercados
        redundantes queda limitada a la del mercado equivalente.
      - ``kelly_fraction`` escala el vector de Kelly completo (default 0.10 =
        KELLY_FRACTION vigente; la feature es aditiva y no cambia defaults).
      - Un mercado que el optimizador deja a 0 (redundante/sin edge) queda a 0;
        un mercado con stake positivo < ``min_stake_pct`` se sube al mínimo
        salvo que ello rompa la restricción de ruina.

    Args:
        signals:        señales de APERTURA de los mercados del mismo partido.
        cov_matrix:     matriz n×n de covarianza de retornos (apertura); None
                        → diagonal (guard).
        bankroll:       bankroll actual (solo se valida > 0; los stakes son
                        fracciones del bankroll).
        kelly_fraction: fracción de Kelly (default KELLY_FRACTION=0.10).
        max_stake_pct:  techo por mercado (default MAX_STAKE_PCT=0.03).
        min_stake_pct:  mínimo para mercados activos (default MIN_STAKE_PCT=0.005).
        target_ruin:    umbral de riesgo de ruina (default 0.01 = 1%).
        n_samples:      realizaciones de Monte Carlo del programa convexo.
        n_bets_ruin:    horizonte de apuestas de la restricción de ruina.
        ruin_barrier_frac: fracción del bankroll inicial que define ruina.
        seed:           semilla de reproducibilidad.

    Returns:
        lista de fracciones de bankroll, una por señal (mismo orden).
    """
    if bankroll <= 0:
        raise ValueError(f"bankroll debe ser > 0, recibido: {bankroll}")
    if not 0.0 < kelly_fraction <= 1.0:
        raise ValueError(f"kelly_fraction debe estar en (0,1], recibido: {kelly_fraction}")
    if not signals:
        return []
    if len(signals) > MAX_MARKETS:
        raise ValueError(f"kelly_multi_stake soporta hasta {MAX_MARKETS} mercados")

    ps = np.array([s.p for s in signals], dtype=float)
    odds = np.array([s.odds for s in signals], dtype=float)
    mus, vars_ = [], []
    for p, o in zip(ps, odds):
        mu, var = _market_mu_var(p, o)
        mus.append(mu)
        vars_.append(var)
    mus_arr = np.array(mus)
    variances = np.array(vars_)

    cov = _validate_cov_matrix(cov_matrix, variances, len(signals))
    returns = sample_correlated_returns(ps, odds, cov, n_samples=n_samples, seed=seed)

    # Corrección de primer momento (control variate): fijamos la media muestral
    # de cada mercado exactamente en su media analítica μ = p·odds − 1. Sin esto,
    # el ruido de Monte Carlo (n_samples finito) fabrica edges positivos donde el
    # edge exacto es ≤ 0 y el floor de mínimos crea apuestas falsas (artefacto
    # documentado durante LIT-007). La estructura de covarianza se preserva
    # aproximadamente (centrado + desplazamiento de localización).
    returns = returns - returns.mean(axis=0, keepdims=True) + mus_arr

    n = len(signals)

    def _neg_growth(f: np.ndarray) -> float:
        port = returns @ f
        log_ret = np.log1p(np.clip(port, -0.999999999, 1e12))
        return -float(np.mean(log_ret))

    # Inicialización analítica tipo Markowitz-Kelly: f = Σ⁻¹μ, proyectada al cajón.
    try:
        f_gauss = np.linalg.solve(cov + 1e-12 * np.eye(n), mus_arr)
    except np.linalg.LinAlgError:  # pragma: no cover - defensivo
        f_gauss = mus_arr / np.maximum(variances, 1e-12)
    x0 = np.clip(f_gauss, 0.0, max_stake_pct)

    bounds = [(0.0, max_stake_pct)] * n
    res = minimize(
        _neg_growth, x0, method="SLSQP", bounds=bounds,
        options={"maxiter": 100, "ftol": 1e-10},
    )
    f_full = np.clip(np.asarray(res.x, dtype=float), 0.0, max_stake_pct)
    if not np.all(np.isfinite(f_full)):
        f_full = x0
    # Snap numérico: valores ~1e-6 del optimizador en el borde (µ≤0, sin edge)
    # no deben disparar el floor de mínimos (mismo criterio que kelly_stake_pct:
    # solo apuesta si el edge exacto es positivo).
    f_full = np.where(f_full < 1e-6, 0.0, f_full)

    f = kelly_fraction * f_full
    f = np.clip(f, 0.0, max_stake_pct)

    # Restricción de ruina: gamma escala TODO el vector hasta P(ruina) < umbral.
    gamma = ruin_scale_factor(f, returns, target_ruin, n_bets_ruin, ruin_barrier_frac)
    f = gamma * f

    # Floor de mínimos SOLO en mercados que el optimizador mantiene activos
    # (un mercado reducido a 0 por redundancia NO se reactiva: no se dobla masa).
    kept = f_full > 0.0
    if kept.any():
        floored = f.copy()
        floor_idx = kept & (f > 0.0) & (f < min_stake_pct)
        floored[floor_idx] = min_stake_pct
        mu_f, var_f = portfolio_log_moments(floored, returns)
        if _finite_horizon_ruin(mu_f, var_f, n_bets_ruin, ruin_barrier_frac) <= target_ruin:
            f = floored

    return [float(v) for v in f]
