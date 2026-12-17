"""Evaluación honesta de viabilidad — backtest out-of-sample (TRADE-003).

El backtest de TRADE-002 (reports/backtest/backtest_report.md) es IN-SAMPLE:
backtest_ticker aplica sobre TODO el histórico un modelo entrenado con ese
mismo histórico, por eso arroja retornos absurdos (AAPL 1.7M%, cartera 251k%).
Eso es sobreajuste, no rendimiento real.

Este módulo re-entrena cada modelo con el primer 70% cronológico de la serie
(split temporal, sin shuffle) y backtestea SOLO el último 30%: el segmento
test nunca lo vio el modelo. Con esos números escribe
reports/backtest/VIABILIDAD.md: ¿supera la estrategia a buy&hold con una
evaluación honesta?

Costes y calibración (TRADE-004): la simulación aplica 0.1% de comisión +
0.05% de slippage por operación, y el umbral de señal se calibra por ticker
en un segmento de validación (último 20% del train) con predicciones
out-of-fold: se prueba la rejilla 0.51-0.70 y se elige el umbral con mejor
Sharpe. Ni el test ni las filas que ya vio cada modelo participan en la
calibración.

Se eligió un split simple 70/30 en vez de walk-forward por simplicidad y
coste: unos pocos retrains por ticker (segundos) y un test de ~30% del
histórico (~5 años). El walk-forward re-entrenaría en cada ventana y añade
poco a la pregunta de viabilidad que responde este informe; la calibración
del umbral sí usa folds temporales internos (expanding window con embargo)
para que el umbral no se elija sobre predicciones in-sample.

La agregación de cartera se simula de verdad: además de la media de métricas
por ticker (CARTERA_MEDIA, la aproximación antigua), se opera UNA sola cuenta
con capital compartido sobre las mismas operaciones out-of-sample de cada
ticker (CARTERA_CONJUNTA) y sus métricas salen de la equity conjunta.

CLI: .venv/bin/python inversion/trading/viabilidad.py [--ticker T [T ...]]
(make viabilidad → todo el catálogo)
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler

from inversion.models.predict_model import _load_ticker_data
from inversion.models.train_model import available_feature_cols
from inversion.trading.backtest import TRADING_DAYS_PER_YEAR, _daily_sharpe, run_backtest
from inversion.trading.portfolio import load_catalog
from inversion.trading.risk import max_drawdown
from inversion.trading.signals import DEFAULT_THRESHOLD, Signal, signal_from_probability, signal_from_probability_sentiment
from inversion.utils import paths

TEST_FRACTION = 0.3  # último 30% cronológico = segmento test out-of-sample
VALIDATION_FRACTION = 0.2  # último 20% del train = segmento de validación (calibración)
DEFAULT_CAPITAL = 10_000.0
RANDOM_STATE = 42
OOF_FOLDS = 5  # folds temporales para las predicciones out-of-fold de calibración
EMBARGO = 5  # filas purgadas entre train y test de cada fold (horizonte del target)

# Costes realistas por operación (entrada y salida), broker retail típico.
COST_PER_TRADE = 0.001  # 0.1% comisión
SLIPPAGE = 0.0005  # 0.05% degradación de ejecución

# Umbrales candidatos para calibrar por ticker (señal BUY con p >= umbral).
THRESHOLD_GRID = np.arange(0.51, 0.71, 0.01)

LIMITATIONS: list[str] = [
    "- **Costes de transacción (comisiones y spread)**: la simulación aplica un coste "
    "fijo del 0.1% de comisión + 0.05% de slippage por operación (entrada y salida). "
    "Es representativo de brokers retail, pero no modela comisiones fijas por orden "
    "ni spreads que varían con la liquidez: un activo poco líquido o un capital "
    "pequeño cambiarían materialmente el resultado.",
    "- **Slippage**: el backtest aplica un slippage fijo del 0.05% por operación. En la "
    "práctica el slippage se desplaza contra el operador y crece cuanto menos líquido sea "
    "el activo y mayor el tamaño de la orden; un único valor fijo no captura esa variación.",
    "- **Sobreajuste (overfitting)**: aunque este backtest es out-of-sample, el modelo y las "
    "features se eligieron mirando el histórico completo (incluido este segmento test en "
    "iteraciones previas). El proceso de selección no es a prueba de sobreajuste: cualquier "
    "resultado nuevo debe tratarse como hipótesis hasta validarse en datos realmente no vistos.",
    "- **Forward-looking bias**: el target (sube >2% en 5 días) usa precios futuros solo para "
    "etiquetar el entrenamiento, nunca como feature. Aun así, cualquier fuga no detectada en "
    "features o en el split inflaría los resultados.",
    "- **Cambio de régimen de mercado**: el modelo se entrena con el pasado y se evalúa en una "
    "ventana concreta. Un cambio de comportamiento del mercado (crisis, burbuja, liquidez) puede "
    "invalidar lo aprendido; el segmento test cubre un solo régimen.",
    "- **Horizonte del target (5 días) vs. frecuencia de trading (diaria)**: el modelo predice "
    "si el precio sube >2% en 5 días, pero la simulación decide comprar/vender con la señal "
    "diaria. La desconexión entre el horizonte de la predicción y la frecuencia de las "
    "operaciones produce señales que el modelo no fue entrenado a optimizar.",
    "- **Colas del mercado**: se opera al cierre sin modelar huecos de apertura (gaps) ni "
    "movimiento intradía; el precio de ejecución real puede diferir del cierre.",
    "- **Capital pequeño**: se asume que se invierte cualquier fracción del capital en cada "
    "ticker. Con capital pequeño, los costes fijos por operación y el redondeo a acciones "
    "enteras cambian materialmente el resultado.",
    "- **Métricas de cartera**: CARTERA_MEDIA es la media (pesos iguales) de las métricas "
    "por ticker, cada uno con su ventana test: no es una cartera real. CARTERA_CONJUNTA sí "
    "opera una cuenta única con capital compartido, pero con convenciones propias (acciones "
    "fraccionarias, asignador equiponderado al abrir posición, sin rebalanceo periódico ni "
    "impacto de mercado) y sobre el tramo común de las ventanas test. Sus números son más "
    "honestos, no exactos.",
    "- **Sesgo de supervivencia**: el catálogo (AAPL, MSFT, GOOGL, AMZN, META, TSLA, NVDA) son "
    "ganadores conocidos de los últimos 20 años. Elegir activos que ya se sabe que subieron "
    "sobreestima lo que habría hecho la estrategia en tiempo real (ver la sección 'Sesgo de "
    "supervivencia').",
    "- **Umbral de sentimiento fijo en la señal híbrida**: la señal híbrida (TRADE-006) usa "
    "sentiment_threshold = 0.0 fijo; a diferencia del umbral de probabilidad, no se calibra por "
    "ticker. Un umbral de sentimiento calibrado podría cambiar el resultado de la comparativa.",
]

# Sección explícita del informe: el sesgo de supervivencia no se corrige con
# código, se corrige con datos que el proyecto no tiene.
SURVIVORSHIP_BIAS: list[str] = [
    "## Sesgo de supervivencia",
    "",
    "El universo son **siete tickers que hoy son mega-caps** (AAPL, MSFT, GOOGL, "
    "AMZN, META, TSLA, NVDA): los ganadores conocidos de la última década. Medir "
    "cualquier estrategia solo sobre ellos sesga los resultados **hacia arriba** "
    "—tanto la estrategia como su buy&hold— porque sus precios ya incorporan que "
    "sobrevivieron y multiplicaron; las empresas que quebraron o se quedaron "
    "planas no están en la muestra.",
    "",
    "La corrección honesta exige el **universo point-in-time** (qué acciones "
    "existían y cotizaban en cada fecha, con sus precios ajustados), y **no "
    "existe en este proyecto**: solo hay datos del catálogo actual. Hasta tener "
    "esos datos, los números de este informe son una **cota optimista**, no una "
    "estimación del retorno esperado de la estrategia.",
]


@dataclass
class OOSResult:
    """Métricas out-of-sample de un ticker (segmento test, nunca visto)."""

    ticker: str
    total_return: float
    total_return_no_costs: float
    cagr: float
    sharpe: float
    max_drawdown: float
    win_rate: float
    buy_hold_return: float
    threshold: float
    n_trades: int
    n_test_days: int
    test_start: str
    test_end: str
    # Señal híbrida modelo+sentimiento (TRADE-006) sobre el MISMO segmento test.
    # None si el dataset no trae columnas de sentimiento.
    hybrid_return: float | None = None
    hybrid_sharpe: float | None = None
    hybrid_n_trades: int | None = None
    # Operaciones ejecutadas en el segmento test (index timestamp, columnas
    # close y trade), para la cartera conjunta con capital compartido.
    schedule: pd.DataFrame | None = None


# ── Helpers ──────────────────────────────────────────────────────────────────


def _hybrid_signal_fn(sentiment: pd.Series) -> Callable[[int, float, float], Signal]:
    """Señal híbrida por posición: alinea el sentimiento del día i con su probs.

    run_backtest inyecta la señal como (i, p, threshold); aquí se usa i para
    leer el sentimiento del MISMO día (misma posición en el segmento test),
    sin tocar el futuro. El sentimiento del día t se conoce el día t.
    """

    def fn(i: int, p: float, threshold: float) -> Signal:
        return signal_from_probability_sentiment(p, float(sentiment.iloc[i]), threshold)

    return fn


def _feature_cols(df: pd.DataFrame) -> list[str]:
    """Features del modelo: delega en la fuente única (train_model)."""
    return available_feature_cols(df)


# ── Backtest ─────────────────────────────────────────────────────────────────


def _train_oos_model(X_train: np.ndarray, y_train: pd.Series) -> RandomForestClassifier:
    """RandomForest con los mismos parámetros que train_model, sin guardar en disco."""
    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=5,
        min_samples_leaf=50,
        max_features="sqrt",
        class_weight="balanced",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)
    return model


def _oof_validation_probs(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    val_start: int,
    n_splits: int = OOF_FOLDS,
) -> pd.Series:
    """Probabilidades out-of-fold del bloque de validación (expanding window).

    Cada fila de validación la predice un modelo entrenado SOLO con filas
    anteriores a ella, separadas por EMBARGO filas (purga del horizonte de 5
    días del target). ``TimeSeriesSplit`` garantiza train < test en cada fold,
    así que ninguna fila de validación está en el fit de su propia predicción:
    el umbral no se elige sobre predicciones in-sample.

    Devuelve una Serie indexada por la posición de la fila en ``X_train``; las
    filas sin fold aplicable (histórico insuficiente) quedan NaN y el llamador
    las descarta antes de calibrar.
    """
    probs = pd.Series(np.nan, index=pd.RangeIndex(val_start, len(X_train)), dtype=float)
    if len(X_train) < 2:
        return probs
    n_splits = max(1, min(n_splits, len(X_train) - 1))
    for fold_train, fold_test in TimeSeriesSplit(n_splits=n_splits, gap=EMBARGO).split(X_train):
        fold_test = fold_test[fold_test >= val_start]
        if len(fold_train) == 0 or len(fold_test) == 0:
            continue
        # Scaler por fold: se ajusta solo con el train del fold, nunca con las
        # filas que se van a predecir.
        scaler = StandardScaler()
        X_fit = scaler.fit_transform(X_train.iloc[fold_train])
        model = _train_oos_model(X_fit, y_train.iloc[fold_train])
        X_pred = scaler.transform(X_train.iloc[fold_test])
        probs.iloc[fold_test - val_start] = model.predict_proba(X_pred)[:, 1]
    return probs


def _calibrate_threshold(
    prices: pd.Series,
    probs: pd.Series,
    initial_capital: float,
    cost_per_trade: float,
    slippage: float,
) -> float:
    """Elige el umbral que maximiza Sharpe en el segmento de validación.

    Recorre THRESHOLD_GRID con run_backtest y se queda con el umbral de mayor
    Sharpe (empate → el más alto, menos operaciones y menos costes). El
    segmento test nunca se usa aquí: solo validación.
    """
    best = DEFAULT_THRESHOLD
    best_score = -np.inf
    for threshold in THRESHOLD_GRID:
        result = run_backtest(
            prices,
            probs,
            initial_capital,
            threshold,
            cost_per_trade=cost_per_trade,
            slippage=slippage,
        )
        if (result.sharpe, threshold) > (best_score, best):
            best_score, best = result.sharpe, threshold
    return float(best)


def backtest_oos_ticker(
    ticker: str,
    test_fraction: float = TEST_FRACTION,
    initial_capital: float = DEFAULT_CAPITAL,
    threshold: float = DEFAULT_THRESHOLD,
    cost_per_trade: float = COST_PER_TRADE,
    slippage: float = SLIPPAGE,
) -> OOSResult | None:
    """Backtest out-of-sample de un ticker.

    Entrena con el primero (1 - test_fraction) del histórico y simula SOLO
    sobre el último test_fraction (segmento test temporal). El umbral de
    señal se calibra por ticker en el último VALIDATION_FRACTION del train
    (maximizando Sharpe) con predicciones OUT-OF-FOLD: cada fila de
    validación la predice un modelo que no la entrenó. Nunca toca el test.
    Reutiliza run_backtest (TRADE-001) para la simulación y las métricas.
    """
    try:
        df = _load_ticker_data(ticker)
    except FileNotFoundError as exc:
        print(f"   ✘ {ticker}: {exc}", file=sys.stderr)
        return None

    df["timestamp"] = pd.to_datetime(df["timestamp"])
    feature_cols = _feature_cols(df)
    rows = df.dropna(subset=[*feature_cols, "target"]).sort_values("timestamp").reset_index(drop=True)
    if len(rows) < 10:
        print(f"   ✘ {ticker}: pocas filas válidas ({len(rows)})", file=sys.stderr)
        return None

    split = int(len(rows) * (1.0 - test_fraction))
    train, test = rows.iloc[:split], rows.iloc[split:]

    scaler = StandardScaler()
    X_train = scaler.fit_transform(train[feature_cols])
    model = _train_oos_model(X_train, train["target"])

    # Segmento de validación: último VALIDATION_FRACTION del train. El umbral
    # se calibra SOLO con predicciones out-of-fold: el modelo final ha visto
    # todo el train (incluido el bloque), así que sus probabilidades ahí son
    # in-sample y elegirían un umbral degenerado. Cada fila OOF la predice un
    # modelo entrenado solo con filas anteriores (menos el embargo).
    val_start = int(len(train) * (1.0 - VALIDATION_FRACTION))
    val_probs = _oof_validation_probs(train[feature_cols], train["target"], val_start)
    covered = val_probs.dropna()
    if covered.empty:
        best_threshold = DEFAULT_THRESHOLD
    else:
        best_threshold = _calibrate_threshold(train.loc[covered.index, "close"], covered, initial_capital, cost_per_trade, slippage)

    X_test = scaler.transform(test[feature_cols])
    probs = pd.Series(model.predict_proba(X_test)[:, 1], index=test.index)
    prices = test["close"]

    result = run_backtest(
        prices,
        probs,
        initial_capital,
        best_threshold,
        cost_per_trade=cost_per_trade,
        slippage=slippage,
    )
    # Mismo umbral sin costes: aísla el impacto de los costes para el informe.
    result_no_costs = run_backtest(prices, probs, initial_capital, best_threshold)
    # Operaciones ejecutadas del segmento test, para la cartera conjunta.
    schedule = _executed_schedule(
        pd.Series(prices.to_numpy(), index=pd.DatetimeIndex(test["timestamp"])),
        probs,
        best_threshold,
    )

    # Señal híbrida modelo+sentimiento (TRADE-006): misma ventana test, mismo
    # umbral calibrado, pero exigiendo que el sentimiento del día apoye a la
    # probabilidad. Solo si el dataset trae sentimiento.
    hybrid_return = hybrid_sharpe = None
    hybrid_n_trades: int | None = None
    if "sentiment_score" in test.columns:
        hybrid = run_backtest(
            prices,
            probs,
            initial_capital,
            best_threshold,
            cost_per_trade=cost_per_trade,
            slippage=slippage,
            signal_fn=_hybrid_signal_fn(test["sentiment_score"]),
        )
        hybrid_return, hybrid_sharpe, hybrid_n_trades = hybrid.total_return, hybrid.sharpe, hybrid.n_trades

    return OOSResult(
        ticker=ticker.upper(),
        total_return=result.total_return,
        total_return_no_costs=result_no_costs.total_return,
        cagr=result.cagr,
        sharpe=result.sharpe,
        max_drawdown=result.max_drawdown,
        win_rate=result.win_rate,
        buy_hold_return=result.buy_hold_return,
        threshold=best_threshold,
        n_trades=result.n_trades,
        n_test_days=len(test),
        test_start=str(test["timestamp"].iloc[0].date()),
        test_end=str(test["timestamp"].iloc[-1].date()),
        hybrid_return=hybrid_return,
        hybrid_sharpe=hybrid_sharpe,
        hybrid_n_trades=hybrid_n_trades,
        schedule=schedule,
    )


# ── Cartera conjunta (capital compartido) ────────────────────────────────────


@dataclass
class JointPortfolioResult:
    """Métricas de la cartera conjunta sobre una única cuenta de capital compartido."""

    total_return: float
    cagr: float
    sharpe: float
    max_drawdown: float
    win_rate: float
    buy_hold_return: float
    n_trades: int
    n_test_days: int
    test_start: str
    test_end: str
    equity: pd.Series


def _executed_schedule(prices: pd.Series, probs: pd.Series, threshold: float) -> pd.DataFrame:
    """Operaciones que run_backtest ejecutaría en el segmento test.

    Reproduce la máquina de estados de run_backtest con ``execution="next_open"``
    (la única que usa este módulo): la señal se decide al cierre t y se ejecuta
    en t+1, sin lookahead. Se necesita para que la cartera conjunta opere los
    MISMOS días que el backtest individual de cada ticker, sin duplicar su
    lógica de valoración.

    Returns:
        DataFrame indexado como ``prices`` con columnas ``close`` (precio de
        cierre) y ``trade`` (+1 compra ejecutada, -1 venta ejecutada, 0 nada).
    """
    signals = [signal_from_probability(float(p), threshold) for p in probs]
    trades = np.zeros(len(prices), dtype=int)
    pending: Signal | None = None
    holding = False
    for t in range(len(prices)):
        if pending is Signal.BUY and not holding:
            holding = True
            trades[t] = 1
        elif pending is Signal.SELL and holding:
            holding = False
            trades[t] = -1
        pending = None
        if signals[t] is Signal.BUY and not holding:
            pending = Signal.BUY
        elif signals[t] is Signal.SELL and holding:
            pending = Signal.SELL
    return pd.DataFrame({"close": prices.to_numpy(dtype=float), "trade": trades}, index=prices.index)


def simulate_joint_portfolio(
    schedules: dict[str, pd.DataFrame],
    initial_capital: float = DEFAULT_CAPITAL,
    cost_per_trade: float = COST_PER_TRADE,
    slippage: float = SLIPPAGE,
) -> JointPortfolioResult:
    """Simula UNA cuenta con capital compartido sobre las operaciones OOS por ticker.

    A diferencia de la media de métricas, aquí hay una sola caja: las
    estrategias de los tickers compiten por el mismo capital y la equity es la
    del conjunto, así que las correlaciones (simultaneidad de posiciones) y las
    pérdidas de un ticker afectan al capital disponible de los demás.

    Convenciones explícitas:

    - **Asignador**: al abrir posición se asigna ``equity_actual / n_tickers``
      (objetivo equiponderado sobre el capital vivo), recortado a la caja
      disponible. Las pérdidas acumuladas reducen el presupuesto de las
      siguientes entradas; no hay rebalanceo de posiciones abiertas.
    - **Acciones fraccionarias**: permitidas (sin redondeo), igual que en
      run_backtest. Con capital pequeño, el redondeo a acciones enteras
      cambiaría el resultado.
    - **Órdenes**: las mismas que el backtest individual (``_executed_schedule``,
      T+1) y al cierre del día de ejecución. Primero se procesan las ventas
      (liberan caja) y después las compras.
    - **Sin cortos ni apalancamiento**: una posición es larga o no existe; la
      caja nunca queda negativa.
    - **Costes**: los mismos 0.1% de comisión + 0.05% de slippage por operación,
      con los mismos sentidos que run_backtest (comprar paga de más, vender
      cobra de menos).
    - **Índice común**: la cuenta se evalúa en la intersección de las ventanas
      test de todos los tickers (el tramo donde todos tienen datos OOS). La
      cuenta empieza plana: una posición abierta antes del inicio común se
      descarta. Las filas individuales conservan la ventana completa.
    - **win_rate**: % de posiciones CERRADAS con P&L neto positivo; es una
      definición distinta a la del win_rate por ticker, que mide la señal.
      Las posiciones aún abiertas al final no cuentan.
    - **Buy&hold**: equiponderado, sin costes, comprando al inicio común y
      manteniendo hasta el final (la referencia de la misma ventana).
    """
    if not schedules:
        raise ValueError("schedules no puede estar vacío")
    common: pd.Index | None = None
    for schedule in schedules.values():
        idx = pd.Index(schedule.index)
        common = idx if common is None else common.intersection(idx)
    if common is None or len(common) == 0:
        raise ValueError("las ventanas test no se solapan en ninguna fecha")
    common = common.sort_values()

    closes = {ticker: schedule["close"].reindex(common).astype(float) for ticker, schedule in schedules.items()}
    trades = {ticker: schedule["trade"].reindex(common).fillna(0).astype(int) for ticker, schedule in schedules.items()}
    n_tickers = float(len(schedules))

    cash = float(initial_capital)
    shares = {ticker: 0.0 for ticker in schedules}
    cost_basis = {ticker: 0.0 for ticker in schedules}
    equity = np.empty(len(common), dtype=float)
    n_entries = 0
    n_closed = 0
    n_wins = 0

    for i in range(len(common)):
        # 1) Ventas: liberan caja antes de las compras del mismo día.
        for ticker in schedules:
            if trades[ticker].iloc[i] < 0 and shares[ticker] > 0.0:
                proceeds = shares[ticker] * closes[ticker].iloc[i] * (1.0 - cost_per_trade - slippage)
                cash += proceeds
                if proceeds > cost_basis[ticker]:
                    n_wins += 1
                n_closed += 1
                shares[ticker] = 0.0
                cost_basis[ticker] = 0.0
        # 2) Compras: presupuesto equiponderado sobre el capital vivo.
        equity_now = cash + sum(shares[ticker] * closes[ticker].iloc[i] for ticker in schedules)
        for ticker in schedules:
            if trades[ticker].iloc[i] > 0 and shares[ticker] == 0.0:
                budget = min(equity_now / n_tickers, cash)
                if budget <= 0.0:
                    continue
                shares[ticker] = budget / (closes[ticker].iloc[i] * (1.0 + cost_per_trade + slippage))
                cash -= budget
                cost_basis[ticker] = budget
                n_entries += 1
        # 3) Valoración al cierre.
        equity[i] = cash + sum(shares[ticker] * closes[ticker].iloc[i] for ticker in schedules)

    equity_series = pd.Series(equity, index=common)
    total_return = float(equity_series.iloc[-1] / initial_capital - 1.0)
    n_days = len(equity_series) - 1
    cagr = (1.0 + total_return) ** (TRADING_DAYS_PER_YEAR / n_days) - 1.0 if n_days > 0 else 0.0

    bh_shares = {ticker: (initial_capital / n_tickers) / closes[ticker].iloc[0] for ticker in schedules}
    bh_equity = sum(bh_shares[ticker] * closes[ticker] for ticker in schedules)
    buy_hold_return = float(bh_equity.iloc[-1] / initial_capital - 1.0)

    return JointPortfolioResult(
        total_return=total_return,
        cagr=float(cagr),
        sharpe=_daily_sharpe(equity_series, 0.0),
        max_drawdown=max_drawdown(equity_series),
        win_rate=n_wins / n_closed if n_closed else 0.0,
        buy_hold_return=buy_hold_return,
        n_trades=n_entries,
        n_test_days=len(equity_series),
        test_start=str(common[0].date()),
        test_end=str(common[-1].date()),
        equity=equity_series,
    )


# ── Report building ──────────────────────────────────────────────────────────


def build_report(
    tickers: list[str] | None = None,
    test_fraction: float = TEST_FRACTION,
    initial_capital: float = DEFAULT_CAPITAL,
    threshold: float = DEFAULT_THRESHOLD,
) -> pd.DataFrame:
    """Backtest out-of-sample de cada ticker → DataFrame resumen por ticker.

    Añade dos agregados: ``CARTERA_MEDIA`` (media de las métricas por ticker,
    cada uno con su ventana) y ``CARTERA_CONJUNTA`` (una cuenta con capital
    compartido operando las mismas señales out-of-sample, evaluada en la
    ventana común de todos los tickers).
    """
    tickers = tickers or load_catalog()
    rows = []
    schedules: dict[str, pd.DataFrame] = {}
    for ticker in tickers:
        result = backtest_oos_ticker(ticker, test_fraction, initial_capital, threshold)
        if result is None:
            continue
        rows.append(_oos_to_row(result))
        if result.schedule is not None:
            schedules[result.ticker] = result.schedule
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    aggregates = [_portfolio_row(df)]
    if schedules:
        joint = simulate_joint_portfolio(schedules, initial_capital)
        joint_no_costs = simulate_joint_portfolio(schedules, initial_capital, cost_per_trade=0.0, slippage=0.0)
        aggregates.append(_joint_to_row(joint, joint_no_costs))
    return pd.concat([df, pd.DataFrame(aggregates)], ignore_index=True)


def _oos_to_row(result: OOSResult) -> dict[str, float | int | str | None]:
    """Convierte un OOSResult en un dict para el DataFrame."""
    return {
        "ticker": result.ticker,
        "total_return": result.total_return,
        "total_return_no_costs": result.total_return_no_costs,
        "cagr": result.cagr,
        "sharpe": result.sharpe,
        "max_drawdown": result.max_drawdown,
        "win_rate": result.win_rate,
        "buy_hold_return": result.buy_hold_return,
        "threshold": result.threshold,
        "n_trades": result.n_trades,
        "n_test_days": result.n_test_days,
        "test_start": result.test_start,
        "test_end": result.test_end,
        "hybrid_return": result.hybrid_return,
        "hybrid_sharpe": result.hybrid_sharpe,
        "hybrid_n_trades": result.hybrid_n_trades,
    }


def _portfolio_row(df: pd.DataFrame) -> dict[str, float | int | str]:
    """Fila 'CARTERA_MEDIA': media ponderada (pesos iguales) de las métricas por ticker."""
    n = float(len(df))
    if n == 0:
        raise ValueError("no hay filas para construir la cartera")
    return {
        "ticker": "CARTERA_MEDIA",
        "total_return": float(df["total_return"].mean()),
        "total_return_no_costs": float(df["total_return_no_costs"].mean()),
        "cagr": float(df["cagr"].mean()),
        "sharpe": float(df["sharpe"].mean()),
        "max_drawdown": float(df["max_drawdown"].mean()),
        "win_rate": float(df["win_rate"].mean()),
        "buy_hold_return": float(df["buy_hold_return"].mean()),
        "threshold": "",
        "n_trades": int(df["n_trades"].sum()),
        "n_test_days": int(df["n_test_days"].sum()),
        "test_start": str(df["test_start"].min()),
        "test_end": str(df["test_end"].max()),
        # Media de las métricas híbridas; NaN si ningún ticker trae sentimiento.
        "hybrid_return": float(df["hybrid_return"].mean()),
        "hybrid_sharpe": float(df["hybrid_sharpe"].mean()),
        "hybrid_n_trades": int(df["hybrid_n_trades"].sum()),
    }


def _joint_to_row(joint: JointPortfolioResult, joint_no_costs: JointPortfolioResult) -> dict[str, float | int | str]:
    """Fila 'CARTERA_CONJUNTA': métricas de la cuenta única con capital compartido."""
    return {
        "ticker": "CARTERA_CONJUNTA",
        "total_return": joint.total_return,
        "total_return_no_costs": joint_no_costs.total_return,
        "cagr": joint.cagr,
        "sharpe": joint.sharpe,
        "max_drawdown": joint.max_drawdown,
        "win_rate": joint.win_rate,
        "buy_hold_return": joint.buy_hold_return,
        "threshold": "",
        "n_trades": joint.n_trades,
        "n_test_days": joint.n_test_days,
        "test_start": joint.test_start,
        "test_end": joint.test_end,
        # La señal híbrida solo se evalúa por ticker (ver _hybrid_section_lines).
        "hybrid_return": float("nan"),
        "hybrid_sharpe": float("nan"),
        "hybrid_n_trades": 0,
    }


def _fmt_threshold(value: float | str) -> str:
    """Umbral formateado a 2 decimales ('' para las filas agregadas)."""
    return "" if isinstance(value, str) else f"{value:.2f}"


# ── Markdown report ──────────────────────────────────────────────────────────


def _conclusion_lines(df: pd.DataFrame) -> list[str]:
    """Conclusión con números: ¿supera la estrategia a buy&hold out-of-sample?"""
    per_ticker = df[~df["ticker"].str.startswith("CARTERA")]
    media = df[df["ticker"] == "CARTERA_MEDIA"].iloc[0]
    conjunta = df[df["ticker"] == "CARTERA_CONJUNTA"].iloc[0]
    n = len(per_ticker)
    n_beat = int((per_ticker["total_return"] > per_ticker["buy_hold_return"]).sum())
    conj_ret = float(conjunta["total_return"])
    conj_bh = float(conjunta["buy_hold_return"])
    media_ret = float(media["total_return"])
    conj_beats = conj_ret > conj_bh
    majority_beats = n_beat > n / 2

    lines = ["## Conclusión", ""]
    if conj_beats and majority_beats:
        lines += [
            f"**La estrategia SUPERA a buy&hold en el segmento test:** la cartera "
            f"conjunta (una cuenta, capital compartido) rinde {conj_ret:.2%} frente "
            f"a {conj_bh:.2%} del buy&hold equiponderado en la misma ventana, y "
            f"{n_beat} de {n} tickers superan a su buy&hold.",
            "",
            "La ventaja es real en esta ventana concreta, pero el backtest no modela "
            "cambios de régimen (ver Limitaciones), y el modelo se eligió mirando el "
            "histórico. Recomendación prudente: seguir solo en paper trading hasta "
            "que la ventaja se reproduzca en datos realmente nuevos.",
        ]
    else:
        lines += [
            f"**La estrategia NO supera a buy&hold en el segmento test "
            f"(out-of-sample):** la cartera conjunta (una cuenta, capital "
            f"compartido) rinde {conj_ret:.2%} frente a {conj_bh:.2%} de comprar y "
            f"mantener equiponderado, y solo {n_beat} de {n} tickers superan a su "
            f"buy&hold.",
            "",
            "Los retornos espectaculares del backtest in-sample de TRADE-002 "
            "(p. ej. AAPL 1.7M%, cartera 251k%) eran sobreajuste: el modelo se "
            "evaluaba sobre los mismos datos con los que se entrenó. Con evaluación "
            "honesta desaparecen. **No invertir capital real**; la estrategia queda "
            "como ejercicio académico y, como mucho, paper trading para seguir "
            "aprendiendo.",
        ]
    lines += [
        "",
        f"**Cartera conjunta vs media de tickers:** CARTERA_CONJUNTA rinde "
        f"{conj_ret:.2%} (Sharpe {float(conjunta['sharpe']):.2f}, maxDD "
        f"{float(conjunta['max_drawdown']):.2%}) frente a {media_ret:.2%} de "
        f"CARTERA_MEDIA ({(conj_ret - media_ret) * 100:+.1f} pp). La conjunta es la "
        f"cifra comparable: una sola cuenta, posiciones simultáneas y capital "
        f"compartido; la media suma carteras independientes y difiere tanto por el "
        f"efecto de compartir capital como por la ventana (la conjunta usa el tramo "
        f"común de todos los tickers).",
    ]
    conj_ret_no_costs = float(conjunta["total_return_no_costs"])
    media_ret_no_costs = float(media["total_return_no_costs"])
    lines += [
        "",
        f"**Impacto de los costes:** con costes realistas (0.1% comisión + 0.05% "
        f"slippage por operación) y el umbral calibrado por ticker, el retorno de "
        f"la cartera conjunta baja de {conj_ret_no_costs:.2%} a {conj_ret:.2%} "
        f"(CARTERA_MEDIA: {media_ret_no_costs:.2%} → {media_ret:.2%}).",
    ]
    if pd.notna(media["hybrid_return"]):
        lines += [
            "",
            f"**Señal híbrida (modelo + sentimiento, TRADE-006):** exigir que el "
            f"sentimiento del día apoye a la probabilidad del modelo reduce las "
            f"operaciones; en esta ventana la cartera híbrida rinde "
            f"{float(media['hybrid_return']):.2%} frente a "
            f"{media_ret:.2%} de solo-modelo (detalle en la sección "
            f"'Señal híbrida vs solo-modelo').",
        ]
    return lines


def _hybrid_section_lines(df: pd.DataFrame) -> list[str]:
    """Sección 'Señal híbrida vs solo-modelo': misma ventana test, mismo umbral."""
    per_ticker = df[~df["ticker"].str.startswith("CARTERA")]
    cartera = df[df["ticker"] == "CARTERA_MEDIA"].iloc[0]
    solo = float(cartera["total_return"])
    hib = float(cartera["hybrid_return"])
    n = len(per_ticker)
    n_beat = int((per_ticker["hybrid_return"] > per_ticker["total_return"]).sum())

    lines = [
        "## Señal híbrida vs solo-modelo",
        "",
        "La señal híbrida (`signal_from_probability_sentiment`, TRADE-006) exige "
        "que la probabilidad del modelo y el sentimiento del día t estén "
        "**alineados**: BUY si p >= umbral Y sentiment > 0, SELL si p <= 1-umbral "
        "Y sentiment < 0. Se evalúa sobre el **mismo segmento test** y con el "
        "**mismo umbral calibrado** por ticker que la estrategia solo-modelo. El "
        "sentimiento del día t se conoce el día t (sin fuga).",
        "",
        "| ticker | solo-modelo | híbrida | Δ híbrida | operaciones híbrida |",
        "|---|---|---|---|---|",
    ]
    for _, row in per_ticker.iterrows():
        delta = float(row["hybrid_return"]) - float(row["total_return"])
        lines.append(f"| {row['ticker']} | {row['total_return']:.2%} | {row['hybrid_return']:.2%} | {delta:+.2%} | {int(row['hybrid_n_trades'])} |")
    delta = hib - solo
    lines.append(f"| **CARTERA_MEDIA** | **{solo:.2%}** | **{hib:.2%}** | **{delta:+.2%}** | **{int(cartera['hybrid_n_trades'])}** |")
    lines += [""]
    if hib > solo:
        lines.append(
            f"**La híbrida mejora a solo-modelo en esta ventana:** la cartera (media "
            f"de tickers) rinde {hib:.2%} frente a {solo:.2%} de solo-modelo, y {n_beat} "
            f"de {n} tickers mejoran. Filtrar por sentimiento descarta operaciones que "
            f"habrían sido perdedoras."
        )
    else:
        lines.append(
            f"**La híbrida empeora a solo-modelo en esta ventana:** la cartera (media "
            f"de tickers) rinde {hib:.2%} frente a {solo:.2%} de solo-modelo, y solo "
            f"{n_beat} de {n} tickers mejoran. Filtrar por sentimiento descarta "
            f"operaciones; en este segmento, las descartadas habrían aportado retorno."
        )
    if (per_ticker["hybrid_n_trades"] == 0).all():
        lines += [
            "",
            "**Nota sobre los datos de sentimiento:** en este dataset `sentiment_score` "
            "es 0.0 en todo el histórico (las noticias crudas de `data/raw/news_*.csv` "
            "solo cubren jul-ago 2026, fuera de la ventana de precios). Con la regla "
            "estricta (BUY exige sentiment > 0, SELL exige sentiment < 0) la señal "
            "híbrida nunca dispara: 0 operaciones en todos los tickers. La comparativa "
            "es degenerada — no hay sentimiento real con el que alinear el modelo — y "
            "debe re-evaluarse cuando exista cobertura de noticias solapada con los "
            "precios.",
        ]
    return lines


def write_report(df: pd.DataFrame, out_dir: Path) -> Path:
    """Escribe reports/backtest/VIABILIDAD.md con la evaluación honesta."""
    out_dir.mkdir(parents=True, exist_ok=True)
    train_pct = 100.0 * (1.0 - TEST_FRACTION)

    lines: list[str] = [
        "# Evaluación de viabilidad — ¿la estrategia supera a buy&hold? (TRADE-003)",
        "",
        f"Generado: {pd.Timestamp.now():%Y-%m-%d %H:%M}",
        "",
        f"Backtest **out-of-sample**: por ticker se re-entrena el modelo con el "
        f"primer {train_pct:.0f}% cronológico de la serie y se simula SOLO sobre el "
        f"último {100.0 * TEST_FRACTION:.0f}% (segmento test, nunca visto por el "
        f"modelo). Las métricas las calcula `run_backtest` (TRADE-001) sobre ese "
        f"segmento; buy&hold se mide en el MISMO segmento test, no sobre todo el "
        f"histórico.",
        "",
        f"La simulación aplica **{COST_PER_TRADE:.1%} de comisión + "
        f"{SLIPPAGE:.2%} de slippage** por operación (entrada y salida), y el "
        f"umbral de señal se **calibra por ticker** en el último "
        f"{100.0 * VALIDATION_FRACTION:.0f}% del train (rejilla "
        f"{THRESHOLD_GRID[0]:.2f}-{THRESHOLD_GRID[-1]:.2f}, se elige el de mayor "
        f"Sharpe) sobre predicciones **out-of-fold** (cada fila la predice un "
        f"modelo que no la entrenó). El segmento test nunca participa en la "
        f"calibración.",
        "",
        "La tabla por ticker añade dos agregados: **CARTERA_MEDIA** es la media "
        "(pesos iguales) de las métricas por ticker, cada uno con su ventana; "
        "**CARTERA_CONJUNTA** opera UNA sola cuenta con capital compartido sobre "
        "las mismas operaciones out-of-sample: al abrir posición se asigna "
        "capital/n (equiponderado, recortado a la caja disponible), las posiciones "
        "se mantienen según la señal de cada ticker y la equity se evalúa en el "
        "tramo común de las ventanas test. Acciones fraccionarias, sin cortos ni "
        "apalancamiento; el win rate de la conjunta es el % de posiciones cerradas "
        "con P&L positivo.",
        "",
    ]
    lines += _conclusion_lines(df)
    lines += [
        "",
        "## Resultados por ticker (segmento test)",
        "",
        "| ticker | retorno estrategia | retorno buy&hold | umbral | CAGR | Sharpe | maxDD | win rate | operaciones | ventana test |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, row in df.iterrows():
        lines.append(
            f"| {row['ticker']} | {row['total_return']:.2%} | {row['buy_hold_return']:.2%} "
            f"| {_fmt_threshold(row['threshold'])} | {row['cagr']:.2%} | {row['sharpe']:.2f} "
            f"| {row['max_drawdown']:.2%} | {row['win_rate']:.2%} | {row['n_trades']} "
            f"| {row['test_start']} → {row['test_end']} |"
        )
    if df["hybrid_return"].notna().any():
        lines += ["", *_hybrid_section_lines(df)]
    lines += ["", *SURVIVORSHIP_BIAS]
    lines += ["", "## Limitaciones", ""]
    lines += LIMITATIONS

    md_path = out_dir / "VIABILIDAD.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md_path


# ── CLI ──────────────────────────────────────────────────────────────────────


def _print_results(df: pd.DataFrame) -> None:
    """Imprime por stdout las métricas de cada ticker."""
    for _, row in df.iterrows():
        print(
            f"   {row['ticker']:<8} retorno={row['total_return']:>8.2%}  "
            f"buy&hold={row['buy_hold_return']:>8.2%}  umbral={_fmt_threshold(row['threshold']):<5}  "
            f"Sharpe={row['sharpe']:>6.2f}  maxDD={row['max_drawdown']:>8.2%}  "
            f"win={row['win_rate']:>7.2%}"
        )


def main(argv: list[str] | None = None) -> int:
    """Entry point: analiza viabilidad out-of-sample y escribe el informe."""
    parser = argparse.ArgumentParser(description="Backtest out-of-sample y evaluación de viabilidad → reports/backtest/VIABILIDAD.md")
    parser.add_argument("--ticker", nargs="*", default=None, help="Ticker(s); por defecto todo el catálogo")
    parser.add_argument("--test-fraction", type=float, default=TEST_FRACTION, help="Fracción final de la serie usada como test")
    parser.add_argument("--initial-capital", type=float, default=DEFAULT_CAPITAL)
    parser.add_argument("--out", type=Path, default=None, help="Directorio de salida (por defecto reports/backtest/)")
    args = parser.parse_args(argv)

    tickers = [t.upper() for t in args.ticker] if args.ticker else None
    out_dir = args.out if args.out is not None else paths.REPORTS_DIR / "backtest"
    print(f"▶ Viabilidad out-of-sample (test_fraction={args.test_fraction:.0%}): {', '.join(tickers) if tickers else 'todo el catálogo'}")

    df = build_report(tickers, test_fraction=args.test_fraction, initial_capital=args.initial_capital)
    if df.empty:
        print("   No hay datos con features para ningún ticker. Ejecuta make data && make features primero.", file=sys.stderr)
        return 1

    md_path = write_report(df, out_dir)
    print(f"   Informe: {md_path}")
    _print_results(df)
    return 0


if __name__ == "__main__":
    sys.exit(main())
