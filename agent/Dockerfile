FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY pyproject.toml ./
COPY aphelion ./aphelion
RUN pip install . && useradd --create-home --uid 10001 app

USER app
# Cloud Run sets $PORT (default 8080).
CMD ["sh", "-c", "exec uvicorn aphelion.api:app --host 0.0.0.0 --port ${PORT:-8080}"]
