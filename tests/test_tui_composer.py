#!/usr/bin/env python3
"""Compositor de la TUI: ayuda, Ctrl-W/Ctrl-U, historial con flechas y eco durante un turno."""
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


def drain(fd, quiet=0.4, timeout=6):
    """Lee hasta que el proceso deja de escribir durante `quiet` segundos."""
    out = b""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if select.select([fd], [], [], quiet)[0]:
            out += os.read(fd, 65536)
        else:
            break
    return out


with tempfile.TemporaryDirectory(prefix="supercoder-composer-test-") as temp:
    tmp = Path(temp)
    state = mock.MockState({"steps": [{"type": "content", "text": "terminado"}, {"type": "content", "text": "terminado"}, {"type": "content", "text": "terminado"}]}, tmp / "record")
    base = mock.make_handler(state)

    class Slow(base):
        """Mock lento: deja la TUI en medio de un turno para teclear."""

        def do_POST(self):
            time.sleep(4)
            super().do_POST()

    server = HTTPServer(("127.0.0.1", 0), Slow)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (tmp / "supercoder.json").write_text(json.dumps({"models": {"soso-coder": {"port": server.server_port}}}))
    env = dict(os.environ, SUPERCODER_HOME=str(tmp / "home"), SOSO_LLM_API_KEY="test-key", TERM="xterm")
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 100, 0, 0))
    process = subprocess.Popen([sys.argv[1]], stdin=slave, stdout=slave, stderr=slave, cwd=tmp, env=env)
    os.close(slave)
    try:
        start = receive(master, b"\x1b[23;5H")
        assert "escribe tu petición…".encode() in start, start[-1500:]

        os.write(master, b"hola mundo")
        receive(master, b"hola mundo")
        os.write(master, b"\x17")  # Ctrl-W: borra la palabra anterior
        after_word = drain(master)
        assert b"mundo" not in after_word, after_word[-1500:]
        assert b"\xe2\x9d\xaf\x1b[0m hola" in after_word, after_word[-1500:]

        os.write(master, b"\x15")  # Ctrl-U: borra la línea entera
        after_line = drain(master)
        assert "escribe tu petición…".encode() in after_line, after_line[-1500:]

        os.write(master, b"hola\n")
        receive(master, b"\xe2\x9d\xaf\x1b[0m hola", timeout=3)
        time.sleep(0.6)
        os.write(master, b"abc")
        try:
            receive(master, b"\xe2\x9d\xaf\x1b[0m abc", timeout=6)
        except AssertionError as exc:
            raise AssertionError(("lo tecleado durante el turno debe verse", exc))
        os.write(master, b"\x1b[A")  # una flecha no debe acabar como texto
        receive(master, b"terminado", timeout=15)
        time.sleep(1.0)  # el turno termina al llegar el último evento
        drain(master)
        os.write(master, b"\n")
        second_path = tmp / "record/peticion-02.json"
        deadline = time.monotonic() + 20
        while not second_path.exists() and time.monotonic() < deadline:
            time.sleep(0.2)
        assert second_path.exists(), drain(master)[-3000:]
        receive(master, b"terminado", timeout=15)
        time.sleep(0.5)

        first = json.loads((tmp / "record/peticion-01.json").read_text())
        user = [m for m in first["messages"] if m["role"] == "user"]
        assert user[-1]["content"] == "hola", user
        second = json.loads(second_path.read_text())
        user2 = [m for m in second["messages"] if m["role"] == "user"]
        assert user2[-1]["content"] == "abc", user2
        time.sleep(1.0)
        drain(master)

        # Flechas: subir recorre lo enviado (abc -> hola) y bajar vuelve y limpia; el texto
        # elegido se envía como mensaje siguiente.
        os.write(master, b"\x1b[A\x1b[A\x1b[B\x1b[B\x1b[A\x1b[A\n")
        third_path = tmp / "record/peticion-03.json"
        deadline = time.monotonic() + 20
        while not third_path.exists() and time.monotonic() < deadline:
            time.sleep(0.2)
        assert third_path.exists(), drain(master)[-3000:]
        third = json.loads(third_path.read_text())
        user3 = [m for m in third["messages"] if m["role"] == "user"]
        assert user3[-1]["content"] == "hola", user3
        receive(master, b"terminado", timeout=15)

        os.write(master, b"exit\n")
        assert process.wait(timeout=10) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        os.close(master)
        server.shutdown()
        server.server_close()
print("OK compositor: ayuda, Ctrl-W/Ctrl-U, historial con flechas y texto tecleado durante el turno")
