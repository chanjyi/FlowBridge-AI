# Verified bug fixes — 9 December 2026

| ID / priority | Root cause and affected files | Correction and regression evidence |
|---|---|---|
| B01 High | `network.py`: path search assumed endpoints existed and excluded endpoint nodes by role rather than positively requiring correspondents | Missing endpoints return empty; only correspondent intermediates; max-hop guard. `test_audit.py` removed-endpoint/gateway cases |
| B02 High | `optimizer.py`, `data.py`: recommendations ignored displayed liquidity; paths and timestamps insufficiently checked | Enforce fictional liquidity on ranked routes/message impact; validate directed simple paths and finite request values; explicit rejection metadata and empty states |
| B03 High | `messages.py`: schema errors downgraded; lxml depth exception not handled; cached schema could outlive changes | All schema-invalid outcomes Blocked; safe parsing throughout; hash checked against current bytes; missing schema yields Review; malformed dates/deep XML/missing fields covered |
| B04 High | `settlement.py`, `resilience.py`: source opening wait absent, overnight sessions treated as same-day intervals | Source bank wait added; previous-day overnight session allowed; weekday applies to opening day; directed-path validation and timing tests |
| B05 High | `resilience.py`: exponential queue wait assigned to every arrival | M/M/1 mixture: probability 1−rho of zero wait, otherwise exponential with mean service/(1−rho); seeded distribution and input checks |
| B06 Medium | `resilience.py`: zero rounds failed and final load stale after last new failure | Validate rounds/demand/assumptions; recompute final state; expose convergence; cascade boundary tests |
| B07 Medium | `model.py`: interpolated quantile of an already corrected probability selected wrong rank | Use exact finite-sample kth residual order statistic; guards for split/calibration timestamps and classes |
| B08 Medium | `model.py`, evaluation/common views: raw full-train RF compared to calibrated fit-window RF | Retain both records; before/after plots and ECE now use the same fit-window base model |
| B09 High | `views/workflow.py`, common, overview, app: page widget cleanup destroyed case context | Persistent case, priorities and stress outside widget keys; transaction selection → Network; case-aware Executive export; preserve initiation minutes instead of truncating selected records; `test_workflow.py` navigation checks |
| B10 Medium | messages view: output stored independently of edited XML; settlement EUR treated as MYR | Fingerprint invalidates stale analysis; separate MYR illustration field; browser and AppTest negative-amount/edit checks |
| B11 Medium | resilience view: ranking ignored simulation load; backup not guaranteed among top three | Rank with selected load/outage/priorities; simulate available intermediary-disjoint backup; carry scenario defaults |
| B12 High | `research.py`: USD 500 benchmark selected USD 200 column; target views implied equivalent measures | Correct amount column; unsupported amount guard; remove invalid target markers; denominator and currency caveats in research/executive |
| B13 Medium | `anomaly.py`, messages view: only easy extremes tested; “budget” treated as fixed test count | Add contextual and temporal suites with train-only reference statistics; report actual flag rate and AP definition; retain original extremes as labelled historical test |
| B14 Medium | `run.bat`, CI, scripts: interpreter assumptions and unverified startup | Supported interpreter checks/override, preserve existing venv, explicit failure, localhost default; CI Windows/Linux configuration and health/static smoke script |
| B15 Low | `test_phases.py`: exact float equality sensitive to reduction order | Tight absolute tolerances (1e-10 MAE, 1e-12 AP), preserving row-order-independence assertion |
| B16 Low | `workflow.py`: pandas timedelta construction warned with NumPy 2.5 | Build initiation timestamp using Python datetime; final suite rerun |

`tests/test_audit.py` adds 20 core regression cases and `tests/test_workflow.py` adds four session tests. Existing tests were retained. Pre-fix probes are saved in `audit_baseline_probes.json`; not every failure count from an exploratory test run is evidence of a separate product bug.

The historical extreme-anomaly injection was preserved for comparability. The generator was later aligned with optimizer liquidity eligibility (R03 below).

# Review fixes — 10 December 2026

| ID / priority | Root cause and affected files | Correction and regression evidence |
|---|---|---|
| R01 Medium | `views/common.py`: the animated map used `st.components.v1.html`, which Streamlit 1.68 reports as deprecated with removal announced after 2026-06-01, while `requirements.txt` accepts any Streamlit 1.x | Render with `st.iframe`, falling back to the old call only on releases without it; `test_live_map_uses_iframe` |
| R02 Medium | `Dockerfile`: installed the newest versions `requirements.txt` allows, so an image could differ from the tested environment | Image installs `requirements-audit-lock.txt`; the lock was dry-run resolved on Linux CPython 3.12 (image itself not built) |
| R03 Medium | `data.py`: generator sampled routes without the liquidity limits the optimizer enforces; 44 of 12,000 seed-42 records (0.4%) used routes the optimizer rejects | Generator keeps the sampled route when it carries the amount, otherwise picks a carrying route deterministically, capping the amount at the corridor's largest carrying limit when none can (19 records). No extra random draws, so the other 11,956 records are unchanged. `settlement.path_amount_limit` / `corridor_amount_limit`; `test_generator_respects_liquidity_limits`, `test_path_limit_matches_liquidity_issues`. All recorded metrics regenerated |
| R04 Medium | Route optimizer, Scenario lab, Resilience lab: an amount above every route's limit (e.g. RM 250,000 MY → DE) ended in a bare "No eligible route"; the Resilience liquidity-hold card could never show a hold | Empty states name the corridor's largest supported amount with a one-click button; Resilience lab can include over-limit routes to simulate the 60–240 min hold; Executive brief states the limit. `test_route_offers_largest_supported_amount`, `test_resilience_can_simulate_held_routes` |
| R05 Low | `views/workflow.py`: case banner showed the raw code `none` | Readable labels (clean message / format issue / missing reference); `test_banner_uses_readable_message_condition` |
| R06 Low | `live_map.py`: title/caption interpolated into HTML unescaped (code constants only, but now embedded via `st.iframe`) | HTML-escape text and escape `</` in embedded JSON; `test_live_map_escapes_text` |
