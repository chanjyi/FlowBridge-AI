# FlowBridge AI — container image for demo deployment (simulation only; no secrets required)
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# libgomp is needed by LightGBM / XGBoost wheels
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
# Install the exact versions that passed the test suite (requirements-audit-lock.txt), not the newest
# releases requirements.txt would allow; this keeps the image reproducible across Streamlit releases.
COPY requirements.txt requirements-audit-lock.txt ./
RUN pip install --upgrade pip && pip install -r requirements-audit-lock.txt
COPY . .
RUN useradd --create-home flowbridge && chown -R flowbridge /app
USER flowbridge
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD curl -fs http://localhost:8501/_stcore/health || exit 1
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
