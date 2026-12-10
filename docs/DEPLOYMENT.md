# Deployment guide

Preparation only: see [DEPLOYMENT_READINESS.md](DEPLOYMENT_READINESS.md) and [TEST_REPORT.md](TEST_REPORT.md) for executed checks.

## Windows demo

Run `run.bat` with CPython 3.11–3.13. Set `FLOWBRIDGE_PYTHON` to an absolute interpreter path if needed. Existing `.venv` is preserved; unsupported versions fail clearly. The launcher installs requirements and listens on `127.0.0.1:8501`. Optional arguments are forwarded, e.g. `run.bat --server.port=8503`. Open the local URL; headless startup does not auto-open a browser. Set `FLOWBRIDGE_SKIP_INSTALL=1` only with a prepared environment. Cold model training can take minutes; prewarm before presenting.

The audit verified a fresh environment with cached uv installation, followed by the launcher’s pip dependency check and full-app startup. The initial pip-only download was interrupted for network speed, not a package-resolution error. With uv installed: `uv pip install --python .venv/Scripts/python.exe -r requirements-audit-lock.txt`. The lock targets the audited Windows CPython 3.13 environment.

## Hosted Streamlit

Prepare code, requirements, `.streamlit/config.toml`, schema provenance and static map in a repository. Exclude environments, outputs and secrets. The owner must choose any desired project licence and preserve third-party attribution. Follow the host's current setup flow, select `app.py` and a supported Python runtime. No secrets are needed. Host-specific quotas, memory, access controls and cold starts were not tested. Begin with a small dataset and measure before increasing it.

## Docker configuration (not executed)

```bash
docker build -t flowbridge-ai .   # installs the pinned requirements-audit-lock.txt
docker run --rm -p 127.0.0.1:8501:8501 flowbridge-ai
```

The image uses Python 3.12-slim, libgomp, a non-root user and `/_stcore/health`. It binds on all interfaces inside the container; the command above restricts the host binding to localhost. Docker was unavailable. `.dockerignore` excludes environments, outputs, secrets and video files.

## CI and scope

GitHub Actions configures Windows/Ubuntu Python 3.11/3.13: requirements, compile, pytest, localhost health/static smoke and a 1,200-row CLI run. Remote CI has not executed. Revalidate after dependency upgrades; `requirements-audit-lock.txt` is evidence of one environment, not universal compatibility.

Public multiuser hosting needs separate resource, authentication and monitoring decisions. Keep simulation labels. No customer data, operational payment execution or real-bank connection belongs in this prototype. Missing schema never yields Pass. No hosting or submission action was taken.

## Final QA notes (10 December 2026)

* The UI font (Inter, OFL-1.1) and map outlines are bundled under `static/`; the app makes no external requests, so it works offline and sends no visitor data to third parties.
* `.streamlit/config.toml` sets `toolbarMode = "minimal"` so the developer toolbar does not overlap the header on phones.
* On Linux, XGBoost also installs `nvidia-nccl-cu13` (not listed in the Windows-generated lock); expect a larger image.
* Restart the app after updating files; a running Streamlit process can keep old modules loaded.
