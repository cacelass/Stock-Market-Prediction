# EVAL-005 — Dos métodos de test de eficiencia (Hegarty-Whelan 2024)

> [!warning] Resultado
> Muestras: 42062 partidos de 8 ligas. Normalizado: β=1.0359 (SE 0.0102), p(β=1)=0.0004, p(α=0,β=1)=0.0020. Inverso: β=1.0088 (SE 0.0099), p(β=1)=0.3735. Método preferido: **normalizado**.

## Métodos

- **Normalizado**: `y = α + β·p_norm + ε`, `p_norm = (1/o)/Σ(1/o)`;
  H0 de eficiencia fuerte: α=0 y β=1 (Mincer-Zarnowitz).
- **Inverso**: `y = α + β·(1/o) + ε`; H0: β=1 (Pope-Peel).
- Errores clusterizados por partido (3 resultados por partido).

## Resultados

| Método | α | β | SE β | p(β=1) | p(α=0,β=1) |
|---|---:|---:|---:|---:|---:|
| Normalizado | -0.011973 | 1.035918 | 0.010175 | 0.0004 | 0.0020 |
| Inverso | -0.011680 | 1.008820 | 0.009911 | 0.3735 | — |

## Simulación (2.000 partidos, 200 réplicas)

| Escenario | Rechazo β=1 normalizado | Rechazo β=1 inverso |
|---|---:|---:|
| H0 (sin sesgo) | 0.070 | 0.065 |
| H1 λ=0,5 | 0.860 | 0.740 |
| H1 λ=1,0 | 1.000 | 1.000 |

## Decisión

- Usar el método **normalizado** (probabilidades devigadas) para testar
  eficiencia fuerte; el inverso de cuotas no normaliza el overround.
- No se conecta nada: es una guía metodológica para los análisis de
  eficiencia (MARKET-011/012, EVAL-003).

## Limitaciones

- Cuotas de cierre de una sola fuente por partido; el overround varía.
- Errores clusterizados por partido; no se corrige por liga/temporada.
- La simulación usa OLS con errores clusterizados; el paper usa WLS con pesos p(1-p).
- La distorsión de FLB es paramétrica; no agota todas las alternativas.
- No se conecta nada: es una comparación metodológica.

## Enlaces

- `experiments/eval_005_efficiency_tests.py`
- `docs/papers/edgebet_100/notes/040_comparing-two-methods-for-testing-the-efficiency-of-sports-betting-mar.md`
