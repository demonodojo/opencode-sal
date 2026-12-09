#!/usr/bin/env python3
"""Temas, atajos y notificaciones de la TUI (fase 4.6): /theme, "keys" y "notify"."""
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


with tempfile.TemporaryDirectory(prefix="supercoder-theme-test-") as temp:
    tmp = Path(temp)
    script = tmp / "script.json"
    script.write_text(json.dumps({"steps": [{"type": "content", "text": "respuesta uno"}]}))
    state = mock.MockState(mock.load_guion(script), tmp / "record")
    server = HTTPServer(("127.0.0.1", 0), mock.make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (tmp / "supercoder.json").write_text(json.dumps({
        "models": {"soso-coder": {"port": server.server_port}},
        "theme": "mono",
        "keys": {"cancel": "ctrl-x"},
        "notify": "osc",
    }))
    home = tmp / "home"
    env = dict(
        os.environ,
        SUPERCODER_HOME=str(home),
        SOSO_LLM_API_KEY="test-key",
        TERM="xterm",
        VISUAL="",
        EDITOR="",
    )
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 100, 0, 0))
    process = subprocess.Popen([sys.argv[1]], stdin=slave, stdout=slave, stderr=slave, cwd=tmp, env=env)
    os.close(slave)
    try:
        receive(master, b"\x1b[23;5H")
        # El tema de la configuración se vuelca al fichero que leen las funciones de dibujo.
        theme_file = home / "tui-theme"
        for _ in range(50):
            if theme_file.exists() and "0 0 0 0 0 0" in theme_file.read_text():
                break
            time.sleep(0.1)
        assert "0 0 0 0 0 0" in theme_file.read_text(), theme_file.read_text()
        keys_file = home / "tui-keys"
        assert "cancel 24" in keys_file.read_text(), keys_file.read_text()
        # Ctrl-X sale con el aviso de la primera pulsación (antes era Ctrl-C).
        os.write(master, b"\x18")
        receive(master, b"Ctrl-C otra vez para salir")
        os.write(master, b"\x18")
        assert process.wait(timeout=10) == 0
        # Un arranque nuevo para probar /theme y la notificación OSC al terminar el turno.
        master2, slave2 = pty.openpty()
        fcntl.ioctl(slave2, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 100, 0, 0))
        process2 = subprocess.Popen(
            [sys.argv[1]], stdin=slave2, stdout=slave2, stderr=slave2, cwd=tmp, env=env
        )
        os.close(slave2)
        try:
            receive(master2, b"\x1b[23;5H")
            os.write(master2, b"/theme solarized\n")
            receive(master2, b"tema: solarized")
            assert "37 64 33 136 160 245" in theme_file.read_text(), theme_file.read_text()
            os.write(master2, b"/theme nope\n")
            receive(master2, b"tema desconocido")
            os.write(master2, b"hola\n")
            receive(master2, b"respuesta uno")
            receive(master2, b"]9;turno terminado")
            os.write(master2, b"exit\n")
            assert process2.wait(timeout=10) == 0
        finally:
            if process2.poll() is None:
                process2.kill()
                process2.wait()
            os.close(master2)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        os.close(master)
        server.shutdown()
        server.server_close()
print("OK: temas, atajos y notificaciones de la TUI")
