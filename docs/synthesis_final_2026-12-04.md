# EDGEBET — SÍNTESIS FINAL DE TODOS LOS HALLAZGOS

Fecha: 04/12/2026
Estado: NOT_VALIDATED | PAPER | 0 EUR

## 4 Agentes Especializados + 6 Agentes Forenses + 5 Experiments

### HALLAZGOS CONFIRMADOS

1. **Modelo pierde vs mercado** en 8/8 ligas (Brier 0.6028 vs 0.5968)
2. **Stacking da peso 0** al modelo en 3/4 ligas
3. **75.7% features sin importancia** (171/226)
4. **Sin leakage temporal** detectado (rolling shift OK)
5. **Benchmark congelado reproducible** (hashes verificados)
6. **CLV coverage real: 66-88%** (no 0% como se pensaba)
7. **Blend weights son dinámicos** (edge_config, no 0.65 fijo)
8. **DM bootstrap no centrado** (p=0.0 era artefacto) → FIXED
9. **Sentiment rolling no shifted** (leakage potencial) → FIXED
10. **Cache fingerprint parcial** (stale data risk) → FIXED

### HALLAZGOS QUE NO SE PUEDEN DEMOSTRAR

1. **CLV negativo real** — necesita closing odds reales (aunque cobertura es 66-88%)
2. **Sesgos empate/visitante** — muestra insuficiente
3. **Resolución inferior** — depende de convención de bins
4. **Peso 0.37 near-optimal** — selección retrospectiva, IC incluye 0
5. **PBO=0.67** — sobre retornos binarios, Sharpe inflado

### EXPERIMENTOS EJECUTADOS

| Experimento | Resultado | Acción |
|-------------|-----------|--------|
| Temperature scaling (T=0.7) | Brier -0.005, ECE 0.018→0.079 | REJECTED |
| Feature selection (5 candidatos) | Ninguno cumple regla | REJECTED |
| Market residual learning | Brier 0.5980 vs 0.5971 | REJECTED |
| Blend weights (0.20-0.65) | Market only mejor (0.2186) | NO CAMBIAR |
| Congestion features exclusion | Brier 0.22217→0.22204 | IMPLEMENTADO |
| Corners features exclusion | Brier 0.22204→0.22196 | IMPLEMENTADO |
| P0-1 Discrepancias | Model peor en todos los segmentos | CONFIRMADO |
| P0-2 Incremental info | Model peor en 4/4 ligas | CONFIRMADO |

### CORRECCIONES APLICADAS

1. ✅ DM bootstrap centrado bajo H0 (edgebet/stats/forecast_tests.py)
2. ✅ Sentiment rolling shift(1) (edgebet/sentiment/features.py)
3. ✅ Cache fingerprint mejorado (edgebet/features/build_features.py)
4. ✅ CLV p-valor bilateral (edgebet/betting/clv.py)
5. ✅ Congestion features excluidas (edgebet/models/audit_features.py)
6. ✅ Corners features excluidas (edgebet/models/audit_features.py)

### RECOMENDACIONES DE LOS 4 AGENTES

**Ludópata:**
- Congelar 1X2 vs Pinnacle
- Pivotar a corners (NB) - único mercado con mejora
- Buscar info que el mercado no tiene (team news, weather)
- Casas blandas + edges grandes
- Criterio de parada duro

**DS de fútbol:**
- Purgar contrato a ~60 features (eliminar 171 NaN)
- Prior causal (expanding) en opponent_adjusted
- Walk-forward CV con gap temporal
- Eliminar cache de build_features
- Feature selection automática pre-entrenamiento

**Analista de fútbol:**
- Features valiosas: xG rolling, Elo, opponent-adjusted xG, EWMA, squad quality
- Features a añadir: team news, desacuerdo entre casas, promovidos, valor de mercado, triadic nontransitivity
- Corners y árbitro son ruido

**Estadístico de fútbol:**
- DM bootstrap no centrado → FIXED
- Brier en 3 escalas → documentado
- CLV bootstrap i.i.d. → documentado
- PBO sobre retornos binarios → documentado
- Pooled multi-liga como i.i.d. → documentado

### PRÓXIMOS PASOS

1. Purgar el contrato de features (~60 en vez de 226)
2. Prior causal en opponent_adjusted
3. Walk-forward CV con gap
4. Feature selection automática
5. Obtener cuotas de cierre reales (66-88% cobertura ya disponible)
6. Pivotar a corners (NB) como mercado principal
7. Buscar información que el mercado no tiene (team news, weather)

### Estado final
NOT_VALIDATED | PAPER | 0 EUR | NO BET
