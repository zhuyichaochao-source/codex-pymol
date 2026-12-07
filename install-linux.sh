#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
python3 -m venv .venv
bridge=.venv/agentic-pymol
rev=aa6a3b5bf5602d8327129740f0a2cd6e6463fed7
if [[ ! -d "$bridge" ]]; then
  git clone https://github.com/Arcadia-Science/agentic-pymol.git "$bridge"
  git -C "$bridge" checkout --detach "$rev"
fi
[[ "$(git -C "$bridge" rev-parse HEAD)" == "$rev" ]] || { echo "Unexpected bridge revision" >&2; exit 1; }
.venv/bin/python -m pip install "$bridge" 'mcp>=1.28.1,<2'
.venv/bin/python configure.py
.venv/bin/python - <<'PY'
from pathlib import Path
bridge = str(Path(".venv/agentic-pymol").resolve())
Path(".venv/start_bridge.py").write_text(
    "import sys\nsys.path.insert(0, " + repr(bridge) + ")\n"
    "import pymol_plugin\npymol_plugin.start_listening()\n", encoding="utf-8")
print("Run this in the target PyMOL window:")
print("run", Path(".venv/start_bridge.py").resolve())
PY
