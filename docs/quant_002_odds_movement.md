# QUANT-002 — Odds Movement Engine: apertura → cierre

- **Ticket GEAS:** `b136ca12-5e7d-45ce-995d-5bf5128d272a`
- **Fecha:** 2026-11-22
- **Reproducible:** `uv run python experiments/quant_002_odds_movement.py` →
  `reports/quant_002_odds_movement.json`
- **Alcance:** diagnóstico; no conecta nada al pipeline.

## Hipótesis falsable

**H1 (calibración):** el cierre está mejor calibrado que la apertura; el
movimiento de cuotas incorpora información que la apertura no tiene.
**Refutación:** ΔBrier(cierre−apertura) ≥ 0 o IC95 bootstrap que incluye 0.

**H2 (ejecutable):** el drift observado apertura→intermedio permite elegir un
lado con CLV positivo contra el último snapshot.
**Refutación:** CLV medio ≤ 0 o IC95 que incluye 0 en la muestra temporal.

## Dataset

- **Panel FDCO:** 42.031 partidos de 8 ligas (2012-2025) con cuotas de apertura
  y cierre y goles. Fuente: `data/processed/matches_*.parquet`.
- **Snapshots:** 808 observaciones de `reports/odds_history/*.jsonl` (8 ligas,
  279 partidos). Para el piloto se exigen ≥3 snapshots por partido: 147
  partidos.
- **Walk-forward:** el panel se evalúa temporada a temporada (no hay
  entrenamiento); el piloto se parte por fecha (70 % temprano / 30 % tardío).

## Resultados

### H1 — el cierre está mejor calibrado

| Métrica | Apertura | Cierre | Δ (cierre−apertura) |
|---|---:|---:|---:|
| Brier 1X2/3 | 0,59644 | 0,59448 | **−0,00196** |
| Log-loss | 0,99822 | 0,99514 | **−0,00308** |

IC95 del ΔBrier con block bootstrap por temporada (1.000 réplicas):
**[−0,00246, −0,00147]**. El signo es negativo en **8/8 ligas** y en **13/14
temporadas** (la excepción es 2025, +0,00033, con solo 1.457 partidos).

| Liga | n | ΔBrier | ΔLog-loss |
|---|---:|---:|---:|
| Bundesliga | 4.124 | −0,00078 | −0,00113 |
| Bundesliga 2 | 4.064 | −0,00138 | −0,00220 |
| Championship | 7.443 | −0,00157 | −0,00218 |
| LaLiga | 5.126 | −0,00266 | −0,00407 |
| LaLiga 2 | 6.153 | −0,00220 | −0,00364 |
| Ligue 1 | 4.838 | −0,00171 | −0,00285 |
| Premier | 5.150 | −0,00241 | −0,00376 |
| Serie A | 5.133 | −0,00270 | −0,00451 |

**Lectura:** el mercado aprende; el cierre es mejor que la apertura. Eso no
significa que el drift sea explotable: para apostar a apertura hay que
**predecir** el movimiento, no observarlo después.

### H2 — piloto de momentum (no concluyente)

Estrategia: en el snapshot intermedio, elegir el lado con mayor drift de
probabilidad devigada desde el snapshot inicial; medir CLV log(intermedio /
último) del lado elegido.

| Métrica | Valor |
|---|---:|
| n partidos | 147 |
| CLV medio | **+0,00334** (+0,33 %) |
| CLV mediano | 0,00000 |
| IC95 bootstrap | **[−0,00102, +0,00786]** |
| % CLV > 0 | 33,3 % |
| Split temprano (n=102) | +0,00293 |
| Split tardío (n=45) | +0,00426 |

El IC incluye 0 y el mediano es 0: muchos partidos no se mueven entre el
snapshot intermedio y el último. **No hay evidencia suficiente para conectar**
un motor de momentum; el signo positivo se mantiene en el split temporal, así
que queda como candidato a repetir cuando haya más snapshots y resultados.

## Decisión

- **H1 confirmada:** el cierre es mejor que la apertura (ΔBrier −0,00196, IC95
  excluye 0). Es información de mercado, no una señal del modelo.
- **H2 no concluyente:** CLV +0,33 % con IC95 que incluye 0; n=147 y sin
  resultados de partido. **No se conecta.**
- **Impacto: no medible / no aplica** en el pipeline actual. El script queda
  como diagnóstico reproducible (`experiments/quant_002_odds_movement.py`) y
  el JSON como evidencia. No se añade una feature ni se cambia el scan.

## Enlaces

- `experiments/quant_002_odds_movement.py`
- `reports/quant_002_odds_movement.json`
- `tests/test_quant_002.py`
- `docs/quant_000_diagnostico.md` (matriz)
