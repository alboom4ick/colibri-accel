#!/usr/bin/env bash
cd "$(dirname "$0")"; set -a; . ./.env; set +a
exec .venv/bin/python -m uvicorn agent:app --host 0.0.0.0 --port 8200
