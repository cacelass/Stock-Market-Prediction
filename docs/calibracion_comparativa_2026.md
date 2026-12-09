# Comparativa de calibración 1X2 — Platt, beta, vector scaling y Dirichlet (2026-11)

## Qué se probó y por qué

La literatura reciente sobre calibración de fútbol 1X2 señala que:

- **Kull et al. (2017)**, *Beta calibration*: la familia beta (3 parámetros,
  incluye la identidad) supera a Platt cuando el score es asimétrico, como el
  de un modelo de goles.
- **Kull et al. (2019)**, *Dirichlet calibration*: la versión nativa multiclase
  es `softmax(W·log p + b)`; su variante diagonal (*vector scaling*, 6
  parámetros) es la más estable y evita renormalizar.
- **Disertación 2026** (post-hoc calibration en fútbol 1X2): vector scaling
  queda por delante de Platt (Δlog-loss ≈ −0.0002) y de Dirichlet completo
  (≈ −0.0002/−0.0008), pero las diferencias son pequeñas y no siempre
  significativas. Isotónica es la que más degrada. ECE no ordena igual que
  las scoring rules propias.

Se implementó `VectorScalingCalibrator` y se comparó walk-forward por
temporada (8 ligas, train = temporadas anteriores) contra la calibración
actual (Platt one-vs-rest + normalizar).

## Resultado pooled (OOS, 8 ligas)

| Método | Brier | LogLoss | RPS | ECE |
|---|---:|---:|---:|---:|
| raw | 0.606924 | 1.014039 | 0.207100 | 0.063078 |
| **Platt** | **0.603196** | **1.008149** | 0.205346 | 0.054788 |
| beta | 0.603290 | 1.008451 | 0.205379 | 0.053839 |
| vector scaling | 0.603235 | 1.008242 | **0.205342** | 0.054504 |
| Dirichlet (L2) | 0.603511 | 1.008743 | 0.205484 | 0.053174 |

Δ frente a Platt:

| Método | ΔBrier | ΔLogLoss | ΔRPS | ΔECE |
|---|---:|---:|---:|---:|
| vector | +0.000040 | +0.000093 | −0.000004 | −0.000284 |
| beta | +0.000094 | +0.000303 | +0.000033 | −0.000949 |
| Dirichlet | +0.000315 | +0.000594 | +0.000138 | −0.001614 |

## Decisión

**No se conecta ninguno.** Platt sigue siendo el mejor en las scoring rules
propias (Brier y log-loss) y las diferencias son de 1e-4, dentro del ruido.
Vector scaling gana RPS por 4e-6 y ECE por 3e-4, pero el ECE no es una
scoring rule propia (la propia literatura 2026 muestra que ordena al revés
que log-loss/Brier). Cambiar la calibración por una diferencia que no supera
el ruido sería actuar sobre el ranking equivocado.

Tampoco se conecta una **selección por liga**: elegir el método con mejor
log-loss de las 2 temporadas previas y aplicarlo a la siguiente empeora
frente a "siempre Platt" (ΔLogLoss +0.00043, ΔBrier +0.00018, n=27.043).

`VectorScalingCalibrator` queda en `calibrate.py` como implementación
disponible y testeada, pero fuera del camino de producción.

## Corrección por comparaciones múltiples en segmentos

Independiente de la calibración, el audit evalúa ~6 segmentos de cuota por
liga y usaba un IC95 por segmento sin corregir. Se añadió
`apply_segment_bh()`:

- bootstrap **por bloques** (10 partidos) en cada segmento, no i.i.d.;
- p-valor bootstrap de dos colas y ajuste **Benjamini-Hochberg** con
  `edgebet.stats.multiple_testing`;
- campos nuevos: `pvalue_bootstrap`, `pvalue_bootstrap_bh`,
  `model_beats_market_significant_bh`, `market_beats_model_significant_bh`;
- `segment_model_wins_significant` del meta usa ahora el veredicto BH.

Impacto actual: ningún segmento tiene victoria significativa del modelo, así
que no cambia conclusiones; sí evita que en el futuro se declare un segmento
"significativo" entre 6 pruebas. En Serie A los segmentos [1.0,1.3) y
[2.5,3.5) sí tienen **victoria significativa del mercado** (p_bh=0.006), que
antes no se distinguía de una diferencia no concluyente.

## Reproducir

```bash
uv run python experiments/vector_scaling_exp.py
# → reports/vector_scaling_exp.txt / .json
```

## Referencias

- Kull, Silva Filho & Flach (2017), *Beta calibration*, AISTATS.
- Kull et al. (2019), *Beyond temperature scaling: Dirichlet calibration*, NeurIPS.
- Dissertação 2026, *Post-Hoc Calibration Methods for ML Forecasts of Football Outcomes* (U. Porto).
- arXiv 2601.19944 (2026), *Classifier Calibration at Scale*.
