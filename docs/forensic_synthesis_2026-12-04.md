# EDGEBET — SÍNTESIS FORENSE FINAL

Fecha: 04/12/2026
Estado: NOT_VALIDATED | PAPER | 0 EUR

## Conclusiones sólidas (CONFIRMADO)

1. **Brier modelo (0.6028) > Brier mercado (0.5968)** en 8/8 ligas
2. **Stacking da peso 0** al modelo en 3/4 ligas
3. **75.7% de features** sin importancia (171/226)
4. **Benchmark congelado** reproducible (hashes verificados)
5. **Sin leakage temporal** detectado

## Conclusiones no demostradas (NO VERIFICABLE / HIPÓTESIS)

1. **CLV negativo** — 0% cobertura de closing odds reales
2. **Sesgos empate/visitante** — muestra pequeña, no validado OOS
3. **Resolución inferior** — depende de convención de bins
4. **Peso 0.37 near-optimal** — selección retrospectiva, IC incluye 0
5. **Modelo no aporta info incremental** — probable pero necesita validación

## Prioridades de investigación

1. Obtener closing odds reales (CRITICAL)
2. Auditar comparación modelo vs mercado (pareada, OOS)
3. Investigar por qué el modelo no aporta info incremental
4. Resolver inconsistencia 226 vs 320 features
5. Validar pesos del blend con validación temporal anidada

## Documentos generados

- docs/blend_audit_2026-12-04.md
- docs/clv_audit_2026-12-04.md
- docs/discrepancy_audit_2026-12-04.md
- docs/clv_blend_followup_audit_2026-12-04.md
- docs/agent_01_blend_pipeline_audit.md
- docs/agent_02_odds_clv_forensic_audit.md
- docs/agent_03_model_bias_calibration_audit.md
- docs/agent_04_data_features_leakage_audit.md
- docs/agent_05_statistical_validation_audit.md
- docs/agent_06_adversarial_review.md
- docs/EDGEBET_FORENSIC_MASTER_REPORT_2026-12-04.md
- docs/forensic_synthesis_2026-12-04.md

## Estado final

NOT_VALIDATED | PAPER | 0 EUR
NO BET
NO MODIFICAR PRODUCCIÓN
