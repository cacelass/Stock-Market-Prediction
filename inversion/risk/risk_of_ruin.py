"""Simulación Monte Carlo de riesgo de ruina (Gate 16, Sección 14 CRITERIOS_FIABILIDAD).

Antes de apostar dinero real, simular >=10.000 trayectorias de bankroll
y calcular la probabilidad de drawdown >30-50% en horizonte de 1 año.
"""

from __future__ import annotations

import gc
import logging

import numpy as np
import pandas as pd
from scipy.stats import norm

from inversion.monitoring.kill_switches import KillSwitches
from typing import Any
logger = logging.getLogger(__name__)

def _log_memory_usage(label: str = "") -> None:
    try:
        import psutil
        proc = psutil.Process()
        mem = proc.memory_info().rss / 1024 / 1024
        logger.debug("Memoria [%s]: %.1f MB", label, mem)
    except ImportError:
        pass


def simulate_bankroll_trajectories(
    initial_bankroll: float = 1000.0,
    win_rate: float = 0.55,
    avg_odds: float = 2.0,
    kelly_fraction: float = 0.1,
    max_stake_pct: float = 0.03,
    n_positions: int = 500,
    n_simulations: int = 10_000,
    seed: int = 42,
) -> dict[str, Any]:
    """Simula trayectorias de bankroll vía Monte Carlo.

    Args:
        initial_bankroll: Capital inicial en euros.
        win_rate: Probabilidad de ganar cada apuesta.
        avg_odds: Cuota media (formato decimal).
        kelly_fraction: Fracción de Kelly a usar (0.1 = 10%).
        max_stake_pct: Fracción máxima del bankroll por apuesta.
        n_positions: Número de apuestas a simular por trayectoria.
        n_simulations: Número de trayectorias independientes.
        seed: Semilla para reproducibilidad.

    Returns:
        dict con trays, bankrolls finales, drawdowns y métricas de riesgo.
    """
    _log_memory_usage("inicio simulate_bankroll_trajectories")
    rng = np.random.default_rng(seed)

    if avg_odds <= 1.0 or win_rate <= 0.0 or initial_bankroll <= 0:
        trajectories = np.zeros((n_simulations, n_positions), dtype=np.float64)
        trajectories[:, 0] = initial_bankroll
        final_bankrolls = np.zeros(n_simulations, dtype=np.float64)
        max_drawdowns = np.ones(n_simulations, dtype=np.float64)
        prob_ruin = 1.0
        prob_drawdown_30pct = 1.0
        prob_drawdown_50pct = 1.0
        median_final = 0.0
        mean_final = 0.0
        percentile_5 = 0.0
        percentile_95 = 0.0
        sharpe_ratio = 0.0
        return {
            "trajectories": trajectories,
            "final_bankrolls": final_bankrolls,
            "max_drawdowns": max_drawdowns,
            "prob_ruin": prob_ruin,
            "prob_drawdown_30pct": prob_drawdown_30pct,
            "prob_drawdown_50pct": prob_drawdown_50pct,
            "median_final": median_final,
            "mean_final": mean_final,
            "percentile_5": percentile_5,
            "percentile_95": percentile_95,
            "sharpe_ratio": sharpe_ratio,
        }

    b = avg_odds - 1.0
    kelly_pct_raw = win_rate - (1.0 - win_rate) / b
    stake_pct = max(0.0, min(kelly_pct_raw * kelly_fraction, max_stake_pct))

    outcomes = rng.random((n_simulations, n_positions)) < win_rate
    trajectories = np.full((n_simulations, n_positions), initial_bankroll, dtype=np.float64)
    bankroll = np.full(n_simulations, initial_bankroll, dtype=np.float64)

    for bet_i in range(n_positions):
        won = outcomes[:, bet_i]
        stake = bankroll * stake_pct
        bankroll[won] += stake[won] * b
        bankroll[~won] -= stake[~won]
        bankroll = np.maximum(bankroll, 0.0)
        trajectories[:, bet_i] = bankroll

    final_bankrolls = trajectories[:, -1].copy()

    peak = np.maximum.accumulate(trajectories, axis=1)
    dd = (peak - trajectories) / np.maximum(peak, 1e-12)
    max_drawdowns = np.max(dd, axis=1)

    # Ruina = caer por debajo del 10% del bankroll inicial (con staking
    # fraccional el bankroll nunca llega exactamente a 0).
    ruin_threshold = initial_bankroll * 0.10
    prob_ruin = float(np.mean(np.min(trajectories, axis=1) <= ruin_threshold))
    prob_drawdown_30pct = float(np.mean(max_drawdowns > 0.30))
    prob_drawdown_50pct = float(np.mean(max_drawdowns > 0.50))

    median_final = float(np.median(final_bankrolls))
    mean_final = float(np.mean(final_bankrolls))
    percentile_5 = float(np.percentile(final_bankrolls, 5))
    percentile_95 = float(np.percentile(final_bankrolls, 95))

    returns = (final_bankrolls - initial_bankroll) / initial_bankroll
    sigma = float(np.std(returns, ddof=1))
    sharpe_ratio = float(np.mean(returns) / sigma) if sigma > 1e-12 else 0.0

    gc.collect()
    _log_memory_usage("fin simulate_bankroll_trajectories")

    return {
        "trajectories": trajectories,
        "final_bankrolls": final_bankrolls,
        "max_drawdowns": max_drawdowns,
        "prob_ruin": prob_ruin,
        "prob_drawdown_30pct": prob_drawdown_30pct,
        "prob_drawdown_50pct": prob_drawdown_50pct,
        "median_final": median_final,
        "mean_final": mean_final,
        "percentile_5": percentile_5,
        "percentile_95": percentile_95,
        "sharpe_ratio": sharpe_ratio,
    }


def simulate_bankroll_fixed_stake(
    initial_bankroll: float = 1000.0,
    win_rate: float = 0.55,
    avg_odds: float = 2.0,
    stake_pct: float = 0.01,
    n_positions: int = 500,
    n_simulations: int = 10_000,
    seed: int = 42,
) -> dict[str, Any]:
    """Igual que `simulate_bankroll_trajectories` pero con stake fijo.

    Se usa para evaluar el portfolio real del scan: la fracción apostada ya
    viene decidida por Kelly/suelo, no se recalcula aquí.
    """
    rng = np.random.default_rng(seed)
    if initial_bankroll <= 0 or avg_odds <= 1.0 or not (0.0 < win_rate < 1.0) or stake_pct <= 0:
        return {
            "prob_ruin": 1.0, "prob_drawdown_30pct": 1.0,
            "prob_drawdown_50pct": 1.0, "median_final": 0.0,
            "mean_final": 0.0, "percentile_5": 0.0, "percentile_95": 0.0,
        }
    b = avg_odds - 1.0
    outcomes = rng.random((n_simulations, n_positions)) < win_rate
    bankroll = np.full(n_simulations, initial_bankroll, dtype=np.float64)
    trajectories = np.full((n_simulations, n_positions), initial_bankroll, dtype=np.float64)
    for i in range(n_positions):
        stake = bankroll * stake_pct
        bankroll[outcomes[:, i]] += stake[outcomes[:, i]] * b
        bankroll[~outcomes[:, i]] -= stake[~outcomes[:, i]]
        bankroll = np.maximum(bankroll, 0.0)
        trajectories[:, i] = bankroll
    final = trajectories[:, -1]
    peak = np.maximum.accumulate(trajectories, axis=1)
    dd = (peak - trajectories) / np.maximum(peak, 1e-12)
    max_dd = np.max(dd, axis=1)
    ruin_threshold = initial_bankroll * 0.10
    return {
        "prob_ruin": float(np.mean(np.min(trajectories, axis=1) <= ruin_threshold)),
        "prob_drawdown_30pct": float(np.mean(max_dd > 0.30)),
        "prob_drawdown_50pct": float(np.mean(max_dd > 0.50)),
        "median_final": float(np.median(final)),
        "mean_final": float(np.mean(final)),
        "percentile_5": float(np.percentile(final, 5)),
        "percentile_95": float(np.percentile(final, 95)),
    }


def simulate_correlated_bankroll(
    bets: pd.DataFrame,
    initial_bankroll: float = 1000.0,
    stake_pct: float = 0.01,
    correlation: float = 0.0,
    n_simulations: int = 10_000,
    seed: int = 42,
    max_exposure_pct: float = 0.15,
    liquidity_fraction: float = 0.10,
    kill_switch_drawdown: float = KillSwitches.MAX_DRAWDOWN_PCT,
) -> dict[str, Any]:
    """Simula una cartera de apuestas heterogéneas con correlación y liquidez.

    Cada fila de ``bets`` es una apuesta en orden temporal. Las apuestas del
    mismo ``group`` comparten un factor normal que induce correlación
    intra-grupo (``rho``); sin columna ``group`` cada apuesta es independiente.

    Args:
        bets: DataFrame con ``p_win`` (0..1), ``odds`` (>1) y, opcionalmente,
            ``group`` y ``liquidity`` (euros máximos disponibles).
        initial_bankroll: Capital inicial en euros.
        stake_pct: Fracción del bankroll actual apostada en cada apuesta.
        correlation: Correlación intra-grupo en [0, 1).
        n_simulations: Número de trayectorias Monte Carlo.
        seed: Semilla para reproducibilidad.
        max_exposure_pct: Tope de exposición acumulada por grupo, como
            fracción del bankroll actual.
        liquidity_fraction: Fracción de la liquidez disponible que se puede
            consumir en una apuesta.
        kill_switch_drawdown: Drawdown que congela las apuestas restantes.

    Returns:
        Dict con trayectorias, métricas de drawdown, exposición y halt.
    """
    _log_memory_usage("inicio simulate_correlated_bankroll")

    if not isinstance(bets, pd.DataFrame) or bets.empty:
        raise ValueError("bets no puede estar vacío")
    missing = {"p_win", "odds"} - set(bets.columns)
    if missing:
        raise ValueError(f"bets requiere las columnas: {sorted(missing)}")
    if not 0.0 <= correlation < 1.0:
        raise ValueError("correlation debe estar en [0, 1)")
    if n_simulations < 1:
        raise ValueError("n_simulations debe ser >= 1")
    if initial_bankroll <= 0:
        raise ValueError("initial_bankroll debe ser > 0")
    if stake_pct <= 0:
        raise ValueError("stake_pct debe ser > 0")
    if max_exposure_pct <= 0:
        raise ValueError("max_exposure_pct debe ser > 0")
    if liquidity_fraction <= 0:
        raise ValueError("liquidity_fraction debe ser > 0")
    if kill_switch_drawdown <= 0:
        raise ValueError("kill_switch_drawdown debe ser > 0")

    p_win = bets["p_win"].to_numpy(dtype=np.float64)
    odds = bets["odds"].to_numpy(dtype=np.float64)
    if np.any((p_win < 0.0) | (p_win > 1.0)):
        raise ValueError("p_win debe estar en [0, 1]")
    if np.any(odds <= 1.0):
        raise ValueError("odds debe ser > 1")

    if "group" in bets.columns:
        group_codes, group_labels = pd.factorize(bets["group"], sort=False)
        n_groups = len(group_labels)
    else:
        group_codes = np.arange(len(bets))
        n_groups = len(bets)

    if "liquidity" in bets.columns:
        liquidity = bets["liquidity"].to_numpy(dtype=np.float64)
    else:
        liquidity = np.full(len(bets), np.inf, dtype=np.float64)

    rng = np.random.default_rng(seed)
    sqrt_rho = np.sqrt(correlation)
    sqrt_one_minus_rho = np.sqrt(1.0 - correlation)

    group_factors = rng.standard_normal((n_simulations, n_groups))
    idiosyncratic = rng.standard_normal((n_simulations, len(bets)))
    thresholds = norm.ppf(p_win)
    outcomes = sqrt_rho * group_factors[:, group_codes] + sqrt_one_minus_rho * idiosyncratic < thresholds

    trajectories = np.empty((n_simulations, len(bets)), dtype=np.float64)
    bankroll = np.full(n_simulations, initial_bankroll, dtype=np.float64)
    peak = bankroll.copy()
    halted = np.zeros(n_simulations, dtype=bool)
    # Exposición acumulada por grupo como fracción del bankroll en el momento
    # de apostar. Así el tope se aplica siempre contra el bankroll actual.
    group_exposure = np.zeros((n_simulations, n_groups), dtype=np.float64)
    liquidity_capped_bets = 0

    for bet_i in range(len(bets)):
        group_i = int(group_codes[bet_i])
        bankroll_before = bankroll.copy()
        stake = stake_pct * bankroll_before
        stake[halted] = 0.0

        liquidity_limit = liquidity_fraction * liquidity[bet_i]
        if np.isfinite(liquidity_limit):
            capped = stake > liquidity_limit
            liquidity_capped_bets += int(np.sum(capped))
            stake = np.minimum(stake, liquidity_limit)

        remaining = np.maximum(max_exposure_pct - group_exposure[:, group_i], 0.0)
        stake = np.minimum(stake, remaining * bankroll_before)
        stake = np.where(stake > 0.0, stake, 0.0)

        placed = stake > 0.0
        exposure_increase = np.divide(
            stake,
            bankroll_before,
            out=np.zeros_like(stake),
            where=placed,
        )
        group_exposure[:, group_i] += exposure_increase

        won = outcomes[:, bet_i]
        bankroll = np.where(
            won,
            bankroll + stake * (odds[bet_i] - 1.0),
            bankroll - stake,
        )
        bankroll = np.maximum(bankroll, 0.0)

        peak = np.maximum(peak, bankroll)
        drawdown = np.divide(
            peak - bankroll,
            peak,
            out=np.zeros_like(bankroll),
            where=peak > 0,
        )
        halted |= drawdown >= kill_switch_drawdown
        trajectories[:, bet_i] = bankroll

    final_bankrolls = trajectories[:, -1].copy()

    paths = np.concatenate((np.full((n_simulations, 1), initial_bankroll), trajectories), axis=1)
    peaks = np.maximum.accumulate(paths, axis=1)
    drawdowns = np.divide(
        peaks - paths,
        peaks,
        out=np.zeros_like(paths),
        where=peaks > 0,
    )
    max_drawdowns = np.max(drawdowns[:, 1:], axis=1)

    max_group_exposure = np.max(group_exposure, axis=1)

    gc.collect()
    _log_memory_usage("fin simulate_correlated_bankroll")

    return {
        "trajectories": trajectories,
        "final_bankrolls": final_bankrolls,
        "max_drawdowns": max_drawdowns,
        "prob_ruin": float(np.mean(final_bankrolls <= 0)),
        "prob_drawdown_15pct": float(np.mean(max_drawdowns >= 0.15)),
        "prob_drawdown_30pct": float(np.mean(max_drawdowns >= 0.30)),
        "prob_drawdown_50pct": float(np.mean(max_drawdowns >= 0.50)),
        "median_final": float(np.median(final_bankrolls)),
        "mean_final": float(np.mean(final_bankrolls)),
        "percentile_5": float(np.percentile(final_bankrolls, 5)),
        "percentile_95": float(np.percentile(final_bankrolls, 95)),
        "halted_prob": float(np.mean(halted)),
        "exposure": {
            "max_group_exposure_pct": float(np.mean(max_group_exposure)),
            "p95_group_exposure_pct": float(np.percentile(max_group_exposure, 95)),
            "liquidity_capped_bets": liquidity_capped_bets,
        },
        "n_groups": n_groups,
        "correlation": float(correlation),
        "seed": seed,
    }


def correlated_bankroll_report(result: dict[str, Any]) -> str:
    """Genera un reporte legible de bankroll correlado, exposición y drawdown."""
    exposure = result["exposure"]
    lines = [
        "═" * 60,
        "  REPORTE DE BANKROLL CORRELADO (Monte Carlo)",
        "═" * 60,
        "",
        f"  Simulaciones:                               {result['trajectories'].shape[0]:>8}",
        f"  Apuestas por simulación:                    {result['trajectories'].shape[1]:>8}",
        f"  Grupos / correlación:                       {result['n_groups']:>5} / {result['correlation']:.2f}",
        f"  Semilla:                                    {result['seed']:>8}",
        "",
        f"  Probabilidad de ruina (bankroll <= 0):      {result['prob_ruin'] * 100:6.2f}%",
        f"  Probabilidad de drawdown > 15%%:             {result['prob_drawdown_15pct'] * 100:6.2f}%",
        f"  Probabilidad de drawdown > 30%%:             {result['prob_drawdown_30pct'] * 100:6.2f}%",
        f"  Probabilidad de drawdown > 50%%:             {result['prob_drawdown_50pct'] * 100:6.2f}%",
        f"  Probabilidad de halt por drawdown:           {result['halted_prob'] * 100:6.2f}%",
        "",
        f"  Bankroll final — mediana:                   {result['median_final']:8.2f} €",
        f"  Bankroll final — media:                     {result['mean_final']:8.2f} €",
        f"  Bankroll final — P5:                        {result['percentile_5']:8.2f} €",
        f"  Bankroll final — P95:                       {result['percentile_95']:8.2f} €",
        "",
        f"  Exposición máx. por grupo (media):           {exposure['max_group_exposure_pct'] * 100:6.2f}%",
        f"  Exposición máx. por grupo (P95):             {exposure['p95_group_exposure_pct'] * 100:6.2f}%",
        f"  Apuestas limitadas por liquidez:             {exposure['liquidity_capped_bets']:>8}",
        "",
        "═" * 60,
    ]
    return "\n".join(lines)


def drawdown_risk_report(risk_results: dict[str, Any]) -> str:
    """Genera un reporte formateado del riesgo de ruina."""
    lines = [
        "═" * 60,
        "  REPORTE DE RIESGO DE RUINA (Monte Carlo)",
        "═" * 60,
        "",
        f"  Probabilidad de ruina (bankroll <= 0):      {risk_results['prob_ruin']*100:6.2f}%",
        f"  Probabilidad de drawdown > 30%%:             {risk_results['prob_drawdown_30pct']*100:6.2f}%",
        f"  Probabilidad de drawdown > 50%%:             {risk_results['prob_drawdown_50pct']*100:6.2f}%",
        "",
        f"  Bankroll final — mediana:                   {risk_results['median_final']:8.2f} €",
        f"  Bankroll final — media:                     {risk_results['mean_final']:8.2f} €",
        f"  Bankroll final — P5:                        {risk_results['percentile_5']:8.2f} €",
        f"  Bankroll final — P95:                       {risk_results['percentile_95']:8.2f} €",
        "",
        f"  Sharpe ratio (mean/sigma de retornos):       {risk_results['sharpe_ratio']:6.3f}",
        "",
        "═" * 60,
    ]
    return "\n".join(lines)


def is_acceptable_risk(
    risk_results: dict[str, Any],
    max_ruin_prob: float = 0.001,
    max_drawdown_30pct: float = 0.10,
) -> bool:
    """Evalúa si el riesgo es aceptable según los umbrales dados.

    Args:
        risk_results: Dict devuelto por simulate_bankroll_trajectories.
        max_ruin_prob: Probabilidad máxima de ruina tolerada (default 0.1%).
        max_drawdown_30pct: Probabilidad máxima de drawdown >30% (default 10%).

    Returns:
        True si ambas métricas están por debajo del umbral.
    """
    return bool(
        risk_results["prob_ruin"] <= max_ruin_prob
        and risk_results["prob_drawdown_30pct"] <= max_drawdown_30pct
    )


def kelly_fraction_for_target_risk(
    initial_bankroll: float = 1000.0,
    win_rate: float = 0.55,
    avg_odds: float = 2.0,
    target_max_drawdown_30pct: float = 0.05,
    n_simulations: int = 5_000,
) -> float:
    """Busca la fracción Kelly máxima que mantiene el riesgo de drawdown
    por debajo del objetivo mediante búsqueda binaria.

    Args:
        initial_bankroll: Capital inicial.
        win_rate: Probabilidad de ganar.
        avg_odds: Cuota media decimal.
        target_max_drawdown_30pct: Probabilidad máxima tolerada de drawdown >30%.
        n_simulations: Trayectorias por iteración de búsqueda.

    Returns:
        Fracción de Kelly óptima (entre 0.0 y 1.0).
    """
    lo, hi = 0.0, 1.0
    best = 0.0

    for _ in range(15):
        mid = (lo + hi) / 2.0
        result = simulate_bankroll_trajectories(
            initial_bankroll=initial_bankroll,
            win_rate=win_rate,
            avg_odds=avg_odds,
            kelly_fraction=mid,
            n_simulations=n_simulations,
            seed=42,
        )
        if result["prob_drawdown_30pct"] <= target_max_drawdown_30pct:
            best = mid
            lo = mid
        else:
            hi = mid

    return best
