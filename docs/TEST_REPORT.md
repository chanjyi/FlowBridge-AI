# Independent verification report

Checks executed on 9 December 2026; handover completed 10 December 2026, Asia/Singapore. This supersedes the earlier unverified execution narrative in this file. The original version is retained in the pre-apply backup.

## Automated checks

| Check | Actual result |
|---|---|
| Original full suite | 58 passed, 1 failed in 400.35 s; exact float equality differed by about 5e-15 |
| Corrected full suite | **83 passed**, no warnings, 295.04 s |
| Final UI/research follow-up after minute preservation and wording fixes | **27 passed**, no warnings, 254.43 s |
| Compile | `python -m compileall -q app.py flowbridge tests scripts` passed |
| Original CLI | 12,000 rows, seed 42, `--advanced`: completed; comparison/rolling/multi-seed evidence saved |
| Final CLI | 12,000 rows, seed 42: completed; `demo_evaluation.json` regenerated |
| Independent experiments | Three seeds × three development folds; original and shifted holdouts; 27 detector/suite/seed combinations completed |
| Loopback smoke | Health `ok`, bundled map HTTP 200; script terminates its own child |
| Fresh Windows environment | Launcher created `.venv` using explicit Anaconda CPython 3.13.9; dependencies completed with cached uv; launcher's pip check and full app startup passed on port 8504 |
| Fresh-environment CLI | 600 rows / seed 42 / 8 trees completed, confirming data/model imports and execution |
| Browser | All nine pages opened; shared case/outage/message/anomaly interactions; CSV saved and verified; see browser report |
| Download content | 12,000 rows, 2,424,295 bytes, transaction ID set matches the final generated dataset |
| Package audit | pip-audit: 54 pinned dependencies, zero known vulnerabilities, zero skipped packages at scan time |
| Source-pattern scan | No matching private-key/cloud-token/hardcoded-secret patterns; limited scope, no Git history present |

Machine-readable evidence: `audit_tests.xml`, `audit_ui_tests.xml`, `audit_baseline_tests.xml`, `audit_environment.json`, `demo_evaluation.json`, `advanced_evaluation.json`, `independent_validation.json`, `dependency_audit.json`, `security_review.json`.

## Environment and actual commands

Windows, CPython 3.13.9, isolated virtual environment; `OMP_NUM_THREADS=2`, `OPENBLAS_NUM_THREADS=2`. Exact package versions: `../requirements-audit-lock.txt`. The ordinary system `python` was MSYS 3.14 without pip; it was not used for the audited application.

```powershell
.\.venv\Scripts\python.exe -m pytest -q --junitxml=outputs/final-tests.xml
.\.venv\Scripts\python.exe -m pytest -q tests/test_app.py tests/test_workflow.py tests/test_research.py --junitxml=outputs/final-ui-tests.xml
.\.venv\Scripts\python.exe -m compileall -q app.py flowbridge tests scripts
.\.venv\Scripts\python.exe -m flowbridge.cli --rows 12000 --seed 42 --output outputs/audit-baseline --advanced
.\.venv\Scripts\python.exe -m flowbridge.cli --rows 12000 --seed 42 --output outputs/audit-final
.\.venv\Scripts\python.exe -m flowbridge.audit_validation --rows 12000 --seeds 42 7 2026 --output outputs/independent
.\.venv\Scripts\python.exe scripts/smoke.py
uv tool run --from pip-audit pip-audit -r requirements-audit-lock.txt --no-deps --disable-pip --format json --output outputs/dependency-audit.json
```

The lock enumerates all audited installed dependencies; `--no-deps` avoided resolving a different set during scanning. It does not provide artifact hashes or a guarantee against unknown vulnerabilities. HTML built from parsed XML findings is escaped by UI helpers; no customer data or credentials were introduced. Upload transport cap is 1 MB; XML parsing cap is 100,000 bytes. Simulation bounds and caching were inspected; no resource-exhaustion/load certification is claimed.

## Interrupted and unexecuted checks

Sandbox AppTest attempts stalled at local socket initialization and were interrupted; successful runs used permitted localhost access outside that sandbox. The uncached pip-only clean install was interrupted because downloads were slow; it did not complete end-to-end. Cached uv then installed all 54 dependencies and the launcher completed its own dependency check and startup. No failing install is described as a clean pip-only success.

Docker was unavailable. Remote CI, public hosting, complete accessibility/visual/hover/animation testing, every export/upload interaction, load/soak measurements and all-row independent benchmark re-collection were not executed. The 16-slide presentation was absent. ffprobe confirmed the existing 178.867-second 1440×900 H.264 MP4 has no audio stream; its original caption/content assertions were not re-certified.

## Review re-check — 10 December 2026

Run after the review fixes in `BUG_FIX_LOG.md` (R01–R06), on Linux, CPython 3.13.18, with package versions identical to `requirements-audit-lock.txt`; `OMP_NUM_THREADS=2`.

| Check | Actual result |
|---|---|
| Full suite | **91 passed** (83 earlier + 8 in `tests/test_review_fixes.py`), 74 s, also with `-W error::DeprecationWarning`; JUnit in `review_tests.xml` |
| Compile, smoke, CI CLI | `compileall` passed; `scripts/smoke.py` PASS; `cli --rows 1200 --seed 42 --trees 15` completed |
| Evidence regenerated | `cli --rows 12000 --seed 42 --advanced` → `demo_evaluation.json`, `advanced_evaluation.json`; `audit_validation --seeds 42 7 2026` → `independent_validation.json`; `data/synthetic_sample.csv` (1 of 20 rows changed) |
| Pages (AppTest) | All nine pages with RM 250,000 MY → DE, Saturday 23:59 IN → US with a format issue, and SG-H outage at load 2.5: no exceptions; empty states explain the limit |
| Browser (headless Chrome) | Map renders through `st.iframe` (two canvases drawn, no page errors); Streamlit no longer logs the `components.v1.html` deprecation notice |
| Dependencies | pip-audit on the lock: no known vulnerabilities; lock dry-run resolves for Linux CPython 3.12 (Docker base) |

Not executed in this re-check: Docker build, GitHub CI, Windows run of the new tests (the fixes were written back to the Windows project but not re-run there).

## Reproducibility interpretation

Point metrics reproduce; finite-sample conformal correction changes some interval values. LightGBM gains are small but usually consistent across development windows. Synthetic shift and harder anomaly tests expose material limits. Calibration improvement is not guaranteed for tiny datasets: the 600-row startup smoke is a functionality check, not a model-quality benchmark. See `ML_VALIDATION_REPORT.md` for measured performance and uncertainty.

## Final QA — 10 December 2026

| Check | Actual result |
|---|---|
| Full suite (Linux CPython 3.13.18, lock versions) | **119 passed, 0 failed, 0 skipped**, 92.4 s, with `-W error::DeprecationWarning`; JUnit `final_qa_tests.xml` |
| Fresh Python 3.12 venv from `requirements-audit-lock.txt` (Dockerfile steps) | Install OK; **119 passed** (101.6 s); app `/_stcore/health` 200, map and bundled font 200 |
| Fresh Python 3.11 venv from `requirements.txt` (CI Linux leg) | Install OK (numpy 2.4.6, xgboost 3.2.0, shap 0.51.0); compileall, **119 passed** (100.9 s), smoke PASS, CLI 1,200 rows PASS |
| Real browser (Playwright, headless Chromium) | 22/22 steps; 0 console errors, 0 page errors, 0 failed requests, 0 HTTP ≥ 400 |
| Route invariants | 5,808 rankings, 0 violations; 1,096 empty results all infeasible |
| Metric recomputation | Every holdout metric reproduced from raw predictions (max abs diff 0.000000) |
| World Bank RPW | 29/29 corridors match live source pages (USD 200, USD 500, collection dates) |
| Lint | `ruff --select F`: one intentional availability probe remains |

New tests: `tests/test_final_qa.py` (28). Not executed: Docker image build (Docker Hub blocked), GitHub CI, Windows re-run after the final write-back.
