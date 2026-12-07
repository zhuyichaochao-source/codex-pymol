[中文说明](README.zh-CN.md)

# Codex control for PyMOL

Control the current PyMOL desktop session from Codex. A project skill and seven MCP tools inspect objects and selections, load PDB/mmCIF structures, change colors and representations, frame selections, measure distances and return PNG previews. The desktop bridge is provided by [Agentic PyMOL](https://github.com/Arcadia-Science/agentic-pymol).

## Install on Linux

On Ubuntu 24.04, install the prerequisites and run the installer from this checkout:

```bash
sudo apt update
sudo apt install git python3-venv
conda create -y -n codex-pymol-desktop -c conda-forge python=3.11 pymol-open-source=3.1
git clone https://github.com/zhuyichaochao-source/codex-pymol.git
cd codex-pymol
bash install-linux.sh
```

With Conda installed, launch PyMOL using `conda run -n codex-pymol-desktop pymol` and paste the printed `run /absolute/path/to/start_bridge.py` command into its command line. Repeat this step when reopening PyMOL. Open this repository as a trusted project in Codex and start a chat. Try “Use $pymol-control to load examples/two_chains.pdb as demo, color chain A blue, and measure the distance between residue 1 CA in chains A and B.” The expected distance is 5.00 Å.

The installer creates a local virtual environment and project MCP configuration. Keep the checkout in place. The bridge listens on localhost port 9877. No separate model API key is needed. [Windows installation instructions (Chinese)](README.zh-CN.md)

## Verify on Linux

```bash
.venv/bin/python tests/smoke.py --pymol-python "$(conda run -n codex-pymol-desktop python -c 'import sys; print(sys.executable)')" --plugin-root .venv/agentic-pymol
```

The smoke test starts its own PyMOL process and verifies all seven tools over MCP, including image return, duplicate names, empty selections, mmCIF and multi-state distances.
