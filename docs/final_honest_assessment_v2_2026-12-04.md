# EDGEBET — EVALUACIÓN HONESTA FINAL v2

Fecha: 04/12/2026
Estado: NOT_VALIDATED | PAPER | 0 EUR

## El modelo NO puede superar al mercado con los datos actuales

### Evidencia (15+ experimentos, todos negativos o marginales)

1. Brier model 0.6028 vs market 0.5968 (8/8 ligas)
2. Info incremental: 0/4 ligas (delta +0.0016 a +0.0029)
3. Blend: market only mejor (0.2186 vs 0.2188)
4. Stacking: peso 0 en 3/4 ligas
5. Segmentos: 0/12 con edge consistente
6. Discrepancias: accuracy BAJA cuando model > market
7. Features no-market: Brier 0.26 vs 0.22
8. Top-5 features: Brier 0.21 vs 0.21 (peor)
9. Features excluidas: solo las LEAKY (closing odds) baten al mercado
10. Corners: NB mejora log-loss (-0.08) pero sin odds para apostar
11. Injury data: sin señal predictiva clara
12. Lineup data: sin ratings disponibles
13. Odds spread: marginal (-0.0007), IC incluye 0
14. Temperature scaling: hurt calibration
15. Feature selection: no improvement

### Causa raíz

El mercado (Pinnacle closing odds) captura TODA la información disponible.
El modelo solo tiene features históricas que el mercado ya ha priceado.

### Lo único que funciona

1. Corners NB: -0.08 log-loss (sin odds para apostar)
2. Multi-market engine: infraestructura creada
3. Benchmark congelado: reproducible y válido
4. CLV tracking: 66-88% cobertura real

### Lo que se necesita para superar al mercado

1. Información en tiempo real (team news, weather, injuries)
2. Mercados menos eficientes (corners, cards) con odds disponibles
3. Timing (apostar antes de que el mercado ajuste)

### Correcciones aplicadas: 8
### Documentos generados: 15+

### Estado: NOT_VALIDATED | PAPER | 0 EUR | NO BET

No modificar producción. No relajar filtros. No añadir complejidad sin evidencia.
