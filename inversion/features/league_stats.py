# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
league_stats.py — Estadísticas de liga calculadas dinámicamente desde datos históricos.

En lugar de priors hardcodeados que se desactualizan, este módulo calcula
las medias de cada liga directamente del dataset en cada pipeline de features.

Uso:
    from inversion.features.league_stats import compute_league_priors, LeaguePriors

    priors = compute_league_priors(df)
    goals_prior = priors.goals_per_team("bundesliga")   # ~1.55 calculado, no hardcodeado
    draw_rate   = priors.draw_rate("premier")            # ~0.235 calculado
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import pandas as pd
from typing import Any
logger = logging.getLogger(__name__)

# Mínimo de partidos para confiar en el cálculo dinámico.
# Con menos, se mezcla con el fallback global para regularizar.
MIN_MATCHES_FOR_PRIOR: int = 200


@dataclass
class LeaguePriors:
    """Priors calculados dinámicamente desde datos históricos.

    Todos los métodos devuelven el valor calculado si hay suficientes datos,
    o blend con el fallback global si hay pocos (shrinkage bayesiano simple).
    """
    _goals_per_team:  dict[str, float] = field(default_factory=dict)
    _draw_rate:       dict[str, float] = field(default_factory=dict)
    _yellow_cards:    dict[str, float] = field(default_factory=dict)
    _red_cards:       dict[str, float] = field(default_factory=dict)
    _corners:         dict[str, float] = field(default_factory=dict)
    _penalties:       dict[str, float] = field(default_factory=dict)
    _capacity_mean:   dict[str, float] = field(default_factory=dict)
    _n_matches:       dict[str, int]   = field(default_factory=dict)

    # Fallbacks globales (medias de las 5 grandes ligas — muy estables)
    _GLOBAL_GOALS:    float = 1.40
    _GLOBAL_DRAW:     float = 0.255
    _GLOBAL_YELLOWS:  float = 4.0
    _GLOBAL_REDS:     float = 0.13
    _GLOBAL_CORNERS:  float = 10.3
    _GLOBAL_PENALTIES:float = 0.30
    _GLOBAL_CAPACITY: float = 35000.0

    def _shrink(self, computed: float, fallback: float, n: int,
                n_full: int = MIN_MATCHES_FOR_PRIOR) -> float:
        """Shrinkage bayesiano: blend lineal entre computed y fallback según n."""
        if n >= n_full:
            return computed
        alpha = n / n_full   # 0 → todo fallback, 1 → todo computed
        return alpha * computed + (1 - alpha) * fallback

    def goals_per_team(self, league: str) -> float:
        n = self._n_matches.get(league, 0)
        computed = self._goals_per_team.get(league, self._GLOBAL_GOALS)
        return self._shrink(computed, self._GLOBAL_GOALS, n)

    def draw_rate(self, league: str) -> float:
        n = self._n_matches.get(league, 0)
        computed = self._draw_rate.get(league, self._GLOBAL_DRAW)
        return self._shrink(computed, self._GLOBAL_DRAW, n)

    def yellow_cards(self, league: str) -> float:
        n = self._n_matches.get(league, 0)
        computed = self._yellow_cards.get(league, self._GLOBAL_YELLOWS)
        return self._shrink(computed, self._GLOBAL_YELLOWS, n)

    def red_cards(self, league: str) -> float:
        n = self._n_matches.get(league, 0)
        computed = self._red_cards.get(league, self._GLOBAL_REDS)
        return self._shrink(computed, self._GLOBAL_REDS, n)

    def corners(self, league: str) -> float:
        n = self._n_matches.get(league, 0)
        computed = self._corners.get(league, self._GLOBAL_CORNERS)
        return self._shrink(computed, self._GLOBAL_CORNERS, n)

    def penalties(self, league: str) -> float:
        n = self._n_matches.get(league, 0)
        computed = self._penalties.get(league, self._GLOBAL_PENALTIES)
        return self._shrink(computed, self._GLOBAL_PENALTIES, n)

    def capacity_mean(self, league: str) -> float:
        n = self._n_matches.get(league, 0)
        computed = self._capacity_mean.get(league, self._GLOBAL_CAPACITY)
        return self._shrink(computed, self._GLOBAL_CAPACITY, n)

    def referee_priors(self, league: str) -> dict[str, float]:
        return {
            "yellows":   self.yellow_cards(league),
            "reds":      self.red_cards(league),
            "corners":   self.corners(league),
            "penalties": self.penalties(league),
        }

    def summary(self) -> str:
        lines = ["LeaguePriors (dinámicos):"]
        for lg in sorted(self._n_matches):
            lines.append(
                f"  {lg:<14} n={self._n_matches[lg]:>5} | "
                f"goles/eq={self.goals_per_team(lg):.3f} | "
                f"empate={self.draw_rate(lg):.3f} | "
                f"amarillas={self.yellow_cards(lg):.1f}"
            )
        return "\n".join(lines)


def compute_league_priors(df: pd.DataFrame, cutoff_date: str | None = None) -> LeaguePriors:
    """Calcula priors de liga desde los datos históricos del DataFrame.

    Se llama una vez al inicio de build_features() y los resultados
    reemplazan los dicts hardcodeados en opponent_adjusted, referee_features
    y home_advantage.

    Args:
        df: DataFrame con columnas estándar del pipeline (competition,
            goals_home, goals_away, result, corners_home, etc.)
        cutoff_date: Fecha límite para incluir solo datos históricos.
            Si es None, usa todo el DataFrame (comportamiento legacy).

    Returns:
        LeaguePriors con medias calculadas por competición.
    """
    # Aplicar cutoff_date si se proporciona
    if cutoff_date is not None and "date" in df.columns:
        df = df[df["date"] < cutoff_date].copy()

    priors = LeaguePriors()

    if "competition" not in df.columns:
        logger.warning("compute_league_priors: columna 'competition' no encontrada — usando fallbacks")
        return priors

    # Columnas disponibles (algunas opcionales)
    has_corners  = "corners_home"  in df.columns and df["corners_home"].notna().mean() > 0.5
    has_yellows  = "yellow_cards_home" in df.columns and df["yellow_cards_home"].notna().mean() > 0.5
    has_reds     = "red_cards_home" in df.columns and df["red_cards_home"].notna().mean() > 0.5
    has_result   = "result" in df.columns

    for comp, grp in df.groupby("competition"):
        comp = str(comp).lower()
        n = len(grp)
        priors._n_matches[comp] = n

        # Goles por equipo por partido (home + away / 2 partidos)
        if "goals_home" in grp.columns and "goals_away" in grp.columns:
            total_goals = grp["goals_home"].fillna(0) + grp["goals_away"].fillna(0)
            priors._goals_per_team[comp] = float(total_goals.mean() / 2)

        # Tasa de empate
        if has_result:
            priors._draw_rate[comp] = float((grp["result"] == "D").mean())

        # Tarjetas amarillas por partido (home + away)
        if has_yellows:
            total_y = (grp["yellow_cards_home"].fillna(0) +
                       grp["yellow_cards_away"].fillna(0))
            priors._yellow_cards[comp] = float(total_y.mean())

        # Tarjetas rojas
        if has_reds:
            total_r = (grp["red_cards_home"].fillna(0) +
                       grp["red_cards_away"].fillna(0))
            priors._red_cards[comp] = float(total_r.mean())

        # Corners
        if has_corners:
            total_c = (grp["corners_home"].fillna(0) +
                       grp["corners_away"].fillna(0))
            priors._corners[comp] = float(total_c.mean())

        logger.debug(
            "Prior %s: n=%d goles/eq=%.3f draw=%.3f",
            comp, n,
            priors._goals_per_team.get(comp, float("nan")),
            priors._draw_rate.get(comp, float("nan")),
        )

    logger.info("Priors dinámicos calculados para %d competiciones", len(priors._n_matches))
    return priors


# ── Cache por hash del DataFrame ──────────────────────────────────────────────
# Para no recalcular en cada llamada interna durante build_features().
# La clave es un hash ligero (shape + suma) — suficientemente único.

_PRIORS_CACHE: dict[tuple[Any, ...], LeaguePriors] = {}
_CACHE_MAX_SIZE = 4   # máximo 4 datasets en cache simultáneamente


def get_cached_priors(df: pd.DataFrame, cutoff_date: str | None = None) -> LeaguePriors:
    """Versión cacheada de compute_league_priors.

    Usa shape + checksum ligero como clave. Evita recalcular en cada
    módulo de features que llama al mismo DataFrame.

    Args:
        df: DataFrame con datos
        cutoff_date: Fecha límite para incluir solo datos históricos.
            Si es None, usa todo el DataFrame (comportamiento legacy).
    """
    global _PRIORS_CACHE
    key = (
        df.shape,
        int(df["goals_home"].sum()) if "goals_home" in df.columns else 0,
        int(df["goals_away"].sum()) if "goals_away" in df.columns else 0,
        df["competition"].iloc[0] if "competition" in df.columns else "",
        cutoff_date or "all",  # Incluir cutoff_date en la clave del cache
    )
    if key not in _PRIORS_CACHE:
        if len(_PRIORS_CACHE) >= _CACHE_MAX_SIZE:
            # Evict el más antiguo (FIFO simple)
            _PRIORS_CACHE.pop(next(iter(_PRIORS_CACHE)))
        _PRIORS_CACHE[key] = compute_league_priors(df, cutoff_date=cutoff_date)
    return _PRIORS_CACHE[key]
