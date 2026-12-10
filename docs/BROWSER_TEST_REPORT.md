# Browser verification — 9 December 2026

Figures in the first table were observed before the 10 December generator fix; see the re-check at the end for current values.

Actual browser: Codex in-app Chromium, local Streamlit at `http://127.0.0.1:8503`, audit copy, 12,000 rows / seed 42. These checks are separate from Streamlit AppTest. No external deployment was tested.

| Area | Observed result |
|---|---|
| Nine pages | Overview, Executive, Route, Network, Scenario, Resilience, Message, Research and Evaluation opened with rendered content |
| Overview map | Desktop screenshot showed the bundled world map and network; embedded map had accessible descriptive text |
| Route inputs | MY → DE amount changed 10,000 → 20,000; shared banner and fee updated (RM 16.64 → RM 17.41); recommended route MY-E → SG-H → DE-E, about 113 min |
| Scenario | Amount 20,000 preserved. SG-H outage changed candidates 9 → 4 and recommended MY-E → GB-H → DE-E; at load 1.5, about 203 min and RM 11.39 |
| Resilience | Amount, initiation time, load 1.5 and SG-H outage carried over; simulation populated (top median 24.8 h, 40% within 24 h in this case) |
| Network | Current-corridor context plus topology/centrality/outage content rendered |
| Executive | Current case, weights, baseline route, stress route and disjoint backups matched selected case |
| Messages | Valid example → Pass. Editing amount to −5 removed stale Pass. Revalidation → Blocked with schema and business amount findings; EUR amount kept separate from MYR illustration |
| Anomalies | Extreme robust-Z AP about 0.99; contextual selector → about 0.01 and zero recall at threshold, exposing the limitation |
| Research | G20 tab explicitly distinguishes service/transaction denominators, 24 elapsed hours/business day, fee/FX and display/transparency |
| Evaluation | Duration MAE 21.3; raw delay AP 0.967; same-base ECE 0.066 → 0.016; duration coverage 80.9% |
| Actual download | Filtered transactions CSV saved to browser Downloads; file content checked separately against generated data |
| Investigation navigation | Selecting SIM-0011999 on Overview moved to Network with IN → GB, RM 162,788.69, missing_reference and transaction provenance |
| Browser console | No captured error-level entries returned at inspection time |

## Responsive and interaction scope

Viewport checks at 390×844 and 768×1024 reported document widths equal to viewport widths (390 and 768), with main content within those bounds. At tablet width the sidebar leaves a 468 px main region. Screenshot capture under viewport override was clipped/scaled inconsistently by the browser tool, so these observations establish bounds and basic responsive behavior, **not** comprehensive visual acceptance. The viewport override was reset.

The desktop Overview screenshot and Route interactive map rendered. The canvas animation was present, but continuous motion timing, Plotly hover/tooltips and every animation control were not exhaustively tested. Keyboard interaction was used for amount entry, XML editing and selectors; no complete keyboard-only or screen-reader audit was performed. Colour contrast was not instrumentally measured.

Only the filtered CSV completed an observed browser download. Other export builders have automated coverage, but every Markdown/JSON/CSV download was not clicked. File-upload UI and the 1 MB transport limit rendered; 100 KB parser rejection is covered in code tests, not a complete browser upload exercise.

An earlier download wait stalled in the browser tool. A bounded concurrent wait/click later completed successfully. No pass is attributed to the stalled attempt. Streamlit can briefly show stale elements while rerunning; completed-page content, not those transitional snapshots, was used for results.

## Final timestamp follow-up
The selected SIM-0011999 payment was reopened after the final fix. Route optimizer displayed initiation minute **49**, preserving its actual 23:49 UTC time instead of rounding down to 23:00. Minute input and cross-page persistence also passed the final AppTest follow-up.

## Re-check — 10 December 2026

Headless Chrome against local Streamlit (Linux), 12,000 rows / seed 42, after the review fixes.

| Area | Observed result |
|---|---|
| Overview | Animated map rendered through `st.iframe`; banner reads "MY → DE · RM 10,000.00 equivalent · 2025-03-04 10:00 UTC · clean message"; no page errors |
| Route | MY → DE, RM 10,000: 9 eligible paths; recommended MY-E → SG-H → DE-E, 115 min (87–162), RM 16.73, delay probability 4.7%; least-preferred 277 min |
| Message | Valid fictional message: Pass; clean-message prediction 115 min |
| Resilience | Tuesday 02:00 UTC: median 6.3 h, 100% within 24 h, 2.5% exceptions, no liquidity hold; held-route toggle shown |
| No-route state (AppTest) | RM 250,000 MY → DE names the corridor's largest supported amount, RM 200,000, with a button that applies it |

## Final QA browser run — 10 December 2026

Playwright 1.x + headless Chromium against local Streamlit (Linux), 12,000 rows / seed 42, final build. Scripts: `scripts/qa/e2e_browser*.py`; raw results in `final_qa_evidence.json`; screenshots of all nine pages plus tablet (820 px) and phone (390 px) in `docs/screenshots/`.

| Area | Observed result |
|---|---|
| Totals | 22/22 steps passed; 0 console errors, 0 page errors, 0 failed requests, 0 HTTP ≥ 400 (the earlier Google Fonts failures disappeared once the font was bundled) |
| Load and navigation | Cold load 13.7 s; first visits 0.8–4.3 s; cached switches 0.75–1.0 s; all nine pages and every tab, twice |
| Overview | Search by ID (1 match), filtered CSV (1 row) and full CSV (12,000 rows, 21 columns, all `synthetic`) downloaded and parsed |
| Journey | Overview (Delayed filter) → Investigate SIM-0011999 → Network → Route → Scenario (SG-H outage) → Resilience → Message → Executive: identical case banner on every page, amount carried (RM 150,000), outage carried, delay-illustration amount carried, case brief contains the ID and SG-H stress, executive brief contains the worst single-hub row |
| Route optimizer | Priorities change the recommendation; all six tabs; TreeSHAP computed; RM 250,000 → limit message → "Use RM 200,000" restores routes; RM 99 rejected by the widget; all-zero priorities show an error; Plotly play control and zoom-drag work |
| Scenario / Resilience | Fee multiplier 2.0 → extrapolation warning; load 2.5; held-route toggle; all four resilience tabs |
| Message intelligence | 11/11 examples give the expected status; an uploaded XXE file is Blocked; message and transaction briefs download with disclaimers; three detectors |
| Research / Evaluation | World Bank attribution visible next to the chart; model comparison and rolling validation run; evaluation JSON downloads (MAE 21.287) |
| Refresh / responsive / keyboard | Reload returns to Overview with no errors (session state resets by design); no horizontal overflow at 820 or 390 px; Tab moves through banner, expander, tabs and links |

Not verified: Plotly hover tooltips (synthetic mouse events did not trigger them), animation smoothness, screen readers, browsers other than Chromium, Windows browsers after the final write-back.
