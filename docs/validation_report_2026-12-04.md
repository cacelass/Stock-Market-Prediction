# Validación OOS — EdgeBet

**Fecha:** 2026-12-04
**Modo:** PAPER / NOT_READY
**Stake ejecutable:** 0€

## 1. Resultados OOS (Brier, Log Loss, ECE)

### Global (n=38,499)

| Métrica | Model Raw | Model Cal | Market | Blend50 |
|---------|-----------|-----------|--------|---------|
| Brier | 0.6069 | 0.6028 | 0.5968 | 0.5980 |
| LogLoss | 1.0143 | 1.0077 | 0.9984 | — |
| ECE | 0.0155 | 0.0062 | 0.0058 | — |

### Por liga (Brier, menor = mejor)

| Liga | n | Model Cal | Market | Δ (cal - mkt) |
|------|---|-----------|--------|---------------|
| laliga | 4,432 | 0.5752 | 0.5669 | +0.0083 |
| premier | 4,447 | 0.5700 | 0.5643 | +0.0056 |
| seriea | 4,387 | 0.5713 | 0.5653 | +0.0059 |
| bundesliga | 3,638 | 0.5913 | 0.5826 | +0.0086 |
| ligue1 | 4,225 | 0.5946 | 0.5867 | +0.0079 |
| championship | 7,445 | 0.6280 | 0.6227 | +0.0053 |
| laliga2 | 6,171 | 0.6296 | 0.6253 | +0.0043 |
| bundesliga2 | 3,754 | 0.6374 | 0.6339 | +0.0035 |
| **GLOBAL** | **38,499** | **0.6028** | **0.5968** | **+0.0060** |

### Conclusiones OOS

1. **El mercado supera al modelo en las 8 ligas** (Brier y LogLoss).
2. La calibración mejora el ECE del modelo (0.0155 → 0.0062) pero no cierra la brecha Brier.
3. El blend 50/50 (0.5980) es ligeramente peor que el mercado (0.5968).
4. **No hay ventaja predictiva demostrada** frente al mercado.

## 2. CLV (Closing Line Value)

### Cobertura
- **0% cobertura real** de cuotas de cierre
- 53 apuestas liquidadas, 0 con cuota de cierre real
- 6 placeholders, 47 missing

### CLV histórico (edge_config.json)
| Liga | CLV fair | CLV raw | n | p-value |
|------|----------|---------|---|---------|
| laliga | -6.87% | -1.79% | 246 | 1.0 |
| premier | -2.22% | +0.06% | 172 | 1.0 |
| seriea | -2.35% | +0.07% | 124 | 1.0 |
| bundesliga | -4.41% | -1.11% | 209 | 1.0 |
| bundesliga2 | -4.06% | -0.66% | 237 | 1.0 |
| ligue1 | -3.37% | -0.30% | 163 | 1.0 |
| championship | -5.26% | -1.58% | 144 | 1.0 |
| laliga2 | N/A | N/A | 0 | N/A |

**CLV fair es negativo en 7/7 ligas con datos.** No hay ventaja económica demostrada.

## 3. Trazabilidad

### Implementado
- code_commit, config_hash, scan_started_at, odds_timestamp, odds_provider
- model_hash, features_hash, calibration_version
- CLV audit por liga (n, p-value, fair/raw means)
- Separación raw vs CLV-adjusted (EV, Edge, cuota)

### Pendiente
- model_version (por modelo individual)
- features_hash (por feature schema)
- calibration_hash (por calibrador)
- scan_input_hash
- training_data_cutoff

## 4. Tests

### Existentes
- 14 tests de pricing invariants (EV = Edge × odds, reproducibilidad, CLV penalty)
- 13 tests de reproducibilidad OOS (traceability, OOS validation, CLV)
- 61 tests de report/telegram
- 39 tests de asian handicap

### Resultados
- 150/150 tests passed
- 0 regresiones

## 5. Veredicto

**NOT_VALIDATED** — EdgeBet no ha demostrado ventaja predictiva ni económica.

| Componente | Estado |
|------------|--------|
| Arquitectura técnica | Prometedora |
| Transparencia | Mejorando |
| Integridad matemática | Parcialmente validada |
| Capacidad predictiva | No demostrada (mercado supera en 8/8 ligas) |
| Ventaja económica | No demostrada (CLV negativo en 7/7 ligas, 0% cobertura real) |
| Preparación para dinero real | Insuficiente |

### Recomendaciones
1. No relajar filtros ni modificar umbrales
2. No añadir complejidad (más modelos, agentes, mercados)
3. Centrar esfuerzo en: calibración, comparación contra mercado, validación temporal
4. Investigar por qué el modelo tiene CLV negativo sistemático
5. Obtener cuotas de cierre reales para medir CLV real
6. Si el walk-forward confirma que el mercado supera a EdgeBet, cambiar el modelo probabilístico o las fuentes de datos