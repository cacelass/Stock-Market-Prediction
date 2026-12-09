# MODEL-044/045 — Fusión puntual de lambdas: lambda_hist (LGBM) + lambda_odds (mercado)

Fecha: 2026-09-05 (MODEL-044) / 2026-09-05 (MODEL-045, validación con modelos dedicados)
Estado: implementado (opt-in por liga; `lambda_fusion_enabled=false` por defecto) —
**NO activado tras validación con modelos dedicados (MODEL-045)**

## 1. Qué es y por qué

El diagnóstico de modelo (oportunidad 4, `harness/progress/
explorer-EXPLORER-DIAGNOSTICO-MODELO.md`) propone calibrar la predicción al
consenso del mercado **en el espacio de lambdas** y no solo con
probabilidades post-hoc: en lugar de dejar que el LGBM prediga
`lambda_home`/`lambda_away` solo con features históricas, se combina esa
lambda con la lambda implícita en las cuotas 1X2 del mercado (Egidi, Pauli &
Torelli 2018, variante puntual no bayesiana):

    lambda_final = w * lambda_hist + (1 - w) * lambda_odds

- `lambda_hist`: predicción del pipeline LGBM (lambda_home / lambda_away).
- `lambda_odds`: derivada de las cuotas 1X2 del mercado vía Shin fair
  (elimina el margen asimétrico del bookmaker) y la transformación
  `lambda_home = -log(P(D)+P(A))`.
- `w` (por liga, y distinto para home/away): peso del componente histórico,
  estimado fuera de muestra (OOF) minimizando Brier 1×2.

## 2. Temporalidad: cuota de apertura vs cuota de cierre

Regla del proyecto: **no introducir leakage temporal ni usar datos posteriores
al partido.** La cuota de **cierre** (Pinnacle close) solo existe después de
que el mercado cierra; usarla como `lambda_odds` *en producción* sería usar
información que el apostador no tiene al decidir. Por eso:

- **Backtest del informe (default): cuota de APERTURA** (`mkt_open_*`), que
  existe antes del partido y es la que refleja el consenso inicial del
  mercado. Es la elección conservadora: no requiere el cierre y no filtra
  información futura dentro de la predicción.
- Si falta apertura en una fila (cobertura ~97-100 % en las 5 ligas), se usa
  Pinnacle como fallback y se contabiliza en `n_odds_fallback`.
- `--odds-source pinnacle` existe solo como **diagnóstico** (cuánto ganaría
  la fusión si se pudiera usar el cierre), pero **no es lo que se activa en
  producción**.
- El scan solo fusiona con las cuotas que tiene **en el momento de apostar**
  (apertura si `open-odds` está activo, si no las cuotas actuales ex-ante).
  Nunca usa cierre.

`FEATURE-002/DATA-004` añadieron `f_prob_mkt_close` como **feature directa**
del LGBM. Eso es distinto: el LGBM usa la distribución del dataset de
entrenamiento (donde la feature de cierre tiene la temporalidad histórica
permitida del pipeline) para aprender señal; aquí `lambda_odds` es una
**fuente de predicción adicional** en el momento de apostar, y en backtest
usa la apertura para no requerir el cierre.

## 3. Integración en producción (opt-in por liga)

1. **Módulo nuevo** `edgebet/models/lambda_fusion.py`:
   - `lambda_from_odds(odds_h, odds_d, odds_a)` → `(lambda_home, lambda_away)`
     vía `_shin` + `odds_prob_to_lambda`.
   - `fuse_lambdas(lh_hist, la_hist, lh_odds, la_odds, w_h, w_a)` → fusión.
   - `estimate_fusion_weights_oof(...)`: grid 2D `w_h × w_a` en [0, 1.15]
     minimizando Brier 1×2 OOF con la matriz DC (`_dc_probs_batch`, o Mar-Co
     si se pasa `mar_co_theta`).
   - `resolve_lambda_fusion(edge_config, league)` → `(w_h, w_a)` o `None`
     (gate opt-in).
   - `lambda_fusion_oos_report(...)`: genera `reports/lambda_fusion_compare.json`.

2. **Scan** (`edgebet/cli/scan.py`): tras `_predict_X`, si
   `edge_config[liga].lambda_fusion_enabled=true` y existen pesos, aplica la
   fusión con las cuotas ex-ante del partido; con el default (`false`) la
   salida es **idéntica** (regresión garantizada, patrón MODEL-041/042).

3. **Persistencia**: `persist_lambda_fusion_to_edge_config` escribe
   `lambda_fusion_w_h`, `lambda_fusion_w_a`, métricas Brier y
   `lambda_fusion_updated` en el dict de cada liga de `reports/edge_config.json`
   y garantiza `lambda_fusion_enabled=false`. **Nunca activa la fusión**; la
   activación es manual (gate MODEL-001).

## 4. Evidencia OOS (2026-09-05)

`make lambda-fusion-report` (walk-forward: train = todas las temporadas salvo
la última, test = última; lambdas del LGBM de producción guardado sobre las
features procesadas — misma resolución que `make scan`, sin reentrenar;
`lambda_odds` desde cuotas de APERTURA vía Shin; `w_h/w_a` por grid 2D Brier
sobre train).

| Liga | w_h | w_a | Brier hist (test) | Brier fusión (test) | ΔBrier | Decisión |
|---|---|---|---|---|---|---|
| laliga | 0.75 | 0.70 | 0.56056 | 0.56029 | **-0.00028** | CANDIDATE |
| premier | 0.80 | 0.80 | 0.61685 | 0.61296 | **-0.00389** | CANDIDATE |
| seriea | 0.70 | 0.75 | 0.60364 | 0.59598 | **-0.00766** | CANDIDATE |
| bundesliga | 0.95 | 0.95 | 0.57650 | 0.57534 | **-0.00116** | CANDIDATE |
| ligue1 | 0.80 | 0.80 | 0.60048 | 0.59691 | **-0.00357** | CANDIDATE |
| **media** | 0.80 | 0.80 | — | — | **-0.00331** | gate=PASS |

- `summary`: `n_leagues=5`, `n_fusion_better=5`, `n_hist_better=0`,
  `mean_delta_brier=-0.003312`, `gate=PASS`.
- Mejora concentrada en los tramos underdog [2.5-3.5) y [3.5-99) (el
  diagnóstico los señalaba como la pérdida sistemática): p.ej. seriea
  [3.5-99) 0.59203 → 0.57534, ligue1 [2.5-3.5) 0.71136 → 0.70180.
- La ganancia en laliga (−0.00028) está dentro del rango de ruido; el resto
  de ligas mejora de forma consistente.
- NOTA: premier/seriea/bundesliga/ligue1 usan el fallback del modelo LaLiga
  (`edgebet_model_clean`) — no tienen modelo dedicado en este entorno (misma
  limitación documentada en MODEL-041/§7). La comparación fusión-vs-hist es
  honesta porque ambas comparten las mismas lambdas.

`ΔBrier = brier_fusion - brier_hist`: negativo → la fusión mejora
(CANDIDATE); positivo → no cambiar (DONT_SWITCH, gate MODEL-001).

## 4b. Validación con modelos dedicados por liga (MODEL-045, 2026-09-05)

Se entrenaron modelos dedicados (LGBM clean, 10 seeds, `make train`) para las
5 ligas objetivo: `edgebet_model_seriea`, `edgebet_model_premier`,
`edgebet_model_ligue1`, `edgebet_model_bundesliga` y `edgebet_model_clean`
(LaLiga, que es el modelo propio de esa liga). Se re-ejecutó
`lambda-fusion-report` sobre la **misma temporada de test completa (2526)** que
el informe de MODEL-044. Método nuevo: el test es la última temporada COMPLETA
(≥100 filas); una temporada actual/parcial al final (p.ej. 2627 con 9-31
filas) se descarta por completo — no sirve de test por su tamaño y no entra en
train para no filtrar datos posteriores al test (leakage temporal).

| Liga | modelo | w_h | w_a | Brier hist (2526) | Brier fusión (2526) | ΔBrier vs fallback MODEL-044 | Decisión |
|---|---|---|---|---|---|---|---|
| seriea | edgebet_model_seriea | 0.95 | 0.85 | 0.57239 | 0.57371 | **+0.00131** (−0.00766 fallback) | DONT_SWITCH |
| premier | edgebet_model_premier | 0.95 | 0.90 | 0.59962 | 0.59892 | **−0.00070** (−0.00389 fallback) | CANDIDATE (ruido) |
| ligue1 | edgebet_model_ligue1 | 0.85 | 0.80 | 0.57808 | 0.57748 | **−0.00060** (−0.00357 fallback) | CANDIDATE (ruido) |
| laliga | edgebet_model_clean | 0.80 | 0.75 | 0.55767 | 0.55781 | **+0.00014** (−0.00028 fallback) | DONT_SWITCH |
| bundesliga | edgebet_model_bundesliga | 0.90 | 0.95 | 0.52772 | 0.52795 | **+0.00022** (−0.00116 fallback) | DONT_SWITCH |
| **media** | — | 0.89 | 0.85 | — | — | **+0.00008** (−0.00331 fallback) | gate=CONDITIONAL |

- `summary`: `n_leagues=5`, `n_fusion_better=2`, `n_hist_better=3`,
  `mean_delta_brier=+0.00008`, `gate=CONDITIONAL`.
- Los pesos óptimos suben hacia 0.85-0.95: con el modelo dedicado la lambda
  histórica ya domina y la lambda de mercado aporta poco (el fallback estaba
  peor calibrado y dejaba más margen a la fusión).
- Segmentos (Brier por tramo de cuota del local, mismo esquema que el informe):
  - seriea: la fusión **empeora** los underdogs [2.5-3.5) +0.0029 y [3.5-99)
    +0.0059 — justo los tramos que MODEL-044 señalaba como ganancia.
  - premier: mejora [1.0-1.5) −0.0018 y [2.5-3.5) −0.0039, empeora [1.5-2.5)
    +0.0012.
  - ligue1: mejora [1.0-1.5) −0.0062 y [2.5-3.5) −0.0012, empeora [3.5-99)
    +0.0046.
  - laliga/bundesliga: Δ global ≈ 0 (ruido), con segmentos a favor y en contra.
- Conclusión: la ganancia de MODEL-044 era en gran medida un artefacto del
  modelo fallback; con el modelo de producción (dedicado) la fusión no aporta
  mejora significativa ni consistente → **no se activa ninguna liga**.

## 5. Decisión

**`lambda_fusion_enabled = false` (NO se activa por defecto).** El informe OOS
inicial (MODEL-044, con modelo fallback `edgebet_model_clean`) mostraba mejora
en las 5 ligas (gate=PASS, ΔBrier medio −0.00331), así que la fusión era
**CANDIDATE**; siguiendo el patrón MODEL-041/042 la palanca quedó en `false`
hasta validar con modelos dedicados por liga.

**Validación con modelos dedicados (MODEL-045): la mejora NO se mantiene.**
Tras entrenar modelos dedicados para las 5 ligas y re-ejecutar el informe sobre
la misma temporada de test completa (2526), el ΔBrier medio pasa de −0.00331 a
**+0.00008** (gate=CONDITIONAL, 2/5 CANDIDATE y 3/5 DONT_SWITCH). Seriea —la
candidata más fuerte con fallback (−0.00766)— **invierte el signo** (+0.00131,
la fusión ahora empeora, también en los tramos underdog que motivaban la
palanca). Premier (−0.00070) y ligue1 (−0.00060) quedan dentro del ruido
(±0.003-0.005) y con segmentos en contra (ligue1 [3.5-99) +0.0046, premier
[1.5-2.5) +0.0012). La activación NO se realiza (decisión 2026-09-05).

Razones de la no-activación (gate MODEL-001, primera palanca de modelo en
producción, rigor máximo):

1. Con el modelo dedicado de cada liga (lo que producción ejecuta hoy), la
   fusión no mejora de forma significativa ni consistente: Δ medio ≈ 0 y las
   dos ligas CANDIDATE están dentro del ruido con segmentos en contra.
2. La ganancia de MODEL-044 era en buena medida un artefacto del modelo
   fallback (mal calibrado a mercado): al sustituirlo por el modelo dedicado,
   la lambda histórica ya captura la señal y el margen que podía aportar la
   lambda de cuotas desaparece (w óptimos suben hacia 0.85-0.95).
3. Los pesos re-persistidos (0.80-0.95) son los del modelo dedicado; quedan
   documentados en `reports/edge_config.json` por si una revisión futura con
   más temporadas de test cambia el veredicto. La activación es manual:

```json
{
  "laliga": { "...claves existentes...", "lambda_fusion_enabled": true,
              "lambda_fusion_w_h": 0.75, "lambda_fusion_w_a": 0.70 }
}
```

`make lambda-fusion-report` nunca lo activa automáticamente.

## 6. Cómo ejecutar

```bash
make lambda-fusion-report --leagues laliga,premier,seriea,bundesliga,ligue1
# diagnóstico con cuota de cierre (NO leakage-clean; no activar producción con esto)
uv run python tasks.py lambda-fusion-report --leagues laliga --odds-source pinnacle
```

Desde MODEL-045 el informe usa como test la última temporada COMPLETA
(≥100 filas): una temporada actual/parcial al final del dataset se descarta
por completo (ni test ni train), evitando evaluar sobre ruido y filtrar datos
posteriores al test.

## 7. Tests

- `tests/test_lambda_fusion.py`:
  - `lambda_from_odds` consistente con `_shin` + `odds_prob_to_lambda`, contrato
    arrays/escalar, determinista.
  - `fuse_lambdas`: `w=1` idéntico a hist, `w=0` idéntico a odds, valores
    positivos, pesos por lado independientes, pesos >1 permitidos hasta 1.15,
    rechazo fuera de rango y lambdas no positivas.
  - `estimate_fusion_weights_oof`: con fixture sintético los pesos son finitos,
    en rango, deterministas y favorecen odds cuando hist es ruido.
  - `resolve_lambda_fusion`: flag false/ausente → None (regresión del scan);
    flag true + pesos → devuelve pesos; pesos no finitos → None.
  - `lambda_fusion_oos_report` con fixture sintético (monkeypatch de
    `_fusion_dataset`): escribe el informe, persiste pesos, nunca activa el
    flag, y el meta documenta temporalidad APERTURA.
- `tests/test_tasks_cli.py`: dispatch de `lambda-fusion-report`
  (default `opening` y `--odds-source pinnacle`).

## 8. Limitaciones y trabajo futuro

- La evidencia del informe usa la **matriz DC cruda** (`_dc_probs_batch` con
  rho MLE de train), no la cascada completa de calibración de producción
  (isotónica, draw model, stacking, temperature, tail). La dirección del
  ΔBrier es informativa, pero la magnitud final puede diferir al pasar por
  `_dc_probs_calibrated`. En MODEL-045 esto es secundario: con el modelo
  dedicado la fusión no mejora ni siquiera en la métrica cruda (Δ medio
  ≈ 0), así que no hay mejora que validar en cascada; si una revisión futura
  volviera a ver CANDIDATE claro, habría que confirmarlo con `make scan` con
  y sin `lambda_fusion_enabled` (comparando las probs 1X2 del scan en las
  mismas filas) antes de activar.
- Las lambdas del pipeline sobre la temporada test son in-sample del LGBM
  (el modelo guardado se entrenó con toda la historia). El ΔBrier sigue
  siendo honesto para comparar fusión vs baseline porque **ambas comparten
  exactamente las mismas lambdas** y `w` solo se ajusta con temporadas
  anteriores a la test. Con los modelos dedicados recién entrenados esto es
  si cabe más exigente para la fusión: el modelo ya vio la temporada test en
  train, deja menos margen y el ΔBrier puede infravalorar la fusión; aun así,
  el veredicto es no-activar por falta de señal, no por exceso de exigencia.
- El peso `w` es un escalar por liga (y por lado), sin segmentación por
  tramo de cuota; los `segments_hist`/`segments_fusion` del informe permiten
  detectar si la ganancia se concentra en un tramo (en MODEL-045 los
  segmentos son inconsistentes entre ligas, refuerzan el no-activar).
- MODEL-045 quedan **modelos dedicados entrenados** para las 5 ligas objetivo
  (antes usaban el fallback `edgebet_model_clean`). `make scan`/`make audit`
  ya resuelven el modelo propio por liga (véase `load_models_and_history`).
- Modelos entrenados (2026-09-05, `make train`, 10 seeds): seriea 155s,
  premier 225s, ligue1 364s, bundesliga 249s, laliga 170s.
- `--odds-source pinnacle` muestra cuánto ganaría la fusión con cierre, pero
  **no** es leakage-clean y no debe usarse como criterio de activación.