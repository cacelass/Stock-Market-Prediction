# QUANT-011 — Market Inefficiency and Favourite-Longshot Bias

- **Ticket GEAS:** `15e9f825-2b51-4f62-9f75-b3bda6779521` (QUANT-011)
- **Fecha:** 2026-11-23
- **Reproducible:** `uv run python experiments/quant_011_flb.py` →
  `reports/quant_011_flb.json`
- **Alcance:** diagnóstico; no conecta nada.

## Hipótesis falsable

El mercado sobrevalora a los longshots y subvalora a los favoritos (FLB). Si el
sesgo supera el margen, apostar favoritos o evitar longshots debe dar ROI/CLV
positivo fuera de muestra.

**Baseline:** probabilidad justa devigada (proporcional) y ROI 0.
**Refutación:** ningún umbral de cuota da ROI/CLV positivo OOS de forma estable.

## Dataset

125.795 selecciones 1X2 de 42.031 partidos (8 ligas, 2012-2025) con cuotas de
apertura y cierre. La probabilidad justa se obtiene devigando las tres cuotas
de apertura del mismo partido; el ROI se calcula con la cuota de apertura y el
resultado real.

## Resultados

| Rango de cuota | n | Justa | Realizada | Edge vs justa | ROI | CLV |
|---|---:|---:|---:|---:|---:|---:|
| 1,0–1,5 | 5.545 | 72,81 % | **75,71 %** | **+2,90 pp** | −1,24 % | −1,80 % |
| 1,5–2,0 | 14.159 | 54,86 % | 55,70 % | +0,84 pp | −3,67 % | −2,45 % |
| 2,0–2,5 | 16.667 | 43,05 % | 43,15 % | +0,10 pp | −4,87 % | −3,25 % |
| 2,5–3,0 | 12.634 | 35,15 % | 34,44 % | −0,71 pp | −7,08 % | −3,61 % |
| 3,0–4,0 | 47.611 | 28,09 % | 28,29 % | +0,21 pp | −4,41 % | −2,67 % |
| 4,0–6,0 | 19.452 | 20,85 % | 19,85 % | −1,01 pp | −9,59 % | −4,08 % |
| 6,0–10,0 | 7.335 | 13,45 % | 12,26 % | **−1,20 pp** | −13,43 % | −5,30 % |
| 10,0–20,0 | 2.392 | 7,67 % | 6,98 % | −0,69 pp | −13,50 % | −7,69 % |

**El sesgo existe:** los favoritos rinden +2,9 pp por encima de su probabilidad
justa y los longshots 1,2 pp por debajo. Pero el margen de la casa (~3-4 pp)
se come el edge: **todos los rangos tienen ROI negativo** y el CLV es negativo
en todos (la apertura es peor que el cierre).

### Walk-forward

Se elige en temporadas pasadas el umbral de cuota que minimiza la pérdida y se
aplica a la temporada siguiente (13 temporadas):

- Umbral elegido: 1,5 en la mayoría de folds.
- ROI OOS medio: **−1,60 %**; positivo en 5/13 temporadas.
- CLV OOS negativo en todas las temporadas.

## Decisión

**FLB confirmada como sesgo descriptivo, no explotable con este diseño.** El
edge frente a la probabilidad justa es menor que el margen y el CLV es
negativo; no hay estrategia de apostar favoritos que supere el coste. **No se
conecta** ningún filtro ni stake. **Impacto: no aplica / no medible.**

## Enlaces

- `experiments/quant_011_flb.py`
- `reports/quant_011_flb.json`
- `tests/test_quant_011.py`
- `docs/diag_001_diagnostico.md` · `docs/bookmaker_margins.md`
