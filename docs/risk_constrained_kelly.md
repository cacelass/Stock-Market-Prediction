# Risk-constrained Kelly — evaluación (PAPER-097)

## Qué se probó

Busseti, Ryu & Boyd (2016) proponen maximizar el crecimiento esperado de la
cartera sujeto a una cota de **probabilidad de drawdown**:

```
max_b  E[log(Rᵀb)]   s.t.  E[(Rᵀb)^(−λ)] ≤ 1,   λ = log(β)/log(α)
```

Con `α=0.7, β=0.1` se exige ≤10 % de probabilidad de perder más del 30 %.
La cartera incluye efectivo (`Σb ≤ 1`). Implementado en
`edgebet/betting/risk_constrained_kelly.py` con SLSQP y enumeración exacta de
escenarios para ≤10 apuestas (Monte Carlo con semilla fija si hay más).

El objetivo era compararlo con el staking actual:
`kelly_pct_conservative` (fracción 0.10, probabilidad conservadora
media modelo-mercado) + halt por drawdown realizado (WARN 15 %, HALT 25 %),
topes 2 %/apuesta y 15 %/jornada.

## Datos

`reports/audit_bets_history/*.csv`: **1.628 apuestas 1X2**, **298 jornadas**,
8 ligas, 2024-08 → 2026-11. Sin reentrenar: mismas picks, mismas cuotas.
La elegibilidad es la misma que producción (filtro zonal): se compara el
**staking**, no la selección de picks.

## Resultado — todas las ligas

| Estrategia | Final | Growth | MaxDD | CVaR95 | Exposición |
|---|---:|---:|---:|---:|---:|
| flat 2 % | 161 | −1.828 | −86.5 % | −50.3 | 6.7 % |
| **kelly actual** | **787** | **−0.239** | **−25.2 %** | **−22.7** | 0.8 % |
| RCK α=.7 β=.1 | 157 | −1.851 | −86.9 % | −50.2 | 6.7 % |
| RCK α=.8 β=.05 | 193 | −1.647 | −84.1 % | −50.1 | 6.4 % |
| RCK + halt actual | 804 | −0.218 | −25.8 % | −34.1 | 0.7 % |

La estrategia subyacente tiene **yield −9.7 %**. En ese escenario, RCK sigue
apostando todos los días y pierde; el halt del Kelly actual es lo que preserva
capital. RCK + halt queda prácticamente igual en growth y maxDD, con peor
CVaR95: no aporta.

## Resultado — solo ligas con yield positivo (diagnóstico)

Filtro *ex post* (bundesliga, seriea, premier; 474 picks, 133 jornadas). **No
es una decisión de producción**, solo separa “método malo” de “edge
inexistente”.

| Estrategia | Final | Growth | MaxDD | CVaR95 |
|---|---:|---:|---:|---:|
| flat 2 % | 1281 | 0.248 | −34.9 % | −71.7 |
| **kelly actual** | **1192** | 0.175 | **−12.7 %** | **−28.2** |
| RCK α=.7 β=.1 | 1273 | 0.241 | −35.2 % | −71.4 |
| RCK α=.8 β=.05 | 1070 | 0.068 | −35.8 % | −61.4 |
| RCK + halt | 749 | −0.289 | −24.9 % | −51.9 |

RCK gana algo de crecimiento (+0.066 log) pero **triplica el maxDD** (35 % vs
12.7 %) y duplica el CVaR95. No domina al Kelly actual en riesgo ajustado.

## Decisión

**No se conecta RCK.** Con los datos reales:

1. Si el edge es negativo, ninguna asignación lo arregla; el halt actual es la
   protección efectiva.
2. Si el edge es positivo, RCK cambia crecimiento por mucho más drawdown; el
   Kelly conservador actual tiene mejor crecimiento por unidad de riesgo.
3. La cota de drawdown del paper es probabilística y de largo plazo; no
   sustituye un halt operativo ni arregla una calibración sobreconfiada.

El módulo queda como **diagnóstico/experimental**, fuera de producción.
`RISK-009` documenta la evaluación.

## Sí se conecta: CVaR95 en el backtest

El informe de backtest añade `cvar95_return` y `cvar95_pnl`
(`backtest_engine._compute_metrics`). Es una medida coherente de cola que
complementa a `max_drawdown` (una sola trayectoria) y no cambia decisiones por
sí sola.

## Reproducir

```bash
uv run python experiments/risk_constrained_kelly_exp.py
POSITIVE_ONLY=1 uv run python experiments/risk_constrained_kelly_exp.py
# → reports/risk_constrained_kelly_exp.{txt,json}
```
