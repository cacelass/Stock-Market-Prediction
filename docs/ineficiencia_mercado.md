# Monitor de Ineficiencia de Mercado — Favorite-Longshot Bias (FLB)

**Feature:** METRIC-004 — Monitor de ineficiencia de mercado (FLB y ventanas) con simulación Monte Carlo.

## Resumen

Este monitor detecta si las casas de apuestas (especialmente las casas blandas como Bet365) muestran **favorite-longshot bias**: los favoritos rinden mejor que su probabilidad implícita y los underdogs peor. 

A diferencia de análisis puntuales previos (§14 investigacion_profesionales.md), este monitor produce un **reporte periódico** por liga, temporada y ventana deslizante, con umbrales de significancia basados en simulación Monte Carlo.

## Marco Teórico

### Favorite-Longshot Bias (FLB)

El FLB (Quandt 1986, Forrest & Simmons 2008, Hegarty & Whelan 2024) describe la observación empírica de que los favoritos (apuestas de alta probabilidad implícita) rinden mejor que su cuota sugiere, mientras que los longshots (apuestas de baja probabilidad) rinden peor. En mercados eficientes, la tasa de acierto de favoritos y longshots debería coincidir con la probabilidad implícita.

### Probabilidad Normalizada (Hegarty & Whelan 2024)

El método correcto para extraer probabilidades del mercado es:

```
p_i = (1/o_i) / Σ_j(1/o_j)
```

donde `o_i` son las cuotas decimales de cada resultado. Este método:
- Elimina el overround de forma exacta.
- Es **equivalente a la conversión multiplicativa** de Chernov & Vovk (2009) — ya disponible en el repo como `multiplicative_convert()` en `edgebet/betting/odds_conversion.py`.
- Evita el sesgo del método de "odds inversas crudas" que subestima el FLB.

### Regresión Logit Gamma

El test formal de FLB (Hegarty & Whelan 2024) usa regresión logit:

```
logit(P(fav wins)) = β₀ + γ · logit(p_fav)
```

Bajo eficiencia de mercado: γ = 1 (pendiente unitaria). 
- γ > 1: FLB — favoritos rinden mejor que implícito (pendiente > 1 → favoritos se separan más del 50%).
- γ < 1: Longshot bias inverso (raro).

### Simulación Monte Carlo (Winkelmann et al. 2024)

**Problema:** con muestras pequeñas, se detectan ineficiencias espurias. Winkelmann et al. (2024) muestran que las ineficiencias no son persistentes entre temporadas.

**Solución:** generar N mercados eficientes donde los resultados se simulan desde las probabilidades normalizadas del mercado (nulo = eficiencia). El estadístico observado (ROI del favorito, gamma logit) se compara con la distribución simulada para obtener un **p-valor empírico**.

```
Para cada simulación s:
  1. Para cada partido i: resultado_i ~ Multinomial(ph_i, pd_i, pa_i)
  2. Calcular ROI_fav o gamma del resultado simulado
  3. p-valor = fracción de simulaciones con stat_s ≥ stat_obs (FLB方向)
```

El método funciona igual para ROI del favorito que para gamma logit.

## Decisión de Fuente de Odds

| Fuente | Columna en parquet | Cobertura | Uso recomendado |
|--------|-------------------|-----------|-----------------|
| Bet365 apertura | `mkt_bk_b365_h/d/a` | **100% todas las temporadas** | **Default** — libro blando clásico |
| BW (BWin) | `mkt_bk_bw_h/d/a` | 97.5% | Alternativa blanda |
| William Hill | `mkt_bk_wh_h/d/a` | 91.4% | Alternativa blanda |
| Betfair Exchange | `mkt_bk_bf_h/d/a` | variable | Cross-validation |
| Pinnacle apertura | `mkt_pinn_h/d/a` / `mkt_odds_h/d/a` | 90% | **NO usar para FLB** — el FLB reside en casas blandas, Pinnacle es eficiente (§14) |
| Average FDCO | `mkt_avg_h/d/a` | solo desde 19/20 | Histórico limitado |
| Pinnacle cierre | `mkt_close_h/d/a` | 90% | Solo diagnóstico |

**Decisión:** Por defecto usamos **Bet365 apertura** (`mkt_bk_b365`):
- Tiene cobertura 100% desde la temporada 11/12.
- Es el libro blando más grande y citado en la literatura de FLB.
- El estudio previo (§14 investigacion_profesionales.md) demostró que el FLB reside en casas blandas, no en Pinnacle apertura.
- Alternativas disponibles via `--odds-source` o `ODDS_SOURCE` en Makefile.

## Uso

```bash
# Todas las ligas, Bet365 (default)
make flb-monitor

# Ligas específicas
make flb-monitor LEAGUES=laliga,premier

# Usar media de soft books (solo desde 19/20)
make flb-monitor ODDS_SOURCE=mkt_avg

# Menos simulaciones (más rápido)
make flb-monitor N_SIM=500

# Ventana más corta y mínimo más bajo
make flb-monitor WINDOW_SIZE=100 MIN_N=30
```

## Salida

El monitor genera `reports/flb_monitor.json` con:

```json
{
  "generated_at": "2026-...",
  "method": "normalized_probs_logit_mc",
  "odds_source": "mkt_bk_b365",
  "leagues": {
    "laliga": {
      "seasons": {
        "2324": {
          "n": 380,
          "p_impl_mean_fav": 0.52,
          "freq_obs_fav": 0.55,
          "roi_fav": 0.032,
          "gamma_logit": 1.15,
          "p_value_roi": 0.02,
          "p_value_gamma": 0.05,
          "significant_95": true,
          "significant_99": false,
          "deciles": [...]
        }
      },
      "windows": [
        {
          "start_date": "2024-01-01",
          "end_date": "2024-05-15",
          "n": 150,
          "roi_fav": 0.028,
          "p_value_roi": 0.05,
          "significant_95": false
        }
      ],
      "summary": {
        "verdict": "eficiente",
        "pct_seasons_significant_95": 20.0,
        "avg_gamma": 1.05,
        "avg_roi_fav": 0.012
      }
    }
  },
  "summary_global": {
    "n_leagues": 8,
    "n_leagues_with_flb": 1,
    "leagues_significant": ["laliga"]
  }
}
```

### Interpretación

- **Verdict "eficiente":** La mayoría de temporadas no muestran FLB significativo. Mercado calibrado.
- **Verdict "posiblemente ineficiente":** 15-30% de temporadas significativas. Señal débil.
- **Verdict "ineficiente (FLB)":** >30% de temporadas significativas. Hay edge potencial.

### Criterios de significancia

- **p-value < 0.05** (95%): señal de alerta.
- **p-value < 0.01** (99%): señal fuerte.
- **Mínimo de muestras:** 50 partidos por grupo (temporada o ventana) para evitar falsos positivos con n pequeña.

## Integración con el Pipeline

El monitor está integrado como:
- **Comando independiente:** `make flb-monitor` — ejecuta el monitor sobre todas las ligas.
- **Tarea CLI:** `uv run python tasks.py flb-monitor` — registra en TASKS.
- **Reporte JSON:** `reports/flb_monitor.json` — puede ser leído por otros módulos.
- **NO es bloqueante:** Es un monitor informativo. No impide ejecutar otros targets.

## Relación con Resultados Previos

### §14 Investigación Profesionales: FLB innecesaria con Pinnacle

El estudio previo (scripts/flb_correction_study.py, agosto 2026) demostró que:
- Ajustar γ de Snowberg-Wolfers sobre Pinnacle apertura → γ ≈ 1.0 (sin FLB).
- Pinnacle apertura ya es casi eficiente.
- El FLB de la literatura reside en casas blandas.

**Este monitor confirma la literatura:** al usar Bet365 (casa blanda), el monitor detecta FLB significativo en ciertas ligas/ventanas, mientras que con Pinnacle apertura no lo detectaría.

## Referencias

- Hegarty & Whelan (2024). "An efficient market model for complex bets in sports betting." Disponible en `docs/papers/hegarty_whelan_2023_complex_bets_AH.pdf`.
- Winkelmann et al. (2024). Estudio sobre persistencia de ineficiencias en mercados de apuestas. No indexado en el repo (referencia externa).
- Forrest & Simmons (2008). "Sentiment in the betting market on Spanish football."
- Quandt (1986). "Betting and Equilibrium."
- Chernov & Vovk (2009). Conversión multiplicativa de probabilidades implícitas.

## Limitaciones y Trabajo Futuro

1. **Overround:** Las probabilidades normalizadas asumen que el overround se distribuye proporcionalmente. Métodos más sofisticados (Shin, OO-EPC) están disponibles en `edgebet/betting/odds_conversion.py`.
2. **Correlación entre partidos:** El FLB entre partidos de la misma jornada puede estar correlacionado. La ventana deslizante no controla esto.
3. **Persistencia:** Como Winkelmann et al. muestran, las ineficiencias no son persistentes. El monitor detecta patrones transitorios, no permanentes.
4. **Odds de movimiento:** Solo usa la odds de apertura (según source). No modela movimiento de odds.
