---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - bookmakers
  - margen
  - ejecucion
---

# Margen y CLV por casa (MARKET-008)

> [!info] Resultado
> El coste de ejecución varía entre **~0,5 % y ~9,3 %** según la casa y la liga (las ligas pequeñas tienen márgenes más altos). La mejor
> cuota entre casas (`Max`) es la más barata, pero no es una casa a la que se
> pueda apostar siempre. Pinnacle ronda el 2,5 %; B365, BW y WH, el 4–6 %.
> El CLV por casa es pequeño y ruidoso: no hay una casa que gane de forma
> estable en todas las ligas.

## Metodología

`experiments/bookmaker_margins.py` sobre `data/raw/<liga>_*_fdco.csv`:

- Margen = `sum(1/cuota) − 1` por partido y casa.
- CLV = `cuota_apertura / cuota_cierre − 1` (positivo = la apertura era mejor).
- Solo 1X2; no hay cuotas de córners/props en la fuente.

## Márgenes (media por liga)

| Casa | LaLiga | Premier | Serie A | Nota |
|---|---:|---:|---:|---|
| `Max` (mejor de todas) | ~0,6 % | ~0,5 % | ~0,6 % | No es una casa única |
| `PS` (Pinnacle) | ~2,6 % | ~2,5 % | ~2,6 % | Referencia sharp |
| `1XB` | ~1,5 % | ~2,6 % | ~1,5 % | Cobertura baja |
| `B365` | ~5,6 % | ~4,3 % | ~5,6 % | Casa minorista |
| `BW` | ~5,8 % | ~5,7 % | ~5,8 % | — |
| `WH` | ~6,0 % | ~5,9 % | ~6,0 % | — |

## CLV por casa

| Casa | Rango observado | Lectura |
|---|---:|---|
| `Max` | −1,20 % a −0,64 % | El máximo de cierre suele superar al de apertura |
| `PS` | −0,33 % a −0,02 % | Cierre muy efficiente |
| `B365` | −0,02 % a +0,49 % | Apertura algo mejor que cierre |
| `1XB` | −1,67 % a +2,04 % | n bajo; no concluyente |
| `BW` | −0,11 % a +0,39 % | Ruido |
| `WH` | −0,34 % a +0,13 % | Ruido |
| `Avg` | −0,33 % a +0,07 % | Ruido |

## Coste y ejecución

- Los bookmakers no cobran comisión; su coste es el margen ya incluido.
- `betting/execution.py` modela comisiones de exchange (2–5 %).
- Límites, liquidez y aceptación por cuenta no están en los datos: **UNKNOWN**.
- No se asume que la mejor cuota (`Max`) sea ejecutable en tamaño.

## Lectura

1. **El margen es el coste que el modelo debe superar**: con B365 al 5,6 %, un
   edge del 3 % sigue siendo negativo. Con Pinnacle al 2,6 %, el listón baja.
2. **La mejor cuota entre casas no es ejecutable siempre**: `Max` es un
   agregado; requiere cuenta y límites en cada casa.
3. **El CLV por casa no muestra un ganador estable**: las diferencias son
   pequeñas y cambian por liga. No se usa para elegir casa.
4. **No se conecta nada**: es un análisis de coste, no una señal.

## Enlaces

- `experiments/bookmaker_margins.py` · `reports/bookmaker_margins.json`
- `edgebet/betting/execution.py` · `docs/research/betting_methods_100/contrato_datos.md`
- Ticket `MARKET-008`

## Validación con `bookmaker_long`

`experiments/bookmaker_margins.py` construye además el formato largo con
`edgebet/data/bookmaker_long.py` (DATA-LONG-001): **137.709 filas** en LaLiga.
Los márgenes coinciden con el cálculo wide:

| Casa | Wide | Long |
|---|---:|---:|
| `B365` | 5,60 % | 5,60 % |
| `B365` cierre | — | 5,56 % |
| `PS` | 2,58 % | 2,58 % |
| `PS` cierre | — | 2,45 % |
| `Max` | 0,63 % | 0,63 % |

Limitación: el CLV por **mercado** no es medible con este dataset (solo 1X2);
el CLV por casa que se reporta es 1X2. Para mercados hace falta un feed con
apertura/cierre por mercado.
