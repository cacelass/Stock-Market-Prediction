# Tiempo de import (ISSUE-037)

> [!info] Resultado
> `import edgebet` baja de **1,38 s a 0,02 s** (Linux, Python 3.13, tras
> calentar caché). `import edgebet.cli` baja de **1,54 s a ~0,95 s**. La
> causa era doble: el paquete raíz importaba el CLI entero, y
> `models/predict_model.py` importaba matplotlib para dos funciones de
> plotting que casi nunca se usan.

## Antes

`python -X importtime -c "import edgebet"`:

| Módulo | Coste |
|---|---:|
| `edgebet` (total) | 1,38 s |
| `edgebet.cli` | 1,02 s |
| `edgebet.cli.scan` | 0,55 s |
| `edgebet.models.dixon_coles` | 0,41 s |
| `edgebet.cli.audit` | 0,24 s |
| `matplotlib` (vía predict_model) | 0,12 s |

## Cambios

1. `edgebet/__init__.py`: el `from edgebet import cli` pasa a `__getattr__`
   perezoso. `import edgebet` ya no paga pandas/scipy/matplotlib;
   `from edgebet import cli` y `edgebet.cli` siguen funcionando.
2. `edgebet/models/predict_model.py`: `matplotlib`/`pyplot` se importan
   dentro de `_pyplot()`, que solo llaman las dos funciones de plotting.
   `matplotlib.use("Agg")` se mantiene en el mismo punto de uso.

## Después

| Operación | Antes | Después |
|---|---:|---:|
| `import edgebet` | 1,38 s | **0,02 s** |
| `import edgebet.cli` | 1,54 s | **0,92–1,12 s** |
| `import edgebet; edgebet.cli` | — | ~0,95 s |

`import edgebet.cli` sigue pagando el registro de `TASKS` (todas las tareas
del CLI, por diseño). Reducirlo más exige un `TASKS` perezoso, que es un
cambio aparte: aquí se mide la mejora real sin tocar ese contrato.

## Tests

`tests/test_import_lazy.py` comprueba en subproceso limpio:

- `import edgebet` no carga `edgebet.cli`.
- `edgebet.cli` sigue siendo accesible como atributo (y entonces sí carga).
- `import edgebet.models.predict_model` no carga `matplotlib`.
