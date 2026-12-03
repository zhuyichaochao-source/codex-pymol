"""Exercise the shipped tools over MCP stdio against a fresh, real PyMOL process."""

import argparse
import asyncio
import base64
import json
import os
import secrets
import struct
import subprocess
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
TOOLS = {"inspect_scene", "inspect_selection", "load_structure", "style_selection",
         "focus_selection", "measure_distance", "preview_scene"}


async def exercise(port, token, preview, workdir):
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "server.py")],
        env={"PYMOL_MCP_PORT": port, "PYMOL_MCP_TOKEN": token},
    )
    async with stdio_client(params) as (read, write), ClientSession(
        read, write, read_timeout_seconds=timedelta(seconds=75)
    ) as session:
        await session.initialize()
        print("Connected to the MCP server.", flush=True)
        assert {tool.name for tool in (await session.list_tools()).tools} == TOOLS

        async def call(name, **kwargs):
            result = await session.call_tool(name, kwargs)
            assert not result.isError, (name, result.content)
            return json.loads(result.content[0].text)

        async def fails(name, reason, **kwargs):
            result = await session.call_tool(name, kwargs)
            assert result.isError and reason.lower() in result.content[0].text.lower(), result.content

        assert (await call("inspect_scene"))["objects"] == []
        path = str(ROOT / "examples" / "two_chains.pdb")
        loaded = await call("load_structure", path=path, object_name="demo")
        assert loaded == {"object": "demo", "atoms": 12, "chains": ["A", "B"], "states": 1}
        await fails("load_structure", "already used", path=path, object_name="demo")
        chain_a = "demo and chain A"
        chain_b = "demo and chain B"
        selection = await call("inspect_selection", selection=chain_a)
        assert selection == {"selection": chain_a, "atoms": 8, "chains": ["A"], "objects": ["demo"]}
        await fails("style_selection", "no atoms", selection="demo and chain Z", color="red")
        await fails("style_selection", "unknown", selection=chain_a, color="invalid_color_name")
        style = await call("style_selection", selection=chain_a, representation="sticks",
                           replace_representation=True, color="cyan")
        assert style["atoms"] == style["atoms_with_representation"] == style["atoms_with_color"] == 8
        # Recolor a selection whose membership depends on its original color.
        style = await call("style_selection", selection="demo and color cyan", color="marine")
        assert style["atoms"] == style["atoms_with_color"] == 8
        assert (await call("inspect_selection", selection="demo and color cyan"))["atoms"] == 0
        assert (await call("inspect_selection", selection="demo and color marine"))["atoms"] == 8
        style = await call("style_selection", selection=chain_b, representation="spheres",
                           replace_representation=True, color="orange")
        assert style["atoms"] == style["atoms_with_representation"] == style["atoms_with_color"] == 4
        endpoints = {"atom1": chain_a + " and resi 1 and name CA",
                     "atom2": chain_b + " and resi 1 and name CA"}
        measurement = await call("measure_distance", **endpoints)
        assert measurement["state"] == 1 and abs(measurement["angstrom"] - 5) < 1e-5
        await fails("measure_distance", "found 8", atom1=chain_a, atom2=endpoints["atom2"])
        await fails("measure_distance", "found 0", atom1="demo and chain Z", atom2=endpoints["atom2"])
        view = await call("focus_selection", selection="demo")
        assert view["atoms"] == 12 and len(view["view"]) == 18
        image = await session.call_tool("preview_scene", {"width": 480, "height": 320})
        assert not image.isError, image.content
        block = image.content[0]
        assert block.type == "image" and block.mimeType == "image/png"
        data = base64.b64decode(block.data, validate=True)
        assert data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == (480, 320)
        if preview:
            with preview.open("xb") as output:
                output.write(data)
        scene = await call("inspect_scene")
        assert scene["objects"] == [{"name": "demo", "type": "object:molecule"}]
        assert scene["selections"] == []

        # In state 2 the B:1 CA moves from y=5 to y=9. Both endpoints retain their identities.
        pdb = Path(path).read_text(encoding="ascii").split("ATOM", 1)[1].split("END")[0]
        frame1 = "ATOM" + pdb
        frame2 = frame1.replace("   0.000   5.000   0.000", "   0.000   9.000   0.000")
        ensemble = workdir / "ensemble.pdb"
        ensemble.write_text(f"MODEL        1\n{frame1}ENDMDL\nMODEL        2\n{frame2}ENDMDL\nEND\n",
                            encoding="ascii")
        loaded = await call("load_structure", path=str(ensemble), object_name="frames")
        assert loaded["states"] == 2 and loaded["atoms"] == 12
        second = {key: value.replace("demo", "frames") for key, value in endpoints.items()}
        measurement2 = await call("measure_distance", **second, state=2)
        assert measurement2["state"] == 2 and abs(measurement2["angstrom"] - 9) < 1e-5

        cif = workdir / "atom.mmcif"
        cif.write_text("data_one\nloop_\n" + "\n".join("_atom_site." + field for field in
                       "group_PDB id type_symbol label_atom_id label_alt_id label_comp_id "
                       "label_asym_id label_entity_id label_seq_id Cartn_x Cartn_y Cartn_z "
                       "occupancy B_iso_or_equiv auth_seq_id auth_asym_id pdbx_PDB_model_num".split())
                       + "\nATOM 1 C CA . GLY A 1 1 0 0 0 1 10 1 A 1\n", encoding="ascii")
        loaded = await call("load_structure", path=str(cif), object_name="cif_example")
        assert loaded == {"object": "cif_example", "atoms": 1, "chains": ["A"], "states": 1}
        print(f"PASS: 7 MCP tools, chains A/B, 12 atoms, distance {measurement['angstrom']:.2f} Å, "
              f"{len(data)} PNG bytes, rejection, mmCIF and multi-state checks.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pymol-python", required=True, type=Path, help="Interpreter that imports pymol")
    parser.add_argument("--plugin-root", required=True, type=Path, help="Checkout containing pymol_plugin/")
    parser.add_argument("--gui", action="store_true", help="Use an isolated desktop window")
    parser.add_argument("--preview", type=Path, help="Write the returned PNG to a new file")
    args = parser.parse_args()
    token = secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory() as tmp:
        ready = Path(tmp) / "port"
        log = Path(tmp) / "pymol.log"
        env = dict(os.environ, PYMOL_MCP_TOKEN=token,
                   CODEX_PYMOL_TEST_READY=str(ready),
                   CODEX_PYMOL_TEST_PLUGIN_ROOT=str(args.plugin_root.resolve()))
        flags = "-qk" if args.gui else "-cqkK"
        argv = [str(args.pymol_python.resolve()), "-m", "pymol", flags, str(ROOT / "tests/start_listener.py")]
        with log.open("wb") as out:
            process = subprocess.Popen(argv, cwd=tmp, env=env, stdout=out, stderr=out)
        try:
            timeout = time.monotonic() + 35
            while not ready.exists():
                if process.poll() is not None or time.monotonic() > timeout:
                    raise RuntimeError("PyMOL startup failed:\n" + log.read_text(errors="replace"))
                time.sleep(.1)
            print("Isolated PyMOL listener is ready.", flush=True)
            asyncio.run(exercise(ready.read_text(encoding="ascii"), token, args.preview, Path(tmp)))
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
