#!/usr/bin/env bash
# Start backend (127.0.0.1:8000) and frontend (127.0.0.1:3000). Ctrl+C stops both.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export NEXT_TELEMETRY_DISABLED=1

(cd "$ROOT/backend" && uv run python -m app) &
BACKEND_PID=$!
(cd "$ROOT/frontend" && npm run dev) &
FRONTEND_PID=$!

trap 'kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true' INT TERM EXIT
echo "DPRS: buka http://127.0.0.1:3000 (API: http://127.0.0.1:8000/api/v1/docs)"
wait
