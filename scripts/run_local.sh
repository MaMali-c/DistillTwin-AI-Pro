#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
if [ ! -x .venv/bin/python ]; then
  echo "First install: python3 -m venv .venv"
  echo "Then: .venv/bin/python -m pip install -e '.[dev,api,solver,reports]'"
  exit 1
fi
echo "Open http://127.0.0.1:8003/ in your browser. Keep this terminal open. Ctrl+C stops the server."
exec .venv/bin/python -m uvicorn distilltwin.api:app --host 127.0.0.1 --port 8003
