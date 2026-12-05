#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Starting NOVA Core backend..."
cd "$ROOT_DIR/backend"
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 &
echo $! > /tmp/nova-backend.pid

echo "Starting NOVA Dashboard..."
cd "$ROOT_DIR/dashboard"
npm run dev &
echo $! > /tmp/nova-dashboard.pid

echo "NOVA started. Backend: http://localhost:8000 | Dashboard: http://localhost:5173"

