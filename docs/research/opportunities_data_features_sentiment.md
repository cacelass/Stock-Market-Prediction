# Audit Datos / Features / Sentimiento — Oportunidades

Fecha: 2026-06-10 (exploración estática)
Alcance: `data/`, `inversion/data/make_dataset.py`, `inversion/features/*`, `inversion/sentiment/*`, `inversion/models/constants.py`, `config/tickers.yaml`.

## Datos disponibles
- 7 tickers (AAPL,MSFT,GOOGL,AMZN,META,TSLA,NVDA), 2007-01-01 a 2026-04-02, diario (yfinance `auto_adjust=True`).
- `data/processed/*_ml_ready.csv`: 20 cols base, 4638 filas (AAPL/NVDA ejemplo), 0 nulos.
- `data/interim/features_*_ml_ready.csv`: 47 cols (técnicas+calendario+sentiment), 982 nulos por calentamiento; `sentiment_score` 13 nulos.
- Noticias: `news_*_live.csv` (133-284KB), `news_*_gdelt.csv` (3 tickers, 3-5KB), `noticias_puntuadas_*`, `sentimiento_diario_*` (7 archivos, 219-1077 bytes).

## Hallazgos clave
1. **Macro features implementadas pero NO cableadas.** `macro_features.py` genera 10 cols (`vix_level/vix_ma20/vix_change, sector_xlk/xlf/xle, treasury_yield/change, usd_index/change`) declaradas en `constants.py` pero ausentes en interim. El modelo las descarta en silencio.
2. **Builder de features desalineado/roto para mercado.** `build_features.py` está marcado DEPRECATED sports-specific (fútbol, Elo/xG/FTR) y sin `__main__`; `make features` apunta a él. No hay entrypoint reproducible que genere `data/interim/features_*` de mercado.
3. **Sentimiento histórico casi inútil.** `sentimiento_diario_AAPL` 13 filas total (2014-06-09 a 2026-08-26), 1 día con 410 noticias y resto 1-9; cobertura ~0% del histórico de precios. `noticias_puntuadas_AAPL.csv` tiene 750/754 filas con fechas 2026-08 (futuras/misalineadas). GDELT reciente/pequeño.
4. **Riesgo de leakage temporal en sentimiento.** Agregación por día calendario (`freq='D'`) sin cutoff de cierre de mercado/timezone; pubDate UTC vs barra de trading NY.
5. **VADER limitado; LM existe pero no integrado.** `financial_sentiment.py` (Loughran-McDonald) y `stock_emotions.py` no conectados. `sentiment_features.py` tiene firma incompatible con `analyzer`.
6. **Redundancia/colinealidad.** `volatility` vs `volatility_21` (r=0.994), `ma_50` vs `ma_200` (0.994), `quarter` vs `week_of_year` (0.951); familias bb/vol/rsi duplicadas.
7. **Calidad de datos.** Surviviorship bias (7 mega-caps ganadoras), universo pequeño correlacionado; sin purga/embargo explícita en frontera train/test (horizonte 5d). `vwap` es proxy HLC/3. Timestamps precios naive, noticias tz-aware.
8. **Modelo enmascara features faltantes.** `available_feature_cols` filtra silencio; faltan 10 macros sin aviso.

## Oportunidades priorizadas (ROI / esfuerzo / viabilidad sin pago)

| Prio | Oportunidad | ROI | Esfuerzo | Sin pago |
|---|---|---|---:|:---:|
| 1 | Cablear `macro_features` al pipeline de interim + alertar si faltan cols esperadas | Alto | S | Sí |
| 2 | Un builder reproducible de features de mercado (reemplazar target Makefile roto) | Alto | S-M | Sí |
| 3 | Embargo/purga 5d / walk-forward en evaluación | Medio | S | Sí |
| 4 | Régimen/volatilidad normalizada + features relativas a SPY/sector | Medio-Alto | M | Sí |
| 5 | Desduplicar familias de features + selección con CV temporal | Medio | S | Sí |
| 6 | Rehacer sentimiento: LM/VADER ensemble, cutoff mercado NY, solo si hay cobertura real | Medio (si hay datos) | M | Sí |
| 7 | NLP financiero local (FinBERT/DistilFinBERT) sobre titulares | Medio | M | Sí (open-source) |
| 8 | Microestructura OHLCV (Amihud/Roll/Parkinson) desde `advanced_features.py` | Medio-Bajo | S | Sí |
| 9 | Calendario eventos (earnings/FOMC/CPI flags) | Medio-Bajo | M | Parcial |
| 10 | Fundamentals/options flow | Bajo/Incierto | M-L | Parcial/No |
