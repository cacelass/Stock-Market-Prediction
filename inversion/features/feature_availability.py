# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
edgebet/features/feature_availability.py — Contrato de disponibilidad temporal.

ISSUE-008: Contrato explícito de cuándo cada feature está disponible
(pre-kickoff, post-match, o ambas).

Cada feature se clasifica en:
  - PRE_KICKOFF: disponible antes del partido (cuotas, ELO, lineup, contexto)
  - POST_MATCH: disponible después del partido (goles, xG, resultados)
  - BOTH: disponible en ambos momentos (pero con datos diferentes)

Regla de integridad: las features POST_MATCH NO pueden usarse en predicción
pre-kickoff sin un mecanismo de expurgo temporal (rolling stats con shift).
"""
from __future__ import annotations

from typing import Literal

# ──────────────────────────────────────────────────────────────────────────
# Tipos
# ──────────────────────────────────────────────────────────────────────────

Availability = Literal["PRE_KICKOFF", "POST_MATCH", "BOTH"]


class FeatureAvailabilityContract:
    """Contrato de disponibilidad temporal de features.

    Cada feature se declara con su disponibilidad y su fuente de datos.
    Se valida en runtime contra el DataFrame para detectar desvíos.
    """

    def __init__(self) -> None:
        # feature_name → (availability, description)
        self._features: dict[str, tuple[str, str]] = {}

    def register(self, name: str, availability: str, description: str = "") -> None:
        """Registra una feature con su disponibilidad temporal."""
        if availability not in ("PRE_KICKOFF", "POST_MATCH", "BOTH"):
            raise ValueError(f"Availability inválida para '{name}': {availability}")
        self._features[name] = (availability, description)

    def get(self, name: str) -> tuple[str, str] | None:
        """Devuelve (availability, description) o None si no registrada."""
        return self._features.get(name)

    def get_pre_kickoff_features(self) -> list[str]:
        """Features disponibles pre-kickoff (sin leakage)."""
        return [
            name for name, (avail, _) in self._features.items()
            if avail == "PRE_KICKOFF" or avail == "BOTH"
        ]

    def get_post_match_features(self) -> list[str]:
        """Features solo disponibles post-match."""
        return [
            name for name, (avail, _) in self._features.items()
            if avail == "POST_MATCH"
        ]

    def assert_no_leakage(self, feature_names: list[str]) -> list[str]:
        """Verifica que ninguna feature POST_MATCH está en el DataFrame sin
        mecanismo de expurgo temporal.

        Returns: lista de features leaky (vacía si todo OK).
        """
        leaky = []
        post_match = set(self.get_post_match_features())
        for col in feature_names:
            if col in post_match:
                leaky.append(col)
        return leaky


# ──────────────────────────────────────────────────────────────────────────
# Contrato CANÓNICO (instancia global)
# ──────────────────────────────────────────────────────────────────────────

CONTRACT = FeatureAvailabilityContract()

# ── Bloque 1: Rolling stats ─────────────────────────────────────────────
for side in ["home", "away"]:
    for w in ["3", "5", "7", "10", "14", "21", "30"]:
        CONTRACT.register(
            f"f_goals_scored_{side}_r{w}", "BOTH",
            f"Goles marcados por {side} en últimos {w} partidos (rolling con shift)."
        )
        CONTRACT.register(
            f"f_goals_conceded_{side}_r{w}", "BOTH",
            f"Goles concedidos por {side} en últimos {w} partidos (rolling con shift)."
        )
        CONTRACT.register(
            f"f_xg_scored_{side}_r{w}", "BOTH",
            f"xG marcado por {side} en últimos {w} partidos (rolling con shift)."
        )
        CONTRACT.register(
            f"f_xg_conceded_{side}_r{w}", "BOTH",
            f"xG concedido por {side} en últimos {w} partidos (rolling con shift)."
        )
        CONTRACT.register(
            f"f_xg_diff_{side}_r{w}", "BOTH",
            f"Diferencia xG por {side} en últimos {w} partidos (rolling con shift)."
        )
        CONTRACT.register(
            f"f_sot_{side}_r{w}", "BOTH",
            f"Tiros a puerta por {side} en últimos {w} partidos."
        )
        CONTRACT.register(
            f"f_corners_{side}_r{w}", "BOTH",
            f"Córners por {side} en últimos {w} partidos."
        )

for w in ["3", "5"]:
    CONTRACT.register(
        f"f_form_pts_{side}_r{w}", "BOTH",
        f"Puntos de forma por {side} en últimos {w} partidos."
    )

# ── Bloque 2: Elo ────────────────────────────────────────────────────────
elo_entries = [
    ("f_elo_home", "Rating ELO del local (actualizado tras cada partido)."),
    ("f_elo_away", "Rating ELO del visitante (actualizado tras cada partido)."),
    ("f_elo_diff", "Diferencia ELO (home - away)."),
    ("f_elo_home_norm", "ELO home normalizado [0,1]."),
    ("f_elo_away_norm", "ELO away normalizado [0,1]."),
    ("f_elo_win_prob_home", "Probabilidad implícita de victoria local desde ELO."),
    ("f_elo_win_prob_away", "Probabilidad implícita de victoria visitante desde ELO."),
    ("f_elo_edge", "Borde logit ELO+home_advantage."),
    ("f_elo_form_blend_home", "Mezcla ELO+forma local."),
    ("f_elo_form_blend_away", "Mezcla ELO+forma visitante."),
    ("f_elo_form_blend_diff", "Diferencia de mezcla ELO+forma."),
]
for name, desc in elo_entries:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 3: Fatiga ────────────────────────────────────────────────────
for name, desc in [
    ("f_games_21d_home", "Partidos jugados por local en últimos 21 días."),
    ("f_games_21d_away", "Partidos jugados por visitante en últimos 21 días."),
    ("f_rest_days_home", "Días de descanso del local desde último partido."),
    ("f_rest_days_away", "Días de descanso del visitante desde último partido."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 4: H2H ────────────────────────────────────────────────────────
for name, desc in [
    ("f_h2h_home_win_rate", "Win rate local en H2H (últimos 6)."),
    ("f_h2h_draw_rate", "Draw rate H2H."),
    ("f_h2h_away_win_rate", "Win rate visitante en H2H (últimos 6)."),
    ("f_h2h_avg_goals", "Media goles totales en H2H."),
    ("f_h2h_goals_var", "Varianza goles en H2H."),
    ("f_h2h_home_goals", "Goles medios del local-de-hoy en H2H."),
    ("f_h2h_away_goals", "Goles medios del visitante-de-hoy en H2H."),
    ("f_h2h_n_meetings", "Número de enfrentamientos previos."),
    ("f_h2h_recency_delta", "Momentum H2H reciente vs antiguo."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 5: Lineup ────────────────────────────────────────────────────
for name, desc in [
    ("f_lineup_strength_home", "Fuerza del alineación local (probable)."),
    ("f_lineup_strength_away", "Fuerza del alineación visitante (probable)."),
    ("f_lineup_strength_delta", "Diferencia de fuerza de alineación."),
    ("f_key_absences_home", "Jugadores clave ausentes local."),
    ("f_key_absences_away", "Jugadores clave ausentes visitante."),
    ("f_absence_impact", "Impacto estimado de ausencias."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 6: Contexto ───────────────────────────────────────────────────
for name, desc in [
    ("f_season_progress", "Día de la temporada [0-1]."),
    ("f_competition", "Liga/competición."),
    ("f_is_derby", "Es derbi (0/1)."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 7: Árbitro ───────────────────────────────────────────────────
for name, desc in [
    ("f_ref_yellows_per_game", "Tarjetas amarillas/media del árbitro."),
    ("f_ref_reds_per_game", "Tarjetas rojas/media del árbitro."),
    ("f_ref_penalties_per_game", "Penaltis/media del árbitro."),
    ("f_ref_corners_per_game", "Córners/media del árbitro."),
    ("f_ref_strictness", "Índice de estrictud del árbitro."),
    ("f_ref_n_matches", "Partidos arbitrados por este árbitro."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 8: Home advantage ────────────────────────────────────────────
for name, desc in [
    ("f_home_adv_goals", "Ventaja local histórica en goles."),
    ("f_home_adv_xg", "Ventaja local histórica en xG."),
    ("f_home_adv_pts", "Ventaja local histórica en puntos."),
    ("f_home_consistency", "Consistencia local como local."),
    ("f_stadium_capacity", "Capacidad del estadio local."),
    ("f_away_travel_km", "Kilómetros de viaje del visitante."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 9: Opponent-adjusted xG ──────────────────────────────────────
for name, desc in [
    ("f_oa_rolling_xgf_home", "xGF OA local (rolling con shift, anti-leakage)."),
    ("f_oa_rolling_xgf_away", "xGF OA visitante (rolling con shift, anti-leakage)."),
    ("f_oa_rolling_xga_home", "xGA OA local (rolling con shift, anti-leakage)."),
    ("f_oa_rolling_xga_away", "xGA OA visitante (rolling con shift, anti-leakage)."),
    ("f_oa_attack_delta", "Diferencia ataque OA."),
    ("f_oa_defense_delta", "Diferencia defensa OA."),
    ("f_oa_rival_sample_h", "Tamaño muestra rivales local."),
    ("f_oa_rival_sample_a", "Tamaño muestra rivales visitante."),
    ("f_oa_own_sample_h", "Tamaño muestra propia local."),
    ("f_oa_own_sample_a", "Tamaño muestra propia visitante."),
]:
    CONTRACT.register(name, "BOTH", desc)

# ── Bloque 10: Strength ratings ──────────────────────────────────────────
for name, desc in [
    ("f_attack_strength_home", "Fuerza de ataque local."),
    ("f_defense_strength_home", "Fuerza de defensa local."),
    ("f_attack_strength_away", "Fuerza de ataque visitante."),
    ("f_defense_strength_away", "Fuerza de defensa visitante."),
    ("f_strength_score", "Puntuación de fuerza general."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 11: Squad quality ────────────────────────────────────────────
for name, desc in [
    ("f_squad_xg_potential_home", "Potencial xG del plantel local."),
    ("f_squad_xg_potential_away", "Potencial xG del plantel visitante."),
    ("f_squad_top3_xg_home", "xG top 3 jugadores local."),
    ("f_squad_top3_xg_away", "xG top 3 jugadores visitante."),
    ("f_squad_xg_delta", "Diferencia de potencial xG."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 12: Forma por competición ────────────────────────────────────
for name, desc in [
    ("f_form_liga_pts_home", "Puntos de forma en liga (local)."),
    ("f_form_liga_pts_away", "Puntos de forma en liga (visitante)."),
    ("f_form_europe_pts_home", "Puntos de forma en Europa (local)."),
    ("f_form_europe_pts_away", "Puntos de forma en Europa (visitante)."),
    ("f_form_any_pts_home", "Puntos de forma en cualquier competición (local)."),
    ("f_xg_overperf_home", "Sobreperformancia xG local."),
    ("f_xg_overperf_away", "Sobreperformancia xG visitante."),
    ("f_xg_overperf_delta", "Diferencia sobreperformancia xG."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 13: Factores contextuales ────────────────────────────────────
for name, desc in [
    ("f_matchday", "Jornada de la temporada."),
    ("f_away_title_pressure", "Presión por título visitante."),
    ("f_days_since_fifa_window", "Días desde ventana FIFA."),
    ("f_post_fifa_fatigue", "Fatiga post-FIFA."),
    ("f_weekday_kickoff", "Día de la semana del kickoff."),
    ("f_recent_extratime_home", "Partidos recientes con prórroga (local)."),
    ("f_recent_extratime_away", "Partidos recientes con prórroga (visitante)."),
    ("f_season_high_relegation", "Presión por descenso (local)."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 14: Set pieces ────────────────────────────────────────────────
for name, desc in [
    ("f_sp_specialist_away", "Especialista en saques visitante."),
    ("f_sp_xg_for_home", "xG de saques de esquina local."),
    ("f_sp_xg_for_away", "xG de saques de esquina visitante."),
    ("f_sp_xg_against_home", "xG concedido en saques local."),
    ("f_sp_xg_against_away", "xG concedido en saques visitante."),
    ("f_corners_xg_potential_h", "Potencial xG en córners local."),
    ("f_corners_xg_potential_a", "Potencial xG en córners visitante."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 15: Momentum ──────────────────────────────────────────────────
for name, desc in [
    ("f_ewma_xg_for_home", "EWMA xGF local."),
    ("f_ewma_xg_for_away", "EWMA xGF visitante."),
    ("f_ewma_xg_against_home", "EWMA xGA local."),
    ("f_ewma_xg_against_away", "EWMA xGA visitante."),
    ("f_ewma_goals_home", "EWMA goles marcados local."),
    ("f_ewma_goals_away", "EWMA goles marcados visitante."),
    ("f_ewma_goals_conceded_home", "EWMA goles concedidos local."),
    ("f_ewma_goals_conceded_away", "EWMA goles concedidos visitante."),
    ("f_streak_wins_home", "Racha victorias local."),
    ("f_streak_wins_away", "Racha victorias visitante."),
    ("f_streak_no_win_home", "Racha sin victoria local."),
    ("f_streak_no_win_away", "Racha sin victoria visitante."),
    ("f_streak_clean_home", "Racha portería a cero local."),
    ("f_streak_clean_away", "Racha portería a cero visitante."),
    ("f_xg_luck_home", "Suerte xG local."),
    ("f_xg_luck_away", "Suerte xG visitante."),
    ("f_variance_perf_home", "Varianza rendimiento local."),
    ("f_variance_perf_away", "Varianza rendimiento visitante."),
    ("f_variance_delta", "Diferencia varianza rendimiento."),
    ("f_momentum_home_exp", "Momentum exponencial local."),
    ("f_momentum_away_exp", "Momentum exponencial visitante."),
    ("f_momentum_exp_delta", "Diferencia momentum exponencial."),
    ("f_days_last_game_home", "Días desde último partido local."),
    ("f_days_last_game_away", "Días desde último partido visitante."),
    ("f_rest_days_delta", "Diferencia días de descanso."),
    ("f_draw_streak_away", "Racha empates visitante."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 16: Mercado pre-partido ───────────────────────────────────────
for name, desc in [
    ("f_prob_mkt_home", "Probabilidad implícita mercado local (apertura)."),
    ("f_prob_mkt_draw", "Probabilidad implícita mercado empate (apertura)."),
    ("f_close_draw_shin", "Probabilidad cierre empate Shin."),
    ("f_prob_mkt_away", "Probabilidad implícita mercado visitante (apertura)."),
    ("f_ou25_implied", "Prob implícita over 2.5 goles (apertura)."),
    ("f_pinnacle_ou_implied", "Prob implícita over 2.5 Pinnacle closing."),
    ("f_mkt_move_h", "Movimiento cuota local open→close."),
    ("f_mkt_move_d", "Movimiento cuota empate open→close."),
    ("f_mkt_move_a", "Movimiento cuota visitante open→close."),
]:
    CONTRACT.register(name, "BOTH", desc)

# ── Bloque 16b: Pinnacle closing odds ────────────────────────────────────
for name, desc in [
    ("f_pinn_prob_close_home", "Prob Pinnacle closing local."),
    ("f_pinn_prob_close_draw", "Prob Pinnacle closing empate."),
    ("f_pinn_prob_close_away", "Prob Pinnacle closing visitante."),
    ("f_pinn_prob_close_devig_home", "Prob Pinnacle closing devig local."),
    ("f_pinn_prob_close_devig_draw", "Prob Pinnacle closing devig empate."),
    ("f_pinn_prob_close_devig_away", "Prob Pinnacle closing devig visitante."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 16c: Market features ──────────────────────────────────────────
for name, desc in [
    ("f_odds_variance", "Varianza cuotas entre bookies."),
    ("f_consensus_spread", "Dispersión consenso mercado."),
    ("f_overround", "Margen bookmaker."),
    ("f_squad_value_proxy", "Proxy valor plantilla."),
    ("f_squad_value_real", "Valor real plantilla."),
    ("f_pinnacle_drift_open_close", "Deriva Pinnacle open→close."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 17: xG pressure ──────────────────────────────────────────────
for name, desc in [
    ("f_xg_pressure_home", "Presión xG local con decay temporal."),
    ("f_xg_pressure_away", "Presión xG visitante con decay temporal."),
    ("f_xg_pressure_delta", "Diferencia presión xG."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 18: Microestructura de mercado ────────────────────────────────
# OFF-CONTRACT: no consumido por get_feature_columns() aún.
# CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 19: Zona específica ──────────────────────────────────────────
for name, desc in [
    ("f_zone_odds_home", "Cuota zona local."),
    ("f_zone_odds_away", "Cuota zona visitante."),
    ("f_zone_class", "Clase de zona."),
]:
    CONTRACT.register(name, "PRE_KICKOFF", desc)

# ── Bloque 20: Features generadas no registradas (auditoría 2026-11-19) ──
# El contrato manual había quedado desincronizado. Se registran las features
# que `get_feature_columns()` sí genera. Las de mercado/cierre son PRE_KICKOFF;
# el resto son rolling/derivadas con shift (BOTH).
_PRE = (
    "f_pinnacle_close_", "f_odds_vol_", "f_overround_open",
    "f_league_id", "f_odds_zone_indicator",
)
_EXTRA_FEATURES = [
    "f_form_pts_home_r3", "f_form_pts_home_r5",
    "f_pinnacle_close_home", "f_pinnacle_close_draw", "f_pinnacle_close_away",
    "f_draw_rate_home_r5", "f_draw_rate_away_r5", "f_draw_rate_away_r10",
    "f_sot_ratio_home", "f_sot_ratio_away",
    "f_ht_goals_home_r5", "f_yellow_home_r5", "f_yellow_away_r5",
    "f_odds_vol_home", "f_odds_vol_away", "f_overround_open",
    "f_pts_ratio_home", "f_pts_ratio_away",
    "f_goal_diff_season_home", "f_goal_diff_season_away",
    "f_btts_rate_home", "f_btts_rate_away",
    "f_clean_sheet_rate_home", "f_clean_sheet_rate_away",
    "f_scoring_rate_home", "f_scoring_rate_away",
    "f_goals_per_shot_home", "f_goals_per_shot_away",
    "f_pts_ratio_diff",
    "f_clean_sheet_rate5_home", "f_clean_sheet_rate5_away", "f_clean_sheet_rate5_diff",
    "f_rest_diff_home", "f_form_gd_home_r5", "f_form_gd_away_r5",
    "f_league_id", "f_goals_expectation_vs_opponent", "f_dominance_asymmetry",
    "f_odds_zone_indicator", "f_xg_diff_ratio",
    "f_games_7d_home", "f_games_7d_away",
    "f_h2h_dominance", "f_h2h_margin",
    "f_ppg_role_home_r10", "f_ppg_role_away_r10",
    "f_gd_role_home_r10", "f_gd_role_away_r10", "f_ppg_role_diff_r10",
    "f_prior_lh_mult",
]
for _name in _EXTRA_FEATURES:
    _avail = "PRE_KICKOFF" if _name.startswith(_PRE) else "BOTH"
    CONTRACT.register(_name, _avail, "Feature generada por get_feature_columns().")
