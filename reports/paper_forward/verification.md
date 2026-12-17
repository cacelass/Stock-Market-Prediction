# Paper-forward verification: retrained artifacts sign again

Date: 2026-12-17. Scope: regenerate `models/rf_<T>.pkl` + `models/scaler_<T>.pkl`
for the 7 catalog tickers on the current frozen interim schema and verify
end-to-end that `scripts/paper_forward_record.py` signs with the real artifacts.

## TL;DR

| | Before retraining | After retraining |
|---|---|---|
| Tickers with a usable probability | 0 / 7 (`skipped:missing_features`) | 7 / 7 (`ok`) |
| Signed records (2026-03-26 session) | 0 (exit 1, nothing to sign) | 2 (MSFT, TSLA) (exit 0) |
| Ledger chain | — | `{'valid': True, 'n_records': 2, ...}` |

## Retraining command and runtime

`make train` depends on `features`, which depends on `data`
(`Makefile:174-180`) and would regenerate the interim schema instead of
training on the frozen one. So the exact command the `train` recipe runs was
used:

```bash
.venv/bin/python inversion/models/train_model.py    # Makefile:180, $(PY) $(MODULE)/models/train_model.py
```

Runtime: **7.8 s** real (`52.88s user 0.91s system 693% cpu`), 7 tickers,
n_train/n_test ≈ 3551/888 (META 2467/617, TSLA 2848/713). Every ticker loaded
its Optuna params from `models/artifacts/best_params_<T>.json`
(`inversion/tuning/tune_model.py:181-188`).

Metrics printed by the training run (temporal 80/20 holdout):

| Ticker | accuracy | AUC | n_train | n_test |
|---|---|---|---|---|
| AAPL | 0.657 | 0.570 | 3551 | 888 |
| AMZN | 0.589 | 0.535 | 3550 | 888 |
| GOOGL | 0.622 | 0.531 | 3551 | 888 |
| META | 0.635 | 0.598 | 2467 | 617 |
| MSFT | 0.688 | 0.576 | 3551 | 888 |
| NVDA | 0.542 | 0.550 | 3551 | 888 |
| TSLA | 0.624 | 0.577 | 2848 | 713 |

## Before: all 7 skipped (literal output)

```text
$ .venv/bin/python scripts/paper_forward_record.py --ledger /tmp/opencode/paper_forward_verify/ledger.jsonl \
    --now 2026-03-26T10:00:00-04:00 --tickers AAPL MSFT GOOGL AMZN META TSLA NVDA --dry-run
▶ pre-close: signing for today's session 2026-03-26
   AAPL   skipped:missing_features (model expects columns absent from the data: ['sentiment_score', 'sentiment_ma5', 'sentiment_vol'])
   MSFT   skipped:missing_features (model expects columns absent from the data: ['sentiment_score', 'sentiment_ma5', 'sentiment_vol'])
   GOOGL  skipped:missing_features (model expects columns absent from the data: ['vix_level', 'vix_ma20', 'vix_change', 'sector_xlk', 'sector_xlf', 'sector_xle', 'treasury_yield', 'treasury_change', 'usd_index', 'usd_change', 'sentiment_score', 'sentiment_ma5', 'sentiment_vol'])
   AMZN   skipped:missing_features (model expects columns absent from the data: ['sentiment_score', 'sentiment_ma5', 'sentiment_vol'])
   META   skipped:missing_features (model expects columns absent from the data: ['sentiment_score', 'sentiment_ma5', 'sentiment_vol'])
   TSLA   skipped:missing_features (model expects columns absent from the data: ['sentiment_score', 'sentiment_ma5', 'sentiment_vol'])
   NVDA   skipped:missing_features (model expects columns absent from the data: ['sentiment_score', 'sentiment_ma5', 'sentiment_vol'])
❌ no ticker could produce a probability with its saved artifacts (see statuses above): nothing to sign
exit=1
```

The old artifacts had been trained on a richer schema: 31 scaler columns
including the 3 `sentiment_*` ones, and for GOOGL 13 extra macro columns on top.

## After: all 7 ok, 2 signed (literal output)

```text
$ .venv/bin/python scripts/paper_forward_record.py --ledger /tmp/opencode/paper_forward_verify/ledger.jsonl \
    --now 2026-03-26T10:00:00-04:00 --tickers AAPL MSFT GOOGL AMZN META TSLA NVDA
▶ pre-close: signing for today's session 2026-03-26
   AAPL   ok
   MSFT   ok
   GOOGL  ok
   AMZN   ok
   META   ok
   TSLA   ok
   NVDA   ok

trade_date=2026-03-26  strategy=top2_weekly  k=2  rebalance=weekly  ledger=/tmp/opencode/paper_forward_verify/ledger.jsonl
ticker     proba  target  record_hash
AAPL      0.3259    0.00  -
MSFT      0.4445    0.50  5525c2fa7c3a
GOOGL     0.2054    0.00  -
AMZN      0.2377    0.00  -
META      0.2209    0.00  -
TSLA      0.3789    0.50  0daf3a971e57
NVDA      0.3087    0.00  -
   signed=2 duplicates=0
exit=0
```

`--dry-run` on the same timestamp: `signed=0 duplicates=2` (both hashes already
in the ledger, printed as `(dup)`), exit 0.
Idempotent rerun without `--dry-run`: identical output, `signed=0 duplicates=2`,
exit 0, ledger still 2 records.

## Artifact contract

- `available_feature_cols(features_AAPL_ml_ready.csv)` = **36** (same 94-column
  interim schema for all 7 tickers; no `sentiment_*`, no macro columns).
- After retraining, for all 7 tickers: `model.n_features_in_ = 36` and
  `scaler.n_features_in_ = 36`.
- `scaler.feature_names_in_` is **absent**: `fit_and_save_scaler`
  (`inversion/features/build_features.py:1375-1377`) fits the `StandardScaler`
  on `X.values`, i.e. a numpy array, so sklearn has no column names to record.
  `paper_forward_record.py:138-151` documents exactly this and falls back to
  `available_feature_cols` when the scaler has no names. The effective
  contract is therefore 36 columns and it matches; the literal check
  `scaler.feature_names_in_ == 36` cannot hold with the canonical training
  path.
- Consequence: sklearn prints `UserWarning: X has feature names, but
  StandardScaler was fitted without feature names` on every prediction
  (transform is called with a DataFrame). Cosmetic; predictions are correct.

## Ledger chain verification

```python
from inversion.trading.signal_ledger import SignalLedger
SignalLedger("/tmp/opencode/paper_forward_verify/ledger.jsonl").verify()
# {'valid': True, 'n_records': 2, 'first_broken_index': None, 'error': None}
```

Records (genesis → tip):

| # | ticker | trade_date | target | record_hash | prev_hash |
|---|---|---|---|---|---|
| 1 | MSFT | 2026-03-26 | 0.5 | `5525c2fa7c3ad707a47d245e484e24fbd1b8f37a5c21376ebb75a57f5a8403fd` | `0000…0000` |
| 2 | TSLA | 2026-03-26 | 0.5 | `0daf3a971e578f91c174fd9ba3648494dc4e7c2518045e14b6adfe7435181d39` | `5525c2fa…8403fd` |

Artifact bindings: MSFT `model_hash=9f171c66e814285dd7a7a0c5ee4d148ea98e5db78da9ad7a4806409417d3c5c1`,
`data_hash=ba6084600e2977cc2d7bd270dfefd3c09cb6a9d1da8d02dfc6146c52654fbb0b`;
TSLA `model_hash=efaf6357b2a2519b354ef803e72e2388139b2ca31a2575857678ebcf9f707f0c`,
`data_hash=1151706de5e73d6b86adbc82c4c8ae01e8db3d21cfaf9ac0f8b0abec212fed58`.
Both records carry `data_last_date=2026-03-25`, `n_candidates=7`,
`model_files=[rf_<T>.pkl, scaler_<T>.pkl]`.

## Caveats

- **Data ends 2026-03-25** (interim files frozen), today is 2026-12-17. Signing
  for today works but the script warns
  `⚠ data ends 2026-03-25 but the signed session is 2026-12-17: features are stale`
  (dry-run verified). The signed run above used 2026-03-26 pre-close, the first
  trading day after the data end, so the track record is not stale.
- **Probabilities are not out-of-sample for the latest rows**: the models were
  trained through 2026-03-25, so the signed probabilities are in-sample. The
  ledger record is a reproducible forward anchor, not a performance claim. The
  holdout AUCs above (0.53–0.60) are the honest estimate.
- **Artifacts are local**: `models/*.pkl` is gitignored (`.gitignore:102`), so
  these regenerated models are not committed. Reproducing them elsewhere needs
  the same `data/interim/` files and `models/artifacts/best_params_<T>.json`.
- **Training side effect on tracked files**: `train_model.py` rewrites
  `reports/resultados_<T>.csv` (tracked despite `.gitignore:110`). They were
  restored after the run so the delivered change is limited to the owned
  outputs (models/ artifacts + this report).
- **Real ledger untouched**: `reports/paper_forward/ledger.jsonl` was never
  created or written; all runs used
  `/tmp/opencode/paper_forward_verify/ledger.jsonl`.
