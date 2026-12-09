# EDGEBET — EXPERIMENTAL HARNESS SPECIFICATION

Fecha: 04/12/2026
Estado: NOT_VALIDATED | PAPER | 0 EUR

## 1. Visión

Sistema automatizado que evalúa cualquier modificación del modelo
y decide si merece incorporarse a producción.

## 2. Componentes

### 2.1 Baseline inmutable
- Dataset hash congelado (frozen_dataset.py)
- Splits hash congelado (frozen_splits.py)
- Configuración baseline (reproducibility.py)
- Semillas registradas
- Predicciones OOF/OOS guardadas (reports/oof_preds_*.parquet)
- Métricas por liga, temporada y mercado

### 2.2 Experimento
Cada cambio debe tener:
- ID único (EXP-XXX)
- Hipótesis falsable
- Justificación técnica
- Variante baseline
- Variante experimental
- Parámetros modificados
- Criterios de aceptación definidos ANTES de ejecutar

### 2.3 Evaluación
Comparar baseline vs experimental sobre:
- Exactamente los mismos eventos
- Exactamente los mismos folds
- Mismo horizonte temporal
- Mismas condiciones de evaluación

Métricas:
- Brier Score (multiclass)
- LogLoss
- ECE
- Calibration (slope, intercept)
- Discrimination / Resolution
- Rendimiento por liga
- Rendimiento por temporada
- Estabilidad temporal

### 2.4 Validación estadística
- Diferencias pareadas (por partido)
- Intervalos de confianza (bootstrap por bloques temporales)
- Corrección por comparaciones múltiples (Benjamini-Hochberg)
- Evaluación OOS independiente
- Control de selección retrospectiva

### 2.5 Decisión automática

ACCEPT:
- Mejora demostrada según criterios predefinidos
- No deteriora métricas críticas
- Supera validación independiente
- Reproducible

REJECT:
- No mejora el baseline
- Deteriora métricas críticas
- No supera los criterios estadísticos

INCONCLUSIVE:
- Muestra insuficiente
- Intervalos demasiado amplios
- Datos incompletos
- Resultado no reproducible

### 2.6 Implementación
- Solo experimentos ACCEPT pueden proponerse para implementación
- No sobrescribir baseline
- Registrar commit y configuración
- Ejecutar regresión completa
- Mantener posibilidad de rollback
- Volver a ejecutar el benchmark tras integrar

### 2.7 Seguridad
- PAPER obligatorio
- Stake real = 0 EUR
- Ningún experimento modifica automáticamente filtros, cuotas, pesos o ejecución
- Ningún resultado retrospectivo se considera validación independiente

## 3. Estados

- NOT_VALIDATED: sin evidencia suficiente
- EXPERIMENTAL: en evaluación
- VALIDATED: aceptado con evidencia
- REJECTED: rechazado por evidencia

## 4. Principio

SI MEJORA DE FORMA DEMOSTRABLE → IMPLEMENTAR.
SI NO MEJORA → RECHAZAR.
SI NO HAY EVIDENCIA SUFICIENTE → INCONCLUSIVE.

## 5. Integración con el arnés

El Experimental Harness se integrará con:
- harness/featureslist.json (nuevas features experimentales)
- edgebet/benchmarks/ (baseline inmutable)
- reports/ (resultados de experimentos)
- experiments/ (scripts de experimentos)

## 6. Próximos pasos

1. Formalizar la especificación (este documento)
2. Crear el framework de experimentación
3. Implementar la evaluación automática
4. Integrar con el arnés de features
5. Ejecutar primeros experimentos

Estado: NOT_VALIDATED | PAPER | 0 EUR
