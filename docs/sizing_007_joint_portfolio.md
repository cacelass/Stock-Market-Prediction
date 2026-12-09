# SIZING-007 — cartera multi-mercado vs Kelly independiente

> [!warning] Resultado
> 9122 apuestas (1x2=1549, ah=6245, ou25=1328), ρ same-market=0.1, ρ cross-market=0.1. Independiente: final 36.2, DD 0.9782, CVaR95 -0.073666. Conjunto: final 29.7, DD 0.9734, CVaR95 -0.069119. Decisión: **no conectar**.

## Método

- Panel diario multi-mercado: 1X2 (audit), AH (`ah_oof`) y O/U (`ou25_rows`),
  solo apuestas con EV>0.
- Independiente: `f=0,10·μ/var`, cap 3 %, total 10 %.
- Conjunto: `w=Σ⁻¹μ` con Σ same-market ρ=0,10 y cross-market ρ=0,10;
  escalado al exposure del independiente y capado.
- Sensibilidad a ρ_cross; el subconjunto 1X2 se reporta aparte.

## Resultado multi-mercado

| Política | Bankroll final | Growth/día | MaxDD | CVaR95 | Stake total |
|---|---:|---:|---:|---:|---:|
| Independiente | 36.16 | -0.002245 | 0.9782 | -0.073666 | 28817.60 |
| Conjunto | 29.70 | -0.002378 | 0.9734 | -0.069119 | 19982.05 |

### Sensibilidad a ρ_cross

| ρ_cross | Final | MaxDD | CVaR95 |
|---:|---:|---:|---:|
| 0.00 | 29.86 | 0.9733 | -0.069093 |
| 0.10 | 29.70 | 0.9734 | -0.069119 |
| 0.30 | 18.77 | 0.9832 | -0.070848 |
| 0.50 | 29.30 | 0.9747 | -0.069657 |

### Solo 1X2 (subconjunto)

- Independiente: final 285.22, DD 0.7518.
- Conjunto: final 260.31, DD 0.7955.

## Decisión

- **No conectar**: El Kelly conjunto multi-mercado no mejora bankroll y DD a la vez; no se conecta.

## Limitaciones

- Las fuentes no comparten ID de partido entre mercados; la correlación cross-market es a nivel de fecha.
- AH/O/U son señales OOF seleccionadas por el modelo, no apuestas liquidadas del scan.
- ρ_same=0,10 y ρ_cross=0,10 fijos; la sensibilidad de ρ_cross se reporta.
- El backtest usa stakes reconstruidos, no los del scan.
- El cap del 3 % impide igualar el exposure: el conjunto apuesta menos que el independiente; parte de la mejora de DD/CVaR viene de menor exposición.
- La serie O/U (`ou25_rows`) tiene passed=False en validation_protocol (CLV -7,34 %, MCS excluye el modelo); se usa como panel de correlación, no como evidencia de edge.

## Enlaces

- `experiments/sizing_007_joint_portfolio.py` · `reports/sizing_007_joint_portfolio.json`
- `reports/multi_kelly_compare.json` (LIT-007, AH+OU mismo partido)
