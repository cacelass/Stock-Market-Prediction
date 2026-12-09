# Calibrador por liga con validación anidada (CAL-006)

> [!danger] Decisión
> **No se conecta ningún calibrador por liga.** Con selección anidada real
> (elegir el calibrador en un split interno del train y evaluarlo en el test
> outer), el procedimiento **no supera el umbral de 0,001 en ninguna liga**:
> el mejor caso es Bundesliga con −0,000431 Brier (4/6 folds). El −0,001454
> que aparecía con selección sobre el test era sesgo de selección.

## Metodología

`experiments/calibrator_nested.py` sobre OOF de 8 ligas. Walk-forward
expansivo: primer train 40 %, bloques de test del 10 % (6 folds). Por fold:

1. **Selección interna**: se parte el train outer en inner-train (80 %) e
   inner-val (20 %, temporal); se ajustan temperature/vector/isotonic/Platt/
   beta/raw y se elige el de menor Brier en inner-val.
2. **Reajuste**: el elegido se reajusta en todo el train outer.
3. **Evaluación**: se mide en el test outer (que la selección nunca vio) y se
   compara con la calibración de producción (`prob_*_cal`).

El "mejor método sobre el test" se reporta solo como diagnóstico sesgado.

## Resultados (procedimiento anidado vs producción)

| Liga | Anidado (Brier) | Producción | Δ Brier | Folds ganados | Decisión |
|---|---:|---:|---:|---:|---|
| LaLiga | 0,579420 | 0,579004 | +0,000416 | 2/6 | No conectar |
| LaLiga2 | 0,626119 | 0,625231 | +0,000888 | 2/6 | No conectar |
| Bundesliga | 0,583070 | 0,583501 | **−0,000431** | 4/6 | No conectar |
| Bundesliga2 | 0,630783 | 0,630231 | +0,000552 | 2/6 | No conectar |
| Premier | 0,575956 | 0,575788 | +0,000168 | 3/6 | No conectar |
| Championship | 0,625005 | 0,624610 | +0,000395 | 3/6 | No conectar |
| Ligue1 | 0,594272 | 0,594686 | **−0,000414** | 4/6 | No conectar |
| Serie A | 0,573332 | 0,572848 | +0,000484 | 1/6 | No conectar |

## Lectura

- **El sesgo de selección importaba**: en el primer intento (elegir el método
  mirando el test outer) Bundesliga temperature daba −0,001454. Con selección
  interna, la ventaja desaparece (−0,000431) y solo gana 4/6 folds.
- **Ninguna liga cruza el umbral** de 0,001 con el procedimiento honesto.
- La calibración de producción ya está cerca del óptimo por liga; cambiar de
  calibrador añade una ruta de producción sin mejora demostrable.

## Decisión

- Mantener la calibración de producción actual.
- No conectar temperature/vector/isotonic/Platt/beta por liga.
- Si se re-entrena el modelo, repetir este script y exigir: (a) Δ Brier
  < −0,001, (b) mejora en ≥5/6 folds, (c) mismo signo en log-loss.
- `crosses_threshold` en el JSON es solo diagnóstico; la decisión es
  `decision` y hoy es "no conectar" en las 8 ligas.

## Enlaces

- `experiments/calibrator_nested.py` · `reports/calibrator_nested.json`
- `experiments/calibration_zoo_exp.py` (comparación 60/40 previa)
- `docs/knowledge/ml/validacion.md` (nested CV)
- Ticket `CAL-006`
