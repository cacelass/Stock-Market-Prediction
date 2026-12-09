# Migración a Rust — evaluación (2026-11-16)

## Estado actual

Crates existentes en `rust/`: `build_features`, `momentum`, `opponent`, `clv`,
`backtest_engine`. Todos compilan e importan.

Pero **solo `clv` está conectado de verdad**:

| Módulo | Import Rust | Uso real | Veredicto |
|---|---|---|---|
| `clv` | sí | `bootstrap_ci` y ahora `sign_flip_test` | ✅ conectar |
| `backtest_engine` | sí | no se llama | ⚠️ medir antes |
| `build_features` | sí | no se llama | ❌ no conectar (más lento) |
| `momentum` | sí | no se llama | ❌ no conectar (más lento) |
| `opponent` | sí | no se llama | ❌ no conectar (más lento) |

## Benchmark (n=100k salvo indicación)

| Operación | Python | Rust | Speedup | Decisión |
|---|---:|---:|---:|---|
| `rolling_mean(20)` | 0.54 ms | 2.00 ms | **0.3x** | No migrar/conectar |
| `ewma(0.15)` | 0.43 ms | 2.50 ms | **0.2x** | No migrar/conectar |
| `ewma_grouped` | 16.69 ms | 30.91 ms | **0.5x** | No migrar/conectar |
| `rolling_grouped(10)` | 17.38 ms | 27.86 ms | **0.6x** | No migrar/conectar |
| `bootstrap_ci(5k,1k)` | 18.03 ms | 2.39 ms | **7.6x** | Ya conectado ✅ |
| `sign_flip_test(2k)` | 10.24 ms | 2.27 ms | **4.5x** | Conectado en RUST-011 ✅ |
| `backtest_summary(10k)` | 818 ms | 5 ms | **164x** | **Conectar** (RUST-012) |
| `shin devig(10k)` | 767 ms | — | — | **Candidato** (bisección por fila) |
| `devig proportional` | 1.44 ms | — | — | No migrar (numpy vectorizado) |
| `brier_1x2` | 1.81 ms | — | — | No migrar (numpy vectorizado) |
| `kelly` | 0.13 ms | — | — | No migrar (numpy vectorizado) |

## Recomendaciones

1. **Conectar solo lo que gana.** `bootstrap_ci` y `sign_flip_test` ya están
   conectados en `clv.py`. El resto de crates importados pero no usados
   (`build_features`, `momentum`, `opponent`) son **más lentos que pandas** en
   la comparación real; no se conectan y se documentan como experimento.
2. **Migrar `shin devig` a Rust.** Es el único hot-path con margen: 767 ms por
   10k filas en Python puro (bisección por fila). Un `shin_devig_vectorized`
   en Rust con rayon debería bajar a decenas de ms. Es el candidato de
   `RUST-011`.
3. **`backtest_engine` Rust:** medido el pipeline real: `run_backtest` Python
   818 ms vs `backtest_summary` Rust 5 ms para 10k partidos (**164x**). Es la
   migración con mayor retorno y debe conectarse (RUST-012), mapeando el
   resumen Rust al dict que espera `run_backtest`.
4. **No migrar** devig proportional, Brier ni Kelly: numpy ya los vectoriza y
   el coste de FFI no compensa.
5. **No migrar** pandas groupby/rolling: la versión Rust actual es O(n·w) con
   loop interno y pierde contra el motor C de pandas. Si se quisiera Rust ahí,
   habría que reescribir el crate con ventanas deslizantes O(n), no con el
   loop actual.

## Bug corregido en `sign_flip_test` Rust

La implementación Rust comparaba la **suma** permutada con la **media**
observada, lo que daba p≈0.5 incluso con señal fuerte. Corregido a
`perm_sum >= observed * n`; tests `test_gate_estadistico.py` y `test_clv.py`
pasan (41 passed). Sin este arreglo, conectar el path Rust habría degradado
el gate estadístico.

## Cómo se decide (regla del arnés)

Medir baseline Python → medir Rust → si el Rust gana en el pipeline real, se
conecta y se deja; si no, se documenta aquí y no se conecta. GATE-5 aplica:
`harness finish --decisions` debe declarar `Impacto: ...`.
