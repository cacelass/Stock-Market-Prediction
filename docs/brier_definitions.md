# Definiciones de Brier en EdgeBet (P0-BRIER)

**Ticket:** `ba415382-a897-4bf4-bb64-d19b1ff251c3`
**Fecha:** 2026-11-21
**Origen:** P0-3 de `docs/diag_001_diagnostico.md` (§3.1).

En este repositorio «Brier» no es una sola métrica. Conviven dos escalas que
**no son comparables** y hasta P0-BRIER no siempre se declaraba cuál era cuál.
Este documento fija la nomenclatura y dónde se usa cada una. La etiqueta viaja
en los artefactos: no se cambió ninguna fórmula, valor ni el comportamiento del
gate.

## Tabla de definiciones

| Identificador | Fórmula | Rango típico | Campos que la usan |
|---|---|---|---:|---|
| `home_binary` | `mean((p_home − y_home)²)` | 0,19–0,24 | `cv_scores.brier_raw`, `cv_scores.brier_cal`, gate `model_compare` (`new.brier_oof`/`new.brier_raw`), `train_folds.overall.brier_raw`/`brier_cal` |
| `1x2_over_3` | `mean((p_h − y_h)² + (p_d − y_d)² + (p_a − y_a)²) / 3` | 0,19–0,21 | `folds[].brier_oof` de `train_folds_*.json`, `model_benchmark.brier_model`/`brier_market` (y `brier_vs_market.brier_{model,market}_global`) |

`1x2_over_3` es el Brier multiclase (`edgebet/models/benchmark_metrics.py::brier_1x2`)
dividido entre 3 para que quede en la misma escala que el binario. El valor sin
dividir va en `[0, 2]` y no aparece en estos tres artefactos.

## Dónde se escribe cada una

### `reports/model_compare.json` — gate MODEL-001

Cada run declara `brier_definition: "home_binary"`. El gate compara
`brier_oof`/`brier_raw` (binario home, lo que producción ejecuta en home/away)
contra el baseline y el modelo activo. Las otras tres métricas del gate
(logloss, RPS, ECE) sí están en la escala del panel 1X2 y se identifican por su
propio nombre: el campo `brier_definition` etiqueta **solo** el Brier.

### `reports/train_folds_*.json` — evidencia fold-a-fold

El artefacto mezcla las dos escalas a propósito:

- `folds[].brier_oof` → `1x2_over_3` (calculado en `train_clean` sobre las tres
  probabilidades del Dixon-Coles).
- `overall.brier_raw` y `overall.brier_cal` → `home_binary` (los mismos
  `cv_scores` que usa el gate).

Por eso el payload declara el mapa completo:

```json
"brier_definitions": {
  "brier_oof": "1x2_over_3",
  "brier_raw": "home_binary",
  "brier_cal": "home_binary"
},
"brier_definition_primary": "1x2_over_3"
```

Ejemplo de por qué importa: en `train_folds_laliga.json`,
`overall.brier_raw = 0,22113` (home binario), pero la media de folds es
`0,20013` y el OOF recalculado `0,19997` (ambos 1X2/3). No es un bug de
fórmula: son escalas distintas y antes no estaban etiquetadas.

### `reports/model_benchmark.json` — modelo vs mercado

El payload y cada fila de liga declaran `brier_definition: "1x2_over_3"`.
`brier_model` y `brier_market` son Brier 1X2/3, así que el `delta` también.
Nota: si un meta no trae `brier_vs_market`, `build_model_benchmark` cae a
`cv_scores.brier_cal` (home binario); ese caso no ocurre en el artefacto actual
y no se produjo al migrar.

## Por qué el gate sigue con `home_binary`

P0-BRIER solo etiqueta; no unifica la métrica. Cambiar la escala del gate
obligaría a recalibrar todas sus tolerancias y a comparar contra baselines
congelados con otra escala, lo que sí alteraría el comportamiento de
`make train`. La decisión es explícita: **el gate mantiene `home_binary`** y lo
declara; el benchmark mantiene `1x2_over_3` y lo declara. Cualquier comparación
entre artefactos exige convertir de escala, no leer el número en bruto.

## Migración y validación

`tools/annotate_brier_definition.py` añade los metadatos que falten en
artefactos ya generados. Es idempotente, no usa red y no toca valores:

```bash
uv run python tools/annotate_brier_definition.py           # anota
uv run python tools/annotate_brier_definition.py --check   # valida el esquema
```

`tests/test_brier_definition.py` comprueba que los tres productores declaran su
escala, que la migración es idempotente y que el esquema falla nombrando el
artefacto y el campo que falta.
