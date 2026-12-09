# Walk-Forward Analysis - EdgeBet (LaLiga)

**Fecha:** 2026-12-04
**Liga:** LaLiga
**Temporadas:** 12 (2014/15 a 2025/26)
**Modo:** --fast (sin Optuna)

## Resultados

### Brier Skill Score (BSS) vs mercado (apertura)

| Temporada | Brier Model | Brier Market | BSS Open | Wins |
|-----------|-------------|--------------|----------|------|
| 1415 | 0.5547 | 0.5306 | -0.0454 | No |
| 1516 | 0.5519 | 0.5513 | -0.0011 | No |
| 1617 | 0.5426 | 0.5327 | -0.0185 | No |
| 1718 | 0.5787 | 0.5702 | -0.0149 | No |
| 1819 | 0.6055 | 0.6019 | -0.0061 | No |
| 1920 | 0.5997 | 0.5883 | -0.0194 | No |
| 2021 | 0.5923 | 0.5844 | -0.0135 | No |
| 2122 | 0.5903 | 0.5882 | -0.0036 | No |
| 2223 | 0.5853 | 0.5831 | -0.0039 | No |
| 2324 | 0.5726 | 0.5641 | -0.0150 | No |
| 2425 | 0.5709 | 0.5635 | -0.0131 | No |
| 2526 | 0.5699 | 0.5602 | -0.0175 | No |
| Media | 0.5809 | 0.5731 | -0.0143 | 0/12 |

### Metricas agregadas

| Metrica | Valor |
|---------|-------|
| BSS open medio | -0.0143 (negativo en 12/12) |
| Wins open | 0/12 (nunca supera al mercado) |
| CLV medio | +0.1139 (positivo pero con alta varianza) |
| Yield medio | +23.80% (extrema varianza: -100% a +157%) |
| Accuracy media | 52.77% |
| ECE media | 0.0682 |
| Alpha decay (yield) | -4.020 pp/season (degradacion) |
| DM open medio | +0.1391 (no significativo) |

### Conclusiones

1. El modelo es peor que el mercado en Brier en las 12 temporadas (BSS < 0 en todas).
2. 0/12 temporadas el modelo supera al mercado en Brier Skill Score.
3. CLV es positivo (+0.1139) pero con extrema varianza (yield de -100% a +157%).
4. Yield decreciente (-4.02 pp/season) - el modelo se degrada con el tiempo.
5. ECE de 0.0682 - calibracion moderada (no excelente).
6. El CLV positivo con BSS negativo es contradictorio: el modelo encuentra algunos value bets (CLV+) pero sus probabilidades generales son menos precisas (BSS-).

### Interpretacion

El CLV positivo con Brier negativo sugiere que:
- El modelo encuentra valor en apuestas especificas (CLV+)
- Pero sus probabilidades generales son menos precisas (Brier-)
- Esto puede ser overfitting o data mining en apuestas especificas
- El yield extremo (-100% a +157%) indica alta varianza, no edge estable

### Veredicto

NOT_VALIDATED - El modelo no supera al mercado en Brier Skill Score en ninguna de las 12 temporadas. El CLV positivo con BSS negativo y yield extremo no constituye evidencia de ventaja predictiva.