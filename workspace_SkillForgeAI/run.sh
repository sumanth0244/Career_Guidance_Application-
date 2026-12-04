#!/usr/bin/env bash
# SkillForge AI — one-command launcher for the TECHSEIGE build.
# Installs backend deps, builds the React frontend, then serves everything
# (API + static UI) from a single FastAPI process on http://localhost:8000
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8000}"
PY="${PYTHON:-python3}"

echo "==> SkillForge AI"
echo "    root: $ROOT"
echo "    port: $PORT"

# ---------------------------------------------------------------- backend deps
echo "==> [1/3] Installing backend dependencies"
"$PY" -m pip install --quiet --disable-pip-version-check -r "$ROOT/backend/requirements.txt"

# --------------------------------------------------------------- frontend build
echo "==> [2/3] Building frontend"
if [ ! -d "$ROOT/frontend/node_modules" ]; then
  ( cd "$ROOT/frontend" && npm install --no-audit --no-fund )
fi
( cd "$ROOT/frontend" && npm run build )

# ---------------------------------------------------------------------- serve
echo "==> [3/3] Starting server on http://localhost:$PORT"
echo "    API docs: http://localhost:$PORT/docs"
echo "    Press Ctrl+C to stop."
cd "$ROOT/backend"
exec "$PY" -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
