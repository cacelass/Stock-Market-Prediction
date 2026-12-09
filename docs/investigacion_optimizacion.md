# Investigación: Optimización del modelo con Optuna 1000 trials

## Tag: v0.5.56-pre-ah-calibration

## Estado inicial
- CLV negativo en todas las ligas (-0.027 a -0.070)
- Brier delta positivo (modelo peor que mercado) en todas
- AH EV teórico +23.46% vs real -1.39% (gap 24.85pp)
- AH ECE 0.1646 (muy mal calibrado)
- Goal Brier 0.58-0.65 (decente, random=0.667)
- 334 features, de las cuales 130 son ruido (0 importancia)

## Experimento 1: Feature Selection + Isotonic (3 folds)
| Config | Brier | ECE | N features |
|--------|-------|-----|------------|
| A: all, no cal | 0.6301 | 0.0192 | 334 |
| B: useful, no cal | 0.6302 | 0.0189 | 67 |
| C: all, isotonic | 0.6275 | 0.0165 | 334 |
| D: useful, isotonic | 0.6273 | 0.0161 | 67 |

Conclusión: Isotonic ayuda (+0.0026). Feature selection ayuda marginalmente (+0.0002).

## Experimento 2: Optuna 1000 trials (laliga2, 3 folds)
- Baseline Brier: 0.6300
- Best Brier: 0.6242
- Improvement: +0.0058
- Best params: n_estimators=204, num_leaves=15, learning_rate=0.012, reg_alpha=0.77, reg_lambda=0.35, use_useful=True, calibrate=True

## Conclusiones
1. Isotonic calibration es el factor dominante (+0.0026 Brier)
2. Hyperparameter tuning ayuda (+0.0030 adicional)
3. Feature selection (67 vs 334) ayuda marginalmente (+0.0002)
4. Combinación óptima: 67 features útiles + isotonic + hiperparámetros optimizados
5. Mejora total: +0.0058 Brier (0.6300 → 0.6242)

## Recomendaciones
1. Aplicar isotonic calibration al AH (actualmente solo al 1X2)
2. Eliminar las 130 features de ruido del pipeline
3. Usar los hiperparámetros optimizados
4. Simplificar el modelo (menos features, más regularización)

## Próximos pasos
- [x] Investigar CLV negativo
- [x] Documentar hallazgos
- [x] Ejecutar Optuna 1000 trials
- [x] Mejora encontrada (+0.0058 Brier)
- [ ] Implementar configuración óptima
- [ ] Verificar CLV con modelo optimizado
- [ ] Commit si mejora, rollback si no
EOF
echo "Created"