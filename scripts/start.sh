#!/usr/bin/env bash
# Installs dependencies if needed, then starts the dashboard.
set -e
cd "$(dirname "$0")/.."
[[ -f .venv/bin/activate ]] && source .venv/bin/activate

python3 -c "import streamlit" 2>/dev/null || python3 -m pip install -r requirements.txt
exec python3 scripts/run_ui.py "$@"
