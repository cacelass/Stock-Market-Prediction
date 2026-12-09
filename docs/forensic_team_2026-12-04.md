# EDGEBET — FORENSIC MULTI-AGENT AUDIT TEAM

Estado: NOT_VALIDATED | PAPER | 0 EUR
Fecha: 04/12/2026

## Equipo (7 agentes)

| # | Agente | Archivo | Prioridad | Misión |
|---|--------|---------|-----------|--------|
| 0 | Forensic Orchestrator | .opencode/agents/forensic/orchestrator.md | — | Coordinar y reconciliar |
| 1 | Blend & Probability Pipeline | .opencode/agents/forensic/blend.md | MÁXIMA | Reconstruir fórmula del blend |
| 2 | Odds Data & CLV Forensic | .opencode/agents/forensic/clv.md | MÁXIMA | Validar CLV y closing odds |
| 3 | Model Bias & Calibration | .opencode/agents/forensic/model_bias.md | ALTA | Sesgos en empates/visitantes |
| 4 | Data, Features & Leakage | .opencode/agents/forensic/data.md | ALTA | Leakage y calidad de datos |
| 5 | Backtest & Statistical Validation | .opencode/agents/forensic/backtest.md | MÁXIMA | Validar metodología |
| 6 | Adversarial Independent Reviewer | .opencode/agents/forensic/adversarial.md | MÁXIMA | Refutar conclusiones |

## Hallazgos prioritarios

1. **Blend**: peso declarado 0.65 vs efectivo 0.25-0.30 → reconstruir fórmula
2. **CLV**: 0% cobertura closing odds → no es CLV real validado
3. **Discrepancias**: modelo sobreestima empates y victorias visitantes

## Reglas
- NO modificar producción
- NO cambiar pesos, calibración, modelos, features, umbrales, filtros
- Solo leer, analizar, documentar y proponer
- Crear scripts temporales de diagnóstico en /tmp o experiments/
- Cada hallazgo clasificado: CONFIRMADO/PROBABLE/EVIDENCIA PARCIAL/HIPÓTESIS/NO VERIFICABLE/DESCARTADO

## Orden de ejecución
1. Blend (puede estar afectando todas las probabilidades)
2. CLV y odds (puede invalidar conclusiones históricas)
3. Datos y leakage (puede contaminar todo)
4. Calibración y sesgos (identificar dónde nacen las desviaciones)
5. Validación estadística (comprobar legitimidad de conclusiones)
6. Adversarial reviewer (refutar conclusiones del equipo)
