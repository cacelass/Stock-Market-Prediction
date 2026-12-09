---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - ensemble
  - combinacion
  - paper
---

# Combinación modelo + mercado (PAPER-084)

> [!warning] Resultado
> El peso óptimo del modelo en la combinación es **0,0–0,2**. La combinación
> óptima es prácticamente el mercado; el modelo no aporta información
> incremental medible en Brier. No se conecta.

## Método

`experiments/forecast_combination.py`:

- `p_blend = w · p_modelo + (1−w) · p_mercado` (devigado).
- Mitad temporal para elegir `w` en [0,1] con paso 0,05; la otra mitad para
  evaluar (sin leakage).
- 4 ligas, 1X2, cuotas de cierre.

## Resultados (test)

| Liga | w óptimo | Brier modelo | Brier mercado | Brier blend |
|---|---:|---:|---:|---:|
| LaLiga | 0,00 | 0,5770 | 0,5739 | **0,5739** |
| LaLiga2 | 0,20 | 0,6328 | 0,6286 | **0,6286** |
| Bundesliga | 0,10 | 0,5862 | 0,5760 | 0,5761 |
| Premier | 0,10 | 0,5718 | 0,5671 | **0,5670** |

## Lectura

1. **El peso del modelo es bajo**: 0,10–0,20 en 3 ligas, 0,00 en LaLiga.
2. **La combinación no bate al mercado**: queda a 0,0000–0,0001 de Brier. La
   mejora frente al modelo es real, pero viene de **ignorar el modelo**, no de
   combinarlo.
3. **Bates & Granger se cumple en la dirección**: combinar reduce varianza,
   pero aquí el componente informativo es el mercado.
4. **No se conecta**: no hay edge; la combinación óptima es el mercado.

## Decisión

- `PAPER-084`: probado; no aporta edge. Se documenta y se cierra como
  **evaluado, no conectado**.

## Enlaces

- `experiments/forecast_combination.py` · `reports/forecast_combination.json`
- `docs/papers/registry_102.json` (PAPER-084)
- `docs/combinadas_2026.md`
