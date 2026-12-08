#!/usr/bin/env python3
"""Comandos propios en la TUI: /NOMBRE se completa con Tab, expande $ARGUMENTS y ejecuta !comando."""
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


def receive(fd, needle, timeout=15):
    out = b""
    deadline = time.monotonic() + timeout
    while needle not in out and time.monotonic() < deadline:
        if select.select([fd], [], [], 0.1)[0]:
            out += os.read(fd, 65536)
    assert needle in out, (needle, out[-2000:])
    return out


with tempfile.TemporaryDirectory(prefix="supercoder-cmd-test-") as temp:
    tmp = Path(temp)
    commands = tmp / ".agents/commands"
    commands.mkdir(parents=True)
    (commands / "revisar.md").write_text(
        "---\ndescription: Revisar un fichero\n---\n"
        "Revisa $ARGUMENTS y confirma.\n!echo SALIDA-DE-SHELL\n"
    )
    script = tmp / "script.json"
    script.write_text(json.dumps({"steps": [{"type": "content", "text": "respuesta terminada"}]}))
    state = mock.MockState(mock.load_guion(script), tmp / "record")
    server = HTTPServer(("127.0.0.1", 0), mock.make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (tmp / "supercoder.json").write_text(
        json.dumps({"models": {"soso-coder": {"port": server.server_port}}})
    )
    editor = tmp / "editor.sh"
    editor.write_text("#!/bin/sh\nprintf 'mensaje desde el editor\\n' > \"$1\"\n")
    editor.chmod(0o755)
    env = dict(
        os.environ,
        SUPERCODER_HOME=str(tmp / "home"),
        SOSO_LLM_API_KEY="test-key",
        TERM="xterm",
        VISUAL="",
        EDITOR=str(editor),
    )
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 100, 0, 0))
    process = subprocess.Popen([sys.argv[1]], stdin=slave, stdout=slave, stderr=slave, cwd=tmp, env=env)
    os.close(slave)
    try:
        receive(master, b"\x1b[23;5H")
        os.write(master, b"/revis")
        receive(master, b"/revi")
        os.write(master, b"\t")
        receive(master, b"/revisar")
        os.write(master, b" src/x.sal\n")
        receive(master, b"respuesta terminada", timeout=15)
        req = json.loads((tmp / "record/peticion-01.json").read_text())
        user = [m for m in req["messages"] if m["role"] == "user"][-1]
        text = user["content"] if isinstance(user["content"], str) else json.dumps(user["content"])
        assert "Revisa src/x.sal y confirma." in text, text
        assert "SALIDA-DE-SHELL" in text, "no se ejecutó la línea !comando"
        os.write(master, b"/mode full\n")
        receive(master, b"modo: full")
        os.write(master, b"/mode\n")
        receive(master, b"modo: full")
        os.write(master, b"/editor\n")
        receive(master, b"mensaje desde el editor")
        receive(master, b"respuesta terminada", timeout=15)
        req2 = json.loads((tmp / "record/peticion-02.json").read_text())
        user2 = [m for m in req2["messages"] if m["role"] == "user"][-1]
        text2 = user2["content"] if isinstance(user2["content"], str) else json.dumps(user2["content"])
        assert "mensaje desde el editor" in text2, text2
        os.write(master, b"exit\n")
        assert process.wait(timeout=10) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        os.close(master)
        server.shutdown()
        server.server_close()
print("OK: comandos propios con Tab, $ARGUMENTS y !comando")
