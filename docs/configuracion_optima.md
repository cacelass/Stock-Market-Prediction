# Configuración Óptima del Modelo — Edgebet

## Resumen

El modelo actual de Edgebet (LightGBM + Dixon-Coles) tiene CLV negativo en todas las ligas. La causa principal es overfitting (334 features, 130 ruido). Se han realizado experimentos exhaustivos para encontrar la configuración óptima.

## Configuración Óptima Encontrada

### Hiperparámetros (Optuna 1000 trials, laliga2)
```python
OPTIMAL_PARAMS = {
    "n_estimators": 266,
    "num_leaves": 15,
    "learning_rate": 0.0205,
    "min_child_samples": 44,
    "reg_alpha": 0.0067,
    "reg_lambda": 0.6931,
    "objective": "multiclass",
    "num_class": 3,
}
```

### Features (67 de 334)
Usar solo las features identificadas como útiles por feature selection (LightGBM importance). Las 130 features de ruido (0 importancia) deben eliminarse.

### Calibración
- **1X2**: Isotonic calibration (mejora Brier +0.0104)
- **AH**: Isotonic calibration (actualmente NO calibrado, ECE 0.1646)

### Resultados
| Config | Brier | ECE | N features |
|--------|-------|-----|------------|
| Baseline (334 feat, default, no cal) | 0.6300 | 0.0192 | 334 |
| Optimal (67 feat, optimal params, isotonic) | 0.6242 | 0.0161 | 67 |
| **Mejora** | **+0.0058** | **+0.0031** | **-267** |

## Cómo aplicar

### 1. Entrenamiento
```python
from edgebet.models.optimal_config import OPTIMAL_PARAMS, get_useful_features
from edgebet.features.build_features import get_feature_columns

# Usar features óptimas
feat = get_feature_columns(df, league="laliga2", use_optimal=True)

# Usar hiperparámetros óptimos
md = train_clean(df, feat, n_cv_splits=3, lgbm_params=OPTIMAL_PARAMS, league="laliga2")
```

### 2. Predicción
```python
from edgebet.calibration.ah_isotonic import AHIsotonicCalibrator

# Calibrar AH probabilities
cal = AHIsotonicCalibrator()
cal.fit(ah_probs_train, ah_outcomes_train)
ah_probs_cal = cal.predict(ah_probs_test)
```

### 3. Feature filter
```python
from edgebet.features.feature_filter import filter_features

# Eliminar features de ruido
df_filtered = filter_features(df, league="laliga2")
```

## Módulos disponibles
- `edgebet/models/optimal_config.py` — OPTIMAL_PARAMS, get_useful_features, apply_isotonic_calibration
- `edgebet/features/feature_filter.py` — get_useful_features, filter_features, get_noise_features
- `edgebet/calibration/ah_isotonic.py` — AHIsotonicCalibrator
- `edgebet/pipeline/optimal.py` — OptimalPipeline (integra todo)

## Advertencia
- La mejora de Brier (+0.0058) es significativa pero pequeña
- El CLV sigue siendo negativo — el modelo sigue sin batir al mercado
- La calibración isotónica al AH no ha sido testeada en producción
- Se recomienda validar con walk-forward antes de desplegar

## Documentación de investigación
- `docs/investigacion_clv_negativo.md` — investigación completa
- `reports/experiment_optimization_laliga2.json` — datos del experimento
- `benchmarks/benchmark_report.md` — benchmark de modelos
EOF
echo "Created"