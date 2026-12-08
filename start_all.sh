#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 backend/app.py &
backend_pid=$!
trap 'kill "$backend_pid" 2>/dev/null || true' EXIT
python3 -m http.server "${ATHENURA_FRONTEND_PORT:-3000}" --bind "${ATHENURA_FRONTEND_HOST:-127.0.0.1}" --directory frontend
