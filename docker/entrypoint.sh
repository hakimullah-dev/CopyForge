#!/bin/bash
set -euo pipefail

echo "==> Running database migrations..."
alembic upgrade head

echo "==> Starting API (workers=${WORKERS:-2}, timeout=${GUNICORN_TIMEOUT:-180}s)..."
exec gunicorn app.main:app \
  --worker-class uvicorn.workers.UvicornWorker \
  --workers       "${WORKERS:-2}" \
  --bind          "0.0.0.0:8000" \
  --timeout       "${GUNICORN_TIMEOUT:-180}" \
  --graceful-timeout 30 \
  --access-logfile  "-" \
  --error-logfile   "-" \
  --log-level       "${LOG_LEVEL:-info}"
