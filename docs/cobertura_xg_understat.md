# Cobertura de xG real por liga/temporada (MODEL-043)

> Última actualización: 2026-09-05 — audit MODEL-043.
> Validación DATA-012 (2026-11-22): 12 temporadas 2014-2025 completas en caché; ver `docs/cierres/DATA-012.md`.
> Auditoría completa en `/tmp/cobertura_xg_auditoria.json` (generada desde
> `data/processed/matches_*.parquet`, temporada 2425 definida como test OOF).

## 1. Fuente y licencia

- **Fuente**: Understat (`https://understat.com`), xG por partido (npxG no usado;
  solo `xg_home`/`xg_away` por partido).
- **Acceso**: paquete `understatapi` (sin API key, sin registro) vía
  `fetch_understat_season()` en `edgebet/data/make_dataset.py:223`.
- **Licencia**: datos públicos de acceso libre; sin atribución obligatoria.
  Understat no publica un ToS formal de re-distribución; el uso aquí es interno
  (caché local `data/raw/understat_<liga>_<temporada>.parquet`), con rate
  limiting de 2s entre requests (`make_dataset.py:35`).
- **Correlación documentada en el código**: 0.96 con Opta a nivel de partido
  (`make_dataset.py:9`).
- **Cobertura verificada (2026-09-05)**: 5 ligas — bundesliga, laliga, ligue1,
  premier, seriea — con temporadas históricas completas desde 2014/15
  (bundesliga, ligue1, premier, seriea) y 2016/17 (laliga), hasta la temporada
  en curso 26/27 (parcial). LaLiga2, Bundesliga2 y Championship **no tienen**
  fuente Understat (no existen en `UNDERSTAT_LEAGUE_NAMES`); usan proxy xG:
  `reports/xg_proxy_coeffs.json` (regresión lineal por liga contra cuotas).

## 2. Estado de cobertura tras el fix (2425 = test OOF)

| Liga | n partidos 2425 | con xG real | con proxy |
|---|---|---|---|
| bundesliga | 306 | **306 (100%)** | 0 |
| laliga | 380 | **380 (100%)** | 0 |
| ligue1 | 306 | **306 (100%)** | 0 |
| premier | 380 | **380 (100%)** | 0 |
| seriea | 380 | **380 (100%)** | 0 |
| bundesliga2 | 306 | 0 | 306 |
| championship | 552 | 0 | 552 |
| laliga2 | 462 | 0 | 462 |

### Proxies residuales fuera de 2425 (todos pre-Understat o temporada en curso)

- **bundesliga**: 918 proxies (100% temporadas ≤ 1415, ninguna posterior).
- **premier**: 1140 proxies (100% temporadas ≤ 1415).
- **seriea**: 1141 proxies (1140 ≤ 1415 + 1 residual 2324: Udinese-Roma
  2024-04-25, sin match en Understat por cancelación/desprogramación).
- **ligue1**: 1144 proxies (1140 ≤ 1415 + 4 residuales: Caen-Toulouse 1718,
  Strasbourg-Lyon 2223, Metz-Lille 2526, Rennes-Paris SG 2627).
- **laliga**: 1903 proxies (1900 ≤ 1617 + 3 de la temporada en curso 2627,
  aún sin resultados de xG publicados en Understat al momento del merge).

Nota: los proxies de temporada en curso (26/27) son esperables — el merge solo
puede usar partidos cuyo xG Understat ya esté publicado; se actualizan con el
siguiente `make data`.

## 3. Cambios de código aplicados

En `edgebet/data/make_dataset.py` (solo este archivo; ver diff git):

1. **Mapeo histórico de nombres de equipos** en `_normalize_team_name()`:
   - bundesliga: `Arminia Bielefeld→Bielefeld`, `Fortuna Duesseldorf→Fortuna
     Dusseldorf`, `Greuther Fuerth→Greuther Furth`, `Hannover 96→Hannover`,
     `Hertha Berlin→Hertha`, `Nuernberg→Nurnberg`.
   - seriea: `SPAL 2013→Spal`.
   - ligue1: `GFC Ajaccio→Ajaccio GFCO`, `SC Bastia→Bastia`.
   - premier: `Queens Park Rangers→QPR`, `West Bromwich Albion→West Brom`.
   - laliga: `Deportivo La Coruna→La Coruna`, `SD Huesca→Huesca`,
     `Sporting Gijon→Sp Gijon`.
2. **Fallback de fecha ±1 día** en `merge_sources()`: si el join exacto por
   (temporada, home, away) deja xG NaN, se reintenta por par de equipos
   normalizados eligiendo la fecha Understat más cercana dentro de ±1 día.
   Caso real arreglado: `St Pauli vs Holstein Kiel` (2024-11-29 FDCO /
   2024-11-30 Understat) → xG 1.96179 / 1.1506.
3. Tests nuevos en `tests/test_team_name_normalization.py` (77 tests en el
   módulo; incluye `test_merge_date_offset_one_day`,
   `test_merge_date_offset_minus_one_day`,
   `test_merge_date_offset_two_days_remains_nan`,
   `test_merge_exact_date_still_preferred`).

El cambio amplía la cobertura real sin tocar el contrato de features
(`get_feature_columns()` no cambia) y sin introducir leakage: solo usa datos
publicados antes del partido (xG de Understat corresponde al partido, no a
resultados posteriores).

## 4. Impacto medido

### R² del proxy vs xG real (2026-09-05, coeffs de `reports/xg_proxy_coeffs.json`)

| Liga | R² proxy vs real |
|---|---|
| bundesliga | 0.5364 |
| premier | 0.5467 |
| laliga | 0.4968 |
| seriea | 0.4864 |
| ligue1 | 0.4794 |

Medición sobre todos los partidos reales disponibles (≥ 2014/15). El proxy es
una regresión lineal; el R² de 0.61 del diagnóstico original se calculó sobre
una submuestra n=1380 y no es comparable directamente. Los valores actuales
confirman que el proxy es razonable pero **no sustituye** al xG real.

### DeltaBrier OOS (baseline Poisson independiente, temporada test 2425)

Misma metodología que `scripts/validate_oof_comparison.py`:
`df = df[(xg_home > 0) & (xg_away > 0)]`, baseline `rho=0`.

| Liga | n test | Brier antes | Brier después | Delta |
|---|---|---|---|---|
| bundesliga | 305 | 0.515493 | 0.514731 | **-0.000762** |
| laliga | 379 | 0.544665 | 0.527475 | **-0.017190** |
| ligue1 | 306 | 0.456711 | 0.456711 | 0.000000 |
| premier | 380 | 0.506731 | 0.506731 | 0.000000 |
| seriea | 380 | 0.510784 | 0.510882 | +0.000098 |

Notas:
- bundesliga: la mejora es pequeña porque el test 2425 ya solo tenía 1 proxy
  (St Pauli-Kiel) antes del fix; ahora 0.
- laliga: la mejora grande viene de que el parquet `matches_laliga_features`
  previo estaba generado antes de un merge completo (108 proxies "fantasma" en
  el test); regenerado, el test pasa a 0 proxies y el Brier baja.
- seriea: +0.000098 (dentro de ruido; solo cambió 1 partido del test).
- El entrenamiento (`make train`) **no se ha re-ejecutado** en esta auditoría:
  los modelos en `models/` siguen siendo los de producción previos. El
  DeltaBrier OOS aquí es el del baseline (lambda xG), no el del modelo LGBM.

## 5. Trabajo futuro

- Re-ejecutar `make train LEAGUES=bundesliga,laliga,premier,seriea,ligue1`
  para que los modelos usen las features de entrenamiento regeneradas (619
  partidos más con xG real en bundesliga train; total ~5.000 partidos reales
  adicionales entre las 5 ligas) y medir el DeltaBrier OOS del modelo, no solo
  del baseline. Los datos y features ya están listos (`make data` y
  `make features` completados 2026-09-05).
- Para re-ejecutar el OOF completo de MODEL-037 habrá que tratar la temporada
  26/27 como incompleta en `scripts/validate_oof_comparison.py` (hoy la última
  temporada detectada como completa es 2425; con el parquet ya regenerado la
  ítem 2627 rompe el script por `train=4281 test=9 → too small`).
- LaLiga2, Bundesliga2, Championship: sin fuente de xG real disponible
  (Understat no las cubre); mantener proxy y documentar el gap (DATA-003).
