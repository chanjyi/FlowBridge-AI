# Deployment readiness — 9 December 2026

**Local demonstration:** verified with an isolated Windows CPython 3.13.9 environment, CLI, AppTest and real browser interactions. **Production payment system:** not ready; the architecture, data, assumptions and scope are a simulation.

| Check | Status |
|---|---|
| Isolated requirements installation | Passed with uv into a new environment; exact audit versions in `requirements-audit-lock.txt` |
| Windows launcher existing environment | Started the full app at loopback port 8503; preserved environment |
| Empty-environment launcher | See final `TEST_REPORT.md` for measured result; separate temporary environment and port 8504 |
| Health and local map asset | `scripts/smoke.py` passed, terminating only its own child server |
| Full regression suite and CLI | See `TEST_REPORT.md` and checked-in machine-readable results |
| Package advisories | `dependency_audit.json` / `TEST_REPORT.md`; point-in-time dependency check, not a security certification |
| XML | No network/entities/DTD; pinned XSD bytes; 100 KB parser cap, 1 MB upload transport cap; unavailable schema remains Review |
| Secrets review | Source/manifest scan only; no Git history exists in supplied project; see test report |
| Docker | Configuration reviewed; Docker unavailable, build/run not executed |
| GitHub CI | Windows/Linux Python 3.11/3.13 matrix configured, not run remotely |
| Public deployment | Not performed; no external accounts or public access created |
| Capacity/performance | Bounded UI controls and caches inspected; no load/soak or deployment-memory benchmark |

## Deployment procedure

Use the existing local launcher or the explicit commands in `DEPLOYMENT.md`. The audit lock is a snapshot for Windows CPython 3.13, not a claim that every pinned wheel supports every platform/Python version. The Docker image installs this lock; it was dry-run resolved for Linux CPython 3.12 (the image's Python), but the image has not been built. The broader requirements remain for CI compatibility testing. The first full training session can take minutes on a cold machine; prewarm before a demo and do not promise a 10–20 second startup.

Before any hosted use, run CI and a real Docker build (if chosen), measure cold-start memory and latency, and retain simulation labels and benchmark attribution. A public multiuser service would additionally need authentication/authorization decisions, rate limits, resource isolation, monitoring and an incident plan. No customer data belongs in this prototype.

## Assets and licensing

Bundled map provenance is retained. ISO's published terms describe ISO 20022 material as freely usable/reproducible; the pinned third-party copy and limits are documented in `schemas/iso20022/SOURCE.md`. This verifies the stated source policy, not equivalence to the current official catalogue or CBPR+ approval. `FLOWBRIDGE_SCHEMA_PATH` allows a locally supplied matching schema; absent/mismatched schema fails closed to Review/Blocked rather than Pass. World Bank RPW attribution is retained in UI and executive export.

No top-level project licence was present; the owner must choose one before claiming an open-source licence. Existing demo video is an older captioned screen recording with **no audio track**. The advertised presentation was absent. Public submission/deployment remains a user action.

## Final QA update (10 December 2026)

| Area | Status |
|---|---|
| Docker | **Blocked** in the QA sandbox: the daemon started, but Docker Hub was unreachable. The Dockerfile's steps were reproduced in a fresh Linux Python 3.12 venv: lock install, 119 tests, startup, `/_stcore/health` 200, map and font served |
| CI | Not run on GitHub. Linux legs reproduced locally (Python 3.11 from `requirements.txt`; 3.12/3.13 from the lock): compile, tests, smoke, CLI all pass. Windows legs not re-run |
| Windows | Codex verified Windows CPython 3.13.9 before the final fixes. After the final write-back, run `.venv\Scripts\python.exe -m pytest -q` (expect 119 passed) and restart `run.bat` |
| Offline / privacy | No external requests: font and map bundled |
| Resources | ≈340 MB server RSS at 12,000 rows; cold start ≈14 s; 25,000-row option trains in ≈11 s |
| Security | Hostile XML blocked; Markdown/HTML escaping verified; pip-audit clean; no secrets |
| Blockers before public release | Choose a project licence; confirm ISO schema redistribution terms; fill deck placeholders; re-record the demo |
