# Alineación H/A y guarda de swap (EXEC-002)

> [!info] Qué hace
> Antes de generar señales, el scan comprueba que el modelo y el mercado no
> se inclinen por **lados opuestos** con una diferencia grande. Si ocurre, es
> más probable un intercambio home/away en la fuente de cuotas que un edge de
> 25 pp; el partido se omite con un warning.

## Capas

1. **`validate_team_odds_alignment`** (`odds_alignment.py`): descarta cuotas
   imposibles (home/away > 50) y marca `swap_detected`.
2. **`detect_side_mismatch`** (nueva): compara el lado favorito del modelo
   (`p_model_home − p_model_away`) con el del mercado (probabilidad implícita
   normalizada). Si `model_edge > 0,25` y `market_edge < −0,25` (o al revés),
   devuelve un motivo. Es una guarda de seguridad, no un filtro de edge.
3. **`scan._side_swap_reason`**: wrapper que usa las probabilidades del
   modelo y las cuotas finales. `_compute_signals` lo llama solo si hay cuota
   real (`match["odds_1x2"]`); si devuelve motivo, hace `continue` antes de
   crear señales.

## Por qué 0,25

- Un edge real de 25 pp en 1X2 es extraordinario; un swap de cuotas produce
  exactamente ese patrón con más frecuencia.
- El umbral es conservador: no salta con discrepancias de 5–10 pp, que son
  el rango normal de un modelo con edge moderado.
- Si salta, revisar el log `⚠️ posible swap H/A`; el partido no se apuesta.

## Limitaciones

- No prueba el swap: una señal genuina de 25 pp se perdería. Es el precio de
  evitar apostar al lado equivocado.
- Solo aplica a 1X2 con cuota real; AH/O/U tienen su propio mercado.
- No sustituye la validación de mercado (`validate_market`) ni el control de
  overround.

## Tests

`tests/test_v0532_modules.py::TestDetectSideMismatch`: swap detectado, caso
normal, umbral y wrapper del scan.

## Nota de commit

El commit `8d6d7fc2` incluye, además del guard H/A, el hook read-only de
`model_health` (MODEL-050) que otro agente añadió a `scan.py` en paralelo. No
forma parte de EXEC-002 y no se presenta como un commit aislado del guard: la
dependencia quedó documentada aquí porque el commit ya estaba publicado y
reescribir la historia compartida habría arrastrado trabajo ajeno.
