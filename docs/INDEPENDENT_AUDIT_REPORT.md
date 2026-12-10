# FlowBridge AI — independent technical audit

Checks: 9 December 2026; handover: 10 December 2026 (Asia/Singapore). This report evaluates the existing implementation and the supplied handover; claims in the handover were treated as claims to verify.

## Decision

The project is a functioning synthetic-data research prototype. Verified correctness and workflow defects have been fixed. Its model metrics do **not** establish performance on real payments, and the anomaly monitor fails the harder contextual tests. It is suitable for a carefully described local demonstration; it is not ready to operate a payment service.

## Initial condition and preservation

The supplied chat workspace contained a different project. FlowBridge was located at `C:\cjy\hackathon\FlowBridge_AI\FlowBridge_AI`; that directory had no Git metadata. A 62-file SHA-256 manifest was captured before creating a separate audit copy. No original environment or user file was deleted. Changes are applied only after checking original file hashes, with backups and an apply manifest retained beside the project.

The initial code had nine Streamlit pages, 59 tests, a synthetic generator, model benchmarks, a pinned schema, aggregate research data, and a demo video. The reported 16-slide presentation was not available. The original full suite produced **58 passes and one failure**, a floating-point exact-equality assertion differing by approximately 5e-15. This was a test precision issue, not evidence of row-order leakage.

## Main findings

| Severity | Finding | Outcome |
|---|---|---|
| High | XSD-invalid dates could be classified Review; deeply nested XML could raise an uncaught parser error | Invalid schema results now block; parser limits are handled; unavailable schema can never Pass |
| High | Liquidity limits were displayed but ignored by route recommendations | Amount-specific limits enforced; rejected candidates and no-route states exposed |
| High | Removed endpoints raised `NodeNotFound`; generic gateway nodes could become ordinary intermediaries | Empty routes and strict correspondent-only intermediates |
| High | Page controls lost the payment case and priorities on navigation | Persistent payment, priorities and stress scenario; Overview selection and case export |
| High | Source-bank opening wait omitted; overnight windows mishandled; queue simulated a wait for every payment | Source wait, overnight sessions and M/M/1 zero-wait probability corrected |
| High | Real remittance costs, G20 service KPIs and synthetic payments risked false equivalence | Scope/denominators labelled; incomparable target markers removed; USD 500 cost-column error fixed |
| Medium | Conformal rank off by one; calibration chart compared different base classifiers | Exact conformal order statistic; same-base calibration comparison |
| Medium | Edited XML could leave stale results; foreign-currency XML amount reused as MYR | Results invalidated by content; separate explicit MYR illustration amount |
| Medium | Truncated cascades could report inconsistent final state; invalid simulation arguments failed unpredictably | Input guards, consistent final assignment and convergence flag |
| Medium | “Within noise” model-selection claim and anomaly review-budget labels unsupported | Paired development experiments; training threshold distinguished from actual test flag rate |
| Medium | Windows launcher interpreter assumptions and deployment claims not independently verified | Explicit interpreter override, preserved environments, isolated install and smoke checks; honest deployment status |

See [BUG_FIX_LOG.md](BUG_FIX_LOG.md) for affected files and regression coverage.

## ML results and interpretation

Seed 42 duration MAE is 21.287 minutes for Random Forest, versus 50.275 for the median and 33.074 for the route heuristic; LightGBM is 20.592 (regenerated 10 December after the generator liquidity fix, BUG_FIX_LOG R03). Across nine paired development windows, LightGBM improves in eight, with eight daily-bootstrap confidence intervals excluding zero. That is stronger evidence than the earlier “noise” claim, but the absolute gain is small and remains generator-specific. The application keeps its existing RF, SHAP and calibration stack; model migration needs its own validation.

A reference using the known generator equation beats RF on all three seeds. A deliberately different outcome generator increases RF MAE to roughly 42–44 minutes and reduces nominal 80% duration coverage to 47–49%. This demonstrates the limitation of synthetic validation. Robust-Z anomaly average precision around 0.99 applies to extreme injections; contextual tests are near chance for all three detectors. See [ML_VALIDATION_REPORT.md](ML_VALIDATION_REPORT.md) and [independent_validation.json](independent_validation.json) for exact results, intervals, subgroups, hashes and versions.

## Verification and evidence

Actual commands included:

```powershell
python -m pytest -q --junitxml=outputs/final-tests.xml
python -m flowbridge.cli --rows 12000 --seed 42 --output outputs/audit-baseline --advanced
python -m flowbridge.audit_validation --rows 12000 --seeds 42 7 2026 --output outputs/independent
python -m flowbridge.cli --rows 12000 --seed 42 --output outputs/audit-final
python scripts/smoke.py
python -m compileall -q app.py flowbridge tests scripts
```

The Python executable was the isolated `.venv\Scripts\python.exe`, CPython 3.13.9 on Windows. Latest aggregate results and exact timing are recorded in [TEST_REPORT.md](TEST_REPORT.md). Dependencies and dataset hashes are recorded with the evidence, rather than assuming another machine has the same packages. AppTest needed localhost sockets outside the execution sandbox; initial sandbox attempts stalled and were interrupted. Those interrupted attempts are not counted as passes.

Browser checks opened all nine pages, exercised amount changes, hub outages, shared payment state, valid and invalid messages, contextual anomalies, Overview investigation navigation and a real CSV download. [BROWSER_TEST_REPORT.md](BROWSER_TEST_REPORT.md) distinguishes interaction checks from remaining visual/accessibility coverage.

## Remaining limitations and manual actions

* **Verified but unresolved:** synthetic-only validity; contextual/temporal anomaly weakness; missing real FX, currency feasibility, contracts, holidays, daylight-saving changes and calibrated operational distributions. Input OOD checks cannot detect all outcome shifts.
* **Not executed:** Docker build/run, remote GitHub CI, public deployment, full load/soak testing, comprehensive accessibility audit, every browser/download/chart combination, independent re-verification of all 29 benchmark rows.
* **Requires user action:** provide the absent presentation for review; record updated demo narration (existing MP4 has no audio); add actual author/repository/submission details; disclose earlier work and AI assistance; complete the hackathon submission.
* The [hackathon page](https://devwoc.devpost.com/) showed a deadline of **10 December 2026, 06:00 Singapore time**. The page's student eligibility wording and broader wording in the [rules](https://devwoc.devpost.com/rules) differ; eligibility is not certified by this audit. Existing foundations need meaningful disclosed new contributions under those rules. No submission, publication or account change was performed.

## Readiness status

**Verified and fixed:** issues in the fix log. **Verified and passed:** checks explicitly reported in the test and browser reports. **Environment limitation:** no Docker engine; AppTest required socket permission. **Unverified:** remote platform behavior and absent presentation. There is no claim of real-world banking, ISO usage-guide or SWIFT CBPR+ certification. See [DEPLOYMENT_READINESS.md](DEPLOYMENT_READINESS.md).
