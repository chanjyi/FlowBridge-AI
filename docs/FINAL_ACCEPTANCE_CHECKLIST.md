# Final acceptance checklist — 10 December 2026

Every item from the final QA brief, with an independently checked status. Statuses: **PASS** independently verified · **FIXED** issue found, corrected and retested · **FAIL** verified issue remains · **PARTIAL** partly verified · **BLOCKED** environment prevents verification · **NOT TESTED** · **USER ACTION** needs the author · **N/A** not applicable (reason given).

Evidence: `docs/final_qa_evidence.json`, `docs/final_qa_tests.xml`, `scripts/qa/`, `docs/screenshots/`; issue IDs F01–F14 and L01–L07 are in `FINAL_BUG_FIX_LOG.md`, R01–R06 in `BUG_FIX_LOG.md`.

| Status | Count |
|---|---:|
| PASS | 289 |
| FIXED | 47 |
| PARTIAL | 42 |
| USER ACTION | 5 |
| N/A | 4 |
| BLOCKED | 2 |
| **Total** | **389** |

## 1. Source Code & Project Architecture

| Item | Status | Evidence |
|---|---|---|
| Review all source code and recent modifications made by Codex. | **PASS** | All Codex diffs reviewed module by module (network, optimizer, data, model, settlement, resilience, messages, anomaly, research, reports, views, workflow, audit_validation, run.bat, CI). |
| Check Git status and preserve existing user changes. | **N/A** | No .git repository in the project. User changes preserved by mtime guards on every write-back; backups `_backup_before_review_20261210.zip`, `_backup_before_final_qa_20261210.zip`. |
| Identify unresolved errors and incomplete implementations. | **FIXED** | F01–F14 fixed; L01–L07 documented in FINAL_BUG_FIX_LOG.md. |
| Check for duplicated functions and redundant code. | **PASS** | No duplicate definitions (only per-page `render` and per-class methods). Legacy `validation.py` labelled (F14). |
| Check for unused imports, files, functions and dependencies. | **FIXED** | ruff F401/F841: 25 unused imports and 4 unused variables removed (F14); vulture: no unused functions except test-only helpers. |
| Check for hardcoded values that should be dynamically calculated. | **FIXED** | Fixed cascade hub (F02) and G20 KPI literals (F08). |
| Check for deprecated functions and APIs. | **FIXED** | `st.components.v1.html` → `st.iframe` (R01); suite runs with `-W error::DeprecationWarning`; no deprecation notice in server log. |
| Verify modularity and separation of responsibilities. | **PASS** | Logic in flowbridge/*.py, presentation in views/, shared state in views/workflow.py (AGENTS.md table). |
| Verify consistency between frontend and backend logic. | **FIXED** | Raw/calibrated delay probability mismatch fixed (F03); KPIs recomputed independently match (final_qa_evidence.json kpi_recompute). |
| Check file paths and cross-platform compatibility. | **PARTIAL** | pathlib paths; relative static URLs; Linux 3.11/3.12/3.13 verified. Windows not re-run after the final fixes. |
| Ensure no previously working features were accidentally removed. | **PASS** | All 83 earlier tests plus 36 new ones pass; nine pages and all tabs exercised in a browser. |
| Check error handling and informative error messages. | **FIXED** | Empty states for no route name the largest supported amount (R04); hostile XML yields specific findings; invalid amount entries rejected by the widget. |
| Verify that README.md and AGENTS.md reflect the latest architecture. | **FIXED** | Both updated 10 Dec (architecture table, tests, generator policy, QA reports). |
## 2. Dataset & Data Processing

| Item | Status | Evidence |
|---|---|---|
| Verify that all transaction data is independently generated or appropriately licensed. | **PASS** | Seeded generator in data.py; only real data are aggregate benchmarks under CC BY 4.0 / public sources (SOURCES.md). |
| Confirm that the restricted UMDAC/SWIFT competition dataset is not included. | **PASS** | Project contains only data/synthetic_sample.csv and data/benchmarks/*; no competition files or references. |
| Review the synthetic data generation logic. | **PASS** | Reviewed; liquidity alignment R03; limitations L01. |
| Check missing values, duplicates, outliers and inconsistent data types. | **PASS** | 0 nulls, 0 duplicate IDs/rows, correct dtypes; outliers documented (data_check.py). |
| Verify transaction amount and currency distributions. | **PASS** | Lognormal 100–250,000 MYR (median 3,583; p99 82,175; 19 capped); currencies match markets 100%. |
| Verify timestamps and chronological ordering. | **PASS** | UTC tz-aware, monotonic, 180-day span; hour/weekday match timestamps. |
| Verify transaction fee calculations and currency units. | **PASS** | Fee = route base fee + 0.018% of amount + noise, floor RM 0.10, MYR everywhere; route fees sum edges × multiplier. |
| Check whether generated payment durations are internally consistent. | **PARTIAL** | Delay label consistent; 5.1% below nominal route minutes and 2 at the 3-min floor (L01). |
| Verify payment status and delay labels. | **PASS** | delayed == duration > 180 for every row (test_synthetic_data_invariants). |
| Verify country and corridor distributions. | **PASS** | 132 corridors, 69–121 rows each; source shares 8.0–8.6%. |
| Check reproducibility using identical random seeds. | **PASS** | Same seed → identical frame; other seeds differ. |
| Regenerate synthetic_sample.csv and compare it with the current generator. | **PASS** | Regenerated 10 Dec (R03); byte-identical to head(20) of seed 42. |
| Investigate unrealistic or overly deterministic relationships in synthetic data. | **PARTIAL** | Generator-aware reference beats RF (ML_VALIDATION_REPORT); corr(duration, base_minutes)=0.75; uniform route choice and fast outliers documented (L01). |
| Verify that all dashboard pages use consistent datasets and assumptions. | **PASS** | All pages read ctx.df/ctx.bundle for the selected size and seed; shared case/stress via workflow.py; journey test consistent. |
| Update the data dictionary where necessary. | **FIXED** | DATA_DICTIONARY.md updated (liquidity policy, amount capping, realism limits). |
## 3. Machine Learning & Data Science Methodology

### Data Leakage

| Item | Status | Evidence |
|---|---|---|
| Check for target leakage. | **PASS** | FEATURES exclude duration, fee, delayed, status, IDs, timestamps, route string. |
| Check for temporal leakage. | **PASS** | Stable chronological 80/20 split; fit/calibration windows inside train; rolling folds expanding. |
| Check for future transaction information being used as input features. | **PASS** | Inputs are pre-initiation only (MODEL_CARD feature provenance). |
| Check for post-settlement information being used in pre-payment predictions. | **PASS** | Only anomaly detection uses outcomes, labelled post-settlement. |
| Verify that preprocessing is fitted only on appropriate training data. | **PASS** | ColumnTransformer inside each Pipeline fitted on train; medians/OOD fitted on train. |
| Verify chronological training, validation, calibration and testing separation. | **PASS** | train_models: fit → cal → test windows; conformal uses fit/cal only. |
| Ensure the final test set is not used for model selection or hyperparameter tuning. | **PASS** | RF and hyperparameters fixed in advance; family comparison diagnostic; paired comparisons on development windows only. |
### Model Implementation

| Item | Status | Evidence |
|---|---|---|
| Verify Random Forest implementation. | **PASS** | 70 trees, depth 13, min leaf 5, seeded; metrics reproduce exactly. |
| Verify XGBoost implementation. | **PASS** | Fixed params with default-arg binding; same pipeline/split; MAE 20.81. |
| Verify LightGBM implementation. | **PASS** | Same; MAE 20.59; better in 8/9 development windows. |
| Verify HistGradientBoosting implementation. | **PASS** | Same; MAE 20.67. |
| Verify duration prediction. | **PASS** | MAE 21.287 recomputed independently. |
| Verify transaction fee prediction. | **PASS** | MAE 1.663 recomputed. |
| Verify delay probability prediction. | **PASS** | AP 0.969, Brier 0.0967 recomputed; calibrated values from the same base (F03). |
| Confirm that the selected application model is justified. | **PARTIAL** | RF kept for SHAP/calibration/interval integration; LightGBM measurably better on development windows — documented, not hidden. |
| Ensure that displayed predictions correspond to the correct trained model. | **FIXED** | Raw probability source corrected (F03); SHAP explains bundle.duration with additivity check. |
| Verify consistent feature engineering during training and inference. | **PASS** | feature_row/route_attributes shared by generator, optimizer and explanations. |
| Check handling of unseen categories and unusual inputs. | **PASS** | OneHotEncoder(handle_unknown='ignore'); OOD marginal + isolation-forest warnings; amount 200,000 warned in browser. |
### Model Evaluation

| Item | Status | Evidence |
|---|---|---|
| Reproduce all reported evaluation metrics. | **PASS** | CLI and audit_validation rerun; independent recomputation diff 0.000000. |
| Verify MAE and RMSE calculations. | **PASS** | metric_recompute.py. |
| Verify precision, recall and F1-score. | **PASS** | 0.8919 / 0.9258 / 0.9085 recomputed. |
| Verify PR-AUC and average precision definitions. | **FIXED** | Reported value is step-wise average precision (0.96903; trapezoid 0.96902); UI labels corrected (F13). |
| Verify Brier score. | **PASS** | 0.096705 recomputed. |
| Verify expected calibration error. | **PASS** | Equal-count 10-bin ECE recomputed (0.068078 → 0.013516). |
| Verify probability calibration methodology. | **PASS** | Platt on held-out calibration window, same-base comparison. |
| Verify 80% prediction interval coverage. | **PASS** | Duration 79.96%, fee 81.17% recomputed; misses split 9.0%/11.0%. |
| Evaluate prediction interval width. | **PASS** | Mean width 66.1 min (duration), RM 5.41 (fee). |
| Verify rolling temporal validation. | **PASS** | Expanding window, test blocks after train; browser button runs. |
| Verify multi-seed evaluation. | **PASS** | Seeds 42/7/2026: MAE 20.67–21.90. |
| Compare models against the median and route heuristic baselines. | **PASS** | 50.27 / 33.07 vs RF 21.29. |
| Evaluate performance across different countries and corridors. | **PASS** | Subgroups in independent_validation.json (source, destination, corridor). |
| Evaluate performance across different transaction amounts. | **PASS** | amount_band subgroups. |
| Evaluate performance for different route lengths. | **PASS** | hops subgroups. |
| Test model behavior under simulated distribution shifts. | **PASS** | Adverse generator: MAE 42–44, coverage 47–49%. |
| Ensure evaluation results are dynamically calculated or traceable to reproducible experiments. | **PASS** | App computes live; docs JSON from CLI/audit commands; scripts/qa. |
### Previously reported metrics to reproduce

## 4. Explainable AI & Anomaly Detection

| Item | Status | Evidence |
|---|---|---|
| Verify that SHAP explanations use the actual prediction model. | **PASS** | TreeExplainer on bundle.duration's estimator after its own preprocessor. |
| Verify SHAP feature names and values. | **PASS** | Grouped back to the 14 FEATURES; additivity to 1e-4. |
| Check that local explanations correspond to the selected transaction. | **PASS** | Route page explains features[best.route]; investigation brief uses the selected row. |
| Ensure explanations update when transaction inputs change. | **PASS** | Different inputs give different effects (final_qa_evidence.json shap). |
| Verify feature importance calculations. | **PASS** | Local TreeSHAP per prediction; sensitivity fallback labelled. |
| Check whether explanations are understandable to non-technical users. | **PARTIAL** | Plain-language reasons and minute effects; not user-tested. |
| Verify all three anomaly detection algorithms. | **PASS** | Robust z, isolation forest, ensemble run in browser and audit. |
| Reproduce the anomaly detection evaluation. | **PASS** | Regenerated 27 seed/suite/method results. |
| Investigate why Robust Z-score reportedly achieved PR-AUC of 0.99 while Isolation Forest achieved 0.34. | **PASS** | Extreme injections are single-feature extremes that per-feature robust z targets directly; IF now 0.354 (seed 42). |
| Check whether synthetic anomalies unfairly favor particular algorithms. | **PASS** | Yes for the extreme suite; contextual/temporal suites show all detectors near chance — disclosed in UI and deck. |
| Test contextual and multivariate anomalies. | **PASS** | Contextual AP ≈ 0.012, temporal ≈ 0.011–0.032. |
| Verify false-positive rates and anomaly thresholds. | **PASS** | FPR ≈ 1.8–2.5%; observed flag rate shown; training threshold ≠ test budget. |
| Ensure anomaly scores are not incorrectly presented as confirmed fraud. | **PASS** | Captions and briefs state no fraud/AML conclusion. |
| Verify out-of-distribution detection and unusual-input warnings. | **PASS** | Scenario extrapolation warning and route OOD warning seen in browser. |
## 5. Payment Route Optimization

| Item | Status | Evidence |
|---|---|---|
| Verify that all recommended routes are eligible under the implemented network rules. | **PASS** | 5,808 rankings, 0 violations (route_property_check.py). |
| Check correspondent banking relationships. | **PASS** | Only Correspondent nodes as intermediaries; edges from build_network. |
| Verify directional routing constraints. | **PASS** | Directed edges checked for every hop. |
| Verify currency compatibility. | **N/A** | Not modelled: currencies describe market pairs; UI states no FX/settlement-currency feasibility is verified. |
| Check intermediary bank restrictions. | **PASS** | Endpoints never intermediaries. |
| Prevent circular routes and duplicated nodes. | **PASS** | Simple paths only; 0 cycles. |
| Verify maximum route length. | **PASS** | 1–3 hops enforced and validated. |
| Verify transaction amount constraints. | **PASS** | 100–250,000 input; rejected values keep last valid amount. |
| Verify liquidity constraints. | **PASS** | 0 over-limit recommendations; Resilience can simulate holds. |
| Verify settlement-window constraints. | **PASS** | Five hand-computed window cases match. |
| Verify transaction fee aggregation. | **PASS** | Sum of edge fees × fee multiplier. |
| Verify payment duration calculations. | **PASS** | Base minutes summed; ML prediction and Monte Carlo separate. |
| Verify delay probability interpretation. | **PASS** | Calibrated P(duration > 180 min) on synthetic data. |
| Verify multi-objective scoring. | **PASS** | Weighted normalised sum; ordering verified. |
| Verify Pareto-optimal route calculations. | **PASS** | Brute-force dominance matches flags. |
| Verify that changing speed, cost and reliability priorities affects recommendations appropriately. | **PASS** | Single-objective weights pick the minimum of that objective; browser shows recommendation changes. |
| Verify that recommended and alternative routes use equivalent comparison conditions. | **PASS** | Same amount, time, message and scenario for every candidate. |
| Check the worst-route versus recommended-route comparison for misleading selection. | **FIXED** | F01. |
| Verify backup routes and their shared dependencies. | **PASS** | No shared intermediary in any backup. |
| Verify explanations for rejected routes. | **PASS** | Liquidity rejection expander lists route and limit. |
| Test disconnected networks and unavailable banks. | **PASS** | Outages and multi-hub cascades tested; empty states explain. |
| Test situations where no eligible route exists. | **PASS** | 1,096 empty results all genuinely infeasible. |
| Ensure the system never recommends an invalid route simply to produce an output. | **PASS** | Empty ranking returned instead. |
## 6. Financial Network & Resilience Simulation

| Item | Status | Evidence |
|---|---|---|
| Verify the geographical banking network. | **PASS** | 12 fictional banks + 4 hubs at market coordinates. |
| Verify network nodes and edges. | **PASS** | 16 nodes, 92 directed edges. |
| Verify hub importance calculations. | **PASS** | Route-aware centrality: US-H 55%, HK-H 29%, SG-H 24%, GB-H 8%. |
| Verify routing-aware centrality metrics. | **PASS** | Uses eligible routes only. |
| Verify network bottleneck detection. | **PASS** | Bottlenecks tab renders; traffic assignment reviewed. |
| Verify outage impact calculations. | **PASS** | Single-node removal diversity loss; 0 topological single points of failure. |
| Verify bank outage simulation. | **PASS** | Outage removes node in scenarios. |
| Verify transaction congestion simulation. | **PASS** | Median rises with load (0.5→2.5). |
| Verify fee multiplier simulation. | **PASS** | Stress fee rises; out-of-range warning. |
| Verify cascading failure simulation. | **PASS** | α 0/1/3 → 88.8%/17.4%/0% unserved. |
| Verify Monte Carlo simulation methodology. | **PASS** | Components additive and non-negative; M/M/1 mixture. |
| Verify Monte Carlo random seed reproducibility. | **PASS** | Same seed identical. |
| Verify arrival-time distributions. | **PASS** | ECDF and P50 ≤ P90 ≤ P99. |
| Check assumptions about independent and correlated disruptions. | **PARTIAL** | Link exceptions independent; cascades model overload correlation only (L04). |
| Verify liquidity limit calculations. | **PASS** | path_amount_limit matches liquidity_issues for every path. |
| Verify operating and settlement windows. | **PASS** | Window tests. |
| Check time zones and daylight saving time. | **PARTIAL** | Fixed standard offsets; DST not modelled and disclosed (L04). |
| Check weekend and overnight operating-window behavior. | **PASS** | Friday→Monday 56 h, overnight hub cases correct. |
| Verify backup-route recommendations during disruptions. | **PASS** | Backups computed on stressed rankings. |
| Verify baseline versus stressed scenario comparisons. | **PASS** | Scenario metrics and case brief compare both. |
| Ensure all scenario assumptions and limitations are clearly disclosed. | **PASS** | Assumption expanders and captions. |
| Ensure simplified financial simulations are not presented as actual bank behavior. | **PASS** | Labels on every page. |
## 7. ISO 20022 Message Intelligence

| Item | Status | Evidence |
|---|---|---|
| Verify pacs.008.001.08 schema provenance. | **PASS** | schemas/iso20022/SOURCE.md. |
| Verify the bundled schema checksum. | **PASS** | SHA-256 pinned and tested. |
| Verify schema redistribution rights before public release. | **PARTIAL** | ISO terms documented by Codex; author to confirm before public release. |
| Verify XML namespace handling. | **PASS** | Wrong namespace blocked. |
| Verify required fields. | **PASS** | Missing EndToEndId blocked (FF01). |
| Verify transaction references. | **PASS** | Reference rules tested. |
| Verify currency and amount validation. | **PASS** | Zero, negative, 17 digits, 6 dp, lowercase and unsupported currency blocked. |
| Verify XML schema validation. | **PASS** | lxml XSD; invalid always Blocked. |
| Verify additional business-rule validation. | **PASS** | NbOfTxs mismatch, weekend date, missing debtor name. |
| Ensure XSD errors are distinguished from business-rule errors. | **PASS** | Separate layers in results and briefs. |
| Verify all 11 example payment messages. | **PASS** | All 11 give expected status in AppTest and browser. |
| Test valid and invalid XML files. | **PASS** | Valid Pass; invalid Blocked. |
| Test malformed XML files. | **PASS** | Blocked. |
| Test missing mandatory fields. | **PASS** | Blocked. |
| Test invalid transaction amounts. | **PASS** | Blocked (AM12). |
| Test unsupported currencies. | **PASS** | Blocked (AM03). |
| Test oversized XML files. | **PASS** | >100 KB blocked; upload capped at 1 MB. |
| Verify protection against XML external entity attacks. | **PASS** | DTD/entities refused; uploaded XXE blocked in browser. |
| Verify error classifications and reason codes. | **PASS** | FF01/AM12/AM03/RC01/DT01 as expected; labelled indicative. |
| Verify predicted delay-impact calculations. | **PASS** | Same path, clean vs defective message (+49 min MY→DE). |
| Verify generated investigation briefs. | **FIXED** | Downloads verified; Markdown escaping added (F04). |
| Check that error explanations are clear and actionable. | **PASS** | Findings name field and reason. |
| Ensure the application does not claim full ISO 20022 or SWIFT CBPR+ compliance solely from XSD validation. | **PASS** | 'Passing both ≠ ISO 20022 compliance' shown. |
## 8. Research & External Benchmark Verification

| Item | Status | Evidence |
|---|---|---|
| Verify all World Bank data sources. | **PASS** | All 29 corridor pages fetched 10 Dec; RPW home page. |
| Verify the benchmark publication date and reference period. | **PASS** | Q3 2025 round; collection dates match for all 29. |
| Verify the 29 reported benchmark corridors. | **PASS** | USD 200 and USD 500 values match for 29/29 (rpw_live_check in evidence). |
| Verify the reported mean cost of 5.55%. | **PASS** | 5.5452%. |
| Verify the reported percentage of corridors above 3% and 5%. | **PASS** | 89.7% and 41.4%. |
| Verify benchmark calculations and currency units. | **PASS** | Percent of amount sent; local-currency amounts per row. |
| Check for missing or outdated citations. | **FIXED** | SOURCES.md updated with 10 Dec verification; RPW home 6.36% (updated 18 Aug 2025). |
| Ensure World Bank attribution appears wherever its data is displayed. | **FIXED** | F06; Executive caption and brief already attributed. |
| Verify G20 cross-border payment targets against authoritative sources. | **PASS** | FSB targets (75% within 1 h; ≤1% / 3%; ≤3% / 5%). |
| Verify the intended scope of each G20 target. | **PASS** | Retail vs remittance segments and deadlines match FSB/BIS Bulletin 119. |
| Verify ASEAN fast-payment system information. | **PARTIAL** | Nexus membership verified; launch years from widely documented facts, rows marked 'verify' rely on secondary sources. |
| Verify Project Nexus descriptions and timeline. | **PASS** | NGP 2025, Bank Indonesia Feb 2026, PayNet–NETS Feb 2026, 2027 target. |
| Verify the Nexus what-if simulation assumptions. | **PASS** | Conceptual 24/7 overlay labelled as assumption. |
| Clearly distinguish historical observations, official targets and hypothetical simulations. | **PASS** | Research page banner, legend and captions. |
| Ensure consumer remittance costs are not misleadingly compared with wholesale banking transaction fees. | **PARTIAL** | Shown side by side with explicit caveats (no FX margin, different products); comparison retained as context. |
| Ensure all external datasets and assets have appropriate usage rights. | **PASS** | RPW CC BY 4.0, Natural Earth/topojson MIT, Inter OFL-1.1. |
| Update SOURCES.md and research documentation. | **FIXED** | Updated 10 Dec. |
## 9. Dashboard Page-by-Page Review

### Page 1 — Overview

| Item | Status | Evidence |
|---|---|---|
| KPI cards display correct values. | **PASS** | RM 101.76M, 33.5%, 207 min, 12·12, 468 recomputed. |
| Sparklines display correct trends. | **PARTIAL** | Built from daily series; not independently recomputed point by point. |
| Animated geographical map works. | **FIXED** | st.iframe migration (R01); canvases drawn in browser. |
| Payment corridor connections are accurate within the simulated network. | **PASS** | Top 70 corridors from data on graph coordinates. |
| Sankey diagram correctly represents transaction flows. | **PARTIAL** | Source → first hub → destination reviewed in code; rendered; totals not recomputed. |
| Duration histogram is correct. | **PARTIAL** | Rendered from duration_minutes; not recomputed bin by bin. |
| Risky corridor rankings are accurate. | **PASS** | TH→DE 94.7%, TH→IN 93.4%, ID→IN 93.1% recomputed (≥20 transfers). |
| Transaction search and filters work. | **PASS** | Search by ID, status filter and date range in browser. |
| CSV download works. | **PASS** | Full (12,000 rows) and filtered (1 row) downloads verified. |
| Dashboard is not overcrowded. | **PARTIAL** | Reviewed screenshots; dense but hierarchical. |
### Page 2 — Executive Summary

| Item | Status | Evidence |
|---|---|---|
| All KPIs are correctly calculated. | **PASS** | Executive KPIs from recomputed facts. |
| G20 comparisons use appropriate metrics. | **PASS** | Denominator caveat; non-comparable markers omitted. |
| All seven computed insights reflect the current data. | **FIXED** | Insight 4 now uses the worst cascade (F02); insight 1 reads the CSV (F08). |
| Risk register is accurate. | **FIXED** | Cascade row corrected (F02). |
| Executive brief download works. | **PASS** | Downloaded; contains worst single-hub row. |
| Recommendations are actionable and supported by calculations. | **PASS** | Each mitigation tied to computed evidence. |
### Page 3 — Route Optimizer

| Item | Status | Evidence |
|---|---|---|
| All transaction inputs work. | **PASS** | Market, amount, date, hour, minute, message in browser/AppTest. |
| Priority sliders work. | **PASS** | Keyboard-driven; all-zero error shown. |
| Route recommendation updates correctly. | **PASS** | Changes with priorities and amount. |
| Worst and recommended route diagrams work. | **FIXED** | Now next-best vs recommended (F01). |
| Animated route visualization works. | **PASS** | Live map route mode renders. |
| Prediction intervals display correctly. | **PASS** | 87–162 min shown. |
| Calibrated delay risk displays correctly. | **FIXED** | Same-base raw value (F03). |
| Unusual-input warning works. | **PASS** | Shown at RM 200,000. |
| Trade-off chart works. | **PASS** | Rendered; zoom/drag OK. |
| Uncertainty chart works. | **PASS** | Rendered. |
| Rejected-route explanations work. | **PASS** | Expander at high amounts. |
| Backup route displays correctly. | **PASS** | Node-disjoint backup. |
| Settlement-window check works. | **PASS** | Tab renders timeline. |
| SHAP explanation corresponds to the selected route. | **PASS** | TreeSHAP for recommended route. |
### Page 4 — Network Intelligence

| Item | Status | Evidence |
|---|---|---|
| Network KPIs are correct. | **PASS** | 16 / 92 / 7.7 (4–10) / 0 recomputed. |
| Geographical link map works. | **PASS** | Rendered. |
| Hub importance rankings are correct. | **PASS** | Recomputed. |
| Outage impact calculations are correct. | **PASS** | Reviewed and rendered. |
| Bank and corridor filters work. | **N/A** | Page has no such filters; corridor comes from the shared case (L03). |
### Page 5 — Scenario Lab

| Item | Status | Evidence |
|---|---|---|
| Baseline scenario works. | **PASS** | Rendered. |
| Hub outage controls work. | **PASS** | SG-H outage carried to Resilience. |
| Traffic load controls work. | **PASS** | Load to 2.5 changes stress ETA. |
| Fee multiplier controls work. | **PASS** | Fee rises; warning. |
| Stress comparisons are accurate. | **PASS** | Deltas against baseline. |
| Out-of-range warnings work. | **PASS** | Extrapolation warning at fee multiplier 2.0. |
| Scenario results update without stale values. | **PASS** | Recomputed every rerun; shared stress state. |
### Page 6 — Resilience Lab

| Item | Status | Evidence |
|---|---|---|
| Monte Carlo arrival-time simulations work. | **PASS** | 6.3 h Tuesday 02:00. |
| Top-three-route comparison works. | **PASS** | Top three plus backup. |
| Cascade simulator works. | **PASS** | Tab rendered. |
| Bottleneck map works. | **PASS** | Tab rendered. |
| Operating-window heatmap works. | **PASS** | Settlement constraints tab rendered. |
| Liquidity constraints work. | **FIXED** | Held-route toggle and empty-state help (R04). |
| Simulation results are reproducible and clearly explained. | **PASS** | Seeded; assumptions expander. |
### Page 7 — Message Intelligence

| Item | Status | Evidence |
|---|---|---|
| XML input and file upload work. | **PASS** | Paste and upload tested. |
| All example messages load correctly. | **PASS** | 11/11. |
| Schema validation works. | **PASS** | Yes. |
| Business-rule validation works. | **PASS** | Yes. |
| Error classifications display correctly. | **PASS** | Yes. |
| Reason codes are accurate. | **PASS** | Indicative mapping as labelled. |
| Delay-impact predictions work. | **PASS** | Yes. |
| All three anomaly detectors work. | **PASS** | Yes. |
| Investigation brief download works. | **PASS** | Both briefs downloaded. |
### Page 8 — Research & Benchmarks

| Item | Status | Evidence |
|---|---|---|
| World Bank benchmark charts work. | **FIXED** | Label overlap fixed (F09). |
| Benchmark source attribution is visible. | **FIXED** | F06. |
| G20 target charts work. | **FIXED** | Data-driven (F08). |
| ASEAN payment system information is accurate. | **PARTIAL** | See section 8. |
| Project Nexus timeline is accurate. | **PASS** | Verified. |
| Nexus what-if simulation works. | **PASS** | Tab rendered. |
| Real-world data is clearly separated from simulated data. | **PASS** | Yes. |
### Page 9 — Model Evaluation

| Item | Status | Evidence |
|---|---|---|
| Holdout evaluation metrics are correct. | **PASS** | Recomputed. |
| Baseline comparisons are correct. | **PASS** | Yes. |
| Calibration chart works. | **PASS** | Same-base reliability. |
| Prediction interval coverage is correct. | **PASS** | 79.96%. |
| Model comparison button works. | **PASS** | Ran in browser (9 s cold). |
| Rolling validation button works. | **PASS** | Ran in browser (6.4 s cold). |
| Multi-seed results are reproducible. | **PASS** | Recorded table matches CLI. |
| Expensive computations have appropriate loading states. | **PASS** | Spinners on cached computations. |
## 10. Cross-Page Integration

| Item | Status | Evidence |
|---|---|---|
| Verify consistent terminology across all nine pages. | **FIXED** | 'average precision', 'next-best', readable message conditions. |
| Verify consistent fee, time and currency units. | **PASS** | MYR-equivalent and minutes/hours throughout. |
| Verify consistent model predictions. | **PASS** | Same bundle; 115 min on Route, Message, Executive. |
| Verify consistent network assumptions. | **PASS** | One graph and liquidity policy everywhere. |
| Verify consistent KPI calculations. | **PASS** | Recomputed. |
| Verify Streamlit session state behavior. | **PASS** | test_workflow + journey test. |
| Verify that changing input parameters updates dependent outputs. | **PASS** | Yes. |
| Ensure selected corridors or transactions can carry across relevant pages where appropriate. | **PASS** | Investigate → case banner identical on 6 pages. |
| Check for stale cached data. | **PASS** | XML fingerprint invalidation; caches keyed by size and seed. |
| Check whether different pages unnecessarily retrain the same models. | **PASS** | cache_resource bundle shared. |
| Remove repeated information without removing meaningful functionality. | **FIXED** | Single-route duplicate diagram removed (part of F01). |
| Ensure the application feels like one integrated FinTech platform rather than nine disconnected demonstrations. | **PASS** | Shared case, banner and continue-investigation navigation. |
## 11. UI/UX & Visual Design

| Item | Status | Evidence |
|---|---|---|
| Review the overall dark navy and violet theme. | **PASS** | Consistent palette. |
| Verify consistent color usage across pages. | **PASS** | ui_theme palette. |
| Verify font size, weight and hierarchy. | **FIXED** | Executive brief headings demoted (F10); bundled font (F07). |
| Verify appropriate spacing and alignment. | **PASS** | Screenshots reviewed. |
| Verify readable chart labels and legends. | **FIXED** | F09. |
| Verify sufficient text and background contrast. | **PASS** | Text ≥ 5.67:1 on panels. |
| Check for overcrowded dashboard sections. | **PARTIAL** | Dense pages; long explanations in expanders. |
| Remove redundant KPI cards and repeated charts. | **FIXED** | Duplicate route diagram removed. |
| Prioritize primary information over supplementary information. | **PASS** | Headline cards first; detail in tabs/expanders. |
| Move lengthy technical explanations into expandable sections where appropriate. | **PASS** | Assumptions and data tables in expanders. |
| Check sidebar navigation. | **PASS** | All nine items. |
| Check hover effects and tooltips. | **PARTIAL** | Plotly hover not confirmed by automation (L07). |
| Check visual consistency of buttons and input fields. | **PASS** | Theme-consistent. |
| Check map usability and animation smoothness. | **PARTIAL** | Canvas animation renders; smoothness not measured. |
| Check empty states. | **FIXED** | No-route help (R04); single-route note. |
| Check loading states. | **PASS** | Spinners. |
| Check error states. | **PASS** | All-zero weights, rejected amounts, blocked XML. |
| Check desktop responsiveness. | **PASS** | 1440 px. |
| Check tablet responsiveness. | **PASS** | 820 px, no horizontal overflow. |
| Check mobile responsiveness. | **FIXED** | 390 px; toolbar overlap fixed (F11). |
| Check keyboard accessibility. | **PARTIAL** | Tab order and slider keys work; no full audit. |
| Check color-blind accessibility. | **PARTIAL** | Dashes, labels and text accompany colour; no simulation tool used. |
| Ensure critical information is not communicated through color alone. | **PASS** | Status words, chips and legends. |
| Ensure the application looks polished enough for a professional Data Science portfolio. | **PASS** | Final screenshots in docs/screenshots. |
## 12. Real Browser End-to-End Testing

| Item | Status | Evidence |
|---|---|---|
| Launch the application in an actual browser. | **PASS** | Headless Chromium (Playwright). |
| Visit all nine dashboard pages. | **PASS** | Yes, twice. |
| Check browser console errors. | **PASS** | 0. |
| Check network request failures. | **FIXED** | Google Fonts failures removed (F07); final run 0. |
| Test every navigation item. | **PASS** | Yes. |
| Test every button. | **PARTIAL** | All primary buttons and downloads; not every expander toggle. |
| Test every slider. | **PARTIAL** | Priority, hour, fee and load sliders; others via AppTest. |
| Test dropdown menus. | **PASS** | Status, examples, detector, outage. |
| Test search and filter functions. | **PASS** | Yes. |
| Test Plotly play and pause controls. | **PASS** | Play control clicked without errors. |
| Test interactive maps. | **PARTIAL** | Rendered and zoom-dragged; hover unconfirmed. |
| Test chart zoom and hover functions. | **PARTIAL** | Zoom OK; hover unconfirmed (L07). |
| Test file uploads. | **PASS** | XXE upload blocked. |
| Test CSV downloads. | **PASS** | Yes. |
| Test investigation report downloads. | **PASS** | Message and transaction briefs. |
| Test executive brief downloads. | **PASS** | Executive brief and case brief. |
| Test model comparison execution. | **PASS** | Yes. |
| Test rolling validation execution. | **PASS** | Yes. |
| Test repeated navigation between pages. | **PASS** | Cached switches 0.75–1.01 s. |
| Test page refresh behavior. | **PASS** | Reload returns to Overview without errors (state resets by design). |
| Test invalid and extreme user inputs. | **PASS** | RM 99 rejected, RM 250,000, all-zero weights, fee 2.0, load 2.5. |
| Capture screenshots of all nine pages. | **PASS** | docs/screenshots/. |
| Use Playwright or another browser-testing framework where available. | **PASS** | scripts/qa/e2e_browser*.py. |
| Document any interactions that could not be verified. | **PASS** | BROWSER_TEST_REPORT.md. |
## 13. Performance Optimization

| Item | Status | Evidence |
|---|---|---|
| Measure initial application loading time. | **PASS** | 13.7 s cold (12,000 rows). |
| Measure page switching time. | **PASS** | 0.75–4.3 s first visit; ~0.8 s cached. |
| Measure ML training time. | **PASS** | 8.2 s (12k), 10.7 s (25k). |
| Measure model inference time. | **PASS** | 75–93 ms. |
| Measure route optimization time. | **PASS** | 79–114 ms for 9 paths. |
| Measure simulation execution time. | **PASS** | 4–5 ms per 10,000 runs per route. |
| Check excessive memory usage. | **PASS** | Peak 309 MB; server 340 MB. |
| Check unnecessary dataset copies. | **PARTIAL** | Code review; no profiler. |
| Check repeated model training. | **PASS** | Cached per size and seed. |
| Check inefficient loops. | **PARTIAL** | Generator is a Python loop (0.8 s for 12k); acceptable. |
| Check unnecessary chart rendering. | **PARTIAL** | Charts render per rerun; acceptable at measured times. |
| Verify Streamlit caching. | **PASS** | cache_resource/cache_data used. |
| Verify lazy loading where appropriate. | **PASS** | SHAP, comparison and rolling run on button press. |
| Check performance with larger datasets. | **PASS** | 25,000-row option measured. |
| Ensure computationally expensive tasks have reasonable input limits. | **PASS** | ≤25,000 rows, ≤10,000 runs, 100 KB XML. |
| Ensure animations do not significantly degrade usability. | **PARTIAL** | Respects reduced motion; not measured. |
## 14. Security & Privacy

| Item | Status | Evidence |
|---|---|---|
| Check for exposed API keys and credentials. | **PASS** | Pattern scan clean; no keys required. |
| Check for sensitive files tracked by Git. | **N/A** | No git repository. |
| Check .gitignore completeness. | **PASS** | .venv, outputs, .env, secrets.toml, caches, backups. |
| Check unsafe file upload handling. | **PASS** | XML only, 1 MB transport, 100 KB parse, safe parser. |
| Check XML parser security. | **PASS** | defusedxml + lxml hardened. |
| Check unsafe HTML rendering. | **FIXED** | Escaping verified; Markdown injection fixed (F04); map text escaped (R06). |
| Check untrusted input handling. | **PASS** | Widgets bounded; XML validated. |
| Check dependency vulnerabilities using available tools. | **PASS** | pip-audit: no known vulnerabilities. |
| Check resource-exhaustion risks. | **PASS** | Input caps; deep XML refused. |
| Check licence and attribution requirements. | **FIXED** | RPW attribution visible; Inter OFL included. |
| Ensure restricted datasets are not committed. | **PASS** | None present. |
| Ensure the project does not expose or transmit confidential banking information. | **FIXED** | No outbound requests after F07. |
| Ensure the application is explicitly identified as a research prototype. | **PASS** | Header, sidebar and footer. |
## 15. Testing, Installation & Deployment

### Automated Testing

| Item | Status | Evidence |
|---|---|---|
| Reproduce the previously reported 59 passing tests. | **PASS** | Original test files included in the 119 passing. |
| Run all additional tests created by Codex. | **PASS** | test_audit.py, test_workflow.py pass. |
| Check for tests that were skipped or disabled. | **PASS** | 0 skipped; no skip/xfail markers. |
| Review whether existing tests meaningfully verify behavior. | **PASS** | Reviewed; added invariant-level tests. |
| Add regression tests for newly discovered bugs. | **PASS** | tests/test_final_qa.py (28 tests). |
| Test financial edge cases. | **PASS** | Liquidity boundaries, 250,000, outages. |
| Test ML edge cases. | **PASS** | Raw/calibrated base, OOD, small data. |
| Test invalid XML and security cases. | **PASS** | 7 hostile inputs parametrised. |
| Run syntax compilation checks. | **PASS** | compileall app.py flowbridge tests scripts. |
| Record actual test counts, failures, warnings and execution time. | **PASS** | TEST_REPORT.md: 119 passed, 0 failed, 0 skipped, 92 s. |
### Windows Compatibility

| Item | Status | Evidence |
|---|---|---|
| Verify run.bat. | **PARTIAL** | Logic reviewed; not executed after final fixes (no Windows shell in this session). |
| Verify Python 3.13 compatibility. | **PARTIAL** | Linux 3.13.18 passes; Windows 3.13.9 verified by Codex before the final fixes. |
| Verify installation of XGBoost. | **PARTIAL** | Linux 3.11/3.12/3.13; Windows by Codex earlier. |
| Verify installation of LightGBM. | **PARTIAL** | Same. |
| Verify installation of lxml. | **PARTIAL** | Same. |
| Verify installation of SHAP. | **PARTIAL** | Same. |
| Verify all remaining dependencies. | **PARTIAL** | Same. |
| Test installation using an isolated virtual environment. | **PASS** | Fresh 3.11 and 3.12 venvs. |
| Verify that a clean installation can launch the application. | **PASS** | 3.12 lock venv: health 200, static map and font 200. |
| Do not delete the existing virtual environment without permission. | **PASS** | Not touched. |
### GitHub Actions

| Item | Status | Evidence |
|---|---|---|
| Verify .github/workflows/ci.yml exists. | **PASS** | Exists. |
| Verify dependency installation steps. | **PASS** | Simulated on Linux 3.11. |
| Verify automated test steps. | **PASS** | Simulated. |
| Verify application smoke tests. | **PASS** | smoke.py passes on 3.11/3.13. |
| Verify Windows and Linux configurations where supported. | **PARTIAL** | Linux legs simulated; Windows legs not run. |
| Do not claim CI has passed unless it actually executed successfully. | **PASS** | Docs and deck say CI has not run. |
### Docker

| Item | Status | Evidence |
|---|---|---|
| Verify Dockerfile. | **PASS** | Reviewed; installs lock. |
| Verify .dockerignore. | **PASS** | Excludes envs, outputs, video, backups. |
| Build the Docker image if Docker is available. | **BLOCKED** | Daemon started; Docker Hub pull refused by sandbox network. |
| Run the Docker container. | **BLOCKED** | Same. |
| Verify application startup. | **PARTIAL** | Dockerfile steps reproduced in a 3.12 venv. |
| Verify browser accessibility. | **PARTIAL** | Same, in browser outside a container. |
| Verify application health and dependency installation. | **PARTIAL** | /_stcore/health 200 in the 3.12 venv. |
### Public Deployment

| Item | Status | Evidence |
|---|---|---|
| Verify deployment configuration. | **PASS** | config.toml, static serving, toolbar. |
| Verify dependency compatibility with the hosting environment. | **PARTIAL** | Linux 3.11–3.13 verified; host not chosen. |
| Verify static asset paths. | **PASS** | Relative URLs work; 200s. |
| Verify offline fallback behavior where applicable. | **FIXED** | Bundled font and map; no external requests. |
| Verify resource requirements. | **PASS** | ≈340 MB RSS, ~14 s cold start. |
| Verify public-facing documentation. | **PASS** | README/DEPLOYMENT updated. |
| Identify unresolved licensing or security blockers. | **USER ACTION** | Choose a project licence; confirm schema redistribution. |
| Do not publish publicly or push to GitHub without my permission. | **PASS** | Nothing published or pushed. |
## 16. Documentation & Hackathon Submission

| Item | Status | Evidence |
|---|---|---|
| Update README.md. | **FIXED** | Updated. |
| Update AGENTS.md. | **FIXED** | Updated. |
| Update DATA_DICTIONARY.md. | **FIXED** | Updated. |
| Update ROADMAP.md. | **FIXED** | Updated. |
| Update TEST_REPORT.md. | **FIXED** | Updated. |
| Update DEPLOYMENT.md. | **FIXED** | Updated. |
| Update DEMO_SCRIPT.md. | **FIXED** | Updated (cascade line, comparison wording). |
| Review Codex's independent audit reports. | **PASS** | Reviewed; figures regenerated. |
| Synchronize documented model metrics with reproduced results. | **PASS** | All docs match regenerated JSON. |
| Verify all installation commands. | **PARTIAL** | Linux equivalents run; PowerShell commands not executed. |
| Verify all documentation links. | **PASS** | All relative links resolve (video exists on laptop). |
| Verify architecture diagrams. | **PARTIAL** | Deck slide 7 reviewed visually; matches modules. |
| Verify research citations. | **PASS** | FSB, FXC, World Bank, NGP, BI verified. |
| Verify third-party asset licences. | **PASS** | topojson MIT, Inter OFL, RPW CC BY 4.0. |
| Review the 16-slide presentation if available. | **FIXED** | Reviewed and updated (Claude Slides artifact). |
| Review slides 5, 6, 10 and 16 specifically. | **FIXED** | 5 screenshot updated; 6 next-best wording + screenshot; 10 verified; 16 placeholders remain. |
| Check missing screenshots and fonts. | **PASS** | All four screenshots replaced; fonts load in published deck. |
| Identify unresolved name and GitHub placeholders. | **USER ACTION** | Slide 16: [Your name], [GitHub or portfolio link]. |
| Review the demo video. | **USER ACTION** | Paused at user request; predates fixes. |
| Check the missing voice-over. | **USER ACTION** | No audio; narration script in DEMO_SCRIPT.md. |
| Ensure the demo matches the latest application. | **USER ACTION** | Re-record required. |
| Ensure the project description accurately represents implemented functionality. | **FIXED** | Deck slide 15 corrected (F05). |
| Clearly disclose synthetic data and research limitations. | **PASS** | App, README, MODEL_CARD, deck. |
| Ensure no exaggerated accuracy, financial impact or banking integration claims appear in submission materials. | **FIXED** | F01, F02, F05 corrected. |
