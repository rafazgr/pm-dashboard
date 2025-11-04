#!/usr/bin/env bash
set -euo pipefail

echo "[dev] Esperando a la DB..."
# espera simple con reintentos a través de Alembic
for i in {1..20}; do
  if alembic current >/dev/null 2>&1; then
    break
  fi
  echo "  intento $i..."; sleep 1
done

echo "[dev] Migraciones..."
alembic upgrade head

echo "[dev] Lanzando uvicorn con autoreload..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
