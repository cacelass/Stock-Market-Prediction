# Señales: coherencia del output y liquidación anti-histórica

Documenta dos cambios de calidad aplicados en septiembre de 2026
(`MODEL-046` y `OPS-003`), pensados para que el usuario pueda **interpretar
una señal sin ambigüedad** y el **paper trading liquide con resultados
correctos de la temporada en curso**.

## 1. MODEL-046 — Coherencia de probabilidades en la tarjeta de señal

### Problema detectado (señal real RB Leipzig @2.00, 05/09/2026)

El usuario vio, en la misma tarjeta de Telegram:

```
📊 Modelo: 64% vs Mercado: 49%
⚽ Prob: Bremen 26% | Empate 23% | Leipzig 50%
```

Tres números aparentemente contradictorios. La investigación concluyó:

| Valor | Origen | Veredicto |
|---|---|---|
| `p_modelo=64.2%` | Pipeline calibrado (`_dc_probs_calibrated`) para la señal AH Leipzig −0.75 | ✅ alimenta EV (`0.642 × 2.00 − 1 = +28.4%`) |
| 1X2 Visitante `71.4%` | Mismo pipeline, mercado 1X2 | ✅ coherente (cubrir −0.75 es más difícil que ganar) |
| `50.4%` | **DC crudo** recalculado en el display (`_dc_mat(lh, la)`) para decorar | ❌ fuente distinta, sin etiquetar |

El EV **no estaba inflado**: la confusión era del display, que repintaba las
probabilidades 1X2 con la matriz Dixon-Coles **sin calibración**, mientras el
resto de la tarjeta usaba el pipeline completo.

Además, `🟢 ALTA 95%` era un **score compuesto** (`min(95, 50 + edge×350)`),
no una probabilidad de acierto — el símbolo `%` inducía a error.

### Cambios

- `scan_display.py`: `_resolve_display_probs(s)` usa las probs calibradas
  `pred_ph/pred_pd/pred_pa` que ya deja `scan.py` en cada señal (con fallback
  al DC crudo solo para señales antiguas sin esos campos).
- `scan_display.py` + `telegram.py`: `_market_short_label()` etiqueta el
  mercado AH (ej. `AH RB Leipzig -0.75`) en la línea "Modelo vs Mercado".
- `telegram.py`: la confianza pasa a `Fiabilidad 🟢 ALTA 95/100` (score, no %)
  y el bloque 1X2 a `Prob 1X2 (modelo): ...`.
- Leyenda de la tarjeta actualizada para dejar claro que `Fiabilidad` es un
  score 0-100, no probabilidad de ganar.

Tests: `tests/test_scan_display.py` (nuevo) + 3 en `tests/test_telegram.py`.

## 2. OPS-003 — Filtro temporal anti-histórico en la liquidación

### Bug (detectado al liquidar el 06/09/2026)

`_results_from_processed` cruzaba las señales pendientes con los parquets
**solo por nombre de equipos** y devolvía el primer partido del dataframe.
Como los nombres se repiten cada temporada (p. ej. "Ath Bilbao vs Ath
Madrid"), una señal pendiente de 2026 podía liquidarse con el resultado de
**2011**: `Ath Bilbao vs Ath Madrid 3-0 (2011-10-27)`. Eso corrompía el
historial y destruía la evaluación EV/CLV.

Además, `load_processed("matches_{lg}_features")` fallaba con
`Binder Error: column 'referee' not found` bajo el schema de features actual,
dejando la liquidación automática sin datos.

### Cambios (en `edgebet/cli/agents.py`)

- **Ventana temporal ±7 días**: si la señal aporta `scanned_at`/`date`, solo
  se cruza con resultados cuya fecha cae en esa ventana. Los strings sin
  fecha (uso legacy) conservan el comportamiento anterior.
- **Normalización tz**: `scanned_at` es ISO UTC *aware*; la fecha del parquet
  es *naive*. Se normalizan ambas antes de comparar.
- **Fallback a parquet base**: si `load_processed(features)` lanza, se intenta
  `data/processed/matches_{lg}.parquet` (mismas columnas de resultado, sin
  features).

Tests: 6 nuevos en `tests/test_clv_auto.py` (evita histórico del mismo
fixture, toma resultado en ventana, strings legacy, tz-aware vs naive,
fallback al parquet base, y sin datos → vacío).

## Validación

- `uv run pytest -q` → **2544 passed, 1 skipped, 1 xfailed**
- `uv run ruff check .` → **All checks passed!**
- `./init.sh --json` → `{"ready": true, "errors": 0}`
- Flujo real ejecutado: `make data-incremental` → `make grab-closing` (2
  cierres Pinnacle: Arsenal CLV +4.32 %, Marseille CLV −0.54 %) →
  `make clv-auto` (3 señales AH liquidadas con el resultado de la temporada:
  +4.89 / +4.38 / −5.15 €).