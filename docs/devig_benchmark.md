---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - devig
  - mercado
---

# Benchmark de devig (MARKET-007)

> [!info] Resultado
> Las diferencias entre los métodos válidos son **≤0,0013 de Brier**. No hay
> evidencia para cambiar el devig de producción. Shin real mejora a
> proportional en 0,0008; `power` es el mejor Brier y `oo_epc` el mejor ECE.
> La variante `log` no es competitiva (Brier 0,84): se descarta. Se corrigió
> un bug real: `multiplicative`/`power` normalizaban toda la matriz 2D.

## Métodos comparados

`edgebet/betting/devig_benchmark.py --leagues laliga`:

| Método | Brier test | ECE test |
|---|---:|---:|
| `proportional` (1/o normalizado) | 0,56015 | 0,0846 |
| `shin` real (bisección) | 0,55932 | 0,0825 |
| `power` (corregido) | **0,55885** | 0,0874 |
| `oo_epc` | 0,55913 | **0,0789** |
| `probs` (proyección euclídea) | 0,55906 | 0,0833 |
| `multiplicative` (corregido) | 0,56015 | 0,0846 |
| `log` (variante `log(o)/Σlog(o)`) | 0,84143 | 0,2518 — **descartado** |

Antes de la corrección, `multiplicative` daba 0,99551 y `power` 0,99104: la
normalización era global (`x_inv.sum()` sobre toda la matriz) y las
probabilidades de cada partido sumaban ~1/n. El benchmark estaba midiendo un
bug, no un método.

## Corrección

`edgebet/betting/odds_conversion.py`:

- `convert_odds_to_probabilities(odds_2d, method="multiplicative")` aplica
  `multiplicative_convert` **fila a fila**.
- Ídem para `power`.
- Tests nuevos en `tests/test_odds_conversion.py` (cada fila suma 1 y coincide
  con la llamada 1D).

## Overround y CLV

`experiments/overround_by_market.py` mide el overround por mercado con B365
(histórico LaLiga):

| Mercado | Casa | n | Overround medio |
|---|---|---:|---:|
| 1X2 | B365 | 5.759 | 5,60 % |
| O/U 2.5 | B365 | 2.719 | 5,13 % |
| O/U 2.5 | Max | 2.719 | **1,58 %** |
| O/U 2.5 | Avg | 2.719 | 5,36 % |
| Asian Handicap | B365 | 2.708 | **2,93 %** |
| Asian Handicap | Max | 2.719 | **1,17 %** |
| Asian Handicap | Avg | 2.719 | 4,24 % |

El margen por casa está en `docs/bookmaker_margins.md` (`Max` ~0,5 %,
Pinnacle ~2,5 %, B365 4,3–7,0 % (9,33 % es BW LaLiga2)). El benchmark no mide CLV: no hay
apertura/cierre por mercado en el dataset; para elegir devig se usa Brier/ECE.

## Decisión

- No se cambia el devig de producción: la diferencia es ruido.
- Se documenta que `power` es marginalmente mejor en Brier y peor en ECE; no
  justifica un cambio.
- El benchmark queda reproducible y ya no reporta métodos rotos.

## Enlaces

- `edgebet/betting/devig_benchmark.py`
- `reports/devig_benchmark.json`
- Ticket `MARKET-007`
