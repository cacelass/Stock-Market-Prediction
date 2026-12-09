# Tests de pronóstico: DM, Reality Check y MCS

Implementación en `edgebet/stats/forecast_tests.py`, experimento en
`experiments/forecast_tests_exp.py`.

## Qué responden

| Test | Pregunta | Uso en Edgebet |
|---|---|---|
| **Diebold-Mariano (1995)** | ¿Dos pronósticos tienen la misma precisión esperada? | Comparar modelo vs mercado, calibrador A vs B, con pérdida por partido |
| **Reality Check (White, 2000)** | Tras buscar entre muchos modelos, ¿el mejor bate al benchmark o es data snooping? | Validar grids de calibradores/pesos |
| **Model Confidence Set (2011)** | ¿Qué conjunto contiene al mejor con 90 % de confianza? | Evitar elegir por una diferencia de 1e-4 |

Todos usan **pérdidas por observación** (Brier/log-loss) y **bootstrap por
bloques** (20 partidos) para respetar la dependencia temporal.

## Resultado (30.499 partidos OOS, 11 temporadas, 8 ligas)

### Brier

| Modelo | ΔBrier vs mercado | DM p |
|---|---:|---:|
| raw | +0.00976 | <0.0001 |
| Platt | +0.00593 | <0.0001 |
| beta | +0.00608 | <0.0001 |
| vector | +0.00594 | <0.0001 |
| Dirichlet | +0.00627 | <0.0001 |

- **Reality Check** (modelos vs mercado): p = 1.0000 → ningún modelo bate al
  mercado.
- **MCS 90 %**: incluye **solo `market`**; elimina raw, Dirichlet, beta, vector
  y Platt.
- **MCS de calibradores**: incluye los cuatro. El Brier **no distingue** entre
  Platt/beta/vector/Dirichlet.

### Log-loss

- DM: todos los modelos pierden contra el mercado (Δ +0.009 a +0.015,
  p<0.0001).
- MCS 90 %: solo `market`.
- MCS de calibradores: **Platt y vector**; beta y Dirichlet quedan fuera.

## Lectura

1. **El mercado es el único modelo en el MCS.** No es una opinión: con 30k
   partidos, cualquier modelo queda fuera del conjunto de confianza al 90 %.
2. **Entre calibradores no hay diferencia práctica en Brier**; en log-loss
   Platt/vector son indistinguibles. Cambiar la calibración por 1e-4 no está
   justificado por los datos.
3. **DM y RC confirman** lo que ya medíamos con bootstrap, pero con un marco
   estándar y corrección por búsqueda.
4. El MCS es la herramienta correcta para el siguiente paso: si en el futuro
   un modelo entra en el MCS junto al mercado, ahí hay una señal que merece
   un ticket; mientras no entre, no.

## Reproducir

```bash
uv run python experiments/forecast_tests_exp.py
# → reports/forecast_tests_exp.{txt,json}
```

## Limitaciones

- El bloque de 20 partidos es una aproximación; la dependencia real es por
  jornada/temporada. Se puede subir el bloque y comprobar sensibilidad.
- El mercado usado es el cierre Shin; no incluye comisión ni disponibilidad.
- El MCS se calcula sobre las mismas predicciones walk-forward; no corrige
  el sesgo de selección del feature engineering previo.

## Descomposición de Murphy (paper 59)

`edgebet.models.benchmark_metrics.brier_decomposition` descompone el Brier
multiclase por clase en `reliability − resolution + uncertainty`.

Ojo: la identidad exacta es para el forecast **binned** (probabilidad constante
por bin); el Brier con las probs individuales no coincide porque la
descomposición ignora la varianza intra-bin. Se reportan `brier` (exacto) y
`brier_binned` (el que cumple la identidad).

Uso: diagnóstico de si el modelo falla por mala calibración (reliability alta)
o por falta de resolución (resolution baja). No es una métrica para seleccionar
modelos; para eso están Brier/log-loss/RPS y el MCS.
