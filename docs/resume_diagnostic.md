# Diagnóstico transversal (`make resume-intel`)

Motor de evidencia y diagnóstico de EdgeBet (RESUME-007 fase 1 + RESUME-008 fase 2). Recoge
**hechos verificables** de todo el proyecto, los estructura en hallazgos y los
publica como artefactos reproducibles. No interpreta con un LLM ni declara
causas raíz: cada hallazgo separa hecho, evidencia, hipótesis y prueba
pendiente. La fase 2 genera **15 informes** por dominio a partir de
`evidence.json` y `findings.json`.

## Modos

| Comando | Qué hace |
|---|---|
| `make resume` / `make resume-full` | Auditoría determinista completa (git, código, tests, seguridad, datos, leakage, rendimiento, modelos, CLV, calibración, bankroll). |
| `make resume-intel` | Motor de evidencia y diagnóstico transversal (8 dominios) + `findings.json` y los **15 informes**. |
| `make resume-market` | Auditoría de mercado: modelos, CLV y calibración. |
| `make resume-architecture` | Auditoría de arquitectura: Git y código. |
| `make resume-compare` | Compara las dos últimas ejecuciones `*_intel` y escribe `CHANGELOG_DIAGNOSTIC.md` con mejoras/regresiones. |
| `make resume-fast` | Análisis ligero: git, código y tests. No recoge el resto de dominios. |

`resume-intel` no sustituye a `resume`: convive con él y no cambia su salida.

## Artefactos

Cada ejecución crea `reports/resume/<YYYYMMDD_HHMMSS>_intel/`:

| Fichero | Contenido |
|---|---|
| `evidence.json` | Hechos crudos de los 8 dominios, con commit, rama, versión y timestamp. |
| `findings.json` | Lista de hallazgos estructurados (esquema completo abajo). |
| `metrics.json` | Resumen máquina-legible: git, repo, datos, modelos, mercado, betting, riesgo y conteo de hallazgos. |
| `DIAGNOSTIC.md` | Diagnóstico legible: qué se ha analizado, hechos, hallazgos y qué no se ha podido comprobar. |
| `ROOT_CAUSE_ANALYSIS.md` | Árbol de hipótesis del CLV negativo, con evidencia a favor/en contra y prueba pendiente. No declara causa raíz sin prueba. |
| `EXECUTIVE_SUMMARY.md` | Resumen de una página: métricas clave, hallazgos por severidad y top 5 acciones. |
| `GIT_AUDIT.md` | Commit, rama, versión, árbol sucio y hallazgos de reproducibilidad. |
| `REPO_AUDIT.md` | Módulos, LOC, ficheros de test y módulos >1.500 líneas. |
| `DATA_AUDIT.md` | Cobertura y nulos por liga; hallazgos de datos. |
| `MODELS_AUDIT.md` | Brier modelo/mercado, features y semillas por modelo. |
| `MARKET_AUDIT.md` | Brier modelo vs mercado por liga y overround. |
| `BETTING_AUDIT.md` | Señales, stakes, ROI, CLV y suelo de stake. |
| `RISK_AUDIT.md` | Bankroll, drawdown, VaR/CVaR, ruina y drawdown ≥30 %. |
| `CALIBRATION_AUDIT.md` | Brier, ECE y sobreconfianza en la cola por liga. |
| `CLV_AUDIT.md` | CLV global y por liga/mercado; cobertura de cierre. |
| `TESTS_AUDIT.md` | Inventario de tests y estado de la cobertura. |
| `SECURITY_AUDIT.md` | Estado del dominio de seguridad y cómo obtener su evidencia. |
| `ACTION_PLAN.md` | Acciones P0–P4 con criterio de resolución medible. |
| `manifest.json` | Metadatos de la ejecución (`audit_id`, commit, versión, `n_findings`, ficheros, fase). |

Todos los informes se generan desde `evidence.json`/`findings.json`; si una
sección no tiene evidencia, el informe escribe **«sin evidencia en esta
ejecución»** y el motivo, en lugar de inventar datos.

## Esquema de hallazgo

Cada elemento de `findings.json` tiene estas 19 claves:

| Clave | Tipo | Significado |
|---|---|---|
| `id` | str | Identificador estable (`INTEL-001`…). |
| `category` | str | Área afectada (modelo/mercado, CLV, sizing, calibración, datos, código, reproducibilidad). |
| `title` | str | Resumen de una línea. |
| `description` | str | Hecho observado, sin interpretación. |
| `status` | str | `OBSERVED`, `HYPOTHESIS`, `CONFIRMED` o `PENDING`. |
| `severity` | str | `HIGH`, `MEDIUM`, `LOW`… |
| `confidence` | str | `CONFIRMED`, `HIGH`, `MEDIUM`, `LOW`… |
| `evidence` | list[str] | Métricas y comprobaciones que sustentan el hecho. |
| `source` | list[str] | Ficheros, scripts o comandos de origen. |
| `files` | list[str] | Código o artefactos implicados. |
| `metrics` | dict | Valores numéricos citados. |
| `impact_technical` | str | Consecuencia sobre el pipeline. |
| `impact_statistical` | str | Consecuencia sobre la inferencia (o «No aplica»). |
| `impact_economic` | str | Consecuencia sobre apuestas/riesgo (o «No aplica»). |
| `possible_causes` | list[str] | Hipótesis abiertas. |
| `discarded_causes` | list[str] | Hipótesis ya descartadas y por qué. |
| `pending_tests` | list[str] | Prueba que confirmaría o refutaría cada hipótesis. |
| `recommendation` | str | Acción propuesta. |
| `resolution_criterion` | str | Condición medible para cerrar el hallazgo. |

Que un hallazgo esté en `OBSERVED` significa que el hecho está medido; **no**
que su causa esté demostrada. `ROOT_CAUSE_ANALYSIS.md` mantiene las hipótesis
separadas hasta que la prueba pendiente se ejecuta.

## Los 8 dominios de evidencia

| Dominio | Fuente | Qué recoge |
|---|---|---|
| `git` | `git rev-parse`, `git status`, `pyproject.toml` | Commit, rama, árbol sucio, versión y timestamp. |
| `repo` | `edgebet/**/*.py`, `tests/test_*.py` | Nº de módulos, líneas, ficheros de test y módulos >1.500 líneas. |
| `data` | `data/processed/matches_*_features.parquet` | Filas, columnas, rango de fechas y % de nulos por liga. |
| `models` | `models/*_meta.json` | Brier modelo/mercado, si bate al mercado, nº de features y semillas. |
| `market` | `reports/oof_preds_*.parquet` | Brier modelo y mercado, ECE, overround medio y n por liga. |
| `betting` | `reports/scan_log.json` | Señales, stakes positivos, settleadas, ROI, CLV medio, % en el suelo, CLV por liga/mercado y cobertura de cierre. |
| `risk` | `reports/risk_summary_history.json` | Última entrada de bankroll, peak, drawdown, VaR/CVaR, probabilidad de ruina y drawdown ≥30 %. |
| `artifacts` | `reports/{tail_calibration,combo_eval,ah_line_types}.json` | Diagnósticos ya generados por la campaña. |

Todos los colectores degradan a `{}` o a un `error` legible si la fuente no
existe; la ejecución no falla por un artefacto ausente.

## Garantía read-only

`run_intel` solo **lee** Git y los ficheros anteriores, y **escribe
exclusivamente** en `reports/resume/<stamp>_intel/`. No modifica `data/`,
`models/`, `edgebet/`, ni ninguna ejecución histórica de `reports/resume/`.
La propiedad está cubierta por
`tests/test_resume_intel.py::test_resume_intel_no_toca_produccion`, que
compara tamaño y `mtime` de los tres directorios antes y después de ejecutar
el motor sobre el repositorio real.

## Ejemplo: ejecución `20261122_135834_intel`

```
$ make resume-intel
✅ Inteligencia 20261122_135834_intel completada
   Informes: reports/resume/20261122_135834_intel
```

- Commit `ebf94474`, rama `main`, versión `0.6.1`; árbol sucio por trabajo
  concurrente (el propio motor lo registra como `INTEL-007`).
- 8 dominios en `evidence.json`; 8 ligas con features y OOF, 52.867 partidos y
  931 señales registradas.
- **7 hallazgos**: INTEL-001 modelo vs mercado (HIGH), INTEL-002 CLV negativo
  con n=2 (MEDIUM), INTEL-003 suelo de stake 67,4 % (MEDIUM), INTEL-004
  sobreconfianza en la cola (HIGH), INTEL-005 cobertura de faltas (MEDIUM),
  INTEL-006 módulos >1.500 líneas (MEDIUM), INTEL-007 árbol sucio (LOW).
- **15 informes markdown** + `CHANGELOG_DIAGNOSTIC.md` (959 líneas en total)
  + `evidence.json`, `findings.json`, `metrics.json` y `manifest.json`
  (`phase=2`). `MARKET_AUDIT.md` muestra
  8/8 ligas con Brier modelo > mercado; `CALIBRATION_AUDIT.md` añade ECE;
  `CLV_AUDIT.md` deja la cobertura de cierre en 4,7 % (n=2); `ACTION_PLAN.md`
  ordena las 7 acciones en P0–P4 con su criterio de resolución.

## Comparar dos ejecuciones

```bash
make resume-intel
# ... cambios ...
make resume-intel
make resume-compare   # escribe CHANGELOG_DIAGNOSTIC.md en la última ejecución
```

`resume-compare` marca `mejora`, `regresión` o `igual` por liga según el Brier
modelo, y tabula señales, CLV medio y % en el suelo. No interpreta: deja la
evidencia para que la lea un humano o un agente.

## Límites de la fase 2

- No ejecuta pruebas nuevas ni accede a la red: solo relaciona la evidencia ya
  generada y deja las pruebas pendientes escritas en cada informe.
- No declara causas raíz.
- El dominio `security` no se recoge en `run_intel`: `SECURITY_AUDIT.md` lo
  declara como «sin evidencia» y remite a `make resume-security`.
- La cobertura de tests no se mide en `run_intel`: `TESTS_AUDIT.md` registra el
  inventario y remite a `make resume`/`make test`.
