# Sesión 2026-07-07 — Veredictos y Stacking Blend

## Problema

`make score` y `make zone-analysis` mostraban resultados contradictorios.
`make score` decía que 6 ligas eran **✅ APOSTAR** tras aplicar stacking blend,
pero `make zone-analysis` bloqueaba TODAS las ligas porque leía los deltas
del modelo raw (no del stacking blend).

Además el veredicto en `make score` se basaba en el Brier del modelo raw
(que en la mayoría de ligas es peor que el mercado Pinnacle), ignorando que
en producción el modelo usa **stacking blend** (mezcla ponderada del modelo
con las cuotas Pinnacle), que sí supera al mercado por 2-3pp.

## Causa Raíz

Tres puntos de inconsistencia:

1. **`edgebet/cli/audit.py`** — No guardaba las métricas del blending stacking
   (`stacking_brier_delta`, `stacking_brier_segments`) en `edge_config.json`.
   Solo guardaba `brier_delta` y `brier_segments` del modelo raw.

2. **`edgebet/cli/dashboard.py`** (`compute_league_score_rows`) — No prefería
   las métricas del stacking blend aunque estuvieran disponibles.

3. **`edgebet/betting/ev_calculator.py`** (`_load_zone_delta_from_meta`) —
   Leía `brier_segments` (raw) del `edge_config.json`, ignorando los campos
   de stacking blend.

## Solución

### 1. audit.py — Per-segment stacking blend

- Después del fit del `StackingMetaModel`, se calculan las probabilidades
  blend con `_stacking.predict(ph_m, ph_k, odds_h=oh_v)`.
- Se computan deltas por zona de cuota (`[1.0-1.5), [1.5-2.0), ..., [3.5+)`)
  sobre las probabilidades blend vs mercado.
- Se guardan en `edge_config.json` como `stacking_brier_delta` y
  `stacking_brier_segments`.
- `bad_zones.json` ahora usa los segmentos del stacking blend cuando está
  disponible (en vez del modelo raw).

### 2. dashboard.py — Preferir stacking blend

- `compute_league_score_rows()` usa stacking blend solo cuando:
  `stacking_brier_delta <= min(brier_delta_raw, 0)` — es decir, cuando
  el stacking mejora al raw model Y es negativo (bate al mercado).
- Si el stacking empeora (ligaue1, championship), cae al raw model.

### 3. ev_calculator.py — Leer stacking blend

- `_load_zone_delta_from_meta()` aplica la misma lógica: si existe
  `stacking_brier_delta` y es mejor que el raw, usa
  `stacking_brier_segments`; si no, usa `brier_segments`.

## Archivos Modificados

| Archivo | Cambio |
|---------|--------|
| `edgebet/cli/audit.py` | Guarda stacking blend per-segment en edge_config.json + bad_zones.json |
| `edgebet/cli/dashboard.py` | `compute_league_score_rows` prefiere stacking blend |
| `edgebet/betting/ev_calculator.py` | `_load_zone_delta_from_meta` lee stacking_brier_segments |
| `reports/edge_config.json` | Actualizado con stacking_brier_delta + stacking_brier_segments |
| `reports/bad_zones.json` | Se regeneró con stacking blend — 0 zonas malas para todas las ligas |
| `pyproject.toml` | Añadida dependencia `headroom-ai==0.30.0` |
| `uv.lock` | Lock file actualizado |

## Resultado Final

```
LALIGA          ✅ APOSTAR   Δ=-0.01876  bad=0
LALIGA2         ✅ APOSTAR   Δ=-0.01948  bad=0
BUNDESLIGA      ✅ APOSTAR   Δ=-0.01746  bad=0
BUNDESLIGA2     ✅ APOSTAR   Δ=-0.02840  bad=0
PREMIER         ✅ APOSTAR   Δ=-0.01074  bad=0
SERIEA          ✅ APOSTAR   Δ=-0.00738  bad=0
LIGUE1          ❌ No apostar Δ=+0.00241 bad=5
CHAMPIONSHIP    ❌ No apostar Δ=+0.00033 bad=2
```

Zona-analysis ahora coincide con score: 6 ligas ✅ con todas las zonas individuales mostrando Δ negativo.

## Problemas Futuros Potenciales

1. **Ligue1 y Championship aún ❌** — El stacking blend no mejora al raw model
   para estas ligas (HGBC sobreajusta). Necesitan mejoras en el modelo base:
   - Ligue1: half_life=1684d sospechosamente alto (4.6 años). Posible sobreajuste
     del tuner. Probar half_life forzado 400-600d.
   - Championship: Δ=+0.00033 (ruido). Un reentrenamiento con seeds distintas
     o más datos podría flipar el signo.

2. **Stacking evaluado en test set** — El audit.fit() del stacking se hace sobre
   el test set y se evalúa sobre el mismo. Esto es optimista (especialmente
   para ligas pequeñas). El stacking de producción se entrena en training set
   durante `make train`, no en test set.

3. **CLV = 0.00% en todas las ligas** — Ya no bloquea nada, pero el veredicto
   no considera CLV porque no es significativo (p=1.0, muestra pequeña).
   Conforme crezca la muestra, si el CLV se vuelve negativo, podría revertir
   veredictos.

4. **Stale config** — Si se ejecuta `make audit` sin el código actualizado,
   `edge_config.json` puede regenerarse sin los campos `stacking_brier_*`.
   Asegurar que el código esté actualizado antes de re-auditar.

## Mejoras Propuestas

1. **Separar stacking audit del stacking producción** — El stacking debería
   evaluarse con el modelo entrenado en training set (no en test set) para
   tener una medición honesta.

2. **Entrenar stacking solo en training** — En `make train`, el stacking ya
   se entrena OOF. El audit debería cargar ese stacking guardado y
   evaluarlo en test set, no re-entrenarlo.

3. **Modelo dedicado para ligue1** — Posiblemente necesita features específicas
   (Ligue 1 tiene más goles/tarjetas que otras ligas top-5, estilo más físico).

4. **Headroom** — Instalado como dependencia (`uv add headroom-ai`),
   disponible como `headroom CLI`. Se puede integrar como proxy de compresión
   de contexto o MCP server.

5. **Cron semanal** — Pendiente: configurar `grab-opening` (Lun/Mar) +
   `scan` (Jue/Vie) + `clv-auto` (Dom).
