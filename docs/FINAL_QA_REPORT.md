# FlowBridge AI — final independent QA report

**Date:** 10 December 2026 (Asia/Singapore) · **Project:** `C:\cjy\hackathon\FlowBridge_AI\FlowBridge_AI` · **Reviewer:** Claude (final QA after the Codex audit and the 10 December review fixes)

Previous agents' reports were treated as claims to check, not facts. Everything below was re-run or re-read in this review; where that was impossible the item is marked as not verified.

## 1. Outcome

| | Count |
|---|---:|
| Issues discovered in this final QA | **21** |
| Fixed and retested (F01–F14) | **14** (2 High, 5 Medium, 7 Low) |
| Remaining, documented (L01–L07) | **7** (0 Critical, 0 High, 2 Medium, 5 Low) |
| Checklist items assessed | **389**: 289 PASS · 47 FIXED · 42 PARTIAL · 5 USER ACTION · 4 N/A · 2 BLOCKED · 0 FAIL |
| Automated tests | **119 passed, 0 failed, 0 skipped** (92 s) — up from 91 |
| Real-browser steps | **22/22**, 0 console errors, 0 failed requests |

**Readiness:** the app is ready to demonstrate as a clearly labelled research prototype. It has no known runtime failures, security issues, leakage or invalid recommendations. Before submission, the author still needs to re-record the demo video, fill the deck's name and link placeholders, and re-run the tests on Windows after restarting `run.bat`.

## 2. P0 findings (runtime, security, leakage, financial correctness, misleading results)

| Area | Result |
|---|---|
| Runtime | All nine pages, every tab and every download work in AppTest and a real browser; no exceptions |
| Route validity | 5,808 rankings across all 132 corridors, 8 amounts at the liquidity boundaries, 5 outage states and 5 weight sets: **0 invalid routes**. No cycles, hop or edge violations, endpoint intermediaries, outage or liquidity breaches. Ordering, Pareto flags, single-objective weights and backup disjointness all correct. All 1,096 empty results were genuinely infeasible |
| Misleading results — fixed | **F01** route gains were measured against the worst route; **F02** executive risk understated (fixed SG-H cascade 17% vs worst HK-H 53%); **F03** raw vs calibrated probabilities from different models; **F05** deck claimed CI runs, a Docker image and a current video |
| Security | XXE, entity expansion, external DTD, XInclude, oversize, deep nesting and bad encodings all blocked; an uploaded XXE file is blocked in the browser. **F04**: XML text could inject Markdown into captions and briefs (fixed). pip-audit clean; no secrets; no external requests after **F07** |
| Leakage | None found: pre-initiation features only, chronological splits, pipelines fitted on training data, separate calibration and conformal windows, test set not used for selection |
| Financial calculations | Fee aggregation, liquidity limits (`path_amount_limit` consistent with `liquidity_issues` on every path), operating windows (5 hand-calculated cases), Monte Carlo additivity and reproducibility verified |

## 3. P1 findings (ML reproducibility, testing, browser, consistency)

* **Metrics reproduce exactly.** Every holdout metric was recomputed from raw predictions with independent formulas (difference 0.000000). The historical figures in the QA brief differ slightly; each difference is traced to a specific fix in `ML_VALIDATION_REPORT.md`:

  | | Historical | Now |
  |---|---:|---:|
  | RF MAE | 21.32 min | 21.29 min |
  | Calibration error | 0.062 → 0.016 | same-model 0.068 → 0.014 |
  | Duration interval coverage | 80.9% | 80.0% |

* **Explanations and anomalies.** SHAP is additive and explains the model the app actually uses. Robust z beats isolation forest only on the easy "extreme" anomalies, which are single-feature outliers it targets directly; on contextual and temporal anomalies all three detectors are near chance, and the app and deck say so.
* **Cross-page consistency.** The journey Overview → Network → Route → Scenario → Resilience → Messages → Executive keeps the same case, amount and outage. Overview and Network KPIs were recomputed independently and match.
* **Compatibility.** Tests pass under Linux Python 3.11 (via `requirements.txt`), 3.12 and 3.13 (via the lock); the CI's Linux steps were reproduced locally.

## 4. P2 findings (UI/UX, responsiveness, performance, deployment)

* **Fixed:**
  * **F06:** World Bank attribution is now visible on the Research page.
  * **F07:** the font is bundled, so the app works offline and sends no visitor data to Google.
  * **F09:** chart labels no longer overlap.
  * **F10:** the Executive brief no longer breaks the heading hierarchy.
  * **F11:** the developer toolbar no longer overlaps the header on phones.
  * **F12–F13:** formatting and terminology.
  * Also: an empty-state duplicate route diagram.
* **Contrast:** body and muted text are at least 5.7:1 on every panel. The 4.0:1 violet is used only for graphics, where 3:1 is required.
* **Responsive:** no horizontal overflow at 820 px or 390 px.
* **Performance:** cold load 13.7 s; cached page switch about 0.8 s; training 8.2 s (12,000 rows) and 10.7 s (25,000); ranking 9 routes about 0.1 s; 10,000-run Monte Carlo 5 ms; server memory 340 MB.

## 5. P3 findings (documentation, presentation, video)

* Docs synchronised with the regenerated metrics: README, AGENTS, DATA_DICTIONARY, ROADMAP, TEST_REPORT, DEPLOYMENT, DEMO_SCRIPT, MODEL_CARD, ML_VALIDATION_REPORT, BROWSER_TEST_REPORT, DEPLOYMENT_READINESS and SOURCES.
* Research claims verified against primary sources:
  * all 29 World Bank corridors match the live pages, with mean 5.55%, 89.7% above 3% and 41.4% above 5%;
  * the FSB 2021 targets and FSB 2026 KPIs match;
  * the Nexus timeline matches the NGP and Bank Indonesia announcements.
* Deck (Claude Slides artifact):
  * all four screenshots were replaced;
  * slide 6 now uses the next-best comparison;
  * slide 11 reports the worst cascade;
  * slide 15's claims were corrected.
* Slides 5 and 10 were verified. Slide 16 still has `[Your name]` and `[GitHub or portfolio link]`.
* The demo video was not reviewed (paused at the author's request). It predates all fixes and has no audio.

## 6. Not independently verified

| Item | Why |
|---|---|
| Docker image build and container run | Docker Hub blocked by the QA sandbox network; steps reproduced in a Python 3.12 venv instead |
| GitHub Actions | Not pushed (no permission to push); Linux steps simulated locally |
| Windows after the final write-back | No Windows shell in this session; Codex tested Windows 3.13.9 before these fixes |
| Plotly hover tooltips, animation smoothness, screen readers, non-Chromium browsers | Automation limits |
| Payment-system launch years marked "verify" | Secondary sources only |
| Real-world accuracy | Synthetic data only, by design |

## 7. Author actions before submission

| Action | Who |
|---|---|
| Restart `run.bat`, then run `.venv\Scripts\python.exe -m pytest -q` (expect 119 passed) | Author |
| Re-record the demo with narration (`docs/DEMO_SCRIPT.md`) | Author |
| Fill slide 16 name and link | Author |
| Choose a project licence; confirm ISO schema redistribution before public release | Author |
| Disclose prior work and AI assistance per organiser rules | Author |

Related: [FINAL_BUG_FIX_LOG.md](FINAL_BUG_FIX_LOG.md) · [FINAL_ACCEPTANCE_CHECKLIST.md](FINAL_ACCEPTANCE_CHECKLIST.md) · [ML_VALIDATION_REPORT.md](ML_VALIDATION_REPORT.md) · [BROWSER_TEST_REPORT.md](BROWSER_TEST_REPORT.md) · [DEPLOYMENT_READINESS.md](DEPLOYMENT_READINESS.md) · [TEST_REPORT.md](TEST_REPORT.md)
