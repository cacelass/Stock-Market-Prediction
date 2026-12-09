# MODEL-051 — xG-Skellam + isotonic (Wilkens 2026): evaluación y decisión

Fecha: 2026-09-11 · Feature: MODEL-051 · Decisión: **DONT_SWITCH (no integrar)**

## Propuesta

Wilkens (2026) propone un modelo simple de 1X2 con xG recientes + distribución
Skellam para el margen de goles, con calibración isotónica per-class que recorta
los away-win mal calibrados; reporta ROI ~10% con odds medias y ~15% con las
mejores odds en Bundesliga (11 temporadas).

Implementado en `edgebet/models/xg_skellam.py`:

- `rolling_xg_lambdas`: λ_home = ataque_local · defensa_visitante / media_liga
  (análogo λ_away), con medias móviles `shift(1)` (estrictamente pre-match) de
  `xg_home`/`xg_away` del parquet procesado.
- `skellam_1x2`: probs 1X2 = P(Skellam(λh, λa)=0), P(≥1), P(≤−1) (scipy), re-normalizadas.
- `XgSkellamModel`: `calibrate`/`fit_isotonic` (3 IsotonicRegression per-class,
  `out_of_bounds="clip"`, re-normaliza) y `predict_proba` / `predict_proba_calibrated`.

## Gate OOS (edgebet/models/eval_xg_skellam.py)

Metodología (misma que los gates del repo, p.ej. lambda_fusion):

- train = temporadas **estrictamente anteriores** al test (excluye la parcial
  posterior, p.ej. 2627 — canon de lambda_fusion.py L512-528); test = última
  temporada con ≥100 partidos (2526 en las 5 ligas; n válidas tras filtrar
  mercado/resultado: 150–210).
- Escala de liga fijada SOLO en train; el rolling usa shift(1) sobre el
  historial completo (info estrictamente pasada) para no penalizar al candidato.
- Comparación DeltaBrier contra _mercado Pinnacle apertura devigado_ (baseline
  principal de `model.scan()`) y contra _Poisson independiente rho=0 con las
  MISMAS lambdas xG_ (`_poisson_rho0_1x2`, sin prior, truncado a 9 goles) para
  aislar el efecto de la distribución Skellam.
- CANDIDATE solo si `brier_isotonic < brier_mercado − 0.005` y la isotónica
  mejora (`delta_isotonic_vs_raw < 0`).

## Evidencia (reports/skellam_xg_compare.json, tras revisión del reviewer)

| Liga      | Brier raw | Brier iso | Poisson-xG | Mercado | Δmkt_iso | Δiso_vs_raw | Δskellam−poisson | Decisión |
|-----------|----------:|----------:|-----------:|--------:|---------:|------------:|-----------------:|----------|
| bundesliga| 0.58991   | 0.58489   | 0.58991    | 0.54369 | +0.04120 | −0.00502    | 0.00000          | DONT_SWITCH |
| laliga    | 0.62643   | 0.60299   | 0.62634    | 0.56015 | +0.04283 | −0.02344    | 0.00009          | DONT_SWITCH |
| ligue1    | 0.58986   | 0.59427   | 0.58985    | 0.56475 | +0.02952 | **+0.00441**| 0.00001          | DONT_SWITCH |
| premier   | 0.64840   | 0.62743   | 0.64838    | 0.59166 | +0.03577 | −0.02097    | 0.00002          | DONT_SWITCH |
| seriea    | 0.64449   | 0.62802   | 0.64449    | 0.59292 | +0.03510 | −0.01647    | 0.00000          | DONT_SWITCH |

Nota de revisión (2026-11-20): regenerado con `sort_values(..., kind="stable")`
en `rolling_xg_lambdas`/`_team_rolling` y con la temporada de test exigiendo
cuotas válidas (se excluye la parcial 2627, sin cuotas). La decisión DONT_SWITCH
se mantiene en 5/5, pero las cifras cambian y la isotónica **empeora** en
Ligue1 (+0.0044); mejora en 4/5, no en 5/5.

## Lectura

1. **El candidato nunca supera al mercado Pinnacle apertura devigado** en
   ninguna de las 5 grandes ligas con xG real (Δ +0.0295 a +0.0428). El Brier del
   mercado basta; la brecha no la cierra ni la isotónica.
2. **La isotónica aporta en 4/5 ligas** (Δ −0.005 a −0.023), pero **empeora
   en Ligue1** (+0.0044): no es consistente en todas las ligas y no basta para
   competir.
3. **El margen Skellam es equivalente al Poisson independiente con las mismas
   lambdas** (|Δskellam−poisson| ≤ 0.0002). La elección de distribución no
   aporta nada sobre el generativo del repo (`independent_poisson_rho0`); el
   valor del candidato depende de las lambdas, no de Skellam.
4. El ROI del paper se mide contra cuotas de casa y mejores odds (no contra
   mercado devigado), y con retorno en dinero, no Brier; el gate del repo es
   Brier contra Pinnacle apertura, que es la referencia de `model.scan()`. Por
   eso el resultado no contradice el paper, pero sí muestra que no aporta
   sobre lo que ya hay integrado.

## Conclusión

**NO integrar como modelo del pipeline.** Se descarta el switch al xG-Skellam
en todas las ligas. Se conserva el código (módulo + script de gate + tests,
`tests/test_xg_skellam.py` y `tests/test_eval_xg_skellam.py`) como herramienta
de exploración y por su valor experimental: la lección útil es que la
**calibración isotónica per-class** recorta el Brier de un modelo xG crudo en
4/5 ligas (empeora en Ligue1), y que la **distribución Skellam no mejora el Poisson
independiente** — el diseño actual del pipeline (Poisson rho0 en
`validacion_oof_compare`) sigue siendo la opción recomendada para convertir
lambdas 1X2.

No se introduce leakage: la escala de liga se fija solo en train, las lambdas
usan `shift(1)` (info exclusivamente pre-match) y el split del gate excluye
las temporadas posteriores al test.