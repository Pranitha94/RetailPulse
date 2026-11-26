FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml ./
COPY requirements-lock.txt ./
COPY src ./src
RUN pip install -r requirements-lock.txt && pip install --no-deps . && useradd --create-home appuser && mkdir -p /app/data /app/reports && chown -R appuser:appuser /app
COPY --chown=appuser:appuser app.py ./app.py
COPY --chown=appuser:appuser .streamlit ./.streamlit
COPY --chown=appuser:appuser sql ./sql
USER appuser
EXPOSE 8501
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)"
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
