# Audit Estrategia / Investigación / Moat

Fecha: 2026-06-10 (exploración estática)

## Posición honesta
- **Sin edge neto demostrado.** OOS (viabilidad): cartera 77.5% vs buy&hold 281.7%, 3/7 tickers ganan. Umbral 0.6 deja 0 trades en varios tickers (NVDA 0.0 vs buy&hold 11.44). 
- **Modelo mal calibrado.** Slope global 0.162 (casi plano) en `reports/calibration_by_regime.csv` (n=11,619). Probabilidades no fiables para sizing.
- **Sentimiento marginal/inestable.** Deltas AUC -0.0085 a +0.0111; cobertura ~60 días / histórico efectivo casi vacío.
- **Dos pipelines desalineados.** `main.py` (NVDA-only, RF simple) vs `inversion/models/train_model.py` (multi-ticker, ensemble/calibrado).

## Fortalezas reales (moat potencial)
- Pipeline reproducible multi-ticker + arnés con evidencia (features JSON, progress, init gate, agentes/RAG/vault).
- Bloques cuant ya implementados: GMM+Markov regímenes, calibración por régimen, walk-forward framework, conformal gate, drift/kill-switches, Kelly/circuit breakers, benchmark por fase.
- Honestidad metodológica documentada (OOS vs in-sample).

## Debilidades estratégicas
- Capacidad avanzada no integrada (regime no enruta señales, conformal gate heurístico, walk-forward no conectado, ensemble diverso no default).
- Deuda de dominio "edgebet/apuestas" mezclada (ah_calibration, btts/cards/corners, market_monitor sports) => ruido y falsa madurez.
- Rigor de evaluación incompleto: sin walk-forward anclado canónico, sin DSR/PBO/SPA, sin scorecard paper-trading vivo con PnL neto.

## Hipótesis prometedoras (alineadas con código existente)
- H1 Meta-labeling/filtro de operabilidad (solo operar cuando hay edge) usando incertidumbre+conformal+calibración.
- H2 Regímenes como conmutador (umbral/modelo por régimen), no como feature más.
- H3 Ensemble diverso + desacuerdo = tamaño de posición.
- H4 Calibración primero, umbral después (prob calibrada OOS).
- H5 Sentimiento event-driven (sorpresa/burst) solo en ventanas con noticia.
- H6 Contexto cross-asset (SPY/QQQ/VIX proxy, correlación rolling) como régimen de mercado.
- H7 Objetivo/horizonte alternativos (volatilidad, triple barrera, exceso vs SPY).

## Convertir 700 papers en backlog accionable
1. Triage determinista (finanzas/método/evaluable/accionable) -> `reports/knowledge/paper_triage.csv`.
2. Mapa paper→hipótesis→módulo destino; sin módulo/test no entra.
3. Solo tickets con métrica a mover + dataset + test reproducible.
4. Indexar RAG por intención (papers vs decisiones vs reports).
5. Cerrar bucle: resultado en report/vault; fallo = descartado con evidencia.

## Roadmap 90 días
- D0-15: una sola verdad + walk-forward anclado (purge 5d, costes/slippage, benchmarks buy&hold/cash/momentum, reporte por fold/régimen). Congelar sentimiento hasta ablation.
- D16-45: calibración OOF + umbral sobre prob calibrada; cablear régimen como router; comparar RF vs diverse_ensemble.
- D46-75: meta-labeling/conformal gate real; sizing por prob calibrada + kill-switch; ablation cross-asset con no-fuga.
- D76-90: paper-trading scorecard 30 días (señal, prob, régimen, tamaño, PnL realizado/esperado, DD, drift). Promover solo con criterio documentado.

## Moat defendible
No "predecir NVDA", sino un **laboratorio reproducible de evaluación de señales** que mata rápido ideas sin edge.
