# EDGEBET — EVALUACIÓN HONESTA FINAL

Fecha: 04/12/2026
Estado: NOT_VALIDATED | PAPER | 0 EUR

## El modelo NO puede superar al mercado con los datos actuales

### Evidencia

1. **Brier OOS**: modelo 0.6028 vs mercado 0.5968 (8/8 ligas peor)
2. **Información incremental**: 0/4 ligas (delta +0.0016 a +0.0029)
3. **Blend**: market only Brier 0.2186 < blend 0.2188 (IC incluye 0)
4. **Stacking**: peso 0.00 en 3/4 ligas
5. **Segmentos**: 0/12 segmentos con edge consistente
6. **Discrepancias**: cuando el modelo discrepa al alza, accuracy BAJA
7. **Features no-market**: Brier 0.26 vs market 0.22 (mucho peor)
8. **Top-5 features**: Brier 0.21 vs market 0.21 (peor)
9. **Features excluidas**: solo las LEAKY (closing odds) baten al mercado
10. **Corners**: NB mejora log-loss (-0.08) pero sin odds para apostar

### Causa raíz

El mercado (Pinnacle closing odds) captura TODA la información disponible:
- Team news, lesiones, alineaciones
- Motivación, contexto
- Microestructura de mercado
- Información de insiders

El modelo solo tiene features históricas (xG, forma, Elo, etc.)
que el mercado ya ha priceado. No hay información incremental.

### Lo único que funciona

1. **Corners NB**: mejora log-loss en predicción (no en betting, sin odds)
2. **Multi-market engine**: infraestructura creada pero sin edge real
3. **Benchmark congelado**: reproducible y válido
4. **CLV tracking**: 66-88% cobertura real de closing odds

### Lo que se necesita para superar al mercado

1. **Información en tiempo real** que el mercado no ha priceado:
   - Team news / alineaciones (API-Football tiene datos)
   - Weather (datos meteorológicos)
   - Motivación (contexto de la jornada)
   
2. **Mercados menos eficientes**:
   - Corners (menos liquidez, más ineficiencia)
   - Cards (menos analizado)
   - Player props (menos data)

3. **Timing**:
   - Apostar antes de que el mercado ajuste
   - Usar opening odds vs closing odds (CLV)

### Lo que NO funciona

1. Más features históricas (ya tenemos 226, 171 sin importancia)
2. Mejor calibración (ya está bien calibrado)
3. Mejor modelo (LightGBM/XGBoost/Poisson todos peores)
4. Temperature scaling (empeora calibración)
5. Feature selection (no mejora)
6. Blend optimizado (market only es mejor)

### Conclusión honesta

El modelo NO puede superar al mercado con los datos actuales.
Para superarlo, necesita información que el mercado no tiene.
La única fuente viable es información en tiempo real (team news, weather, etc.)
que requiere integración con APIs externas y datos históricos.

### Estado: NOT_VALIDATED | PAPER | 0 EUR | NO BET
