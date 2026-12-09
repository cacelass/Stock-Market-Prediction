# OPTUNA-EDGE-004 — 500 trials de umbrales de value betting

- **Ticket GEAS:** `63d234eb-823f-4c40-a2d0-fc25e26fc613`
- **Fecha:** 2026-11-23
- **Reproducible:** `uv run python experiments/optuna_edge_004_thresholds.py` →
  `reports/optuna_edge_004_thresholds.json`
- **Alcance:** diagnóstico; no conecta nada.

## Hipótesis

Optimizar `min_edge`, `min_ev` y `min_conf` con 500 trials sobre el tramo de
train mejora el CLV del holdout frente a los umbrales vigentes
(`min_edge=0,10`, `min_ev=0,04`, `min_conf=0`).

**Refutación:** si el CLV del holdout empeora o no supera al baseline con
n suficiente, los umbrales óptimos son overfitting y se mantiene el actual.

## Datos

- 38.867 partidos de 8 ligas con OOF calibrado, cuotas de apertura y cierre.
- Split temporal 60/40: 23.320 train / 15.547 holdout.
- Selección: un lado por partido, el de mayor EV entre los que superan los tres
  umbrales; CLV apertura→cierre, ROI y win rate como diagnóstico.

## Resultados

| Umbrales | n holdout | CLV | ROI | Win rate |
|---|---:|---:|---:|---:|
| Vigentes (0,10 / 0,04 / 0) | 804 | **−0,23 %** | −0,64 % | 42,29 % |
| Óptimos train (0,151 / 0,106 / 0,213) | 108 | **−0,43 %** | +28,06 % | 46,30 % |

- 500 trials; mejor valor de train 0,0213 (CLV − 0,05·drawdown).
- En holdout el CLV **empeora** (−0,43 % vs −0,23 %) y la muestra cae de 804 a
  108. El ROI +28 % es un artefacto de n pequeño, no una mejora de CLV.
- `improved_clv=false`.

## Decisión

**No se conecta.** Los umbrales óptimos sobreajustan el train y no generalizan;
se mantienen los vigentes. **Impacto: no aplica / no medible** — resultado
negativo documentado para no repetir la optimización.

## Enlaces

- `experiments/optuna_edge_004_thresholds.py`
- `reports/optuna_edge_004_thresholds.json`
- `tests/test_optuna_edge_004.py`
- `edgebet/models/optimal_params.py`
