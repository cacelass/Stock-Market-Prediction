---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - validacion
  - mercados
---

# Protocolo de validación de mercados nuevos (EVAL-004)

> [!danger] Regla
> Un mercado no se conecta porque el backtest sea bonito. Debe pasar **los
> cinco checks**. Si falla uno, queda como análisis y se documenta.

## Checks

`edgebet/quality/market_validation.py`:

| Check | Umbral | Por qué |
|---|---|---|
| `n_bets` | ≥ 500 liquidadas | Con n pequeño, el ROI es ruido |
| `clv_positivo` | CLV > 0 e IC95 inferior > 0 | El CLV es la métrica correcta a largo plazo |
| `brier_vs_mercado` | Brier modelo ≤ Brier mercado | Si el modelo no aporta información, no hay edge |
| `pbo` | ≤ 0,5 | Si el PBO es alto, el "mejor" backtest es selección |
| `mcs_90` | dentro del MCS al 90 % | El modelo debe estar entre los mejores, no solo cerca |

## Uso

```python
from edgebet.quality.market_validation import MarketEvidence, validate_market

e = MarketEvidence(
    market="ou_2.5", n_bets=800, clv_mean=0.012, clv_ci_lo=0.004,
    clv_ci_hi=0.020, brier_model=0.24, brier_market=0.25,
    pbo=0.30, in_mcs_90=True,
)
r = validate_market(e)
print(r.to_dict())  # passed + checks con detalle
```

## Estado actual (2026-11-18)

| Mercado | n | CLV | Brier vs mercado | MCS | Veredicto |
|---|---:|---|---|---|---|
| 1X2 / AH | alto | negativo | peor | fuera | **No pasa** |
| O/U goles | — | no medido | modelo existe | — | **No pasa** (falta CLV) |
| Córners | — | no medido | sin validar | — | **No pasa** |
| Props | 0 | — | — | — | **No pasa** |

Ningún mercado nuevo pasa hoy. Eso no es un fracaso del protocolo: es la
respuesta honesta. El primero que puede intentarlo es O/U, porque modelo,
cuotas `totals` y settlement ya existen.

## Tests

`tests/test_market_validation.py` (5): pasa con evidencia completa y falla si
n < 500, CLV no significativo, Brier peor, PBO alto o fuera del MCS.

## Enlaces

- `edgebet/quality/market_validation.py`
- Ticket `EVAL-004`
- `docs/research/betting_methods_100/roadmap.md`

## Runner OOS (EVAL-006)

`validate_series(df, ...)` en `edgebet/quality/market_validation.py` implementa
el protocolo sobre una serie binaria (O/U o BTTS):

- walk-forward por bloques temporales (`n_splits`);
- Brier modelo vs mercado;
- block bootstrap de CLV por fecha;
- Diebold-Mariano y MCS;
- PBO si se pasa `returns_matrix` (T,N);
- coste/ejecución vía `commission` y `slippage`;
- check `n_min` (500 por defecto).

Tests: `tests/test_market_validation_runner.py` (3), con serie sintética,
fallo por n y PBO.

Aplicación a O/U: el runner está listo, pero falta la serie real de O/U con
`p_model`, `p_market`, `outcome`, `odds` y `odds_close`; sin CLV de apertura no
se puede aprobar. Queda para `MARKET-003`/`EVAL-006`.

## Aplicación real: O/U 2.5 LaLiga

`experiments/validate_ou.py` sobre la serie de `reports/ou25_rows.parquet`
(5 folds walk-forward de LIT-040, 1.012 apuestas seleccionadas):

| Check | Resultado |
|---|---|
| n | 1.012 (≥500) |
| Brier modelo / mercado | 0,2482 / **0,2324** |
| CLV relativo | **−7,34 %** IC95 [−7,76, −6,87] |
| MCS | **excluye el modelo** (`included=(1,)`) |
| PBO | 0,4714 |
| **passed** | **False** |

No se conecta. LIT-040 mide CLV en puntos de cuota (−18,6) y el runner en
relativo (−7,3 %); la definición cambia, el signo no. La serie es OOS por
construcción (folds por temporada), no por el `array_split` del runner; el
runner solo evalúa bloques temporales.
