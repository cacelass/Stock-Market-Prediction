# PAPER-001 — ¿persisten las ineficiencias? (Winkelmann et al. 2024)

> [!warning] Resultado
> 111 ligas-temporada (n>=100). Temporadas con β≠1 significativo: **6/111** (5.4%); tasa bajo H0 simulada: **4.2%**. Persistencia del signo: **50.5%**; correlación Δβ: -0.030. Decisión: **no conectar** (paper respaldado).

## Hipótesis del paper

Las ineficiencias aparentes se deben a muestras pequeñas y no persisten:
efectos significativos en una temporada aparecen incluso bajo eficiencia.

## Réplica

- Regresión normalizada `y = α + β·p_norm + ε` por liga-temporada;
  H0 de eficiencia fuerte: β=1; errores clusterizados por partido.
- Simulación bajo H0 con las p_norm empíricas (300 partidos, 100 réplicas/liga).
- Persistencia OOS: signo de β−1 entre temporadas consecutivas y correlación.

## Resultados

| Métrica | Valor |
|---|---:|
| Ligas-temporada | 111 |
| Temporadas significativas | 6 (5.4%) |
| Tasa bajo H0 simulada | 4.2% |
| Persistencia del signo | 50.5% |
| Correlación Δβ | -0.030 |

## Decisión

- **No conectar**: la tasa observada es compatible con la simulada bajo
  eficiencia y el signo no persiste; no hay señal explotable.
- El paper respalda la política del proyecto: no conectar sin persistencia
  OOS y corrección por múltiples pruebas.

## Limitaciones

- Una liga-temporada se considera con n>=100 partidos.
- La simulación bajo H0 usa las p_norm empíricas y n=300 partidos.
- La persistencia se mide por signo de β−1 y correlación entre temporadas consecutivas.
- No se resimula staking/CLV: el paper tampoco propone una señal.

## Enlaces

- `experiments/paper001_efficiency_persistence.py`
- `docs/papers/registry_102.json` (PAPER-001)
- `docs/papers/edgebet_100/notes/041_are-betting-markets-inefficient-evidence-from-simulations-and-real-dat.md`
