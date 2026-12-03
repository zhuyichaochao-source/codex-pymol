"""Codex tools for a desktop PyMOL session with the Agentic PyMOL plugin."""

import os
import re
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal
from uuid import uuid4

from agentic_pymol.client import PyMOLClient
from mcp.server.fastmcp import FastMCP, Image
from pydantic import Field

mcp = FastMCP("pymol_beta")
session_lock = Lock()
Selection = Annotated[str, Field(min_length=1)]
State = Annotated[int, Field(ge=1)]
Representation = Literal["lines", "sticks", "spheres", "cartoon", "ribbon", "surface", "mesh"]
PixelSize = Annotated[int, Field(ge=64, le=1600)]


@contextmanager
def desktop() -> Iterator:
    # Each tool owns its connection. Reopening PyMOL between requests is supported.
    with session_lock:
        client = PyMOLClient(port=int(os.environ.get("PYMOL_MCP_PORT", "9877")))

        def call(method, *args, **kwargs):
            return client.call(method, list(args), kwargs, method).value

        try:
            yield call
        finally:
            client._close()  # The pinned upstream client has no public close method.


def count_nonempty(call, selection):
    count = call("count_atoms", selection)
    if not count:
        raise ValueError(f"Selection contains no atoms: {selection}")
    return count


@mcp.tool()
def inspect_scene() -> dict:
    """Read object names/types, named selections, and the active state from the listening window."""
    with desktop() as call:
        objects = [
            {"name": name, "type": call("get_type", name)}
            for name in call("get_names", "objects")
        ]
        return {
            "objects": objects,
            "selections": call("get_names", "public_selections"),
            "state": call("get_state"),
        }


@mcp.tool()
def inspect_selection(selection: Selection = "all") -> dict:
    """Read the topology atom count, contributing molecular objects, and chain IDs. Empty is valid."""
    with desktop() as call:
        return {
            "selection": selection,
            "atoms": call("count_atoms", selection),
            "objects": call("get_object_list", f"({selection})"),
            "chains": call("get_chains", selection),
        }


@mcp.tool()
def load_structure(path: str, object_name: str) -> dict:
    """Load an absolute local .pdb, .cif or .mmcif into a new object and read back its contents."""
    source = Path(path)
    if not source.is_absolute() or not source.is_file():
        raise ValueError("Supply an absolute path to an existing local structure file.")
    formats = {".pdb": "pdb", ".cif": "cif", ".mmcif": "cif"}
    file_format = formats.get(source.suffix.lower())
    if not file_format:
        raise ValueError("Supported structure formats are .pdb, .cif and .mmcif.")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", object_name):
        raise ValueError("Use an object name beginning with a letter, followed by letters, digits or _.")
    with desktop() as call:
        def require_free_name():
            if call("get_unused_name", object_name, 0) != object_name:
                raise ValueError(f"Object name is already used or reserved: {object_name}")

        require_free_name()
        staging = "_cx_load_" + uuid4().hex
        try:
            # One file can contain several models. Keep them as states of this object.
            call("load", str(source), staging, format=file_format, multiplex=0, zoom=0)
            count = count_nonempty(call, staging)
            chains = call("get_chains", staging)
            states = call("count_states", staging)
            require_free_name()
            call("set_name", staging, object_name)
            return {"object": object_name, "atoms": count, "chains": chains, "states": states}
        finally:
            call("delete", staging)


@mcp.tool()
def style_selection(
    selection: Selection,
    representation: Representation | None = None,
    color: str | None = None,
    replace_representation: bool = False,
) -> dict:
    """Color atoms or add a representation. Set replace_representation to use show_as on this selection."""
    if representation is None and color is None:
        raise ValueError("Supply a representation, a color, or both.")
    if replace_representation and representation is None:
        raise ValueError("Replacing a representation requires a representation.")
    with desktop() as call:
        if color is not None and (
            not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", color) or call("get_color_index", color) < 0
        ):
            raise ValueError(f"Unknown PyMOL color name: {color}")
        # Freeze membership before changing color/representation-dependent selections.
        target = "_cx_style_" + uuid4().hex
        try:
            atoms = call("select", target, selection, enable=0)
            if not atoms:
                raise ValueError(f"Selection contains no atoms: {selection}")
            result = {"selection": selection, "atoms": atoms}
            if representation:
                call("show_as" if replace_representation else "show", representation, target)
                result["representation"] = representation
                result["atoms_with_representation"] = call("count_atoms", f"{target} and rep {representation}")
            if color:
                call("color", color, target)
                result["color"] = color
                result["atoms_with_color"] = call("count_atoms", f"{target} and color {color}")
            return result
        finally:
            call("delete", target)


@mcp.tool()
def focus_selection(selection: Selection, buffer: Annotated[float, Field(ge=0, le=100)] = 3.0) -> dict:
    """Frame a nonempty selection in the current view. Buffer is in angstroms."""
    with desktop() as call:
        atoms = count_nonempty(call, selection)
        call("zoom", selection, buffer=buffer, animate=0)
        return {"selection": selection, "atoms": atoms, "view": call("get_view")}


@mcp.tool()
def measure_distance(atom1: Selection, atom2: Selection, state: State | None = None) -> dict:
    """Measure two single atoms in one coordinate state. Return angstroms without creating an object."""
    with desktop() as call:
        current = state if state is not None else call("get_state")
        for selection in (atom1, atom2):
            count = call("count_atoms", selection, state=current)
            if count != 1:
                raise ValueError(f"Expected one atom in state {current}, found {count}: {selection}")
        distance = call("get_distance", atom1, atom2, state=current)
        return {"atom1": atom1, "atom2": atom2, "state": current, "angstrom": distance}


@mcp.tool()
def preview_scene(width: PixelSize = 640, height: PixelSize = 480) -> Image:
    """Ray-render the current camera and return inline PNG pixels to Codex."""
    with desktop() as call, tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "preview.png"
        call("png", str(target), width=width, height=height, ray=1, quiet=1)
        data = target.read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("PyMOL did not return a PNG image.")
        return Image(data=data, format="png")


if __name__ == "__main__":
    mcp.run(transport="stdio")
