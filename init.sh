#!/usr/bin/env bash
# AgentOps dev startup — venv + editable install, then run.
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -q -e '.[dev]'

echo "AgentOps ready. Run 'agentops' to launch, or 'pytest' to test."
