---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - sizing
  - kelly
  - backtest
---

# Grid de sizing: fracción Kelly × suelo (SIZING-003)

> [!danger] Hallazgo
> El suelo de 0,5 % aplicado a **todas** las señales +EV destruye el retorno en
> el backtest: LaLiga2 pasa de +8,1 % a **−76,8 %** y Premier de +24,3 % a
> **−37,7 %**. El suelo convierte un "no bet" en un ticket mínimo y sobreapuesta
> las señales débiles. No se activa el suelo 1X2 por defecto; el suelo AH debe
> revisarse.

## Metodología

`experiments/sizing_grid.py`: backtest conservador sobre predicciones OOF y
**cuotas de cierre**, sin filtro de zonas (`apply_oos_filter=False`), 1.000 €
iniciales. Grid: `kelly_frac ∈ {0,08; 0,12; 0,25}` × `MIN_STAKE_PCT ∈ {0;
0,001; 0,005}`. 4 ligas × 9 celdas. Salida completa:
`reports/sizing_grid.json`.

## Resultados (ROI % / drawdown %)

### LaLiga2

| Fracción | Suelo 0 | Suelo 0,1 % | Suelo 0,5 % |
|---|---:|---:|---:|
| 0,08 | +8,12 / 17,1 | −4,60 / 21,8 | **−76,80 / 77,2** |
| 0,12 | +10,78 / 25,0 | +3,62 / 27,7 | **−73,52 / 74,4** |
| 0,25 | +9,72 / 48,5 | +6,60 / 49,7 | **−63,99 / 70,5** |

### Premier

| Fracción | Suelo 0 | Suelo 0,1 % | Suelo 0,5 % |
|---|---:|---:|---:|
| 0,08 | +17,32 / 24,8 | +7,89 / 24,6 | **−38,28 / 65,0** |
| 0,12 | +24,33 / 35,1 | +16,93 / 34,6 | **−37,74 / 65,6** |
| 0,25 | +23,22 / 61,1 | +19,27 / 61,0 | **−30,82 / 70,0** |

### Bundesliga

| Fracción | Suelo 0 | Suelo 0,1 % | Suelo 0,5 % |
|---|---:|---:|---:|
| 0,08 | −3,74 / 19,7 | +0,50 / 19,7 | +6,68 / 35,5 |
| 0,12 | −8,93 / 29,9 | −6,12 / 28,3 | +0,19 / 40,7 |
| 0,25 | −42,02 / 60,9 | −41,70 / 60,6 | −32,16 / 55,5 |

## Lectura

1. **El suelo del 0,5 % es el peor parámetro del grid** en LaLiga2 y Premier:
   fuerza 4.000 tickets mínimos sobre un modelo sin edge y amplifica la
   pérdida. En Bundesliga no es tan malo porque el modelo pierde menos, no
   porque el suelo aporte.
2. **El suelo del 0,1 %** es un compromiso: reduce el daño frente al 0,5 %,
   pero sigue sin superar al suelo 0 en LaLiga2/Premier.
3. **La fracción 0,25** aumenta el drawdown (hasta 60 %) sin mejorar el retorno
   de forma consistente; 0,12 es un punto medio razonable.
4. **No se conecta nada**: el backtest usa cuotas de cierre y no mide CLV; la
   decisión de suelo debe validarse con CLV y ejecución real.

## Recomendación

- No activar `EDGEBET_1X2_FLOOR=1`.
- Revisar el suelo AH: si el modelo no tiene edge, el suelo solo asegura
  pérdidas más rápidas.
- Si se quiere un ticket mínimo, que sea en euros y solo para señales con edge
  por encima de un umbral, no para todas.
- Medir CLV antes de cambiar producción.

## Enlaces

- `experiments/sizing_grid.py` · `reports/sizing_grid.json`
- `docs/combinadas_2026.md` · `.vvault/08_ARQUITECTURA/sizing.md`
- Ticket `SIZING-003`

## CVaR95, block bootstrap y PBO

**Impacto: no aplica** — es un grid de diagnóstico; no se conecta ninguna
configuración. El drawdown del JSON está en negativo; la tabla muestra el
valor absoluto.

`reports/sizing_grid.json` incluye ahora `cvar95_return_pct`, `roi_ci95_block`
(block bootstrap por jornada, 1.000 remuestreos) y `_pbo` por liga (CSCV, 8
bloques, 9 configuraciones).

| Liga | PBO | ROI block CI95 (kelly 0,08 / suelo 0) |
|---|---:|---|
| LaLiga | 14,3 % | [−10,96, +3,02] |
| LaLiga2 | 0,0 % | [−4,95, +8,42] |
| Bundesliga | 28,6 % | [−9,38, +8,60] |
| Premier | 0,0 % | [−4,21, +8,75] |

CVaR95 de retorno por apuesta: **−100 %** en todas las celdas (la cola es una
pérdida completa); para euros usar `cvar95_pnl` (incluido en el JSON). El PBO bajo en LaLiga2/Premier
no cambia la conclusión: el suelo del 0,5 % sigue destruyendo ROI.
