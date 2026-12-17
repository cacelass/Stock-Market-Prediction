# DEPRECATED: Sports-specific team name normalization (Understat, football-data.co.uk).
# Use inversion.features.market_features for stock market data.

"""Normalización unificada de nombres de equipos.

Tres funciones con nombres distintos para tres propósitos distintos:

- :func:`normalize_accents`: quita acentos y sufijos (CLI display/fallback).
- :func:`normalize_canonical`: mapa canónico de nombres (CLI matching).
- :func:`normalize_understat_to_fdco`: Understat → FDCO (data pipeline).
"""

from __future__ import annotations

import re
import unicodedata
from typing import cast

_TEAM_SUFFIX_RE = re.compile(r"\b(?:fc|cf|ud|ac|cd|sd|sc|as|us|ss|af|bsc|vfl|tsg)\b")

# ── Understat → FDCO mapping (data pipeline) ──────────────────────────────
_UNDERSTAT_TO_FDCO: dict[str, str] = {
    # ── LaLiga (Understat → FDCO) ──────────────────────────────────────
    "Atletico Madrid": "Ath Madrid",
    "Athletic Club": "Ath Bilbao",
    "Celta Vigo": "Celta",
    "Rayo Vallecano": "Vallecano",
    "Real Sociedad": "Sociedad",
    "Real Betis": "Betis",
    "Real Oviedo": "Oviedo",
    "Real Valladolid": "Valladolid",
    "Espanyol": "Espanol",
    "Deportivo La Coruna": "La Coruna",
    "SD Huesca": "Huesca",
    "Sporting Gijon": "Sp Gijon",
    # ── Premier League (Understat → FDCO) ──────────────────────────────
    "Manchester City": "Man City",
    "Manchester United": "Man United",
    "Newcastle United": "Newcastle",
    "Nottingham Forest": "Nott'm Forest",
    "Wolverhampton Wanderers": "Wolves",
    "Queens Park Rangers": "QPR",
    "West Bromwich Albion": "West Brom",
    # ── Bundesliga (Understat → FDCO) ─────────────────────────────────
    "Bayer Leverkusen": "Leverkusen",
    "Borussia Dortmund": "Dortmund",
    "Borussia M.Gladbach": "M'gladbach",
    "Eintracht Frankfurt": "Ein Frankfurt",
    "FC Cologne": "FC Koln",
    "FC Heidenheim": "Heidenheim",
    "Hamburger SV": "Hamburg",
    "Mainz 05": "Mainz",
    "RasenBallsport Leipzig": "RB Leipzig",
    "St. Pauli": "St Pauli",
    "VfB Stuttgart": "Stuttgart",
    "Arminia Bielefeld": "Bielefeld",
    "Fortuna Duesseldorf": "Fortuna Dusseldorf",
    "Greuther Fuerth": "Greuther Furth",
    "Hannover 96": "Hannover",
    "Hertha Berlin": "Hertha",
    "Nuernberg": "Nurnberg",
    # ── Serie A (Understat → FDCO) ────────────────────────────────────
    "AC Milan": "Milan",
    "Parma Calcio 1913": "Parma",
    "SPAL 2013": "Spal",
    # ── Ligue 1 (Understat → FDCO) ────────────────────────────────────
    "Clermont Foot": "Clermont",
    "Paris Saint Germain": "Paris SG",
    "Saint-Etienne": "St Etienne",
    "GFC Ajaccio": "Ajaccio GFCO",
    "SC Bastia": "Bastia",
}


def normalize_accents(name: str) -> str:
    """Normaliza un nombre de equipo para el fallback de normalize_canonical.

    Quita acentos (NFD), sufijos de club (FC/CF/UD/AC/CD/SD/SC/AS/US/SS/AF/
    BSC/VFL/TSG), puntuación (puntos, apóstrofos, guiones...) y pasa a
    minúsculas, para poder casar nombres foráneos no listados contra los
    valores canónicos del mapa.
    """
    if not isinstance(name, str):
        return ""
    decomposed = unicodedata.normalize("NFD", name)
    ascii_only = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    n = ascii_only.lower()
    # Ligaduras que NFD no descompone (eszett, ae, oe del alemán/francés).
    n = n.replace("ß", "ss").replace("æ", "ae").replace("œ", "oe")
    # Prefijo ordinal alemán "1." ("1. FC Köln", "1. FC Heidenheim", ...).
    n = re.sub(r"^\d+\.\s*", "", n)
    n = n.replace(".", " ").replace(",", " ")
    n = n.replace("'", " ").replace("’", " ").replace("`", " ")
    n = n.replace("-", " ").replace("&", " ").replace("/", " ")
    n = _TEAM_SUFFIX_RE.sub(" ", n)
    return " ".join(n.split())


def normalize_canonical(name: str) -> str:
    """Mapa canónico de nombres de equipos (CLI matching).

    Usa ``_TEAM_NAME_MAP`` (en ``inversion.cli.base``) para el lookup exacto y un
    fallback normalizado (acentos, sufijos, puntuación) para nombres foráneos.
    """
    # Import diferido para evitar ciclo con inversion.cli.base.
    from inversion.cli.base import _TEAM_NAME_MAP, _TEAM_CANON_BY_NORM

    normalized = _TEAM_NAME_MAP.get(name)
    if normalized is not None:
        return cast(str, normalized)
    if isinstance(name, str):
        fallback = _TEAM_CANON_BY_NORM.get(normalize_accents(name))
        if fallback is not None:
            return cast(str, fallback)
    import logging
    logging.getLogger(__name__).warning(
        "⚠️  Equipo no reconocido en _TEAM_NAME_MAP: %r -- "
        "las features de este partido serán mayoritariamente NaN. "
        "Añade la entrada al mapa si el equipo está en el dataset.", name
    )
    return name


def normalize_understat_to_fdco(name: str) -> str:
    """Normaliza nombres de Understat → football-data.co.uk para el merge.

    Cubre las 5 ligas con datos Understat: LaLiga, Premier, Bundesliga,
    Serie A y Ligue 1.  Los equipos que ya coinciden pasan sin cambios.
    """
    if not isinstance(name, str):
        return name
    return _UNDERSTAT_TO_FDCO.get(name, name)
