#!/usr/bin/env bash
set -euo pipefail

echo "[prod] Migraciones..."
alembic upgrade head

echo "[prod] Lanzando gunicorn (uvicorn worker)..."
exec gunicorn app.main:app \
  -k uvicorn.workers.UvicornWorker \
  -w 2 \
  -b 0.0.0.0:8000 \
  --timeout 60
