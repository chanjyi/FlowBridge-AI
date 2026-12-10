# Independent ML validation — 9 December 2026 (regenerated 10 December 2026)

All measurements below use synthetic data. They were regenerated after the generator was aligned with the optimizer's fictional liquidity limits (BUG_FIX_LOG R03), which changed 44 of 12,000 seed-42 records. Raw results, dataset hashes, environment versions, subgroup metrics and timings are in [independent_validation.json](independent_validation.json). This is an independent re-execution of the implementation, not validation using independent real-world payment data.

## Reproduction and leakage review

Regenerated on CPython 3.13.18, Linux, with package versions identical to the audited Windows CPython 3.13.9 environment; 12,000 rows per seed (42, 7, 2026). The point models use the earliest approximately 80%; the final approximately 20% is held out chronologically. Equal timestamps are kept on one side. Calibration fits a separate RF on the first 85% of the training window and uses its remaining 15%. The raw full-train RF is a different model; calibration comparisons now use the same fit-window RF.

Inputs exclude IDs, raw route strings, timestamps and outcomes; preprocessing is fitted within training pipelines. Anomaly detection is explicitly post-settlement and may use observed outcomes. No direct outcome leakage was found in the predictive feature list. Static route attributes and synthetic load are known by assumption; their real availability is unverified. Repeated synthetic entities and perfectly redundant currency/market fields limit external validity. No duplicate IDs or nulls were found in these generated datasets. The bundled 20-row sample matches the beginning of seed 42.

Seed 42 MAE: median 50.2749 min; route heuristic 33.0738; RF 21.2871; HistGradientBoosting 20.6739; XGBoost 20.8051; LightGBM 20.5924. Full model comparison and rolling results are retained in advanced_evaluation.json.

## Final RF holdouts

| Seed | Train/test rows | Duration MAE (min) | Fee MAE (MYR) | Raw delay AP | Delay prevalence | Duration coverage (nominal 80%) |
|---|---:|---:|---:|---:|---:|---:|
| 42 | 9600/2400 | 21.287 | 1.663 | 0.9690 | 67.96% | 79.96% |
| 7 | 9600/2400 | 20.672 | 1.606 | 0.9743 | 67.04% | 83.12% |
| 2026 | 9599/2401 | 21.897 | 1.680 | 0.9686 | 65.68% | 79.38% |

Seed 42 same-base calibration: Brier 0.099321 → 0.094068; ECE 0.068078 → 0.013516; AP remains 0.967318 under the monotonic Platt transform. The separately trained full-window RF AP is 0.969031. ECE depends on the binning definition; reliability plots use ten quantile bins. Report calibration and ranking together.

## Is LightGBM consistently better?

Fixed configurations were compared in three expanding development folds for each of three data seeds, entirely before each final holdout. Differences below are paired mean absolute errors (RF minus LightGBM); positive values favor LightGBM. Intervals resample validation days in 1,000 paired bootstrap draws, retaining same-day rows together. They are descriptive intervals with no multiple-comparison correction. Overlapping development folds and one generator mean nine comparisons are not nine independent populations.

| Seed | Fold | RF MAE | LightGBM MAE | Improvement (min) | Daily-bootstrap 95% interval |
|---|---:|---:|---:|---:|---:|
| 42 | 1 | 21.444 | 20.740 | 0.704 | [0.244, 1.183] |
| 42 | 2 | 22.832 | 21.866 | 0.966 | [0.536, 1.389] |
| 42 | 3 | 21.852 | 21.029 | 0.823 | [0.419, 1.192] |
| 7 | 1 | 21.299 | 20.868 | 0.431 | [0.056, 0.776] |
| 7 | 2 | 21.782 | 21.304 | 0.478 | [0.085, 0.898] |
| 7 | 3 | 21.723 | 20.891 | 0.832 | [0.424, 1.272] |
| 2026 | 1 | 20.895 | 21.073 | -0.178 | [-0.572, 0.165] |
| 2026 | 2 | 21.911 | 20.976 | 0.935 | [0.540, 1.345] |
| 2026 | 3 | 20.981 | 20.205 | 0.776 | [0.280, 1.233] |

LightGBM improves in 8/9 windows; eight intervals exclude zero, all favoring LightGBM. Mean paired improvement is 0.641 min. The previous claim that the difference is simply noise is unsupported. These results justify considering LightGBM, but not claiming a material real-world gain. RF remains the app default to preserve the tested explanation/calibration integration; no test-window tuning or automatic switch was made. Timings in JSON are this machine’s measurements, not a general speed benchmark.

## Generator dependence and adverse concept shift

A reference uses the known simulator duration equation plus the training residual median. It is deliberately generator-aware; it is not a deployable baseline for real banking. The adverse generator changes nonlinear congestion, persistent corridor effects, fees and heavy-tailed outcome noise while keeping prediction inputs fixed. This separates concept shift from ordinary input-range checks; it is a stress experiment, not a realistic probability forecast.

| Seed | Generator-aware MAE | RF shifted duration MAE | Shifted fee MAE | Shifted duration coverage |
|---|---:|---:|---:|---:|
| 42 | 19.618 | 43.680 | 7.355 | 47.62% |
| 7 | 18.610 | 42.027 | 7.399 | 48.92% |
| 2026 | 20.126 | 41.949 | 7.373 | 47.02% |

The generator-aware reference beats RF on every seed. The shifted experiment roughly doubles error and breaks nominal interval coverage, even though the inputs remain unchanged. High delay AP can persist under changed prevalence and worse calibration. These are associations learned from the generator, not evidence of accurate real payment predictions.

Subgroups in the raw JSON report count, MAE and interval coverage by corridor, sending/receiving market, amount band and hops. Small corridor samples have high uncertainty. Marginal conformal coverage is not a guarantee for every route, subgroup or future regime.

## Why robust Z-score beats Isolation Forest on the original test

The original injected labels are extreme fee spikes, stalled payments and unusual sizes. Per-feature robust statistics directly target those extremes. The unusual-size injection also leaves some linked fields unchanged, so altered amount with unchanged fee can create fee-excess artefacts; altered hour does not rewrite the timestamp. That historical suite is retained and clearly labelled for comparability, not treated as comprehensive fraud validation.

New contextual cases invert expected duration/load relationships using normal training marginal ratios. New temporal cases create moderate consecutive corridor delays. All detector thresholds/references are fitted before the held-out injections. Current detectors omit the needed conditional/sequence model, so both are expected to struggle; the tests expose this blind spot rather than demonstrate a new detector solution.

| Seed | Suite | Robust Z AP | Isolation Forest AP | Ensemble AP |
|---|---|---:|---:|---:|
| 42 | extreme | 0.9944 | 0.3537 | 0.6552 |
| 42 | contextual | 0.0121 | 0.0123 | 0.0120 |
| 42 | temporal | 0.0222 | 0.0324 | 0.0228 |
| 7 | extreme | 0.9985 | 0.4735 | 0.7052 |
| 7 | contextual | 0.0125 | 0.0149 | 0.0136 |
| 7 | temporal | 0.0186 | 0.0140 | 0.0164 |
| 2026 | extreme | 1.0000 | 0.4508 | 0.6622 |
| 2026 | contextual | 0.0126 | 0.0151 | 0.0136 |
| 2026 | temporal | 0.0114 | 0.0119 | 0.0111 |

AP means sklearn average precision, not trapezoidal PR area. Chance is approximately the injected prevalence (about 1.5%, somewhat lower for temporal cases). Seed 42 extreme robust-Z flags 87/2,400 records at a 2% training quantile target: 100% injected recall but only 41.4% precision and a 3.6% observed flag rate. A training threshold does not fix the test review count. Contextual AP near chance and zero recall are a material unresolved limitation; no AML/fraud effectiveness claim is supported.

## Reproduce

```powershell
$env:OMP_NUM_THREADS="2"
$env:OPENBLAS_NUM_THREADS="2"
.\.venv\Scripts\python.exe -m flowbridge.audit_validation --rows 12000 --seeds 42 7 2026 --output outputs/independent
```

Three seeds and three development windows are bounded evidence, not exhaustive robustness. Future work should evaluate new generators, independent licensed data, stronger conditional/sequence anomaly baselines, and pre-specified model selection before a fresh untouched holdout.

## Final QA re-verification (10 December 2026)

**Independent recomputation.** `scripts/qa/metric_recompute.py` rebuilt every seed-42 holdout metric from raw predictions with formulas written from scratch (step-wise average precision, equal-count ECE, NumPy MAE/RMSE/Brier, confusion counts). All match the recorded values exactly (max absolute difference 0.000000).

| Metric | Recorded | Recomputed |
|---|---:|---:|
| Duration MAE / RMSE (min) | 21.287 / 28.985 | 21.287 / 28.985 |
| Fee MAE / RMSE (RM) | 1.663 / 2.091 | 1.663 / 2.091 |
| Delay precision / recall / F1 | 0.8919 / 0.9258 / 0.9085 | same |
| Delay average precision ("PR-AUC") | 0.96903 | 0.96903 (trapezoidal area 0.96902) |
| Brier, model / prevalence baseline | 0.0967 / 0.2181 | same |
| ECE, same base before → after Platt | 0.0681 → 0.0135 | same |
| 80% coverage, duration / fee | 79.96% / 81.17% | same (duration misses 9.0% below, 11.0% above) |
| Mean interval width, duration / fee | 66.1 min / RM 5.41 | same |

**Historical figures in the QA brief versus now.** Differences are explained, not forced:

| Metric | Historical | Now | Reason |
|---|---:|---:|---|
| Median baseline MAE | 50.28 | 50.27 | Generator liquidity alignment changed 44 of 12,000 rows (R03) |
| Route heuristic MAE | 33.07 | 33.07 | — |
| Random forest MAE | 21.32 | 21.29 | R03 |
| HistGradientBoosting MAE | 20.66 | 20.67 | R03 |
| XGBoost MAE | 20.70 | 20.81 | R03 plus XGBoost 3.4.1 (Codex already measured 20.72 before R03) |
| LightGBM MAE | 20.53 | 20.59 | R03 |
| RF delay PR-AUC | 0.967 | 0.969 | R03 |
| Calibration error | 0.062 → 0.016 | 0.068 → 0.014 | Historical "raw" used a different model (full-window RF, ECE now 0.060); same-base comparison since B08, then R03 |
| Duration coverage | 80.9% | 80.0% | Exact finite-sample conformal rank (B07), then R03 |
| Fee coverage | 81.4% | 81.2% | B07, R03 |

**Other checks.** Leakage review (features, split order, pipeline fitting, calibration and conformal windows) found no leakage. TreeSHAP explains the app's duration model, sums to the prediction within 1e-4 and changes with inputs. The app's raw delay probability now comes from the calibrated base model (F03). Data realism limits are in `DATA_DICTIONARY.md`. LightGBM's advantage stands; the random forest remains the app model for integration reasons, not superior accuracy.
