# Zonas vs mercado (v0.4.4): ¿merece la pena replicarlo?

> [!warning] Respuesta
> **No como evidencia de edge.** La tabla histórica mostraba al modelo mejor
> que Pinnacle en las 5 zonas (−0,002 a −0,005). Con datos OOS actuales el
> modelo es **peor en las 5 zonas** (+0,0041 a +0,0097, IC95 sin 0). La tabla
> antigua se generó con el holdout usado para **seleccionar** el modelo, no
> con un OOS limpio.

## Cómo se hizo la tabla v0.4.4

`edgebet/models/_auto_optimize_legacy.py`:

- Entrena con `df_inner` y calcula `compute_zone_health(va, probs_va, y_va)`
  sobre `df_holdout`.
- `ModelRegistry.record_training` decide guardar/rollback comparando
  `global_brier_delta` **en ese holdout**.
- El holdout se usa para medir **y para seleccionar** la ronda; el mejor
  resultado entre rondas es optimista.
- n por zona 280–487; deltas 0,002–0,005, del orden del ruido.

## Reproducción OOS actual

`experiments/zone_brier.py` sobre `reports/oof_preds_*.parquet` (8 ligas,
cuotas de cierre, Brier 1X2, zona por cuota del local):

| Zona | n | Brier modelo | Brier mercado | Delta | IC95 | Modelo mejor |
|---|---:|---:|---:|---:|---|---:|
| [1,0; 1,5) | 3.943 | 0,39502 | 0,38857 | **+0,00645** | [+0,00356, +0,00938] | 40,0 % |
| [1,5; 2,0) | 9.578 | 0,58471 | 0,58061 | **+0,00410** | [+0,00217, +0,00591] | 50,0 % |
| [2,0; 2,5) | 10.193 | 0,65316 | 0,64794 | **+0,00522** | [+0,00348, +0,00698] | 49,1 % |
| [2,5; 3,5) | 9.297 | 0,66769 | 0,66134 | **+0,00634** | [+0,00417, +0,00847] | 46,7 % |
| [3,5; 10) | 5.530 | 0,59647 | 0,58682 | **+0,00966** | [+0,00622, +0,01301] | 47,3 % |

Total: 38.541 partidos. **Ninguna zona se salva**; el delta es positivo y el
IC95 excluye 0 en las cinco.

## Implicación

`zone_confidence_multiplier` usa `brier_segments` de `edge_config.json` para
escalar el stake. Si esos deltas vienen de la tabla antigua/holdout, puede
estar **subiendo el stake en zonas donde el modelo es peor**. Ticket
`CAL-009` para reconciliar config vs OOS y decidir si se corrige o se
desactiva el multiplicador.

## Decisión

No se replica el método antiguo. El multiplicador zonal se audita; no se
conecta nada nuevo.

## CAL-009: reconciliación con el multiplicador zonal

`zone_confidence_multiplier` no usa el Δ puntual: `_load_zone_delta_from_meta`
prefiere `delta_ic_hi` (extremo conservador del IC). Con el `edge_config`
actual, casi todas las liga-zonas ya caen al suelo 0,1 o a 0; quedaban dos
excepciones con multiplicador por encima del suelo:

| Liga | Zona | Δ config (`delta_ic_hi`) | Mult. antes | OOS (+ liga) |
|---|---|---:|---:|---:|
| Bundesliga | [2,5; 3,5) | −0,00256 | 0,487 | +0,00946 |
| Championship | [1,3; 1,5) | −0,00015 | 0,400 | +0,00467 |

El OOS agregado de la zona (todas las ligas) es **+0,00634**; en Bundesliga
es **+0,00946** (mercado mejor): una contradicción. El audit dice que el modelo gana en la zona y el OOS dice que
pierde. Se añadió un guard en `get_zone_delta_brier`:
`max(Δ_config, Δ_OOS)` usando `reports/zone_brier.json → by_league`. El guard
solo puede **bajar** el stake, nunca subirlo.

Impacto medido sobre 38.937 partidos OOF:

| Métrica | Antes | Después |
|---|---:|---:|
| Filas con multiplicador cambiado | — | 1.092 (2,8 %) |
| Multiplicador medio | 0,0974 | 0,0872 |
| Bundesliga [2,5; 3,5) | 0,487 | **0,100** (−79,5 % de stake) |
| Championship [1,3; 1,5) | 0,400 | **0,100** (−75,0 % de stake) |

No hay ninguna zona donde el guard suba el stake: solo actúa cuando el OOS es
mejor que el config para el mercado y el config aún daba un multiplicador por
encima del suelo.

Decisión: guard activo (conservador). No se reescribe el `edge_config`; el
guard es una capa de seguridad en lectura, con fallback al comportamiento
anterior si falta `reports/zone_brier.json`.
