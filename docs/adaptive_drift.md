# Umbrales de drift adaptativos (ISSUE-030)

## Problema

Los umbrales fijos no distinguen una ventana de 100 partidos de una de 2.000.
Un ΔBrier de 0.005 con n=100 es indistinguible del ruido; con n=2.000 es una
señal. Los umbrales por liga de `drift.py` (0.003–0.010) y el 0.02 fijo de
`model_monitor.py` ignoraban esa dependencia y producían falsos positivos.

## Regla

```
Δ_umbral(n) = max(Δ_práctico, z · σ / √n)
```

- `Δ_práctico`: suelo de política (umbral por liga en `drift.py`, 0.02 en
  `model_monitor.py`). No se baja aunque n sea enorme: significativo no es lo
  mismo que relevante.
- `σ`: desviación típica **por partido** de la métrica en el baseline.
- `z`: errores estándar. Default `z=1`.

Implementado en `edgebet/monitoring/adaptive.py` y cableado en:
- `drift.py` (`check(..., n_new=, brier_std=)`; `audit.py` pasa `n` y `σ`).
- `model_monitor.py` (`set_baseline(metrics, probs, outcomes)` calcula `σ`;
  con `adaptive=False` o sin `outcomes` se conserva el umbral fijo).

## Elección de z — validación histórica

`experiments/adaptive_drift_exp.py`: 8 ligas, 19 temporadas, walk-forward.
Ground truth práctico: degradación material si Δ ≥ 0.01 (Brier binario).
Falso positivo = alerta con Δ < 0.01.

| z | Alertas | FP | FP rate | TP | Recall | ¿Premier 2026? |
|---:|---:|---:|---:|---:|---:|---|
| 0.50 | 17 | 7 | 41.2 % | 10 | 100 % | sí |
| 0.84 | 13 | 3 | 23.1 % | 10 | 100 % | sí |
| **1.00** | **13** | **3** | **23.1 %** | **10** | **100 %** | **sí** |
| 1.28 | 10 | 3 | 30.0 % | 7 | 70 % | no |
| 1.64 | 7 | 3 | 42.9 % | 4 | 40 % | no |
| 2.00 | 3 | 0 | 0.0 % | 3 | 30 % | no |

`z=2` (95 %) elimina los falsos positivos pero **pierde el drift real de
Premier 2026** (n=100, Δ=+0.0178, σ=0.170). `z=1` reduce los falsos positivos
del 47.4 % al 23.1 % manteniendo recall 100 % y la alerta de Premier 2026
(umbral 0.0170).

En la escala multiclase del `model_monitor`, con `z=1` el umbral adaptativo no
cambia las alertas históricas (10/10, 0 FP): el suelo de 0.02 ya domina.

## Por qué no se usa un p-valor

El test de una cola con z=1.96 sería el "estándar", pero el objetivo del
monitor no es publicar un hallazgo: es no dejar pasar una degradación
operativa. La regla de 1 error estándar es la misma que usa la selección de
modelos por CV (1-SE rule): prioriza no perder señal y acepta más alertas que
luego se revisan. El coste de un falso positivo es una revisión; el de un
falso negativo es seguir apostando con un modelo degradado.

## Estado

- `model_monitor.adaptive=True` por defecto; sin `outcomes` cae al fijo.
- `drift.py` sin `n_new`/`brier_std` mantiene el comportamiento histórico.
- Tests: `tests/test_adaptive_thresholds.py` (11) + suite de drift/monitor.
