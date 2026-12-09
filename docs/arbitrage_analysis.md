---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - arbitraje
  - mercado
  - legal
---

# Arbitraje y middles: análisis offline

> [!danger] Prohibido ejecutar
> Los Términos y Condiciones de bet365 prohíben el **arbitraje** y el uso de
> **sistemas automatizados** para obtener beneficio. Este módulo es solo
> análisis: no se conecta a una cuenta, no apuesta y no automatiza nada.

## Qué hace `edgebet/market/arbitrage.py`

- `best_odds(quotes)`: mejor cuota por resultado entre varias casas.
- `detect_arbitrage(quotes)`: detecta `sum(1/mejor_cuota) < 1` y calcula el
  beneficio teórico.
- `equal_profit_stakes(best_odds, total)`: reparto que iguala el pago.

Ejemplo sintético (no son cuotas reales):

```
A: home 3.00, draw 3.50, away 3.00
B: home 3.10, draw 3.40, away 3.10
mejor: 3.10 / 3.50 / 3.10
sum(1/o) = 0.952 -> beneficio teórico 5.0 %
```

## Por qué no se conecta

| Restricción | Fuente | Efecto |
|---|---|---|
| Arbitraje prohibido | T&C bet365, B.1.9(d) | Cierre de cuenta y retención de ganancias |
| Sistemas automatizados | T&C bet365, B.4.2(c) | Cierre de cuenta |
| Scraping | T&C bet365, E.1.3 | Prohibido |
| Cuota mostrada ≠ aceptada | T&C bet365, D.1.1/D.2.1 | La pata puede rechazarse |
| Suspensión de mercado | T&C bet365, D.4.2 | Una pata puede quedar sin cubrir |
| Límites de stake | No publicados | La capacidad real es UNKNOWN |
| Comisiones de exchange | `betting/execution.py` | 2–5 % se comen el margen |

Un arbitraje del 1–2 % desaparece con un rechazo, un cambio de cuota o un
límite de 10 €. El riesgo de cierre de cuenta es mayor que el beneficio.

## Middles

Implementados en `detect_middle(over_line, over_odds, under_line, under_odds)`
y `find_middles(quotes)`.

Ejemplo: over 2.5 @2.00 + under 3.5 @2.00. Si el total es 3, ganan las dos
patas: +2.00 por unidad. Si el total es ≤2 o ≥4, una gana y la otra pierde:
0.00 (con cuotas 2.00, el middle es gratis). Con 1.90/1.90: +1.80 si el total
es 3, −0.10 si queda fuera; break-even 5.26 %.

Limitaciones: requiere líneas .5 (sin push), stakes iguales y no modela la
probabilidad del intervalo; sirve para detectar, no para apostar.

## Decisión

- **Análisis offline**: sí, para medir cuántas discrepancias existen.
- **Ejecución**: no. Ni manual automatizada ni por bot.
- **Conexión al scan**: no.

## Enlaces

- `edgebet/market/arbitrage.py` · `tests/test_arbitrage.py`
- `docs/research/betting_methods_100/bet365_espana.md`
- Ticket `ARB-001`
