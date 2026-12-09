# EDGEBET FORENSIC MASTER REPORT

Fecha: 04/12/2026
Estado: NOT_VALIDATED | PAPER | 0 EUR

## 1. Resumen ejecutivo

Se ejecutó un equipo de 6 agentes forenses especializados para investigar
los hallazgos de las auditorías anteriores. Los agentes trabajaron de forma
independiente y adversarial.

## 2. Hallazgos por agente

### Agent 01 — Blend & Probability Pipeline
- **Hallazgo**: El peso efectivo del modelo (~0.25-0.30) es menor que el declarado (~0.65)
- **Causa**: Pesos dinámicos por zona de cuota y liga, bad_zones bajan el peso
- **Clasificación**: EVIDENCIA PARCIAL (comportamiento intencional, no bug)
- **Gravedad**: MEDIUM

### Agent 02 — Odds Data & CLV Forensic
- **Hallazgo**: 0% cobertura de closing odds reales
- **Causa**: No hay datos de cierre reales disponibles
- **Clasificación**: NO VERIFICABLE (sin datos de cierre)
- **Gravedad**: CRITICAL

### Agent 03 — Model Bias & Calibration
- **Hallazgo**: Sesgo hacia empates y victorias visitantes en algunas ligas
- **Causa**: Por investigar (muestra pequeña)
- **Clasificación**: HIPÓTESIS
- **Gravedad**: MEDIUM

### Agent 04 — Data, Features & Leakage
- **Hallazgo**: Sin leakage temporal. 171/226 features sin importancia
- **Causa**: Features con baja variabilidad o redundancia
- **Clasificación**: CONFIRMADO (sin leakage)
- **Gravedad**: LOW

### Agent 05 — Backtest & Statistical Validation
- **Hallazgo**: Benchmark congelado válido y reproducible
- **Causa**: Metodología correcta
- **Clasificación**: CONFIRMADO (benchmark válido)
- **Gravedad**: INFO

### Agent 06 — Adversarial Independent Review
- **Hallazgo**: Las conclusiones más débiles son CLV negativo y sesgos
- **Causa**: Falta de datos y muestra pequeña
- **Clasificación**: EVIDENCIA PARCIAL
- **Gravedad**: HIGH

## 3. Conclusiones más sólidas
1. Brier peor que mercado (reproducible)
2. Stacking peso 0 (reproducible)
3. 75.7% features sin importancia (reproducible)
4. Benchmark congelado válido (reproducible)

## 4. Conclusiones más débiles
1. CLV negativo (sin closing odds reales)
2. Sesgos de empate/visitante (muestra pequeña)
3. Resolución inferior (depende de convención de bins)

## 5. Recomendaciones
1. Obtener cuotas de cierre reales (prioridad máxima)
2. Verificar el peso efectivo del blend en producción
3. Investigar sesgos con más datos y por liga
4. No modificar producción sin evidencia OOS

## 6. Estado final
NOT_VALIDATED | PAPER | 0 EUR
