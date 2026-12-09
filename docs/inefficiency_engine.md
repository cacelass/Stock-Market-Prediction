# Motor de ineficiencias estructurales (RESEARCH-009)

> [!warning] Resultado
> El motor detecta **3 patrones** en el 60 % inicial —favoritos
> sobrevalorados (n=2.220), underdogs infravalorados (n=12.034) y equipos
> recién ascendidos (n=5.957)— y **los tres con edge negativo** (−0,0111,
> −0,0032 y −0,0028): el modelo es *peor* que el mercado. **0 hipótesis** y
> **0 validaciones OOS**. El patrón **1X2/AH**, ya alineado same-side/
> same-event (`DATA-014`), se mide por primera vez: **3.571 filas** y edge
> **−0,0549** (modelo peor, significativo), así que tampoco es explotable.
> No se conecta ninguna feature.

## Qué se hizo

`experiments/inefficiency_engine.py` cablea `InefficiencyEngine` a los OOF de
8 ligas:

- **1X2**: una fila por resultado (local/empate/visitante) para que el patrón
  de favoritos con `clv<0` no quede excluido por el filtro de EV>0. Los
  escenarios de favorito/underdog excluyen empates y filas AH.
- **Ascendidos**: `f_promoted_home/away` cruzados desde las features por
  fecha+cuotas de cierre (94,7 % de las filas de LaLiga); sin match se omite.
- Split temporal 60/40: 70.079 filas train / 46.720 test.

## Resultado

| Patrón | n train | Edge | p | Dirección |
|---|---:|---:|---:|---|
| `favorite_overvalued` | 2.220 | **−0,011107** | <0,001 | modelo peor |
| `underdog_undervalued` | 12.034 | **−0,003242** | <0,001 | modelo peor |
| `promoted_team` | 5.957 | **−0,002779** | 0,00005 | modelo peor |

- Patrones detectados: **3**; significativos: **3**; validados OOS: **0**;
  hipótesis generadas: **0**.

Los tres edges negativos significan que el Brier del modelo es peor que el
del mercado en esas submuestras. El motor los marcaba como "significativos" y
generaba hipótesis de prioridad alta; era un **falso positivo**: un patrón
significativo con edge ≤ 0 no es una ineficiencia explotable. Se corrigió
`generate_hypotheses` para exigir `edge > 0`.

## 1X2/AH: medido y no explotable (DATA-014)

`DATA-014` alineó el panel AH con la probabilidad 1X2 del **mismo lado y
evento** y devigó el mercado AH con las dos cuotas de cierre. El escenario
`market_1x2_vs_ah` ya se puede medir:

- El filtro de divergencia compara las probabilidades **del modelo** (1X2 y
  AH) del mismo lado/evento; el mercado solo entra al medir el edge, con la
  probabilidad AH devigada.
- Panel: **6.990 filas usables** de 9.767 señales AH (71,6 %) en laliga2
  (2.454), premier (2.285) y seriea (2.251). Se descartan 2.221 por falta de
  cuota de **apertura** (con `p_model_ah=0`), 1 por falta de cuota de cierre y
  0 por `p_1x2`; 555 push/void entre las filas con cuotas completas (otros
  520 push/void quedan dentro de las 2.221 sin apertura).
- Split propio 60/40 por fecha: 4.194 train / 2.796 test.
- Patrón en train (`|p_1x2 − p_ah| > 0,1`): **3.571 filas**, edge
  **−0,054872**, p<0,001, significativo. El modelo es *peor* que el mercado;
  no genera hipótesis (se exige `edge > 0`) y **0 validaciones OOS**.

Cobertura por línea (top): `a025` 1.347, `a050` 1.010, `a075` 792, `h025`
753, `h000` 739, `h050` 404. Por lado: away 4.682, home 2.308.

El negativo no depende de una sola línea; el detalle por línea (n≥30 en train)
está en `reports/inefficiency_engine.json` → `ah_scenario.by_line` y ninguna
línea significativa tiene edge positivo:

| Línea | n train | Edge | p |
|---|---:|---:|---:|
| `h000` | 470 | −0,0523 | <0,001 |
| `h050` | 133 | −0,0329 | 0,104 |
| `a050` | 515 | −0,0686 | <0,001 |
| `h025` | 405 | −0,0471 | <0,001 |
| `a025` | 752 | −0,0436 | <0,001 |

Limitaciones que impiden leer el −0,0549 como un edge explotable:

- Solo hay OOF AH de 3 ligas; no cubre las 8 del resto del motor.
- Para hándicaps distintos de 0 el suceso AH no equivale al 1X2 (cubrir
  −1,5 no es ganar), así que la divergencia incluye diferencias legítimas
  entre mercados. La comparación es de coherencia del modelo, no una cuota
  ejecutable.
- El panel usa el lado elegido por EV del pipeline, no los dos lados de cada
  línea; el devig se hace con las cuotas de cierre y las filas sin ambas se
  descartan.
- Los push/void se excluyen para no mezclar resultados de stake devuelto.

El resultado es consistente con los otros tres patrones: el modelo AH no bate
al mercado devigado. No se conecta nada.

## Decisión

- No se conecta ninguna feature ni se añade el motor al scan.
- Si en el futuro un patrón tiene `edge > 0` **y** valida OOS con significancia
  (y corrección por múltiples patrones), se abre un ticket de feature con su
  medición (Brier/CLV) antes de conectarlo.
- El escenario 1X2/AH queda medido con edge negativo; se documenta la
  cobertura y se mantiene fuera del scan.

## Tests

- `tests/test_issue_inefficiency_engine.py` (10): incluye
  `test_negative_edge_does_not_generate_hypothesis` y los escenarios
  `source`/`side`.
- `tests/test_data_014_ah_panel.py`: alineación same-side (home/away), devig
  con las dos cuotas, descarte por cuota ausente y por push/void.
- `test_research_009_doc_cifras` en `tests/test_research_outputs.py`.

## Enlaces

- `experiments/inefficiency_engine.py` · `reports/inefficiency_engine.json`
- `edgebet/market/inefficiency_engine.py` · Tickets `RESEARCH-009`, `DATA-014`
