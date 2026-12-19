# Evaluación de viabilidad — ¿la estrategia supera a buy&hold? (TRADE-003)

Generado: 2026-12-19 18:49

Backtest **out-of-sample**: por ticker se re-entrena el modelo con el primer 70% cronológico de la serie y se simula SOLO sobre el último 30% (segmento test, nunca visto por el modelo). Las métricas las calcula `run_backtest` (TRADE-001) sobre ese segmento; buy&hold se mide en el MISMO segmento test, no sobre todo el histórico.

La simulación aplica **0.1% de comisión + 0.05% de slippage** por operación (entrada y salida), y el umbral de señal se **calibra por ticker** en el último 20% del train (rejilla 0.51-0.70, se elige el de mayor Sharpe) sobre predicciones **out-of-fold** (cada fila la predice un modelo que no la entrenó). El segmento test nunca participa en la calibración.

La tabla por ticker añade dos agregados: **CARTERA_MEDIA** es la media (pesos iguales) de las métricas por ticker, cada uno con su ventana; **CARTERA_CONJUNTA** opera UNA sola cuenta con capital compartido sobre las mismas operaciones out-of-sample: al abrir posición se asigna capital/n (equiponderado, recortado a la caja disponible), las posiciones se mantienen según la señal de cada ticker y la equity se evalúa en el tramo común de las ventanas test. Acciones fraccionarias, sin cortos ni apalancamiento; el win rate de la conjunta es el % de posiciones cerradas con P&L positivo.

## Conclusión

**La estrategia NO supera a buy&hold en el segmento test (out-of-sample):** la cartera conjunta (una cuenta, capital compartido) rinde 65.49% frente a 244.46% de comprar y mantener equiponderado, y solo 2 de 7 tickers superan a su buy&hold.

Los retornos espectaculares del backtest in-sample de TRADE-002 (p. ej. AAPL 1.7M%, cartera 251k%) eran sobreajuste: el modelo se evaluaba sobre los mismos datos con los que se entrenó. Con evaluación honesta desaparecen. **No invertir capital real**; la estrategia queda como ejercicio académico y, como mucho, paper trading para seguir aprendiendo.

**Cartera conjunta vs media de tickers:** CARTERA_CONJUNTA rinde 65.49% (Sharpe 1.08, maxDD -14.08%) frente a 139.86% de CARTERA_MEDIA (-74.4 pp). La conjunta es la cifra comparable: una sola cuenta, posiciones simultáneas y capital compartido; la media suma carteras independientes y difiere tanto por el efecto de compartir capital como por la ventana (la conjunta usa el tramo común de todos los tickers).

**Impacto de los costes:** con costes realistas (0.1% comisión + 0.05% slippage por operación) y el umbral calibrado por ticker, el retorno de la cartera conjunta baja de 66.46% a 65.49% (CARTERA_MEDIA: 143.52% → 139.86%).

## Resultados por ticker (segmento test)

| ticker | retorno estrategia | retorno buy&hold | umbral | CAGR | Sharpe | maxDD | win rate | operaciones | ventana test |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 96.67% | 111.28% | 0.59 | 13.66% | 0.60 | -33.36% | 44.83% | 1 | 2020-12-03 → 2026-03-25 |
| MSFT | 23.72% | 80.90% | 0.70 | 4.11% | 0.29 | -31.77% | 5.77% | 1 | 2020-12-03 → 2026-03-25 |
| GOOGL | 31.65% | 222.02% | 0.61 | 5.34% | 0.34 | -43.63% | 49.62% | 3 | 2020-12-03 → 2026-03-25 |
| AMZN | 51.78% | 32.87% | 0.65 | 8.22% | 0.41 | -51.68% | 28.57% | 1 | 2020-12-03 → 2026-03-25 |
| META | 65.84% | 258.52% | 0.64 | 14.77% | 0.64 | -50.85% | 58.28% | 1 | 2022-07-18 → 2026-03-25 |
| TSLA | 182.40% | 28.66% | 0.61 | 27.76% | 0.74 | -54.80% | 50.57% | 6 | 2021-12-20 → 2026-03-25 |
| NVDA | 526.96% | 1237.65% | 0.55 | 41.56% | 0.95 | -66.34% | 43.91% | 10 | 2020-12-03 → 2026-03-25 |
| CARTERA_MEDIA | 139.86% | 281.70% |  | 16.49% | 0.57 | -47.49% | 40.22% | 23 | 2020-12-03 → 2026-03-25 |
| CARTERA_CONJUNTA | 65.49% | 244.46% |  | 14.71% | 1.08 | -14.08% | 100.00% | 12 | 2022-07-18 → 2026-03-25 |

## Sesgo de supervivencia

El universo son **siete tickers que hoy son mega-caps** (AAPL, MSFT, GOOGL, AMZN, META, TSLA, NVDA): los ganadores conocidos de la última década. Medir cualquier estrategia solo sobre ellos sesga los resultados **hacia arriba** —tanto la estrategia como su buy&hold— porque sus precios ya incorporan que sobrevivieron y multiplicaron; las empresas que quebraron o se quedaron planas no están en la muestra.

La corrección honesta exige el **universo point-in-time** (qué acciones existían y cotizaban en cada fecha, con sus precios ajustados), y **no existe en este proyecto**: solo hay datos del catálogo actual. Hasta tener esos datos, los números de este informe son una **cota optimista**, no una estimación del retorno esperado de la estrategia.

## Limitaciones

- **Costes de transacción (comisiones y spread)**: la simulación aplica un coste fijo del 0.1% de comisión + 0.05% de slippage por operación (entrada y salida). Es representativo de brokers retail, pero no modela comisiones fijas por orden ni spreads que varían con la liquidez: un activo poco líquido o un capital pequeño cambiarían materialmente el resultado.
- **Slippage**: el backtest aplica un slippage fijo del 0.05% por operación. En la práctica el slippage se desplaza contra el operador y crece cuanto menos líquido sea el activo y mayor el tamaño de la orden; un único valor fijo no captura esa variación.
- **Sobreajuste (overfitting)**: aunque este backtest es out-of-sample, el modelo y las features se eligieron mirando el histórico completo (incluido este segmento test en iteraciones previas). El proceso de selección no es a prueba de sobreajuste: cualquier resultado nuevo debe tratarse como hipótesis hasta validarse en datos realmente no vistos.
- **Forward-looking bias**: el target (sube >2% en 5 días) usa precios futuros solo para etiquetar el entrenamiento, nunca como feature. Aun así, cualquier fuga no detectada en features o en el split inflaría los resultados.
- **Cambio de régimen de mercado**: el modelo se entrena con el pasado y se evalúa en una ventana concreta. Un cambio de comportamiento del mercado (crisis, burbuja, liquidez) puede invalidar lo aprendido; el segmento test cubre un solo régimen.
- **Horizonte del target (5 días) vs. frecuencia de trading (diaria)**: el modelo predice si el precio sube >2% en 5 días, pero la simulación decide comprar/vender con la señal diaria. La desconexión entre el horizonte de la predicción y la frecuencia de las operaciones produce señales que el modelo no fue entrenado a optimizar.
- **Colas del mercado**: se opera al cierre sin modelar huecos de apertura (gaps) ni movimiento intradía; el precio de ejecución real puede diferir del cierre.
- **Capital pequeño**: se asume que se invierte cualquier fracción del capital en cada ticker. Con capital pequeño, los costes fijos por operación y el redondeo a acciones enteras cambian materialmente el resultado.
- **Métricas de cartera**: CARTERA_MEDIA es la media (pesos iguales) de las métricas por ticker, cada uno con su ventana test: no es una cartera real. CARTERA_CONJUNTA sí opera una cuenta única con capital compartido, pero con convenciones propias (acciones fraccionarias, asignador equiponderado al abrir posición, sin rebalanceo periódico ni impacto de mercado) y sobre el tramo común de las ventanas test. Sus números son más honestos, no exactos.
- **Sesgo de supervivencia**: el catálogo (AAPL, MSFT, GOOGL, AMZN, META, TSLA, NVDA) son ganadores conocidos de los últimos 20 años. Elegir activos que ya se sabe que subieron sobreestima lo que habría hecho la estrategia en tiempo real (ver la sección 'Sesgo de supervivencia').
- **Umbral de sentimiento fijo en la señal híbrida**: la señal híbrida (TRADE-006) usa sentiment_threshold = 0.0 fijo; a diferencia del umbral de probabilidad, no se calibra por ticker. Un umbral de sentimiento calibrado podría cambiar el resultado de la comparativa.
