#!/usr/bin/env python3
"""TUI: aviso de un subagente en segundo plano cuando termina."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
from http.server import HTTPServer

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("mock_llm", root / "tests/mock_llm.py")
mock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mock)


def receive(fd, needle, timeout=20):
    out = b""
    deadline = time.monotonic() + timeout
    while needle not in out and time.monotonic() < deadline:
        if select.select([fd], [], [], 0.1)[0]:
            out += os.read(fd, 65536)
    assert needle in out, (needle, out[-2000:])
    return out


with tempfile.TemporaryDirectory(prefix="supercoder-bg-test-") as temp:
    tmp = Path(temp)
    script = tmp / "script.json"
    # El padre pide la tarea en segundo plano y el subagente (o el padre, según el orden en que
    # lleguen las peticiones al mock) recibe el mismo texto.
    steps = [{
        "type": "tool_calls",
        "name": "task",
        "arguments": {
            "description": "fondo",
            "prompt": "investiga el asunto",
            "subagent_type": "general",
            "background": True,
        },
    }] + [{"type": "content", "text": "informe de fondo"}] * 8
    script.write_text(json.dumps({"steps": steps}))
    state = mock.MockState(mock.load_guion(script), tmp / "record")
    server = HTTPServer(("127.0.0.1", 0), mock.make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (tmp / "supercoder.json").write_text(
        json.dumps({"models": {"soso-coder": {"port": server.server_port}}})
    )
    home = tmp / "home"
    env = dict(
        os.environ,
        SUPERCODER_HOME=str(home),
        SOSO_LLM_API_KEY="test-key",
        TERM="xterm",
    )
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 100, 0, 0))
    process = subprocess.Popen([sys.argv[1]], stdin=slave, stdout=slave, stderr=slave, cwd=tmp, env=env)
    os.close(slave)
    try:
        receive(master, b"\x1b[23;5H")
        os.write(master, b"lanza algo en segundo plano\n")
        receive(master, b"informe de fondo", timeout=30)
        # Al terminar el subagente, la TUI lo anuncia aunque el usuario no haya tecleado nada.
        receive(master, "tarea en segundo plano 'general'".encode(), timeout=20)
        marked = list(home.glob("sessions/*/bg/*.seen"))
        assert marked, "sin marca .seen en la sesión"
        coded = list(home.glob("sessions/*/bg/*.code"))
        assert coded and coded[0].read_text().strip() == "0", coded
        os.write(master, b"exit\n")
        assert process.wait(timeout=10) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        os.close(master)
        server.shutdown()
        server.server_close()
print("OK: aviso de subagente en segundo plano en la TUI")
