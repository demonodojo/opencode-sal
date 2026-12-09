#!/usr/bin/env python3
"""Fase 4: subagentes en segundo plano (`task` con `background: true`)."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/linux/bin/supercoder"

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("mock_llm", ROOT / "tests/mock_llm.py")
mock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mock)


def cli(cwd, home, *args):
    env = {**os.environ, "SUPERCODER_HOME": str(home)}
    return subprocess.run([str(BIN), *args], cwd=cwd, env=env, text=True, capture_output=True, timeout=90)


with tempfile.TemporaryDirectory(prefix="supercoder-fase4-") as tmp:
    tmp = Path(tmp)
    home = tmp / "home"
    home.mkdir()
    work = tmp / "work"
    work.mkdir()

    script = tmp / "guion.json"
    script.write_text(json.dumps({"steps": [{"type": "content", "text": "informe de fondo"}] * 10}))
    state = mock.MockState(mock.load_guion(script), tmp / "rec")
    server = HTTPServer(("127.0.0.1", 0), mock.make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        (work / "supercoder.json").write_text(
            json.dumps({"models": {"soso-coder": {"port": server.server_port}}})
        )

        # --- background: la llamada vuelve sin esperar al subagente
        t0 = time.monotonic()
        r = cli(
            work,
            home,
            "tool",
            "task",
            json.dumps(
                {
                    "description": "prueba de fondo",
                    "prompt": "investiga el asunto",
                    "subagent_type": "general",
                    "background": True,
                }
            ),
        )
        elapsed = time.monotonic() - t0
        assert r.returncode == 0, (r.stdout, r.stderr)
        assert "started in the background as bg-" in r.stdout, r.stdout
        assert elapsed < 10, f"la llamada esperó al subagente ({elapsed:.1f} s)"

        bgdir = home / "sessions/tool/bg"
        code = None
        deadline = time.time() + 30
        while time.time() < deadline:
            found = list(bgdir.glob("*.code")) if bgdir.exists() else []
            if found:
                code = found[0]
                break
            time.sleep(0.2)
        assert code is not None, list(bgdir.iterdir()) if bgdir.exists() else "sin carpeta bg"
        assert code.read_text().strip() == "0", code.read_text()
        task_id = code.name[: -len(".code")]
        raw = (bgdir / f"{task_id}.raw").read_text()
        assert "informe de fondo" in raw, raw[-500:]
        meta = json.loads((bgdir / f"{task_id}.json").read_text())
        assert meta["kind"] == "general" and meta["description"] == "prueba de fondo", meta
        assert (home / f"sessions/tool-task-{task_id}/messages.json").exists()
        assert not (bgdir / f"{task_id}.seen").exists()
        assert not (bgdir / f"{task_id}.given").exists()

        # --- el siguiente turno recibe el informe y lo marca como entregado
        r = cli(work, home, "run", "--format", "json", "--session", "tool", "--continue", "--mode", "read-only", "--", "hola")
        assert r.returncode == 0, (r.stdout, r.stderr)
        assert (bgdir / f"{task_id}.given").exists()
        last = json.loads(sorted((tmp / "rec").glob("peticion-*.json"))[-1].read_text())
        users = [m for m in last["messages"] if m["role"] == "user"]
        assert "informe de fondo" in users[-1]["content"], users[-1]
        assert "Background tasks that finished" in users[-1]["content"], users[-1]

        # --- no se repite en turnos posteriores
        r = cli(work, home, "run", "--format", "json", "--session", "tool", "--continue", "--mode", "read-only", "--", "otra")
        assert r.returncode == 0, (r.stdout, r.stderr)
        last = json.loads(sorted((tmp / "rec").glob("peticion-*.json"))[-1].read_text())
        assert json.dumps(last["messages"]).count("Background tasks that finished") == 1
    finally:
        server.shutdown()
        server.server_close()

print("OK test_fase4 (subagentes en segundo plano)")
