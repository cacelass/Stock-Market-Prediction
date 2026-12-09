# CAL-010 — Tail calibration por cuantiles de probabilidad

**Ticket GEAS:** `d5543c34-e6be-4369-a7fd-0ce20e76f665`
**Fecha:** 2026-11-22
**Estado:** cerrado como **no conectado** (diagnóstico reproducible)
**Evidencia:** `reports/cal010_tail_quantile.json` · `tests/test_cal010.py`
**Código:** `experiments/cal010_tail_quantile.py`

## 1. Hipótesis

CAL-007 midió sobreconfianza de +5…+9 pp en la cola de la selección. Si esa
sobreconfianza es un fenómeno local de los tramos altos de probabilidad, un
Platt distinto por cuantil de `max(p)` debería corregirla mejor que un único
Platt global, que mezcla la cola con el resto de la distribución. La hipótesis
es falsable: si el tail no mejora Brier **y** log-loss OOS con IC95 que excluya
0, no se conecta.

## 2. Datos y diseño (predeclarado)

| Pieza | Decisión |
|---|---|
| Entrada | `prob_home_raw/draw/away` de `reports/oof_preds_<liga>.parquet` (OOF P0-WF-PURGE, 8 ligas). `prob_*_cal` **no** se usa como entrada. |
| Split | Walk-forward por `fold_id`: para cada k ≥ 2, train = folds < k, test = fold k. Sin `fold_id` o <3 folds: 60/40 temporal por `date`. |
| Base | Platt multinomial global sobre `log p` (`LogisticRegression`, C=1e6), ajustado solo en train. |
| Tail | 5 bins por cuantiles de `max(p)` calculados en train; un Platt por bin. Fallback al global si el bin tiene n < 200 o le falta alguna clase. |
| Métricas | Brier 1X2/3 (`brier_3way`), log-loss y ECE (10 bins), por liga y pooled. |
| Incertidumbre | Block bootstrap semanal pareado de Δ(tail − base), 1.000 réplicas, seed 42, ≥5 bloques. Pooled con bloques `liga|semana ISO`. |
| Decisión | Conectar solo si ΔBrier y Δlog-loss tienen IC95 superior < 0 en ≥6/8 ligas, y ΔECE pooled ≤ 0,005 y ninguna liga supera +0,005. |

El fold 1 no se evalúa porque no tiene train previo: el OOS empieza en el fold 2.
En bundesliga, bundesliga2 y ligue1 el primer fold evaluado tiene <1.000 filas
de train y todos sus bins caen al global; esas filas son neutras por diseño.

## 3. Resultados OOS

Base = Platt global; tail = Platt por cuantil. Δ = tail − base (negativo sería
mejora). N total = 69.974 partidos OOS.

| Liga | n | Brier/3 base | Brier/3 tail | ΔBrier | IC95 ΔBrier | Δlog-loss | ΔECE |
|---|---:|---:|---:|---:|---|---:|---:|
| laliga | 37.925 | 0,199187 | 0,199555 | +0,000367 | [+0,000230, +0,000512] | +0,002125 | +0,00234 |
| laliga2 | 6.521 | 0,209846 | 0,211200 | +0,001354 | [+0,000675, +0,002007] | +0,007195 | +0,00686 |
| bundesliga | 3.060 | 0,196256 | 0,196970 | +0,000715 | [−0,000016, +0,001494] | +0,004253 | +0,00275 |
| bundesliga2 | 3.451 | 0,212036 | 0,213288 | +0,001252 | [+0,000367, +0,002113] | +0,006515 | −0,00631 |
| premier | 3.650 | 0,191145 | 0,192021 | +0,000875 | [−0,000146, +0,001857] | +0,063538 | +0,00991 |
| championship | 8.161 | 0,209626 | 0,211645 | +0,002020 | [+0,001292, +0,002811] | +0,008479 | +0,01569 |
| ligue1 | 3.588 | 0,197417 | 0,198690 | +0,001273 | [+0,000576, +0,002008] | +0,005835 | −0,01235 |
| seriea | 3.618 | 0,190110 | 0,191741 | +0,001631 | [+0,000636, +0,002645] | +0,011901 | +0,00743 |
| **pooled** | **69.974** | **0,200924** | **0,201773** | **+0,000849** | **[+0,000690, +0,001021]** | **+0,007547** | **+0,00191** |

**0/8 ligas** mejoran Brier y log-loss con IC95<0. El tail **empeora** ambas
métricas en las 8 ligas; en 6 de 8 el IC95 de ΔBrier queda enteramente por
encima de 0. La ECE pooled sube +0,00191 (dentro del umbral), pero 4 ligas
superan +0,005 (championship, premier, seriea, laliga2).

### Diagnóstico del fallo

1. **Cuasi-separación en bins pequeños.** El Platt hereda `C=1e6`. En bins de
   ~200 filas la regresión puede separar casi perfectamente y asignar
   `p_true ≈ 1e-12` a partidos cuya probabilidad raw era ~0,1. En premier eso
   dispara Δlog-loss a +0,0635 (5 filas con log-loss 27,6); el Brier, acotado,
   se mueve menos (+0,000875). El fallo no es del block bootstrap: es del
   calibrador por bin.
2. **Más parámetros, menos datos por parámetro.** El Platt global ajusta 3
   clases con todo el train; el tail ajusta 5 × 3 con un quinto de los datos.
   La ganancia potencial en sesgo no compensa la varianza OOS.
3. **Cambio de distribución de `max(p)` entre train y test.** Los edges se
   fijan en train; la fracción de test por encima del P80 de train varía
   ~0,16–0,32 entre folds, así que parte del test cae en un tramo cuyo
   calibrador se ajustó con otra mezcla.

### Sensibilidad: regularización C=1,0

Para separar «la idea no aporta» de «C=1e6 sobreajusta», se repitió el diseño
completo con `C=1,0` en base y tail (diagnóstico secundario, **no** entra en la
decisión):

| Métrica pooled | Δ (tail − base) | IC95 |
|---|---:|---|
| Brier/3 | +0,000460 | [+0,000338, +0,000587] |
| log-loss | +0,002377 | [+0,001783, +0,002993] |
| ECE | +0,00203 | — |

La regularización reduce el desastre de log-loss (de +0,00755 a +0,00238),
pero el tail **sigue empeorando Brier y log-loss** con IC95 que excluye 0. La
conclusión no depende del `C` elegido: el Platt por cuantil no aporta en OOS.

## 4. Decisión

**No conectar.** Se cumple la condición de parada predeclarada: 0/8 ligas
mejoran con IC95<0 (se exigían ≥6/8) y la ECE empeora en 4 ligas. El código
queda como experimento reproducible, fuera del pipeline.

**Impacto: empeora.** ΔBrier pooled +0,000849 con IC95 [+0,000690, +0,001021]
y Δlog-loss +0,007547; no es ruido, es una degradación pequeña pero consistente.
El "no" medido evita que una futura sesión vuelva a probar el mismo diseño sin
regularización.

## 5. Limitaciones

- Platt es log-lineal en `p`; el diseño no prueba variantes no paramétricas
  (isotónica por bin, beta por bin) ni un shrinkage global→bin.
- Los bins son cuantiles de la distribución OOF de cada fold de train; con
  otra partición o otro modelo base los edges cambian.
- `fold_id` 1 no se evalúa; el OOS empieza en el fold 2 y no cubre el tramo
  más antiguo de cada liga.
- El block bootstrap semanal no modela dependencia entre ligas; en pooled se
  usan bloques `liga|semana` para conservar esa estructura, pero no corrige
  correlación residual.
- ECE es diagnóstico (10 bins, no scoring rule); la decisión se basa en Brier
  y log-loss.
- Resultado OOF de investigación: **no** está cableado en `scan`, `train`,
  `feature_store`, dashboard ni modelos. No se tocó producción.

## 6. Reproducir

```bash
uv run pytest tests/test_cal010.py -q --no-cov
uv run python experiments/cal010_tail_quantile.py
```

El script tarda ~40 s (8 ligas × walk-forward × 2 variantes de regularización)
y escribe `reports/cal010_tail_quantile.json`.
