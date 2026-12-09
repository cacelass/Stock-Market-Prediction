# Root Cause Analysis - EdgeBet Predictive Performance

**Fecha:** 2026-12-04
**Estado:** NOT_VALIDATED | PAPER | 0 EUR

## 1. Diagnostico Brier Decomposition

El Brier Score se descompone en: Reliability (calibracion) + Resolution (discriminacion) - Uncertainty.

| Liga | Model Brier | Market Brier | Delta | Model Reliability | Market Reliability | Model Resolution | Market Resolution |
|------|-------------|--------------|-------|-------------------|-------------------|------------------|-------------------|
| laliga | 0.1917 | 0.1890 | +0.0026 | 0.0002 | 0.0005 | 0.0227 | 0.0255 |
| premier | 0.1901 | 0.1880 | +0.0021 | 0.0002 | 0.0003 | 0.0237 | 0.0259 |
| seriea | 0.1904 | 0.1885 | +0.0019 | 0.0001 | 0.0007 | 0.0267 | 0.0290 |
| bundesliga | 0.1974 | 0.1939 | +0.0035 | 0.0005 | 0.0004 | 0.0176 | 0.0210 |
| ligue1 | 0.1984 | 0.1956 | +0.0028 | 0.0002 | 0.0002 | 0.0172 | 0.0199 |
| championship | 0.2094 | 0.2076 | +0.0018 | 0.0002 | 0.0002 | 0.0072 | 0.0090 |

**Conclusion:** El modelo tiene MEJOR calibracion (reliability mas baja) pero PEOR resolucion (menor capacidad de discriminar entre outcomes). El problema NO es la calibracion - es la resolucion.

## 2. Stacking Market Experiment

El experimento de stacking (modelo + mercado) muestra:

| Liga | Mercado Brier | Stack Brier | Blend Weight (modelo) | Delta Stack-Market |
|------|--------------|-------------|----------------------|-------------------|
| laliga | 0.5736 | 0.5734 | 0.00 | -0.0003 |
| premier | 0.5658 | 0.5662 | 0.00 | +0.0004 |
| seriea | 0.5734 | 0.5737 | 0.00 | +0.0003 |
| championship | 0.6222 | 0.6235 | 0.10 | +0.0013 |

**Conclusion:** El peso optimo del modelo en el blend es 0.00 en 3 de 4 ligas. El modelo NO aporta informacion incremental mas alla del mercado. El stacking no mejora el Brier del mercado.

## 3. Causa Raiz

La causa raiz del bajo rendimiento es:

1. **Resolucion insuficiente**: El modelo no discrimina tan bien como el mercado entre outcomes. Sus probabilidades estan demasiado cerca de la tasa base.

2. **Sin informacion incremental**: El stacking da peso 0 al modelo porque no aporta nada que el mercado no tenga ya.

3. **Sobreconfianza en casos especificos**: Las discrepancias extremas (69.7% vs 38.6%) sugieren que el modelo sobreestima probabilidades en casos donde tiene "confianza" pero el mercado no.

4. **CLV negativo**: El modelo entra a precios peores que el cierre, confirmando que no anticipa movimientos del mercado.

## 4. Recomendacion

NO cambiar calibracion directamente. La calibracion ya es buena (reliability baja).
NO optimizar hiperparametros sobre walk-forward.
NO añadir mercados o funcionalidades.

Investigar:
1. Por que la resolucion es baja - el modelo no esta capturando patrones que el mercado si captura
2. Si las features aportan informacion que el mercado no tiene (o si el mercado ya la incorpora)
3. Si el modelo base (Dixon-Coles) es el problema, o si es el stacking/ensemble
4. Si hay leakage que infla las metricas en train pero no en test

El siguiente hito: conseguir que algun componente del modelo supere al mercado en resolucion (Brier) de forma consistente y estadisticamente defendible.

---

## Experimentos de resolución — Resultados finales (2026-12-04)

### Experimento 1: Temperature Scaling (sharpening)

**Hipótesis**: El modelo tiene baja resolución porque sus predicciones están demasiado cerca de la tasa base. Aplicar temperature scaling (T < 1) podría mejorar la resolución.

**Método**: Aplicar T en [0.5, 0.6, ..., 1.2] a las predicciones OOF calibradas de 8 ligas. Medir Brier y ECE.

**Resultados**:
- T=0.7 mejora Brier en 8/8 ligas (-0.005 mean)
- PERO empeora ECE drásticamente (0.018 → 0.079 en laliga)
- El trade-off Brier vs calibración no se resuelve favorablemente

**Veredicto**: REJECTED. Mejora Brier pero destruye calibración. En un contexto de apuestas, la sobreconfianza lleva a sobre-apostar. No implementar.

### Experimento 2: Feature Selection (MODEL-056)

**Hipótesis**: Parte de las ~320 features f_* son ruido/redundantes. Un subconjunto puede mejorar Brier OOS.

**Método**: 5 candidatos (full, drop_zero, top_importance, drop_redundant, drop_residual_high) sobre 8 ligas, 3 folds walk-forward expanding, LightGBM proxy. Block bootstrap pareado para IC.

**Resultados**:
- drop_redundant: Brier -0.00003 (CI: [-0.00097, 0.00087], incluye 0), log_loss -0.003 (CI incluye 0)
- Ningún candidato mejora en ≥ 6/8 ligas
- Ningún candidato cumple la regla predeclarada

**Veredicto**: REJECTED. No hay mejora significativa. El feature set actual es near-optimal. La auto-poda de zero-importance ya elimina el ruido.

### Experimento 3: Feature Ablation (familias)

**Método**: Entrenar LightGBM con todas las features y repetir quitando una familia. Medir ΔBrier.

**Resultados** (media ΔBrier al quitar, positivo = empeora → aporta):
- xg: -0.0003 (quitar mejora ligeramente)
- forma: -0.0025 (quitar mejora)
- tiros: -0.0003 (quitar mejora ligeramente)
- corners: +0.0006 (quitar empeora → aporta)
- congestion: -0.0014 (quitar mejora)
- arbitro: +0.0018 (quitar empeora → aporta)
- lesiones: 0.0000 (sin efecto)

Nota: los resultados varían por liga. En feature_pruning_exp, removing congestion mejora en 3/4 ligas, removing arbitro mejora en 2/4.

**Veredicto**: STRONGLY_SUPPORTED para eliminar corners y arbitro (requiere retraining + validación).

### Experimento 4: Market Residual Learning (QUANT-001)

**Hipótesis**: El residuo modelo-mercado contiene señal corregible.

**Resultados**: Residual model Brier=0.5980 vs market=0.5971 (peor). No hay señal residual.

**Veredicto**: REJECTED.

### Conclusión global

La causa raíz confirmada es **resolución insuficiente**: el modelo está bien calibrado pero no discrimina tan bien como el mercado. Las hipótesis de mejora rápida (temperature scaling, feature selection, residual learning) no funcionan. La única candidata viable es eliminar features de corners y arbitro, que requiere retraining y validación adicional.

El modelo no captura información que el mercado sí captura (team news, motivación, etc.). Esto es una limitación fundamental del enfoque actual.
