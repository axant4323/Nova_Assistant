#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Starting NOVA Core backend (live mode)..."
cd "$ROOT_DIR/backend"
NOVA_SIMULATOR_MODE=false .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 &
echo $! > /tmp/nova-backend.pid

echo "Starting NOVA Dashboard..."
cd "$ROOT_DIR/dashboard"
npm run dev &
echo $! > /tmp/nova-dashboard.pid

echo "Starting Ubuntu Notification Mirror..."
python3 "$ROOT_DIR/scripts/notification_mirror.py" &
echo $! > /tmp/nova-mirror.pid

echo "NOVA started. Backend: http://0.0.0.0:8000 | Dashboard: http://localhost:5173"
