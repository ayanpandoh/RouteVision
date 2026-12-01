#!/usr/bin/env bash
# Build the frontend if needed, then serve app + API on one port.  Usage: scripts/serve.sh [port]
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${1:-8000}"
if [ ! -d frontend/dist ]; then
  (cd frontend && npm install --no-audit --no-fund && npm run build)
fi
exec .venv/bin/uvicorn api.main:app --host 127.0.0.1 --port "$PORT"
