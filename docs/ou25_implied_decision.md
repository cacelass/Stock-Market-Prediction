---
type: referencia
status: active
created: 2026-11-20
tags:
  - edgebet
  - market-013
  - feature-ablation
  - ou25
---

# Decisión sobre `f_ou25_implied` (MARKET-013)

> [!success] Estado 2026-11-20
> Ablación OOS completada: 7 ligas, 19.244 partidos fuera de muestra, 8 folds
> walk-forward por temporada. **La feature no demuestra aporte relevante**:
> ΔBrier(sin−con) = +0,00092, IC95 [−0,00008, +0,00193]: **no supera el
> criterio de relevancia** (|Δ| > 0,001 e IC95 que excluya 0). Decisión:
> **eliminar**. MARKET-013 no tocó producción; **MODEL-055 la ejecutó** y el
> gate MODEL-001 la aceptó en 8/8 ligas (ver «Ejecución en producción»).
> Evidencia en `reports/ou25_implied_ablation.json` y
> `reports/model055_retrain.json`.

> [!info] Qué se mide
> `f_ou25_implied` es la probabilidad implícita de over 2.5 goles en la
> apertura. Solo existe desde 2019/20: **52,36 % de NaN medido** en el parquet
> actual de laliga/bundesliga/premier (52,8 % en la descripción inicial; las
> temporadas 2011/12–2018/19 son 100 % NaN).
> Desde 2019/20 la cobertura es ~100 %, así que el NaN es un problema de
> mezcla en entrenamiento, no de disponibilidad operativa actual.

## Hipótesis

Si `f_ou25_implied` aporta información incremental, quitarla del contrato
debe empeorar Brier, log-loss y RPS de forma relevante fuera de muestra. Si
el empeoramiento no supera el ruido, la feature no aporta y debe salir del
contrato (o, como mínimo, no defenderse por «está en el modelo»).

Hipótesis secundaria: imputar los NaN con la mediana de train (en vez de
dejar el NaN nativo de LightGBM) recupera la información de las temporadas
sin cuota O/U y mejora al baseline.

## Datos y diseño

- **Ligas**: las 8 del pipeline. `laliga2` se salta porque
  `f_ou25_implied` ya no está en su contrato limpio (podada por importancia
  cero en producción). Quedan 7 ligas.
- **Features**: contrato de producción
  `get_feature_columns(df, league, use_optimal=True)` filtrado con
  `get_clean_features`. No se usa el modelo guardado (sería in-sample).
- **Modelo proxy**: `LGBMClassifier` multiclase 1X2 directo con los mismos
  features y labels (`H=0, D=1, A=2`). No es el two-stage Poisson de
  `train_clean`; se elige para aislar la contribución de la feature con un
  coste viable (7 ligas × 8 folds × 3 variantes). Los Brier absolutos no son
  comparables con los de producción.
- **Walk-forward**: folds expansivos por temporada. Train = todas las
  temporadas anteriores; test = la siguiente. El mismo fold para las tres
  variantes. Solo se evalúan temporadas con cobertura de la feature ≥ 50 %
  (2019/20 a 2026/27), que es donde la decisión es operativa.
- **Variantes**:
  - `con`: feature tal cual (NaN nativo de LightGBM).
  - `sin`: `f_ou25_implied` fuera del contrato.
  - `imputada`: NaN de train y test rellenados con la mediana de **train**
    (fallback 0,5 si la columna es todo NaN en train, como en el fold
    2019/20). El test nunca participa en la mediana. **La imputación cubre
    toda la matriz numérica, no solo `f_ou25_implied`**; el delta
    `imputada − con` es un bundle global, no el efecto aislado de imputar
    esta feature.
- **Métricas**: Brier, log-loss, RPS y classwise-ECE. Diferencia pareada por
  partido `variante − con` (positiva = la variante empeora) con block
  bootstrap por semana ISO (IC95, 1.000 réplicas).
- **Umbral de relevancia**: |Δ| > 0,001 en Brier y log-loss/RPS, con IC95 que
  excluya 0. Es el mismo criterio de «tamaño del efecto» de `AGENTS.md`:
  diferencias de 1e-4 son ruido operativo.

## Resultados

### Agregado (7 ligas, n = 19.244)

| Variante | Brier | Log-loss | RPS | ECE |
|---|---:|---:|---:|---:|
| `con` | 0,61262 | 1,02644 | 0,20969 | 0,03951 |
| `sin` | 0,61354 | 1,02786 | 0,21003 | 0,04129 |
| `imputada` | 0,61247 | 1,02611 | 0,20968 | 0,03839 |

Deltas pareados frente a `con` (positivo = peor):

| Δ | Brier | Log-loss | RPS |
|---|---:|---:|---:|
| `sin − con` | +0,00092 [−0,00008, +0,00193] | +0,00143 [−0,00026, +0,00313] | +0,00034 [−0,00004, +0,00072] |
| `imputada − con` | −0,00016 [−0,00130, +0,00106] | −0,00033 [−0,00215, +0,00156] | −0,00001 [−0,00046, +0,00045] |

Lectura: el punto de `sin − con` cae del lado de «la feature ayuda» (+0,0009
Brier, +0,0014 log-loss), pero **el IC95 incluye 0 y no supera el criterio de
relevancia** (|Δ| > 0,001 e IC95 que excluya 0). Los puntos de laliga,
bundesliga2 y ligue1 sí superan 0,001, pero su IC95 cruza 0. La imputación
global de la matriz queda plana: no mejora ni empeora de forma medible; no se
probó una imputación específica de `f_ou25_implied`.

### Por liga

| Liga | n | ΔBrier `sin−con` [IC95] | ΔBrier `imputada−con` [IC95] | Decisión |
|---|---:|---|---|---|
| laliga | 2.779 | +0,00240 [−0,00007, +0,00489] | −0,00047 [−0,00305, +0,00220] | eliminar |
| bundesliga | 2.223 | −0,00055 [−0,00405, +0,00272] | −0,00299 [−0,00650, +0,00033] | eliminar |
| bundesliga2 | 2.241 | +0,00219 [−0,00190, +0,00638] | +0,00436 [−0,00003, +0,00864] | eliminar |
| premier | 2.760 | −0,00008 [−0,00315, +0,00287] | +0,00010 [−0,00286, +0,00303] | eliminar |
| seriea | 2.770 | +0,00030 [−0,00299, +0,00336] | −0,00233 [−0,00553, +0,00093] | eliminar |
| ligue1 | 2.427 | +0,00265 [−0,00076, +0,00560] | +0,00212 [−0,00123, +0,00478] | eliminar |
| championship | 4.044 | +0,00008 [−0,00171, +0,00183] | −0,00094 [−0,00284, +0,00117] | eliminar |

No hay ninguna liga con mejora o empeoramiento **relevante** al quitar la
feature. Los signos cambian según la liga: señal de ruido, no de efecto
estable. Los puntos de laliga (+0,0024), bundesliga2 (+0,0022) y ligue1
(+0,0027) superan 0,001, pero su IC95 cruza 0; en el resto el punto es menor.
El pooled queda en +0,00092, por debajo del criterio de relevancia.

## Decisión

**Eliminar `f_ou25_implied` del contrato de features** (propuesta; este
ticket no modifica producción).

Justificación con la regla de impacto:

1. Quitar la feature **no empeora** Brier/log-loss/RPS de forma relevante:
   ΔBrier +0,00092 con IC95 que incluye 0; no supera el criterio de
   relevancia (|Δ| > 0,001 e IC95 que excluya 0). En 7/7 ligas el IC95
   incluye 0.
2. La **imputación global de la matriz** (no solo de `f_ou25_implied`) **no
   mejora** al baseline: ΔBrier −0,00016 con IC95 que incluye 0. No se probó
   una imputación específica de esta feature; no hay evidencia para sustituir
   el NaN nativo por la mediana.
3. Por tanto, la feature no aporta información incremental demostrable. Se
   propone eliminarla del contrato (`get_feature_columns`) y reentrenar en un
   ticket de producción separado, verificando el gate de Brier de `train`.

## Limitaciones

- **Proxy, no producción**: el `LGBMClassifier` multiclase directo no es el
  two-stage Poisson de `train_clean`; los Brier absolutos no son comparables
  con los del modelo guardado. La comparación relativa entre variantes sí es
  válida porque comparten folds, features y labels.
- **Ventana moderna**: solo se evalúan temporadas con la feature disponible
  (2019/20–2026/27). No se mide el comportamiento en las temporadas 100 %
  NaN (2011/12–2018/19); ahí `con` e `imputada` solo cambian el tratamiento
  del NaN en entrenamiento, que es justo lo que se compara en los folds
  modernos.
- **Block bootstrap por semana**: captura dependencia intra-semana, no
  correlación entre ligas ni dependencia entre temporadas. Los 8 bloques de
  temporada son pocos para un bootstrap por temporada; por eso se usa la
  semana ISO.
- **Un solo proxy y un solo criterio**: no se probaron otros modelos ni
  semillas. El criterio de relevancia (|Δ| > 0,001 e IC95 que excluya 0) se
  fijó antes de mirar resultados; no se ajustó después.
- **Sin corrección FDR entre ligas**: los deltas por liga no se ajustan por
  multiple testing; la conclusión se apoya en el pooled y en 7/7 IC95 que
  cruzan 0, no en una liga concreta.
- **Sin cambio de producción**: el ticket prohíbe tocar `feature_cols` y los
  modelos. La decisión queda documentada y lista para un follow-up.

## Impacto

**Impacto:** no aplica/no conecta — la feature no demuestra aporte OOS. El
ΔBrier pareado `sin−con` es +0,00092 con IC95 [−0,00008, +0,00193] y **no
supera el criterio de relevancia** (|Δ| > 0,001 e IC95 que excluya 0); los
puntos de laliga/bundesliga2/ligue1 sí superan 0,001, pero sus IC95 cruzan 0.
La imputación global de la matriz tampoco mejora (Δ −0,00016, IC95 [−0,00130,
+0,00106]). No se conecta ni se cambia producción en MARKET-013.

## Ejecución en producción (MODEL-055)

**Contrato.** `f_ou25_implied` sale de `get_feature_columns()` (1X2) y se
añade a `MARKET_EXCLUDED_FEATURES`, así que `get_clean_features()` tampoco la
devuelve aunque un caller le pase la columna. La feature **sigue generándose**
en `feature_impl.py` y **sigue en el parquet** y en
`feature_availability.py`: no se borra, solo deja de entrar al modelo.

**DrawModel fuera de alcance.** `DRAW_FEATURES` no se modifica: MARKET-013
midió 1X2, no empate. Como `train_clean` le pasa el contrato limpio, sin un
ajuste explícito el DrawModel habría perdido la feature de facto; se le pasa
`f_ou25_implied` como feature específica de empate para no cambiar ese modelo
sin evidencia. Los `*_draw.joblib` guardados la incluyen (10–27 features de
empate según liga).

**Reentrenamiento y gate.** 8 modelos individuales + el multi-liga, con el
contrato nuevo y el gate MODEL-001 de producción (`save_clean_model`), sin
`--fast`. **Ninguna liga quedó bloqueada**: las 9 runs tienen
`blocked=false` y los `meta.json` guardados ya no declaran la feature
(`reports/model055_retrain.json`).

> La primera pasada comparó cada candidato contra el activo previo. Tras
> conservar la feature en el DrawModel se repitió el train; la tabla y el
> informe usan los **modelos finales**, que son los que quedan guardados.
> Solo `seriea` y `championship` movieron métricas entre pasadas; el resto
> fue idéntico.

| Liga | Brier nuevo | ΔBrier vs activo | Δlog-loss | ΔRPS | ECE | Gate |
|---|---:|---:|---:|---:|---:|---|
| laliga | 0,21348 | −0,00003 | +0,00044 | +0,00009 | 0,03592 | guardado |
| laliga2 | 0,23820 | −0,00056 | −0,00153 | −0,00043 | 0,03012 | guardado |
| bundesliga | 0,21915 | −0,00038 | −0,00077 | −0,00024 | 0,01880 | guardado |
| bundesliga2 | 0,23828 | −0,00002 | +0,00009 | +0,00006 | 0,03157 | guardado |
| premier | 0,21021 | −0,00004 | −0,00015 | −0,00003 | 0,02498 | guardado |
| seriea | 0,20204 | −0,00013 | +0,00096 | +0,00014 | 0,02000 | guardado |
| ligue1 | 0,21847 | +0,00027 | +0,00085 | +0,00020 | 0,01644 | guardado |
| championship | 0,23603 | −0,00003 | −0,00034 | −0,00006 | 0,03888 | guardado |
| multi-liga | 0,22113 | −0,00002 | −0,00029 | −0,00001 | 0,02108 | guardado |

> Δ = modelo final − modelo activo **previo a MODEL-055** (el que producción
> servía). En las 7 ligas donde la segunda pasada reprodujo el mismo modelo,
> coincide con el `delta_vs_active` de la **primera** pasada (la que comparó
> contra el activo previo); el registro de la segunda pasada marca
> `delta_vs_active = 0` porque compara contra el modelo ya guardado. En
> `seriea` y `championship` la segunda pasada movió métricas: el Δ de esta
> tabla contra el activo previo es −0,00013 y −0,00003, mientras que los
> registros comparan contra el modelo de la primera pasada (−0,00032 y
> −0,00010 en la primera; +0,00019 y +0,00007 en la segunda).

Lectura: todos los deltas están muy por debajo de la tolerancia de bloqueo
(≈0,005 en Brier/RPS y ≈0,023 en log-loss; el ECE se registra pero no
bloquea). El signo cambia por liga y el tamaño es de 1e-4 (máximo ≈0,001
en log-loss), consistente con MARKET-013: quitar la feature no mejora ni
empeora de forma medible. El
`n_features` de cada meta puede bajar más de una columna porque el
reentrenamiento aplica el auto-prune de importancia cero que ya existía; no
es un efecto adicional de este ticket.

**Evidencia estadística.** La comparación es el gate MODEL-001 OOF contra el
modelo activo, más la ablación pareada de MARKET-013 (block bootstrap sobre
un proxy walk-forward). No se repite un block bootstrap contra producción
porque `reports/oof_preds_*` se sobrescribe en cada `train`; para futuros
reentrenos, archivar esas OOF antes de sustituir el activo permitiría el
bootstrap pareado.

**Decisión final.** Contrato 1X2 sin `f_ou25_implied` conectado en las 8
ligas y en el multi-liga. No hay modelos bloqueados que conservar. Los
modelos antiguos no se borran (`models/candidates/` sigue intacto).

**Impacto:** neutro en métricas + mejora operativa — el contrato de
producción pierde una feature sin degradación medible (9/9 gate OK;
|ΔBrier| ≤ 0,00056 frente a tolerancias ≥0,005), pero los deltas cambian de
signo por liga y no se venden como mejora de Brier. El DrawModel conserva la
feature porque su ablación no se hizo y no se cambia sin medir.

## Enlaces

- `experiments/ou25_implied_ablation.py` · `tests/test_ou25_implied_ablation.py`
- `reports/ou25_implied_ablation.json`
- `experiments/model055_retrain_report.py` · `tests/test_model055_contract.py`
- `reports/model055_retrain.json` · `reports/model_compare.json`
- `docs/ideas_investigacion.md` (entradas MARKET-013 y MODEL-055)
- Ticket `MARKET-013` (`ab759af8-4db4-4cef-b742-9d64e852546d`)
- Ticket `MODEL-055` (`c04e106c-32bd-467b-8e07-9ce52898c400`)
