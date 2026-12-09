# Política de exposición — P0-EXPOSURE

**Decisión vigente (2026-11-21): `NO_SUBIR`.**
No se aumentan stakes ni exposición mientras el modelo no demuestre edge
fuera de muestra. La decisión se regenera con
`uv run python tools/check_exposure_policy.py --json` y queda en
`reports/exposure_policy.json`.

## La regla

Una subida de exposición (stake base, fracción de Kelly, límites de riesgo o
bankroll asignado) solo se permite si se cumplen **las dos condiciones a la
vez**:

1. **Brier OOS contra el mercado.** ΔBrier = Brier modelo − Brier mercado
   (definición `1x2_over_3`, la misma de `reports/model_benchmark.json`) es
   `< 0` y su IC95 **superior** es `< 0` en **≥ 4 de las 8 ligas**. El IC se
   calcula con block bootstrap **semanal pareado** (misma agrupación de
   partidos para modelo y mercado).
2. **CLV global positivo.** `reports/diag_001.json` →
   `clv_audit.global.mean > 0` y `clv_audit.global.ci95.lo > 0`. El desglose
   por liga está en `clv_audit.by_league`: hoy es negativo en 6 de 8 y en las
   otras dos es +0,06 % (premier) y +0,07 % (seriea), sin relevancia. La
   puerta usa el global porque es la medición con cobertura suficiente (1.300
   de 1.549 apuestas).

Un resultado favorable solo abre la puerta a **revisar** la subida; no la
autoriza automáticamente. La decisión final sigue siendo humana.

## Evidencia que fija el `NO_SUBIR`

`reports/diag_001.json` (DIAG-001, P0-5):

| Señal | Valor | Lectura |
|---|---|---|
| Ligas que baten al mercado (Brier OOS) | **0/8** | Ninguna liga supera al cierre. |
| Backtest auditado | ROI **−7,76 %** por stake (n=1.549) | Con bankroll 100 y stake 1 queda insolvente en la apuesta humana **1.134** (índice 0-based 1.133). |
| Libro vivo | +25,5 % con IC95 **[−34,8 %, +39,8 %]** (n=53) | El IC incluye 0 y la muestra es pequeña: no es evidencia de edge. |
| CLV global | **−0,84 %** con IC95 **[−1,23 %, −0,48 %]** (n=1.300/1.549) | El cierre nos gana de forma consistente. |

El propio check, ejecutado sobre los OOF y features reales (2026-11-21),
confirma 0/8 ligas con ΔBrier < 0 e IC95 superior < 0. Todas las ligas tienen
el ΔBrier **positivo** y con el IC95 entero por encima de cero:

| Liga | n | ΔBrier | IC95 | ¿Bate? |
|---|---:|---:|---|---|
| laliga | 5.127 | +0,001733 | [+0,000808, +0,002570] | No |
| laliga2 | 6.171 | +0,001441 | [+0,000714, +0,002097] | No |
| bundesliga | 3.639 | +0,002825 | [+0,001470, +0,004152] | No |
| bundesliga2 | 3.757 | +0,001425 | [+0,000301, +0,002642] | No |
| premier | 4.455 | +0,002069 | [+0,001115, +0,003018] | No |
| seriea | 4.388 | +0,001753 | [+0,000692, +0,002741] | No |
| ligue1 | 4.231 | +0,002863 | [+0,001813, +0,003979] | No |
| championship | 7.445 | +0,001863 | [+0,001267, +0,002424] | No |

Notas de cálculo:

- El OOF se alinea con `data/processed/matches_<liga>_features.parquet` por
  `(date, mkt_close_h/d/a)`. Es necesario porque el OOF de laliga es *pooled*:
  sin alinear, mezcla partidos de otros campeonatos. Con el filtro, la liga
  aporta 5.127 filas propias.
- El mercado se deviga normalizando `1/cuota` sobre los tres resultados.
- El bootstrap reutiliza `_block_bootstrap_mean` de
  `edgebet.quality.market_validation` agrupando por semana ISO (`%G-W%V`);
  remuestrea semanas completas, no partidos sueltos, para respetar la
  dependencia temporal.

## Fail-closed

`tools/check_exposure_policy.py` devuelve `NO_SUBIR` si:

- falta o está corrupto `reports/model_benchmark.json`, o no trae las 8 ligas;
- el benchmark trae **ligas extra** o **duplicadas**: solo cuentan las 8
  canónicas (`ligas_extra:...` / `ligas_duplicadas:...` en `reasons`); una
  liga repetida cuenta una sola vez y fuerza `NO_SUBIR` si aparece más de una;
- falta `reports/diag_001.json`, su CLV global o el IC95 inferior;
- falta el OOF o las features de una liga;
- una liga no tiene filas alineadas OOF↔features;
- el IC95 no es calculable (menos de 5 bloques semanales) o el ΔBrier es
  indeterminado.

Un dato ausente **nunca** se interpreta como favorable. El script no modifica
`reports/edge_config.json`, ni Kelly, ni stakes, ni ningún `risk_*`: solo
escribe `reports/exposure_policy.json`.

## Cómo se usa

```bash
uv run python tools/check_exposure_policy.py --json   # decisión + evidencia
uv run python tools/check_exposure_policy.py --strict # exit 1 si NO_SUBIR
uv run python tools/check_exposure_policy.py          # resumen legible
pytest tests/test_exposure_policy.py -q --no-cov      # puerta hermética
```

Salida (`reports/exposure_policy.json`):

```json
{
  "decision": "NO_SUBIR",
  "n_leagues_beating_market": 0,
  "n_leagues": 8,
  "min_leagues_required": 4,
  "leagues": [{"liga": "...", "delta_brier": 0.0, "ci95": {"lo": 0.0, "hi": 0.0}, "beats_market": false}],
  "clv": {"mean": -0.008381, "ci95": {"lo": -0.012319, "hi": -0.0048}, "n": 1300, "n_audit": 1549},
  "reasons": ["..."],
  "generated_at": "..."
}
```

La herramienta es offline (sin red) y determinista: `seed=42`.

## Qué no hacer

- **No subir stakes, Kelly ni límites de riesgo** mientras la decisión sea
  `NO_SUBIR`. El siguiente `train`/`scan` mantiene el sizing actual.
- **No usar el +25,5 % del libro vivo** como excusa: su IC95 incluye 0 y son
  53 apuestas. Un resultado positivo pequeño y ruidoso no compensa un CLV
  negativo con 1.300 observaciones.
- **No trocear la evidencia** hasta encontrar 4 ligas, segmentos o ventanas
  favorables. El umbral es 4/8 predeclarado y cada prueba extra exige
  corrección por comparaciones múltiples.
- **No tocar el umbral ni el algoritmo del check** para que pase. Si la regla
  cambia, se documenta aquí y se revisa con el histórico.
- **No conectar sizing nuevo “porque el módulo existe”**: sin mejora
  demostrada, se queda como diagnóstico.
