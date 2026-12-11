# Orientación a fondos de inversión (borrador operativo)

Fecha: 2026-12-11
Estado: borrador para convertir en backlog/decisiones.

## Contexto honesto (base actual)
- El modelo **no muestra edge OOS demostrado** (viabilidad: 60.79% vs buy&hold 281.23%, Sharpe 0.48, 2/7 tickers; AUC 0.50–0.63; calibración slope 0.162). Ver `docs/research/model_improvement_report.md`.
- Implicación: no vender “alpha” ni señales de ejecución automática. Orientación viable: **research/risk analytics y soporte a decisión**, con track record auditado.

## Qué significa “orientado a fondos”
1. **Proceso, no promesa de retorno**
   - hipótesis explícita, universo, horizonte, costes, riesgo, límites.
2. **Riesgo primero**
   - sizing (vol/Kelly acotado), límites por posición/sector/correlación, max drawdown, kill-switch, stress/EVT.
3. **Trazabilidad/auditabilidad**
   - señales versionadas antes del cierre, datos point-in-time, ledger append-only (hash), reproducibilidad por run.
4. **Reporting de fondo**
   - retorno neto, benchmark, Sharpe/Sortino/Calmar, DD, turnover, hit-rate, exposición, capacity/liquidez, atribución por régimen.
5. **Cumplimiento/comunicación**
   - lenguaje “research/educativo, no asesoramiento”, controles de publicación, no backtest in-sample como claim.

## Brechas prioritarias
- Cablear riesgo/sizing/kill-switch al flujo real (hoy backtest/paper 100% long/cash).
- Walk-forward OOS canónico con costes/embargo por régimen (gate).
- Sentimiento/noticias con cobertura real y alineación temporal (hoy casi vacío histórico).
- Señales/track record forward firmado (paper trading auditado).
- Reporte de estilo “investment memo” por estrategia/ticker/cartera.

## Backlog sugerido (convertir a features)
- FUND-001: Marco de mandato/investment policy (universo, horizonte, benchmark, límites de riesgo, criterio de kill).
- FUND-002: Track record forward firmado (señales pre-cierre, hash, PnL esperado vs realizado).
- FUND-003: Risk engine en producción (vol-target/Kelly cap, maxDD/racha, exposure limits).
- FUND-004: Reporte estilo fondo (neto, DD, turnover, capacidad, atribución por régimen).
- FUND-005: Data governance (point-in-time, TZ, calendario mercado, no-lookahead tests).

## Regla de promoción
Solo “production candidate” si: OOS neto > benchmark ajustado por riesgo en walk-forward y en paper-trading >= N semanas, con DD dentro de mandato y calibración aceptable.

## Vías de retorno económico (realistas)
| Vía | Retorno | Requisito previo | Riesgo |
|---|---|---|---|
| Tooling B2B (research/risk API, reportes) | Suscripción/licencia | API estable, trazabilidad, docs, casos de uso | Bajo-medio |
| Señales/research newsletter (paper track record) | Suscripción | Track record forward público, métricas netas, disclaimers | Medio (credibilidad) |
| Decision-support interno (gestor) | Mejor timing/riesgo | Edge OOS demostrado + risk controls | Alto si no hay edge |
| Data/features/benchmark reproducible | Venta/licencia dataset | Limpieza, point-in-time, cobertura | Medio |

**Camino recomendado (mínimo riesgo):** construir track record forward auditado + risk engine + reporting; monetizar como tooling/research antes de prometer retorno. No usar capital real hasta superar benchmark ajustado por riesgo en OOS y paper-trading.
