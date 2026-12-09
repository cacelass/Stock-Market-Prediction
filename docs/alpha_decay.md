---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - alpha_decay
  - ejecucion
  - mercado
---

# Alpha decay (ALPHA-001)

> [!success] Estado 2026-11-19
> Verificado: 12 tests de alpha decay en verde (`tests/test_alpha_decay.py` 4,
> `tests/test_issue_alpha_decay.py` 8). Decisión: módulo listo, experimento
> documentado, **no conectado**. Cierre en `docs/ideas_investigacion.md`.

> [!info] Qué mide
> `alpha(t) = EV_modelo(t) − EV_mercado(t)`. Si el mercado incorpora la
> información, alpha decrece con el tiempo. El módulo ajusta
> `alpha(t) = alpha0 · exp(−λ·t)` y calcula la vida media.

## Módulo

`edgebet/monitoring/alpha_decay.py`:

- `AlphaPoint(t_hours, ev_model, ev_market)`.
- `fit_exponential_decay(points)` → `alpha0`, `lam`, `half_life_hours`, `r2`.
- `alpha_at(fit, t)` y `half_life(points)`.
- Requiere ≥3 puntos con alpha > 0; si no, devuelve `None` en vez de inventar.

Tests: `tests/test_alpha_decay.py` (4), incluida una exponencial sintética con
vida media 24 h recuperada con error <1e-6.

## Lo que se puede medir hoy

No hay snapshots sincronizados a 24/12/6/1 h; solo apertura y cierre. Test de
dos puntos (`experiments/alpha_decay.py`), eligiendo el resultado con mayor EV
de apertura:

| Liga | n | EV apertura | EV cierre | Δ | % que decae |
|---|---:|---:|---:|---:|---:|
| LaLiga | 4.329 | 19,99 % | 20,36 % | +0,37 pp | 50,6 % |
| LaLiga2 | 5.214 | 7,99 % | 7,64 % | −0,36 pp | 51,9 % |
| Bundesliga | 3.550 | 22,76 % | 23,15 % | +0,40 pp | 49,3 % |
| Premier | 4.263 | 16,78 % | 17,00 % | +0,22 pp | 50,2 % |

## Lectura

1. **No se observa decaimiento**: el EV de la selección no baja de apertura a
   cierre; en 3/4 ligas sube ligeramente. Pero el EV es ~20 %, lo que delata
   sobreconfianza/selección del máximo, no un edge real.
2. **Dos puntos no estiman λ**: sin timestamps, la vida media es desconocida.
3. **El módulo está listo** para cuando haya snapshots 24/12/6/1 h; entonces se
   ajusta la exponencial y se mide la velocidad real.
4. **No se conecta**: no hay evidencia de decaimiento ni de edge.

## Siguiente paso

- Guardar `odds_timestamp` y snapshots por hora en el pipeline (requiere
  proveedor con historial intraday).
- Con ≥4 puntos por señal, ajustar λ y comparar por liga/mercado.
- Si alpha decae rápido, la ventana de ejecución es corta y el valor está en
  la latencia; si no decae, el edge es dudoso.

## Enlaces

- `edgebet/monitoring/alpha_decay.py` · `tests/test_alpha_decay.py`
- `experiments/alpha_decay.py` · `reports/alpha_decay.json`
- Ticket `ALPHA-001`
