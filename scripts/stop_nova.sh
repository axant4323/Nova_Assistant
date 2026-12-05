#!/usr/bin/env bash
set -euo pipefail

for pidfile in /tmp/nova-backend.pid /tmp/nova-dashboard.pid; do
  if [[ -f "$pidfile" ]]; then
    kill "$(cat "$pidfile")" 2>/dev/null || true
    rm -f "$pidfile"
  fi
done

echo "NOVA services stopped."

