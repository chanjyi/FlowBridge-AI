# Final QA scripts (10 December 2026)

Reproducible checks behind `docs/FINAL_QA_REPORT.md`. Each script takes the project root as its first argument
(`python scripts/qa/<name>.py .`); outputs are printed as JSON or tables. They are QA tools, not part of the app.

| Script | What it checks |
|---|---|
| `route_property_check.py` | All 132 corridors × 8 amounts × 5 outage states × weight settings: every recommended route is a simple directed path of 1–3 hops through available correspondents within liquidity limits; ordering, Pareto flags, single-objective weights and backup disjointness; every empty result is genuinely infeasible |
| `xml_security_check.py`, `xml_examples_check.py` | XXE, entity expansion, external DTD, XInclude, oversize, deep nesting, encodings; all 11 examples and amount/currency/reference edge cases |
| `data_check.py` | Nulls, duplicates, types, UTC ordering, currency/market consistency, label correctness, distributions, reproducibility, bundled sample |
| `metric_recompute.py` | Recomputes MAE, RMSE, precision, recall, F1, average precision, Brier, ECE and interval coverage from raw predictions |
| `resilience_check.py` | Monte Carlo reproducibility and additivity, load response, liquidity holds, operating-window waits, cascades |
| `perf.py` | Generation, training, inference, routing and simulation timings; peak memory (`python scripts/qa/perf.py . 4000,12000`) |
| `e2e_browser*.py` | Playwright + Chromium against a running app on port 8613 (`streamlit run app.py --server.port=8613`); the output folder is the first argument. Needs `pip install playwright && playwright install chromium` |
