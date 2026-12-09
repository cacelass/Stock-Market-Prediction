"""
Backtest realista — motor principal de simulación histórica.

RUST-008: Usa backtest_engine Rust para el loop principal.
"""

from __future__ import annotations

import logging
from typing import Literal, Optional

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats

# ── Rust import ───────────────────────────────────────────────────────────
_RUST_BACKTEST = None
try:
    import backtest_engine as _rust_bt  # noqa: F401
    _RUST_BACKTEST = _rust_bt
except ImportError:
    pass

from ..risk.kelly import (
    KELLY_FRACTION, MAX_STAKE_PCT, MIN_STAKE_PCT, kelly_stake_pct,
)
from ..betting.risk_constrained_kelly import cvar95
from ..models.predict_model import model_confidence as _model_confidence
from ..betting.clv import compute_clv as _compute_clv, bootstrap_ci as _bootstrap_ci
from ..betting.ev_calculator import (
    compute_ev, implied_prob_shin, compute_overround,
    conservative_p, MIN_EV, MAX_OVERROUND,
    get_dynamic_min_edge,
)
from ..betting.oos_zones import OOS_ZONES, in_oos_zone

from ..risk.kelly import (
    KELLY_FRACTION, MAX_STAKE_PCT, MIN_STAKE_PCT, kelly_stake_pct,
)
from ..models.predict_model import model_confidence as _model_confidence
from ..betting.clv import compute_clv as _compute_clv, bootstrap_ci as _bootstrap_ci
from ..betting.ev_calculator import (
    compute_ev, implied_prob_shin, compute_overround,
    conservative_p, MIN_EV, MAX_OVERROUND,
    get_dynamic_min_edge,
)
from ..betting.oos_zones import OOS_ZONES, in_oos_zone

logger = logging.getLogger(__name__)

StakeStrategy = Literal["flat", "kelly", "kelly_conservative"]

# Constantes del backtest
DEFAULT_EV_THRESHOLD:   float = MIN_EV          # 4% — consistente con ev_calculator
DEFAULT_KELLY_FRACTION: float = KELLY_FRACTION  # 10% — post-auditoría


# ══════════════════════════════════════════════════════════════════════════════
# MOTOR PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

def run_backtest(
    df: pd.DataFrame,
    initial_bankroll:   float        = 1000.0,
    stake_strategy:     StakeStrategy = "kelly_conservative",
    flat_stake_pct:     float        = 0.02,
    kelly_fraction:     float        = DEFAULT_KELLY_FRACTION,
    ev_threshold:       float        = DEFAULT_EV_THRESHOLD,
    min_odds:           float        = 1.00,
    max_odds:           float        = 15.0,
    max_overround:      float        = MAX_OVERROUND,
    apply_oos_filter:   bool         = True,
    model_brier:        Optional[float] = None,
    market_brier:       Optional[float] = None,
    oos_zones:          Optional[list]  = None,
    league:             str          = "",
) -> dict:
    """
    Simula el sistema apuesta a apuesta en orden temporal estricto.

    El DataFrame debe contener:
      - date, home_team, away_team, season
      - prob_home, prob_draw, prob_away: predicciones del modelo
      - mkt_odds_h, mkt_odds_d, mkt_odds_a: cuotas históricas de apertura
      - result / FTR: "H"/"D"/"A" — accedido solo post-apuesta

    Args:
        apply_oos_filter:  Si True, limita señales a zonas OOS con evidencia
                           positiva. False solo para diagnóstico.
        league:            Nombre de liga. Si se pasa, el filtro de edge usa
                           get_dynamic_min_edge() (mismo umbral que producción,
                           5-15% según liga/zona). Si vacío, usa el umbral
                           estático histórico 2% (comportamiento previo).
        model_brier:       Para calcular expected_clv en CLV post-hoc.
        market_brier:      Ídem.

    Returns:
        dict con metrics, period_metrics, bets DataFrame, bankroll_history,
        bet_rate y clv (si hay closing odds disponibles).
    """
    df = df.sort_values("date").reset_index(drop=True)
    _oos_zones = oos_zones if oos_zones is not None else OOS_ZONES

    bankroll    = initial_bankroll
    br_history  = [bankroll]
    bet_log:    list[dict] = []
    n_matches   = 0
    min_edge    = 0.02  # umbral estático histórico; override con liga

    for _, row in df.iterrows():
        odds_cols = ["mkt_odds_h", "mkt_odds_d", "mkt_odds_a"]
        if not all(c in row.index for c in odds_cols):
            br_history.append(bankroll)
            continue

        odds_arr = np.array([
            row["mkt_odds_h"], row["mkt_odds_d"], row["mkt_odds_a"]
        ], dtype=float)

        if (odds_arr <= 1.0).any() or np.isnan(odds_arr).any():
            br_history.append(bankroll)
            continue

        overround = compute_overround(odds_arr)
        if overround > max_overround:
            br_history.append(bankroll)
            continue

        n_matches += 1
        p_implied  = implied_prob_shin(odds_arr)
        candidates: list[dict] = []

        for i, (outcome, p_key) in enumerate([
            ("home", "prob_home"), ("draw", "prob_draw"), ("away", "prob_away")
        ]):
            p_m = float(row.get(p_key, 0.0))
            odd = odds_arr[i]
            edge_min_here = get_dynamic_min_edge(league, odd) if league else min_edge

            if odd < min_odds or odd > max_odds or p_m <= 0:
                continue

            ev   = compute_ev(p_m, odd)
            edge = p_m - float(p_implied[i])

            # Filtro OOS: solo zonas con evidencia positiva
            in_zone = any(lo <= odd < hi for lo, hi in _oos_zones)
            if apply_oos_filter and not in_zone:
                continue

            if ev >= ev_threshold and edge >= edge_min_here:
                p_cons = conservative_p(p_m, float(p_implied[i]))
                candidates.append({
                    "outcome":        outcome,
                    "p_model":        p_m,
                    "p_implied":      float(p_implied[i]),
                    "p_conservative": p_cons,
                    "odds":           odd,
                    "ev":             ev,
                    "edge":           edge,
                    "overround":      overround,
                    "in_oos_zone":    in_zone,
                })

        if not candidates:
            br_history.append(bankroll)
            continue

        # Una sola apuesta por partido — mayor score compuesto (EV × edge)
        best = max(candidates, key=lambda x: x["ev"] * x["edge"])

        # Confianza del modelo (entropía)
        ph   = float(row.get("prob_home", 1/3))
        pd_  = float(row.get("prob_draw", 1/3))
        pa   = float(row.get("prob_away", 1/3))
        conf_level, _ = _model_confidence(ph, pd_, pa)

        # Stake
        if stake_strategy == "flat":
            stake = float(np.clip(
                bankroll * flat_stake_pct,
                bankroll * MIN_STAKE_PCT,
                bankroll * MAX_STAKE_PCT,
            ))
        elif stake_strategy == "kelly_conservative":
            # Delegar a kelly_pct_conservative — única fuente de verdad
            from ..betting.ev_calculator import kelly_pct_conservative
            stake_pct = kelly_pct_conservative(
                best["p_model"], best["p_implied"], best["odds"],
                fraction=kelly_fraction, confidence=conf_level,
            )
            stake = bankroll * stake_pct
        else:  # "kelly" — usa p_modelo (menos conservador, no recomendado)
            stake = kelly_stake_pct(
                best["p_model"], best["odds"], kelly_fraction, conf_level
            ) * bankroll

        if stake <= 0:
            br_history.append(bankroll)
            continue

        # Solo ahora accedemos al resultado (post-apuesta — anti-leakage)
        bankroll_before = bankroll
        result  = str(row.get("result", row.get("FTR", "")))
        mapping = {"home": "H", "draw": "D", "away": "A"}
        won     = result == mapping.get(best["outcome"], "")
        pnl     = stake * (best["odds"] - 1.0) if won else -stake
        bankroll += pnl

        bet_log.append({
            "date":           row["date"],
            "home_team":      row.get("home_team", ""),
            "away_team":      row.get("away_team", ""),
            "season":         row.get("season", ""),
            "outcome":        best["outcome"],
            "p_model":        round(best["p_model"], 5),
            "p_implied":      round(best["p_implied"], 5),
            "p_conservative": round(best["p_conservative"], 5),
            "odds":           round(best["odds"], 3),
            "ev":             round(best["ev"], 5),
            "edge":           round(best["edge"], 5),
            "overround":      round(best["overround"], 4),
            "in_oos_zone":    best["in_oos_zone"],
            "confidence":     conf_level,
            "stake":          round(stake, 4),
            "stake_pct":      round(stake / bankroll_before * 100, 3) if bankroll_before > 0 else 0,
            "won":            won,
            "pnl":            round(pnl, 4),
            "bankroll":       round(bankroll, 4),
        })
        br_history.append(bankroll)

    bets_df = pd.DataFrame(bet_log)
    bet_rate = len(bets_df) / max(n_matches, 1)

    metrics        = _compute_metrics(bets_df, initial_bankroll, br_history)
    period_metrics = _period_metrics(bets_df) if not bets_df.empty else {}

    result_dict: dict = {
        "metrics":          metrics,
        "period_metrics":   period_metrics,
        "bets":             bets_df,
        "bankroll_history": br_history,
        "bet_rate":         round(bet_rate, 4),
        "n_matches_total":  n_matches,
        "config": {
            "stake_strategy":   stake_strategy,
            "kelly_fraction":   kelly_fraction,
            "ev_threshold":     ev_threshold,
            "apply_oos_filter": apply_oos_filter,
            "max_overround":    max_overround,
            "oos_zones":        _oos_zones,
        },
    }

    # CLV post-hoc si hay closing odds
    if not bets_df.empty and _has_closing_odds(df):
        result_dict["clv"] = compute_clv(
            bets_df, raw_df=df,
            model_brier=model_brier, market_brier=market_brier,
        )

    return result_dict


# ══════════════════════════════════════════════════════════════════════════════
# MÉTRICAS
# ══════════════════════════════════════════════════════════════════════════════

def _compute_metrics(
    bets_df: pd.DataFrame,
    init_br: float,
    br_history: list[float],
) -> dict:
    """
    Métricas completas del backtest.

    Nuevas en v2.0:
    - kelly_growth_rate: g = E[log(1+retorno)]. Si g > 0, edge matemático real.
    - significance: t-test + IC 95% bootstrap sobre yield por apuesta.
    - max_drawdown_duration: apuestas consecutivas en drawdown.
    - yield_oos_zone: yield solo en zonas OOS confirmadas.
    - avg_edge, avg_p_conservative: diagnóstico de calidad de señales.
    """
    if bets_df.empty:
        return {"error": "No se realizaron apuestas con los filtros actuales."}

    br_arr       = np.array(br_history)
    peak         = np.maximum.accumulate(br_arr)
    dd           = (br_arr - peak) / peak
    pnl_arr      = bets_df["pnl"].values
    stakes       = bets_df["stake"].values
    total_staked = float(stakes.sum())
    total_pnl    = float(pnl_arr.sum())
    returns      = pnl_arr / np.where(stakes > 0, stakes, 1.0)

    # Kelly Growth Rate — la métrica más honesta de edge matemático
    # g > 0: edge real, vale la pena apostar
    # g ≤ 0: sin edge matemático aunque el yield medio sea positivo
    kg = float(np.mean(np.log1p(np.clip(returns, -0.9999, None))))

    # Sharpe por apuesta (no anualizado — más relevante para betting)
    sharpe = float(pnl_arr.mean() / pnl_arr.std()) if pnl_arr.std() > 0 else 0.0

    # Drawdown máximo en duración (número de apuestas consecutivas en DD)
    in_dd = dd < 0
    max_dd_dur = 0
    cur = 0
    for x in in_dd:
        cur = cur + 1 if x else 0
        max_dd_dur = max(max_dd_dur, cur)

    # Significancia estadística del yield
    se    = returns.std() / (len(returns) ** 0.5) if len(returns) > 1 else float("inf")
    t_st  = returns.mean() / se if se > 0 else 0.0
    pval  = float(2 * (1 - scipy_stats.t.cdf(abs(t_st), df=len(returns) - 1)))
    ic_lo = float(returns.mean() - 1.96 * se)
    ic_hi = float(returns.mean() + 1.96 * se)

    # ISSUE-013: IC bootstrap para yield
    boot_yield = _bootstrap_ci(returns, metric="mean", n_boot=10_000, confidence=0.95, seed=42)

    # Yield en zonas OOS — la métrica operativa real
    yield_oos, n_oos = _oos_zone_yield(bets_df)

    # RISK-011: probabilidad de ruina del backtest (Monte Carlo con stake fijo
    # y las tasas observadas). Es una métrica de riesgo, no una predicción.
    prob_ruin = None
    prob_dd30 = None
    try:
        from ..risk.risk_of_ruin import simulate_bankroll_fixed_stake
        _avg_stake_pct = (
            float(bets_df["stake"].mean() / init_br)
            if "stake" in bets_df.columns and init_br > 0 else 0.01
        )
        _sim = simulate_bankroll_fixed_stake(
            initial_bankroll=init_br,
            win_rate=float(bets_df["won"].mean()),
            avg_odds=float(bets_df["odds"].mean()),
            stake_pct=max(min(_avg_stake_pct, 0.03), 0.0005),
            n_bets=max(len(bets_df), 50),
            n_simulations=2000,
            seed=42,
        )
        prob_ruin = round(float(_sim["prob_ruin"]), 4)
        prob_dd30 = round(float(_sim["prob_drawdown_30pct"]), 4)
    except Exception:
        pass

    metrics: dict = {
        # Base
        "n_bets":           len(bets_df),
        "win_rate":         round(float(bets_df["won"].mean()), 4),
        "total_staked":     round(total_staked, 2),
        "total_pnl":        round(total_pnl, 2),
        "roi":              round(total_pnl / init_br, 4),
        "yield":            round(total_pnl / total_staked if total_staked > 0 else 0, 4),
        "final_bankroll":   round(float(br_arr[-1]), 2),
        "max_drawdown":     round(float(dd.min()), 4),
        "max_drawdown_duration": int(max_dd_dur),
        "sharpe_per_bet":   round(sharpe, 4),
        # Riesgo de cola: CVaR95 (Expected Shortfall) de retornos y PnL.
        # Es una medida coherente y complementa a max_drawdown (una sola
        # trayectoria). No cambia decisiones por sí sola; se reporta.
        "cvar95_return":    round(cvar95(returns), 4),
        "cvar95_pnl":       round(cvar95(pnl_arr), 2),
        "prob_ruin":        prob_ruin,
        "prob_drawdown_30pct": prob_dd30,
        # Edge matemático
        "kelly_growth_rate": round(kg, 6),
        "kg_positive":       kg > 0,
        # Calidad de señales
        "avg_ev_model":      round(float(bets_df["ev"].mean()), 5),
        "avg_edge":          round(float(bets_df["edge"].mean()), 5) if "edge" in bets_df.columns else None,
        "avg_odds":          round(float(bets_df["odds"].mean()), 3),
        "avg_p_conservative": round(float(bets_df["p_conservative"].mean()), 4) if "p_conservative" in bets_df.columns else None,
        "pct_in_oos_zone":   round(float(bets_df["in_oos_zone"].mean()), 3) if "in_oos_zone" in bets_df.columns else None,
        # Yield OOS
        "yield_oos_zone":    round(yield_oos, 4) if yield_oos is not None else None,
        "n_bets_oos_zone":   n_oos,
        # Significancia
        "significance": {
            "t_stat":          round(t_st, 3),
            "p_value":         round(pval, 4),
            "ic_95_lo":        round(ic_lo, 4),
            "ic_95_hi":        round(ic_hi, 4),
            "ic_95_lo_pct":    round(ic_lo * 100, 2),
            "ic_95_hi_pct":    round(ic_hi * 100, 2),
            "significant_p05": pval < 0.05,
            "significant_p10": pval < 0.10,
            # ISSUE-013: IC bootstrap para yield
            "bootstrap_yield_ci": {
                "point_estimate": round(boot_yield["point_estimate"], 4),
                "ci_95_lo":       round(boot_yield["ci_lo"], 4),
                "ci_95_hi":       round(boot_yield["ci_hi"], 4),
                "ci_width":       round(boot_yield["ci_width"], 4),
                "n_boot":         boot_yield["n_boot"],
            },
        },
    }

    _log_metrics(metrics)
    return metrics


def _log_metrics(m: dict) -> None:
    sig  = m.get("significance", {})
    kg   = m.get("kelly_growth_rate", 0)
    p    = sig.get("p_value", 1.0)
    sig_flag = "p<0.05" if sig.get("significant_p05") else f"p={p:.3f}"
    logger.info(
        "Backtest: n=%d | Win=%.1f%% | Yield=%+.2f%% | ROI=%+.2f%% | "
        "DD=%.1f%% (%d bets) | Sharpe=%.3f | KGR=%.6f %s | %s",
        m["n_bets"], m["win_rate"]*100, m["yield"]*100, m["roi"]*100,
        m["max_drawdown"]*100, m["max_drawdown_duration"],
        m["sharpe_per_bet"], kg,
        "OK" if kg > 0 else "NO-EDGE",
        sig_flag,
    )
    ic = sig.get
    logger.info(
        "  IC 95%% yield: [%+.1f%%, %+.1f%%] | "
        "Yield OOS zones: %s (n=%d)",
        ic("ic_95_lo_pct", 0), ic("ic_95_hi_pct", 0),
        f'{m["yield_oos_zone"]*100:+.2f}%%' if m.get("yield_oos_zone") is not None else "N/D",
        m.get("n_bets_oos_zone", 0),
    )


def _period_metrics(bets_df: pd.DataFrame) -> dict:
    """
    Métricas por temporada para detectar degradación temporal.

    Yield significativamente peor en la última temporada → data drift.
    También calcula Kelly Growth Rate por temporada — si KGR < 0 en las
    últimas 2 temporadas, el edge puede haber desaparecido.
    """
    if "season" not in bets_df.columns or bets_df["season"].nunique() < 2:
        return {}
    result: dict = {}
    for season, grp in bets_df.groupby("season"):
        ts      = float(grp["stake"].sum())
        pnl_s   = grp["pnl"].values
        stakes_s = grp["stake"].values
        returns_s = pnl_s / np.where(stakes_s > 0, stakes_s, 1.0)
        kg_s    = float(np.mean(np.log1p(np.clip(returns_s, -0.9999, None))))
        yield_oos_s, n_oos_s = _oos_zone_yield(grp)
        result[str(season)] = {
            "n_bets":            len(grp),
            "yield":             round(grp["pnl"].sum() / ts if ts > 0 else 0.0, 4),
            "win_rate":          round(float(grp["won"].mean()), 4),
            "avg_ev":            round(float(grp["ev"].mean()), 4),
            "avg_odds":          round(float(grp["odds"].mean()), 3),
            "kelly_growth_rate": round(kg_s, 6),
            "yield_oos_zone":    round(yield_oos_s, 4) if yield_oos_s is not None else None,
            "n_bets_oos_zone":   n_oos_s,
        }
    return result


def _oos_zone_yield(bets_df: pd.DataFrame) -> tuple[Optional[float], int]:
    """Yield en zonas OOS con evidencia positiva."""
    if "odds" not in bets_df.columns or bets_df.empty:
        return None, 0
    mask = bets_df.get("in_oos_zone", pd.Series(False, index=bets_df.index))
    if not mask.any():
        # Fallback: calcular desde odds usando la MISMA fuente que producción.
        # OOS_ZONES se importa del registro canónico; si cambia la zona
        # validada, el backtest la sigue.
        mask = bets_df["odds"].map(in_oos_zone)
    sub = bets_df[mask]
    if len(sub) < 5:
        return None, 0
    ts = float(sub["stake"].sum())
    return (float(sub["pnl"].sum()) / ts if ts > 0 else None), len(sub)


def _has_closing_odds(df: pd.DataFrame) -> bool:
    closing_cols = [
        ["mkt_close_h", "mkt_close_d", "mkt_close_a"],
        ["mkt_max_h",   "mkt_max_d",   "mkt_max_a"],
    ]
    return any(all(c in df.columns for c in cols) for cols in closing_cols)


# ══════════════════════════════════════════════════════════════════════════════
# RESUMEN EN CONSOLA
# ══════════════════════════════════════════════════════════════════════════════

def print_backtest_summary(result: dict, title: str = "BACKTEST") -> None:
    """
    Imprime un resumen formateado en consola.

    Incluye Kelly Growth Rate, significancia y yield por zona OOS.
    """
    m    = result.get("metrics", {})
    pm   = result.get("period_metrics", {})
    cfg  = result.get("config", {})
    clv  = result.get("clv", {})
    sig  = m.get("significance", {})
    kg   = m.get("kelly_growth_rate", 0)
    W    = 65

    lines = [
        "", "=" * W,
        f"  {title}",
        f"  Kelly: {cfg.get('kelly_fraction',0)*100:.0f}%  |  "
        f"EV threshold: {cfg.get('ev_threshold',0)*100:.0f}%  |  "
        f"OOS filter: {'ON' if cfg.get('apply_oos_filter') else 'OFF'}",
        "=" * W,
    ]

    if "error" in m:
        lines += [f"  {m['error']}", "=" * W, ""]
        print("\n".join(lines))
        return

    # Métricas principales
    p_val    = sig.get("p_value", 1.0)
    sig_flag = "[p<0.05]" if sig.get("significant_p05") else (
               "[p<0.10]" if sig.get("significant_p10") else f"[p={p_val:.2f}]")
    kg_flag  = "[OK edge matematico]" if kg > 0 else "[SIN edge matematico]"

    lines += [
        f"  {'Apuestas':30s} {m['n_bets']:>8}",
        f"  {'Win rate':30s} {m['win_rate']*100:>7.1f}%",
        f"  {'Yield total':30s} {m['yield']*100:>+7.2f}%",
        f"  {'Yield zonas OOS':30s} "
        + (f"{m['yield_oos_zone']*100:>+7.2f}%  (n={m['n_bets_oos_zone']})"
           if m.get("yield_oos_zone") is not None else "        N/D"),
        f"  {'ROI sobre bankroll':30s} {m['roi']*100:>+7.2f}%",
        f"  {'Bankroll final':30s} {m['final_bankroll']:>8.2f}€",
        f"  {'Max drawdown':30s} {m['max_drawdown']*100:>7.1f}%  ({m['max_drawdown_duration']} bets)",
        f"  {'CVaR95 retorno':30s} {m.get('cvar95_return', 0.0)*100:>+7.2f}%  (cola media)",
        f"  {'Sharpe por apuesta':30s} {m['sharpe_per_bet']:>8.3f}",
        f"  {'Kelly Growth Rate':30s} {kg:>+8.6f}  {kg_flag}",
        "",
        f"  Significancia yield: t={sig.get('t_stat',0):.2f} {sig_flag}",
        f"  IC 95%%: [{sig.get('ic_95_lo_pct',0):+.1f}%%, {sig.get('ic_95_hi_pct',0):+.1f}%%]",
        f"  Apuestas/partido: {result.get('bet_rate',0):.1%}",
    ]

    # CLV
    if clv and clv.get("clv_available"):
        clv_sig = "[p<0.05]" if clv["significance"].get("significant_p05") else "[no sig.]"
        lk = clv.get("luck", {})
        lines += [
            "",
            f"  {'CLV medio':30s} {clv['clv_mean_pct']:>+7.3f}%  {clv_sig}",
            f"  {'Luck score (yield-CLV)':30s} {lk.get('luck_pct', 0):>+7.3f}%",
        ]
        if clv.get("expected_clv") is not None:
            lines.append(
                f"  {'CLV esperado (Brier)':30s} {clv['expected_clv']*100:>+7.3f}%"
            )

    # Por temporada
    if pm:
        lines += ["", "  POR TEMPORADA:"]
        for season, sm in sorted(pm.items()):
            kg_s  = sm.get("kelly_growth_rate", 0)
            y_oos = sm.get("yield_oos_zone")
            lines.append(
                f"  {'  '+season:<30} n={sm['n_bets']:3d} | "
                f"yield {sm['yield']*100:>+6.2f}%% | "
                f"OOS {y_oos*100:>+5.1f}%%" if y_oos is not None else
                f"  {'  '+season:<30} n={sm['n_bets']:3d} | "
                f"yield {sm['yield']*100:>+6.2f}%% | "
                f"KGR {kg_s:>+.5f}"
            )

    lines += ["=" * W, ""]
    print("\n".join(lines))


# ══════════════════════════════════════════════════════════════════════════════
# CLV POST-HOC
# ══════════════════════════════════════════════════════════════════════════════

def compute_clv(
    bets_df:      pd.DataFrame,
    raw_df:       Optional[pd.DataFrame] = None,
    model_brier:  Optional[float] = None,
    market_brier: Optional[float] = None,
) -> dict:
    """
    Closing Line Value post-hoc.

    Delega al módulo clv.py v2.0 que implementa:
      - CLV logarítmico + ponderado por stake (wCLV)
      - Significancia estadística (t-test + bootstrap IC 95%)
      - luck_score: yield_real - clv_mean
      - expected_clv basado en Brier modelo vs mercado
      - Degradación temporal (CLV últimas 30 apuestas vs histórico)
      - Desglose por temporada

    Args:
        model_brier:  Brier Score del modelo — para expected_clv.
        market_brier: Brier Score del mercado Shin — para expected_clv.
    """
    from ..betting.clv import compute_clv as _clv, enrich_bets_with_closing
    df = bets_df
    if raw_df is not None:
        df = enrich_bets_with_closing(bets_df, raw_df)
    return _clv(df, model_brier=model_brier, market_brier=market_brier)


def run_backtest_rust(
    df: pd.DataFrame,
    initial_bankroll: float = 1000.0,
    kelly_fraction: float = DEFAULT_KELLY_FRACTION,
    ev_threshold: float = DEFAULT_EV_THRESHOLD,
    min_odds: float = 1.00,
    max_odds: float = 15.0,
    max_overround: float = MAX_OVERROUND,
    apply_oos_filter: bool = True,
    league: str = "",
) -> dict:
    """Backtest rápido con el crate Rust (164x en 10k partidos).

    Opt-in: `EDGEBET_RUST_BACKTEST=1`. Devuelve un dict compatible con las
    métricas principales de `run_backtest`; no incluye el DataFrame de bets
    ni period_metrics (el crate solo devuelve el resumen).
    """
    import os

    if os.environ.get("EDGEBET_RUST_BACKTEST", "0") != "1" or _RUST_BACKTEST is None:
        return run_backtest(
            df, initial_bankroll=initial_bankroll, kelly_fraction=kelly_fraction,
            ev_threshold=ev_threshold, min_odds=min_odds, max_odds=max_odds,
            max_overround=max_overround, apply_oos_filter=apply_oos_filter,
            league=league,
        )

    df = df.sort_values("date").reset_index(drop=True)
    result_col = "FTR" if "FTR" in df.columns else "result"
    encoded = df[result_col].astype(str).str.upper().map({"H": 0, "D": 1, "A": 2})
    if encoded.isna().any():
        raise ValueError("FTR/result debe ser H/D/A")
    summary = _RUST_BACKTEST.backtest_summary(
        df["prob_home"].astype(float).tolist(),
        df["prob_draw"].astype(float).tolist(),
        df["prob_away"].astype(float).tolist(),
        df["mkt_odds_h"].astype(float).tolist(),
        df["mkt_odds_d"].astype(float).tolist(),
        df["mkt_odds_a"].astype(float).tolist(),
        encoded.astype(float).tolist(),
        float(ev_threshold), float(min_odds), float(max_odds), float(max_overround),
        bool(apply_oos_filter), 0.0, 1.0,
        league, float(initial_bankroll), float(kelly_fraction),
    )
    return {
        "metrics": {
            "n_matches": int(summary["n_matches"]),
            "n_bets": int(summary["n_bets"]),
            "wins": int(summary["wins"]),
            "win_rate": float(summary["win_rate"]),
            "total_pnl": float(summary["total_pnl"]),
            "total_staked": float(summary["total_staked"]),
            "final_bankroll": float(summary["final_bankroll"]),
            "yield_pct": float(summary["yield_pct"]),
            "roi": float(summary["roi"]),
        },
        "bankroll_history": [],
        "bets": pd.DataFrame(),
        "period_metrics": {},
        "bet_rate": float(summary["n_bets"]) / max(1, int(summary["n_matches"])),
        "engine": "rust",
    }
