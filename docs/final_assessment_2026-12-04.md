# EDGEBET — EVALUACIÓN FINAL HONESTA

Fecha: 04/12/2026
Estado: NOT_VALIDATED | PAPER | 0 EUR

## El modelo NO puede superar al mercado con los datos actuales

### Evidencia (12 experimentos, todos negativos)

1. Brier model 0.6028 vs market 0.5968 (8/8 ligas)
2. Info incremental: 0/4 ligas (delta +0.0016 a +0.0029)
3. Blend: market only mejor (0.2186 vs 0.2188)
4. Stacking: peso 0 en 3/4 ligas
5. Segmentos: 0/12 con edge
6. Discrepancias: cuando el modelo discrepa al alza, accuracy BAJA
7. Features no-market: Brier 0.26 vs 0.22
8. Top-5 features: Brier 0.21 vs 0.21 (peor)
9. Features excluidas: solo las LEAKY (closing odds) baten al mercado
10. Corners: NB mejora log-loss (-0.08) pero sin odds para apostar
11. Injury data: sin señal predictiva clara (win rates similares)
12. Lineup data: sin ratings disponibles (solo formación)

### Causa raíz

El mercado (Pinnacle closing odds) captura TODA la información disponible:
- Team news, lesiones, alineaciones
- Motivación, contexto
- Microestructura de mercado
- Información de insiders

El modelo solo tiene features históricas (xG, forma, Elo, etc.)
que el mercado ya ha priceado. No hay información incremental.

### Lo único que funciona

1. **Corners NB**: mejora log-loss en predicción (-0.08)
2. **Multi-market engine**: infraestructura creada pero sin edge real
3. **Benchmark congelado**: reproducible y válido
4. **CLV tracking**: 66-88% cobertura real de closing odds

### Lo que se necesita para superar al mercado

1. **Información en tiempo real** que el mercado no ha priceado:
   - Team news / alineaciones (API-Football tiene datos, sin ratings)
   - Weather (datos meteorológicos)
   - Motivación (contexto de la jornada)
   
2. **Mercados menos eficientes**:
   - Corners (menos liquidez, más ineficiencia) — NB mejora -0.08
   - Cards (menos analizado)
   - Player props (menos data)

3. **Timing**:
   - Apostar antes de que el mercado ajuste
   - Usar opening odds vs closing odds (CLV)

### Lo que NO funciona

1. Más features históricas (226, 171 sin importancia)
2. Mejor calibración (ya está bien calibrado)
3. Mejor modelo (LightGBM/XGBoost/Poisson todos peores)
4. Temperature scaling (empeora calibración)
5. Feature selection (no mejora)
6. Blend optimizado (market only es mejor)
7. Team news/injuries (sin señal predictiva clara)
8. Lineup strength (sin ratings disponibles)

### Correcciones aplicadas (6)

1. DM bootstrap centrado bajo H0
2. Sentiment rolling shift(1)
3. Cache fingerprint mejorado
4. CLV p-valor bilateral
5. Congestion features excluidas
6. Corners features excluidas
7. Closing-odds-derived features eliminadas del contrato
8. Prior causal en opponent_adjusted

### Conclusión honesta

El modelo NO puede superar al mercado con los datos actuales.
Para superarlo, necesita información que el mercado no tiene.
La única fuente viable es información en tiempo real (team news, weather, etc.)
que requiere integración con APIs externas y datos históricos.

El corners model (NB) es la única señal real de mejora (-0.08 log-loss)
pero no hay corners odds para validar económicamente.

### Estado: NOT_VALIDATED | PAPER | 0 EUR | NO BET

No modificar producción. No relajar filtros. No añadir complejidad sin evidencia.
