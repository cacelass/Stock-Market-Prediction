# Resultados de experimentos — Deep Calibration + Leakage (MASTER AUDIT §3, §6)

Fecha: 2026-12-03.

## 1. Deep Calibration Audit

Herramienta: tools/calibration_audit.py → reports/calibration_audit.json
Diagramas: 10 bins por liga, outcomes home (raw, calibrado, mercado).

Hallazgos:
- Calibración reduce ECE (0.0147 vs 0.0656 raw) en todas las ligas.
- Bins de alta confianza (≥0.8) tienen mejor calibración.
- Bins con n<100 identificados como insuficientes (no ocultados).
- Market Brier < model Brier en todos los segmentos excepto 0.8-1.0
  (modelo gana ligeramente: 0.2925 vs 0.2955).

## 2. Systematic Leakage Audit

Herramientas: tools/leakage_check.py + tools/perturbation_check.py.

Checks estáticos:
- rolling con shift(1): 9 guards en feature_impl_rolling.py.
- Calibradores sobre OOF (no train).
- StandardScaler solo sobre train.
- Folds temporales sin solapamiento (8/8 ligas, ALL OK).

Perturbación:
- 20 features testeadas sobre 100 muestras.
- Top impacto: f_xg_scored_home_r5 (0.037), f_xg_scored_home_r10 (0.026).
- Zero-impact: f_sot_away_r5, f_elo_home, f_elo_away (posible no uso).
- Conclusión: features afectan predicciones → no hay modelo congelado.

Limitaciones:
- Perturbación individual no demuestra ausencia de leakage.
- No se verificó disponibilidad real de cada feature en el momento de predicción.
- No se revisaron joins ni transformaciones individualmente.

## 3. OOS Benchmark (resumen)

Ver reports/oos_benchmark.json y docs/calibration_audit.md.
- Market Brier < model Brier en 8/8 ligas (1X2).
- AH: EV real ≈ 0 o negativo en la mayoría.
- O/U 2.5: modelo pierde en 8/8.
- Segmento alta confianza (≥0.8): modelo gana ligeramente.

## Conclusión

Los experimentos aprobados se han ejecutado. No se han modificado modelos,
pesos ni calibradores. La evidencia confirma que el modelo no supera al
mercado en ninguna liga ni mercado auditado (excepto alta confianza).
El veredicto NOT READY se mantiene.
