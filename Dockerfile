# syntax=docker/dockerfile:1
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Runtime library used by some numerical/embedding dependencies.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

# The API serves selected website pages and static assets as well as API routes.
COPY app ./app
COPY data ./data
COPY frontend-claude/ASTRA_NASA_frontend ./frontend-claude/ASTRA_NASA_frontend
COPY alembic.ini ./alembic.ini
COPY migrations ./migrations

RUN groupadd --system astra \
    && useradd --system --gid astra --home-dir /app --shell /usr/sbin/nologin astra \
    && chown -R astra:astra /app

USER astra

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '8000') + '/health', timeout=3)" || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
