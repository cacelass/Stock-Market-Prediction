# FORENSIC AGENT 6 — Adversarial Independent Review
Estado: NOT_VALIDATED | PAPER | 0 EUR

## Intento de refutación de conclusiones

### 1. 'El modelo tiene peor resolución que el mercado'
Evidencia: Brier decomposition (Murphy) sobre OOF pareado.
Contra-argumento: La descomposición depende de bins y convención.
Veredicto: EVIDENCIA PARCIAL (necesita verificación de convención)

### 2. 'CLV negativo en todas las ligas'
Evidencia: CLV fair calculado con cuotas estimadas.
Contra-argumento: 0% cobertura de closing odds reales.
Veredicto: NO VERIFICABLE (sin datos de cierre reales)

### 3. 'El blend es demasiado conservador'
Evidencia: peso efectivo ~0.25-0.30 vs declarado 0.65.
Contra-argumento: los pesos son dinámicos por zona y liga.
Veredicto: EVIDENCIA PARCIAL (comportamiento intencional, no bug)

### 4. 'El modelo sobreestima empates y visitantes'
Evidencia: discrepancias en 2-3 partidos.
Contra-argumento: muestra pequeña, no validada OOS.
Veredicto: HIPÓTESIS (necesita más datos)

### 5. 'Stacking da peso 0 al modelo'
Evidencia: experimento de stacking.
Contra-argumento: ¿se optimizó en train y evaluó en test?
Veredicto: EVIDENCIA PARCIAL (verificar procedimiento)

## Conclusión adversarial
Las conclusiones más débiles son:
1. CLV negativo (sin closing odds reales)
2. Sesgos de empate/visitante (muestra pequeña)
3. Resolución inferior (depende de convención de bins)

Las más sólidas son:
1. Brier peor que mercado (reproducible)
2. Stacking peso 0 (reproducible)
3. 75.7% features sin importancia (reproducible)
