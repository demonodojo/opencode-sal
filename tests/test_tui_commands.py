#!/usr/bin/env python3
"""Comandos de la TUI: /NOMBRE con Tab, $ARGUMENTS y !comando, /editor, /btw y /summary."""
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
    script.write_text(json.dumps({"steps": [
        {"type": "content", "text": "respuesta uno"},
        {"type": "content", "text": "respuesta dos"},
        {"type": "content", "text": "respuesta tres"},
        {"type": "content", "text": "respuesta cuatro"},
    ]}))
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
        receive(master, b"respuesta uno", timeout=15)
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
        receive(master, b"respuesta dos", timeout=15)
        req2 = json.loads((tmp / "record/peticion-02.json").read_text())
        user2 = [m for m in req2["messages"] if m["role"] == "user"][-1]
        text2 = user2["content"] if isinstance(user2["content"], str) else json.dumps(user2["content"])
        assert "mensaje desde el editor" in text2, text2
        # /btw: consulta lateral en una sesión aparte, sin el historial del turno principal.
        os.write(master, b"/btw \xc2\xbfqu\xc3\xa9 es esto?\n")
        receive(master, b"respuesta tres", timeout=20)
        req3 = json.loads((tmp / "record/peticion-03.json").read_text())
        roles3 = [m["role"] for m in req3["messages"]]
        assert roles3.count("user") == 1, roles3
        assert "mensaje desde el editor" not in json.dumps(req3["messages"]), req3["messages"]
        # /summary: resumen sobre una copia de la sesión, con el contexto ya presente.
        os.write(master, b"/summary\n")
        receive(master, b"respuesta cuatro", timeout=20)
        req4 = json.loads((tmp / "record/peticion-04.json").read_text())
        assert "mensaje desde el editor" in json.dumps(req4["messages"]), req4["messages"]
        assert "Objetivo, Hecho, Ficheros" in json.dumps(req4["messages"]), req4["messages"]
        # Las sesiones temporales no quedan guardadas.
        sessions = [p.name for p in (tmp / "home/sessions").iterdir()]
        assert len(sessions) == 1, sessions
        main_msgs = (tmp / "home/sessions" / sessions[0] / "messages.json").read_text()
        assert "respuesta tres" not in main_msgs, main_msgs
        assert "respuesta cuatro" not in main_msgs, main_msgs
        os.write(master, b"exit\n")
        assert process.wait(timeout=10) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        os.close(master)
        server.shutdown()
        server.server_close()
print("OK: comandos propios, /editor, /btw y /summary")
