# Test Coverage Report (MASTER AUDIT §19)

Fecha: 2026-12-03.

## Tests añadidos en esta auditoría

- tests/test_audit_p0_regressions.py (20 tests)
- tests/test_blend_metric_consistency.py (25 tests)
- tests/test_scan_model_decision.py (4 tests)
- tests/test_scan_reproducibility.py (2 tests)
- tests/test_cache_invalidation.py (2 tests)

## Suites existentes

- test_telegram, test_ev_calculator, test_scan_display, test_scan_compute_signals_helpers
  (~210 tests en verde).

## Cobertura

- Coverage global ~6% (dashboard/web no testeados).
- Módulos de ML (audit_and_redesign, etc.) sin tests unitarios directos.

## Conclusión

Cobertura funcional buena para scan/telegram/ev. Falta cobertura de modelos,
calibradores y dashboard. No se redujo ningún test existente.
