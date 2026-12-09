# Liquidación del hedge AH (HEDGE-002)

> [!success] Estado
> **Implementado y conectado.** La decisión de hedge se evalúa en
> `grab-closing` (pre-kickoff) y la liquidación usa `hedge_lock_return` cuando
> `hedge_exit` es verdadero. El informe `reports/ah_hedge_compare.json` mide
> el efecto: ROI agrupado **−1,60 % → +1,04 %** y maxDD **67,5 % → 23,1 %**
> con 1.584 salidas. No hay código nuevo pendiente; queda la documentación.

## Flujo

1. `scan` emite la señal AH y persiste `hedge_enabled`, `odds_entry_*`,
   `odds_close_other_side`, `hedge_mode="lay"`, `hedge_min_lock=0`.
2. `grab-closing` captura el cierre pre-kickoff y llama a
   `risk.hedge.hedge_decision`. Si `lock_return > min_lock`, escribe
   `hedge_exit=True`, `hedge_fraction` y `hedge_lock_return`.
3. `clv-auto`/`clv-settle` liquidan con `_settle_entry`:
   - si `hedge_exit` y `hedge_lock_return` es finito →
     `profit = stake × hedge_lock_return` (retorno bloqueado, no depende del
     resultado);
   - si no → P&L normal por `result` (win/loss/half_win/half_loss/void).
4. `_sync_bets_history` persiste `hedge_settled` y `hedge_lock_return` en
   `bets_history.json`.

## Evidencia

`reports/ah_hedge_compare.json` (LIT-004, cierre pre-match, sin in-play):

| Liga | OFF ROI / maxDD | ON ROI / maxDD | Salidas |
|---|---:|---:|---:|
| LaLiga | −2,94 % / 48,7 % | +0,43 % / 18,7 % | 617 |
| Ligue1 | −0,79 % / 23,7 % | +2,46 % / 14,0 % | 546 |
| Bundesliga | −0,74 % / 41,4 % | +0,18 % / 23,1 % | 421 |
| **Agrupado** | **−1,60 % / 67,5 %** | **+1,04 % / 23,1 %** | **1.584** |

## Limitaciones

- Solo hay un snapshot posterior a la apertura (cierre pre-match); no hay
  in-play ni cash-out, así que el hedge es una salida pre-kickoff.
- Modo `lay` (cuota de cierre del propio lado); `dutch` se descartó por
  exits falsos.
- Sin comisión de exchange en el informe (`commission=0`). Si se opera en
  exchange, repetir con la comisión real.
- `hedge_min_lock=0`: cualquier lock positivo dispara la salida. Un umbral
  mayor reduce salidas y puede cambiar el resultado.

## Decisión

- Mantener el hedge conectado para AH con la configuración LIT-004.
- No subir `hedge_min_lock` sin medir; no hay evidencia de que filtrar locks
  pequeños mejore el balance.
- Revisar si se consigue historial in-play: entonces el hedge deja de ser
  solo pre-match.

## Tests

- `tests/test_hedge_settle.py`: 2 tests (con hedge usa lock; sin hedge usa
  resultado).
- `tests/test_hedge.py`: decisión lay/dutch, triggers y `apply_hedge_pnl`.
- `tests/test_scan_hedge_wiring.py`: persistencia de los campos en scan.
