# Shrinkage modelo→mercado (2026-11-16)

## Idea

Si el modelo no bate al mercado, la mejor probabilidad no es `p_model` sino una
mezcla `p = w·p_model + (1−w)·p_market`. Se optimiza `w` en train temporal y se
evalúa OOS.

## Resultado (OOF, 8 ligas)

| Liga | w* | Brier model | Brier market | Brier mixed | Δ vs model |
|---|---:|---:|---:|---:|---:|
| laliga | 0.00 | 0.5759 | 0.5715 | 0.5715 | −0.0044 |
| laliga2 | 0.10 | 0.6327 | 0.6241 | 0.6242 | −0.0085 |
| premier | 0.00 | 0.5701 | 0.5618 | 0.5618 | −0.0082 |
| seriea | 0.00 | 0.5806 | 0.5750 | 0.5750 | −0.0056 |
| bundesliga | 0.15 | 0.5905 | 0.5759 | 0.5762 | −0.0143 |
| bundesliga2 | 0.25 | 0.6298 | 0.6226 | 0.6224 | −0.0074 |
| ligue1 | 0.00 | 0.5939 | 0.5855 | 0.5855 | −0.0084 |
| championship | 0.00 | 0.6288 | 0.6223 | 0.6223 | −0.0065 |
| **Media** | — | — | — | — | **−0.0079** |

- El peso óptimo del modelo es **0.00–0.25**; el mercado gana en 5/8 ligas.
- La mezcla **nunca empeora** el Brier y lo mejora en todas.
- No genera edge: si el modelo no aporta información independiente, el
  shrinkage reduce el Brier pero el EV contra el mercado tiende a 0. Es una
  mejora de **calibración**, no de rentabilidad.

## Implementación

Opt-in en `edgebet/cli/scan.py`:

```bash
EDGEBET_MARKET_SHRINKAGE=1 make scan
```

Peso por liga en `reports/edge_config.json`:

```json
"laliga2": {"market_shrinkage_w": 0.10}
```

Default: `0.15` si no hay configuración. Sin el flag, la salida es idéntica a
la histórica.

## Decisión

- **Activar en producción** si el objetivo es Brier/calibración.
- **No activar** si el objetivo es buscar edge contra el mercado: con w bajo,
  las señales de valor desaparecen porque `p_model ≈ p_market`.
- El experimento confirma la conclusión de `references/00-objetivo.md`:
  el modelo no aporta información que el mercado no tenga.

## Variantes evaluadas (2026-11-16)

### Devig del mercado: Shin vs OO-EPC vs proportional

| Liga | Shin | OO-EPC | Proportional |
|---|---:|---:|---:|
| laliga2 | 0.625213 | **0.625206** | 0.625312 |
| premier | 0.563567 | **0.563556** | 0.563650 |
| seriea | 0.565233 | **0.565224** | 0.565436 |
| bundesliga | 0.581851 | 0.581881 | **0.581753** |

Diferencias de ~1e-5: **no merece la pena cambiar Shin**. OO-EPC y Shin
están empatados; proportional es peor en 3/4.

### Mezcla: lineal vs log-opinion pool

`p ∝ p_model^w · p_market^(1−w)` (log-pool) vs `w·p_model + (1−w)·p_market`.

| Liga | w* lineal | OOS lineal | w* log | OOS log | Δ |
|---|---:|---:|---:|---:|---:|
| laliga2 | 0.10 | 0.624208 | 0.00 | **0.624112** | −0.000096 |
| premier | 0.00 | 0.561842 | 0.00 | 0.561842 | 0.000000 |
| seriea | 0.00 | 0.574967 | 0.00 | 0.574967 | 0.000000 |
| bundesliga | 0.15 | 0.576168 | 0.03 | **0.575780** | −0.000388 |

El log-pool **nunca empeora** y mejora en 2/4. Se añade como
`EDGEBET_MARKET_SHRINKAGE=log` (lineal sigue siendo el default).
