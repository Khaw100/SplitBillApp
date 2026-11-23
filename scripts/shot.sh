#!/usr/bin/env bash
# Screenshot bukti UI ke evidence/ (butuh Playwright di venv Hermes).
set -euo pipefail
cd "$(dirname "$0")/.."
exec /home/wipiii/.hermes/hermes-agent/venv/bin/python tools/shot.py
