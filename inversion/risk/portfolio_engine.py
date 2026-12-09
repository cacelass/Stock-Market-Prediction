"""edgebet/risk/portfolio_engine.py — Motor de riesgo y portafolio.

Motor de riesgo independiente que supervisa TODAS las apuestas antes de ejecutar.
No predice quién gana — gestiona el riesgo de SI apuestas.

5 componentes:
  1. Dynamic Kelly con descuento por incertidumbre (IC del Brier)
  2. Matriz de correlación entre mercados + límite de exposición conjunta
  3. Drawdown protection: normal / reducido / conservador / stop+audit
  4. Monte Carlo bankroll: 10K simulaciones con percentiles de capital
  5. Reserve System configurable (default 10%)

API: RiskPortfolioEngine.evaluate_bet(bet) → PortfolioReport con stake y gate.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Optional

import numpy as np


# ── Dataclasses ──────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class BetSignal:
    """Señal de apuesta con toda la información necesaria para el riesgo."""
    bet_id: str
    market_type: str
    odds: float
    p_model: float
    p_implied: float
    league: str
    confidence: float          # 0-1, incertidumbre del modelo (IC del Brier)
    brier_ic_lo: float
    brier_ic_hi: float
    correlation_id: str        # ID para correlación (ej. match_id + market_type)
    stake_suggested: float | None = None
    gate_status: str = "approved"
    gate_reason: str | None = None


@dataclass(frozen=True)
class DrawdownState:
    """Estado actual del drawdown."""
    current_bankroll: float
    peak_bankroll: float
    drawdown_pct: float
    regime: str                # "normal", "reduced", "conservative", "stop"
    stake_multiplier: float    # 1.0, 0.75, 0.5, 0.0
    audit_triggered: bool      # True si drawdown >= 20% → necesita auditoría manual


@dataclass(frozen=True)
class MonteCarloResult:
    """Resultado de Monte Carlo del bankroll."""
    n_simulations: int
    initial_bankroll: float
    final_bankroll_percentiles: dict[str, float]  # {p5, p25, p50, p75, p95}
    probability_ruin: float             # probabilidad de bankroll <= 0
    probability_drawdown_10: float      # probabilidad de DD >= 10%
    probability_drawdown_25: float      # probabilidad de DD >= 25%
    expected_bankroll_1y: float         # bankroll esperado en 1 año (250 días)
    expected_bankroll_3y: float         # bankroll esperado en 3 años
    max_expected_drawdown: float        # DD máximo esperado (percentil 95)


@dataclass(frozen=True)
class PortfolioReport:
    """Reporte completo del motor de riesgo."""
    dynamic_kelly_stake: float
    correlation_exposure: float
    drawdown_state: DrawdownState
    monte_carlo: MonteCarloResult | None
    reserve_pct: float
    operational_bankroll: float
    gate_status: str
    gate_reason: str | None


# ── Defaults ──────────────────────────────────────────────────────────────────

MIN_STAKE_PCT = 0.005        # 0.5% suelo
_DEFAULT_DD_THRESHOLDS = {
    "normal": 0.05,
    "reduced": 0.10,
    "conservative": 0.15,
    "stop": 0.20,
}


# ── Engine ────────────────────────────────────────────────────────────────────

class RiskPortfolioEngine:
    """Motor de riesgo y portafolio independiente del predictor."""

    def __init__(
        self,
        initial_bankroll: float = 1000.0,
        kelly_fraction: float = 0.15,
        max_stake_pct: float = 0.03,
        reserve_pct: float = 0.10,
        uncertainty_discount_factor: float = 0.5,
        n_mc_simulations: int = 10000,
        dd_thresholds: dict[str, float] | None = None,
    ) -> None:
        self.initial_bankroll = initial_bankroll
        self.kelly_fraction = kelly_fraction
        self.max_stake_pct = max_stake_pct
        self.reserve_pct = reserve_pct
        self.uncertainty_discount_factor = uncertainty_discount_factor
        self.n_mc_simulations = n_mc_simulations
        self.dd_thresholds = dd_thresholds or _DEFAULT_DD_THRESHOLDS.copy()

    # ── 1. Dynamic Kelly ───────────────────────────────────────────────

    def dynamic_kelly_stake(
        self,
        bet: BetSignal,
        current_bankroll: float,
    ) -> tuple[float, str]:
        """Calcula stake dinámico con descuento por incertidumbre.

        Kelly full = (p*b - q) / b, donde b = odds-1, p = p_model, q = 1-p.
        Si Kelly full <= 0 → stake=0.
        Si IC Brier ancho (brier_ic_hi - brier_ic_lo > 0.05) → stake *=
            uncertainty_discount_factor.
        Clamp entre MIN_STAKE_PCT y max_stake_pct.

        Returns: (stake_pct, gate_status)
        """
        odds = bet.odds
        if odds <= 1.0:
            return (0.0, "rejected")

        b = odds - 1.0
        p = bet.p_model
        q = 1.0 - p
        kelly_full = (p * b - q) / b

        if kelly_full <= 0:
            return (0.0, "rejected")

        stake_pct = self.kelly_fraction * kelly_full

        # Descuento por incertidumbre: IC amplio del Brier
        ic_width = bet.brier_ic_hi - bet.brier_ic_lo
        if ic_width > 0.05:
            stake_pct *= self.uncertainty_discount_factor

        # Clamp
        stake_pct = max(stake_pct, MIN_STAKE_PCT)
        stake_pct = min(stake_pct, self.max_stake_pct)

        return (stake_pct, "approved")

    # ── 2. Correlation Matrix ──────────────────────────────────────────

    def compute_correlation_matrix(
        self,
        signals: list[BetSignal],
    ) -> np.ndarray:
        """Construye matriz de correlación entre mercados.

        Mercados con mismo correlation_id (mismo partido) están correlacionados.
        La matriz es (n_signals, n_signals) con correlación 0.7 para mismos
        partidos, 0.0 para partidos diferentes.
        """
        n = len(signals)
        if n == 0:
            return np.empty((0, 0))
        corr = np.zeros((n, n))
        for i in range(n):
            corr[i, i] = 1.0
            for j in range(i + 1, n):
                if signals[i].correlation_id == signals[j].correlation_id:
                    corr[i, j] = 0.7
                    corr[j, i] = 0.7
        return corr

    def joint_exposure(
        self,
        signals: list[BetSignal],
        correlation_matrix: np.ndarray,
        max_joint_exposure: float = 0.15,
    ) -> dict:
        """Calcula exposición conjunta ajustada por correlación.

        exposure = s^T C s  (suma ponderada de pares de stakes)
        Si exposure > max_joint_exposure → reduce stakes proporcionalmente.

        FIX-002: antes calculaba el ``reduction_factor`` pero el loop que debía
        aplicarlo era un ``pass`` (BetSignal es frozen). Ahora devuelve también
        ``signals``: la lista con los stakes ya reducidos (copias vía
        ``dataclasses.replace``), lista para que el caller la use.

        Returns: {exposure_pct, reduced, reduction_factor, signals}
        """
        n = len(signals)
        if n == 0:
            return {
                "exposure_pct": 0.0,
                "reduced": False,
                "reduction_factor": 1.0,
                "signals": [],
            }

        stakes = np.array([s.stake_suggested or 0.0 for s in signals])
        # exposure = s^T C s  (weighted sum of stake pairs)
        exposure = float(stakes @ correlation_matrix @ stakes)

        reduced = False
        reduction_factor = 1.0
        adjusted = list(signals)
        # exposure = sᵀCs está en fracción²; el umbral es una fracción.
        _max_sq = max_joint_exposure ** 2
        if exposure > _max_sq and exposure > 0:
            # Reducción proporcional: escalar todos los stakes por sqrt(factor)
            # mantiene exposure = s^T C s exactamente en el límite (C es fija).
            reduction_factor = (_max_sq / exposure) ** 0.5
            reduced = True
            adjusted = [
                replace(s, stake_suggested=(s.stake_suggested or 0.0) * reduction_factor)
                for s in signals
            ]

        return {
            "exposure_pct": exposure,
            "reduced": reduced,
            "reduction_factor": reduction_factor,
            "signals": adjusted,
        }

    # ── 3. Drawdown ────────────────────────────────────────────────────

    def update_drawdown(
        self,
        current_bankroll: float,
        peak_bankroll: float,
    ) -> DrawdownState:
        """Actualiza estado de drawdown y determina régimen.

        Regímenes (los threshold son límites SUPERIORES del rango):
          dd < 0.05    → normal     (stake_multiplier = 1.0)
          0.05 ≤ dd    → reduced    (stake_multiplier = 0.75)
          dd < 0.15    → conservative (stake_multiplier = 0.5)
          dd >= 0.20   → stop       (stake_multiplier = 0.0, audit_triggered = True)

        Nota: 0.15 ≤ dd < 0.20 entra en conservative (sin gap).
        """
        if peak_bankroll <= 0:
            peak_bankroll = current_bankroll

        dd_pct = (peak_bankroll - current_bankroll) / peak_bankroll if peak_bankroll > 0 else 0.0

        # Los threshold son límites superiores del rango (no mínimos de entrada)
        # Se revisan de mayor a menor para asignar el régimen más restrictivo
        thresholds = self.dd_thresholds
        if dd_pct >= thresholds.get("stop", 0.20):
            regime = "stop"
            multiplier = 0.0
        elif dd_pct >= thresholds.get("conservative", 0.15):
            regime = "conservative"
            multiplier = 0.5
        elif dd_pct >= thresholds.get("reduced", 0.10):
            regime = "reduced"
            multiplier = 0.75
        else:
            regime = "normal"
            multiplier = 1.0

        audit_triggered = regime == "stop"

        return DrawdownState(
            current_bankroll=current_bankroll,
            peak_bankroll=peak_bankroll,
            drawdown_pct=round(dd_pct, 6),
            regime=regime,
            stake_multiplier=multiplier,
            audit_triggered=audit_triggered,
        )

    # ── 4. Monte Carlo ─────────────────────────────────────────────────

    def monte_carlo_simulation(
        self,
        expected_yield: float,
        expected_stake_pct: float,
        volatility: float,
        days_horizon: int = 250,
        initial_bankroll: float = 1000.0,
    ) -> MonteCarloResult:
        """Simula N trayectorias de bankroll con ruido gaussiano.

        Cada día: bankroll *= (1 + yield + noise)
        donde noise ~ N(0, volatility).

        Returns percentiles 5, 25, 50, 75, 95 del bankroll final,
        probabilidad de ruin, probabilidad de DD >= 10%, DD máximo esperado.
        """
        rng = np.random.default_rng(42)

        # shape: (n_simulations, days_horizon)
        daily_shocks = rng.normal(
            expected_yield, volatility, size=(self.n_mc_simulations, days_horizon)
        )

        # Trajectorias: acumulamos producto
        # bankroll[t+1] = bankroll[t] * (1 + shock_t)
        # Usamos acumulativo de log returns para estabilidad numérica
        log_returns = np.log(np.maximum(1.0 + daily_shocks, 1e-10))
        trajectories = initial_bankroll * np.exp(np.cumsum(log_returns, axis=1))

        # Extraemos percentiles del bankroll final
        final_bankrolls = trajectories[:, -1]
        percentiles = {
            "p5": float(np.percentile(final_bankrolls, 5)),
            "p25": float(np.percentile(final_bankrolls, 25)),
            "p50": float(np.percentile(final_bankrolls, 50)),
            "p75": float(np.percentile(final_bankrolls, 75)),
            "p95": float(np.percentile(final_bankrolls, 95)),
        }

        # Probabilidad de ruin
        probability_ruin = float(np.mean(final_bankrolls <= 0))

        # Probabilidad de drawdown >= 10% y >= 25%
        peak_acc = np.maximum.accumulate(trajectories, axis=1)
        dd_acc = (peak_acc - trajectories) / np.maximum(peak_acc, 1e-12)
        prob_dd_10 = float(np.mean(np.max(dd_acc, axis=1) >= 0.10))
        prob_dd_25 = float(np.mean(np.max(dd_acc, axis=1) >= 0.25))

        # Esperados a 1 y 3 años
        bankroll_1y = float(np.mean(trajectories[:, min(250, days_horizon) - 1]))
        bankroll_3y = float(np.mean(trajectories[:, -1])) if days_horizon <= 750 else \
            float(np.mean(trajectories[:, -1]))

        # DD máximo esperado (percentil 95 del DD máximo por simulación)
        max_dd_per_sim = np.max(dd_acc, axis=1)
        max_expected_dd = float(np.percentile(max_dd_per_sim, 95))

        return MonteCarloResult(
            n_simulations=self.n_mc_simulations,
            initial_bankroll=initial_bankroll,
            final_bankroll_percentiles=percentiles,
            probability_ruin=probability_ruin,
            probability_drawdown_10=prob_dd_10,
            probability_drawdown_25=prob_dd_25,
            expected_bankroll_1y=bankroll_1y,
            expected_bankroll_3y=bankroll_3y,
            max_expected_drawdown=max_expected_dd,
        )

    # ── 5. Evaluate Bet ────────────────────────────────────────────────

    def evaluate_bet(
        self,
        bet: BetSignal,
        current_bankroll: float,
        peak_bankroll: float,
        correlation_matrix: np.ndarray | None = None,
        monte_carlo_result: MonteCarloResult | None = None,
    ) -> PortfolioReport:
        """Evalúa una apuesta completa con todos los componentes del engine.

        Returns PortfolioReport con stake, gate_status, gate_reason.
        """
        # 1. Dynamic Kelly
        kelly_stake, kelly_status = self.dynamic_kelly_stake(bet, current_bankroll)

        # 2. Correlation exposure (single-bet: C = [[1.0]], exposure = stake²)
        exposure_pct = 0.0
        reduction_factor = 1.0
        if correlation_matrix is not None and kelly_stake > 0:
            exposure_pct = kelly_stake * kelly_stake
            if exposure_pct > 0.15:
                # FIX-002: aplicar reducción real al stake, no solo flag
                reduction_factor = (0.15 / exposure_pct) ** 0.5
                kelly_stake = kelly_stake * reduction_factor

        # 3. Drawdown check
        dd_state = self.update_drawdown(current_bankroll, peak_bankroll)

        # 4. Monte Carlo (already pre-computed by caller)
        mc_result = monte_carlo_result

        # 5. Reserve System
        operational_bankroll = current_bankroll * (1.0 - self.reserve_pct)

        # Determine gate
        gate_status = kelly_status
        gate_reason: str | None = None

        if dd_state.regime == "stop":
            gate_status = "rejected"
            gate_reason = "drawdown_stop"
        elif kelly_stake <= MIN_STAKE_PCT:
            gate_status = "rejected"
            gate_reason = "kelly_below_minimum"

        if gate_status == "approved" and reduction_factor < 1.0:
            gate_status = "reduced"
            gate_reason = "exposure_limit"

        return PortfolioReport(
            dynamic_kelly_stake=kelly_stake,
            correlation_exposure=exposure_pct,
            drawdown_state=dd_state,
            monte_carlo=mc_result,
            reserve_pct=self.reserve_pct,
            operational_bankroll=operational_bankroll,
            gate_status=gate_status,
            gate_reason=gate_reason,
        )
