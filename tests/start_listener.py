"""PyMOL startup script for the isolated smoke test."""

import os
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["CODEX_PYMOL_TEST_PLUGIN_ROOT"])
import pymol_plugin

pymol_plugin.start_listening(port=0)
for _ in range(100):
    sock = pymol_plugin.socket_server.socket
    if sock is not None and sock.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN):
        ready = Path(os.environ["CODEX_PYMOL_TEST_READY"])
        ready.with_suffix(".tmp").write_text(str(sock.getsockname()[1]), encoding="ascii")
        ready.with_suffix(".tmp").replace(ready)
        break
    time.sleep(0.05)
else:
    raise RuntimeError("The isolated PyMOL listener did not start.")
