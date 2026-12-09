# Test impact selection (grafo AST de imports)

**Ticket:** `40674c04-b822-41e2-bdc7-14a97bc7a52f` · OPS-TEST-IMPACT
**Herramienta:** `uv run python tools/test_impact.py`
**Tests:** `tests/test_test_impact.py`

Dado un conjunto de ficheros cambiados, devuelve solo los `tests/test_*.py`
que dependen estáticamente de ellos, directa o transitivamente, usando un
grafo AST de imports de `edgebet/**/*.py`, `tools/**/*.py` y
`experiments/**/*.py`.

> [!warning] No sustituye al gate
> Es una ayuda para el bucle interno (iterar rápido mientras se implementa).
> El cierre de una feature sigue exigiendo `./init.sh` / `harness finish` con
> la suite completa. La selección por impacto nunca es evidencia de cierre.

---

## 1. Uso

```bash
# Cambios pendientes contra HEAD (tracked + untracked, incluidos renombrados)
uv run python tools/test_impact.py --explain

# Contra un ref concreto
uv run python tools/test_impact.py --base 30b15e1d --json

# Sin git: lista de ficheros separada por comas o espacios
uv run python tools/test_impact.py --files edgebet/risk/eval_risk_constrained.py

# Ejecutar solo lo afectado (bucle rápido)
uv run python tools/test_impact.py --run --no-cov

# Makefile
make test-impact                          # lista los tests afectados
make test-impact BASE=30b15e1d            # contra un ref
make test-impact FILES="edgebet/cli/agents.py tests/test_p0_clv_close.py"
make test-impact-run                      # ejecuta lo afectado con --no-cov
```

Salida JSON (`--json`):

```json
{
  "changed": ["edgebet/risk/eval_risk_constrained.py"],
  "tests": ["tests/test_eval_risk_constrained.py"],
  "full_suite": false,
  "reasons": ["edgebet.risk.eval_risk_constrained -> tests/test_eval_risk_constrained.py"],
  "graph_stats": {"modules": 486, "import_edges": 1326,
                  "test_files": 389, "test_imports": 693, "unparseable": 0}
}
```

- `--explain` añade las razones y las estadísticas del grafo al texto.
- `--run` ejecuta `pytest <tests> -q`; con `--no-cov` añade `--no-cov` (lo que
  hace `make test-impact-run`). El exit code es el de pytest.
- Sin cambios: `tests=[]`, `full_suite=false`, razón `sin_cambios`.

El grafo se construye en cada ejecución: ~486 módulos y ~1.326 imports en este
repo (milisegundos). No usa red.

**Snapshot 2026-11-21.** `--files edgebet/cli/agents.py` selecciona **340
ficheros de test** (5.915 casos) en este árbol. Los conteos cambian con el
trabajo concurrente; no son un contrato.

---

## 2. Qué selecciona

| Cambio | Selección |
|---|---|
| `edgebet/cli/agents.py` | tests que importan ese módulo o cualquier módulo que dependa de él transitivamente |
| `edgebet/cli/__init__.py` | tests que importan cualquier módulo del paquete (el init se ejecuta al importar) |
| `tests/test_p0_clv_close.py` | ese test |
| `tools/clv_coverage.py`, `experiments/diag_001.py` | tests que importan el módulo o contienen su ruta como string; si no hay ninguno, `tests=[]`; si el `.py` no existe o no parsea, suite completa |
| `reports/clv_coverage.json`, `docs/clv_coverage.md` | tests que contienen el nombre/ruta en un literal; si no hay referencia, suite completa |
| `betting/bets_history.json` | tests que contienen la ruta o el basename; si no hay referencia, suite completa |
| `data/processed/**` | tests que contienen el prefijo `data/processed`; si no hay referencia, suite completa |
| `models/edgebet_model_*_meta.json` | tests cuyo literal glob casa con `fnmatch`; si no hay referencia exacta/glob, suite completa |
| `tests/conftest.py`, `tests/__init__.py`, `tests/fixtures/**` | suite completa |
| `README.md`, `.vvault/**`, otros ficheros sin impacto estático | ningún test (`sin_impacto_estatico`) |
| `data/`, `models/`, `betting/` sin referencia string/glob | suite completa (`referencia_string_ausente`) |
| `scripts/`, `agents/`, cualquier `.py` fuera del grafo | suite completa |

Los renombrados (`git diff --name-status -M -C`) incluyen **ambas** rutas: el
módulo antiguo se añade como alias del nuevo para no perder los tests que aún
lo importan.

También se mapean imports dinámicos con string literal resoluble
(`importlib.import_module("edgebet.risk.eval_risk_constrained")`,
`pytest.importorskip("edgebet")`).

---

## 3. Referencias por string (`reports/`, `docs/`, `data/`, `models/`, `betting/`)

Algunos tests no importan el fichero que validan: lo leen por ruta. El tool
extrae todos los literales string de cada `tests/**/test_*.py` (AST `Constant`,
incluidos docstrings) y los cruza con el fichero cambiado:

- ruta relativa (`reports/drawdown_regime.json`),
- basename (`drawdown_regime.json`),
- para docs con nombre tipo ID (`SEC-001.md`), también el stem (`SEC-001`),
- `data/processed/**`: cualquier literal que contenga el prefijo
  `data/processed` (`test_clv_production.py`),
- `models/`: los literales con `*` se comparan con `fnmatch` contra la ruta y
  el basename (`models/edgebet_model_*_meta.json`).

Si un fichero de `reports/`, `docs/`, `data/`, `models/` o `betting/` no
aparece en ningún literal, se devuelve **suite completa** (conservador). Para
`tools/` y `experiments/` la referencia string selecciona el test, pero su
ausencia no fuerza full: si no hay import ni referencia, `tests=[]`. Si el
`.py` de `tools/`/`experiments/` no existe o no parsea, sí se devuelve full
(`modulo_ausente_o_no_parseable`).

---

## 4. Reglas de fallback (suite completa)

Se devuelve `full_suite=true` si cambia:

- `pyproject.toml`, `pytest.ini`, `tox.ini`, `Makefile`, `init.sh`, `uv.lock`.
- `tests/conftest.py` o `agents/tests/conftest.py`.
- Cualquier fichero bajo `tests/fixtures/` o `.github/`.
- Cualquier fichero bajo `tests/` que no sea `test_*.py` (helpers, `__init__`,
  datos de test...).
- Un fichero de `reports/`, `docs/`, `data/`, `models/` o `betting/` sin
  referencia string en ningún test.
- Un `.py` fuera de `edgebet/`, `tools/`, `experiments/` y `tests/`.
- Un módulo de `edgebet/`, `tools/` o `experiments/` que no está en el grafo
  (borrado) o que no se puede parsear (`modulo_ausente_o_no_parseable`).
- Un test que no se puede parsear, o que usa un import dinámico cuyo argumento
  no es un string literal (no se puede resolver qué importa).

La regla es deliberadamente conservadora: **ante la duda, suite completa**. El
objetivo es no devolver menos tests de los que dependen estáticamente.

---

## 5. Límites conocidos

- **Grafo estático.** Cubre imports de `edgebet/`, `tools/`, `experiments/` y
  `tests/test_*.py`. `scripts/`, `agents/` y los módulos Rust no se graban: un
  cambio ahí fuerza suite completa.
- **Imports dinámicos.** Un literal se mapea; una expresión
  (`importlib.import_module(name)`) es opaca → suite completa. El
  `conftest.py` de este repo usa uno, pero ya fuerza suite completa por sí
  mismo.
- **Referencias string heurísticas.** Una ruta construida en runtime
  (`f"reports/{nombre}.json"`) no se detecta. En `reports/`, `docs/`, `data/`,
  `models/` y `betting/` eso acaba en suite completa; en
  `tools/`/`experiments/` puede quedar fuera.
- **Datos y artefactos.** `data/`, `models/` y `betting/` se resuelven por
  literales de los tests (`data/processed` como prefijo y globs de `models/`
  con `fnmatch`). Un artefacto sin referencia estática fuerza suite completa.
- **Acoplamiento entre tests.** La selección es por fichero: si dos tests
  comparten estado vía `conftest` o fixtures, ejecutar solo uno puede cambiar
  el resultado. El gate completo sigue siendo la referencia.
- **Import `edgebet` perezoso.** `edgebet/__init__.py` carga `edgebet.cli` con
  `importlib`; el literal se mapea, pero cualquier carga dinámica nueva no
  detectada queda fuera del grafo estático.

### Limitaciones conocidas (casos reales no cubiertos)

- `tests/test_import_lazy.py` lanza `python -c "import edgebet"` en un
  subproceso. Un cambio en `edgebet/__init__.py` **no** lo selecciona: no hay
  un import AST que mapear.
- `tests/test_clv_auto.py` importa de `tests/test_grab_closing_ah.py`
  (import test→test). Los imports entre tests no se mapean: un cambio en ese
  helper de test no selecciona `test_clv_auto`.
- Para esos casos, el gate completo (`./init.sh` / `harness finish`) sigue
  siendo la referencia obligatoria.

---

## 6. Medición de ahorro

Snapshot del árbol: **6.488 tests recolectados = 6.049 passed + 439 skipped**
(`pytest --collect-only` y gate del 2026-11-21). En la revisión inicial eran
6.462 recolectados / 6.023 passed; el trabajo concurrente los mueve. Tiempo de
la suite completa: 7-10 min.

### Ticket P0-CLV (`30b15e1d`): fallback a suite completa

```bash
FILES=$(git show --name-only --pretty=format: 30b15e1d | sed '/^$/d' | paste -sd, -)
uv run python tools/test_impact.py --files "$FILES" --explain
```

Resultado: `full_suite=true` por `configuracion:pyproject.toml`,
`configuracion:uv.lock` y varios `reports/`/`docs/` sin referencia string
(`clv_coverage.md`, `diag_001_*.md`). **0 % de ahorro en ese ticket**; el gate
completo sigue siendo obligatorio.

### Ticket PAPER-095 (`277ec3c4`): selección real

```bash
FILES=$(git show --name-only --pretty=format: 277ec3c4 | sed '/^$/d' | paste -sd, -)
uv run python tools/test_impact.py --files "$FILES" --explain
```

Resultado: **2 ficheros / 52 tests** (`test_eval_risk_constrained.py` +
`test_research_outputs.py`) frente a 6.488:

- 52 / 6.488 = **0,80 %** de la suite (99,20 % menos).
- Tiempo: **1,2 s** frente a 7-10 min.
- Los 52 pasan: `uv run pytest tests/test_eval_risk_constrained.py
  tests/test_research_outputs.py -q --no-cov` → `52 passed`.

### Tickets de `tools/` y `experiments/` (antes forzaban full)

| Commit | Tests seleccionados |
|---|---|
| `3c2fd79e` (QFIN) | `test_qfin_metadata.py`, `test_research_outputs.py` (2) |
| `6154913f` (DATA-014) | `test_data_014_ah_panel.py`, `test_research_outputs.py` (2) |
| `4d0b0637` (SEC-001) | `test_resume_secret_patterns.py`, `test_test_impact.py` (2) |
| `1305feb2` (EXEC-003) | `test_execution_costs.py`, `test_research_outputs.py` (2) |
| `1511ed5a` (RISK-012) | `test_research_outputs.py`, `test_test_impact.py` (2) |

Ninguno devuelve ya `full_suite=true`. `test_test_impact.py` aparece en dos
commits porque sus fixtures contienen rutas como `reports/drawdown_regime.json`
o `docs/cierres/SEC-001.md`; es una selección conservadora, no un falso
negativo.

### Artefactos `data/`, `models/` y `betting/`

| Cambio | Resultado |
|---|---|
| `betting/bets_history.json` | 18 tests; incluye `test_ah_calibration_enabled.py` (literal de la ruta) |
| `data/processed/foo.parquet` | 14 tests; incluye `test_clv_production.py` (prefijo `data/processed`) |
| `models/edgebet_model_x_meta.json` | 5 tests; incluye `test_model_feature_contract.py` (glob `models/edgebet_model_*_meta.json`) |
| `models/inexistente.bin` | `full_suite=true` (`referencia_string_ausente`) |

Los conteos de tests son del snapshot y pueden incluir selección conservadora
por otros literales (`test_test_impact.py` contiene fixtures con esas rutas).

El propio ticket OPS-TEST-IMPACT cambia `Makefile` y `docs/test_impact.md`: el
primero fuerza full por configuración y el segundo no tiene referencia string,
así que su selección también cae en suite completa. La herramienta no se
autoexcluye del gate.
