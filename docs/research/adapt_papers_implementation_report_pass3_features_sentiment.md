# Adapt Papers Implementation Report — Pass 3 (features/sentiment)

Date: 2026-12-11
Scope: adapt papers relevant to **FEATURES / SENTIMENT** for the RF+VADER >2%/5d pipeline (7 tickers). Only `inversion/features/`, `inversion/sentiment/`, `tests/` touched. No harness files, no paper notes, no commit/push.

## Implemented

| Paper | Title | What was implemented | Why it improves the RF+VADER >2%/5d pipeline | Files |
|---|---|---|---|---|
| 2410.07143v1 | SARF: Enhancing Stock Market Prediction with Sentiment-Augmented Random Forest | Added `add_sentiment_dynamics_features()` (lag1/lag2, 1d change, rolling mean/std, momentum, z-score surprise over 3/5/10d windows; attention-shock and disagreement rolling features) and enriched `add_sentiment_features()` to expose dispersion (`sentiment_std`), polarity ratios and news volume (`sentiment_news_count`) with robust local daily aggregation. | Pass 1 marked SARF "already-covered" because VADER existed, but the pipeline only merged same-day compound/pos/neg. For a 5-day forward target, temporal sentiment dynamics (persistence, reversal, surprise, disagreement, attention) give RF informative past-only signals instead of a single noisy daily score; this operationalizes SARF's sentiment-augmentation idea without LLM/FinGPT deps. | `inversion/features/sentiment_features.py`, `tests/test_adapt_papers_pass3_features_sentiment.py` |
| 1812.04199v1 | Predicting the Effects of News Sentiments on the Stock Market | Same sentiment-feature enrichment: daily polarity ratio/volume/dispersion outputs are preserved as stable RF features (and the feature builder now aggregates pre-scored news robustly). | Paper shows dictionary/news sentiment carries directional stock signal; exposing counts/ratios/dispersion (not only mean compound) gives the classifier magnitude/coverage context and reduces noise from low-coverage days. | `inversion/features/sentiment_features.py`, `tests/test_adapt_papers_pass3_features_sentiment.py` |
| 1705.00294v1 | Tales of Emotion and Stock in China: Volatility, Causality and Prediction | Added rolling sentiment std/momentum/z-score (emotion volatility/surprise proxies) via `add_sentiment_dynamics_features()`. | Paper links emotion volatility/causality to market attributes; rolling std and surprise capture sentiment instability/regime shifts as past-only features, complementing price volatility. | `inversion/features/sentiment_features.py`, `tests/test_adapt_papers_pass3_features_sentiment.py` |
| 2301.09279v2 | StockEmotions: Discover Investor Emotions for Financial Sentiment Analysis and Multivariate Time Series | Added `add_emotion_features()` that aggregates the existing StockEmotions lexicon (`inversion/sentiment/stock_emotions.py`) into per-day emotion-ratio features (`emo_*`, 12 emotions) merged by date/ticker. | Pass 1 marked StockEmotions already-covered conceptually; the lexicon existed but was not wired into the RF feature builder. This exposes fine-grained investor emotions (panic/fear/optimism/capitulation/...) as cheap tabular signals beyond VADER polarity, with neutral defaults when no news. | `inversion/features/sentiment_features.py`, `tests/test_adapt_papers_pass3_features_sentiment.py` |
| 1212.2758v1 | Estimating the predictability of economic and financial time series | Added `add_predictability_features()` (rolling lag-1 return autocorr, sign autocorr, variance-ratio proxy over 20/60d windows). | Paper shows local predictability/sensitivity of returns varies over time and relates to volatility. Lightweight past-only proxies give RF regime context (mean-reversion vs momentum / random-walk deviation) relevant to 5-day direction, without the heavy KL/Fisher estimator. | `inversion/features/market_features.py`, `tests/test_adapt_papers_pass3_features_sentiment.py` |

## Notes / integration

- `add_sentiment_features()` was also made robust: it no longer depends on the broken top-level analyzer/nltk import path for pre-scored news and no longer calls the mismatched `compute_daily_sentiment(news_df, text_col=..., ...)` signature. It aggregates scored news locally (compound/label -> compound mean/std/count + pos/neg ratios) and keeps neutral defaults when news is missing.
- New functions are additive (no existing behavior removed). They are not force-wired into training to avoid leakage/behavior changes; they are available for the feature-building pipeline.
- No new dependencies.

## Skipped (in-scope adapt papers, not implemented)

| Paper | Title | Why skipped |
|---|---|---|
| 1002.0284v2 | Asset returns and volatility clustering in financial time series | Already implemented in pass 1 (`add_clustering_features` in `inversion/features/volatility.py`). |
| 2110.11156v3 | DMS, AE, DAA: methods and applications of adaptive time series model selection, ensemble, and financial evaluation | Macro VIX/yield-curve features already exist in `inversion/features/macro_features.py`; adaptive model-selection/ensembling is model-layer (outside feature/sentiment scope) and would be speculative without a validated selection protocol. |
| 2307.13422v2 | VolTS: A Volatility-based Trading System to forecast Stock Markets Trend using Statistics and Machine Learning | Volatility features/clustering already present; Granger lead-lag across tickers would need a multi-ticker panel build path and careful leakage control (stats/causality overfit risk) for marginal value. |
| 2509.10483v1 | Equity Premium Prediction: Taking into Account the Role of Long, even Asymmetric, Swings in Stock Market Behavior | FDMAA "Bullish index" is conceptually relevant but the paper note does not provide an implementable formula here; guessing the construction would be speculative. Existing regime/macro features cover part of the swing/regime signal. |
| 1801.00588v1 | Improving Stock Market Prediction via Heterogeneous Information Fusion | Multi-source tensor/coupled-matrix fusion is a heavy model/rewrite, not a small RF feature addition; no compatible multi-source event tensor in this pipeline. |
| 1805.00268v1 | Quantifying macroeconomic expectations in stock markets using Google Trends | Requires external Google Trends data source/API and alignment; not available in the offline 7-ticker OHLCV+VADER pipeline. |
| 2005.11706v2 | A Novel Distributed Representation of News (DRNews) for Stock Market Predictions | Requires learned news embeddings/training corpus; heavy DL/NLP dependency, conflicts with lightweight VADER baseline. |
| 2404.02053v2 | BERTopic-Driven Stock Market Predictions: Unraveling Sentiment Insights | Requires BERTopic/transformer topic model + sizeable news corpus; heavy deps and not a small tested feature change. |
| 2412.06836v1 | GRUvader: Sentiment-Informed Stock Market Prediction | GRU model is DL/architecture change (out of scope / heavy); VADER sentiment side already covered. |
| 2412.06837v1 | Innovative Sentiment Analysis and Prediction of Stock Price Using FinBERT, GPT-4 and Logistic Regression | FinBERT/GPT-4 add heavy deps/cost/latency; no measurable lift evidence in this repo; VADER+lexicon baseline is the intended lightweight path. |
| 2509.05922v1 | Predicting Market Troughs: A Machine Learning Approach with Causal Interpretation | Causal trough-nowcasting framework is model/target redefinition (trough events), not a small feature/sentiment enhancement for the existing >2%/5d classifier. |
| 2509.21507v1 | QuantMind: A Context-Engineering Based Knowledge Framework for Quantitative Finance | Agent/LLM knowledge framework, not a tabular feature/sentiment improvement. |
| 2601.11958v1 | Autonomous Market Intelligence: Agentic AI Nowcasting Predicts Stock Returns | Agentic LLM nowcasting; heavy external dependency, incompatible with small/no-DL constraint. |
| 1709.03226v1 | Predictive Modeling: An Optimized and Dynamic Solution Framework for Systematic Value Investing | Fundamental/value-investing factors not present in OHLCV+VADER data; would be speculative without data source. |
| 2606.24575v1 | Quant Convergence: Bridging Classical Value Investing and Modern Factor Models for Systematic Equity Selection | Same as above (fundamental/factor data not in pipeline). |

## Evidence

Targeted tests:

```bash
uv run pytest tests/test_adapt_papers_pass3_features_sentiment.py -q
# 4 passed in 1.26s

uv run pytest tests/test_adapt_papers_implementations.py tests/test_adapt_papers_pass2.py tests/test_market_regime.py tests/test_volatility.py -q
# 50 passed in 20.82s
```

Environment sanity:

```bash
./init.sh --quick
# ENTORNO LISTO (2 avisos: python 3.13 vs 3.12 venv note; pytest omitido por --quick)
```
