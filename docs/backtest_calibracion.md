# Selección de modelo por calibración y Brier Skill Score

**Feature:** METRIC-005 — Brier Skill Score y selección de modelo por calibración en el backtest.

## Resumen

El walk-forward backtest (`edgebet/backtest/walk_forward_backtest.py`) ahora
reporta, **por liga y por temporada**, métricas de calibración junto a la
accuracy clásica:

| Columna | Definición |
|---------|------------|
| `league` | Liga evaluada (el walk-forward corre un modelo por liga). |
| `brier_model` | Brier 1x2 del modelo (menor = mejor). |
| `brier_pin_open` / `brier_pin_close` | Brier del mercado Pinnacle apertura / cierre. |
| `bss_open` / `bss_close` | **Brier Skill Score** vs Pinnacle apertura / cierre. |
| `accuracy` | Tasa de acierto del argmax del modelo. |
| `ece` | **Classwise-ECE** promedio por clase (calibración 1x2). |

Salida: `reports/walk_forward_v2_results.csv` (antes solo `season` y métricas
de Brier/CLV/yield, sin liga).

## Brier Skill Score (BSS)

El Brier Skill Score compara el modelo contra una **referencia** (aquí, el
mercado):

```
BSS = 1 − Brier_modelo / Brier_referencia
```

- `BSS > 0` → el modelo supera al mercado (Brier menor que la cuota devigada).
- `BSS = 0` → igual que el mercado.
- `BSS < 0` → el modelo es peor que el mercado (información negativa).

Se calcula con dos referencias: Pinnacle **apertura** (la que usa `scan()`
para decidir apuestas, sin leakage) y Pinnacle **cierre** (para diagnóstico).

## Por qué calibración, no accuracy (Walsh & Joshi, arXiv 2303.06021)

El paper "Improving the Accuracy of Sports Betting Market Predictions Using
Calibration" muestra que en mercados de apuestas la **calibración** importa
más que la accuracy:

- Seleccionar el modelo por **classwise-ECE** dio **ROI +34.69%**.
- Seleccionarlo por **accuracy** dio **ROI −35.17%**.

Razón: una predicción correcta pero mal calibrada genera apuestas con cuotas
mal valoradas; el ROI de una apuesta depende de que la probabilidad sea
honesta (calibrada), no solo de que el signo acierte.

### Classwise-ECE

`classwise-ECE = (1/k) · Σ_k ECE_k` — la media del ECE estándar por clase.
A diferencia del ECE global, penaliza a un modelo que acierta el marginal pero
no discrimina por instancia (Kull et al. 2019). El helper `_classwise_ece()`
en `walk_forward_backtest.py` lo calcula para 3 clases (1x2). La función
`calibration.calibrate.classwise_expected_calibration_error` ya implementaba
el estadístico para caso binario; el backtest lo generaliza a 1x2.

## Regla de selección de candidatos

Gate documentado (el walk-forward no selecciona un único candidato; la
selección de candidatos vive en `optimize-edge`):

1. Descartar candidatos con `bss_open <= 0`: si el modelo no bate al mercado
   en Brier, no hay información edge (aunque la accuracy sea alta).
2. Entre los candidatos con `bss_open > 0`, preferir el de **menor
   classwise-ECE** (no el de mayor accuracy).
3. `accuracy` se reporta solo como contexto; nunca como criterio de selección.

Para selección automática de modelos entrenables existe
`calibration.calibrate.calibration_based_model_selection()` (Walsh & Joshi):
evalúa candidatos por classwise-ECE en validación y devuelve el mejor con su
ECE/Brier/accuracy.

## Evidencia (ejecución real)

Ejecución reducida (para la sesión; el walk-forward completo tarda horas —
cada temporada ≈ 4.5 min en `--fast` con `n_em_iters=1`):

```
TEST 2526  train=2223–2425  n=1140+189  280s
  Brier model=0.57799  open=0.56015(❌)  close=0.56144(❌)
  Δopen=+0.01784  Δclose=+0.01655
  Accuracy=53.968%  ECE(classwise)=0.0806  BSS_open=-0.0318  BSS_close=-0.0295
  Bets=61(32%)  CLV=+0.1086  Yield=-7.31%  K-ROI=-17.3%  bk=827
```

| league | season | brier_model | brier_pin_open | bss_open | bss_close | accuracy | ece |
|--------|--------|------------:|---------------:|---------:|----------:|---------:|----:|
| laliga | 2526   | 0.57799     | 0.56015        | −0.0318  | −0.0295   | 0.5397   | 0.0806 |

Lectura: en 25/26 el modelo de laliga **no** supera a Pinnacle en Brier
(BSS<0). Con la regla de selección anterior, este candidato no pasaría el
gate de calibración aunque su accuracy sea 54%. El informe honesto de BSS por
liga/temporada es precisamente lo que permite tomar esa decisión por
calibración en lugar de por accuracy.

## Uso

```bash
# CSV completo (todas las ligas, por liga y temporada). Lento: cada
# temporada ≈ minutos. Usar --fast para hyperparams LGB fijos.
uv run python tasks.py walk-forward --leagues laliga --fast
uv run python edgebet/backtest/walk_forward_backtest.py --league laliga --fast
```

El CSV (`reports/walk_forward_v2_results.csv`) incluye las columnas
`league, bss_open, bss_close, accuracy, ece` además de las históricas.

## Referencias

- Walsh, R. & Joshi, D. (2023). "Improving the Accuracy of Sports Betting
  Market Predictions Using Calibration." arXiv:2303.06021.
- Kull, M. et al. (2019). "Beyond temperature scaling: Obtaining well-calibrated
  multi-class probabilities with Dirichlet calibration."