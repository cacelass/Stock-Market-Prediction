# PBO y Deflated Sharpe (sobreajuste de backtests)

Implementación: `edgebet/backtest/overfitting.py`.
Experimento: `experiments/overfitting_exp.py`.

## Qué miden

- **PBO** (Bailey et al., 2017): probabilidad de que la configuración elegida
  como mejor en una parte de la historia quede por debajo de la mediana en el
  resto. CSCV con 8 bloques temporales y 70 combinaciones train/test.
- **DSR** (Bailey & López de Prado, 2014): Sharpe deflactado por el número de
  configuraciones probadas, selección y no normalidad.

## Resultado (1.628 picks, 298 jornadas)

Grid de 15 configuraciones de staking: Kelly fracción {0.05, 0.10, 0.15,
0.25} × cap {1 %, 2 %, 3 %} + flat {1 %, 2 %, 3 %}.

- Mejor config por Sharpe: `kelly_f0.15_cap0.03`, Sharpe por jornada
  **−0.0779** (negativo).
- **DSR = 0.001** con 15 trials; el Sharpe nulo esperado del mejor de 15
  configuraciones es 0.1067, muy por encima del observado.
- **PBO = 52.9 %**: elegir la mejor configuración en train no dice nada sobre
  su rendimiento en test; es una moneda al aire.

## Lectura

1. El grid de staking no tiene señal: el mejor Sharpe es negativo y no
   sobrevive a la selección.
2. Cualquier informe que elija la “mejor” configuración de staking sobre este
   histórico está sobreajustando. PBO≈53 % es el diagnóstico.
3. No se conecta ninguna configuración nueva; el módulo queda como
   **herramienta de auditoría** para futuros backtests.

## Reproducir

```bash
uv run python experiments/overfitting_exp.py
# → reports/overfitting_exp.{txt,json}
```
