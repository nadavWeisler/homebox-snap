#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created .env — set HOMEBOX_URL and HOMEBOX_API_KEY before adding items."
fi

exec .venv/bin/uvicorn backend.main:app --reload --host 0.0.0.0 --port "${PORT:-8088}"
