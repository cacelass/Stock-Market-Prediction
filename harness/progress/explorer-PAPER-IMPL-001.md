# explorer · PAPER-IMPL-001

- **Fecha:** 2026-12-15
- **Veredicto:** ok

## Respuesta
PAPER-IMPL-001..017: las 17 APIs/criterios están evidenciados en código y sus tests dirigidos pasan.
Pytest agrupado de los 17 ficheros primarios: 95 passed, 0 failed (1.93s); extra lookahead de 010: 2 passed.
./init.sh: ENTORNO LISTO — pytest 539 passed, 2 skipped, 1 aviso (python 3.13 vs 3.12 declarado).
Veredicto: PASS 17/17 contra los criterios literales de harness/featureslist.json.

## Dónde está
001 inversion/backtest/candle_backtest.py:30 AmbiguityPolicy(conservative/optimistic/midpoint/close), resolve_exit:90; tests/test_candle_backtest.py 10 passed.
002 inversion/sentiment/stock_emotions.py:22 EMOTIONS[12], classify:82 -> EmotionResult(emotion,confidence):76; tests/test_stock_emotions.py 9 passed.
003 inversion/regime/temporal_clustering.py:25 rolling_correlation_vectors, TemporalMarketStateClusterer:49 fit/predict/state_signatures:82/detect_state:87 (signatures_=cluster_centers_); tests/test_temporal_clustering.py 6 passed.
005 inversion/confidence/bayesian_dropout.py:21 MCDropoutPredictor.predict:53 -> (mean,std); tests/test_bayesian_dropout.py 4 passed.
004 inversion/trading/volts.py:32 cluster_volatility(KMeans init=k-means++), granger_matrix:97; tests/test_volts.py 7 passed.
006 inversion/sentiment/financial_sentiment.py:39 score_text -> pos/neg/uncertainty/polarity/intensity/net_tone desde loughran_mcdonald.json; tests/test_financial_sentiment.py 7 passed.
007 inversion/features/causal_add.py:94 infer_dag -> adjacency DataFrame aciclico (enforce_acyclic:72); tests/test_causal_add.py 5 passed.
008 inversion/trading/ensemble_strategy.py:32 EnsembleTrader.add_strategy:40/signals:52/act:61 weighted combine; tests/test_ensemble_strategy.py 6 passed.
009 inversion/models/tsfm_baseline.py:18 tsfm_features (lags + roll_mean/std_7/30 + expanding_mean), TSFMBaseline:30 fit/predict; tests/test_tsfm_baseline.py 4 passed.
010 inversion/backtest/walk_forward_framework.py:23 walk_forward_validate(embargo=5,cost_bps=10), validate_no_lookahead:94; tests/test_walk_forward_framework.py 4 passed + test_adapt_papers_pass3_eval_risk.py -k lookahead 2 passed.
011 inversion/optimization/fin_guided_portfolio.py:21 sharpe_ratio, :30 omega_ratio, :39 cvar, optimize_portfolio:60 objective sharpe/omega/min_cvar; tests/test_fin_guided_portfolio.py 6 passed.
012 inversion/models/exaone_finance.py:19 _causal_conv1d, :53 MLPRegressor, _build_features:72 pooling+concat variates (mixer proxy, doc:4-5); tests/test_exaone_finance.py 4 passed (3 ConvergenceWarning de sklearn, no fallo).
013 inversion/models/lstm_predictor.py:24 LSTMPredictor.fit:83/predict:75; tests/test_lstm_predictor.py 4 passed.
014 inversion/features/auto_factor.py:65 AutoFactorConstructor.fit:100 construye candidatos, ic Spearman:118 FactorCandidate.ic:62; tests/test_auto_factor.py 5 passed.
015 inversion/rl/advanced_dqn.py:73 DDQNAgent(DQNAgent), :104 DuelingDQNAgent q_values:163; tests/test_advanced_dqn.py 5 passed.
016 inversion/evaluation/strategy_benchmark.py:19 volatility_phases, :29 phase_metrics, :74 summarize_by_phase; tests/test_strategy_benchmark.py 4 passed.
017 inversion/rl/drl_trading.py:66 DQNAgent.act:88/train:105/train_step:93, seed:74 default_rng; tests/test_drl_trading.py 5 passed (fixture sintetica _prices seed=1).

## Riesgos y sorpresas
006: el titulo dice LLM sentiment pero el criterio literal es solo lexicon scores; el modulo declara "No LLM dependency" y menciona VADER "if available" sin codigo VADER/LLM — PASS vs backlog, GAP vs titulo/paper.
012: "MLP mixer" es proxy (MLPRegressor + pooling/concat en _build_features), sin clase MLPMixer ni token-mixing canonico; los tests no asertan causalidad/mixing, solo fit/predict/mask.
017: reproducibilidad evidenciada por seed plumbing + fixture seeded, sin asercion dedicada de determinismo (dos runs iguales) en test_drl_trading.py.
010: validate_no_lookahead no esta en el fichero primario sino en test_adapt_papers_pass3_eval_risk.py (ejecutado aparte, 2 passed).

## Sin verificar
No ejecute la suite completa fichero a fichero por separado (agrupada: 95 passed); el conteo por ticket se deriva de los puntos por fichero en la salida agrupada.
No verifique fidelidad a los papers originales mas alla de los criterios literales del backlog.
