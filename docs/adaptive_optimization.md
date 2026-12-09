# Optimización adaptativa de hiperparámetros (OPT-001)

> [!info] Qué hace
> Sustituye el `n_trials` fijo por un controlador que decide **si merece la
> pena seguir**. No cambia el sampler ni el presupuesto por defecto: se activa
> con `EDGEBET_ADAPTIVE_BUDGET=1`, arranca en la fase A y solo continúa si la
> evidencia lo justifica. El techo operativo de este PC es **2.000 trials**
> (decisión del usuario); el controlador nunca supera el `n_trials` que pase
> el usuario.

## 1. Auditoría del Optuna actual (P0)

| Ruta | Sampler | Objetivo | Trials | Notas |
|---|---|---|---:|---|
| `models/tune.py` | CMA-ES si `cmaes`; fallback TPE multivariado+group | Brier OOF Dixon-Coles | 500 | Hyperband, TimeSeriesSplit 5, warm-start, fase 2 top-20 % |
| `models/tune_ensemble.py` | canónico (TPE/CMA-ES) | Brier + meta-params | 500 | reutiliza `tune_canonical` |
| `backtest/walk_forward_backtest.tune_draw_alpha` | `make_sampler` | Brier/CLV de draw | 50 | alpha de draw |
| `cli/train.py` / `cli/agents.py` | llama a los anteriores | — | 500/50 | — |

- **Espacio**: 13 hiperparámetros en `LGB_SEARCH_SPACE` (num_leaves,
  learning_rate, min_child_samples, feature_fraction, bagging_fraction,
  bagging_freq, lambda_l1/l2, max_depth, min_data_in_bin, path_smooth,
  n_estimators, half_life_days).
- **Función objetivo**: estocástica solo por folds/semilla; LightGBM con
  semilla fija y `TimeSeriesSplit` temporal. No se usa el futuro.
- **Coste**: segundos–minutos por trial; muy variable con `n_estimators` y
  tamaño de liga.
- **Fugas**: el tuning usa solo train/validación temporal; el cierre y el
  resultado se miran después. No hay fuga en la selección.
- **Semilla**: 42 en sampler y modelo; sin repeticiones múltiples por trial
  (el ruido de folds no se estima todavía).

## 2. Arquitectura

```
edgebet/optimization/
  budget_estimator.py     fases A-D, coste/tiempo y techo del PC
  convergence_monitor.py  curva, mejora marginal, EI (GP auxiliar), ventanas
  uncertainty_estimator.py bootstrap, error estándar, MDE
  stability_analyzer.py   dispersión top-k, importancia, distancia
  adaptive_controller.py  callback de Optuna: parar/continuar + traza
  validation_manager.py   walk-forward y anti-fuga
  optimization_report.py  JSON/MD + diagnóstico
  sampler_benchmark.py    TPE/GP/Random/CMA-ES en funciones sintéticas
```

## 3. Matemática

### Expected Improvement (auxiliar, no nativo de TPE)

Para minimización, con surrogate `f(x) ~ N(mu, sigma²)`:

```
EI(x) = (f_best - mu) * Phi(z) + sigma * phi(z),  z = (f_best - mu)/sigma
```

Se calcula con un **GP auxiliar** sobre los trials (params codificados,
kernel Matern + ruido blanco) y un pool de candidatos aleatorios. No se
presenta como propiedad de TPE/CMA-ES: es un diagnóstico. Si el GP falla o
hay menos de 10 trials, `EI=None`.

El umbral es `max(1e-9, 1e-4 * max(|best|, std, 1e-6))`, no un épsilon
arbitrario. La EI es un diagnóstico: la parada se decide por mejora marginal
frente al **ruido del objetivo** (MDE), no por la EI de un GP que puede estar
plano.

### Mejora marginal y ruido

```
Delta(k, W) = f_best(k-W) - f_best(k)
MDE = z * max(noise_std, 1e-6*escala) / sqrt(n)
```

No se para por una única ventana: se exige `patience` (5 por defecto, 100
trials) ventanas sin mejora **y** que la mejora marginal no supere el MDE.
`windows_without_improvement` usa `tol=MDE`. El `noise_std` se toma de
repeticiones/folds si se conoce (`tune.py` escribe `brier_fold_std` en cada
trial; las demos pasan `noise_std` explícito); si no, se usa un suelo de
`1e-6*escala` —
**nunca la std cruda de todos los trials**, que mezcla señal con exploración y
disparaba paradas prematuras.

### Estabilidad

Sobre el top-20 % de trials: dispersión media de parámetros normalizados,
distancia media entre configuraciones e importancia `|Spearman(param, valor)|`.
`stability_score = 1 - dispersión media` (1 = región compacta). Una región
amplia y buena es preferible a un pico aislado.

### Guardas contra paradas prematuras

1. `min_trials_for_stop = max(fase C, 150)`: no se para por evidencia antes
   de haber explorado la fase C.
2. Si el objetivo tiene **pocos valores distintos** (`unique_fraction < 0.2`),
   el GP no es fiable y `EI=0` no significa convergencia: se explora hasta
   fase C antes de parar. Es la lección de una meseta: parar a los 20 trials
   dejaba la región buena sin visitar.
3. El controlador solo **para antes**; nunca amplía por encima del `n_trials`
   del usuario.

## 4. Uso

```bash
# Por defecto: comportamiento actual, n_trials=500, sin controlador
uv run python -m agents run ml tune --league laliga

# Adaptativo (no cambia el default; el controlador puede parar antes)
EDGEBET_ADAPTIVE_BUDGET=1 uv run python -m agents run ml tune --league laliga

# Con el techo del PC (2.000) y parada por evidencia
EDGEBET_ADAPTIVE_BUDGET=1 uv run python -m agents run ml tune --league laliga --n-trials 2000
```

El informe queda en `reports/optuna_adaptive_<liga>.json` y `.md`.

## 5. Resultados sintéticos

`experiments/adaptive_budget_demo.py` (TPE, 3 semillas, 25/50/100/200 fijos
vs adaptativo máx 200):

El **benchmark fijo no cambió**: las filas `fixed` de 25/50/100/200 dan
exactamente el mismo best y los mismos trials que antes. Lo que cambió es la
política **adaptativa**, porque ahora exige más evidencia antes de parar. En
los mismos seeds:

| Objetivo | Seed | Fixed 200 | Adaptativo | Trials | Δ best |
|---|---:|---:|---:|---:|---:|
| sphere_3d | 0 | 0,000975 | 0,000975 | 179 | 0 % |
| sphere_3d | 1 | 0,005710 | 0,005710 | 200 | 0 % |
| sphere_3d | 2 | 0,014764 | 0,019343 | 153 | +31 % |
| noisy_quadratic_2d | 0 | 0,001305 | 0,001353 | 150 | +3,7 % |
| noisy_quadratic_2d | 1 | 0,001445 | 0,001445 | 150 | 0 % |
| noisy_quadratic_2d | 2 | 0,001508 | 0,001639 | 150 | +8,7 % |

Es el precio de parar antes: 2/6 seeds empatan, 4/6 pierden entre 3,7 % y 31 %
del best, a cambio de 0–47 trials menos. No es que el benchmark empeorara: es
que el controlador ahora pide más evidencia (fase C, 5 ventanas, MDE con
ruido). Si se prioriza el best sobre el ahorro, se sube `patience` o
`min_trials_for_stop`.
- En un objetivo con meseta (test `test_controlador_no_para_plateau_...`) no
  para antes de fase C; con `EI=0` y muchos empates, el GP no es fiable.
- Informe completo de una corrida real (cuadrática con mínimo interior, TPE,
  máx 200): `reports/adaptive_optimization_report.json/.md` — paró en **155
  trials** (`STATISTICALLY_STABLE`) con la curva y las 5 últimas decisiones.
  El EI se estandariza con la misma escala que el GP (un bug de escala lo
  inflaba ~90×).

`reports/sampler_benchmark.json` compara TPE y Random en tres funciones. GP y
CMA-ES **no están instalados** (`torch`/`cmaes` ausentes): caen a TPE y el JSON
lo etiqueta como `gp[TPESampler]`/`cmaes[TPESampler]`. No se afirma que un
sampler sea superior.

## 6. Limitaciones y siguientes pasos

- **No hay benchmark con entrenamiento real** (coste alto). El siguiente paso
  es repetir el protocolo §10 sobre una liga pequeña con `n_trials` 25–1000 y
  medir Brier/CLV fuera de muestra.
- **PBO y Deflated Sharpe** no se han cableado todavía; `overfitting.py` tiene
  piezas (PBO/DSR) que se pueden reutilizar.
- **Multiobjetivo** (Brier + CLV + DD) no está implementado; el informe actual
  mide una sola dirección.
- **Hyperband/BOHB**: el tuning ya usa HyperbandPruner; no se ha añadido un
  scheduler BOHB propio.
- **GP/CMA-ES**: sin `torch`/`cmaes` no se pueden comparar de verdad; el
  benchmark lo declara en vez de fingir.

## Tests

`tests/test_optimization_adaptive.py` (12): fases/cap, MDE, EI estandarizado,
ruido de fold, estabilidad, walk-forward sin fuga, controlador que para con
evidencia en una meseta ruidosa, que **no** para si el objetivo sigue mejorando
(200/200), que no para antes de fase C en una meseta plana, informe con
curva/decisiones y benchmark smoke.

## Enlaces

- `edgebet/optimization/` · `edgebet/models/tune.py`
- `experiments/adaptive_budget_demo.py` · `reports/adaptive_budget_demo.*`
- `reports/sampler_benchmark.json` · `reports/adaptive_optimization_report.*`
- Ticket `OPT-001`


## Tuning real: 2.000 trials por liga (2026-11-19)

`experiments/tune_2k_challengers.py` ejecutado sobre las 8 ligas con
`EDGEBET_ADAPTIVE_BUDGET=1`, `n_trials=2000` y timeout 1.800 s/liga. El
controlador **nunca llegó a 2000**: paró en 283–304 trials por liga al no
encontrar mejora. Después se entrenó un challenger con los params 2k y se
comparó con el baseline (gate MODEL-001, dry-run, sin promover).

| Liga | Trials | Mejor Brier | Δ challenger |
|---|---:|---:|---:|
| LaLiga | 304 | 0,191062 | **−0,00066** |
| LaLiga2 | 289 | 0,209221 | **−0,00185** |
| Bundesliga | 283 | 0,195738 | +0,00166 |
| Bundesliga2 | 293 | 0,212167 | **−0,00076** |
| Premier | 292 | 0,190933 | +0,00012 |
| Championship | 293 | 0,209334 | **−0,00008** |
| Ligue1 | 292 | 0,197923 | **−0,00040** |
| Serie A | 287 | 0,190360 | **−0,00133** |

- **6/8 mejoran**, 2/8 empeoran ligeramente; el mayor es LaLiga2 (−0,00185
  Brier) y el peor Bundesliga (+0,00166).
- El piloto de 20 trials en LaLiga dio el mismo Δ (−0,00066): pasar a 2.000
  no añadió mejora; el controlador tenía razón al parar en ~300.
- Todos los gates quedaron `blocked=False` (dentro de tolerancia), pero **no
  se promovió nada**: es dry-run y el challenger vive en
  `models/candidates_tune2k/` (ignorado por git).
- Artefactos: `reports/tune_2k_challengers.json/.md`,
  `reports/optuna_2k_params_*.json`, `reports/optuna_adaptive_*.json/.md`.
