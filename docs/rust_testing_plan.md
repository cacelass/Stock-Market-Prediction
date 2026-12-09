# ¿Tests en Rust? Evaluación y plan (no migración)

## Veredicto

**Sí es posible, pero no se debe migrar toda la suite.** La opción correcta es
**híbrida**:

- **Rust** para tests unitarios/property-based de kernels numéricos puros.
- **Python** para la frontera PyO3, fallbacks, dtypes, shapes, integración con
  el pipeline y vectores dorados.

Migrar los 2.300 líneas de tests Rust/Python a Rust eliminaría la cobertura
que más valor aporta hoy (el contrato Python↔Rust) y añadiría toolchain,
build y duplicación a CI.

## Estado actual

| Pieza | Tests `#[test]` | Tests Python |
|---|---:|---:|
| `rust/clv` | 8 | 419 líneas (`test_rust_clv.py`, `test_shin_rust.py`) |
| `rust/opponent` | 6 | 277 líneas |
| `rust/build_features` | 2 | 143 líneas |
| `rust/backtest_engine` | **0** | 326 líneas |
| `rust/momentum` | **0** | 475 líneas |
| Diferenciales Python↔Rust | — | 660 líneas |
| CI `cargo test` | **no existe** | — |

Los tests Python usan `pytest.importorskip`: si la extensión no está
compilada, se saltan (por eso la suite no falla en un checkout limpio).

## Qué gana Rust

- Tests de propiedades/fuzz sobre funciones puras (Shin, bootstrap,
  sign-flip, matrices) sin depender de Python.
- `cargo test` rápido y determinista; `criterion` para benchmarks.
- Detecta panics/overflow/edge cases que Python no ve.
- `proptest`/`quickcheck` para invariantes (suma 1, monotonía, simetría).

## Qué pierde / qué no cubre

- Frontera PyO3: conversión de `numpy` arrays, dtypes, shapes, GIL.
- Fallback a Python cuando la extensión no está compilada.
- Integración con `scan`, `backtest`, features y formato de datos.
- Vectores dorados y regresiones de pipeline.
- CI más pesado: toolchain Rust + build de 5 crates.

## Plan propuesto (fases)

1. **Piloto `rust/clv`** (1–2 días): añadir `proptest` + `criterion` a
   `shin_devig_2d`, `bootstrap_ci`, `sign_flip_test`; comparar contra vectores
   dorados generados desde Python. No tocar los tests Python.
2. **CI opcional**: job `rust-tests` que compile y ejecute `cargo test
   --workspace`; si el toolchain no está, el job se salta. La puerta Python
   sigue siendo la obligatoria.
3. **Cubrir los crates sin tests**: `backtest_engine` y `momentum`, empezando
   por invariantes y casos límite, no por replicar todos los tests Python.
4. **Propiedad de tests**: Rust = matemática pura; Python = contrato e
   integración. Un cambio en una función Rust debe pasar ambos.
5. **Métricas**: tiempo de suite, mutantes/CRAP en Rust, defectos escapados;
   no usar solo cobertura.

## Decisión

No se migra ahora. Se propone el piloto `rust/clv` y, si demuestra valor
(tests más rápidos + defectos encontrados), extender a los demás crates.
Ticket: `RUST-014`.
