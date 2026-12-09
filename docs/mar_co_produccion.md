# MODEL-040 — Mar-Co como matriz seleccionable en el predictor de producción

Fecha: 2026-09-05
Estado: implementado (opt-in; `mar_co_enabled=false` por defecto)

## 1. Qué es Mar-Co y por qué

Mar-Co (Torelli 2018; Petretta, Vignola, Santoro y Torelli 2021) propone una
alternativa a la corrección Dixon-Coles (DC) para la dependencia entre goles
home/away: en vez de inflar solo la diagonal (empates) y la anti-diagonal con
un `rho`, modela la dependencia como `exp(θ·f(i,j))` con `f(i,j) = -(i-j)²`.
El parámetro `θ` es un escalar:

- `θ < 0` → la correlación con `|i-j|` aumenta: más empates (el caso típico).
- `θ = 0` → independencia Poisson exacta.
- `θ > 0` → menos empates.

La evidencia de MODEL-035 (`scripts/evaluate_mar_co.py`,
`reports/mar_co_compare.json`) mostró que Mar-Co **gana en 5/5 ligas** frente a
DC usando lambdas implícitas de cuotas de apertura, con `θ_opt ≈ -0.11357`
(premier/seriea/bundesliga) y `-0.13429` (laliga/ligue1), y `ΔBrier` medio
`-0.0478` (mejor).

## 2. Integración en producción (esta feature)

La integración es **opt-in y sin cambio de comportamiento por defecto**:

1. **Matriz seleccionable en el predictor.** `_dc_probs_calibrated`
   (`edgebet/models/dixon_coles.py`) acepta `mar_co: bool = False` y
   `theta: float | None = None`. Cuando `mar_co=True` y `theta != None`, la
   matriz cruda 1×2 se construye con `_mar_co_probs(lh, la, theta, n, alpha)`
   en lugar de `_dc_probs(lh, la, rho, n, alpha)`. El flujo posterior de
   calibración (isotónica, draw model, stacking, temperature, caps) es
   **idéntico** — el cambio es solo la matriz base.

2. **Theta por liga (grid search Brier sobre train).**
   `edgebet/models/mar_co_theta.py::estimate_theta_mar_co_league(league)`
   replica la metodología de MODEL-035 de forma walk-forward: train = todas
   las temporadas menos la última, test = última; lambdas implícitas desde
   cuotas de apertura (Shin fair); `rho` DC por MLE en train; `θ` por grid
   search (Brier 1×2) en train; ambos evaluados en test. El grid por defecto
   es el mismo de evaluate_mar_co (26 puntos en [-0.30, 0.20]).

3. **Persistencia y gate de activación.** `persist_theta_mar_co_to_edge_config`
   escribe `theta_mar_co` y métricas asociadas en el dict de cada liga de
   `reports/edge_config.json`, **preservando las claves existentes**, y
   garantiza que `_betting_params.mar_co_enabled` existe con valor `false`.
   Esta función **nunca** activa Mar-Co: la activación es una decisión manual
   (gate MODEL-001) basada en `reports/mar_co_oos_compare.json`.

4. **Scan.** `edgebet/cli/scan.py` resuelve el `θ` por liga con
   `resolve_mar_co_theta(_load_edge_config(), league)` y solo lo pasa a
   `_dc_probs_calibrated` si `mar_co_enabled=true` Y existe `theta_mar_co`
   finito. Con el default (`false`) la salida del scan es **bit a bit la
   histórica**.

## 3. Evidencia OOS (gate MODEL-001)

`make audit` ahora encadena `mar-co-report --leagues $(LEAGUES)`, que genera
`reports/mar_co_oos_compare.json`. Ejecución real registrada (2026-09-05):

| Liga | θ_opt | Brier DC (test) | Brier Mar-Co (test) | ΔBrier | Decisión |
|---|---|---|---|---|---|
| laliga | -0.13429 | 0.62298 | 0.57612 | **-0.046861** | CANDIDATE |
| premier | -0.11357 | 0.64343 | 0.60839 | **-0.035043** | CANDIDATE |
| seriea | -0.11357 | 0.63822 | 0.60687 | **-0.031343** | CANDIDATE |
| bundesliga | -0.11357 | 0.62164 | 0.55795 | **-0.063687** | CANDIDATE |
| ligue1 | -0.13429 | 0.65306 | 0.59108 | **-0.061979** | CANDIDATE |

- `summary`: `n_leagues=5`, `n_mar_co_better=5`, `n_dc_better=0`,
  `mean_delta_brier=-0.047783`, `gate=PASS`.
- Los `θ_opt` coinciden con los de MODEL-035 (−0.11357 / −0.13429) y el ΔBrier
  medio (−0.0478) se reproduce casi exactamente (−0.04778).

### Gate de activación

La regla gate (criterio 3 de MODEL-040): no cambiar la matriz si empeora el
Brier frente al baseline DC guardado. Con la evidencia actual **todas las
ligas mejoran**, así que `make audit` deja el informe en `gate=PASS` y las
ligas en `CANDIDATE`. La activación NO es automática:

```json
// reports/edge_config.json
{
  "laliga": { "...claves existentes...", "theta_mar_co": -0.13429 },
  "_betting_params": { "mar_co_enabled": false }
}
```

Para activar (tras revisar el informe) hay que poner `mar_co_enabled: true` a
mano en `reports/edge_config.json`. `make audit`/`mar-co-report` nunca lo
revierten.

## 4. Cómo ejecutar

```bash
make mar-co-report --leagues laliga,premier,seriea,bundesliga,ligue1
# o dentro de make audit (cadena automática)
make audit

# Invocación directa
uv run python tasks.py mar-co-report --leagues laliga,seriea,bundesliga
```

## 5. Tests

- `tests/test_dixon_coles_marco.py`:
  - `TestEstimateThetaMarCo`: grid search determinista, θ≈0 recuperado en
    datos independientes, rejilla personalizada respetada y Brier mínimo.
  - `TestDcProbsCalibratedMarCo`: contrato `{ph,pd,pa}` suma 1 y [0,1] con
    Mar-Co; el cap pd se aplica; `mar_co=False` y `mar_co=True, theta=None`
    devuelven exactamente la salida histórica (regresión).
- `tests/test_mar_co_theta.py`: gate `resolve_mar_co_theta` (default off →
  None; habilitado + θ finito → θ; θ ausente/no finito → None), persistencia
  en edge_config (preserva claves, crea `mar_co_enabled=false`, no revierte
  activación manual), conversión cuotas→lambdas Shin, walk-forward con liga
  sintética, informe OOS con decisiones CANDIDATE/DONT_SWITCH y gate.
- `tests/test_tasks_cli.py::TestMakefilePatterns::test_make_mar_co_report`:
  dispatch de la tarea `mar-co-report` (y `--pipeline-lambdas`).
- MODEL-041 (`tests/test_mar_co_theta.py`): `lambda_source=pipeline` con
  fixture sintético (monkeypatch de `_pipeline_lambda_data`, sin pipeline
  real), informe con `leagues_pipeline`/`summary_pipeline`, ambos orígenes en
  `reports/mar_co_oos_compare.json`, y `enable_mar_co`/`persist_mar_co_enabled`
  preservando claves y reflejándose en `resolve_mar_co_theta`.

## 6. MODEL-041 — Validación con lambdas del pipeline y decisión de activación

Fecha: 2026-09-05

### 6.1 Origen de lambdas

MODEL-040 dejó documentada la limitación de que la evidencia OOS usaba lambdas
implícitas de cuotas de apertura (Shin fair), no las del pipeline LGBM.
MODEL-041 añade `lambda_source="pipeline"` a `estimate_theta_mar_co_league` y a
`mar_co_oos_report`: las lambdas las genera el **modelo de producción guardado**
(`edgebet_model_clean` en este entorno, resuelto exactamente igual que
`make scan` — `scan_loaders.load_models_and_history`, sin reentrenar) sobre las
features procesadas `matches_{league}_features`. El walk-forward es el mismo:
train = todas las temporadas salvo la última, test = última (para el pipeline,
la temporada 2526 — la que el modelo usaría hoy). El informe
`reports/mar_co_oos_compare.json` escribe ambos orígenes:
`leagues`/`summary` (cuotas, retrocompatibles) y `leagues_pipeline`/
`summary_pipeline` (pipeline).

### 6.2 Evidencia (2026-09-05)

| Liga | λ=cuotas ΔBrier | λ=pipeline ΔBrier | Decisión pipeline |
|---|---|---|---|
| laliga | **-0.046861** | **-0.002985** | CANDIDATE |
| premier | **-0.035043** | **+0.004506** | DONT_SWITCH |
| seriea | **-0.031343** | **+0.001220** | DONT_SWITCH |
| bundesliga | **-0.063687** | **-0.001220** | CANDIDATE |
| ligue1 | **-0.061979** | **-0.000299** | CANDIDATE |
| **media** | **-0.047783** | **+0.000244** | gate=CONDITIONAL |

Con lambdas del pipeline, la ventaja Mar-Co deja de replicarse: **3/5 ligas
mejoran** (laliga, bundesliga, ligue1) pero **2/5 empeoran** (premier +0.004506,
seriea +0.001220), y el ΔBrier medio pasa a ser **positivo** (+0.000244).
Ninguna liga supera el veto duro del gate (>0.005), pero el agregado no
respaldan la activación.

### 6.3 Decisión final

**`mar_co_enabled = false` (NO se activa).** `reports/edge_config.json`
conserva `theta_mar_co` estimado con lambdas pipeline (con
`theta_mar_co_lambda_source="pipeline"` ahora registrado), pero el flag global
sigue en `false`.

Motivos:

1. La regla del objetivo exige ΔBrier negativo en las 5 ligas para activar; con
   lambdas pipeline premier y seriea son positivas.
2. El esquema actual de `resolve_mar_co_theta` es un flag **global**
   (`_betting_params.mar_co_enabled`): no permite activar "solo las que
   mejoran". Activar en global aplicaría Mar-Co a premier/seriea donde
   empeora, violando el gate MODEL-001 para esas ligas.
3. El ΔBrier medio con pipeline (+0.000244) es esencialmente neutro y los
   deltas individuales (|Δ|<0.005) están dentro del rango de ruido frente al
   baseline DC — la evidencia no justifica cambiar el default de producción.

Gate MODEL-001 con lambdas pipeline: **NO cumplido** (CONDITIONAL). Con lambdas
de cuotas sigue en PASS, pero esa validación ya estaba documentada como no
representativa del pipeline (limitación §7).

Trabajo futuro: activación **por liga** (flag per-league en edge_config +
resolver) usando solo las 3 ligas CANDIDATE, o re-estimar theta/volver a
evaluar cuando existan modelos dedicados por liga (hoy premier/bundesliga/
seriea/ligue1 usan el fallback LaLiga, ver §7).

## 7. Limitaciones y trabajo futuro

- MODEL-041 ya calcula el DeltaBrier con lambdas del pipeline (el informe
  `reports/mar_co_oos_compare.json` escribe `leagues_pipeline`), pero hay que
  matizar: las lambdas las genera el **modelo guardado** sobre las features
  procesadas (misma resolución que `make scan`), NO las predicciones OOF de
  fold de `train_clean` (los parquets `oof_preds_*` no guardan
  `lambda_home/lambda_away`). Las predicciones del modelo guardado sobre la
  temporada test son in-sample para el LGBM (el modelo se entrenó con toda la
  historia); el ΔBrier sigue siendo honesto para comparar matrices porque
  ambas matrices comparten exactamente las mismas lambdas y rho/theta solo se
  ajustan con temporadas anteriores a la test.
- En este entorno premier/bundesliga/seriea/ligue1 **no tienen modelo
  dedicado** (`edgebet_model_<liga>` no existe): `make scan` usa el fallback
  `edgebet_model_clean` (LaLiga). La validación pipeline hereda esa resolución;
  si se entrenan modelos por liga, hay que re-ejecutar
  `make mar-co-report` y re-evaluar la decisión.
- `theta` es un escalar por liga (sin segmentación por zona de cuota, a
  diferencia de `rho` segmentado).
- La activación es un flag **global** (`_betting_params.mar_co_enabled`). Con
  la evidencia pipeline (3/5 mejoran, 2/5 empeoran) no se activa; activación
  parcial requeriría flag per-league en edge_config + resolver.
- `make audit` no bloquea ni activa nada: el informe es solo evidencia; el
  cambio efectivo de matriz requiere la decisión manual (MAR-001 si procede).