# FlowBridge AI

**Smarter routes. Predictable payments. Fewer financial barriers.**

An explainable cross-border payment research prototype: fictional network routing, synthetic ML predictions, safe message validation, resilience simulation and separately sourced aggregate benchmarks. Twelve markets, four correspondent hubs, nine connected Streamlit pages. No payment execution, live bank/SWIFT connection, FX quote, AML decision or compliance certification.

**Independent audit:** [report](docs/INDEPENDENT_AUDIT_REPORT.md) · [fixes](docs/BUG_FIX_LOG.md) · [ML validation](docs/ML_VALIDATION_REPORT.md) · [browser checks](docs/BROWSER_TEST_REPORT.md) · [test results](docs/TEST_REPORT.md) · [deployment readiness](docs/DEPLOYMENT_READINESS.md).

## Run locally

Use CPython 3.11–3.13. Windows: run `run.bat`. It preserves an existing `.venv`; otherwise tries `FLOWBRIDGE_PYTHON`, then `py` 3.13/3.12/3.11 and a supported `python`. For a nonstandard installation:

```powershell
$env:FLOWBRIDGE_PYTHON='C:\path\to\python.exe'
.\run.bat
```

Or create the environment explicitly:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1
```

Open `http://127.0.0.1:8501`. Cold generation/training can take minutes; prewarm before presenting. Internet is needed for package installation. Map outlines and the pinned XSD are bundled; the optional Inter font falls back offline. No API key is needed. `FLOWBRIDGE_SKIP_INSTALL=1` skips installation only after preparation. `run.bat --server.port=8503` selects another port.

With uv installed, the audit also verified `uv pip install --python .venv/Scripts/python.exe -r requirements-audit-lock.txt`, followed by `run.bat`. That lock records Windows CPython 3.13 versions, not universal compatibility. The uncached pip-only installation was interrupted because of slow downloads; package installation and startup were completed using uv's existing cache.

Linux/macOS: create and activate a virtual environment, install `requirements.txt`, then run `python -m streamlit run app.py --server.address=127.0.0.1`. These platforms are configured in CI but were not locally executed in this audit.

## Connected investigation

1. **Overview:** filter transactions and select a payment to investigate. Filters affect the explorer/export; global KPIs retain the whole dataset.
2. **Network intelligence → Route optimizer:** retain the selected corridor/payment, compare eligible routes, uncertainty, alternatives and intermediary-disjoint backup.
3. **Scenario lab → Resilience lab:** retain payment/priorities and carry outage/load defaults into the separate mechanistic simulator. Available backup is included.
4. **Executive summary:** export the case's baseline, stress and backup plan. Global demonstration statistics remain separately labelled.
5. **Message intelligence:** fictional XML checks, separately entered MYR delay illustration, anomaly tests. **Research:** published context and independently labelled Nexus what-if. **Model evaluation:** global synthetic holdout and diagnostics.

XML examples and Research what-if have explicitly separate inputs; global diagnostics do not silently become selected-payment statistics.

## Implemented scope

| Component | Behavior |
|---|---|
| Routes | Directed paths ≤3 hops, correspondent-only intermediates, available nodes and fictional liquidity limits; weighted duration/fee/risk ranking and Pareto alternatives |
| ML | RF duration/fee; Platt delay calibration; HGB quantiles with finite-sample conformal correction; OOD warnings; TreeSHAP with labelled sensitivity fallback |
| Resilience | Monte Carlo processing, M/M/1 queue mixture, source/intermediate windows, exceptions, illustrative holds; cascade and bottlenecks |
| Messages | Safe XML, pinned pacs.008.001.08 XSD, separate business rules, stale-result invalidation, illustrative reason codes and report templates |
| Anomalies | Robust Z, Isolation Forest, ensemble; extreme/contextual/temporal held-out injection suites; actual flag rate and false positives |
| Research | 29 World Bank RPW aggregates, G20 context, payment infrastructure, assumed Nexus-style overlay; aggregates never used for training |
| UI | Nine pages, bundled animated map, Plotly charts, explorer, shared case/stress and CSV/JSON/Markdown exports |

## Measured results

At 12,000 rows / seed 42, duration MAE is **21.287 min RF**, **20.592 LightGBM**, **33.074 route heuristic**, **50.275 median** (regenerated 10 December after the generator was aligned with the fictional liquidity limits). LightGBM improves in 8/9 development windows; eight daily-bootstrap intervals exclude zero. RF remains the tested app default; the difference is not dismissed as noise.

The known-generator reference beats RF. Changing the outcome generator raises RF error to **42–44 min** and reduces nominal 80% duration coverage to **47–49%**. These are generator-learned relationships, not evidence of real payment accuracy. Seed 42 same-base calibration ECE is **0.06808 → 0.01352**; original-generator duration coverage **79.96%**. Raw full-train delay AP is 0.96903; calibrated fit-window AP is 0.96732. See [MODEL_CARD.md](docs/MODEL_CARD.md) and raw JSON.

Robust-Z AP around **0.99** on extreme anomalies falls to around **0.01** on contextual cases. All detectors struggle with the harder cases. Training thresholds do not enforce a fixed test review budget. These are post-settlement outlier demonstrations, not fraud-effectiveness claims.

## Reproduce

```powershell
$env:OMP_NUM_THREADS='2'
$env:OPENBLAS_NUM_THREADS='2'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/smoke.py
.\.venv\Scripts\python.exe -m flowbridge.cli --rows 12000 --seed 42 --output outputs --advanced
.\.venv\Scripts\python.exe -m flowbridge.audit_validation --rows 12000 --seeds 42 7 2026 --output outputs/independent
```

Final local suite: **119 passed, 0 skipped, no warnings** (final QA, 10 December; also 119/119 in fresh Linux Python 3.11 and 3.12 environments). See [TEST_REPORT.md](docs/TEST_REPORT.md) for conditions/timing and [FINAL_QA_REPORT.md](docs/FINAL_QA_REPORT.md) for the final review. CI targets Windows/Linux Python 3.11/3.13 but has not run on GitHub; its Linux steps were reproduced locally. `outputs/` and environments are ignored; recorded evidence is in `docs/`.

## Architecture and provenance

`app.py` routes to `flowbridge/views/`; `workflow.py` holds session context. Domain modules: `network.py`, `data.py`, `model.py`, `optimizer.py`, `settlement.py`, `resilience.py`, `messages.py`, `anomaly.py`, `research.py`, `reports.py`. Experiments: `benchmark.py`, `audit_validation.py`. See [AGENTS.md](AGENTS.md), [data dictionary](docs/DATA_DICTIONARY.md), [roadmap](docs/ROADMAP.md), [research](docs/RESEARCH.md).

The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org. RPW is CC BY 4.0; its remittance costs include FX margin omitted by the simulation. [Sources and verification scope](data/benchmarks/SOURCES.md), [ISO schema provenance/terms](schemas/iso20022/SOURCE.md), `static/TOPOJSON_LICENSE.txt` and `static/fonts/Inter-OFL-1.1.txt` (Inter, SIL Open Font Licence 1.1, bundled so the app makes no external requests) retain attribution. No restricted SWIFT/UMDAC data or team code were used. No top-level project licence has been selected.

## Demonstration and deployment

The existing [captioned video](demo/flowbridge_demo.mp4) is 178.867 seconds, H.264 1440×900, **no audio track**. It predates fixes; [DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) has corrected narration guidance. The 16-slide presentation is a Claude Slides artifact (not stored in this folder); it was reviewed and updated on 10 December, and its closing slide still needs the author's name and link. See [deployment guide](docs/DEPLOYMENT.md).

Docker remains unbuilt (the sandbox could not pull the base image); the Dockerfile's install and startup steps were reproduced in a Python 3.12 environment. No public deployment/submission was performed. Real FX/currency feasibility, contracts, regulatory eligibility, holidays, DST and operational validation are outside this prototype. Closed windows cause waits in a separate model and are not included in the ML ETA. All institution IDs, routes, synthetic fees/timings and links are fictional.
