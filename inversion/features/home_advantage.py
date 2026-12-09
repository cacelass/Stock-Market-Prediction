"""
Efecto campo dinámico y granular.

POR QUÉ NO BASTA CON UNA CONSTANTE GLOBAL:
═══════════════════════════════════════════
El home advantage promedio en LaLiga es ~0.35 goles extra para el local.
Pero esto oculta una dispersión enorme:

  Athletic Club (San Mamés):    +0.52 goles en casa vs fuera, históricamente
  Real Madrid (Bernabéu):       +0.28 goles (menos dependiente del apoyo)
  Getafe (Coliseum):            +0.41 goles (equipo muy distinto en casa)
  Equipos recién ascendidos:    efecto campo alto (motivación local) pero
                                 menor calidad global

Modelar esto como constante produce predicciones sistemáticamente erróneas
para equipos con efecto campo atípico — exactamente donde está el edge.

QUÉ MODELAMOS:
  f_home_adv_goals     : delta de goles casa vs fuera (rolling temporal)
  f_home_adv_xg        : delta de xG casa vs fuera (más limpio que goles)
  f_home_adv_points    : delta de puntos obtenidos casa vs fuera
  f_home_consistency   : varianza del rendimiento en casa (equipos más/menos
                         predecibles en casa)
  f_crowd_pressure     : capacidad del estadio como proxy de presión ambiental
  f_stadium_age        : estadios nuevos tienen menos efecto local (estudios)
  f_away_travel        : distancia del viaje del visitante (proxy de fatiga)
                         no disponible directamente — usar región como proxy

FUENTE DE DATOS:
  - Goles/xG casa vs fuera: calculado del dataset histórico (sin fuente externa)
  - Capacidad estadio: Wikipedia/Transfermarkt (tabla estática embebida)
  - Distancia viaje: tabla estática por pares de ciudades (LaLiga)

ANTI-LEAKAGE:
  Todo calculado con partidos anteriores al partido en cuestión.
  La capacidad del estadio y la distancia son estáticas (sin leakage posible).
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd
from inversion.features.league_stats import get_cached_priors

logger = logging.getLogger(__name__)

# ── Tabla estática: capacidades de estadios LaLiga / LaLiga2 ─────────────────
# Fuente: Wikipedia + datos oficiales 2024/25
# Actualizar si hay cambios de estadio
STADIUM_CAPACITY: dict[str, int] = {
    # LaLiga
    "Barcelona":         99354,
    "Real Madrid":       81044,
    "Atletico Madrid":   68456,
    "Sevilla":           43883,
    "Valencia":          49430,
    "Athletic Club":     53289,
    "Real Sociedad":     39500,
    "Villarreal":        23500,
    "Betis":             60720,
    "Celta":             29000,
    "Osasuna":           23576,
    "Getafe":            17700,
    "Girona":            13450,
    "Mallorca":          23142,
    "Alaves":            19840,
    "Leganes":           11454,
    "Las Palmas":        31250,
    "Rayo Vallecano":    14708,
    "Espanol":           40000,
    "Cadiz":             20724,
    "Granada":           22524,
    "Almeria":           15022,
    "Valladolid":        27400,
    "Sociedad":          39500,
    "Ath Madrid":        68456,
    "Ath Bilbao":        53289,
    # LaLiga2 — temporadas 2019/20–2024/25
    "Zaragoza":          34596,
    "Levante":           26354,
    "Huesca":            10200,
    "Lugo":               9500,
    "Alcorcon":           5800,
    "Fuenlabrada":        5000,
    "Gijon":             29029,
    "Oviedo":            10000,
    "Mirandes":           6276,
    "Burgos":            12000,
    "Tenerife":          22800,
    "Las Palmas B":       5000,
    "Cartagena":         12000,
    "Malaga":            30044,
    "Ibiza":              6000,
    "Ponferradina":       5000,
    "Leganes B":          5000,
    "Eibar":              7083,
    "Amorebieta":         3500,
    "Albacete":          17500,
    "Deportivo":         34600,
    "Racing":            5500,
    "Elche":             33732,
    "Numancia":          10000,
    "Alcorcon":           5800,
    "Real Oviedo":       10000,
    "Sporting":          29029,
    "Cordoba":           20989,
    "Ferrol":             6800,
    "Eldense":            6000,
    "Castellon":         18300,
    "Andorra":            3700,
    "Villarreal B":       8000,
    "Racing Santander":   5500,
    "Santander":          5500,
    "Leganes":           11454,   # ya en LaLiga, puede fluctuar
    "Getafe":            17700,
    "Rayo":              14708,
    "Sd Huesca":         10200,
    # Aliases canónicos (nombres normalizados por _normalize_team)
    "Vallecano":         14708,  # Rayo Vallecano normalizado
    "Sp Gijon":          29029,  # Sporting Gijón normalizado

    # ── Bundesliga ────────────────────────────────────────────────────────
    "Bayern Munich":     75024,
    "Dortmund":          81365,
    "Leverkusen":        30210,
    "Leipzig":           47069,
    "Frankfurt":         51500,
    "Stuttgart":         60449,
    "Wolfsburg":         30000,
    "Hoffenheim":        30150,
    "Freiburg":          34700,
    "Augsburg":          30660,
    "Mainz":             33305,
    "Werder Bremen":     42100,
    "Monchengladbach":   54057,
    "Bochum":            27599,
    "Koln":              50000,
    "Hertha":            74475,
    "Schalke":           62271,
    "Hamburger SV":      57000,
    "Hannover":          49000,
    "Paderborn":         15000,
    "Union Berlin":      22012,
    "Heidenheim":        15000,
    "Darmstadt":         17000,
    "Bielefeld":         27300,

    # ── Premier League ────────────────────────────────────────────────────
    "Man City":          55017,
    "Man United":        74310,
    "Arsenal":           60704,
    "Chelsea":           40341,
    "Liverpool":         61276,
    "Tottenham":         62850,
    "Newcastle":         52305,
    "Aston Villa":       42749,
    "West Ham":          62500,
    "Brighton":          31800,
    "Everton":           39414,
    "Wolves":            31700,
    "Crystal Palace":    25486,
    "Brentford":         17250,
    "Fulham":            25700,
    "Bournemouth":       11307,
    "Nottm Forest":      30445,
    "Southampton":       32384,
    "Leicester":         32312,
    "Burnley":           21944,
    "Luton":             10356,
    "Sheffield Utd":     32609,
    "Leeds":             37792,
    "Watford":           22200,
    "Norwich":           27359,

    # ── Serie A ───────────────────────────────────────────────────────────
    "Inter":             75923,
    "AC Milan":          75923,
    "Juventus":          41507,
    "Napoli":            54726,
    "Roma":              70634,
    "Lazio":             70634,
    "Atalanta":          21300,
    "Fiorentina":        43147,
    "Bologna":           38279,
    "Torino":            28177,
    "Sassuolo":          21525,
    "Udinese":           25144,
    "Verona":            39211,
    "Genoa":             36685,
    "Sampdoria":         36685,
    "Cagliari":          16416,
    "Lecce":             33876,
    "Empoli":            16284,
    "Spezia":            10336,
    "Venezia":           11150,
    "Salernitana":       37843,
    "Cremonese":         16003,
    "Monza":             18568,
    "Frosinone":         16227,

    # ── Ligue 1 ───────────────────────────────────────────────────────────
    "PSG":               47929,
    "Marseille":         67394,
    "Lyon":              59186,
    "Monaco":            18523,
    "Nice":              35624,
    "Lille":             50157,
    "Rennes":            29778,
    "Bordeaux":          42115,
    "Nantes":            38285,
    "Saint-Etienne":     41965,
    "Montpellier":       32900,
    "Strasbourg":        29230,
    "Lens":              38223,
    "Reims":             21684,
    "Brest":             15097,
    "Lorient":           18860,
    "Angers":            18126,
    "Clermont":          11960,
    "Ajaccio":           13500,
    "Toulouse":          35472,
    "Auxerre":           24494,
    "Le Havre":          25178,
    "Metz":              25636,
    "Troyes":            19623,
}

# Capacidad media por liga (para normalización y prior de equipos desconocidos)
# LaLiga2 tiene estadios más pequeños de media (~14.000)
CAPACITY_MEAN: float    = 38000.0   # Media 5 grandes ligas europeas (~38k)
CAPACITY_MEAN_L2: float = 14000.0   # LaLiga2 prior
CAPACITY_MAX:  float    = 99354.0   # Camp Nou (Barcelona)
# Priors de capacidad por liga para equipos no en el dict
CAPACITY_MEAN_BY_LEAGUE: dict[str, float] = {
    "laliga":      35000.0,
    "laliga2":     14000.0,
    "bundesliga":  42000.0,  # media Bundesliga — estadios más grandes de Europa
    "bundesliga2": 22000.0,  # Bundesliga 2 — estadios medianos (~22k media)
    "premier":     38000.0,
    "championship":21000.0,  # Championship — mezcla ciudades grandes y pequeñas (~21k)
    "seriea":      35000.0,
    "ligue1":      30000.0,
}

# ── Tabla estática: distancias aproximadas entre ciudades (km) ────────────────
# Incluye ciudades LaLiga1 + LaLiga2
CITY_DISTANCES_KM: dict[frozenset, float] = {
    # LaLiga1
    frozenset({"Barcelona", "Madrid"}):       620.0,
    frozenset({"Barcelona", "Bilbao"}):       620.0,
    frozenset({"Barcelona", "Sevilla"}):     1000.0,
    frozenset({"Barcelona", "Valencia"}):     350.0,
    frozenset({"Madrid", "Sevilla"}):         530.0,
    frozenset({"Madrid", "Bilbao"}):          400.0,
    frozenset({"Madrid", "Valencia"}):        360.0,
    frozenset({"Sevilla", "Valencia"}):       650.0,
    frozenset({"Bilbao", "Valencia"}):        690.0,
    frozenset({"Madrid", "Vigo"}):            600.0,
    frozenset({"Barcelona", "Girona"}):       100.0,
    frozenset({"Madrid", "Getafe"}):           15.0,
    frozenset({"Madrid", "Leganes"}):          12.0,
    frozenset({"Madrid", "Rayo"}):             10.0,
    # LaLiga2 — ciudades principales
    frozenset({"Madrid", "Zaragoza"}):        325.0,
    frozenset({"Barcelona", "Zaragoza"}):     300.0,
    frozenset({"Madrid", "Oviedo"}):          445.0,
    frozenset({"Madrid", "Gijon"}):           460.0,
    frozenset({"Madrid", "Burgos"}):          240.0,
    frozenset({"Madrid", "Huesca"}):          380.0,
    frozenset({"Madrid", "Malaga"}):          540.0,
    frozenset({"Madrid", "Tenerife"}):       1900.0,   # vuelo/ferry
    frozenset({"Madrid", "Cartagena"}):       490.0,
    frozenset({"Madrid", "Mirandes"}):        285.0,
    frozenset({"Madrid", "Albacete"}):        250.0,
    frozenset({"Madrid", "Cordoba"}):         410.0,
    frozenset({"Madrid", "Elche"}):           400.0,
    frozenset({"Madrid", "Castellon"}):       400.0,
    frozenset({"Madrid", "Ferrol"}):          660.0,
    frozenset({"Madrid", "Santander"}):       390.0,
    frozenset({"Madrid", "Eibar"}):           410.0,
    frozenset({"Barcelona", "Huesca"}):       150.0,
    frozenset({"Barcelona", "Castellon"}):    300.0,
    frozenset({"Barcelona", "Cartagena"}):    700.0,
    frozenset({"Barcelona", "Malaga"}):       1000.0,
    frozenset({"Bilbao", "Oviedo"}):          230.0,
    frozenset({"Bilbao", "Gijon"}):           220.0,
    frozenset({"Bilbao", "Santander"}):        85.0,
    frozenset({"Bilbao", "Mirandes"}):         80.0,
    frozenset({"Bilbao", "Burgos"}):          110.0,
    frozenset({"Bilbao", "Eibar"}):            45.0,
    frozenset({"Zaragoza", "Huesca"}):         75.0,
    frozenset({"Zaragoza", "Valencia"}):       310.0,
    frozenset({"Oviedo", "Gijon"}):            30.0,
    frozenset({"Sevilla", "Malaga"}):          210.0,
    frozenset({"Sevilla", "Cordoba"}):         145.0,
    frozenset({"Valencia", "Elche"}):          170.0,
    frozenset({"Valencia", "Castellon"}):       75.0,
    frozenset({"Valencia", "Cartagena"}):      330.0,
    frozenset({"Valencia", "Albacete"}):       190.0,
    frozenset({"Malaga", "Cartagena"}):        340.0,
    frozenset({"Malaga", "Cordoba"}):          190.0,
    frozenset({"Ferrol", "Oviedo"}):           300.0,
    frozenset({"Ferrol", "Gijon"}):            290.0,
    frozenset({"Santander", "Oviedo"}):        190.0,

    # ── Bundesliga ────────────────────────────────────────────────────────
    frozenset({"Munich", "Dortmund"}):         530.0,
    frozenset({"Munich", "Berlin"}):           590.0,
    frozenset({"Munich", "Frankfurt"}):        400.0,
    frozenset({"Munich", "Hamburg"}):          775.0,
    frozenset({"Munich", "Stuttgart"}):        220.0,
    frozenset({"Munich", "Leipzig"}):          510.0,
    frozenset({"Munich", "Cologne"}):          575.0,
    frozenset({"Munich", "Leverkusen"}):       590.0,
    frozenset({"Munich", "Gelsenkirchen"}):    560.0,
    frozenset({"Munich", "Wolfsburg"}):        605.0,
    frozenset({"Munich", "Sinsheim"}):         230.0,
    frozenset({"Munich", "Freiburg"}):         315.0,
    frozenset({"Munich", "Augsburg"}):          85.0,
    frozenset({"Munich", "Hannover"}):         640.0,
    frozenset({"Munich", "Mainz"}):            440.0,
    frozenset({"Munich", "Monchengladbach"}):  600.0,
    frozenset({"Dortmund", "Berlin"}):         490.0,
    frozenset({"Dortmund", "Hamburg"}):        420.0,
    frozenset({"Dortmund", "Frankfurt"}):      230.0,
    frozenset({"Dortmund", "Cologne"}):        100.0,
    frozenset({"Dortmund", "Leverkusen"}):     110.0,
    frozenset({"Dortmund", "Gelsenkirchen"}):   30.0,
    frozenset({"Dortmund", "Stuttgart"}):      430.0,
    frozenset({"Dortmund", "Leipzig"}):        230.0,
    frozenset({"Dortmund", "Wolfsburg"}):      220.0,
    frozenset({"Dortmund", "Monchengladbach"}): 120.0,
    frozenset({"Berlin", "Hamburg"}):          290.0,
    frozenset({"Berlin", "Leipzig"}):          190.0,
    frozenset({"Berlin", "Frankfurt"}):        555.0,
    frozenset({"Frankfurt", "Stuttgart"}):     200.0,
    frozenset({"Frankfurt", "Cologne"}):       190.0,
    frozenset({"Frankfurt", "Mainz"}):          40.0,
    frozenset({"Frankfurt", "Leverkusen"}):    190.0,
    frozenset({"Frankfurt", "Monchengladbach"}): 225.0,
    frozenset({"Hamburg", "Bremen"}):          120.0,
    frozenset({"Hamburg", "Hannover"}):        150.0,
    frozenset({"Cologne", "Leverkusen"}):       25.0,
    frozenset({"Cologne", "Monchengladbach"}):  55.0,
    frozenset({"Stuttgart", "Freiburg"}):      205.0,
    frozenset({"Stuttgart", "Sinsheim"}):       55.0,
    frozenset({"Leipzig", "Berlin"}):          190.0,
    frozenset({"Bochum", "Dortmund"}):          35.0,
    frozenset({"Bochum", "Gelsenkirchen"}):     15.0,
    frozenset({"Bochum", "Leverkusen"}):        80.0,
    frozenset({"Hannover", "Bremen"}):         120.0,
    frozenset({"Hannover", "Wolfsburg"}):       90.0,
    frozenset({"Darmstadt", "Frankfurt"}):      35.0,
    frozenset({"Darmstadt", "Mainz"}):          65.0,
    frozenset({"Bielefeld", "Dortmund"}):      110.0,
    frozenset({"Heidenheim", "Stuttgart"}):     90.0,
    frozenset({"Freiburg", "Sinsheim"}):       185.0,
    frozenset({"Augsburg", "Munich"}):          85.0,

    # ── Premier League ────────────────────────────────────────────────────
    # Todas en la misma isla — distancias relativamente cortas
    frozenset({"London", "Manchester"}):       335.0,
    frozenset({"London", "Liverpool"}):        350.0,
    frozenset({"London", "Birmingham"}):       190.0,
    frozenset({"London", "Newcastle"}):        490.0,
    frozenset({"London", "Brighton"}):          85.0,
    frozenset({"London", "Bournemouth"}):      170.0,
    frozenset({"London", "Southampton"}):      130.0,
    frozenset({"London", "Wolverhampton"}):    230.0,
    frozenset({"London", "Leicester"}):        175.0,
    frozenset({"London", "Nottingham"}):       215.0,
    frozenset({"London", "Sheffield"}):        300.0,
    frozenset({"London", "Leeds"}):            320.0,
    frozenset({"London", "Watford"}):           30.0,
    frozenset({"London", "Norwich"}):          190.0,
    frozenset({"London", "Luton"}):             55.0,
    frozenset({"London", "Burnley"}):          350.0,
    frozenset({"Manchester", "Liverpool"}):     55.0,
    frozenset({"Manchester", "Newcastle"}):    230.0,
    frozenset({"Manchester", "Leeds"}):         65.0,
    frozenset({"Manchester", "Sheffield"}):     90.0,
    frozenset({"Manchester", "Birmingham"}):   160.0,
    frozenset({"Manchester", "Leicester"}):    175.0,
    frozenset({"Manchester", "Wolverhampton"}): 130.0,
    frozenset({"Manchester", "Burnley"}):       50.0,
    frozenset({"Liverpool", "Wolverhampton"}):	120.0,
    frozenset({"Liverpool", "Newcastle"}):     280.0,
    frozenset({"Liverpool", "Leeds"}):         120.0,
    frozenset({"Liverpool", "Sheffield"}):     145.0,
    frozenset({"Newcastle", "Leeds"}):         150.0,
    frozenset({"Newcastle", "Sheffield"}):     190.0,
    frozenset({"Birmingham", "Wolverhampton"}):	20.0,
    frozenset({"Birmingham", "Leicester"}):     50.0,
    frozenset({"Birmingham", "Nottingham"}):    75.0,
    frozenset({"Southampton", "Brighton"}):    100.0,
    frozenset({"Southampton", "Bournemouth"}):  40.0,

    # ── Serie A ───────────────────────────────────────────────────────────
    frozenset({"Milan", "Turin"}):             155.0,
    frozenset({"Milan", "Rome"}):              575.0,
    frozenset({"Milan", "Naples"}):            775.0,
    frozenset({"Milan", "Florence"}):          295.0,
    frozenset({"Milan", "Bergamo"}):            55.0,
    frozenset({"Milan", "Genoa"}):             145.0,
    frozenset({"Milan", "Bologna"}):           210.0,
    frozenset({"Milan", "Verona"}):            160.0,
    frozenset({"Milan", "Udine"}):             360.0,
    frozenset({"Milan", "Sassuolo"}):          180.0,
    frozenset({"Milan", "Monza"}):              20.0,
    frozenset({"Milan", "Cremona"}):            90.0,
    frozenset({"Turin", "Rome"}):              665.0,
    frozenset({"Turin", "Naples"}):            830.0,
    frozenset({"Turin", "Florence"}):          320.0,
    frozenset({"Turin", "Genoa"}):             170.0,
    frozenset({"Turin", "Bologna"}):           310.0,
    frozenset({"Rome", "Naples"}):             230.0,
    frozenset({"Rome", "Florence"}):           280.0,
    frozenset({"Rome", "Bologna"}):            385.0,
    frozenset({"Rome", "Cagliari"}):           520.0,
    frozenset({"Rome", "Frosinone"}):           95.0,
    frozenset({"Rome", "Salerno"}):            270.0,
    frozenset({"Naples", "Salerno"}):           55.0,
    frozenset({"Naples", "Lecce"}):            430.0,
    frozenset({"Naples", "Cagliari"}):         680.0,
    frozenset({"Florence", "Bologna"}):        110.0,
    frozenset({"Florence", "Empoli"}):          40.0,
    frozenset({"Genoa", "La Spezia"}):         110.0,
    frozenset({"Bologna", "Verona"}):          110.0,
    frozenset({"Venice", "Udine"}):            125.0,
    frozenset({"Venice", "Verona"}):           115.0,

    # ── Ligue 1 ───────────────────────────────────────────────────────────
    frozenset({"Paris", "Lyon"}):             465.0,
    frozenset({"Paris", "Marseille"}):        775.0,
    frozenset({"Paris", "Lille"}):            225.0,
    frozenset({"Paris", "Nice"}):             930.0,
    frozenset({"Paris", "Monaco"}):           940.0,
    frozenset({"Paris", "Bordeaux"}):         580.0,
    frozenset({"Paris", "Nantes"}):           385.0,
    frozenset({"Paris", "Rennes"}):           350.0,
    frozenset({"Paris", "Strasbourg"}):       490.0,
    frozenset({"Paris", "Saint-Etienne"}):    510.0,
    frozenset({"Paris", "Reims"}):            145.0,
    frozenset({"Paris", "Lens"}):             200.0,
    frozenset({"Paris", "Metz"}):             330.0,
    frozenset({"Paris", "Troyes"}):           170.0,
    frozenset({"Paris", "Le Havre"}):         200.0,
    frozenset({"Paris", "Angers"}):           290.0,
    frozenset({"Paris", "Auxerre"}):          175.0,
    frozenset({"Paris", "Toulouse"}):         680.0,
    frozenset({"Lyon", "Marseille"}):         315.0,
    frozenset({"Lyon", "Saint-Etienne"}):      65.0,
    frozenset({"Lyon", "Nice"}):              470.0,
    frozenset({"Lyon", "Monaco"}):            480.0,
    frozenset({"Lyon", "Montpellier"}):       305.0,
    frozenset({"Lyon", "Bordeaux"}):          545.0,
    frozenset({"Marseille", "Nice"}):         200.0,
    frozenset({"Marseille", "Monaco"}):       205.0,
    frozenset({"Marseille", "Montpellier"}):  170.0,
    frozenset({"Marseille", "Toulouse"}):     410.0,
    frozenset({"Nice", "Monaco"}):             20.0,
    frozenset({"Bordeaux", "Nantes"}):        185.0,
    frozenset({"Bordeaux", "Rennes"}):        300.0,
    frozenset({"Bordeaux", "Toulouse"}):      245.0,
    frozenset({"Nantes", "Rennes"}):          110.0,
    frozenset({"Lens", "Lille"}):              25.0,
    frozenset({"Lorient", "Rennes"}):         150.0,
    frozenset({"Brest", "Rennes"}):           245.0,
    frozenset({"Angers", "Nantes"}):           95.0,
    frozenset({"Strasbourg", "Metz"}):        165.0,
    frozenset({"Clermont", "Lyon"}):          175.0,
    frozenset({"Ajaccio", "Paris"}):          900.0,   # Córcega → vuelo
    frozenset({"Ajaccio", "Marseille"}):      400.0,   # ferry/vuelo
}

# Ciudades de los equipos — LaLiga1 + LaLiga2
TEAM_CITY: dict[str, str] = {
    # LaLiga1
    "Barcelona": "Barcelona", "Real Madrid": "Madrid", "Atletico Madrid": "Madrid",
    "Sevilla": "Sevilla", "Valencia": "Valencia", "Athletic Club": "Bilbao",
    "Ath Bilbao": "Bilbao", "Real Sociedad": "San Sebastian", "Sociedad": "San Sebastian",
    "Villarreal": "Villarreal", "Betis": "Sevilla", "Celta": "Vigo",
    "Osasuna": "Pamplona", "Getafe": "Madrid", "Girona": "Girona",
    "Mallorca": "Palma", "Alaves": "Vitoria", "Leganes": "Madrid",
    "Las Palmas": "Las Palmas", "Rayo Vallecano": "Madrid", "Espanol": "Barcelona",
    "Cadiz": "Cadiz", "Granada": "Granada", "Almeria": "Almeria",
    "Valladolid": "Valladolid", "Ath Madrid": "Madrid",
    # LaLiga2
    "Zaragoza": "Zaragoza",      "Real Zaragoza": "Zaragoza",
    "Levante": "Valencia",
    "Huesca": "Huesca",          "Sd Huesca": "Huesca",
    "Lugo": "Lugo",
    "Alcorcon": "Madrid",
    "Fuenlabrada": "Madrid",
    "Gijon": "Gijon",            "Sporting": "Gijon",
    "Oviedo": "Oviedo",          "Real Oviedo": "Oviedo",
    "Mirandes": "Mirandes",
    "Burgos": "Burgos",
    "Tenerife": "Tenerife",      "CD Tenerife": "Tenerife",
    "Cartagena": "Cartagena",    "FC Cartagena": "Cartagena",
    "Malaga": "Malaga",
    "Ibiza": "Ibiza",
    "Ponferradina": "Ponferrada",
    "Eibar": "Eibar",
    "Amorebieta": "Bilbao",
    "Albacete": "Albacete",
    "Deportivo": "Ferrol",       "Racing Ferrol": "Ferrol", "Ferrol": "Ferrol",
    "Racing": "Santander",       "Racing Santander": "Santander", "Santander": "Santander",
    "Elche": "Elche",
    "Numancia": "Soria",
    "Cordoba": "Cordoba",
    "Eldense": "Elda",
    "Castellon": "Castellon",
    "Andorra": "Andorra",
    "Villarreal B": "Villarreal",
    "Rayo": "Madrid",
    # Aliases canónicos (nombres normalizados por _normalize_team)
    "Vallecano": "Madrid",   # Rayo Vallecano normalizado
    "Sp Gijon":  "Gijon",    # Sporting de Gijón normalizado

    # ── Bundesliga ────────────────────────────────────────────────────────
    "Bayern Munich": "Munich",     "Bayern":         "Munich",
    "Dortmund":      "Dortmund",   "Borussia Dortmund": "Dortmund",
    "Leverkusen":    "Leverkusen", "Bayer Leverkusen":  "Leverkusen",
    "Leipzig":       "Leipzig",    "RB Leipzig":        "Leipzig",
    "Frankfurt":     "Frankfurt",  "Eintracht Frankfurt": "Frankfurt",
    "Stuttgart":     "Stuttgart",  "VfB Stuttgart":     "Stuttgart",
    "Wolfsburg":     "Wolfsburg",
    "Hoffenheim":    "Sinsheim",
    "Freiburg":      "Freiburg",   "SC Freiburg":       "Freiburg",
    "Augsburg":      "Augsburg",   "FC Augsburg":       "Augsburg",
    "Mainz":         "Mainz",      "Mainz 05":          "Mainz",
    "Werder Bremen": "Bremen",     "Werder":            "Bremen",
    "Monchengladbach": "Monchengladbach", "M'gladbach": "Monchengladbach",
    "Bochum":        "Bochum",     "VfL Bochum":        "Bochum",
    "Koln":          "Cologne",    "FC Koln":           "Cologne",
    "Hertha":        "Berlin",     "Hertha Berlin":     "Berlin",
    "Schalke":       "Gelsenkirchen", "FC Schalke":     "Gelsenkirchen",
    "Hamburger SV":  "Hamburg",    "Hamburg":           "Hamburg",
    "Hannover":      "Hannover",   "Hannover 96":       "Hannover",
    "Union Berlin":  "Berlin",
    "Heidenheim":    "Heidenheim", "FC Heidenheim":     "Heidenheim",
    "Darmstadt":     "Darmstadt",  "SV Darmstadt":      "Darmstadt",
    "Bielefeld":     "Bielefeld",  "Arminia":           "Bielefeld",

    # ── Premier League ────────────────────────────────────────────────────
    "Man City":      "Manchester", "Manchester City":   "Manchester",
    "Man United":    "Manchester", "Manchester Utd":    "Manchester",
    "Arsenal":       "London",
    "Chelsea":       "London",
    "Liverpool":     "Liverpool",
    "Tottenham":     "London",     "Spurs":             "London",
    "Newcastle":     "Newcastle",  "Newcastle Utd":     "Newcastle",
    "Aston Villa":   "Birmingham", "Villa":             "Birmingham",
    "West Ham":      "London",     "West Ham Utd":      "London",
    "Brighton":      "Brighton",
    "Everton":       "Liverpool",
    "Wolves":        "Wolverhampton", "Wolverhampton":  "Wolverhampton",
    "Crystal Palace": "London",   "Palace":            "London",
    "Brentford":     "London",
    "Fulham":        "London",
    "Bournemouth":   "Bournemouth",
    "Nottm Forest":  "Nottingham", "Nott'm Forest":    "Nottingham",
    "Southampton":   "Southampton",
    "Leicester":     "Leicester",  "Leicester City":    "Leicester",
    "Burnley":       "Burnley",
    "Luton":         "Luton",      "Luton Town":        "Luton",
    "Sheffield Utd": "Sheffield",  "Sheffield United":  "Sheffield",
    "Leeds":         "Leeds",      "Leeds United":      "Leeds",
    "Watford":       "Watford",
    "Norwich":       "Norwich",    "Norwich City":      "Norwich",

    # ── Serie A ───────────────────────────────────────────────────────────
    "Inter":         "Milan",      "Internazionale":    "Milan",
    "AC Milan":      "Milan",      "Milan":             "Milan",
    "Juventus":      "Turin",
    "Napoli":        "Naples",
    "Roma":          "Rome",       "AS Roma":           "Rome",
    "Lazio":         "Rome",       "SS Lazio":          "Rome",
    "Atalanta":      "Bergamo",
    "Fiorentina":    "Florence",
    "Bologna":       "Bologna",
    "Torino":        "Turin",      "Toro":              "Turin",
    "Sassuolo":      "Sassuolo",
    "Udinese":       "Udine",
    "Verona":        "Verona",     "Hellas Verona":     "Verona",
    "Genoa":         "Genoa",      "Genova":            "Genoa",
    "Sampdoria":     "Genoa",
    "Cagliari":      "Cagliari",
    "Lecce":         "Lecce",
    "Empoli":        "Empoli",
    "Spezia":        "La Spezia",
    "Venezia":       "Venice",
    "Salernitana":   "Salerno",
    "Cremonese":     "Cremona",
    "Monza":         "Monza",
    "Frosinone":     "Frosinone",

    # ── Ligue 1 ───────────────────────────────────────────────────────────
    "PSG":           "Paris",      "Paris SG":          "Paris",
    "Marseille":     "Marseille",  "Olympique Marseille": "Marseille",
    "Lyon":          "Lyon",       "Olympique Lyon":    "Lyon",
    "Monaco":        "Monaco",
    "Nice":          "Nice",       "OGC Nice":          "Nice",
    "Lille":         "Lille",      "LOSC Lille":        "Lille",
    "Rennes":        "Rennes",     "Stade Rennais":     "Rennes",
    "Bordeaux":      "Bordeaux",   "Girondins":         "Bordeaux",
    "Nantes":        "Nantes",     "FC Nantes":         "Nantes",
    "Saint-Etienne": "Saint-Etienne", "St Etienne":    "Saint-Etienne",
    "Montpellier":   "Montpellier",
    "Strasbourg":    "Strasbourg", "RC Strasbourg":     "Strasbourg",
    "Lens":          "Lens",       "RC Lens":           "Lens",
    "Reims":         "Reims",      "Stade Reims":       "Reims",
    "Brest":         "Brest",      "Stade Brest":       "Brest",
    "Lorient":       "Lorient",    "FC Lorient":        "Lorient",
    "Angers":        "Angers",     "Angers SCO":        "Angers",
    "Clermont":      "Clermont",   "Clermont Foot":     "Clermont",
    "Ajaccio":       "Ajaccio",
    "Toulouse":      "Toulouse",   "FC Toulouse":       "Toulouse",
    "Auxerre":       "Auxerre",    "AJ Auxerre":        "Auxerre",
    "Le Havre":      "Le Havre",   "HAC":               "Le Havre",
    "Metz":          "Metz",       "FC Metz":           "Metz",
    "Troyes":        "Troyes",     "ESTAC Troyes":      "Troyes",
}
TRAVEL_THRESHOLD_KM: float = 500.0   # Viajes > 500km tienen efecto apreciable


def _get_travel_distance(home_team: str, away_team: str) -> float:
    """Distancia de viaje del visitante en km. Devuelve NaN si no está mapeado."""
    city_h = TEAM_CITY.get(home_team, "")
    city_a = TEAM_CITY.get(away_team, "")
    if not city_h or not city_a:
        return float("nan")   # equipo desconocido → NaN, no 0 (0 = mismo estadio)
    if city_h == city_a:
        return 0.0             # derby local
    key = frozenset({city_h, city_a})
    return CITY_DISTANCES_KM.get(key, float("nan"))


def add_home_advantage_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features de efecto campo dinámico por equipo.

    Calcula el rendimiento diferencial casa vs fuera de cada equipo
    usando SOLO partidos anteriores (anti-leakage estricto).

    Justificación: un modelo que no distingue entre el Athletic en San Mamés
    (+0.52 goles de ventaja) y un recién ascendido en su pequeño estadio
    (+0.15) está dejando edge en la mesa en ambos casos.
    """
    df = df.copy().sort_values("date").reset_index(drop=True)

    # ── Reescrito v0.5.9: arrays numpy en lugar de iterrows ─────────────────
    # Mismo patrón que opponent_adjusted.py v0.5.8. Historial separado por
    # contexto (home/away) con listas de floats en lugar de dict anidado.
    # Para 8723 filas (LaLiga2): ~1.5s vs ~12s de la versión con iterrows.
    _home_arr = df["home_team"].to_numpy(dtype=str, na_value="")
    _away_arr = df["away_team"].to_numpy(dtype=str, na_value="")
    _comp_arr = df["competition"].to_numpy(dtype=str, na_value="laliga") if "competition" in df.columns else np.full(len(df), "laliga")
    _gh_arr   = df["goals_home"].to_numpy(dtype=float, na_value=np.nan)
    _ga_arr   = df["goals_away"].to_numpy(dtype=float, na_value=np.nan)
    _xgh_arr  = df["xg_home"].to_numpy(dtype=float, na_value=np.nan) if "xg_home" in df.columns else np.full(len(df), np.nan)
    _xga_arr  = df["xg_away"].to_numpy(dtype=float, na_value=np.nan) if "xg_away" in df.columns else np.full(len(df), np.nan)
    _n = len(df)

    # {team: {"hg": [], "ag": [], "hx": [], "ax": [], "hp": [], "ap": []}}
    _th: dict[str, dict[str, list]] = {}

    home_adv_goals_arr   = np.full(_n, np.nan)
    home_adv_xg_arr      = np.full(_n, np.nan)
    home_adv_pts_arr     = np.full(_n, np.nan)
    home_consistency_arr = np.full(_n, np.nan)
    capacity_norm_arr    = np.full(_n, np.nan)
    travel_dist_arr      = np.full(_n, np.nan)

    # Calcular priors una sola vez (fuera del bucle) — era la causa principal del cuello
    # ISSUE-002: Usar cutoff_date para evitar leakage de estado futuro
    _cutoff_date = df["date"].max() if "date" in df.columns else None
    _lp_ha = get_cached_priors(df, cutoff_date=_cutoff_date)

    # Pre-calcular prior de capacidad por competición única en el dataset
    _unique_comps = set(str(c).lower() for c in _comp_arr)
    _cap_prior_by_comp: dict[str, float] = {}
    for _uc in _unique_comps:
        _cap_computed = _lp_ha.capacity_mean(_uc.replace(" ", ""))
        _cap_static   = CAPACITY_MEAN_BY_LEAGUE.get(
            _uc.replace(" ", ""),
            CAPACITY_MEAN_L2 if "laliga2" in _uc or "segunda" in _uc else CAPACITY_MEAN
        )
        _cap_prior_by_comp[_uc] = _cap_computed if _cap_computed != _lp_ha._GLOBAL_CAPACITY else _cap_static

    for i in range(_n):
        h = _home_arr[i]
        a = _away_arr[i]
        _comp = str(_comp_arr[i]).lower()
        _cap_prior = _cap_prior_by_comp.get(_comp, CAPACITY_MEAN)

        # Features estáticas (sin leakage)
        capacity_norm_arr[i] = round(STADIUM_CAPACITY.get(h, _cap_prior) / CAPACITY_MAX, 4)
        travel_dist_arr[i]   = _get_travel_distance(h, a)

        # Features dinámicas: rendimiento diferencial casa/fuera
        th = _th.get(h)
        if th is not None:
            hg, ag = th["hg"], th["ag"]
            hx, ax = th["hx"], th["ax"]
            hp, ap = th["hp"], th["ap"]
            if hg and ag:
                home_adv_goals_arr[i] = np.mean(hg[-10:]) - np.mean(ag[-10:])
            if hx and ax:
                home_adv_xg_arr[i]   = np.mean(hx[-10:]) - np.mean(ax[-10:])
            if hp and ap:
                home_adv_pts_arr[i]  = np.mean(hp[-10:]) - np.mean(ap[-10:])
            if len(hg) >= 5:
                home_consistency_arr[i] = round(1.0 / (1.0 + float(np.std(hg[-10:]))), 4)

        # Actualizar historial DESPUÉS de registrar (anti-leakage)
        gh, ga = _gh_arr[i], _ga_arr[i]
        xg_h, xg_a = _xgh_arr[i], _xga_arr[i]
        pts_h = 3.0 if gh > ga else (1.0 if gh == ga else 0.0)
        pts_a = 3.0 if ga > gh else (1.0 if gh == ga else 0.0)

        for team, g_s, xg_s, pts, ctx in (
            (h, gh, xg_h, pts_h, "h"),
            (a, ga, xg_a, pts_a, "a"),
        ):
            if team not in _th:
                _th[team] = {"hg": [], "ag": [], "hx": [], "ax": [], "hp": [], "ap": []}
            t = _th[team]
            g_away  = ga if ctx == "h" else gh
            t[f"{ctx}g"].append(g_s)
            t[f"{'a' if ctx=='h' else 'h'}g"].append(g_away)
            t[f"{ctx}p"].append(pts)
            t[f"{'a' if ctx=='h' else 'h'}p"].append(
                pts_a if ctx == "h" else pts_h
            )
            if not np.isnan(xg_s):
                t[f"{ctx}x"].append(xg_s)
            xg_other = xg_a if ctx == "h" else xg_h
            if not np.isnan(xg_other):
                t[f"{'a' if ctx=='h' else 'h'}x"].append(xg_other)

    home_adv_goals_list   = list(np.round(home_adv_goals_arr,   4))
    home_adv_xg_list      = list(np.round(home_adv_xg_arr,      4))
    home_adv_pts_list     = list(np.round(home_adv_pts_arr,      4))
    home_consistency_list = list(home_consistency_arr)
    capacity_norm_list    = list(capacity_norm_arr)
    travel_dist_list      = list(travel_dist_arr)

    df["f_home_adv_goals"]    = home_adv_goals_list
    df["f_home_adv_xg"]       = home_adv_xg_list
    df["f_home_adv_pts"]      = home_adv_pts_list
    df["f_home_consistency"]  = home_consistency_list
    df["f_stadium_capacity"]  = capacity_norm_list
    df["f_away_travel_km"]    = travel_dist_list
    df["f_long_travel"]       = (df["f_away_travel_km"] > TRAVEL_THRESHOLD_KM).astype(float)

    logger.info(
        "Home advantage features añadidas. "
        "home_adv_goals cobertura: %.0f%% | "
        "travel_km disponible: %.0f%%",
        pd.Series(home_adv_goals_list).notna().mean() * 100,
        pd.Series(travel_dist_list).notna().mean() * 100,
    )
    return df


def get_home_advantage_feature_columns(df: Optional[pd.DataFrame] = None) -> list[str]:
    cols = [
        "f_home_adv_goals",
        "f_home_adv_xg",
        "f_home_adv_pts",
        "f_home_consistency",
        "f_stadium_capacity",
        "f_away_travel_km",
        "f_long_travel",
    ]
    if df is not None:
        cols = [c for c in cols if c in df.columns]
    return cols
