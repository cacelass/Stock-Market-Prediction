"""Features del pipeline — fachada.

CODE-002: dividido en ``feature_impl_rolling`` (rolling, Elo, fatiga, H2H,
contexto) y ``feature_impl_market`` (regresión, temporada, mercado, SoT, xG).
Conserva la API pública histórica.
"""

from inversion.features.feature_impl_rolling import (  # noqa: F401
    DECAY_HALF_LIFE,
    ELO_BASE,
    ELO_DECAY,
    ELO_K,
    FATIGUE_DAYS,
    FORBIDDEN_FEATURE_PREFIXES,
    FORBIDDEN_PREFIXES,
    H2H_LOOKBACK,
    LEAKY_OA_FEATURES,
    ROLLING_WINDOWS,
    ROLLING_WINDOWS_BY_LEAGUE,
    _KNOWN_DERBIS,
    _group_rolling_flat,
    add_context_features,
    add_elo_ratings,
    add_fatigue_features,
    add_h2h_features,
    add_lineup_features,
    add_regression_features,
    add_rolling_stats,
    logger,
)

from inversion.features.feature_impl_market import (  # noqa: F401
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
    PRESS_MIN_PRIOR,
    ROLLING_WINDOWS,
    ROLLING_WINDOWS_BY_LEAGUE,
    _KNOWN_DERBIS,
    _consensus_ah_ou_vectorized,
    _shin_2way_vectorized,
    add_market_derived_features,
    add_season_stats,
    add_sot_efficiency_features,
    add_xg_pressure_features,
    compute_temporal_weights,
    logger,
)
