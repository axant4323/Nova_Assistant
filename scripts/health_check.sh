#!/usr/bin/env bash
set -euo pipefail

curl -sf http://localhost:8000/health && echo ""
curl -sf http://localhost:8000/ready && echo ""

