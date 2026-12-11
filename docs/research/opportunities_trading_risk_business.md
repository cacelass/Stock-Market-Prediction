# Audit Trading / Riesgo / Negocio — Oportunidades

Fecha: 2026-06-10 (exploración estática)

## Realismo del backtest
- **Stack A (decisión real):** `trading/backtest.py` + `trading/viabilidad.py` (OOS 70/30, umbral calibrado en validación). Costes 0.1% + slippage 0.05% por lado. OOS cartera 77.5% vs buy&hold 281.7% (3/7 tickers ganan). In-sample 251k% es overfit (documentado).
- **Stack B (research libs):** `backtest/realistic.py`, `walk_forward_framework.py`, `candle_backtest.py` etc. útiles pero no cableados a la decisión de viabilidad/paper.
- **Brechas:** ejecución siempre a close (sin gaps/intradía/partial fills), sin impacto de mercado/spread variable/liquidez, tamaño 100% presupuesto, cartera = media ponderada por ticker (no simulación conjunta), horizonte 5d vs decisión diaria (churn), universo 7 mega-caps survivors, sentimiento OOS vacío => señal híbrida degenerada.
- **Bug/deuda:** `backtest/backtest_engine.py` no modela PnL por movimiento de precio (inutilizable para decisiones).

## Risk management
- **Existe (rico, mayormente offline):** Kelly fraccional/caps, risk_of_ruin Monte Carlo, circuit_breakers, governor (opt-in, OFF por defecto), hedge, EVT, conformal gate, drift/KS/CUSUM/FLB.
- **Cableado al flujo real:** casi nada. `paper.py` compra 100% presupuesto; `backtest.py` 100% long/cash; sin sizing, sin stop-loss, sin DD control en ejecución, sin exposure limits aplicados.
- **Deuda de dominio:** partes heredadas de apuestas (edgebet/odds/laliga) — `market_monitor.py` deprecated para stocks.

## Producto/negocio viable
- Mejor encaje: **research & risk analytics toolkit B2B** / demo cuantitativa educativa. No vender señales autoejecutables (OOS negativa vs benchmark).
- Falta para credibilidad: track record forward auditado (señales emitidas antes del cierre, versionadas), métricas públicas rolling, realismo ejecución completo, risk en producción, compliance/disclaimers, universo ampliado + datos point-in-time, API producto (auth, /signal, scheduler, storage).
- Ventajas: honestidad OOS documentada, base cuant amplia, CLI/Makefile/API reproducible, vol como señal más defendible.
- Riesgos: no edge económico, riesgo de credibilidad por reporte in-sample estratosférico, deuda dominio betting, concentración 7 tech correlacionadas.

## Quick wins (impacto/esfuerzo)
1. Track record forward automatizado (paper + event_store hash/append-only) — Alto/Bajo-Medio.
2. Unificar narrativa: OOS oficial, in-sample etiquetado como overfit demo — Alto/Bajo.
3. Conectar costes/slippage/sizing y eliminar/aislar `backtest_engine.py` roto; reportar turnover/coste total — Alto/Bajo.
4. Vol-target/risk sizing en paper trading (no 100% presupuesto) — Medio-Alto/Bajo.
5. Endpoint `/signal` con prob, umbral, vol, tamaño sugerido, disclaimer — Medio/Bajo.
6. Walk-forward PnL neto con embargo+costes por ticker/régimen — Medio-Alto/Medio.
7. Gatear paper con DD/kill-switch — Medio/Medio.
8. Limpiar/adaptar market_monitor a stocks — Medio/Medio.
9. Medir capacidad/liquidez (ADV, slippage por tamaño) — Medio/Medio.
10. Paquete research report vendible por ticker — Medio/Bajo.
