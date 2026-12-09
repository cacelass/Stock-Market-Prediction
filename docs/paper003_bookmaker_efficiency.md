# PAPER-003 — bookmakers individuales vs consenso (Elaad et al. 2020)

> [!warning] Resultado
> 5 casas, Premier+Championship. El consenso de las demás gana a **3/5** casas (test: 2/5); correlación gap train/test -0.234. Decisión: **no conectar**.

## Hipótesis del paper

Las cuotas agregadas no están sesgadas contra resultados, pero los
bookmakers individuales no usan toda la información de sus competidores.

## Réplica

- 5 casas inglesas; Brier/logloss de cada una vs el consenso de las
  **demás** casas en las mismas filas.
- Regresión normalizada por bookmaker: `y=α+β·p_norm`, H0 β=1.
- OOS: últimas 20 % de fechas; persistencia del gap train→test.

| Casa | n (alineadas) | Brier | Consenso | Gap | β | p(β=1) | Gap train | Gap test |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| b365 | 6804 (6604) | 0.603329 | 0.603299 | +0.000030 | 1.0069 | 0.7992 | -0.000139 | +0.000705 |
| bw | 6436 (6436) | 0.603939 | 0.603983 | -0.000044 | 1.0212 | 0.4550 | +0.000207 | -0.001049 |
| iw | 4235 (4235) | 0.602966 | 0.602675 | +0.000290 | 1.0563 | 0.1175 | +0.000364 | -0.000002 |
| wh | 5405 (5405) | 0.600105 | 0.599724 | +0.000381 | 1.0355 | 0.2398 | +0.000320 | +0.000626 |
| vc | 4660 (4660) | 0.599377 | 0.599419 | -0.000042 | 1.0245 | 0.4451 | +0.000166 | -0.000872 |

## Criterio de refutación

El paper se considera respaldado si el consenso de las demás casas gana
a la mayoría (≥3/5) **y** la correlación train/test del gap es >0.
La conexión es siempre `false`: es un test de eficiencia, no una señal.

## Decisión

- **No conectar**: no se replica una ventaja del consenso; las
  diferencias son despreciables y no hay señal propia accionable.

## Limitaciones

- Solo 5 casas (B365/BW/IW/WH/VC) frente a 51 del paper.
- Solo Premier League y Championship (Inglaterra).
- El consenso excluye la propia casa y exige cuotas válidas de las demás.
- Brier/logloss sobre cuotas de cierre; no se resimula staking.
- La correlación con n=5 casas es indicativa; no se usa como prueba fuerte.

## Enlaces

- `experiments/paper003_bookmaker_efficiency.py`
- `docs/papers/registry_102.json` (PAPER-003)
