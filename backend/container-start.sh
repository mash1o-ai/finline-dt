#!/bin/sh
set -eu
/app/.venv/bin/python -m app migrate
exec /app/.venv/bin/python -m uvicorn app.main:local_app --factory \
  --host 0.0.0.0 --port 8000 --no-access-log
