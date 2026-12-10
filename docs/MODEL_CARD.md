# Model card — FlowBridge AI (synthetic simulation)

| Item | Detail |
|---|---|
| Purpose | Teaching / hackathon demonstration of explainable payment-route decision support |
| Not for | Real payment routing, pricing, credit, AML, sanctions or compliance decisions |
| Training data | Seeded synthetic transactions from `flowbridge/data.py` (180 simulated days from 2025-01-01, 12 markets, 4 fictional hubs); every record's route carries its amount within the same fictional liquidity limits the optimizer enforces |
| Targets | `duration_minutes` (regression), `fee_myr` (regression), `delayed` = duration > 180 min (classification) |
| Inputs | Pre-initiation only: markets, currencies, amount, UTC hour, weekday, message condition, path hops, base minutes, base fee, path reliability, min capacity, load |
| Excluded | transaction_id, timestamp_utc, route string, observed outcomes, data_origin |
| Models in app | Random forests (70 trees, depth 13, min leaf 5); Platt-calibrated delay probability; HistGradientBoosting P10/P90 quantile models with split-conformal correction; isolation forest for OOD |
| Benchmarked | sklearn HistGradientBoosting, XGBoost, LightGBM (fixed hyperparameters), route heuristic and median baselines |
| Validation | Chronological 80/20 holdout; calibration window inside train; expanding-window rolling validation (4 folds); 3 data seeds |
| Explanations | Grouped TreeSHAP for duration (additivity checked; labelled sensitivity fallback); not causal |

## Feature provenance
| Feature | Source in simulation | Known before initiation? |
|---|---|---|
| source, destination, currencies | Market of the fictional sending/receiving bank | Yes |
| amount_myr | Payment instruction (MYR equivalent, no FX) | Yes |
| hour_utc, weekday | Initiation time | Yes |
| message_issue | Stipulated message condition (e.g. from Message intelligence) | Yes (assumed pre-checked) |
| hops, base_minutes, base_fee_myr, route_reliability, min_capacity | Fictional static attributes of the chosen path | Yes |
| load | Simulated network load indicator | Assumed observable at initiation |

## Results (seed 42, synthetic holdout)
See README "Recorded results" and `docs/demo_evaluation.json`, `docs/advanced_evaluation.json`.

## Known failure modes
- Extrapolation outside the generator's ranges (load > 2.5, fee multiplier outside 0.85–1.25, amounts > RM 250,000) — warned, not blocked.
- Market and currency fields are perfectly redundant; attributions may split between them.
- Conformal coverage is marginal (average over routes), and assumes the calibration and test windows are exchangeable.
- Delay prevalence (~68%) and every relationship are generator artefacts; real-world performance is unknown.

## Ethical / safety notes
Fictional identifiers only (test-style BICs ending in `0`). No customer data. Anomaly outputs are statistical outliers, not accusations.

## Independent audit update (9 December 2026; figures regenerated 10 December after the generator liquidity fix)
[ML_VALIDATION_REPORT.md](ML_VALIDATION_REPORT.md) supersedes the original interpretation. LightGBM improves in 8/9 paired development windows; eight daily-bootstrap intervals exclude zero. RF is retained for implementation continuity, not a claim of statistical equivalence. A known-generator reference beats RF on all three seeds. Under an alternative outcome generator, duration MAE rises to 42–44 minutes and nominal 80% coverage falls to 47–49%. Input OOD checks cannot detect this fixed-input concept shift.

Exact kth-order conformal correction is now used. Before/after delay calibration compares the same fit-window RF (seed 42 ECE 0.06808 → 0.01352). Anomaly outcomes are post-settlement, with extreme, contextual and temporal suites; contextual performance is near chance. See the raw JSON for subgroup counts/errors/coverage and avoid claiming route-specific guarantees.

## Final QA (10 December 2026)

All holdout metrics were recomputed from raw predictions with independent formulas and match exactly. The app's "before calibration" delay probability now comes from the same fit-window random forest that is calibrated (previously the full-window forest), so raw and calibrated values are like-for-like; rankings are unchanged because they use calibrated values. The reported "PR-AUC" is sklearn average precision (0.96903; trapezoidal area 0.96902).
