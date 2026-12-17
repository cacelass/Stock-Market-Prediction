# Entrypoints canónicos (CLEAN-PIPE-001)

Un solo camino por paso. Todo lo demás es legacy o una variante interna.

## Pipeline canónico

| Paso | Comando / entrypoint | Lee → escribe |
|------|----------------------|---------------|
| 1. Datos | `make data` → `inversion/data/make_dataset.py` | yfinance/catálogo → `data/raw/`, `data/processed/` |
| 2. Features | `make features` → `inversion/data/build_interim_features.py` (FEAT-PIPE-001; usa `add_derived_features` de `build_features.py` como librería, no como script) | `data/processed/` → `data/interim/features_<TICKER>_ml_ready.csv` |
| 3a. Train (modelo único) | `make train` → `inversion/models/train_model.py` (`main()`) | `data/interim/` → `models/rf_<TICKER>.pkl` + scaler; columnas desde `inversion/models/constants.py` (`FEATURE_COLS`, `available_feature_cols`) |
| 3b. Train (ensemble) | `inversion/models/train_ensemble.py` (`train_ensemble` / CLI del módulo) | → `models/ensemble_rf_<T>.pkl`, `ensemble_hgb_<T>.pkl`, `ensemble_rf_sent_<T>.pkl`, `scaler_<T>.pkl`, `scaler_sent_<T>.pkl`, `ensemble_config_<T>.json` (pesos) |
| 4. Predict (ensemble, canónico) | `inversion/models/predict_ensemble.py --ticker <T>` o `predict_ensemble(df, ticker)` | `models/ensemble_*` + `ensemble_config_<T>.json` → P(subida) ponderada por config (normalizada sobre los modelos disponibles), cada modelo con su scaler; fallback al RF único vía `predict_model.predict_future`; sin modelos devuelve vacío |
| 5. Backtest (canónico) | `make backtest` → `inversion/trading/report_backtest.py` → `inversion/trading/backtest.py` (`run_backtest`/`backtest_ticker`) | modelo+scaler históricos → `reports/backtest/` (long/out por precio, con costes/slippage configurables y comparativa buy&hold). Evaluación honesta OOS: `make viabilidad` → `inversion/trading/viabilidad.py` |
| 6. Walk-forward | `inversion/backtest/walk_forward_framework.py::walk_forward_validate` (función de librería, sin target de Makefile) | reentrena por fold con embargo/purge y costes → DataFrame por periodo para el informe/selección de modelos |

`make predict` usa `inversion/models/predict_model.py` (RF único, vía
Makefile): es la ruta de un solo modelo, no un duplicado del ensemble; para
predicción ensemble usa el paso 4.

## Rutas legacy / duplicadas — no usar como referencia

- **`main.py` (raíz): legacy.** Pipeline todo-en-uno duplicado: ticker
  hardcodeado (NVDA), su propia copia de `FEATURE_COLS` y descarga+train+
  predict encadenados a mano. El camino vigente es `make data|features|
  train|predict` (pasos 1–3a) y `train_model.py` como módulo de
  entrenamiento reutilizable.
- **`inversion/features/build_features.py` como *script* de fútbol:** el
  fichero arranca con una pancarta `DEPRECATED: Sports-specific feature. Use
  inversion.features.market_features instead.` y arrastra features de origen
  deportivo (fútbol-data) junto a la ruta de mercado. El target `make
  features` sigue ejecutando este script (paso 2), pero para trabajo nuevo
  de features de mercado la referencia es `inversion/features/market_features.py`;
  no copies patrones de la parte deportiva.
- **`inversion/backtest/backtest_engine.py`: motor legacy corregido**
  (CLEAN-PIPE-001). Antes no modelaba PnL por precio (la venta sumaba
  `capital*weight` sin cerrar posiciones); ahora sí (posiciones en acciones,
  mark-to-market, comisión/slippage, ver su docstring y
  `tests/test_backtest_engine.py`), pero sigue siendo la API de señales-por-
  dict para piezas edgebet-adaptadas. Para informes del proyecto el motor
  canónico es el del paso 5 (`inversion/trading/backtest.py`).
- **`inversion/backtest/walk_forward_backtest.py`:** variante edgebet
  anterior, sin target de Makefile; preferir `walk_forward_framework.py`
  (paso 6).

## Cobertura de tests de las rutas sensibles

- `predict_ensemble`: `tests/test_ensemble.py` (degradación sin modelos,
  promedio por modelo con su scaler, `rf_sent` con scaler de sentimiento) y
  `tests/test_adapt_papers_pass3.py` (pesos desde `ensemble_config` y
  fallback a pesos iguales). No se tocó `predict_ensemble.py` en
  CLEAN-PIPE-001: el flujo ya estaba corregido (pesos de config +
  normalización) y cubierto. Nota (2026-12-15): de los 7 tests dirigidos a
  `predict_ensemble`, 6 pasan; `test_predict_ensemble_with_only_one_model`
  falla en su propio setup (`rf.fit` recibe infinitos de
  `add_derived_features`) antes de llamar a `predict_ensemble` — deuda del
  fixture/features, no del flujo de predicción.
- `backtest_engine` legacy: `tests/test_backtest_engine.py` (casos de PnL
  calculados a mano, sin operaciones → capital intacto, venta sin posición).
- Backtest canónico y walk-forward: `tests/test_backtest.py`,
  `tests/test_backtest_realistic.py`, `tests/test_walk_forward_framework.py`.

## Paper forward record (D11)

Track-record forward en papel, sin dinero real: se firma lo que el modelo dice
antes del cierre y se resuelve después con los precios reales.

| Paso | Comando | Escribe |
|------|---------|---------|
| Firmar (pre-cierre) | `make paper-run` → `scripts/paper_forward_record.py` | `reports/paper_forward/ledger.jsonl` (top-2 del catálogo, hash-encadenado) |
| Resolver (tras cierre) | `make paper-resolve` → `scripts/paper_forward_resolve.py --summary --promotion-check` | resoluciones en el mismo ledger + resumen por ticker + puerta de promoción |
| Programar | `make paper-cron` | imprime las líneas crontab recomendadas (no las instala: `crontab -e`) |

El ledger es append-only: las resoluciones se añaden enlazadas por hash y nunca
reescriben una señal. `paper_forward_resolve.py` sale con `0` si todo fue bien
(aunque no haya nada nuevo que resolver), `1` si el ledger no existe y `2` si
`SignalLedger.verify()` detecta la cadena rota. Los precios salen solo de
`data/interim/features_<TICKER>_ml_ready.csv`; un ticker sin datos se declara y
sus señales quedan pendientes, sin precios inventados.
