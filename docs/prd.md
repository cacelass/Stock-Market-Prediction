# Product Requirements Document

> Documento **generado** (`documentation update_prd`) desde el estado del proyecto: `references/00-objetivo.md`, `harness/featureslist.json` y `features/*.feature`. No lo edites a mano — se sobrescribe. Actualizado: 2026-12-15

## Objetivo

# Objetivo del proyecto

## Pregunta a responder

Con datos de mercado OHLCV+volumen y sentimiento de noticias, se puede predecir el RIESGO (volatilidad realizada a 10 dias) de un activo mejor que la persistencia simple, y servir esa senal para dimensionar posicion? La direccion a 5 dias se mantiene como senal secundaria.

## Métrica de éxito

Modelo de volatilidad: R2 fuera de muestra >= 0.15 y Spearman >= 0.40 en walk-forward de los 7 tickers. Direccion (secundaria): AUC >= 0.55.

## Datos de partida

Precios diarios OHLCV de 7 tickers (20 anos, yfinance) con features tecnicas derivadas; sentimiento de noticias NewsAPI.ai. Sin datos intradia ni fundamentales.

## Criterio de parada

Si el modelo de volatilidad no bate la persistencia en R2 en al menos 5 de 7 tickers, o el backtest con costes no supera a buy&hold, el proyecto se replantea como analitico/educativo.

## Usuarios

Uso personal y de portfolio: gestion de riesgo y dimensionado de posicion. No es asesoramiento financiero.

## Alcance y no-alcance

ENTRA: forecasting de volatilidad/riesgo, intervalos de confianza, serving por API. NO ENTRA: ejecucion de ordenes reales, datos intradia, ni prediccion de direccion como objetivo principal.

## Restricciones y riesgos

Senales debiles en direccion (probado: AUC~0.55); pocos datos efectivos por ticker; no es asesoramiento financiero.

## Alcance

**Backlog:** 784 done

| Feature | Estado | Título |
|---------|--------|--------|
| DATA-001 | done | EDA del dataset principal |
| FEAT-001 | done | Pipeline de features reproducible |
| MODEL-001 | done | Baseline entrenado y evaluado |
| QA-001 | done | Batería de calidad en verde |
| QA-002 | done | Entorno reproducible: ./init.sh termina en ENTORNO LISTO |
| DATA-002 | done | Descarga multi-ticker parametrizada |
| SENT-001 | done | Recolección de noticias financieras por ticker |
| SENT-002 | done | Analizador de sentimiento financiero (VADER) |
| SENT-003 | done | Fusión de sentimiento en el pipeline de features |
| MODEL-002 | done | Modelo multi-ticker con sentimiento y evaluación por activo |
| API-001 | done | CLI predict --ticker para cualquier activo del catálogo |
| AGENT-001 | done | Agente Python sentiment en el catálogo |
| QA-003 | done | Batería de calidad en verde con el nuevo código |
| TMPL-001 | done | Sincronizar con dskit vía copier y recuperar ficheros de repo |
| TMPL-002 | done | API REST FastAPI para el modelo multi-ticker (use_api) |
| TMPL-003 | done | Calidad de modelo: SHAP + conformal + Optuna |
| TMPL-004 | done | Monitoring de drift y rendimiento (use_monitoring) |
| TMPL-005 | done | RAG local + vault Obsidian (use_rag + graphify) |
| CI-001 | done | CI de GitHub Actions con la puerta del arnés |
| RESEARCH-001 | done | Papers de referencia sobre activos, inversión y sentimiento financiero |
| TRADE-001 | done | Señales de trading y backtesting con métricas de riesgo |
| TRADE-002 | done | Cartera multi-activo y paper trading |
| TRADE-003 | done | Evaluación honesta de viabilidad: informe de riesgo y límites |
| TRADE-004 | done | Backtest realista: costes, slippage y umbral calibrado |
| TRADE-005 | done | Features adicionales: momentum, volatilidad y estacionalidad |
| TRADE-006 | done | Señales híbridas modelo+sentimiento |
| TMPL-006 | done | Sincronizar con dskit 1.16.0: corpus de conocimiento ML y mejoras del arnés |
| SENT-004 | done | Noticias históricas para sentimiento multi-empresa |
| IMP-001 | done | Mejora modelo: importancia de features, umbral de confianza y backtest |
| IMP-002 | done | Re-tuning Optuna con las 32 features actuales y validación walk-forward |
| IMP-003 | done | Tuning honesto: Optuna optimiza sobre walk-forward en vez de un split único |
| IMP-004 | done | Los tests de tuning no deben escribir artefactos en el directorio real |
| IMP-005 | done | Modelo global pooled (todas las tickers) vs modelos por ticker |
| IMP-006 | done | Enrutado híbrido: fallback al modelo global para tickers sin señal propia |
| MOD-001 | done | Comparación honesta de clases de modelo: RF vs HistGradientBoosting y ensemble de semillas |
| SENT-005 | done | Noticias reales: fetch NewsAPI.ai en vivo y histórico GDELT |
| SENT-006 | done | Fetcher NewsAPI.ai en vivo y puntuación de noticias reales |
| DOC-001 | done | README y PRD al día con el ciclo IMP/MOD/SENT |
| FIX-001 | done | mypy estricto en verde para los módulos nuevos (CI rojo tras push) |
| EXP-001 | done | Explorar mejoras RF/HistGBM/Ensemble con walk-forward estricto |
| EXP-002 | done | Re-verificar palancas internas de mejora del modelo (estacionariedad, contexto de mercado, clase, calibración, selección, recencia) |
| EXP-003 | done | Sensibilidad al horizonte/target y baselines triviales: ¿el RF bate a momentum? |
| EXP-004 | done | ¿Los datos predicen volatilidad/riesgo mejor que dirección? (¿pivot de alcance?) |
| EXP-005 | done | Modelo de riesgo: forecasting de volatilidad (aditivo al clasificador direccional) |
| EXP-006 | done | Exponer el modelo de riesgo/volatilidad en la API REST (endpoint /risk) |
| EXP-007 | done | Modelo de volatilidad: añadir features HAR (Corsi 2009) + régimen (literatura) y medir |
| MARKOV-001 | done | Cadenas de Markov + HMM: detección de regímenes y filtrado de señales |
| AUDIT-001 | done | Event Store y cadena de eventos auditable |
| AUDIT-002 | done | Data lineage y artifacts reproducibles |
| AUDIT-007 | done | Integridad, control de acceso y recuperación de auditoría |
| AUDIT-003 | done | Decision Ledger con reason codes y evidencia |
| AUDIT-004 | done | Experiment Registry inmutable y comparación de baselines |
| AUDIT-005 | done | Financial Ledger de doble entrada |
| AUDIT-006 | done | AI Agent Audit de acciones y evidencias |
| AUDIT-008 | done | Separación de entornos y gates de promoción |
| AUDIT-009 | done | Historical Replay y reconstrucción de decisiones |
| AUDIT-010 | done | Reconciliation de posiciones, efectivo y PnL |
| AUDIT-011 | done | Observabilidad operativa y dashboards de Quant Engine |
| AUDIT-012 | done | Auditoría económica y attribution de estrategias |
| AUDIT-013 | done | Audit CLI y documentación operativa |
| AUDIT-014 | done | Suite de integración, replay y fault injection de auditoría |
| PAPER-0001 | done | Evaluate paper: World stock market: more sizeable trend reversal likely in February/March 2010 |
| PAPER-0002 | done | Evaluate paper: Cross-response in correlated financial markets: individual stocks |
| PAPER-0003 | done | Evaluate paper: Understanding stock market instability via graph auto-encoders |
| PAPER-0004 | done | Evaluate paper: Tales of Emotion and Stock in China: Volatility, Causality and Prediction |
| PAPER-0005 | done | Evaluate paper: Trading Devil Final: Backdoor attack via Stock market and Bayesian Optimization |
| PAPER-0006 | done | Evaluate paper: Construct sparse portfolio with mutual fund's favourite stocks in China A share market |
| PAPER-0007 | done | Evaluate paper: The Homogenous Properties of Automated Market Makers |
| PAPER-0008 | done | Evaluate paper: Fitting the Power-law Distribution to the Mexican Stock Market index data |
| PAPER-0009 | done | Evaluate paper: Indian Stock Market Prediction using Augmented Financial Intelligence ML |
| PAPER-0010 | done | Evaluate paper: Limited profit in predictable stock markets |
| PAPER-0011 | done | Evaluate paper: Contextual Quantum Neural Networks for Stock Price Prediction |
| PAPER-0012 | done | Evaluate paper: Slow decay of impact in equity markets |
| PAPER-0013 | done | Evaluate paper: Stock Market Prediction via Deep Learning Techniques: A Survey |
| PAPER-0014 | done | Evaluate paper: GRUvader: Sentiment-Informed Stock Market Prediction |
| PAPER-0015 | done | Evaluate paper: Statistical Facts of Artificial Stock Market |
| PAPER-0016 | done | Evaluate paper: Predicting the Effects of News Sentiments on the Stock Market |
| PAPER-0017 | done | Evaluate paper: Cooperative Multi-Agent Reinforcement Learning for Market Making on Prediction-Market Order Books |
| PAPER-0018 | done | Evaluate paper: Heterogeneous Beliefs Model of Stock Market Predictability |
| PAPER-0019 | done | Evaluate paper: Stock Market Prediction using Natural Language Processing -- A Survey |
| PAPER-0020 | done | Evaluate paper: A Study on the Efficiency of the Indian Stock Market |
| PAPER-0021 | done | Evaluate paper: The Power (Law) of Indian Markets: Analysing NSE and BSE trading statistics |
| PAPER-0022 | done | Evaluate paper: A Machine Learning Model for Stock Market Prediction |
| PAPER-0023 | done | Evaluate paper: The Predictability of Stock Price: Empirical Study onTick Data in Chinese Stock Market |
| PAPER-0024 | done | Evaluate paper: Effectiveness of Artificial Intelligence in Stock Market Prediction based on Machine Learning |
| PAPER-0025 | done | Evaluate paper: Predictive Performance of LSTM Networks on Sectoral Stocks in an Emerging Market: A Case Study of... |
| PAPER-0026 | done | Evaluate paper: BERTopic-Driven Stock Market Predictions: Unraveling Sentiment Insights |
| PAPER-0027 | done | Evaluate paper: A Novel Distributed Representation of News (DRNews) for Stock Market Predictions |
| PAPER-0028 | done | Evaluate paper: Empirical comparison of three models for determining market clearing prices in Turkish day-ahead ... |
| PAPER-0029 | done | Evaluate paper: Deep learning for Stock Market Prediction |
| PAPER-0030 | done | Evaluate paper: Do Weibo platform experts perform better at predicting stock market? |
| PAPER-0031 | done | Evaluate paper: An agent-based computational model for China's stock market and stock index futures market |
| PAPER-0032 | done | Evaluate paper: Time-varying return predictability in the Chinese stock market |
| PAPER-0033 | done | Evaluate paper: Global Stock Market Prediction Based on Stock Chart Images Using Deep Q-Network |
| PAPER-0034 | done | Evaluate paper: Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets |
| PAPER-0035 | done | Evaluate paper: An Optimal Execution Problem with Market Impact |
| PAPER-0036 | done | Evaluate paper: Wealth dynamics in a sentiment-driven market |
| PAPER-0037 | done | Evaluate paper: The Random Forest Model for Analyzing and Forecasting the US Stock Market in the Context of Smart... |
| PAPER-0038 | done | Evaluate paper: MIGA: Mixture-of-Experts with Group Aggregation for Stock Market Prediction |
| PAPER-0039 | done | Evaluate paper: Stock Market Price Prediction using Neural Prophet with Deep Neural Network |
| PAPER-0040 | done | Evaluate paper: Mathew Effect in Artificial Stock Market |
| PAPER-0041 | done | Evaluate paper: Waiting Times in Simulated Stock Markets |
| PAPER-0042 | done | Evaluate paper: Using Deep Learning Neural Networks and Candlestick Chart Representation to Predict Stock Market |
| PAPER-0043 | done | Evaluate paper: Hidden Markov Models for Stock Market Prediction |
| PAPER-0044 | done | Evaluate paper: Facebook drives behavior of passive households in stock markets |
| PAPER-0045 | done | Evaluate paper: Emergence of stylized facts during the opening of stock markets |
| PAPER-0046 | done | Evaluate paper: Predicting the direction of stock market prices using random forest |
| PAPER-0047 | done | Evaluate paper: Deep Reinforcement Learning Approach for Trading Automation in The Stock Market |
| PAPER-0048 | done | Evaluate paper: An Adaptive Tabu Search Algorithm for Market Clearing Problem in Turkish Day-Ahead Market |
| PAPER-0049 | done | Evaluate paper: Market impact and trading profile of large trading orders in stock markets |
| PAPER-0050 | done | Evaluate paper: Antibubble and Prediction of China's stock market and Real-Estate |
| PAPER-0051 | done | Evaluate paper: The Stock Market as a Game: An Agent Based Approach to Trading in Stocks |
| PAPER-0052 | done | Evaluate paper: Exploiting Investors Social Network for Stock Prediction in China's Market |
| PAPER-0053 | done | Evaluate paper: Average cross-responses in correlated financial market |
| PAPER-0054 | done | Evaluate paper: Machine learning in sentiment reconstruction of the simulated stock market |
| PAPER-0055 | done | Evaluate paper: Improving Stock Market Prediction via Heterogeneous Information Fusion |
| PAPER-0056 | done | Evaluate paper: ANN Model to Predict Stock Prices at Stock Exchange Markets |
| PAPER-0057 | done | Evaluate paper: Transformer-Based Deep Learning Model for Stock Price Prediction: A Case Study on Bangladesh Stoc... |
| PAPER-0058 | done | Evaluate paper: Equity Premium Prediction: Taking into Account the Role of Long, even Asymmetric, Swings in Stock... |
| PAPER-0059 | done | Evaluate paper: Why Regression? Binary Encoding Classification Brings Confidence to Stock Market Index Price Pred... |
| PAPER-0060 | done | Evaluate paper: A comparative study of Different Machine Learning Regressors For Stock Market Prediction |
| PAPER-0061 | done | Evaluate paper: SARF: Enhancing Stock Market Prediction with Sentiment-Augmented Random Forest |
| PAPER-0062 | done | Evaluate paper: VolTS: A Volatility-based Trading System to forecast Stock Markets Trend using Statistics and Mac... |
| PAPER-0063 | done | Evaluate paper: Quantifying macroeconomic expectations in stock markets using Google Trends |
| PAPER-0064 | done | Evaluate paper: Visual Attention Model for Cross-sectional Stock Return Prediction and End-to-End Multimodal Mark... |
| PAPER-0065 | done | Evaluate paper: Distribution Network Congestion Management via Strategic Aggregator Intervention in Local Energy ... |
| PAPER-0066 | done | Evaluate paper: Market Impact in a Latent Order Book |
| PAPER-0067 | done | Evaluate paper: Innovative Sentiment Analysis and Prediction of Stock Price Using FinBERT, GPT-4 and Logistic Reg... |
| PAPER-0068 | done | Evaluate paper: An Evaluation of Deep Learning Models for Stock Market Trend Prediction |
| PAPER-0069 | done | Evaluate paper: Towards Understanding the Predictability of Stock Markets from the Perspective of Computational C... |
| PAPER-0070 | done | Evaluate paper: Autonomous Market Intelligence: Agentic AI Nowcasting Predicts Stock Returns |
| PAPER-0071 | done | Evaluate paper: Large Language Models for Financial Aid in Financial Time-series Forecasting |
| PAPER-0072 | done | Evaluate paper: Clustering Multivariate Time Series using Energy Distance |
| PAPER-0073 | done | Evaluate paper: Risk-dependent centrality in economic and financial networks |
| PAPER-0074 | done | Evaluate paper: FinTSBridge: A New Evaluation Suite for Real-world Financial Prediction with Advanced Time Series... |
| PAPER-0075 | done | Evaluate paper: Space-time distributions |
| PAPER-0076 | done | Evaluate paper: StockEmotions: Discover Investor Emotions for Financial Sentiment Analysis and Multivariate Time ... |
| PAPER-0077 | done | Evaluate paper: DICoE@FinSim-3: Financial Hypernym Detection using Augmented Terms and Distance-based Features |
| PAPER-0078 | done | Evaluate paper: Financial Time Series Forecasting using CNN and Transformer |
| PAPER-0079 | done | Evaluate paper: Benchmarking Deep Sequential Models on Volatility Predictions for Financial Time Series |
| PAPER-0080 | done | Evaluate paper: DMS, AE, DAA: methods and applications of adaptive time series model selection, ensemble, and fin... |
| PAPER-0081 | done | Evaluate paper: Financial Bubbles, Real Estate bubbles, Derivative Bubbles, and the Financial and Economic Crisis |
| PAPER-0082 | done | Evaluate paper: Financially Guided Deep Portfolio Optimization |
| PAPER-0083 | done | Evaluate paper: Expressing Multivariate Time Series as Graphs with Time Series Attention Transformer |
| PAPER-0084 | done | Evaluate paper: GluonTS: Probabilistic Time Series Models in Python |
| PAPER-0085 | done | Evaluate paper: Network structure of multivariate time series |
| PAPER-0086 | done | Evaluate paper: A pointwise ergodic theorem for Fuchsian groups |
| PAPER-0087 | done | Evaluate paper: LLM-Mixer: Multiscale Mixing in LLMs for Time Series Forecasting |
| PAPER-0088 | done | Evaluate paper: TimeSeriesExam: A time series understanding exam |
| PAPER-0089 | done | Evaluate paper: Multiple Time Series Ising Model for Financial Market Simulations |
| PAPER-0090 | done | Evaluate paper: Hawkes processes for credit indices time series analysis: How random are trades arrival times? |
| PAPER-0091 | done | Evaluate paper: Modeling stylized facts for financial time series |
| PAPER-0092 | done | Evaluate paper: Dominant Shuffle: A Simple Yet Powerful Data Augmentation for Time-series Prediction |
| PAPER-0093 | done | Evaluate paper: Transformers in Time Series: A Survey |
| PAPER-0094 | done | Evaluate paper: Monte Carlo EM for Deep Time Series Anomaly Detection |
| PAPER-0095 | done | Evaluate paper: Probabilistic Time Series Forecasting with Implicit Quantile Networks |
| PAPER-0096 | done | Evaluate paper: The diagonal slice of Schottky space |
| PAPER-0097 | done | Evaluate paper: Large Language Models for Time Series: A Survey |
| PAPER-0098 | done | Evaluate paper: An Efficient ADMM Algorithm for Structural Break Detection in Multivariate Time Series |
| PAPER-0099 | done | Evaluate paper: Towards Time Series Reasoning with LLMs |
| PAPER-0100 | done | Evaluate paper: Time series aggregation for optimization: One-size-fits-all? |
| PAPER-0101 | done | Evaluate paper: Principal component analysis for second-order stationary vector time series |
| PAPER-0102 | done | Evaluate paper: Data Augmentation for Multivariate Time Series Classification: An Experimental Study |
| PAPER-0103 | done | Evaluate paper: Interventional Time Series Priors for Causal Foundation Models |
| PAPER-0104 | done | Evaluate paper: Time Series Analysis: yesterday, today, tomorrow |
| PAPER-0105 | done | Evaluate paper: Hyperbolic decay time series |
| PAPER-0106 | done | Evaluate paper: The Federal Reserve's Response to the Global Financial Crisis and Its Long-Term Impact: An Interr... |
| PAPER-0107 | done | Evaluate paper: Dynamic Linear Coregionalization for Realistic Synthetic Multivariate Time Series |
| PAPER-0108 | done | Evaluate paper: Latent Gaussian Count Time Series |
| PAPER-0109 | done | Evaluate paper: Self-Interpretable Time Series Prediction with Counterfactual Explanations |
| PAPER-0110 | done | Evaluate paper: What Constitutes Good Contrastive Learning in Time-Series Forecasting? |
| PAPER-0111 | done | Evaluate paper: On the optimal prediction of extreme events in heavy-tailed time series with applications to sola... |
| PAPER-0112 | done | Evaluate paper: Co-occurrence matrices of time series applied to literary works |
| PAPER-0113 | done | Evaluate paper: Multiple Change Point Detection and Validation in Autoregressive Time Series Data |
| PAPER-0114 | done | Evaluate paper: MLAT: Metric Learning for kNN in Streaming Time Series |
| PAPER-0115 | done | Evaluate paper: Combining domain knowledge and statistical models in time series analysis |
| PAPER-0116 | done | Evaluate paper: Deep Generative Models for Synthetic Financial Data: Applications to Portfolio and Risk Modeling |
| PAPER-0117 | done | Evaluate paper: Approximate Probabilistic Inference for Time-Series Data A Robust Latent Gaussian Model With Temp... |
| PAPER-0118 | done | Evaluate paper: Shapelets-Enriched Selective Forecasting using Time Series Foundation Models |
| PAPER-0119 | done | Evaluate paper: FinPT: Financial Risk Prediction with Profile Tuning on Pretrained Foundation Models |
| PAPER-0120 | done | Evaluate paper: Towards Self-Supervised Foundation Models for Critical Care Time Series |
| PAPER-0121 | done | Evaluate paper: Using Causality for Enhanced Prediction of Web Traffic Time Series |
| PAPER-0122 | done | Evaluate paper: The continuous-time limit of quasi score-driven volatility models |
| PAPER-0123 | done | Evaluate paper: Predict, Refine, Synthesize: Self-Guiding Diffusion Models for Probabilistic Time Series Forecasting |
| PAPER-0124 | done | Evaluate paper: A Note on Local Linear Regression for Time Series in Banach Spaces |
| PAPER-0125 | done | Evaluate paper: Intelligent Trading System: Multidimensional financial time series clustering |
| PAPER-0126 | done | Evaluate paper: On Multivariate Financial Time Series Classification |
| PAPER-0127 | done | Evaluate paper: Bitcoin Forecasting with Classical Time Series Models on Prices and Volatility |
| PAPER-0128 | done | Evaluate paper: Structured Black Box Variational Inference for Latent Time Series Models |
| PAPER-0129 | done | Evaluate paper: WaveMoE: A Wavelet-Enhanced Mixture-of-Experts Foundation Model for Time Series Forecasting |
| PAPER-0130 | done | Evaluate paper: JANET: Joint Adaptive predictioN-region Estimation for Time-series |
| PAPER-0131 | done | Evaluate paper: Asset returns and volatility clustering in financial time series |
| PAPER-0132 | done | Evaluate paper: Time Series and Related Topics. In Memory of Ching-Zong Wei |
| PAPER-0133 | done | Evaluate paper: Introducing the Attribution Stability Indicator: a Measure for Time Series XAI Attributions |
| PAPER-0134 | done | Evaluate paper: Lead-lag detection and network clustering for multivariate time series with an application to the... |
| PAPER-0135 | done | Evaluate paper: MQRetNN: Multi-Horizon Time Series Forecasting with Retrieval Augmentation |
| PAPER-0136 | done | Evaluate paper: Estimating the predictability of economic and financial time series |
| PAPER-0137 | done | Evaluate paper: Fast, Interpretable, and Deterministic Time Series Classification With a Bag-of-Receptive-Fields |
| PAPER-0138 | done | Evaluate paper: RAxSS: Retrieval-Augmented Sparse Sampling for Explainable Variable-Length Medical Time Series Cl... |
| PAPER-0139 | done | Evaluate paper: TSKANMixer: Kolmogorov-Arnold Networks with MLP-Mixer Model for Time Series Forecasting |
| PAPER-0140 | done | Evaluate paper: Introduction to Dynamic Linear Models for Time Series Analysis |
| PAPER-0141 | done | Evaluate paper: Changing Data Sources in the Age of Machine Learning for Official Statistics |
| PAPER-0142 | done | Evaluate paper: DOME: Recommendations for supervised machine learning validation in biology |
| PAPER-0143 | done | Evaluate paper: Learning Curves for Decision Making in Supervised Machine Learning: A Survey |
| PAPER-0144 | done | Evaluate paper: Active learning for data streams: a survey |
| PAPER-0145 | done | Evaluate paper: Physics-Inspired Interpretability Of Machine Learning Models |
| PAPER-0146 | done | Evaluate paper: FinRL: Deep Reinforcement Learning Framework to Automate Trading in Quantitative Finance |
| PAPER-0147 | done | Evaluate paper: Privacy-preserving machine learning for healthcare: open challenges and future perspectives |
| PAPER-0148 | done | Evaluate paper: A Benchmark Study of Machine Learning Models for Online Fake News Detection |
| PAPER-0149 | done | Evaluate paper: MerLin: A Discovery Engine for Photonic and Hybrid Quantum Machine Learning |
| PAPER-0150 | done | Evaluate paper: Emotion in Reinforcement Learning Agents and Robots: A Survey |
| PAPER-0151 | done | Evaluate paper: Fourier Learning Machines: Nonharmonic Fourier-Based Neural Networks for Scientific Machine Learning |
| PAPER-0152 | done | Evaluate paper: MEMe: An Accurate Maximum Entropy Method for Efficient Approximations in Large-Scale Machine Lear... |
| PAPER-0153 | done | Evaluate paper: Generalizing Machine Learning Evaluation through the Integration of Shannon Entropy and Rough Set... |
| PAPER-0154 | done | Evaluate paper: ALERT-Transformer: Bridging Asynchronous and Synchronous Machine Learning for Real-Time Event-bas... |
| PAPER-0155 | done | Evaluate paper: Learning Representations from Dendrograms |
| PAPER-0156 | done | Evaluate paper: Public Policymaking for International Agricultural Trade using Association Rules and Ensemble Mac... |
| PAPER-0157 | done | Evaluate paper: Unsupervised Representation Learning with Minimax Distance Measures |
| PAPER-0158 | done | Evaluate paper: Beyond Volume: The Impact of Complex Healthcare Data on the Machine Learning Pipeline |
| PAPER-0159 | done | Evaluate paper: Automatic Machine Learning by Pipeline Synthesis using Model-Based Reinforcement Learning and a G... |
| PAPER-0160 | done | Evaluate paper: Explanatory machine learning for sequential human teaching |
| PAPER-0161 | done | Evaluate paper: Reproducibility in Machine Learning for Health |
| PAPER-0162 | done | Evaluate paper: ML-Schema: Exposing the Semantics of Machine Learning with Schemas and Ontologies |
| PAPER-0163 | done | Evaluate paper: A Framework for Implementing Machine Learning on Omics Data |
| PAPER-0164 | done | Evaluate paper: Stop Explaining Black Box Machine Learning Models for High Stakes Decisions and Use Interpretable... |
| PAPER-0165 | done | Evaluate paper: Teaching Uncertainty Quantification in Machine Learning through Use Cases |
| PAPER-0166 | done | Evaluate paper: The Scientific Method in the Science of Machine Learning |
| PAPER-0167 | done | Evaluate paper: Multimodal Machine Learning for Automated ICD Coding |
| PAPER-0168 | done | Evaluate paper: On-Device Machine Learning: An Algorithms and Learning Theory Perspective |
| PAPER-0169 | done | Evaluate paper: Machine Learning for Health (ML4H) Workshop at NeurIPS 2018 |
| PAPER-0170 | done | Evaluate paper: Bayesian Differential Privacy for Machine Learning |
| PAPER-0171 | done | Evaluate paper: Towards Quantification of Bias in Machine Learning for Healthcare: A Case Study of Renal Failure ... |
| PAPER-0172 | done | Evaluate paper: TapNet: Neural Network Augmented with Task-Adaptive Projection for Few-Shot Learning |
| PAPER-0173 | done | Evaluate paper: Isoelastic Agents and Wealth Updates in Machine Learning Markets |
| PAPER-0174 | done | Evaluate paper: Machine Learning in Python: Main developments and technology trends in data science, machine lear... |
| PAPER-0175 | done | Evaluate paper: Quantum Game Theory in Finance |
| PAPER-0176 | done | Evaluate paper: Law and Adversarial Machine Learning |
| PAPER-0177 | done | Evaluate paper: RESIST: Resilient Decentralized Learning Using Consensus Gradient Descent |
| PAPER-0178 | done | Evaluate paper: A Machine Learning Approach for Recruitment Prediction in Clinical Trial Design |
| PAPER-0179 | done | Evaluate paper: SmartChoices: Hybridizing Programming and Machine Learning |
| PAPER-0180 | done | Evaluate paper: Towards CRISP-ML(Q): A Machine Learning Process Model with Quality Assurance Methodology |
| PAPER-0181 | done | Evaluate paper: Automatic Layout Generation with Applications in Machine Learning Engine Evaluation |
| PAPER-0182 | done | Evaluate paper: Unfairness towards subjective opinions in Machine Learning |
| PAPER-0183 | done | Evaluate paper: Evaluating Machine Learning Models for Supernova Gravitational Wave Signal Classification |
| PAPER-0184 | done | Evaluate paper: An Inertial Newton Algorithm for Deep Learning |
| PAPER-0185 | done | Evaluate paper: U-Fair: Uncertainty-based Multimodal Multitask Learning for Fairer Depression Detection |
| PAPER-0186 | done | Evaluate paper: Alpha MAML: Adaptive Model-Agnostic Meta-Learning |
| PAPER-0187 | done | Evaluate paper: Asymptotics of Network Embeddings Learned via Subsampling |
| PAPER-0188 | done | Evaluate paper: Model-Agnostic Interpretability of Machine Learning |
| PAPER-0189 | done | Evaluate paper: InfoGram and Admissible Machine Learning |
| PAPER-0190 | done | Evaluate paper: ReSet: Learning Recurrent Dynamic Routing in ResNet-like Neural Networks |
| PAPER-0191 | done | Evaluate paper: On Hyperparameter Optimization of Machine Learning Algorithms: Theory and Practice |
| PAPER-0192 | done | Evaluate paper: AutoML-Zero: Evolving Machine Learning Algorithms From Scratch |
| PAPER-0193 | done | Evaluate paper: FinRL-Podracer: High Performance and Scalable Deep Reinforcement Learning for Quantitative Finance |
| PAPER-0194 | done | Evaluate paper: Learning Generative Models across Incomparable Spaces |
| PAPER-0195 | done | Evaluate paper: Transfer Learning with Pre-trained Conditional Generative Models |
| PAPER-0196 | done | Evaluate paper: Is machine learning good or bad for the natural sciences? |
| PAPER-0197 | done | Evaluate paper: DriveML: An R Package for Driverless Machine Learning |
| PAPER-0198 | done | Evaluate paper: The No Free Lunch Theorem, Kolmogorov Complexity, and the Role of Inductive Biases in Machine Lea... |
| PAPER-0199 | done | Evaluate paper: Migration through Machine Learning Lens -- Predicting Sexual and Reproductive Health Vulnerabilit... |
| PAPER-0200 | done | Evaluate paper: Stochastic Trust Region Inexact Newton Method for Large-scale Machine Learning |
| PAPER-0201 | done | Evaluate paper: Federated Learning with Superquantile Aggregation for Heterogeneous Data |
| PAPER-0202 | done | Evaluate paper: Kernel Normalized Convolutional Networks for Privacy-Preserving Machine Learning |
| PAPER-0203 | done | Evaluate paper: Why Interpretability in Machine Learning? An Answer Using Distributed Detection and Data Fusion T... |
| PAPER-0204 | done | Evaluate paper: Proceedings of the 29th International Conference on Machine Learning (ICML-12) |
| PAPER-0205 | done | Evaluate paper: Automated Machine Learning for Unsupervised Tabular Tasks |
| PAPER-0206 | done | Evaluate paper: Learning Flat Latent Manifolds with VAEs |
| PAPER-0207 | done | Evaluate paper: ChainerRL: A Deep Reinforcement Learning Library |
| PAPER-0208 | done | Evaluate paper: Estimation of Corporate Greenhouse Gas Emissions via Machine Learning |
| PAPER-0209 | done | Evaluate paper: Hidden Stratification Causes Clinically Meaningful Failures in Machine Learning for Medical Imaging |
| PAPER-0210 | done | Evaluate paper: Deep Reinforcement Learning for Asset Allocation in US Equities |
| PAPER-0211 | done | Evaluate paper: Optimal Portfolio with Power Utility of Absolute and Relative Wealth |
| PAPER-0212 | done | Evaluate paper: Portfolio Optimization |
| PAPER-0213 | done | Evaluate paper: Cross-validated covariance estimators for high-dimensional minimum-variance portfolios |
| PAPER-0214 | done | Evaluate paper: Optimal Tracking Portfolio with A Ratcheting Capital Benchmark |
| PAPER-0215 | done | Evaluate paper: Optimal portfolio under ratio-type periodic evaluation in stochastic factor models under convex t... |
| PAPER-0216 | done | Evaluate paper: Portfolio optimization with two coherent risk measures |
| PAPER-0217 | done | Evaluate paper: Portfolio Selection with Mandatory Bequest |
| PAPER-0218 | done | Evaluate paper: Sparsity and Stability for Minimum-Variance Portfolios |
| PAPER-0219 | done | Evaluate paper: P vs NP Problem in Portfolio Optimization: Integrating the Markowitz-CAPM Framework with Cardinal... |
| PAPER-0220 | done | Evaluate paper: On the solution existence and stability of polynomial optimization problems |
| PAPER-0221 | done | Evaluate paper: On optimal tracking portfolio in incomplete markets: The reinforcement learning approach |
| PAPER-0222 | done | Evaluate paper: Tukey's transformational ladder for portfolio management |
| PAPER-0223 | done | Evaluate paper: Convergence Analyses of Davis-Yin Splitting via Scaled Relative Graphs II: Convex Optimization Pr... |
| PAPER-0224 | done | Evaluate paper: Risk Sensitive Portfolio Optimization with Default Contagion and Regime-Switching |
| PAPER-0225 | done | Evaluate paper: Optimal design of frame structures with mixed categorical and continuous design variables using t... |
| PAPER-0226 | done | Evaluate paper: Two-Scale Optimization of Graded Lattice Structures respecting Buckling on Micro- and Macroscale |
| PAPER-0227 | done | Evaluate paper: Optimizing Transition Strategies for Small to Medium Sized Portfolios |
| PAPER-0228 | done | Evaluate paper: Portfolio Optimization under Shortfall Risk Constraint |
| PAPER-0229 | done | Evaluate paper: Wasserstein-Kelly Portfolios: A Robust Data-Driven Solution to Optimize Portfolio Growth |
| PAPER-0230 | done | Evaluate paper: Functional portfolio optimization in stochastic portfolio theory |
| PAPER-0231 | done | Evaluate paper: Generalizing Markowitz Portfolio Optimization by a Quadratic Risk Measure |
| PAPER-0232 | done | Evaluate paper: An efficient and easy-to-extend Matlab code of the Moving Morphable Component (MMC) method for th... |
| PAPER-0233 | done | Evaluate paper: Optimizing Sparse Mean-Reverting Portfolio |
| PAPER-0234 | done | Evaluate paper: Portfolio Optimization with Entropic Value-at-Risk |
| PAPER-0235 | done | Evaluate paper: Stochastic (Approximate) Proximal Point Methods: Convergence, Optimality, and Adaptivity |
| PAPER-0236 | done | Evaluate paper: A Risk-Sensitive Portfolio Optimization Problem with Fixed Incomes Securities |
| PAPER-0237 | done | Evaluate paper: Conic-Optimization Based Algorithms for Nonnegative Matrix Factorization |
| PAPER-0238 | done | Evaluate paper: LoCoV: low dimension covariance voting algorithm for portfolio optimization |
| PAPER-0239 | done | Evaluate paper: Survey Descent: A Multipoint Generalization of Gradient Descent for Nonsmooth Optimization |
| PAPER-0240 | done | Evaluate paper: Portfolio optimization with two quasiconvex risk measures |
| PAPER-0241 | done | Evaluate paper: Look-Ahead Benchmark Bias in Portfolio Performance Evaluation |
| PAPER-0242 | done | Evaluate paper: Optimal Bond Portfolios |
| PAPER-0243 | done | Evaluate paper: Belief Propagation Algorithm for Portfolio Optimization Problems |
| PAPER-0244 | done | Evaluate paper: Portfolio Optimization under Correlation Constraint |
| PAPER-0245 | done | Evaluate paper: Convergence Results for Optimal Control Problems Governed by Elliptic Quasivariational Inequalities |
| PAPER-0246 | done | Evaluate paper: Portfolio Optimisation with Causal Networks |
| PAPER-0247 | done | Evaluate paper: Portfolio Optimization of Indonesian Banking Stocks Using Robust Optimization |
| PAPER-0248 | done | Evaluate paper: L1 penalization of volumetric dose objectives in optimal control of PDEs |
| PAPER-0249 | done | Evaluate paper: Multistage Portfolio Optimization: A Duality Result in Conic Market Models |
| PAPER-0250 | done | Evaluate paper: Risk management in multi-objective portfolio optimization under uncertainty |
| PAPER-0251 | done | Evaluate paper: A Smooth Primal-Dual Optimization Framework for Nonsmooth Composite Convex Minimization |
| PAPER-0252 | done | Evaluate paper: Deep Stock Trading: A Hierarchical Reinforcement Learning Framework for Portfolio Optimization an... |
| PAPER-0253 | done | Evaluate paper: Examples of inconsistency in optimization by expected improvement |
| PAPER-0254 | done | Evaluate paper: On Data-Driven Log-Optimal Portfolio: A Sliding Window Approach |
| PAPER-0255 | done | Evaluate paper: On Frequency-Based Optimal Portfolio with Transaction Costs |
| PAPER-0256 | done | Evaluate paper: Relative Robust Portfolio Optimization |
| PAPER-0257 | done | Evaluate paper: On Accelerating Large-Scale Robust Portfolio Optimization |
| PAPER-0258 | done | Evaluate paper: Robustifying Conditional Portfolio Decisions via Optimal Transport |
| PAPER-0259 | done | Evaluate paper: Integrating multiple sources of ordinal information in portfolio optimization |
| PAPER-0260 | done | Evaluate paper: Risk Sensitive Portfolio Optimization in a Jump Diffusion Model with Regimes |
| PAPER-0261 | done | Evaluate paper: Efficient and Near-Optimal Online Portfolio Selection |
| PAPER-0262 | done | Evaluate paper: Self-Supervised Learning of Iterative Solvers for Constrained Optimization |
| PAPER-0263 | done | Evaluate paper: Portfolio Optimization under Convex Incentive Schemes |
| PAPER-0264 | done | Evaluate paper: Deep Reinforcement Learning for Investor-Specific Portfolio Optimization: A Volatility-Guided Ass... |
| PAPER-0265 | done | Evaluate paper: Efficient Solution of Portfolio Optimization Problems via Dimension Reduction and Sparsification |
| PAPER-0266 | done | Evaluate paper: Accelerated Particle Swarm Optimization and Support Vector Machine for Business Optimization and ... |
| PAPER-0267 | done | Evaluate paper: Dynamic optimization of a portfolio |
| PAPER-0268 | done | Evaluate paper: Optimal Sharing Rule for a Household with a Portfolio Management Problem |
| PAPER-0269 | done | Evaluate paper: Necessary and Sufficient Conditions for Frequency-Based Kelly Optimal Portfolio |
| PAPER-0270 | done | Evaluate paper: Deep Reinforcement Learning for Stock Portfolio Optimization |
| PAPER-0271 | done | Evaluate paper: On Cost-Sensitive Distributionally Robust Log-Optimal Portfolio |
| PAPER-0272 | done | Evaluate paper: Optimal Portfolio with Ratio Type Periodic Evaluation under Short-Selling Prohibition |
| PAPER-0273 | done | Evaluate paper: Non-linear shrinkage of the price return covariance matrix is far from optimal for portfolio opti... |
| PAPER-0274 | done | Evaluate paper: Bayesian Optimization for CVaR-based portfolio optimization |
| PAPER-0275 | done | Evaluate paper: Optimal two-parameter portfolio management strategy with transaction costs |
| PAPER-0276 | done | Evaluate paper: Piecewise SOS-Convex Moment Optimization and Applications via Exact Semi-Definite Programs |
| PAPER-0277 | done | Evaluate paper: Random matrix approach for primal-dual portfolio optimization problems |
| PAPER-0278 | done | Evaluate paper: Portfolio Optimization with Robust Covariance and Conditional Value-at-Risk Constraints |
| PAPER-0279 | done | Evaluate paper: Portfolio Construction as Linearly Constrained Separable Optimization |
| PAPER-0280 | done | Evaluate paper: Decomposition Pipeline for Large-Scale Portfolio Optimization with Applications to Near-Term Quan... |
| PAPER-0281 | done | Evaluate paper: A Stochastic Processes Toolkit for Risk Management |
| PAPER-0282 | done | Evaluate paper: Robust blue-green urban flood risk management optimised with a genetic algorithm for multiple rai... |
| PAPER-0283 | done | Evaluate paper: Modelo de maturidade em gerenciamento de riscos em projetos (Project Risk Management Model Maturity) |
| PAPER-0284 | done | Evaluate paper: Sequential Design and Spatial Modeling for Portfolio Tail Risk Measurement |
| PAPER-0285 | done | Evaluate paper: Understanding and managing blockchain protocol risks |
| PAPER-0286 | done | Evaluate paper: Contraction or steady state? An analysis of credit risk management in Italy in the period 2008-2012 |
| PAPER-0287 | done | Evaluate paper: The role of the Model Validation function to manage and mitigate model risk |
| PAPER-0288 | done | Evaluate paper: Next Generation Models for Portfolio Risk Management: An Approach Using Financial Big Data |
| PAPER-0289 | done | Evaluate paper: A generic nonparametric value-at-risk estimator for high dimensions |
| PAPER-0290 | done | Evaluate paper: On the Selection of Loss Severity Distributions to Model Operational Risk |
| PAPER-0291 | done | Evaluate paper: Statistical Emulators for Pricing and Hedging Longevity Risk Products |
| PAPER-0292 | done | Evaluate paper: Multi-curve HJM modelling for risk management |
| PAPER-0293 | done | Evaluate paper: Evaluating Range Value at Risk Forecasts |
| PAPER-0294 | done | Evaluate paper: Physical Climate Risk in Asset Management |
| PAPER-0295 | done | Evaluate paper: On the role of Föllmer-Schweizer minimal martingale measure in Risk Sensitive control Asset Manag... |
| PAPER-0296 | done | Evaluate paper: Liquidity Stress Testing in Asset Management -- Part 3. Managing the Asset-Liability Liquidity Risk |
| PAPER-0297 | done | Evaluate paper: Innovative Application of Artificial Intelligence Technology in Bank Credit Risk Management |
| PAPER-0298 | done | Evaluate paper: Enhancing Efficiency of Pension Schemes through Effective Risk Governance: A Kenyan Perspective |
| PAPER-0299 | done | Evaluate paper: Marking Systemic Portfolio Risk with Application to the Correlation Skew of Equity Baskets |
| PAPER-0300 | done | Evaluate paper: Introducing Variety in Risk Management |
| PAPER-0301 | done | Evaluate paper: Governance, Risk, and Regulation: A Framework for Improving Efficiency in Kenyan Pension Funds |
| PAPER-0302 | done | Evaluate paper: Implementing portfolio risk management and hedging in practice |
| PAPER-0303 | done | Evaluate paper: Liquidity Stress Testing in Asset Management -- Part 2. Modeling the Asset Liquidity Risk |
| PAPER-0304 | done | Evaluate paper: Risk Concentration and Diversification: Second-Order Properties |
| PAPER-0305 | done | Evaluate paper: Measuring and Managing Carbon Risk in Investment Portfolios |
| PAPER-0306 | done | Evaluate paper: Cyber Risk Assessment for Capital Management |
| PAPER-0307 | done | Evaluate paper: Building a Dynamic System of Advanced Risk Management and Risk Assessment of the Company |
| PAPER-0308 | done | Evaluate paper: Conditional value-at-risk under reward-penalty mechanism with applications to robust portfolio ma... |
| PAPER-0309 | done | Evaluate paper: On Fairness of Systemic Risk Measures |
| PAPER-0310 | done | Evaluate paper: Portfolio Optimization and Tail-Risk Analytics of Actively Managed ETFs |
| PAPER-0311 | done | Evaluate paper: Combining Reinforcement Learning and Barrier Functions for Adaptive Risk Management in Portfolio ... |
| PAPER-0312 | done | Evaluate paper: Risk Measures for the Climate Transition Age: Why Symmetric Risk Budgets are unlikely to mitigate... |
| PAPER-0313 | done | Evaluate paper: Optimal risk sharing, equilibria, and welfare with empirically realistic risk attitudes |
| PAPER-0314 | done | Evaluate paper: Beyond probability-impact matrices in project risk management: A quantitative methodology for ris... |
| PAPER-0315 | done | Evaluate paper: Tail models and the statistical limit of accuracy in risk assessment |
| PAPER-0316 | done | Evaluate paper: Risk Management with Tail Quasi-Linear Means |
| PAPER-0317 | done | Evaluate paper: Project Risk Management from the bottom-up: Activity Risk Index |
| PAPER-0318 | done | Evaluate paper: What is the best risk measure in practice? A comparison of standard measures |
| PAPER-0319 | done | Evaluate paper: Climate Risk Stress Testing in California: A Geospatial Framework for Banking and Climate-Exposed... |
| PAPER-0320 | done | Evaluate paper: A General Duality Relation with Applications in Quantitative Risk Management |
| PAPER-0321 | done | Evaluate paper: Determining Insolvency Regions in Banks: A Stochastic Dynamic Approach Integrating Liquidity and ... |
| PAPER-0322 | done | Evaluate paper: A new approach for scenario generation in Risk management |
| PAPER-0323 | done | Evaluate paper: The Epistemic Risk of Risk: A Modal Framework for Quantitative Risk Management |
| PAPER-0324 | done | Evaluate paper: A risk management approach to capital allocation |
| PAPER-0325 | done | Evaluate paper: Decision-Making Frameworks for Network Resilience -- Managing and Mitigating Systemic (Cyber) Risk |
| PAPER-0326 | done | Evaluate paper: Game-theoretic approach to risk-sensitive benchmarked asset management |
| PAPER-0327 | done | Evaluate paper: Adaptive Bernstein Copulas and Risk Management |
| PAPER-0328 | done | Evaluate paper: Value-at-Risk time scaling for long-term risk estimation |
| PAPER-0329 | done | Evaluate paper: Congressional Districting: "Rocks-Pebbles-Sand" |
| PAPER-0330 | done | Evaluate paper: An initial approach to Risk Management of Funding Costs |
| PAPER-0331 | done | Evaluate paper: Risk management in the Artificial Intelligence Act |
| PAPER-0332 | done | Evaluate paper: Generative AI Enhanced Financial Risk Management Information Retrieval |
| PAPER-0333 | done | Evaluate paper: IoT-Driven Smart Management in Broiler Farming: Simulation of Remote Sensing and Control Systems |
| PAPER-0334 | done | Evaluate paper: Value-at-Risk- and Expectile-based Systemic Risk Measures and Second-order Asymptotics: With Appl... |
| PAPER-0335 | done | Evaluate paper: Impacts of National Cultures on Managerial Decisions of Engaging in Core Earnings Management |
| PAPER-0336 | done | Evaluate paper: Optimizing S-shaped utility and implications for risk management |
| PAPER-0337 | done | Evaluate paper: Distributed Kaplan-Meier Analysis via the Influence Function with Application to COVID-19 and COV... |
| PAPER-0338 | done | Evaluate paper: Real-time Risk Metrics for Programmatic Stablecoin Crypto Asset-Liability Management (CALM) |
| PAPER-0339 | done | Evaluate paper: Wrong-Way Bounds in Counterparty Credit Risk Management |
| PAPER-0340 | done | Evaluate paper: Theoretical Sensitivity Analysis for Quantitative Operational Risk Management |
| PAPER-0341 | done | Evaluate paper: Expected Shortfall as a Tool for Financial Risk Management |
| PAPER-0342 | done | Evaluate paper: Quantitative Risk Management in Volatile Markets with an Expectile-Based Framework for the FTSE I... |
| PAPER-0343 | done | Evaluate paper: A Personal data Value at Risk Approach |
| PAPER-0344 | done | Evaluate paper: Extremal Analysis of Flooding Risk and Management |
| PAPER-0345 | done | Evaluate paper: Psychological model of the investor and manager behavior in risk |
| PAPER-0346 | done | Evaluate paper: Shortfall Deviation Risk: An alternative to risk measurement |
| PAPER-0347 | done | Evaluate paper: Model Risk Management for Generative AI In Financial Institutions |
| PAPER-0348 | done | Evaluate paper: Methods for Uncertainty Representation in Risk Management: A Comparative Review and Decision-Orie... |
| PAPER-0349 | done | Evaluate paper: A unified approach to pricing and risk management of equity and credit risk |
| PAPER-0350 | done | Evaluate paper: Risk Analysis in the Selection of Project Managers Based on ANP and FMEA |
| PAPER-0351 | done | Evaluate paper: Econophysics: Empirical facts and agent-based models |
| PAPER-0352 | done | Evaluate paper: Explaining Risks: Axiomatic Risk Attributions for Financial Models |
| PAPER-0353 | done | Evaluate paper: Sig-SDEs model for quantitative finance |
| PAPER-0354 | done | Evaluate paper: Quantitative Methods in Finance |
| PAPER-0355 | done | Evaluate paper: The US 2000-2003 Market Descent: Clarifications |
| PAPER-0356 | done | Evaluate paper: Research Streams in Biodiversity Finance: A Bibliometric Analysis and Research Agenda |
| PAPER-0357 | done | Evaluate paper: A model-free approach to continuous-time finance |
| PAPER-0358 | done | Evaluate paper: Regime Detection in Latent Factor Models -- A Bayesian Decision-Theoretic Approach |
| PAPER-0359 | done | Evaluate paper: Large Language Models in Finance: A Survey |
| PAPER-0360 | done | Evaluate paper: How Decentralized is the Governance of Blockchain-based Finance: Empirical Evidence from four Gov... |
| PAPER-0361 | done | Evaluate paper: Uncovering the mesoscale structure of the credit default swap market to improve portfolio risk mo... |
| PAPER-0362 | done | Evaluate paper: The Inverted Parabola World of Classical Quantitative Finance: Non-Equilibrium and Non-Perturbati... |
| PAPER-0363 | done | Evaluate paper: Self-Financing Trading and the Ito-Doeblin Lemma |
| PAPER-0364 | done | Evaluate paper: The Quantitative Finance Aspects of Automated Market Markers in DeFi |
| PAPER-0365 | done | Evaluate paper: Interpretable Hypothesis-Driven Trading:A Rigorous Walk-Forward Validation Framework for Market M... |
| PAPER-0366 | done | Evaluate paper: Impact of the Global Crisis on SME Internal vs. External Financing in China |
| PAPER-0367 | done | Evaluate paper: Risk Measures in Quantitative Finance |
| PAPER-0368 | done | Evaluate paper: FX Options in Target Zone |
| PAPER-0369 | done | Evaluate paper: Multilayer heat equations: application to finance |
| PAPER-0370 | done | Evaluate paper: Behavioral Finance -- Asset Prices Predictability, Equity Premium Puzzle, Volatility Puzzle: The ... |
| PAPER-0371 | done | Evaluate paper: Polynomial Diffusions and Applications in Finance |
| PAPER-0372 | done | Evaluate paper: Neural Network-based Automatic Factor Construction |
| PAPER-0373 | done | Evaluate paper: Unlocking The Future of Food Security Through Access to Finance for Sustainable Agribusiness Perf... |
| PAPER-0374 | done | Evaluate paper: A Quantum algorithm for linear PDEs arising in Finance |
| PAPER-0375 | done | Evaluate paper: MME-Finance: A Multimodal Finance Benchmark for Expert-level Understanding and Reasoning |
| PAPER-0376 | done | Evaluate paper: Text mining arXiv: a look through quantitative finance papers |
| PAPER-0377 | done | Evaluate paper: Detecting intraday financial market states using temporal clustering |
| PAPER-0378 | done | Evaluate paper: A Terminology and Quantitative Framework for Assessing the Habitability of Solar System and Extra... |
| PAPER-0379 | done | Evaluate paper: Bitcoin, Currencies, and Fragility |
| PAPER-0380 | done | Evaluate paper: Constrained Tabular Diffusion for Finance |
| PAPER-0381 | done | Evaluate paper: Honest Small Decision Models for Finance: Scale, Specialization Collapse, and Mixed-Corpus Remedi... |
| PAPER-0382 | done | Evaluate paper: EXAONE Finance 1.0: An Attention-free Time Series Foundation Model for Financial Time Series |
| PAPER-0383 | done | Evaluate paper: The Evolution of Reinforcement Learning in Quantitative Finance: A Survey |
| PAPER-0384 | done | Evaluate paper: Introduction to Solving Quant Finance Problems with Time-Stepped FBSDE and Deep Learning |
| PAPER-0385 | done | Evaluate paper: Explaining AI in Finance: Past, Present, Prospects |
| PAPER-0386 | done | Evaluate paper: Free Lunch |
| PAPER-0387 | done | Evaluate paper: FinRL: A Deep Reinforcement Learning Library for Automated Stock Trading in Quantitative Finance |
| PAPER-0388 | done | Evaluate paper: AI in Finance: Challenges, Techniques and Opportunities |
| PAPER-0389 | done | Evaluate paper: A Rational Finance Explanation of the Stock Predictability Puzzle |
| PAPER-0390 | done | Evaluate paper: The LLM Pro Finance Suite: Multilingual Large Language Models for Financial Applications |
| PAPER-0391 | done | Evaluate paper: X-Value adjustments: accounting versus economic management perspectives |
| PAPER-0392 | done | Evaluate paper: Generative Adversarial Networks in finance: an overview |
| PAPER-0393 | done | Evaluate paper: QuantMind: A Context-Engineering Based Knowledge Framework for Quantitative Finance |
| PAPER-0394 | done | Evaluate paper: Recent Advances in Reinforcement Learning in Finance |
| PAPER-0395 | done | Evaluate paper: The Role of Social Feedback in Financing of Technology Ventures |
| PAPER-0396 | done | Evaluate paper: Large language models in finance : what is financial sentiment? |
| PAPER-0397 | done | Evaluate paper: Biased Roulette Wheel: A Quantitative Trading Strategy Approach |
| PAPER-0398 | done | Evaluate paper: IT Strategic alignment in the decentralized finance (DeFi): CBDC and digital currencies |
| PAPER-0399 | done | Evaluate paper: International Trade Finance from the Origins to the Present: Market Structures, Regulation and Go... |
| PAPER-0400 | done | Evaluate paper: Rational Finance Approach to Behavioral Option Pricing |
| PAPER-0401 | done | Evaluate paper: The rise of digital finance: Financial inclusion or debt trap |
| PAPER-0402 | done | Evaluate paper: Bank Networks from Text: Interrelations, Centrality and Determinants |
| PAPER-0403 | done | Evaluate paper: A Scoping Review of ChatGPT Research in Accounting and Finance |
| PAPER-0404 | done | Evaluate paper: Re(Visiting) Time Series Foundation Models in Finance |
| PAPER-0405 | done | Evaluate paper: The financial framework of the sustainability of health universal coverage in Italy. A quantitati... |
| PAPER-0406 | done | Evaluate paper: Artificial Intelligence-based Analysis of Change in Public Finance between US and International M... |
| PAPER-0407 | done | Evaluate paper: From Deep Learning to LLMs: A survey of AI in Quantitative Investment |
| PAPER-0408 | done | Evaluate paper: Analyzing Nursing Assistant Attitudes Towards Empathic Geriatric Caregiving Using Quantitative Et... |
| PAPER-0409 | done | Evaluate paper: Statistical properties of stock order books: empirical results and models |
| PAPER-0410 | done | Evaluate paper: De-risking renewable energy investments: Assessing contract design and project finance using oper... |
| PAPER-0411 | done | Evaluate paper: A framework for anomaly detection using language modeling, and its applications to finance |
| PAPER-0412 | done | Evaluate paper: Fractional processes as models in stochastic finance |
| PAPER-0413 | done | Evaluate paper: Nonlinear PDEs risen when solving some optimization problems in finance, and their solutions |
| PAPER-0414 | done | Evaluate paper: Causal Discovery via Simultaneous DAG Recovery Using the Angles Space of Directional Dependence M... |
| PAPER-0415 | done | Evaluate paper: FTX's downfall and Binance's consolidation: The fragility of centralised digital finance |
| PAPER-0416 | done | Evaluate paper: Decentralized Finance (DeFi) |
| PAPER-0417 | done | Evaluate paper: Using pseudo-parabolic and fractional equations for option pricing in jump diffusion models |
| PAPER-0418 | done | Evaluate paper: Integration Amplitude Loading as a General Primitive for Quantum Monte Carlo Integration in Finance |
| PAPER-0419 | done | Evaluate paper: Epistemic Limits of Empirical Finance: Causal Reductionism and Self-Reference |
| PAPER-0420 | done | Evaluate paper: On the new properties of conditional expectations with applications in finance |
| PAPER-0421 | done | Evaluate paper: Learn to Accumulate Evidence from All Training Samples: Theory and Practice |
| PAPER-0422 | done | Evaluate paper: The Modern Mathematics of Deep Learning |
| PAPER-0423 | done | Evaluate paper: Deep Learning and Computational Physics (Lecture Notes) |
| PAPER-0424 | done | Evaluate paper: Monodense Deep Neural Model for Determining Item Price Elasticity |
| PAPER-0425 | done | Evaluate paper: A multitask deep learning model for real-time deployment in embedded systems |
| PAPER-0426 | done | Evaluate paper: DILIE: Deep Internal Learning for Image Enhancement |
| PAPER-0427 | done | Evaluate paper: Deep learning observables in computational fluid dynamics |
| PAPER-0428 | done | Evaluate paper: Generalized Regularized Evidential Deep Learning Models: Theory and Comprehensive Evaluation |
| PAPER-0429 | done | Evaluate paper: Activation Analysis of a Byte-Based Deep Neural Network for Malware Classification |
| PAPER-0430 | done | Evaluate paper: Predicting Thrombectomy Recanalization from CT Imaging Using Deep Learning Models |
| PAPER-0431 | done | Evaluate paper: PePR: Performance Per Resource Unit as a Metric to Promote Small-Scale Deep Learning in Medical I... |
| PAPER-0432 | done | Evaluate paper: DeepCFL: Deep Contextual Features Learning from a Single Image |
| PAPER-0433 | done | Evaluate paper: Solution of Physics-based Bayesian Inverse Problems with Deep Generative Priors |
| PAPER-0434 | done | Evaluate paper: Hybrid deep learning-based strategy for the hepatocellular carcinoma cancer grade classification ... |
| PAPER-0435 | done | Evaluate paper: Memorization in Deep Neural Networks: Does the Loss Function matter? |
| PAPER-0436 | done | Evaluate paper: DCIL: Deep Contextual Internal Learning for Image Restoration and Image Retargeting |
| PAPER-0437 | done | Evaluate paper: On the approximation of rough functions with deep neural networks |
| PAPER-0438 | done | Evaluate paper: AI for trading strategies |
| PAPER-0439 | done | Evaluate paper: On ADMM in Deep Learning: Convergence and Saturation-Avoidance |
| PAPER-0440 | done | Evaluate paper: Why & When Deep Learning Works: Looking Inside Deep Learnings |
| PAPER-0441 | done | Evaluate paper: BDLOB: Bayesian Deep Convolutional Neural Networks for Limit Order Books |
| PAPER-0442 | done | Evaluate paper: Chord Label Personalization through Deep Learning of Integrated Harmonic Interval-based Represent... |
| PAPER-0443 | done | Evaluate paper: A Brief Survey of Deep Reinforcement Learning |
| PAPER-0444 | done | Evaluate paper: A physics-assisted deep neural network-based closure framework for velocity gradient dynamics in ... |
| PAPER-0445 | done | Evaluate paper: ScreenerNet: Learning Self-Paced Curriculum for Deep Neural Networks |
| PAPER-0446 | done | Evaluate paper: Classifying Options for Deep Reinforcement Learning |
| PAPER-0447 | done | Evaluate paper: Explainable Deep Learning: A Field Guide for the Uninitiated |
| PAPER-0448 | done | Evaluate paper: On the Importance of Strong Baselines in Bayesian Deep Learning |
| PAPER-0449 | done | Evaluate paper: 151 Estrategias de Trading (151 Trading Strategies) |
| PAPER-0450 | done | Evaluate paper: Vibe-Trading: Towards Agent-Native Trading |
| PAPER-0451 | done | Evaluate paper: Practical Deep Reinforcement Learning Approach for Stock Trading |
| PAPER-0452 | done | Evaluate paper: Deep Reinforcement Learning: An Overview |
| PAPER-0453 | done | Evaluate paper: Deep Bayesian Multi-Target Learning for Recommender Systems |
| PAPER-0454 | done | Evaluate paper: Generalization in Deep Learning |
| PAPER-0455 | done | Evaluate paper: Multi-agent Deep Reinforcement Learning with Extremely Noisy Observations |
| PAPER-0456 | done | Evaluate paper: Biologically inspired architectures for sample-efficient deep reinforcement learning |
| PAPER-0457 | done | Evaluate paper: Deep Learning Model for Finding New Superconductors |
| PAPER-0458 | done | Evaluate paper: Application of deep reinforcement learning for Indian stock trading automation |
| PAPER-0459 | done | Evaluate paper: Comparing Deep Reinforcement Learning and Evolutionary Methods in Continuous Control |
| PAPER-0460 | done | Evaluate paper: Playing Atari with Deep Reinforcement Learning |
| PAPER-0461 | done | Evaluate paper: The Peril of Popular Deep Learning Uncertainty Estimation Methods |
| PAPER-0462 | done | Evaluate paper: An Application of Deep Reinforcement Learning to Algorithmic Trading |
| PAPER-0463 | done | Evaluate paper: How to Discount Deep Reinforcement Learning: Towards New Dynamic Strategies |
| PAPER-0464 | done | Evaluate paper: Deep learning for photoacoustic imaging: a survey |
| PAPER-0465 | done | Evaluate paper: Model-Based Regularization for Deep Reinforcement Learning with Transcoder Networks |
| PAPER-0466 | done | Evaluate paper: PathologyGAN: Learning deep representations of cancer tissue |
| PAPER-0467 | done | Evaluate paper: Ensemble properties of high frequency data and intraday trading rules |
| PAPER-0468 | done | Evaluate paper: Layer-Specific Adaptive Learning Rates for Deep Networks |
| PAPER-0469 | done | Evaluate paper: Convex Dominance in Deep Learning I: A Scaling Law of Loss and Learning Rate |
| PAPER-0470 | done | Evaluate paper: Multi-annotator Deep Learning: A Probabilistic Framework for Classification |
| PAPER-0471 | done | Evaluate paper: Conditional Deep Gaussian Processes: empirical Bayes hyperdata learning |
| PAPER-0472 | done | Evaluate paper: Compute and Energy Consumption Trends in Deep Learning Inference |
| PAPER-0473 | done | Evaluate paper: Iterative Surrogate Model Optimization (ISMO): An active learning algorithm for PDE constrained o... |
| PAPER-0474 | done | Evaluate paper: Dynamic Grid Trading Strategy: From Zero Expectation to Market Outperformance |
| PAPER-0475 | done | Evaluate paper: Theoretical Perspectives on Deep Learning Methods in Inverse Problems |
| PAPER-0476 | done | Evaluate paper: An Information-Theoretic Optimality Principle for Deep Reinforcement Learning |
| PAPER-0477 | done | Evaluate paper: Birds look like cars: Adversarial analysis of intrinsically interpretable deep learning |
| PAPER-0478 | done | Evaluate paper: Financial Trading as a Game: A Deep Reinforcement Learning Approach |
| PAPER-0479 | done | Evaluate paper: Deep conditional distribution learning via conditional Föllmer flow |
| PAPER-0480 | done | Evaluate paper: Deep Reinforcement Learning for Automated Stock Trading: An Ensemble Strategy |
| PAPER-0481 | done | Evaluate paper: DGM: A deep learning algorithm for solving partial differential equations |
| PAPER-0482 | done | Evaluate paper: On Improving Deep Reinforcement Learning for POMDPs |
| PAPER-0483 | done | Evaluate paper: d3rlpy: An Offline Deep Reinforcement Learning Library |
| PAPER-0484 | done | Evaluate paper: ZPD Teaching Strategies for Deep Reinforcement Learning from Demonstrations |
| PAPER-0485 | done | Evaluate paper: Backtest of Trading Systems on Candle Charts |
| PAPER-0486 | done | Evaluate paper: Deep Reinforcement Learning for Multi-Domain Dialogue Systems |
| PAPER-0487 | done | Evaluate paper: Deep Iterative and Adaptive Learning for Graph Neural Networks |
| PAPER-0488 | done | Evaluate paper: Reimagining Application User Interface (UI) Design using Deep Learning Methods: Challenges and Op... |
| PAPER-0489 | done | Evaluate paper: An Ensemble Method of Deep Reinforcement Learning for Automated Cryptocurrency Trading |
| PAPER-0490 | done | Evaluate paper: Deep Metric Learning by Online Soft Mining and Class-Aware Attention |
| PAPER-0491 | done | Evaluate paper: The Open Ant: A Robot Platform for Reinforcement Learning Research |
| PAPER-0492 | done | Evaluate paper: Value Bonuses using Ensemble Errors for Exploration in Reinforcement Learning |
| PAPER-0493 | done | Evaluate paper: Causal-Paced Deep Reinforcement Learning |
| PAPER-0494 | done | Evaluate paper: Exploring Hierarchy-Aware Inverse Reinforcement Learning |
| PAPER-0495 | done | Evaluate paper: Towards Formalizing Reinforcement Learning Theory: A Robbins-Siegmund Approach |
| PAPER-0496 | done | Evaluate paper: Anderson Acceleration for Reinforcement Learning |
| PAPER-0497 | done | Evaluate paper: A Tutorial on Meta-Reinforcement Learning |
| PAPER-0498 | done | Evaluate paper: Stabilizing Extreme Q-learning by Maclaurin Expansion |
| PAPER-0499 | done | Evaluate paper: MERL: Multi-Head Reinforcement Learning |
| PAPER-0500 | done | Evaluate paper: Compression and Localization in Reinforcement Learning for ATARI Games |
| PAPER-0501 | done | Evaluate paper: Accelerating Training in Pommerman with Imitation and Reinforcement Learning |
| PAPER-0502 | done | Evaluate paper: Reinforcement Learning with Stepwise Fairness Constraints |
| PAPER-0503 | done | Evaluate paper: Will it Blend? Composing Value Functions in Reinforcement Learning |
| PAPER-0504 | done | Evaluate paper: Memory-Efficient Episodic Control Reinforcement Learning with Dynamic Online k-means |
| PAPER-0505 | done | Evaluate paper: Sample-Efficient Reinforcement Learning with Maximum Entropy Mellowmax Episodic Control |
| PAPER-0506 | done | Evaluate paper: A Demonstration of Issues with Value-Based Multiobjective Reinforcement Learning Under Stochastic... |
| PAPER-0507 | done | Evaluate paper: Learning Multimodal Transition Dynamics for Model-Based Reinforcement Learning |
| PAPER-0508 | done | Evaluate paper: Time Adaptive Reinforcement Learning |
| PAPER-0509 | done | Evaluate paper: An Optimistic Perspective on Offline Reinforcement Learning |
| PAPER-0510 | done | Evaluate paper: Directed Policy Gradient for Safe Reinforcement Learning with Human Advice |
| PAPER-0511 | done | Evaluate paper: Constrained Reinforcement Learning Using Successor Representations |
| PAPER-0512 | done | Evaluate paper: Learning to Navigate in Mazes with Novel Layouts using Abstract Top-down Maps |
| PAPER-0513 | done | Evaluate paper: Reinforcement learning with learned gadgets to tackle hard quantum problems on real hardware |
| PAPER-0514 | done | Evaluate paper: Pre-trained Word Embeddings for Goal-conditional Transfer Learning in Reinforcement Learning |
| PAPER-0515 | done | Evaluate paper: FairDICE: Fairness-Driven Offline Multi-Objective Reinforcement Learning |
| PAPER-0516 | done | Evaluate paper: Impoola: The Power of Average Pooling for Image-Based Deep Reinforcement Learning |
| PAPER-0517 | done | Evaluate paper: Vanishing Bias Heuristic-guided Reinforcement Learning Algorithm |
| PAPER-0518 | done | Evaluate paper: Rating-based Reinforcement Learning |
| PAPER-0519 | done | Evaluate paper: Burning RED: Unlocking Subtask-Driven Reinforcement Learning and Risk-Awareness in Average-Reward... |
| PAPER-0520 | done | Evaluate paper: Comparison and Unification of Three Regularization Methods in Batch Reinforcement Learning |
| PAPER-0521 | done | Evaluate paper: RLCache: Automated Cache Management Using Reinforcement Learning |
| PAPER-0522 | done | Evaluate paper: Language-Conditioned Reinforcement Learning to Solve Misunderstandings with Action Corrections |
| PAPER-0523 | done | Evaluate paper: Maximum Entropy Model-based Reinforcement Learning |
| PAPER-0524 | done | Evaluate paper: Sample-Efficient Reinforcement Learning via Counterfactual-Based Data Augmentation |
| PAPER-0525 | done | Evaluate paper: Reinforcement Learning for Portfolio Optimization with a Financial Goal and Defined Time Horizons |
| PAPER-0526 | done | Evaluate paper: Benchmarking Robustness of Deep Reinforcement Learning approaches to Online Portfolio Management |
| PAPER-0527 | done | Evaluate paper: Tutorial and Survey on Probabilistic Graphical Model and Variational Inference in Deep Reinforcem... |
| PAPER-0528 | done | Evaluate paper: Towards General Negotiation Strategies with End-to-End Reinforcement Learning |
| PAPER-0529 | done | Evaluate paper: Efficient Reinforcement Learning via Initial Pure Exploration |
| PAPER-0530 | done | Evaluate paper: Reinforcement Learning for Improving Agent Design |
| PAPER-0531 | done | Evaluate paper: Multi-task Maximum Entropy Inverse Reinforcement Learning |
| PAPER-0532 | done | Evaluate paper: How Should We Meta-Learn Reinforcement Learning Algorithms? |
| PAPER-0533 | done | Evaluate paper: Strategic Dialogue Management via Deep Reinforcement Learning |
| PAPER-0534 | done | Evaluate paper: Zero-Shot Reinforcement Learning Under Partial Observability |
| PAPER-0535 | done | Evaluate paper: End-to-End Reinforcement Learning for Torque Based Variable Height Hopping |
| PAPER-0536 | done | Evaluate paper: Continual Reinforcement Learning deployed in Real-life using Policy Distillation and Sim2Real Tra... |
| PAPER-0537 | done | Evaluate paper: TROFI: Trajectory-Ranked Offline Inverse Reinforcement Learning |
| PAPER-0538 | done | Evaluate paper: Iterative Policy-Space Expansion in Reinforcement Learning |
| PAPER-0539 | done | Evaluate paper: Distributional Robustness and Regularization in Reinforcement Learning |
| PAPER-0540 | done | Evaluate paper: Surprise-Adaptive Intrinsic Motivation for Unsupervised Reinforcement Learning |
| PAPER-0541 | done | Evaluate paper: Reinforcement Learning in System Identification |
| PAPER-0542 | done | Evaluate paper: A Deep Reinforcement Learning Framework For Financial Portfolio Management |
| PAPER-0543 | done | Evaluate paper: RLCard: A Toolkit for Reinforcement Learning in Card Games |
| PAPER-0544 | done | Evaluate paper: Iterative Model-Based Reinforcement Learning Using Simulations in the Differentiable Neural Computer |
| PAPER-0545 | done | Evaluate paper: Robust Reinforcement Learning on Graphs for Logistics optimization |
| PAPER-0546 | done | Evaluate paper: Intelligent Offloading in Vehicular Edge Computing: A Comprehensive Review of Deep Reinforcement ... |
| PAPER-0547 | done | Evaluate paper: Multi-view Disentanglement for Reinforcement Learning with Multiple Cameras |
| PAPER-0548 | done | Evaluate paper: Endpoint Replay: Compressing the Recency Buffer in Deep Reinforcement Learning |
| PAPER-0549 | done | Evaluate paper: Learning in Low-Dimensional Subspaces: Orthogonal Bottlenecks for Reinforcement Learning |
| PAPER-0550 | done | Evaluate paper: Bad-Policy Density: A Measure of Reinforcement Learning Hardness |
| PAPER-0551 | done | Evaluate paper: Offline Reinforcement Learning from Datasets with Structured Non-Stationarity |
| PAPER-0552 | done | Evaluate paper: On Connections between Constrained Optimization and Reinforcement Learning |
| PAPER-0553 | done | Evaluate paper: Learning as Reinforcement: Applying Principles of Neuroscience for More General Reinforcement Lea... |
| PAPER-0554 | done | Evaluate paper: Characterizing Policy Divergence for Personalized Meta-Reinforcement Learning |
| PAPER-0555 | done | Evaluate paper: Reinforcement-Learning Portfolio Allocation with Dynamic Embedding of Market Information |
| PAPER-0556 | done | Evaluate paper: Equivalence Between Wasserstein and Value-Aware Loss for Model-based Reinforcement Learning |
| PAPER-0557 | done | Evaluate paper: Variational Policy Propagation for Multi-agent Reinforcement Learning |
| PAPER-0558 | done | Evaluate paper: A Bandit Framework for Optimal Selection of Reinforcement Learning Agents |
| PAPER-0559 | done | Evaluate paper: Review of Deep Reinforcement Learning for Autonomous Driving |
| PAPER-0560 | done | Evaluate paper: Demonstration-efficient Inverse Reinforcement Learning in Procedurally Generated Environments |
| PAPER-0561 | done | Evaluate paper: Uncertainty relations in models of market microstructure |
| PAPER-0562 | done | Evaluate paper: Limit Order Book Dynamics in Matching Markets: Microstructure, Spread, and Execution Slippage |
| PAPER-0563 | done | Evaluate paper: The Anatomy of a Decentralized Prediction Market: Microstructure Evidence from the Polymarket Ord... |
| PAPER-0564 | done | Evaluate paper: Optimal execution with nonlinear transient market impact |
| PAPER-0565 | done | Evaluate paper: Market Microstructure of Non Fungible Tokens |
| PAPER-0566 | done | Evaluate paper: Stock market microstructure inference via multi-agent reinforcement learning |
| PAPER-0567 | done | Evaluate paper: The microstructure of high frequency markets |
| PAPER-0568 | done | Evaluate paper: Foreign Exchange Market Microstructure and the WM/Reuters 4pm Fix |
| PAPER-0569 | done | Evaluate paper: Evolution of Market Microstructure in the Age of AI |
| PAPER-0570 | done | Evaluate paper: The Inelastic Market Hypothesis: A Microstructural Interpretation |
| PAPER-0571 | done | Evaluate paper: High frequency market microstructure noise estimates and liquidity measures |
| PAPER-0572 | done | Evaluate paper: TradeFM: A Generative Foundation Model for Trade-flow and Market Microstructure |
| PAPER-0573 | done | Evaluate paper: Short-term equity dynamics and endogenous market fluctuations |
| PAPER-0574 | done | Evaluate paper: Semi Markov model for market microstructure |
| PAPER-0575 | done | Evaluate paper: Market Microstructure During Financial Crisis: Dynamics of Informed and Heuristic-Driven Trading |
| PAPER-0576 | done | Evaluate paper: Market Impact: A Systematic Study of Limit Orders |
| PAPER-0577 | done | Evaluate paper: Can Agent-Based Models Probe Market Microstructure? |
| PAPER-0578 | done | Evaluate paper: Consistency of MLE for partially observed diffusions, with application in market microstructure m... |
| PAPER-0579 | done | Evaluate paper: The Privacy Subsidy in Market Microstructure |
| PAPER-0580 | done | Evaluate paper: What Happens When Institutional Liquidity Enters Prediction Markets: Identification, Measurement,... |
| PAPER-0581 | done | Evaluate paper: The development of battery storage systems in Germany: A market review (status 2023) |
| PAPER-0582 | done | Evaluate paper: Adaptive Optimal Market Making Strategies with Inventory Liquidation Cos |
| PAPER-0583 | done | Evaluate paper: Explainable Patterns in Cryptocurrency Microstructure |
| PAPER-0584 | done | Evaluate paper: The Signal Credibility Index for Prediction Markets: A Microstructure-Grounded Diagnostic with We... |
| PAPER-0585 | done | Evaluate paper: Microstructure sensitive fatigue life prediction model for SLM fabricated Hastelloy-X |
| PAPER-0586 | done | Evaluate paper: Pragmatic Information Rates, Generalizations of the Kelly Criterion, and Financial Market Efficiency |
| PAPER-0587 | done | Evaluate paper: M3: A State-Event Generative Foundation Model for Market Microstructure Dynamics |
| PAPER-0588 | done | Evaluate paper: The microstructural foundations of leverage effect and rough volatility |
| PAPER-0589 | done | Evaluate paper: Unifying Market Microstructure and Dynamic Asset Pricing |
| PAPER-0590 | done | Evaluate paper: Steady coexistence of the subjects of the market representing the private and state capital |
| PAPER-0591 | done | Evaluate paper: A Microstructure Analysis of Coupling in CFMMs |
| PAPER-0592 | done | Evaluate paper: Looking into informal currency markets as Limit Order Books: impact of market makers |
| PAPER-0593 | done | Evaluate paper: Asset Pricing in the Presence of Market Microstructure Noise |
| PAPER-0594 | done | Evaluate paper: Housing Market Microstructure |
| PAPER-0595 | done | Evaluate paper: Market Impact of Small Orders |
| PAPER-0596 | done | Evaluate paper: Comparing Prediction Market Structures, With an Application to Market Making |
| PAPER-0597 | done | Evaluate paper: SoK: Market Microstructure for Decentralized Prediction Markets (DePMs) |
| PAPER-0598 | done | Evaluate paper: Behind the price: on the role of agent's reflexivity in financial market microstructure |
| PAPER-0599 | done | Evaluate paper: Simulating and analyzing a sparse order book: an application to intraday electricity markets |
| PAPER-0600 | done | Evaluate paper: An Impulse Control Approach to Market Making in a Hawkes LOB Market |
| PAPER-0601 | done | Evaluate paper: Properties of the wealth process in a market microstructure model |
| PAPER-0602 | done | Evaluate paper: SHIFT: A Highly Realistic Financial Market Simulation Platform |
| PAPER-0603 | done | Evaluate paper: Adaptive Agents and Data Quality in Agent-Based Financial Markets |
| PAPER-0604 | done | Evaluate paper: The critical transaction cost in market impact games: a proof for convex decay kernels, and count... |
| PAPER-0605 | done | Evaluate paper: How markets slowly digest changes in supply and demand |
| PAPER-0606 | done | Evaluate paper: Arbitrage Analysis in Polymarket NBA Markets |
| PAPER-0607 | done | Evaluate paper: Market or Markets? Investigating Google Search's Market Shares Under Horizontal and Vertical Segm... |
| PAPER-0608 | done | Evaluate paper: Liquidity Dynamics in RFQ Markets and Impact on Pricing |
| PAPER-0609 | done | Evaluate paper: Agent-Based Simulation of a Perpetual Futures Market |
| PAPER-0610 | done | Evaluate paper: Imbalance attractors for a strategic model of market microstructure |
| PAPER-0611 | done | Evaluate paper: Scaling Laws for the Market Microstructure of the Interdealer Broker Markets |
| PAPER-0612 | done | Evaluate paper: Predicting Market Troughs: A Machine Learning Approach with Causal Interpretation |
| PAPER-0613 | done | Evaluate paper: Price impact without order book: A study of the OTC credit index market |
| PAPER-0614 | done | Evaluate paper: Who sets the range? Funding mechanics and 4h context in crypto markets |
| PAPER-0615 | done | Evaluate paper: Reduced form modeling of limit order markets |
| PAPER-0616 | done | Evaluate paper: The amazing power of dimensional analysis: Quantifying market impact |
| PAPER-0617 | done | Evaluate paper: Statistical properties of the phase transitions in a spin model for market microstructure |
| PAPER-0618 | done | Evaluate paper: Risk-Sensitive Compact Decision Trees for Autonomous Execution in Presence of Simulated Market Re... |
| PAPER-0619 | done | Evaluate paper: Market Microstructure Knowledge Needed for Controlling an Intra-Day Trading Process |
| PAPER-0620 | done | Evaluate paper: Stylized Facts and Market Microstructure: An In-Depth Exploration of German Bond Futures Market |
| PAPER-0621 | done | Evaluate paper: SoK: Decentralized Exchanges (DEX) with Automated Market Maker (AMM) Protocols |
| PAPER-0622 | done | Evaluate paper: A simple microstructural explanation of the concavity of price impact |
| PAPER-0623 | done | Evaluate paper: An approximate solution for options market-making in high dimension |
| PAPER-0624 | done | Evaluate paper: Models for the impact of all order book events |
| PAPER-0625 | done | Evaluate paper: Microstructure under the Microscope: Tools to Survive and Thrive in The Age of (Too Much) Informa... |
| PAPER-0626 | done | Evaluate paper: The Mathematics of Market Timing |
| PAPER-0627 | done | Evaluate paper: Current log-periodic view on future world market development |
| PAPER-0628 | done | Evaluate paper: Testing if the market microstructure noise is fully explained by the informational content of som... |
| PAPER-0629 | done | Evaluate paper: Passive Market Impact: A Point Process Approach |
| PAPER-0630 | done | Evaluate paper: Modeling aggressive market order placements with Hawkes factor models |
| PAPER-0631 | done | Evaluate paper: E2EAI: End-to-End Deep Learning Framework for Active Investing |
| PAPER-0632 | done | Evaluate paper: Factor Investing with a Deep Multi-Factor Model |
| PAPER-0633 | done | Evaluate paper: iQUANT: Interactive Quantitative Investment Using Sparse Regression Factors |
| PAPER-0634 | done | Evaluate paper: Banning short-haul flights and investing in high-speed railways for a sustainable future? |
| PAPER-0635 | done | Evaluate paper: Beyond Prompting: An Autonomous Framework for Systematic Factor Investing via Agentic AI |
| PAPER-0636 | done | Evaluate paper: Comprehensive Unified Models of Structural and Reduced Form Models for Defaultable Fixed Income B... |
| PAPER-0637 | done | Evaluate paper: Constraints for non-zero secondary loadings in confirmatory factor analysis |
| PAPER-0638 | done | Evaluate paper: Factor Investing: A Bayesian Hierarchical Approach |
| PAPER-0639 | done | Evaluate paper: Deep Reinforcement Learning in Factor Investment |
| PAPER-0640 | done | Evaluate paper: Investing for the Long Run |
| PAPER-0641 | done | Evaluate paper: Long Term Optimal Investment in Matrix Valued Factor Models |
| PAPER-0642 | done | Evaluate paper: New Physics versus Quenching Factors in Coherent Neutrino Scattering |
| PAPER-0643 | done | Evaluate paper: Optimization Method of Multi-factor Investment Model Driven by Deep Learning for Risk Control |
| PAPER-0644 | done | Evaluate paper: Continuous-Time Portfolio Choice Under Monotone Mean-Variance Preferences-Stochastic Factor Case |
| PAPER-0645 | done | Evaluate paper: Projected Estimation for Large-dimensional Matrix Factor Models |
| PAPER-0646 | done | Evaluate paper: Finite-Horizon Reversible Investment under Multi-Factor Dynamics |
| PAPER-0647 | done | Evaluate paper: Lattice QCD and the Timelike Pion Form Factor |
| PAPER-0648 | done | Evaluate paper: Optimal Investment and Consumption in a Stochastic Factor Model |
| PAPER-0649 | done | Evaluate paper: Stability number and f-factors in graphs |
| PAPER-0650 | done | Evaluate paper: Impact of Investing Characteristics on Financial Performance of Individual Investors: An Explorat... |
| PAPER-0651 | done | Evaluate paper: A multi-country dynamic factor model with stochastic volatility for euro area business cycle anal... |
| PAPER-0652 | done | Evaluate paper: Factor-of-iid Schreier decorations of lattices in Euclidean spaces |
| PAPER-0653 | done | Evaluate paper: Investing Is Compression |
| PAPER-0654 | done | Evaluate paper: Translation Invariance of Investment |
| PAPER-0655 | done | Evaluate paper: The Applications of Graph Theory to Investing |
| PAPER-0656 | done | Evaluate paper: Frozen Factor or Spectral Band? In LoRA, the Factor Matters More at Low Rank |
| PAPER-0657 | done | Evaluate paper: Optimal proportional reinsurance and investment for stochastic factor models |
| PAPER-0658 | done | Evaluate paper: Spin g-factor due to electronic interactions in graphene |
| PAPER-0659 | done | Evaluate paper: Bayesian Nonparametric Factor Analysis via Marginalized Dirichlet Process Column Clustering with ... |
| PAPER-0660 | done | Evaluate paper: Better to stay apart: asset commonality, bipartite network centrality, and investment strategies |
| PAPER-0661 | done | Evaluate paper: Measurement of D0 -> pilnu (Klnu) and their form factors |
| PAPER-0662 | done | Evaluate paper: The mean and variance of the reciprocal merit factor of four classes of binary sequences |
| PAPER-0663 | done | Evaluate paper: Corrections to Friis noise factor formulas for cascade networks |
| PAPER-0664 | done | Evaluate paper: Neutrino Mass, Dark Energy, and the Linear Growth Factor |
| PAPER-0665 | done | Evaluate paper: A QR Decomposition Approach to Factor Modelling: A Thesis Report |
| PAPER-0666 | done | Evaluate paper: Soft factors from classical scattering on the Reissner-Nordström spacetime |
| PAPER-0667 | done | Evaluate paper: Note on the Merit Factors of Sequences |
| PAPER-0668 | done | Evaluate paper: A Novel Multivariate Model Based on Dominant Factor for Laser-induced Breakdown Spectroscopy Meas... |
| PAPER-0669 | done | Evaluate paper: A game theoretical approach to homothetic robust forward investment performance processes in stoc... |
| PAPER-0670 | done | Evaluate paper: Theoretical Frameworks for Integrating Sustainability Factors into Institutional Investment Decis... |
| PAPER-0671 | done | Evaluate paper: Quenching factor measurement for NaI(Tl) scintillation crystal |
| PAPER-0672 | done | Evaluate paper: The Dressing Factor and Crossing Equations |
| PAPER-0673 | done | Evaluate paper: Optimizing Investment Strategies with Lazy Factor and Probability Weighting: A Price Portfolio Fo... |
| PAPER-0674 | done | Evaluate paper: Nucleon Form Factors '99 |
| PAPER-0675 | done | Evaluate paper: Investment Timing and Technological Breakthroughs |
| PAPER-0676 | done | Evaluate paper: Collectivised Pension Investment with Homogeneous Epstein-Zin Preferences |
| PAPER-0677 | done | Evaluate paper: Navigating Uncertainty in ESG Investing |
| PAPER-0678 | done | Evaluate paper: Financial Markets and ESG: How Big Data is Transforming Sustainable Investing in Developing count... |
| PAPER-0679 | done | Evaluate paper: Quant Convergence: Bridging Classical Value Investing and Modern Factor Models for Systematic Equ... |
| PAPER-0680 | done | Evaluate paper: Virtual photons in the pion form factors and the energy-momentum tensor |
| PAPER-0681 | done | Evaluate paper: Sequential optimizing investing strategy with neural networks |
| PAPER-0682 | done | Evaluate paper: $\sin^2θ_W$ and neutrino electromagnetic interactions in CE$\barν_e$NS with different quenching f... |
| PAPER-0683 | done | Evaluate paper: Follow The Money: Exploring the Key Factors Influencing Investment in African Startups |
| PAPER-0684 | done | Evaluate paper: Predictive Modeling: An Optimized and Dynamic Solution Framework for Systematic Value Investing |
| PAPER-0685 | done | Evaluate paper: Gamma-Ray Burst and Relativistic Shells: The Surface Filling Factor |
| PAPER-0686 | done | Evaluate paper: Electromagnetic nucleon form factors from QCD sum rules |
| PAPER-0687 | done | Evaluate paper: Generalized Alpha Investing: Definitions, Optimality Results, and Application to Public Databases |
| PAPER-0688 | done | Evaluate paper: A stochastic noise model based excess noise factor expressions for staircase avalanche photodiodes |
| PAPER-0689 | done | Evaluate paper: Analysis of Factors Affecting the Entry of Foreign Direct Investment into Indonesia (Case Study o... |
| PAPER-0690 | done | Evaluate paper: DBOT: Artificial Intelligence for Systematic Long-Term Investing |
| PAPER-0691 | done | Evaluate paper: Scale Factor Duality for Conformal Cyclic Cosmologies |
| PAPER-0692 | done | Evaluate paper: Crosswashing in Sustainable Investing: Unveiling Strategic Practices Impacting ESG Scores |
| PAPER-0693 | done | Evaluate paper: On the optimal investment-consumption and life insurance selection problem with an external stoch... |
| PAPER-0694 | done | Evaluate paper: Learning from the past in an irreversible investment problem |
| PAPER-0695 | done | Evaluate paper: Elastic Enhancement Factor: from Mesoscopic Systems to Macroscopic Analogous Devices |
| PAPER-0696 | done | Evaluate paper: ChatGPT-based Investment Portfolio Selection |
| PAPER-0697 | done | Evaluate paper: Phase Space Factor for Two-Body Decay if One Product is a Stable Tachyon |
| PAPER-0698 | done | Evaluate paper: Optimal Investment-Consumption-Insurance with Partial Information and Correlation Between Assets ... |
| PAPER-0699 | done | Evaluate paper: Investing for Discovery in Astronomy |
| PAPER-0700 | done | Evaluate paper: How important is choice of the scaling factor in standardizing citations? |
| CAL-009 | done | Calibración condicional por régimen: pendientes por segmento con bootstrap clusterizado |
| PAPER-IMPL-001 | done | Candle-chart backtesting with ambiguous intra-bar resolution (paper 1412.5558) |
| PAPER-IMPL-002 | done | Implement StockEmotions investor emotion classification (12 emotions) |
| PAPER-IMPL-003 | done | Temporal clustering of market states from correlation matrices (paper 1508.04900) |
| PAPER-IMPL-005 | done | Bayesian dropout uncertainty for price-movement prediction (paper 1811.10041) |
| PAPER-IMPL-004 | done | Implement VolTS volatility clustering and Granger causality trading |
| PAPER-IMPL-006 | done | Implement financial sentiment measurement framework (LLM sentiment) |
| PAPER-IMPL-007 | done | Implement ADD causal discovery for feature selection |
| PAPER-IMPL-008 | done | Implement ensemble trading strategy (DRL ensemble surrogate) |
| PAPER-IMPL-009 | done | Implement TSFM-style baseline features |
| PAPER-IMPL-010 | done | Implement rigorous walk-forward validation framework |
| PAPER-IMPL-011 | done | Implement financially guided portfolio optimization |
| PAPER-IMPL-012 | done | Implement EXAONE finance attention-free TSFM surrogate |
| PAPER-IMPL-013 | done | LSTM deep learning for stock prediction (paper 2004.01497) |
| PAPER-IMPL-014 | done | Automatic factor construction via genetic programming (paper 2008.06225) |
| PAPER-IMPL-015 | done | Deep RL variants DQN/DDQN/Dueling for stock trading (paper 2106.16088) |
| PAPER-IMPL-016 | done | AI trading strategies benchmarking by market phase (paper 2208.07168) |
| PAPER-IMPL-017 | done | Deep reinforcement learning trading agent (paper 1807.02787) |
| SAMTE-001 | done | Sentiment-Adaptive Markov Transition Engine (SAMTE) research & validation |
| FEAT-PIPE-001 | done | Unificar builder de features de mercado y cablear macro_features |
| EVAL-WF-001 | done | Walk-forward OOS canonico con embargo y costes |
| CLEAN-PIPE-001 | done | Limpiar deuda de pipeline: backtest_engine roto y rutas ensemble confusas |
| FUND-001 | done | Mandato de fondo: universo, horizonte, benchmark y limites de riesgo |

