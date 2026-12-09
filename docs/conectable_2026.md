---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - arquitectura
  - modulos
  - deuda
---

# ¿Está conectado lo conectable? (2026-11-18)

> [!warning] Respuesta corta
> **No.** Hay 21 módulos en `betting/`, `risk/` y `market/` sin ninguna
> referencia fuera de sus tests. De ellos, **5 son conectables con trabajo
> pendiente**, **10 están cerrados por evidencia** (no aportan) y **6 están
> bloqueados por datos**. El resto del pipeline sí está cableado.

## Lo que sí está conectado (camino de producción)

| Capacidad | Módulo | Evidencia |
|---|---|---|
| Señales 1X2 + AH | `cli/scan.py`, `betting/asian_handicap.py` | `scan_log.json`, tests |
| Settlement 1X2/AH/O-U/BTTS | `betting/settlement.py` | tests |
| CLV y gate por outcome | `betting/clv.py`, `outcome_clv_gate.py` | `docs/outcome_clv_gate.md` |
| Calibración Platt | `calibration/calibrate.py` | `docs/calibracion_comparativa_2026.md` |
| Drift/CUSUM/umbrales | `monitoring/*` | `docs/adaptive_drift.md` |
| Integridad de datos | `data/data_integrity.py` | gate en `train_clean` |
| Auditoría | `audit/audit_ledger.py`, `utils/report_integrity.py` | tests |
| Joint Kelly 1X2 | `risk/joint_kelly_1x2.py` | `scan_signals.py` |
| Cap de correlación | `risk/portfolio_engine.py` | opt-in `EDGEBET_CORR_CAP=1` |
| Ejecución (probabilidad) | `betting/execution_probability.py` | opt-in |
| Shadow betting | `betting/shadow_betting.py` | opt-in |
| Kelly robusto | `risk/robust_kelly.py` | opt-in |
| Validación de cuotas | `betting/odds_validator.py` | `scan.py` |
| Sharp flow / consenso | `betting/sharp_flow.py`, `consensus_signal.py` | `scan.py` |

## Conectables pero NO conectados (trabajo pendiente)

| Módulo | Qué falta | Ticket |
|---|---|---|
| `betting/odds_alignment.py` | Cablear en scan (equipos + dict de cuotas) | `EXEC-002` |
| `hedge` (en scan, sin settlement) | Liquidar el hedge; aporta ROI −1,60→+1,04 y maxDD 67,5→23,1 | `HEDGE-002` |
| `risk/risk_of_ruin.py` | Exponer `prob_ruin` en `risk_summary` | `RISK-011` |
| `risk/circuit_breakers.py` | Medir y cablear con drawdown/régimen | `RISK-012` |
| `betting/devig_benchmark.py` | Comparar devig por mercado y casa | `MARKET-007` |

## Cerrados por evidencia (no conectar)

| Módulo | Evidencia | Decisión |
|---|---|---|
| `bookmaker_efficiency` | La mejor casa por Brier empeora 6/8 ligas | No integrar |
| `non_transitive` | CLV −0,125 % vs +3,70 %; sin mejora | No integrar |
| `draw_anomaly` | Duplica el guard DRAW-003 | No integrar |
| `edge_fragility` | Equivale al min-edge dinámico | No integrar |
| `price_surface` | Coherencia siempre 1.0 | No integrar |
| `signal_validator` | Solapa con `scan_validation` | No integrar |
| `kelly_market` | Growth 6,7e-5 → 1,8e-5 | No integrar |
| `black_litterman`, `multi_asset_kelly` | Solapan con cartera/Kelly actual | No medido / no integrar |
| `probability_lower_bound` | ROI cambia de signo por liga | Diagnóstico |
| `market_selector` | ΔCLV +0,75 pp con IC95 [−0,55, +1,09] pp; no significativo | No integrar (diagnóstico) |
| `models/maher` + BN objetiva (AH) | 8 ligas, 9.393 apuestas: ΔBrier +0,00939 y Δlog-loss +0,02043 (IC95<0); 0/8 ligas mejoran; CLV descriptivo (common same-side Δ=0) | No integrar (MODEL-005) |

## Bloqueados por datos

| Módulo | Bloqueo | Ticket |
|---|---|---|
| `alpha_decay`, `odds_surface`, `price_surface` | Sin snapshots intraday con timestamp | `MARKET-009` |
| `information_latency` | Sin timestamps de alineaciones/bajas | `RESEARCH-008` |
| `stale_odds` | Sin `updated_at` por bookmaker | `MARKET-009` |
| `market/inefficiency_engine.py` | Sin datos de régimen/mercado suficientes | `RESEARCH-004` |
| `betting/combos.py` | Análisis; sin evidencia OOS | `COMBO-001` |
| `betting/totals.py` | Módulo listo; señal no cableada | `MARKET-003` |

## Tickets restantes creados (2026-11-18)

`MARKET-007` (devig por mercado/casa), `MARKET-008` (EV/CLV por casa),
`MARKET-009` (apertura vs cierre), `MARKET-010` (market selector),
`CAL-008` (cuotas mal calibradas), `EVAL-004` (protocolo de validación),
`RISK-012` (bankroll dinámico), `EXEC-002` (alineación H/A),
`HEDGE-002` (liquidación del hedge), `RESEARCH-008` (latencia informativa),
`MARKET-011` (eficiencia comparada), `MODEL-005` (AH bayesiano),
`SIZING-006` (Kelly completo/fraccionado/RCK), `SIZING-007` (cartera
multi-evento), `EVAL-005` (test de eficiencia), `EXEC-003` (rentabilidad neta
con límites y slippage), `RESEARCH-009` (motor de ineficiencias).

## Regla

Un módulo no se conecta por existir. Se conecta si **aporta** en Brier, CLV,
calibración, sizing, riesgo, latencia u operación, medido OOS. Los que no,
quedan como diagnóstico y se documentan aquí.

## Enlaces

- `docs/modulos_huerfanos_decisiones.md` — decisiones previas
- `docs/research/betting_methods_100/` — catálogo y ranking
- [[08_ARQUITECTURA/riesgo_y_auditoria]] · [[08_ARQUITECTURA/sizing]]
