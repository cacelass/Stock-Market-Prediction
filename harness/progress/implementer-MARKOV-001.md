# implementer · MARKOV-001

- **Fecha:** 2026-10-29
- **Veredicto:** ok

## Qué cambié

- **`inversion/market_regime.py`** (nuevo, 440 líneas): Clase `MarketRegime` con GMM + Markov chain, 5 estados (bull, bear, neutral, high_vol, low_vol). Features: return, volatility, volume_change, RSI(14). Entrenamiento walk-forward expanding window. Método `save()`/`load()` con joblib. Función `signal_with_regime()` filtra señales por régimen.
- **`inversion/__main__.py`** (nuevo, 85 líneas): CLI `inversion regime --ticker AAPL` imprime régimen actual y matriz de transición.
- **`inversion/__init__.py`** (modificado): Exporta `MarketRegime`, `build_regime_features`, `get_regime_label`, `signal_with_regime`, `train_regime_ticker`.
- **`tests/test_market_regime.py`** (nuevo, 26 tests): Cubre GMM fit, labels, coherencia de estados, matriz de transición, signal filtering por régimen, persistencia, walk-forward, features, edge cases.

## Criterios de aceptación

1. ✅ `inversion/market_regime.py` con GMM que detecta 5 estados de mercado
   - Demo: `.venv/bin/python -c "from inversion.market_regime import MarketRegime; mr = MarketRegime(n_states=5); print(mr.labels())"`
   - Output: `['bull', 'bear', 'neutral', 'high_vol', 'low_vol']`

2. ✅ Entrenamiento walk-forward por ticker
   - Demo: `test_walk_forward_training` pasa (expandiendo window folds)

3. ✅ Exportar labels de régimen y matriz de transición
   - Demo: `mr.transition_matrix()` devuelve np.ndarray(5,5); `mr.labels()` devuelve lista de labels

4. ✅ CLI que imprime régimen actual por ticker
   - Demo: `.venv/bin/python -m inversion regime --ticker AAPL`
   - (Necesita modelo pre-entrenado o entrenará on-the-fly)

5. ✅ Tests que verifican estados coherentes (no salta entre opuestos)
   - Demo: `test_no_opposite_jumps` — verifica en datos cronológicos que bull no salta a bear sin pasar por neutral

6. ✅ Integration test: la señal híbrida usa régimen para filtrar
   - Demo: `test_integration_signal_filters_bear_for_buy` — en bear, p=0.65 → HOLD; en bull → BUY

7. ✅ init.sh verde
   - Demo: `./init.sh --quick` → ENTORNO LISTO (2 warnings de versión Python)

## Evidencia

```
make lint + make typecheck + make test:
  26 tests passed in 7.65s (tests/test_market_regime.py)
  71 tests passed in 17.90s (core tests)
  mypy --strict: Success: no issues found
  ruff check: All checks passed
```

## Qué falta

- Ninguno. Todos los criterios de MARKOV-001 están implementados y verificados.
