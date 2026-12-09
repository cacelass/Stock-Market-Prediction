# Cola de validación y CPU

TUNE-003 (2026-09-16): verificaciones de `make test` bajo distintos niveles de
carga de CPU.

## Resultados a solas (sin competencia)

- `make test` a solas: **392.71s (6:32)**, exit=0,
  `3281 passed, 1 skipped, 1 xfailed, 23 warnings`.
- `./init.sh --json` a solas: pytest **3372 passed, 2 skipped, 1 xfailed**
  en ~390-403s (la puerta añade más tests que `make test`).

Conclusión: la suite principal corre en un tiempo razonable (~6.5 min) cuando
no hay competencia por CPU.

## Causa del cuelgue observado (>15 min)

Durante el sanity tune-500 (`scripts/sanity_compare.py` a ~130-150% CPU) el `make test`
lanzado en paralelo tardó >15 min sin terminar: la máquina tiene 4 cores y el
sanity saturaba el scheduler. No es un cuelgue del pipeline ni de pytest: es
throttling por CPU compartida.

## Cola de validación (regla operativa)

1. Nunca lanzar `make test` / `init.sh` mientras corre el sanity
   (`scripts/sanity_compare.py`), logpool tune (`logpool_diagnostic.py --mode tune`),
   `make train` u otro proceso pesado.
2. La secuencia de cierre de feature es estricta:
   `harness start` → trabajo → `make test` a solas → `init.sh --json` →
   `harness finish`.
3. Si se detecta `make test` > 10 min a solas, revisar procesos en segundo
   plano (`ps aux | grep -E "sanity|logpool|train"`) antes de asumir bug.