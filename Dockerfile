# ---------- base ----------
FROM python:3.10-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

# ---------- dev ----------
FROM base AS dev
RUN pip install uvicorn[standard] pytest httpx

# ---------- prod ----------
FROM base AS prod
RUN pip install gunicorn uvicorn[standard]
