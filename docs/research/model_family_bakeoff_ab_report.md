# Model-family bake-off on the canonical walk-forward folds

> **Experimento** (`docs/research/model_family_bakeoff_ab.py`): mismas ventanas walk-forward que `scripts/walk_forward_canonical.py`, seis familias de modelo sobre el contrato congelado de 36 features. Sin cambios en código de producción. Números reales de `data/interim/features_*_ml_ready.csv`.

## Protocolo

- **Folds canónicos**: rolling train=500, test=63, step=63, embargo=5 (>= horizonte 5), primeras 16 ventanas por ticker (7 tickers). `validate_no_lookahead(min_embargo=5)` sobre cada tabla de folds.
- **Mismas filas para todos los brazos**: cada modelo se entrena en el mismo bloque de train y se evalúa en el mismo bloque de test. Árboles/boosting con features crudas; el brazo logístico mete `StandardScaler` dentro del fold (fit solo en train).
- **Target binario** (`target`, 5 días). AUC por fold = NaN si el test es de una sola clase (se descarta del pareado, no se inventa).
- **Estrategia de banda** 0.60/0.40 con histéresis: entra long si p >= 0.60, sale a cash si p <= 0.40, mantiene en medio; decide al cierre t y cobra el retorno t→t+1 (shift 1 día, empieza plano). Coste 15 bps/lado en cada cambio de posición (incluida la entrada desde plano).
- **Métricas**: AUC, accuracy (argmax a 0.5, empate → clase 0, igual que `predict`) y Brier pooled (todas las filas OOS concatenadas) y por ticker/fold; net de la banda por fold (media, std, peor fold). Deltas pareados vs `rf` por (ticker, fold) con t de Student pareada (ventanas solapadas → optimista; sin corrección por comparaciones múltiples).
- **Gate AUC (I18)**: media dAUC > 0 **y** peor fold dAUC >= -0.02 **y** >= 4/7 tickers con media dAUC >= 0. Un brazo que solo pasa el gate AUC se etiqueta **AUC-only**; para declarar mejora en net hace falta además media dNet > 0, >= 4/7 tickers positivos y t_net >= 2.

### Brazos

| brazo | modelo |
|---|---|
| `rf` | `RandomForestClassifier(100, class_weight='balanced', seed 42)` — base canónica |
| `extra_trees` | `ExtraTreesClassifier(100, class_weight='balanced', seed 42)` |
| `hist_gb` | `HistGradientBoostingClassifier(max_iter=100, lr=0.1, leaves=15, min_leaf=20, balanced, sin early stopping)` |
| `lightgbm` | `LGBMClassifier(100, lr=0.05, leaves=15, min_child=20, subsample/colsample=0.8, balanced)` |
| `logistic` | `StandardScaler` + `LogisticRegression(class_weight='balanced', max_iter=1000)` |
| `rf_multiseed` | media de 5 `RandomForestClassifier(100, balanced)` con seeds 42..46 (bagging de semilla, no familia nueva) |

## Reproducción del RF base

El brazo `rf` debe coincidir con la tabla publicada de `reports/walk_forward_canonical.md` (precisión 4 decimales) con `max|diff| <= 1e-3`.

| ticker | folds comparados | max \|Δaccuracy\| | max \|ΔAUC\| | folds publicados | ¿reproduce? |
|---|---|---|---|---|---|
| AAPL | 16 | 0.00004 | 0.00005 | 62 | sí |
| AMZN | 16 | 0.00005 | 0.00005 | 62 | sí |
| GOOGL | 16 | 0.00005 | 0.00005 | 62 | sí |
| META | 16 | 0.00005 | 0.00005 | 40 | sí |
| MSFT | 16 | 0.00005 | 0.00005 | 62 | sí |
| NVDA | 16 | 0.00005 | 0.00005 | 62 | sí |
| TSLA | 16 | 0.00005 | 0.00005 | 48 | sí |

**Reproducción global: PASS** (umbral 1e-3).

## Headline (por brazo)

| brazo | folds | AUC pooled | accuracy pooled | Brier pooled | net/fold | net std | peor fold net | runtime (s) |
|---|---|---|---|---|---|---|---|---|
| `rf` | 112 | 0.5781 | 0.6511 | 0.2246 | +0.0161 | 0.0557 | -0.1662 | 16.2 |
| `extra_trees` | 112 | 0.5723 | 0.6481 | 0.2264 | +0.0166 | 0.0498 | -0.1238 | 9.5 |
| `hist_gb` | 112 | 0.5624 | 0.6130 | 0.2991 | +0.0176 | 0.0764 | -0.2444 | 10.1 |
| `lightgbm` | 112 | 0.5596 | 0.6090 | 0.2706 | +0.0223 | 0.0784 | -0.2444 | 4.5 |
| `logistic` | 112 | 0.5423 | 0.5442 | 0.2981 | +0.0243 | 0.0918 | -0.2680 | 0.7 |
| `rf_multiseed` | 112 | 0.5762 | 0.6447 | 0.2242 | +0.0109 | 0.0404 | -0.1288 | 81.5 |

## Deltas pareados vs `rf` (por fold)

| brazo | n pares | ΔAUC medio | t | p | peor fold ΔAUC | tickers ΔAUC≥0 | gate AUC | Δnet medio | t net | p net | peor fold Δnet | tickers Δnet≥0 | ¿net robusto? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `extra_trees` | 112 | +0.0036 | +0.419 | 0.6760 | -0.2724 | 3/7 | no | +0.0005 | +0.108 | 0.9142 | -0.1645 | 3/7 | no |
| `hist_gb` | 112 | -0.0049 | -0.566 | 0.5725 | -0.2360 | 2/7 | no | +0.0015 | +0.248 | 0.8043 | -0.1985 | 5/7 | no |
| `lightgbm` | 112 | -0.0090 | -1.305 | 0.1945 | -0.1670 | 1/7 | no | +0.0063 | +1.013 | 0.3133 | -0.1790 | 5/7 | no |
| `logistic` | 112 | +0.0064 | +0.482 | 0.6310 | -0.4236 | 5/7 | no | +0.0082 | +0.944 | 0.3470 | -0.2909 | 5/7 | no |
| `rf_multiseed` | 112 | +0.0044 | +1.041 | 0.3000 | -0.1111 | 5/7 | no | -0.0051 | -1.757 | 0.0817 | -0.1806 | 3/7 | no |

## Por ticker

### AUC media por fold

| brazo | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA |
|---|---|---|---|---|---|---|---|
| `rf` | 0.5466 | 0.5667 | 0.5814 | 0.6508 | 0.5909 | 0.5653 | 0.6132 |
| `extra_trees` | 0.5674 | 0.5850 | 0.5699 | 0.6483 | 0.5869 | 0.5969 | 0.5858 |
| `hist_gb` | 0.5672 | 0.5609 | 0.5614 | 0.6432 | 0.5854 | 0.5464 | 0.6161 |
| `lightgbm` | 0.5383 | 0.5725 | 0.5630 | 0.6462 | 0.5786 | 0.5602 | 0.5929 |
| `logistic` | 0.5874 | 0.5748 | 0.5801 | 0.6725 | 0.6275 | 0.4959 | 0.6215 |
| `rf_multiseed` | 0.5553 | 0.5742 | 0.5953 | 0.6518 | 0.5906 | 0.5753 | 0.6032 |

### net medio por fold (banda 0.60/0.40, 15 bps)

| brazo | AAPL | AMZN | GOOGL | META | MSFT | NVDA | TSLA |
|---|---|---|---|---|---|---|---|
| `rf` | +0.0263 | +0.0043 | +0.0006 | +0.0214 | +0.0058 | -0.0001 | +0.0541 |
| `extra_trees` | +0.0342 | +0.0178 | -0.0022 | +0.0071 | +0.0032 | +0.0216 | +0.0344 |
| `hist_gb` | +0.0092 | +0.0173 | +0.0084 | +0.0274 | +0.0087 | +0.0110 | +0.0410 |
| `lightgbm` | -0.0030 | +0.0120 | +0.0092 | +0.0551 | +0.0305 | +0.0094 | +0.0429 |
| `logistic` | +0.0051 | +0.0114 | +0.0408 | +0.0621 | +0.0214 | +0.0141 | +0.0149 |
| `rf_multiseed` | +0.0255 | +0.0054 | +0.0000 | +0.0036 | +0.0060 | +0.0018 | +0.0340 |

## Veredictos

- `extra_trees`: **no robust improvement** — ΔAUC medio +0.0036 (t +0.42, peor fold -0.2724), Δnet medio +0.0005 (t +0.11).
- `hist_gb`: **no robust improvement** — ΔAUC medio -0.0049 (t -0.57, peor fold -0.2360), Δnet medio +0.0015 (t +0.25).
- `lightgbm`: **no robust improvement** — ΔAUC medio -0.0090 (t -1.31, peor fold -0.1670), Δnet medio +0.0063 (t +1.01).
- `logistic`: **no robust improvement** — ΔAUC medio +0.0064 (t +0.48, peor fold -0.4236), Δnet medio +0.0082 (t +0.94).
- `rf_multiseed`: **no robust improvement** — ΔAUC medio +0.0044 (t +1.04, peor fold -0.1111), Δnet medio -0.0051 (t -1.76).

**Veredicto honesto**: **Ningún brazo pasa el gate de AUC ni el listón de net**: ninguna familia bate al RF de forma robusta en esta muestra.

## Runtime y notas

- Runtime total del script: **123.8 s** (7 tickers × ≤16 folds × 6 brazos).
- RF/ET con `n_jobs=1` (en ~500 filas el overhead multihilo no compensa); LightGBM `n_jobs=1`.
- Caveats: ventanas solapadas → los folds no son independientes y el t pareado es optimista; 5 comparaciones contra el mismo RF sin corrección múltiple; una sola semilla por brazo (salvo `rf_multiseed`); el net depende de la regla de banda 0.60/0.40 y del coste fijo de 15 bps.

## Cómo reproducir

```bash
uv run python docs/research/model_family_bakeoff_ab.py
```
