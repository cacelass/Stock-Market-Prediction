# Master Remediation Plan (MASTER AUDIT §23.B)

Prioridad de implementación:

P0 (crítico) — DONE:
- HALT anula viable/executable_stake + blocking_reasons.
- Stake aprobado solo ejecutables.
- EV/p trazabilidad (p_ev vs p_blend).
- KGR null handling.
- Permiso host/container.

P1 (alta) — EN PROGRESO:
- Entrenar las 6 ligas sin .joblib (HECHO).
- Documentar blend formula y pesos (HECHO).
- OOS benchmark por liga/fold (HECHO).
- Calibration audit (HECHO).
- Leakage audit estático (HECHO).

P2 (media) — PENDIENTE:
- OOS benchmark por mercado/segmento.
- HALT state machine integrada en ejecución (HECHO parcial).
- Dashboard SCAN COMPARISON completo con filtros.
- Tests de caché invalidación y sensibilidad.
- Intervalos de confianza en métricas.

P3 (baja) — PENDIENTE:
- Modularización de módulos grandes.
- Optimización de rendimiento.
- Documentación adicional.

Criterio de aceptación: cada cambio con tests, benchmark y rollback.
No se modifican modelos/pesos/umbrales sin evidencia OOS.
