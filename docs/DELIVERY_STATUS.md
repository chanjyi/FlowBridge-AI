# Final handover — 10 December 2026

The verified changes have been applied to the original project at `C:\cjy\hackathon\FlowBridge_AI\FlowBridge_AI`.

* 59 new/changed project files copied; every post-copy SHA-256 matches the reviewed audit copy. All 62 baseline original files were checked before applying changes. No intervening user edits were found.
* Replaced files, original manifest, full diff and apply receipt are backed up at `C:\cjy\hackathon\FlowBridge_AI\FlowBridge_AI-backup-20261210-b843353c`.
* `docs/APPLIED_AUDIT.json` records exact affected paths and before/after hashes. Its `existing_venv: false` reflects the moment before environment preparation.
* A new `.venv` was then created in the original project with CPython 3.13.9 and the 54 audited packages. No existing environment was overwritten. The launcher bootstrapped pip and completed its requirements check.
* Original-project health/static smoke passed. `run.bat` started the original app at **http://127.0.0.1:8501**. The browser completed initial training and rendered the Overview, KPIs and transaction explorer for 12,000 rows. This server was left running for review; audit-copy test servers on ports 8503/8504 were stopped.
* Full regression suite: **83 passed**, no test warnings (Codex). Final QA on 10 Dec: **119 passed**, see FINAL_QA_REPORT.md. Final affected UI/research follow-up: **27 passed**, no test warnings. These are overlapping runs, not 110 unique tests.
* pip-audit found no known vulnerabilities in the 54 pinned packages, with no skips, at the time of scanning. This is not a security certification.

## Reports

[Independent audit](INDEPENDENT_AUDIT_REPORT.md), [fix log](BUG_FIX_LOG.md), [ML validation](ML_VALIDATION_REPORT.md), [browser checks](BROWSER_TEST_REPORT.md), [test evidence](TEST_REPORT.md), [deployment readiness](DEPLOYMENT_READINESS.md).

## Outstanding items

Review fixes (10 December, `BUG_FIX_LOG.md` R01–R06) were applied afterwards: the map now uses `st.iframe`, so the `st.components.v1.html` deprecation notice is gone; Docker installs the pinned lock; the generator respects the fictional liquidity limits, and all recorded metrics were regenerated; empty "no route" states explain the limit; the banner shows readable message conditions. Full suite: **91 passed** (see `TEST_REPORT.md`, review re-check). The presentation (a Claude Slides artifact, not stored in this folder) was reviewed and its figures and screenshots updated.

Still open: the demo video has no audio and predates all corrections. Docker build, remote CI, public deployment/submission, complete accessibility and load testing, and independent verification of every benchmark row remain unexecuted. Contextual/temporal anomaly performance and synthetic-only external validity remain research limitations, explicitly documented.

Restart with `run.bat` from the original project if needed, then open the local URL. First-load model training can take minutes. Preserve simulation labels and do not present these model scores as real banking accuracy.
