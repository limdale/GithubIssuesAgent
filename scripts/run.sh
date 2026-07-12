#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

if [ -x .venv/bin/python ]; then
  exec .venv/bin/python -m src.checker
else
  exec python3 -m src.checker
fi
