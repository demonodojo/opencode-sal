#!/usr/bin/env python3
"""Memoria de usuario: CLI, herramienta `memory` y entrada en el prompt de otra sesión."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/linux/bin/supercoder"
PORT = 7489


def cli(home, *args):
    env = {**os.environ, "SUPERCODER_HOME": str(home)}
    return subprocess.run([str(BIN), "memory", *args], env=env, text=True, capture_output=True)


def run_model(proj, home, guion, rec, prompt):
    rec.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "RECORD_DIR": str(rec), "SOSO_LLM_API_KEY": "test",
           "SUPERCODER_HOME": str(home)}
    mock = subprocess.Popen([sys.executable, str(ROOT / "tests/mock_llm.py"), str(PORT), str(guion)], env=env)
    try:
        time.sleep(0.6)
        p = subprocess.run([str(BIN), "run", "--format", "json", "--yes", prompt],
                           cwd=proj, env=env, capture_output=True, text=True, timeout=60)
    finally:
        mock.terminate()
        mock.wait(timeout=5)
    events = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
    return p, events


with tempfile.TemporaryDirectory(prefix="supercoder-memory-") as tmp:
    tmp = Path(tmp)
    home = tmp / "home"
    home.mkdir()
    proj = tmp / "proj"
    (proj / ".git").mkdir(parents=True)
    (proj / "supercoder.json").write_text(json.dumps({"models": {"soso-coder": {"port": PORT}}}))

    assert cli(home, "add", "Prefiere respuestas breves").returncode == 0
    assert cli(home, "add", "Prefiere respuestas breves").returncode == 0
    assert "ya estaba" in cli(home, "add", "Prefiere respuestas breves").stdout
    listed = cli(home).stdout
    assert listed.count("Prefiere respuestas breves") == 1, listed
    assert "Prefiere respuestas breves" in cli(home, "search", "breves").stdout
    assert "1 entradas borradas" in cli(home, "remove", "breves").stdout
    assert "Prefiere respuestas breves" not in cli(home).stdout

    # La herramienta guarda y otra sesión lo ve en el prompt de sistema.
    first = tmp / "guion1.json"
    first.write_text(json.dumps({"steps": [
        {"type": "tool_calls", "name": "memory",
         "arguments": {"action": "add", "text": "El usuario programa en Sal", "tags": "preferencias"}},
        {"type": "content", "text": "guardado"},
    ]}))
    p1, ev1 = run_model(proj, home, first, tmp / "rec1", "recuerda que programo en Sal")
    assert p1.returncode == 0, p1.stderr
    assert "Saved to user memory" in json.dumps(ev1, ensure_ascii=False)
    assert "El usuario programa en Sal" in (home / "memory.jsonl").read_text()

    second = tmp / "guion2.json"
    second.write_text(json.dumps({"steps": [{"type": "content", "text": "vale"}]}))
    p2, _ = run_model(proj, home, second, tmp / "rec2", "hola")
    assert p2.returncode == 0, p2.stderr
    req = json.loads(sorted((tmp / "rec2").glob("peticion-*.json"))[0].read_text())
    system = "\n".join(m.get("content", "") for m in req["messages"] if m.get("role") == "system")
    assert "# User memory" in system, system[-800:]
    assert "El usuario programa en Sal" in system

print("OK memoria: CLI, herramienta memory y prompt entre sesiones")
