"""Create the machine-local Codex MCP configuration for this checkout."""

import json
import sys
from pathlib import Path

import agentic_pymol.client  # Verify the selected interpreter can run the server.
from mcp.server.fastmcp import FastMCP  # noqa: F401


def main():
    root = Path(__file__).resolve().parent
    config = root / ".codex" / "config.toml"
    # Use the venv interpreter path itself, including when it is a symlink.
    python = json.dumps(sys.executable, ensure_ascii=False)
    server = json.dumps(str(root / "server.py"), ensure_ascii=False)
    entry = f"[mcp_servers.pymol_beta]\ncommand = {python}\nargs = [{server}]\n"
    config.parent.mkdir(exist_ok=True)
    try:
        with config.open("x", encoding="utf-8") as output:
            output.write(entry)
    except FileExistsError:
        if config.read_text(encoding="utf-8") != entry:
            raise SystemExit(f"Existing project config at {config}. Merge this entry manually:\n\n{entry}")
    print(f"Configured pymol_beta in {config}")


if __name__ == "__main__":
    main()
