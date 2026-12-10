# Roadmap after final QA — 10 December 2026

## Verified locally

Synthetic ML/routing; calibration and conformal intervals; three-seed paired development comparisons; generator-aware and concept-shift diagnostics; directed/liquidity eligibility; source/overnight settlement windows; queue mixture correction; cascade guards; safe pinned XML; three anomaly suites; shared payment/priorities/stress; case-aware brief; nine-page browser navigation and an actual CSV download. See the independent report and test evidence.

## Before submission

* Review organizer rules/eligibility. Observed deadline: 10 December 2026, 06:00 Singapore time. Disclose prior foundation and AI-assisted new work; provide author/repository details.
* Record a fresh demonstration with narration on the final build (`run.bat` restarted). Existing captioned video has no audio and predates all fixes.
* Presentation (Claude Slides artifact) reviewed and updated on 10 Dec; fill the closing-slide placeholders `[Your name]` and `[GitHub or portfolio link]`.
* Run remote CI and the chosen hosting path; Docker has not been built (base image unreachable from the QA sandbox; Dockerfile steps reproduced in a Python 3.12 venv). Re-run `python -m pytest -q` on Windows after the final write-back. Measure hosted cold-start memory/latency. No public URL or submission exists from this work.
* Preserve third-party attribution and choose a project licence if open-source publication is intended.

## Research priorities

* Conditional/sequence anomaly methods: current detectors fail harder cases; keep extreme tests separate.
* Consider LightGBM with matching explanation/calibration/interval support and a pre-specified fresh evaluation; small consistent synthetic gains are not automatic business gains.
* Independent licensed data or new generators. Fixed-input outcome shift breaks interval coverage without necessarily triggering OOD warnings.
* Calendars, correlated shocks and currency/FX/settlement feasibility with explicit assumptions.
* All 29 RPW rows re-verified on 10 Dec; replace remaining secondary sources for fast-payment launch years where possible.
* Generator realism: prefer efficient routes over uniform sampling and add per-hop minimum durations (FINAL_BUG_FIX_LOG L01).
* Optional: corridor/bank filters on Network intelligence (L03).

## Product and operations

Complete keyboard/screen-reader and Plotly hover checks (contrast, responsive layouts, every download and upload were checked in the final QA); multiuser load tests; authentication, monitoring and resource controls if hosting beyond a personal demo. Research inputs and global diagnostics remain separately labelled. Do not describe these outstanding items as completed presentation/production phases.
