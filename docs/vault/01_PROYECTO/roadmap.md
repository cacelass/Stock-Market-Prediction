# Roadmap — Stock Market Prediction

## Fase actual

- [x] Configurar entorno de desarrollo (`./init.sh` en verde, QA-002)
- [x] Cargar y explorar datos (DATA-001, DATA-002; multi-ticker por catálogo)
- [x] Ingeniería de features (FEAT-001, SENT-003, TRADE-005; determinista y sin fuga)
- [x] Entrenar modelo baseline (MODEL-001; RandomForest por ticker)
- [x] Evaluar y documentar resultados (walk-forward honesto, `reports/backtest/VIABILIDAD.md`)

## Próximos pasos

- [ ] Refinar modelo (`EXP-*`, `IMP-*`, `MOD-*`: el AUC OOS sigue cerca de 0.5)
- [x] Documentar API (API-001 CLI, TMPL-002 FastAPI `/health` `/info` `/predict` `/risk`)
- [x] CI/CD (CI-001, `.github/workflows/ci.yml` con la puerta del arnés)
- [ ] Despliegue (no hay destino productivo; Live estructuralmente deshabilitado, AUDIT-008)

## Historial de decisiones

| Fecha | Decisión | Contexto |
|-------|----------|----------|
| 2026-08-02 | Multi-ticker + sentimiento VADER integrados en features | SENT-001..003, MODEL-002 |
| 2026-08-25 | Walk-forward honesto y tuning Optuna sobre folds expanding | IMP-003; un split único inflaba el resultado |
| 2026-10-13 | Modelo de volatilidad con features HAR y régimen HMM | EXP-005/007, MARKOV-001; el riesgo se predice mejor que la dirección |
| 2026-12-09 | Subsistema de auditoría append-only (event store, ledger, replay) | AUDIT-001..014 |
| 2026-12-09 | Calibración condicional por régimen (CAL-009): no mejora Platt global | AUC OOS 0.46–0.57 y pendiente a≈0.16; condicionar añade ruido. Ver [[06_OBSERVACIONES/calibracion-oos]] |
