# Rust feasibility for Stock-Market-Prediction

> **Research note only.** Nothing here changes code. Question: should this project add Rust?
> Every number below was measured on this machine (16-core Linux, Python 3.13.16 in `.venv`, numpy 2.4.1, scipy 1.17.0, scikit-learn 1.8.0) with the commands quoted next to it. Estimates derived from a measured per-unit cost are marked *derived*.

## TL;DR

**No.** The project is statistically bound, not compute-bound: routine A/Bs are 50–90 s, the heaviest committed experiment is 572.5 s, and the thing that limits conclusions is power (MDE 0.0115 against a +0.005 bar in `docs/research/universe_expansion_ab_report.md`), not wall time. The only pure-Python hot spot that reaches minutes is the row bootstrap, and a 10-line numpy rewrite of the circular bootstrap is already **50× faster** (measured: 0.400 s → 0.008 s). Rust would buy at most a **1.6×** ceiling on the canonical walk-forward (Amdahl, 62% of it is sklearn's C RF) and single-digit percent on typical runs, in exchange for a second toolchain in a Python-agent-driven harness.

## Environment check (the premise "no Rust toolchain" is false here)

```bash
$ which cargo rustc && cargo --version && rustc --version
/home/cancelas/.cargo/bin/cargo
/home/cancelas/.cargo/bin/rustc
cargo 1.99.1 (5f94df478 2026-08-27)
rustc 1.99.1 (58cf8f9c2 2026-10-13)

$ .venv/bin/python -c "import numba"
ModuleNotFoundError: No module named 'numba'          # system python 3.14: same
```

- Rust **is** installed on this machine (`~/.cargo/bin`), so the question is about value, not availability.
- numba is **not** installed, but it is already declared in the `supervisado`, `no_supervisado` and `hibrido` extras of `pyproject.toml` (`numba>=0.59`), so using it is a config choice, not a new dependency class.
- There is no Rust code in the repo today (`grep -rn pyo3|maturin|rustc pyproject.toml Makefile` → nothing) and CI (`.github/workflows/ci.yml`) is a plain `ubuntu-latest` + `uv sync --all-extras --frozen` + ruff/mypy/pytest pipeline.

## Measured hot paths

Commands (all read-only; benchmarks lived in `/tmp/opencode/`, nothing written to the repo):

- walk-forward: `.venv/bin/python scripts/walk_forward_canonical.py --max-folds 16 --output /tmp/opencode/wf_canonical_16.md`
- RF / cov / RRQR / bootstrap: benchmark scripts importing the repo modules directly (source in the log below).

| Hot path | Input | Measured | Share of a typical run |
|---|---|---|---|
| `RandomForestClassifier.fit` (100 trees, `n_jobs=-1`) | 500 × 36 (AAPL train fold) | **136.7 ms** (min of 3) | 62% of each walk-forward fold |
| same, `n_jobs=1` | 500 × 36 | 145.0 ms | parallel overhead ≥ gain at this size |
| walk-forward fold (`run_walk_forward_for_frame`) | real AAPL, `max_folds=1/2/4` | 220 / 204 / **218 ms/fold** | 218 ms × 112 folds |
| full canonical run | 7 tickers × 16 folds = 112 folds | **24.77 s wall** | 15.3 s RF + 9.5 s framework/pandas/AUC |
| `circular_block_bootstrap` | 7 tickers × 60 values, block=4, 2000 draws | **400 ms** | 12 calls in `long_horizon_fundamentals_ab.py` ≈ 5 s |
| `circular_block_bootstrap` | 48 tickers × 30 values, block=4, 2000 draws | **1.69 s** | 12 calls in `universe_expansion_ab.py` ≈ 20 s |
| `row_block_bootstrap` | 48 tickers × 3000 rows, horizon=126, 500 draws | **51.1 s** | 4 calls in `universe_expansion_ab.py` ≈ **200 s of 324 s** |
| `cross_validated_covariance` | synthetic 500 × 48 (21 candidates × 5 folds) | **61.9 ms** | 0.25% of a 25 s run |
| `RRQRFactors.fit` / `.transform` | 3000 × 7 panel | **0.7 ms / 0.4 ms** | 0.003% of a 25 s run |
| `import pandas+sklearn+scipy` | — | 0.68 s | floor of every experiment |

cProfile of a 3-fold walk-forward (cumulative): `run_walk_forward_for_frame` 1.14 s → `walk_forward_validate` 1.10 s, with the RF fit and joblib pool spawn/teardown (`_terminate_and_reset`, `_wait_for_updates`) inside it. The RF is sklearn's C code; it is **not** a Rust candidate unless the model itself is rewritten.

## Where wall time actually goes

Counts come from the scripts' defaults and the committed reports; shares are measured per-unit cost × count.

| Run | Declared wall | RF fits | Pure-Python bootstrap | Rest (I/O, pandas, feature build) |
|---|---|---|---|---|
| canonical walk-forward, 112 folds | **24.77 s** (measured) | 15.3 s (62%) | 0 | 9.5 s (38%) |
| `candidate_features_ab` | 90.3 s (report) | ~31 s (34%) *derived* (224 fits × 137 ms) | ~0 | ~59 s |
| `long_horizon_fundamentals_ab` | 572.5 s (report) | ~200 s (35%) *derived* (~1500 fits) | ~20 s (3.5%): 12×0.4 s + 2×7.5 s | ~350 s |
| `universe_expansion_ab` | 324.1 s (report) | ~80 s *derived* | **~200 s (62%)**: 4 × 51 s row bootstrap + ~20 s circular | ~40 s |

The row bootstrap in `universe_expansion_ab.py` is the one place where pure Python is the bottleneck: 48 tickers × ~3000 OOS rows × 500 draws, each draw calling `np.unique` and two `roc_auc_score` per ticker (~1 ms each).

## What Rust would actually buy (Amdahl)

- Canonical run: 62% RF (C, untouched) + 38% Python. If Rust made **all** non-RF code free: 24.77 s → 15.5 s = **1.6× ceiling**. A realistic Rust extension for the bootstrap returns the same 1.6× only once the bootstrap is a large share, which it is not in this run (0 s).
- `long_horizon`: bootstrap is 3.5%; even an infinite speedup is 1.04×.
- `universe_expansion`: bootstrap is 62%, so Rust could give ~2.4× *there* — but the measured numpy rewrite already gives most of that for the circular part, and the row part is dominated by `roc_auc_score`, where numba (already an optional dep) is the natural fix.
- Covariance CV and RRQR: 62 ms and 0.7 ms. Rust would be invisible (0.25% / 0.003%).

## Cheaper alternatives (checked first)

1. **Circular bootstrap vectorization** (measured, same algorithm):
   - repo loop: 0.400 s → vectorized per draw: 0.106 s (3.8×) → fully vectorized (all draws at once with fancy indexing): **0.008 s (50×)** for 7×60; 1.689 s → **0.022 s (77×)** for 48×30.
   - This is ~10 lines of numpy, no new dependency, no build step.
2. **Row bootstrap**: the cost is 48 000 `roc_auc_score` calls. Options, in increasing cost: lower `n_boot` from 500 (SE of a p-value ≈ 0.013 at p=0.1) to 200 (≈0.021) — still fine for a p<0.10 screening bar; rank-based AUC; or `@numba.njit` on the loop, since numba is already in the project's optional extras.
3. **RF settings**: `n_jobs=-1` at 500×36 is break-even at best (137 vs 145 ms) and the profile shows joblib pool churn per fold. `n_jobs=1` inside the fold loop is a one-line change.
4. **Experimental design**: experiments are already capped at 16 folds/ticker. The expensive runs exist to *reduce MDE* (48 names cut it 0.0138 → 0.0115), which is the real lever.

## Engineering / CI cost of Rust

- A PyO3/maturin extension adds a build backend, `abi3` wheels per platform, and a `cargo` step to `uv sync --frozen` in CI (currently pure Python, one toolchain).
- `init.sh` and the agent harness are Python-only; 134 test files and a 60% coverage gate would need Rust unit tests and a `cargo check` in the gate, and the coding agents would have to edit Rust to maintain it.
- For a research repo whose hot paths are minutes long and whose bottlenecks are statistical, that is a large fixed cost for a measured ceiling of 1.6× on one script and ~1.0× on the rest.

## Verdict

**Recommend against adding Rust now.** Measured: RF fits are 62% of the canonical walk-forward (24.77 s for 112 folds), the covariance CV and RRQR are 62 ms and 0.7 ms, and the only minute-scale pure-Python cost (row bootstrap, 51 s/call) is in one experiment that a numpy/numba change can cut by 1–2 orders of magnitude. The project is limited by sample size and MDE, not by CPU.

**It would flip if** any of these became true:

1. A routine experiment's pure-Python share exceeds ~80% of wall time *and* runs for tens of minutes (e.g. permutation tests with 10^5 draws, nested CV, thousands of tickers, intraday rows).
2. There is an online/serving latency requirement (sub-millisecond covariance, GMV weights or RRQR per request), which today does not exist: `covariance_cv` is explicitly an offline research tool.
3. The RF itself is replaced by a Rust-native learner (linfa/smartcore) as part of a broader migration, making Rust the majority of the compute rather than a wrapper around sklearn.
4. Even then, the right form is a narrow PyO3/maturin extension around the proven hot function, and only after numba/vectorization have been shown insufficient on that exact function.

## Benchmark log (source of the numbers)

```
$ .venv/bin/python scripts/walk_forward_canonical.py --max-folds 16 --output /tmp/opencode/wf_canonical_16.md
... report written to /tmp/opencode/wf_canonical_16.md
wall=24.77s

RF(100 trees, n_jobs=-1) fit 500x36: 136.7 ms (min of 3; all=[145.2, 136.7, 154.7])
RF(100 trees, n_jobs=1)  fit 500x36: 145.0 ms (min of 3; all=[167.0, 153.6, 145.0])
walk-forward AAPL max_folds=1: 0.22s -> 220 ms/fold
walk-forward AAPL max_folds=2: 0.41s -> 204 ms/fold
walk-forward AAPL max_folds=4: 0.87s -> 218 ms/fold

circular_block_bootstrap 7 tickers x60, block=4, n_boot=2000: 367.3 ms
circular_block_bootstrap 48 tickers x30, block=4, n_boot=2000: 1589.4 ms
row_block_bootstrap 7 tickers x3000 rows, horizon=126, n_boot=500: 7385.0 ms
cross_validated_covariance 500x48 (21 candidates x 5 folds): 61.9 ms
RRQRFactors.fit 3000x7: 0.7 ms
RRQRFactors.transform 3000x7 (fitted): 0.4 ms

circular bootstrap, 7x60, block=4, 2000 draws: repo loop 0.400s | vectorized per draw 0.106s | fully vectorized 0.008s
circular bootstrap, 48x30, block=4, 2000 draws: repo loop 1.689s | fully vectorized 0.022s
row_block_bootstrap, 48 tickers x 3000 rows, horizon=126, 500 draws: 51.12s
import pandas+sklearn+scipy: 0.68s
```
