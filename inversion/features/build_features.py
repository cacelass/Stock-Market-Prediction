# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
Build features — feature engineering pipeline.

RUST-008: Usa crates Rust cuando disponibles (build_features, opponent, momentum).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
import gc
import logging
from typing import Optional, Any
import numpy as np
import pandas as pd

from inversion.features.contextual_factors import add_contextual_features
from inversion.features.feature_availability import CONTRACT  # noqa: F401 — re-exported para tests
from inversion.features.feature_impl import (  # noqa: F401 — re-exported for tests & CLI
    _KNOWN_DERBIS,
    DECAY_HALF_LIFE,
    ELO_BASE,
    ELO_DECAY,
    ELO_K,
    FATIGUE_DAYS,
    FORBIDDEN_FEATURE_PREFIXES,
    FORBIDDEN_PREFIXES,
    H2H_LOOKBACK,
    LEAKY_OA_FEATURES,
    PRESS_DECAY_HALF_LIFE,
    PRESS_FEATURE_COLUMNS,
    ROLLING_WINDOWS,
    ROLLING_WINDOWS_BY_LEAGUE,
    add_context_features,
    add_elo_ratings,
    add_fatigue_features,
    add_h2h_features,
    add_lineup_features,
    add_market_derived_features,
    add_regression_features,
    add_rolling_stats,
    add_season_stats,
    add_sot_efficiency_features,
    add_xg_pressure_features,
)
from inversion.features.home_advantage import add_home_advantage_features
from inversion.features.momentum import add_momentum_features
from inversion.features.opponent_adjusted import add_competition_form, add_opponent_adjusted_xg, add_squad_quality_features, estimate_team_strengths
from inversion.features.referee_features import compute_referee_stats
from inversion.features.set_pieces import add_set_piece_features

from inversion.features.technical_analysis import (
    TA_FEATURE_COLUMNS,
    add_pivot_features,
    add_support_resistance_features,
    add_technical_analysis_features,
    add_trend_structure_features,
)

# ── Rust import ───────────────────────────────────────────────────────────
_RUST_AVAILABLE = False
try:
    import build_features as _rust_build_features  # noqa: F401
    import opponent as _rust_opponent  # noqa: F401

    _RUST_AVAILABLE = True
except ImportError:
    pass

# ── Temporal clustering (PAPER-0377, arXiv 1508.04900v3) ──────────────────
# Import guardado: si el módulo (o sklearn) no está disponible el builder
# sigue funcionando sin las columnas tc_*/market_state (skip documentado en
# add_temporal_clustering_features y cubierto por test).
_TEMPORAL_CLUSTERING_AVAILABLE = False
try:
    from inversion.regime.temporal_clustering import TemporalMarketStateClusterer, rolling_correlation_vectors

    _TEMPORAL_CLUSTERING_AVAILABLE = True
except ImportError:
    TemporalMarketStateClusterer = None  # type: ignore[misc, assignment]
    rolling_correlation_vectors = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

__all__ = [
    # Main pipeline
    "build_features",
    "build_features_pipeline",
    "add_sentiment_features",
    "add_regime_column",
    "ENHANCED_SENTIMENT_COLUMNS",
    "add_zone_specific_features",
    "get_feature_columns",
    # Temporal clustering (PAPER-0377)
    "add_temporal_clustering_features",
    "TEMPORAL_CLUSTERING_PROXY_COLUMNS",
    "TEMPORAL_CLUSTERING_PANEL_COLUMNS",
    # Stock TA (soportes/resistencias/pivots/tendencia)
    "add_technical_analysis_features",
    "add_support_resistance_features",
    "add_pivot_features",
    "add_trend_structure_features",
    "TA_FEATURE_COLUMNS",
    # Validación de contrato
    "assert_contract_complete",
    # Re-exported from feature_impl
    "add_rolling_stats",
    "add_elo_ratings",
    "add_fatigue_features",
    "add_h2h_features",
    "add_lineup_features",
    "add_context_features",
    "add_regression_features",
    "add_season_stats",
    "add_market_derived_features",
    "add_sot_efficiency_features",
    "add_xg_pressure_features",
    # Constants
    "ROLLING_WINDOWS",
    "ROLLING_WINDOWS_BY_LEAGUE",
    "ELO_K",
    "ELO_BASE",
    "ELO_DECAY",
    "DECAY_HALF_LIFE",
    "PRESS_FEATURE_COLUMNS",
    "PRESS_DECAY_HALF_LIFE",
    "FATIGUE_DAYS",
    "H2H_LOOKBACK",
    "FORBIDDEN_PREFIXES",
    "FORBIDDEN_FEATURE_PREFIXES",
    "LEAKY_OA_FEATURES",
]


def _log_memory_usage(label: str) -> None:
    try:
        import psutil

        proc = psutil.Process()
        mem_mb = proc.memory_info().rss / 1024 / 1024
        logger.info("MEM [%s]: %.1f MB", label, mem_mb)
    except ImportError:
        pass


def _assert_no_leakage(cols: list[str]) -> None:
    """Lanza AssertionError si alguna columna tiene prefijo prohibido o es leaky OA."""
    bad = [c for c in cols if any(c.startswith(p) for p in FORBIDDEN_PREFIXES)]
    bad += [c for c in cols if c in LEAKY_OA_FEATURES]
    assert not bad, f"DATA LEAKAGE: columnas prohibidas en features: {bad}"


def assert_contract_complete(df: pd.DataFrame, contract: list[str]) -> None:
    """Detecta drift entre el contrato de features (`get_feature_columns`) y las
    columnas `f_*` realmente producidas por el builder (MODEL-PIPELINE-REVIEW #36).

    El contrato es una lista manual que puede quedar desincronizada cuando se
    añade/elimina una feature nueva en un módulo. Esta validación advierte si:
      - una feature `f_*` generada NO está en el contrato (→ el modelo no la
        usa aunque el builder la calcula: ruido, coste y posible leakage), o
      - una feature del contrato NO se genera (→ columna ausente / NaN total).
    No lanza excepción en runtime (el pipeline debe seguir robusto), solo loguea
    un warning explícito, salvo que el drift sea de features forbidden (esas sí
    se tratan como error de integridad vía _assert_no_leakage).
    """
    df_cols = set(df.columns)
    f_generated = {c for c in df_cols if c.startswith("f_")}
    contract_set = set(contract)

    missing_from_contract = sorted(f_generated - contract_set)
    missing_from_data = sorted(contract_set - df_cols)

    if missing_from_contract:
        logger.debug(
            "CONTRATO DE FEATURES: %d feature(s) generada(s) pero NO en get_feature_columns (el modelo no las usa): %s",
            len(missing_from_contract),
            missing_from_contract[:20],
        )
    if missing_from_data:
        logger.warning(
            "CONTRATO DE FEATURES: %d feature(s) del contrato NO generadas (ausentes/NaN): %s",
            len(missing_from_data),
            missing_from_data[:20],
        )


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULOS DE FEATURES
# ══════════════════════════════════════════════════════════════════════════════
_BUILD_FEATURES_CACHE: dict[str, Any] = {}  # fingerprint → df cacheado (LRU tamaño 3)


def _df_fingerprint(df: pd.DataFrame) -> str:
    """Hash barato del contenido del DataFrame para cache de build_features.
    Usa shape + hash de pandas sobre columnas clave (date, home_team, away_team)
    en vez de todo el df, para que sea rápido incluso con >5000 filas.
    sugerencia: si esas columnas no existen con esos nombres en tu df,
    ajusta la lista `cols` abajo.
    """
    cols = [c for c in ("date", "home_team", "away_team", "goals_home", "goals_away", "FTR", "season") if c in df.columns]
    if not cols:
        cols = list(df.columns[: min(7, len(df.columns))])
    basis = df[cols]
    h = pd.util.hash_pandas_object(basis, index=True).sum()
    return f"{len(df)}_{len(df.columns)}_{h}"


def build_features(
    df: pd.DataFrame,
    include_h2h: bool = True,
    include_off_contract: bool = False,
    prediction_timestamp: object = None,
    audit_mode: bool = False,
    temporal_contract: str | None = None,
) -> pd.DataFrame:
    """
    Ejecuta todos los módulos de features en orden correcto.
    include_h2h=False desactiva H2H (O(n²) — lento con >5000 partidos).
    include_off_contract=False excluye features OFF-CONTRACT (xg_pressure,
    odds_microstructure, market_features) para un pipeline 100% causal y
    determinista. Se activa solo en scripts experimentales.

    RIESGO-001 RESUELTO: f_dominance_asymmetry ahora usa normalizacion
    EXPANDIND (causal): cada fila solo ve el historico hasta esa fecha.

    Contrato temporal (P0-LEAK-003): cuando ``audit_mode=True`` (o
    ``temporal_contract='strict'``) se valida ``available_at <= prediction_timestamp``
    en un punto real de ejecución y se BLOQUEA cualquier violación.
    En auditoría no hay WARN que valide resultados contaminados.
    """
    # Gate temporal: bloquea leakage antes de construir features (punto real).
    _audit = bool(audit_mode or temporal_contract == "strict")
    if _audit:
        from inversion.data.feature_store import enforce_temporal_contract

        enforce_temporal_contract(
            df,
            prediction_timestamp=prediction_timestamp,
            audit_mode=True,
        )

    _fp = _df_fingerprint(df) + str(include_h2h) + str(include_off_contract) + str(_audit) + str(prediction_timestamp)
    if _fp in _BUILD_FEATURES_CACHE:
        logger.debug("build_features: caché hit (%s rows)", len(df))
        return _BUILD_FEATURES_CACHE[_fp]
    logger.info("═══ Feature Engineering ═══")
    df = df.sort_values("date").reset_index(drop=True)

    # Bloque 1: features internas (sin dependencias externas)
    df = add_rolling_stats(df)
    df = add_elo_ratings(df)
    df = add_fatigue_features(df)
    if include_h2h:
        df = add_h2h_features(df)
    df = add_lineup_features(df)
    df = add_context_features(df)
    _log_memory_usage("after block 1 (internal features)")
    gc.collect()

    # Bloque 2: features de módulos especializados
    df = compute_referee_stats(df)
    df = add_home_advantage_features(df)
    df = add_opponent_adjusted_xg(df)
    df = estimate_team_strengths(df)
    df = add_competition_form(df)
    df = add_squad_quality_features(df)
    df = add_contextual_features(df)
    df = add_set_piece_features(df)
    df = add_momentum_features(df)

    _log_memory_usage("after block 2 (specialized features)")
    gc.collect()

    # Bloque 3: features de mercado y eficiencia (no dependen de targets)
    df = add_season_stats(df)
    df = add_regression_features(df)
    df = add_market_derived_features(df)
    df = add_sot_efficiency_features(df)
    # LIT-008: presion/xG pre-match con decay temporal — OFF-CONTRACT (el
    # contrato get_feature_columns() no las consume; la ganancia OOS se mide
    # en scripts/compare_xg_pressure_features.py antes de activarlas).
    # ANTI-LEAKAGE: usa historico decay, no datos del partido en curso.
    df = add_xg_pressure_features(df)
    # FIX 2026-07-06: add_market_features() (odds variance, consenso de
    # mercado, overround, proxy/real de valor de plantilla) nunca se llamaba
    # desde aquí -- confirmado con busqueda exhaustiva en todo el repo, cero
    # coincidencias fuera del propio market_features.py. Solo el subconjunto
    # seguro (include_closing_derived=False, el default) -- las 3 familias
    # que dependen de cuotas de cierre quedan fuera por el mismo motivo que
    # se excluyeron f_mkt_move_*/f_close_draw_shin/f_pinnacle_ou_implied de
    # LEAKY_FEATURES en audit_and_redesign.py.
    if include_off_contract:
        from inversion.features.market_features import add_market_features

        df = add_market_features(df)
    # IMP-007: microestructura de mercado desde reports/odds_history/*.jsonl
    # (drift/momentum pre-kickoff, anti-leakage). OFF-CONTRACT igual que
    # LIT-008/xg_pressure: get_feature_columns() NO las consume todavia. La
    # cobertura actual es minima (97 de los 232 partidos capturados cruzan con
    # el dataset; 13 en laliga) y crecera segun acumule el cron, asi que la
    # ganancia OOS se mide antes de activarlas al contrato.
    if include_off_contract:
        from inversion.features.odds_microstructure import add_odds_microstructure_features

        df = add_odds_microstructure_features(df)
    _log_memory_usage("after block 3 (market features)")
    gc.collect()

    # Bloque 4: features específicas por zona de cuota
    df = add_zone_specific_features(df)

    # Verificación anti-leakage en tiempo de ejecución
    feature_cols = get_feature_columns(df)
    _assert_no_leakage(feature_cols)
    # MODEL-PIPELINE-REVIEW #36: detectar drift entre el contrato manual y las
    # features realmente generadas (features olvidadas / ausentes).
    assert_contract_complete(df, feature_cols)

    # ── ISSUE-008: contrato de disponibilidad temporal ───────────────────
    # Verifica que ninguna feature POST_MATCH (sin mecanismo de expurgo)
    # haya penetrado en las features del modelo. El contrato temporal
    # garantiza que las features se clasifican como PRE_KICKOFF, BOTH
    # o POST_MATCH, y que las POST_MATCH no se usan sin shift temporal.
    temporal_leaks = CONTRACT.assert_no_leakage(feature_cols)
    if temporal_leaks:
        raise AssertionError(
            f"FEATURE LEAKAGE temporal detectada: {len(temporal_leaks)} feature(s) "
            f"POST_MATCH en las features del modelo: {', '.join(temporal_leaks[:10])}. "
            f"El contrato temporal (ISSUE-008) prohíbe usar features post-match "
            f"sin mecanismo de expurgo (rolling con shift)."
        )

    logger.info(
        "Features: %d total | xG: %.0f%% | Lineup: %.0f%% | Árbitro: %.0f%% | HomeAdv: %.0f%% | OA-xG: %.0f%%",
        len(feature_cols),
        df.get("xg_home", pd.Series()).notna().mean() * 100,
        df.get("f_lineup_strength_home", pd.Series()).notna().mean() * 100,
        df.get("f_ref_yellows_per_game", pd.Series()).notna().mean() * 100,
        df.get("f_home_adv_goals", pd.Series()).notna().mean() * 100,
        df.get("f_oa_rolling_xgf_home", pd.Series()).notna().mean() * 100,
    )
    _log_memory_usage("after block 4 (all features)")
    gc.collect()

    # Gate temporal de salida (mismo contrato): bloquea si el df resultante
    # quedó contaminado. Sin WARN en modo auditoría.
    if _audit:
        from inversion.data.feature_store import enforce_temporal_contract

        enforce_temporal_contract(
            df,
            prediction_timestamp=prediction_timestamp,
            audit_mode=True,
        )

    # Store in session cache (max 3 entries to limit RAM on Raspberry Pi)
    if len(_BUILD_FEATURES_CACHE) >= 3:
        _BUILD_FEATURES_CACHE.pop(next(iter(_BUILD_FEATURES_CACHE)))
    _BUILD_FEATURES_CACHE[_fp] = df
    return df


def add_zone_specific_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Features diseñadas para las zonas de cuota más débiles:
    - [1.0-1.5) favoritos extremos: modelo subestima sistemáticamente
    - [3.5+) underdogs extremos: modelo sobrestima favorito

    RIESGO-001 RESUELTO: f_dominance_asymmetry usa expanding min/max (causal).
    """
    # ── f_goals_expectation_vs_opponent ───────────────────────────────────────
    # Ratio del ataque local vs defensa visitante.
    # Cuando un top-3 ataque encuentra un bottom-3 defensa, este ratio >> 1.0.
    # Captura el "aplastamiento" que el Poisson-LGBM suaviza en las medias.
    _gh_r10_v = df.get("f_goals_scored_home_r10", pd.Series(index=df.index, dtype=float))
    _gc_ar10_v = df.get("f_goals_conceded_away_r10", pd.Series(index=df.index, dtype=float))
    _eps = 0.001
    df["f_goals_expectation_vs_opponent"] = (_gh_r10_v + _eps) / (_gc_ar10_v + _eps)
    df["f_goals_expectation_vs_opponent"] = df["f_goals_expectation_vs_opponent"].clip(0.1, 10.0)

    # ── f_dominance_asymmetry ──────────────────────────────────────────────────
    # Interaccion multiplicativa: ataque local × defensa visitante × elo_diff.
    # El modelo lineal no captura sinergias; esta feature las fuerza.
    _atk_h = df.get("f_attack_strength_home", pd.Series(index=df.index, dtype=float))
    _def_a = df.get("f_defense_strength_away", pd.Series(index=df.index, dtype=float))
    _elo_d = df.get("f_elo_diff", pd.Series(index=df.index, dtype=float))
    # RIESGO-001 RESUELTO: normalizacion EXPANDING (causal). Cada fila solo
    # ve el historico hasta esa fecha (expanding min/max), NO el rango completo.
    # Esto elimina la fuga de informacion de datos futuros.
    _eps = 0.001
    _elo_d_min = _elo_d.expanding(min_periods=1).min()
    _elo_d_max = _elo_d.expanding(min_periods=1).max()
    _elo_d_norm = (_elo_d - _elo_d_min) / (_elo_d_max - _elo_d_min + _eps) + 0.5
    df["f_dominance_asymmetry"] = (_atk_h / (_def_a + _eps)) * _elo_d_norm
    df["f_dominance_asymmetry"] = df["f_dominance_asymmetry"].clip(0, 20)

    # ── f_odds_zone_indicator ──────────────────────────────────────────────────
    # Variable categórica numérica: qué zona de cuota aplica.
    # Permite que LightGBM aprenda tasas base distintas por zona.
    # 0 = cuota no disponible, 1 = [1.0-1.5), 2 = [1.5-2.0), 3 = [2.0-2.5),
    # 4 = [2.5-3.5), 5 = [3.5+)
    _odds_h = df.get("mkt_odds_h", pd.Series(index=df.index, dtype=float))
    _zones = pd.cut(
        _odds_h,
        bins=[0, 1.0, 1.5, 2.0, 2.5, 3.5, float("inf")],
        labels=[0, 1, 2, 3, 4, 5],
    )
    df["f_odds_zone_indicator"] = _zones.astype(float).fillna(0)

    # ── f_xg_diff_ratio ────────────────────────────────────────────────────────
    # Ratio de diferencia de xG (normalizado). Complementa f_goals_expectation_vs_opponent
    _xgd_h_r5 = df.get("f_xg_diff_home_r5", pd.Series(index=df.index, dtype=float))
    _xgd_a_r5 = df.get("f_xg_diff_away_r5", pd.Series(index=df.index, dtype=float))
    df["f_xg_diff_ratio"] = (_xgd_h_r5 + 10) / (_xgd_a_r5 + 10)
    df["f_xg_diff_ratio"] = df["f_xg_diff_ratio"].clip(0.1, 10)

    return df


def _fc_rolling(gw: list[int]) -> list[str]:
    # ── 1. Rolling stats ─────────────────────────────────────────────────────
    cols: list[str] = []
    for side in ["home", "away"]:
        for w in gw:
            cols += [
                f"f_goals_scored_{side}_r{w}",
                f"f_goals_conceded_{side}_r{w}",
                f"f_xg_scored_{side}_r{w}",
                f"f_xg_conceded_{side}_r{w}",
                f"f_xg_diff_{side}_r{w}",
                f"f_sot_{side}_r{w}",
                f"f_corners_{side}_r{w}",
            ]
        for w in [3, 5]:
            cols.append(f"f_form_pts_{side}_r{w}")
    return cols


def _fc_elo_fatigue() -> list[str]:
    # ── 2. Elo ────────────────────────────────────────────────────────────────
    # ── 3. Fatiga ─────────────────────────────────────────────────────────────
    return [
        "f_elo_home",
        "f_elo_away",
        "f_elo_diff",
        "f_elo_home_norm",
        "f_elo_away_norm",
        "f_elo_win_prob_home",
        "f_elo_win_prob_away",
        "f_elo_edge",
        "f_elo_form_blend_home",
        "f_elo_form_blend_away",
        "f_elo_form_blend_diff",
        "f_games_21d_home",
        "f_games_21d_away",
        "f_rest_days_home",
        "f_rest_days_away",
    ]


def _fc_h2h_lineup_context() -> list[str]:
    # ── 4. H2H ────────────────────────────────────────────────────────────────
    # ── 5. Lineup y bajas ─────────────────────────────────────────────────────
    # ── 6. Contexto básico ────────────────────────────────────────────────────
    # ── 7. Árbitro ────────────────────────────────────────────────────────────
    return [
        "f_h2h_home_win_rate",
        "f_h2h_draw_rate",
        "f_h2h_away_win_rate",
        "f_h2h_avg_goals",
        "f_h2h_goals_var",
        "f_h2h_home_goals",
        "f_h2h_away_goals",
        "f_h2h_n_meetings",
        "f_h2h_recency_delta",
        "f_lineup_strength_home",
        "f_lineup_strength_away",
        "f_lineup_strength_delta",
        "f_key_absences_home",
        "f_key_absences_away",
        "f_absence_impact",
        "f_season_progress",
        "f_competition",
        "f_is_derby",
        "f_ref_yellows_per_game",
        "f_ref_reds_per_game",
        "f_ref_penalties_per_game",
        "f_ref_corners_per_game",
        "f_ref_strictness",
        "f_ref_n_matches",
    ]


def _fc_home_oa_strength() -> list[str]:
    # ── 8. Home advantage ─────────────────────────────────────────────────────
    # ── 9. Opponent-adjusted xG (v2.0 — sin leakage) ───────────────────────────
    # ── 10. Strength ratings ──────────────────────────────────────────────────
    return [
        "f_home_adv_goals",
        "f_home_adv_xg",
        "f_home_adv_pts",
        "f_home_consistency",
        "f_stadium_capacity",
        "f_away_travel_km",
        "f_oa_rolling_xgf_home",
        "f_oa_rolling_xgf_away",
        "f_oa_rolling_xga_home",
        "f_oa_rolling_xga_away",
        "f_oa_attack_delta",
        "f_oa_defense_delta",
        "f_oa_rival_sample_h",
        "f_oa_rival_sample_a",
        "f_oa_own_sample_h",
        "f_oa_own_sample_a",
        "f_attack_strength_home",
        "f_defense_strength_home",
        "f_attack_strength_away",
        "f_defense_strength_away",
        "f_strength_score",
    ]


def _feature_columns_1_10(gw: list[int]) -> list[str]:
    """Grupos 1-10: rolling, Elo, fatiga, H2H, lineup, contexto, árbitro,
    home advantage, opponent-adjusted y strength ratings."""
    return _fc_rolling(gw) + _fc_elo_fatigue() + _fc_h2h_lineup_context() + _fc_home_oa_strength()


def _feature_columns_11_15() -> list[str]:
    """Grupos 11-15: squad, forma por competición, contexto, set pieces y momentum."""
    cols: list[str] = []
    # ── 11. Squad quality (NaN si player_stats no disponible) ─────────────────
    cols += [
        "f_squad_xg_potential_home",
        "f_squad_xg_potential_away",
        "f_squad_top3_xg_home",
        "f_squad_top3_xg_away",
        "f_squad_xg_delta",
    ]

    # ── 12. Forma por competición ─────────────────────────────────────────────
    # f_form_any_pts_away eliminada: importancia cero en 8/8 ligas
    cols += [
        "f_form_liga_pts_home",
        "f_form_liga_pts_away",
        "f_form_europe_pts_home",
        "f_form_europe_pts_away",
        "f_form_any_pts_home",
        # v0.5.32: xG overperformance (#20) — regresión a la media señal
        "f_xg_overperf_home",
        "f_xg_overperf_away",
        "f_xg_overperf_delta",
    ]

    # ── 13. Factores contextuales ─────────────────────────────────────────────
    # f_home/away_relegation_pressure, f_home_title_pressure, f_high_stakes_match,
    # f_midweek_match, f_european_game_*, f_european_fatigue_delta,
    # f_season_high_title, f_season_low_stakes eliminadas: importancia cero en 8/8 ligas
    cols += [
        "f_matchday",
        "f_away_title_pressure",
        "f_days_since_fifa_window",
        "f_post_fifa_fatigue",
        "f_weekday_kickoff",
        "f_recent_extratime_home",
        "f_recent_extratime_away",
        "f_season_high_relegation",
    ]

    # ── 14. Set pieces ────────────────────────────────────────────────────────
    # f_sp_specialist_home, f_sp_specialist_delta eliminadas: importancia cero en 8/8 ligas
    cols += [
        "f_sp_specialist_away",
        "f_sp_xg_for_home",
        "f_sp_xg_for_away",
        "f_sp_xg_against_home",
        "f_sp_xg_against_away",
        "f_corners_xg_potential_h",
        "f_corners_xg_potential_a",
    ]

    # ── 15. Momentum ──────────────────────────────────────────────────────────
    # f_draw_streak_home, f_h2h_draw_streak eliminadas: importancia cero en 8/8 ligas
    cols += [
        "f_ewma_xg_for_home",
        "f_ewma_xg_for_away",
        "f_ewma_xg_against_home",
        "f_ewma_xg_against_away",
        "f_ewma_goals_home",
        "f_ewma_goals_away",
        # CALIB-005: EWMA de goles concedidos (espejo de marcados)
        "f_ewma_goals_conceded_home",
        "f_ewma_goals_conceded_away",
        "f_streak_wins_home",
        "f_streak_wins_away",
        "f_streak_no_win_home",
        "f_streak_no_win_away",
        "f_streak_clean_home",
        "f_streak_clean_away",
        "f_xg_luck_home",
        "f_xg_luck_away",
        "f_variance_perf_home",
        "f_variance_perf_away",
        "f_variance_delta",
        # v0.5.32: momentum exponencial de resultados (#28)
        "f_momentum_home_exp",
        "f_momentum_away_exp",
        "f_momentum_exp_delta",
        # v0.5.32: días desde último partido (#18)
        "f_days_last_game_home",
        "f_days_last_game_away",
        "f_rest_days_delta",
        # v0.5.32: racha de empates consecutivos (#19)
        "f_draw_streak_away",
    ]

    return cols


def _feature_columns_16_20() -> list[str]:
    """Grupos 16-20: mercado pre-partido, draw rate, eficiencia, HT y tarjetas."""
    cols: list[str] = []
    # ── 16. Mercado pre-partido (sin leakage) ─────────────────────────────────
    # FIX LEAKAGE: f_close_draw_shin, f_pinnacle_ou_implied, f_mkt_move_* y
    # f_pinnacle_close_* se derivan de cuotas de CIERRE (mkt_close_*), que en
    # producción scan.py inyecta como copia de las cuotas de APERTURA. Se
    # eliminan del contrato: no deben estar en el parquet ni en el modelo.
    cols += [
        "f_prob_mkt_home",  # Shin prob apertura local — corr=+0.395 con resultado
        "f_prob_mkt_draw",  # Shin prob apertura empate — CRÍTICO zonas [1.5-2.0) y [2.5-3.5)
        "f_prob_mkt_away",  # Shin prob apertura visitante
    ]

    # ── 17. Draw rate rolling por equipo/rol ───────────────────────────────────
    # f_draw_rate_home_r10 eliminada: importancia cero en 8/8 ligas
    cols += [
        "f_draw_rate_home_r5",
        "f_draw_rate_away_r5",
        "f_draw_rate_away_r10",
    ]

    # ── 18. Eficiencia de disparo ──────────────────────────────────────────────
    cols += [
        "f_sot_ratio_home",
        "f_sot_ratio_away",
    ]

    # ── 19. Halftime goals rolling ─────────────────────────────────────────────
    # f_ht_goals_away_r5 eliminada: importancia cero en 8/8 ligas
    cols += [
        "f_ht_goals_home_r5",
    ]

    # ── 20. Yellow cards rolling ───────────────────────────────────────────────
    cols += [
        "f_yellow_home_r5",
        "f_yellow_away_r5",
    ]

    return cols


def _feature_columns_21_24() -> list[str]:
    # ── 21. xG rolling r10 ────────────────────────────────────────────────────
    # ── 22. Features rehabilitadas ────────────────────────────────────────────
    # ── 23. Volatilidad histórica de cuotas y overround (ex-ante) ─────────────
    # ── 24. Estadísticas de temporada acumuladas ──────────────────────────────
    return [
        "f_xg_scored_home_r10",
        "f_xg_scored_away_r10",
        "f_xg_diff_home_r10",
        "f_xg_diff_away_r10",
        "f_xg_conceded_away_r10",
        "f_form_any_pts_home",
        "f_corners_xg_potential_h",
        "f_corners_xg_potential_a",
        "f_odds_vol_home",
        "f_odds_vol_away",
        "f_overround_open",
        "f_pts_ratio_home",
        "f_pts_ratio_away",
        "f_goal_diff_season_home",
        "f_goal_diff_season_away",
        "f_btts_rate_home",
        "f_btts_rate_away",
        "f_clean_sheet_rate_home",
        "f_clean_sheet_rate_away",
        "f_scoring_rate_home",
        "f_scoring_rate_away",
        "f_goals_per_shot_home",
        "f_goals_per_shot_away",
        "f_elo_form_blend_home",
        "f_elo_form_blend_away",
        "f_elo_form_blend_diff",
        "f_pts_ratio_diff",
        "f_clean_sheet_rate5_home",
        "f_clean_sheet_rate5_away",
        "f_clean_sheet_rate5_diff",
    ]


def _feature_columns_25_29() -> list[str]:
    # ── 25. Contexto adicional (para DrawModel y LightGBM) ───────────────────
    # ── 26. Liga ──────────────────────────────────────────────────────────────
    # ── 27. Zone-specific features ──────────────────────────────────────────
    # ── 28. Regresión a la media, contexto de temporada, fatiga corta ─────────
    # ── 29. Domain-specific features ──────────────────────────────────────────
    return [
        "f_rest_diff_home",
        "f_form_gd_home_r5",
        "f_form_gd_away_r5",
        "f_league_id",
        "f_goals_expectation_vs_opponent",
        "f_dominance_asymmetry",
        "f_odds_zone_indicator",
        "f_xg_diff_ratio",
        "f_xg_overperf_home",
        "f_xg_overperf_away",
        "f_games_7d_home",
        "f_games_7d_away",
        "f_h2h_dominance",
        "f_h2h_margin",
        "f_ppg_role_home_r10",
        "f_ppg_role_away_r10",
        "f_gd_role_home_r10",
        "f_gd_role_away_r10",
        "f_ppg_role_diff_r10",
        "f_prior_lh_mult",
        "f_prior_la_mult",
        "f_prior_strength_diff",
        "f_domain_derby_flag",
        "f_domain_relegation_flag",
        "f_domain_cl_flag",
        "f_domain_injuries_past_5",
        "f_domain_suspensions_past_5",
        "f_ref_cards_avg",
        "f_ref_home_advantage",
        "f_domain_xg_diff_trend",
    ]


def _feature_columns_21_29() -> list[str]:
    """Grupos 21-29: xG r10, rehabilitadas, volatilidad, temporada, liga y dominio."""
    return _feature_columns_21_24() + _feature_columns_25_29()


def get_feature_columns(df: Optional[pd.DataFrame] = None, league: Optional[str] = None, use_optimal: bool = False) -> list[str]:
    """
    Contrato explícito de todas las features del modelo.
    Solo columnas con prefijo f_. Verificado por _assert_no_leakage().

    Si use_optimal=True, filtra a las features útiles identificadas por
    feature selection (reports/feature_selection_{league}.json).
    """
    cols: list[str] = []

    # Detectar liga para windows adaptados
    _glg = league or "laliga"
    if not league and df is not None and "competition" in df.columns:
        _vc = df["competition"].str.lower().value_counts()
        if len(_vc) > 0:
            _glg = str(_vc.index[0])
    _gw = ROLLING_WINDOWS_BY_LEAGUE.get(_glg, ROLLING_WINDOWS)

    cols = _feature_columns_1_10(_gw) + _feature_columns_11_15() + _feature_columns_16_20() + _feature_columns_21_29()

    # Deduplicar manteniendo orden
    seen: set[str] = set()
    cols = [c for c in cols if not (c in seen or seen.add(c))]  # type: ignore[func-returns-value]

    # Filtrar a las que realmente existen en df (para compatibilidad parcial)
    if df is not None:
        cols = [c for c in cols if c in df.columns]
        # Calidad de datos: fuera features 100% NaN (f_lineup_*, f_ref_*,
        # Unnamed:*) — no aportan y añaden ruido/columnas basura.
        cols = [c for c in cols if not df[c].isna().all()]

    # Aplicar filtro óptimo si se solicita
    if use_optimal and league is not None:
        try:
            from inversion.features.feature_filter import get_useful_features

            useful = get_useful_features(league)
            if useful:
                cols = [c for c in cols if c in useful]
        except Exception:
            pass

    return cols


def get_selected_feature_columns(league: Optional[str] = None) -> list[str]:
    """Feature columns seleccionadas mediante ElasticNet con TimeSeriesSplit.

    Ejecuta elasticnet feature selection sobre los datos de `league`
    (o laliga por defecto) y devuelve las features con coeficiente no nulo.

    Metodo:
      - TimeSeriesSplit (5 folds) para evitar leakage temporal
      - ElasticNet(alpha=0.10, l1_ratio=0.5) escalado con StandardScaler
      - Features seleccionadas si coef != 0 en >=60% de los folds

    Rendimiento medido (LogisticRegression como validador libre):
      - laliga:   +6.8% accuracy (303f -> 15f), Brier -0.035
      - premier:  +5.7% accuracy (325f -> 15f), Brier -0.032

    Reportes detallados en reports/elasticnet_selection_*.json.
    """
    from pathlib import Path

    from inversion.features.elasticnet_selector import ElasticNetSelector, load_features_for_selection

    lg = league or "laliga"

    # Intentar cargar reporte existente
    report_path = Path("reports") / f"elasticnet_selection_{lg}.json"
    if report_path.exists():
        try:
            import json

            with open(report_path) as f:
                report = json.load(f)
            selected: list[str] = report.get("selected_features", [])
            if selected:
                logger.info("Cargada seleccion elasticnet %s: %d features desde %s", lg, len(selected), report_path)
                return selected
        except Exception as exc:
            logger.warning("No se pudo leer %s: %s", report_path, exc)

    # Si no hay reporte, calcular on-the-fly (solo si hay datos)
    try:
        X, y, _ = load_features_for_selection(lg, min_samples=500)
        if len(X) < 500:
            raise ValueError(f"Solo {len(X)} samples para {lg}")

        selector = ElasticNetSelector(lg, n_splits=5, alpha=0.10)
        selector.fit(X, y)
        selected = selector.selected_features_ or []

        logger.info("ElasticNet seleccion %s: %d features (on-the-fly)", lg, len(selected))
        return selected
    except Exception as exc:
        logger.warning("ElasticNet falló para %s: %s. Usando fallback.", lg, exc)
        return _get_elasticnet_fallback()


def _get_elasticnet_fallback() -> list[str]:
    """Fallback hardcodeado para elasticnet selection.

    Se usa cuando no hay datos disponibles para calcular la seleccion.
    Basado en el analisis de elasticnet sobre laliga y premier.
    """
    # Features consistentemente seleccionadas en laliga y premier:
    # f_draw_rate_away_r5, f_attack_strength_away, f_pinnacle_close_away,
    # f_prob_mkt_away, f_mkt_move_h, f_xg_diff_away_r10
    selected: list[str] = [
        "f_draw_rate_away_r5",
        "f_attack_strength_away",
        "f_pinnacle_close_away",
        "f_prob_mkt_away",
        "f_mkt_move_h",
        "f_xg_diff_away_r10",
        "f_goals_conceded_away_r10",
        "f_ewma_xg_for_away",
        "f_odds_var_h",
        "f_defense_strength_away",
        "f_prior_strength_diff",
        "f_xg_overperf_home",
        "f_draw_rate_away_r10",
        "f_ppg_role_away_r10",
        "f_cxg_potential_a",
    ]
    return selected


# ---------------------------------------------------------------------------
# Utilidades de preprocesado del template (dskit): split + escalado + PCA y
# preprocesado de entrada para inferencia. Los artefactos que guarda
# preprocess_data() son los que consume process_input().
# ---------------------------------------------------------------------------
def preprocess_data(
    df: pd.DataFrame,
    target_col: str,
    scaler_type: str = "standard",
    test_size: float = 0.2,
    random_state: int = 42,
    use_pca: int | float | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Split temporal train/test, escalado y persistencia de artefactos.

    ISSUE-003: usa split TEMPORAL (últimos test_size como test), no random.
    Esto evita leakage temporal: el modelo nunca ve datos futuros en train.
    """
    import joblib
    from sklearn.preprocessing import MinMaxScaler, RobustScaler, StandardScaler

    from inversion.utils.paths import ARTIFACTS_DIR, PROCESSED_DATA_DIR

    if target_col not in df.columns:
        raise KeyError(f"Falta la columna target '{target_col}'")

    df = df.drop_duplicates().reset_index(drop=True)
    X = df.drop(columns=[target_col])
    y = df[target_col]

    # Split temporal: los últimos test_size% son test (no shuffle)
    n = len(df)
    split_idx = int(n * (1 - test_size))
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    scalers = {
        "standard": StandardScaler,
        "minmax": MinMaxScaler,
        "robust": RobustScaler,
    }
    if scaler_type not in scalers:
        raise ValueError(f"scaler_type no soportado: {scaler_type!r}")
    scaler = scalers[scaler_type]()
    X_train_scaled = pd.DataFrame(scaler.fit_transform(X_train), index=X_train.index, columns=X_train.columns)
    X_test_scaled = pd.DataFrame(scaler.transform(X_test), index=X_test.index, columns=X_test.columns)

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(scaler, ARTIFACTS_DIR / "scaler.joblib")
    joblib.dump(list(X_train.columns), ARTIFACTS_DIR / "feature_names.joblib")

    if use_pca is not None:
        from sklearn.decomposition import PCA

        n_components = 0.95 if isinstance(use_pca, float) else int(use_pca)
        pca = PCA(n_components=n_components, random_state=random_state)
        X_train_scaled = pd.DataFrame(pca.fit_transform(X_train_scaled), index=X_train.index)
        X_test_scaled = pd.DataFrame(pca.transform(X_test_scaled), index=X_test.index)
        joblib.dump(pca, ARTIFACTS_DIR / "pca.joblib")

    X_train_scaled.to_csv(PROCESSED_DATA_DIR / "X_train.csv", index=False)
    X_test_scaled.to_csv(PROCESSED_DATA_DIR / "X_test.csv", index=False)
    y_train.to_csv(PROCESSED_DATA_DIR / "y_train.csv", index=False)
    y_test.to_csv(PROCESSED_DATA_DIR / "y_test.csv", index=False)

    return X_train_scaled, X_test_scaled, y_train, y_test


def process_input(
    df_new: pd.DataFrame,
    feature_names: list[str] | None = None,
) -> np.ndarray:
    """Preprocesa datos nuevos con los artefactos guardados por preprocess_data.

    Carga ``scaler.joblib`` (y ``pca.joblib`` si existe). Si se pasa
    ``feature_names``, reordena/rellena las columnas a esa lista (las ausentes
    valen 0); si no, usa el orden con el que se ajustó el scaler.
    """
    import joblib

    from inversion.utils.paths import ARTIFACTS_DIR

    scaler_path = ARTIFACTS_DIR / "scaler.joblib"
    if not scaler_path.exists():
        raise FileNotFoundError(f"No hay scaler entrenado en {scaler_path}. Ejecuta preprocess_data() antes.")
    scaler = joblib.load(scaler_path)

    expected = feature_names or list(getattr(scaler, "feature_names_in_", []))
    X = df_new.reindex(columns=list(expected), fill_value=0) if expected else df_new

    non_numeric = X.select_dtypes(exclude="number").columns.tolist()
    if non_numeric:
        logger.warning("process_input: descarto columnas no numéricas %s", non_numeric)
        X = X.drop(columns=non_numeric)

    X_scaled = scaler.transform(X)

    pca_path = ARTIFACTS_DIR / "pca.joblib"
    if pca_path.exists():
        X_scaled = joblib.load(pca_path).transform(X_scaled)

    return np.asarray(X_scaled)


def _feature_engineering(df: pd.DataFrame) -> pd.DataFrame:
    """Feature engineering básica: aplica las features por zona de cuota."""
    return add_zone_specific_features(df)


def _apply_pca(X_train: pd.DataFrame, X_test: pd.DataFrame, n_components: int | float) -> tuple[np.ndarray, np.ndarray]:
    """Ajusta PCA en train y transforma ambos splits."""
    from sklearn.decomposition import PCA

    pca = PCA(n_components=n_components)
    train_out: np.ndarray = pca.fit_transform(X_train)
    test_out: np.ndarray = pca.transform(X_test)
    return train_out, test_out


def _apply_logcols(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Aplica log1p a las columnas indicadas (si existen)."""
    import numpy as np

    for col in cols:
        if col in df.columns:
            df[col] = np.log1p(df[col])
    return df


# ══════════════════════════════════════════════════════════════════════════════
# TEMPORAL CLUSTERING (PAPER-0377, arXiv 1508.04900v3 — adaptación diaria)
# ══════════════════════════════════════════════════════════════════════════════
# Idea del paper: ventana rodante de retornos → matriz de correlación →
# vector (triángulo superior) → estados clusterizados (firmas) → detección
# online por distancia al centroide asignado. En
# inversion/regime/temporal_clustering.py eso ya existe como
# TemporalMarketStateClusterer con salidas market_state/state_distance,
# pero NO estaba cableado al builder de acciones. Aquí se cablea con dos
# modos honestos (ver docstring de add_temporal_clustering_features):
#   - Panel multi-activo (>=2 tickers): columnas reales del clusterer.
#   - Single-ticker (caso habitual de add_derived_features): el builder no
#     recibe otros tickers, así que emitir market_state sería fingir un
#     clustering cross-asset inexistente; se emiten proxies por-ticker tc_*.
TEMPORAL_CLUSTERING_PROXY_COLUMNS = [
    "tc_corr_return_oc_range",
    "tc_corr_return_volume",
    "tc_corr_absreturn_hl_range",
    "tc_state_distance",
]
TEMPORAL_CLUSTERING_PANEL_COLUMNS = ["market_state", "state_distance"]


def _is_wide_returns_panel(df: pd.DataFrame) -> bool:
    """True si `df` parece un panel ancho de retornos (sin OHLCV single-ticker)."""
    if not isinstance(df, pd.DataFrame) or df.shape[1] < 2:
        return False
    single_cols = {"open", "high", "low", "close", "volume", "return", "timestamp", "date"}
    if single_cols & set(df.columns):
        return False
    return all(pd.api.types.is_numeric_dtype(df[c]) for c in df.columns)


def _add_temporal_clustering_proxy_features(df: pd.DataFrame, window: int) -> pd.DataFrame:
    """Proxy single-ticker de los vectores de correlación rodante del paper.

    Sustituye la correlación cross-asset (imposible con un solo ticker) por
    correlaciones rodantes entre dinámicas del propio activo, todas con
    ventana [t-window+1, t] (past-only, misma convención que el resto del
    builder):

    - tc_corr_return_oc_range: corr20(return, oc_range) — alineamiento
      close-to-close vs intradía open->close.
    - tc_corr_return_volume: corr20(return, Δlog_volume) — precio/volumen.
    - tc_corr_absreturn_hl_range: corr20(|return|, hl_range) — magnitud/rango.

    tc_state_distance es la distancia euclídea del vector de correlaciones
    en t al centroide EXPANDING de los vectores estrictamente anteriores
    (mean hasta t-1): el análogo causal de state_distance. No se ajusta
    ningún scaler sobre la muestra completa (las correlaciones ya están en
    [-1, 1] y son comparables), así que ningún dato futuro afecta a t.
    No se emite market_state discreto: sin panel no hay clustering real.
    """
    out = df.copy()

    if "return" in out.columns:
        ret = out["return"]
    elif "close" in out.columns:
        ret = out["close"].pct_change()
    else:
        raise ValueError("temporal clustering proxy: falta 'return' o 'close' en el df")

    if "oc_range" in out.columns:
        oc_range = out["oc_range"]
    elif {"close", "open"} <= set(out.columns):
        oc_range = (out["close"] - out["open"]) / out["open"].replace(0, np.nan)
    else:
        raise ValueError("temporal clustering proxy: falta 'oc_range' o ('close' y 'open')")

    if "hl_range" in out.columns:
        hl_range = out["hl_range"]
    elif {"high", "low", "close"} <= set(out.columns):
        hl_range = (out["high"] - out["low"]) / out["close"].replace(0, np.nan)
    else:
        raise ValueError("temporal clustering proxy: falta 'hl_range' o ('high', 'low' y 'close')")

    if "log_volume" in out.columns:
        vol_change = out["log_volume"].diff()
    elif "volume" in out.columns:
        vol_change = np.log1p(out["volume"]).diff()
    else:
        raise ValueError("temporal clustering proxy: falta 'log_volume' o 'volume'")

    out["tc_corr_return_oc_range"] = ret.rolling(window).corr(oc_range)
    out["tc_corr_return_volume"] = ret.rolling(window).corr(vol_change)
    out["tc_corr_absreturn_hl_range"] = ret.abs().rolling(window).corr(hl_range)

    vecs = out[TEMPORAL_CLUSTERING_PROXY_COLUMNS[:3]]
    past_centroid = vecs.expanding(min_periods=1).mean().shift(1)
    # skipna=False: sin vector válido en t (warmup) la distancia es NaN, no 0.
    out["tc_state_distance"] = np.sqrt(((vecs - past_centroid) ** 2).sum(axis=1, skipna=False))
    return out


def _attach_panel_features(df: pd.DataFrame, feats: pd.DataFrame) -> pd.DataFrame:
    """Coloca market_state/state_distance (indexados por el panel) sobre `df`.

    Alineación por: índice idéntico → columna timestamp/date contra un
    índice DatetimeIndex del panel → posicional si las longitudes coinciden.
    La asignación es siempre posicional (.to_numpy()) para no depender de
    las etiquetas del índice de `df`.
    """
    out = df.copy()
    aligned: pd.DataFrame | None = None
    date_col = next((c for c in ("timestamp", "date") if c in out.columns), None)
    if feats.index.equals(out.index):
        aligned = feats
    elif date_col is not None and isinstance(feats.index, pd.DatetimeIndex):
        aligned = feats.reindex(pd.to_datetime(out[date_col].reset_index(drop=True)))
    elif len(out) == len(feats):
        aligned = feats
    if aligned is None:
        raise ValueError(
            f"temporal clustering: no se puede alinear el panel ({len(feats)} filas) "
            f"con el df ({len(out)} filas) sin índice/timestamp común; "
            "pasa un panel con el mismo índice o la misma columna de fechas"
        )
    out["market_state"] = aligned["market_state"].to_numpy()
    out["market_state"] = out["market_state"].astype("Int64")
    out["state_distance"] = aligned["state_distance"].to_numpy()
    return out


def _add_temporal_clustering_panel_features(
    df: pd.DataFrame,
    panel: pd.DataFrame,
    *,
    window: int,
    n_states: int,
    min_fit_windows: int,
    random_state: int,
) -> pd.DataFrame:
    """Columnas reales market_state/state_distance desde un panel de retornos.

    Causalidad (la parte delicada): TemporalMarketStateClusterer.fit()
    ajusta scaler+KMeans con todo lo que recibe, así que ajustar sobre el
    panel completo contaminaría el pasado con datos futuros. Siguiendo el
    esquema ex-ante→online del paper, aquí el clusterer se ajusta SOLO con
    las primeras `min_fit_windows` ventanas de correlación válidas (segmento
    de calibración) y se aplica online al resto. Además las filas del
    segmento de calibración se emiten como NaN (son in-sample), con lo que
    para toda fila emitida t, ningún dato posterior a t puede cambiarla:
    ni el ajuste (segmento inicial fijo) ni el vector de correlación de t
    (rolling_correlation_vectors usa [t-window+1, t], verificado en el
    módulo) miran al futuro.
    """
    if not isinstance(panel, pd.DataFrame):
        raise ValueError("temporal clustering: el panel de retornos debe ser un DataFrame")
    numeric_cols = [c for c in panel.columns if pd.api.types.is_numeric_dtype(panel[c])]
    if len(numeric_cols) < 2:
        raise ValueError(
            "temporal clustering: el panel necesita >= 2 columnas numéricas de retornos "
            f"(recibidas: {len(numeric_cols)}); rolling_correlation_vectors exige >= 2 activos"
        )
    if n_states > min_fit_windows:
        raise ValueError(
            f"temporal clustering: n_states ({n_states}) > min_fit_windows ({min_fit_windows}); "
            "KMeans no puede tener más estados que ventanas de calibración"
        )
    panel = panel[numeric_cols]
    if isinstance(panel.index, pd.DatetimeIndex):
        panel = panel.sort_index()

    vecs = rolling_correlation_vectors(panel, window)
    valid_pos = np.flatnonzero(vecs.notna().all(axis=1).to_numpy())

    if len(valid_pos) <= min_fit_windows:
        logger.warning(
            "temporal clustering: solo %d ventanas de correlación válidas (<= %d de calibración); "
            "market_state/state_distance quedan en NaN (warmup)",
            len(valid_pos),
            min_fit_windows,
        )
        feats = pd.DataFrame(index=panel.index)
        feats["market_state"] = pd.Series(index=panel.index, dtype="Int64")
        feats["state_distance"] = np.nan
        return _attach_panel_features(df, feats)

    fit_end_pos = int(valid_pos[min_fit_windows - 1])
    clusterer = TemporalMarketStateClusterer(n_states=n_states, window=window, random_state=random_state)
    clusterer.fit(panel.iloc[: fit_end_pos + 1])
    clustered = clusterer.transform_to_features(panel)
    # Segmento de calibración (in-sample): no emitir features ahí.
    clustered.iloc[: fit_end_pos + 1] = np.nan
    return _attach_panel_features(df, clustered)


def add_temporal_clustering_features(
    df: pd.DataFrame,
    returns: pd.DataFrame | None = None,
    *,
    window: int = 20,
    n_states: int = 4,
    min_fit_windows: int = 50,
    random_state: int = 42,
) -> pd.DataFrame:
    """Añade features de temporal clustering (PAPER-0377) sin lookahead.

    Dos modos, según lo que el llamante pueda suministrar:

    - Panel (columnas reales ``market_state``/``state_distance``): si se
      pasa `returns` (DataFrame ancho índice-fecha × tickers con retornos)
      o si el propio `df` ES ese panel ancho, se usa
      TemporalMarketStateClusterer de inversion.regime.temporal_clustering,
      ajustado solo en el segmento inicial ex-ante y aplicado online
      (ver _add_temporal_clustering_panel_features).
    - Single-ticker (proxies ``tc_*``): si no hay panel — el caso de
      add_derived_features, que trabaja con OHLCV de un solo activo y no
      puede fabricar correlaciones cross-asset — se emiten las proxies
      por-ticker documentadas en _add_temporal_clustering_proxy_features.

    Si el módulo de temporal clustering no pudo importarse
    (_TEMPORAL_CLUSTERING_AVAILABLE=False), se devuelve `df` sin cambios
    y con un warning: el builder nunca se rompe por esta feature opcional.
    Todas las columnas previas y el nº de filas se preservan (solo añade).
    """
    if not _TEMPORAL_CLUSTERING_AVAILABLE or TemporalMarketStateClusterer is None:
        logger.warning(
            "temporal clustering no disponible (import de inversion.regime.temporal_clustering falló); "
            "se omite la feature sin romper el builder (PAPER-0377)"
        )
        return df
    if window < 2:
        raise ValueError(f"temporal clustering: window debe ser >= 2 (recibido: {window})")
    if n_states < 1:
        raise ValueError(f"temporal clustering: n_states debe ser >= 1 (recibido: {n_states})")

    panel = returns
    if panel is None and _is_wide_returns_panel(df):
        panel = df
    if panel is not None:
        return _add_temporal_clustering_panel_features(
            df,
            panel,
            window=window,
            n_states=n_states,
            min_fit_windows=min_fit_windows,
            random_state=random_state,
        )
    return _add_temporal_clustering_proxy_features(df, window=window)


def add_derived_features(df: pd.DataFrame, returns_panel: pd.DataFrame | None = None) -> pd.DataFrame:
    """Calcula indicadores técnicos y lags sobre el DataFrame (pipeline de acciones).

    Genera el esquema común usado por los datasets interim (features_*_ml_ready).
    Las columnas macro/sentiment se añaden en otros pasos y pueden estar ausentes;
    available_feature_cols() filtra por presencia.

    PAPER-0377 (temporal clustering): al final se añaden las features de
    add_temporal_clustering_features(). Sin `returns_panel` (caso habitual
    single-ticker) son los proxies tc_*; pasándole un panel ancho de
    retornos multi-ticker (opt-in) son market_state/state_distance reales.
    """
    import numpy as np
    import pandas as pd

    df = df.sort_values("timestamp").copy() if "timestamp" in df.columns else df.copy()

    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        ts = df["timestamp"]
        df["day_of_week"] = ts.dt.dayofweek
        df["quarter"] = ts.dt.quarter
        df["month"] = ts.dt.month
        df["week_of_year"] = ts.dt.isocalendar().week.astype(int)

    close = df["close"]
    high = df["high"]
    low = df["low"]
    open_ = df["open"]
    volume = df["volume"]

    df["return"] = close.pct_change()
    df["volatility"] = df["return"].rolling(window=20).std()
    df["volatility_21"] = df["return"].rolling(window=21).std()

    delta = close.diff()
    gain = delta.where(delta > 0, 0.0).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(window=14).mean()
    rs = gain / (loss + 1e-9)
    df["rsi"] = 100 - (100 / (1 + rs))
    df["rsi_change"] = df["rsi"].diff(5)
    df["rsi_ma"] = df["rsi"].rolling(window=10).mean()

    df["hl_range"] = (high - low) / close
    # Señal intradía open->close (positiva si cierra arriba de la apertura).
    # No es un duplicado de `return` (close-to-close); mide el rango/dirección
    # de la sesión. Se mantiene el nombre por compatibilidad.
    df["oc_range"] = (close - open_) / open_.replace(0, np.nan)

    df["ma_50"] = close.rolling(50).mean()
    df["ma_200"] = close.rolling(200).mean()

    # Bollinger bands reales (20, 2σ) — antes bb_upper/bb_lower eran degeneradas
    # (correlación 1.0 con ma_50). Se mantienen los nombres por compatibilidad.
    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    df["bb_upper"] = bb_mid + 2 * bb_std
    df["bb_lower"] = bb_mid - 2 * bb_std
    bb_den = (df["bb_upper"] - df["bb_lower"]).replace(0, np.nan)
    df["bb_position"] = (close - df["bb_lower"]) / bb_den
    df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / bb_mid.replace(0, np.nan)

    df["log_volume"] = np.log1p(volume)

    # Proxy de typical price cuando no hay VWAP real de mercado. Se mantiene el
    # nombre `vwap`/`vwap_ratio` por compatibilidad con el contrato existente.
    if "vwap" not in df.columns:
        df["vwap"] = (high + low + close) / 3
    df["vwap_ratio"] = close / df["vwap"].replace(0, np.nan)

    df["lag_1"] = df["return"].shift(1)
    df["lag_5"] = df["return"].shift(5)
    df["lag_20"] = df["return"].shift(20)

    df["momentum_10"] = close.pct_change(10)
    df["momentum_21"] = close.pct_change(21)
    df["momentum_63"] = close.pct_change(63)

    # ATR (14)
    prev_close = close.shift(1)
    tr = pd.concat(
        [(high - low), (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    df["atr_14"] = tr.rolling(14).mean()
    df["atr_ratio"] = df["atr_14"] / close.replace(0, np.nan)

    # OBV y su variación (5 periodos)
    direction = np.sign(close.diff()).fillna(0.0)
    df["obv"] = (direction * volume).cumsum()
    # pct_change sobre un OBV que cruza/c parte de 0 (fila 0 o vueltas a 0 del
    # cumsum) produce ±inf; inf no es un valor utilizable por RF/scalers → NaN.
    df["obv_change"] = df["obv"].pct_change(5).replace([np.inf, -np.inf], np.nan)

    vol_ma20 = volume.rolling(20).mean()
    df["volume_ratio"] = volume / vol_ma20.replace(0, np.nan)

    df["vol_5"] = df["return"].rolling(window=5).std()
    df["vol_63"] = df["return"].rolling(window=63).std()
    df["vol_ratio"] = df["vol_5"] / df["vol_63"].replace(0, np.nan)

    df["rolling_max"] = close.rolling(63).max()
    df["drawdown"] = (close - df["rolling_max"]) / df["rolling_max"].replace(0, np.nan)

    # Soportes/resistencias, pivots y estructura de tendencia (past-only).
    df = add_technical_analysis_features(df)

    # PAPER-0377: temporal clustering (correlation-state). Single-ticker ->
    # proxies tc_*; con returns_panel multi-ticker -> market_state/state_distance.
    df = add_temporal_clustering_features(df, returns=returns_panel)

    # Guarda final: ningún ±inf puede filtrarse a los modelos (RF/Scaler los
    # rechazan); un inf de división por 0 equivale a dato ausente → NaN.
    df = df.replace([np.inf, -np.inf], np.nan)
    return df


def fit_and_save_scaler(X: pd.DataFrame | np.ndarray, filename: str | None = None) -> Any:
    """Entrena y persiste un StandardScaler. Devuelve el scaler ajustado."""
    import joblib
    import numpy as np
    from sklearn.preprocessing import StandardScaler
    from inversion.utils import paths

    X_arr = X.values if hasattr(X, "values") else np.asarray(X)
    scaler = StandardScaler()
    scaler.fit(X_arr)

    save_path = paths.SCALER_FILE if filename is None else paths.MODELS_DIR / filename
    save_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(scaler, save_path)

    return scaler


# ══════════════════════════════════════════════════════════════════════════════
# SENTIMENT + MACRO + REGIME (pipeline de acciones, restaurado del histórico)
# ══════════════════════════════════════════════════════════════════════════════
ENHANCED_SENTIMENT_COLUMNS = [
    "sentiment_score", "sentiment_ma5", "sentiment_vol",
    "sentiment_ma20", "sentiment_ma60", "sentiment_zscore",
    "sentiment_trend", "sentiment_rsi", "sentiment_vol_ratio",
    "sentiment_crown", "news_volume", "news_volume_ma5",
    "sentiment_extreme", "sentiment_change", "sentiment_change_ma5",
]

_SENTIMENT_BASE_COLUMNS = [
    "sentiment_compound", "sentiment_pos", "sentiment_neg", "sentiment_std",
    "sentiment_pos_ratio", "sentiment_neg_ratio", "sentiment_news_count",
]


def add_sentiment_features(
    df: pd.DataFrame,
    ticker: str = "",
    news_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Añade las 15 features de sentimiento mejoradas a un frame de precios.

    Wrapper fino sobre ``inversion.features.sentiment_features.add_sentiment_features``:
    carga ``data/raw/news_<TICKER>_live.csv`` (+ ``_gdelt`` si existe; fallback
    ``news_<TICKER>.csv``) cuando se pasa ``ticker=`` y delega el scoring VADER
    y la agregación diaria en la función subyacente. Sin ``ticker`` ni
    ``news_df``, o si no existe fichero de noticias para el ticker, devuelve
    el ``df`` sin cambios y sin columnas de sentimiento.

    Semántica temporal (sin lookahead): ``sentiment_score``/``sentiment_noticias``
    (y su alias ``news_volume``) son la agregación del MISMO día (merge por
    fecha exacta, como la función subyacente); las 13 features derivadas
    restantes se calculan sobre ``sentiment_score.shift(1)`` (y
    ``return.shift(1)`` para ``sentiment_crown``), es decir, solo miran días
    estrictamente anteriores — p. ej. ``sentiment_ma5`` en t es la media de
    los días t-5..t-1.
    """
    if news_df is not None:
        frames = [news_df]
    elif ticker:
        from inversion.utils import paths

        tick = str(ticker).upper()
        primary = [
            paths.RAW_DATA_DIR / f"news_{tick}_live.csv",
            paths.RAW_DATA_DIR / f"news_{tick}_gdelt.csv",
        ]
        existing = [f for f in primary if f.exists()]
        fallback = paths.RAW_DATA_DIR / f"news_{tick}.csv"
        if not existing and fallback.exists():
            existing = [fallback]
        if not existing:
            return df
        frames = [pd.read_csv(f) for f in existing]
    else:
        return df

    news = pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]
    if "titulo" in news.columns:
        news = news.drop_duplicates(subset=["titulo"])

    date_col = next((c for c in ("timestamp", "date") if c in df.columns), None)
    if date_col is None:
        return df

    from inversion.features.sentiment_features import add_sentiment_features as _base_add_sentiment

    out = _base_add_sentiment(df.copy(), news_df=news, date_col=date_col, join_on=[date_col])
    if len(out) == len(df):
        # La subyacente normaliza la columna de fecha a medianoche para el
        # merge; se restaura el valor original posicionalmente.
        out[date_col] = df[date_col].to_numpy()

    out["sentiment_score"] = (
        pd.to_numeric(out["sentiment_compound"], errors="coerce").fillna(0.0)
        if "sentiment_compound" in out.columns else 0.0
    )
    out["sentiment_noticias"] = (
        pd.to_numeric(out["sentiment_news_count"], errors="coerce").fillna(0).astype(int)
        if "sentiment_news_count" in out.columns else 0
    )
    out = out.drop(columns=[c for c in _SENTIMENT_BASE_COLUMNS if c in out.columns])

    # Derivadas: solo pasado estricto (shift(1) antes de cualquier ventana).
    past = out["sentiment_score"].shift(1)
    out["sentiment_ma5"] = past.rolling(5, min_periods=1).mean()
    out["sentiment_vol"] = past.rolling(7, min_periods=1).std().fillna(0.0)
    out["sentiment_ma20"] = past.rolling(20, min_periods=1).mean()
    out["sentiment_ma60"] = past.rolling(60, min_periods=1).mean()

    _m20 = past.rolling(20, min_periods=1).mean()
    _s20 = past.rolling(20, min_periods=1).std()
    out["sentiment_zscore"] = ((past - _m20) / (_s20 + 1e-9)).fillna(0.0)

    def _trend_slope(arr: np.ndarray) -> float:
        return float(np.polyfit(np.arange(len(arr)), arr, 1)[0])

    out["sentiment_trend"] = past.rolling(10, min_periods=10).apply(_trend_slope, raw=True).fillna(0.0)

    _ds = past.diff()
    _gain = _ds.where(_ds > 0, 0.0).rolling(14, min_periods=1).mean()
    _loss = (-_ds.where(_ds < 0, 0.0)).rolling(14, min_periods=1).mean()
    out["sentiment_rsi"] = (100 - (100 / (1 + _gain / (_loss + 1e-9)))).fillna(50.0)

    out["sentiment_vol_ratio"] = (out["sentiment_vol"] / (out["sentiment_ma20"].abs() + 1e-9)).fillna(0.0)

    _ret_past = out["return"].shift(1) if "return" in out.columns else pd.Series(0.0, index=out.index)
    out["sentiment_crown"] = (past * _ret_past).rolling(5, min_periods=1).sum().fillna(0.0)

    out["news_volume"] = out["sentiment_noticias"]
    out["news_volume_ma5"] = out["sentiment_noticias"].shift(1).rolling(5, min_periods=1).mean()

    out["sentiment_extreme"] = past.abs().gt(0.5).rolling(20, min_periods=1).sum().astype(float)
    out["sentiment_change"] = past.diff().fillna(0.0)
    out["sentiment_change_ma5"] = out["sentiment_change"].rolling(5, min_periods=1).mean().fillna(0.0)

    return out


def add_regime_column(df: pd.DataFrame) -> pd.DataFrame:
    """Añade la columna ``regime`` (bull/bear/neutral) vía detect_regimes."""
    if "regime" in df.columns:
        return df
    from inversion.features.regime_detection import detect_regimes

    out = df.copy()
    out["regime"] = detect_regimes(out, lookback=60)
    return out


def build_features_pipeline(macro: dict[str, pd.DataFrame | None] | None = None) -> list[Path]:
    """Lee ``data/processed/*_ml_ready.csv`` y escribe ``data/interim/features_<nombre>.csv``.

    Reproducible: mismo input → mismo output byte a byte (sin aleatoriedad,
    ordenado por timestamp, sin red). Por fichero aplica, en orden:
    ``add_derived_features`` → ``add_sentiment_features(df, ticker=<ticker
    del fichero>)`` → macro → ``add_regime_column``.

    Macro (offline-solo): nunca se descarga de la red (``use_yf_fetch=False``).
    Si el llamante pasa ``macro={"vix": df, "sector": df, "treasury": df,
    "usd": df}`` con fuentes locales, se cablean vía
    ``inversion.features.macro_features.add_macro_features``; sin fuentes,
    ese helper emite sus columnas macro a 0.0 declaradas (el contrato
    testeado de ``add_macro_features`` sin datos). La ruta canónica
    ``make features`` (``inversion.data.build_interim_features``) no usa
    este pipeline y sigue descartando los grupos macro sin fuente local.
    """
    from inversion.utils import paths

    paths.PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    paths.INTERIM_DATA_DIR.mkdir(parents=True, exist_ok=True)

    from inversion.features.macro_features import add_macro_features

    macro = macro or {}
    written: list[Path] = []
    for csv_file in sorted(paths.PROCESSED_DATA_DIR.glob("*_ml_ready.csv")):
        ticker = csv_file.stem.split("_ml_ready")[0].upper()
        df = pd.read_csv(csv_file, parse_dates=["timestamp"])
        df = add_derived_features(df)
        if "timestamp" in df.columns:
            df = df.sort_values("timestamp").reset_index(drop=True)
        df = add_sentiment_features(df, ticker=ticker)
        df = add_macro_features(
            df,
            vix_data=macro.get("vix"),
            sector_data=macro.get("sector"),
            treasury_data=macro.get("treasury"),
            usd_data=macro.get("usd"),
            use_yf_fetch=False,
        )
        df = add_regime_column(df)
        out_path = paths.INTERIM_DATA_DIR / f"features_{csv_file.name}"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_path, index=False)
        written.append(out_path)
        print(f"   ✔ {csv_file.name} → {out_path.name} ({df.shape[0]}f × {df.shape[1]}c)")

    return written
