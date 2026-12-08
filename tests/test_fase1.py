#!/usr/bin/env python3
"""Fase 1 del roadmap: secretos denegados, AGENTS.md jerárquico, doom loop y undo/redo."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/linux/bin/supercoder"
PORT = 7490


def cli(home, cwd, *args):
    env = {**os.environ, "SUPERCODER_HOME": str(home)}
    return subprocess.run([str(BIN), *args], cwd=cwd, env=env, text=True, capture_output=True)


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


with tempfile.TemporaryDirectory(prefix="supercoder-fase1-") as tmp:
    tmp = Path(tmp)
    home = tmp / "home"
    home.mkdir()

    # --- secretos: .env denegado, plantilla permitida
    sec = tmp / "secrets"
    sec.mkdir()
    (sec / ".env").write_text("TOKEN=abc\n")
    (sec / ".env.example").write_text("TOKEN=abc\n")
    r = cli(home, sec, "tool", "read", '{"path":".env"}', "--yes")
    assert r.returncode != 0 and "secrets" in r.stdout, r.stdout
    r = cli(home, sec, "tool", "read", '{"path":".env.example"}', "--yes")
    assert r.returncode == 0 and "TOKEN=abc" in r.stdout, r.stdout
    r = cli(home, sec, "tool", "bash", '{"command":"cat .env"}', "--yes")
    assert r.returncode != 0 and "secrets" in r.stdout, r.stdout

    # --- AGENTS.md desde la raíz hasta el cwd, con imports
    proj = tmp / "repo"
    (proj / ".git").mkdir(parents=True)
    (proj / "docs").mkdir()
    (proj / "sub").mkdir()
    (proj / "AGENTS.md").write_text("ROOT RULE\n@docs/extra.md\n")
    (proj / "docs/extra.md").write_text("EXTRA RULE\n")
    (proj / "sub/AGENTS.md").write_text("SUB RULE\n")
    (proj / "sub/supercoder.json").write_text(json.dumps({"models": {"soso-coder": {"port": PORT}}}))
    guion = tmp / "guion.json"
    guion.write_text(json.dumps({"steps": [{"type": "content", "text": "ok"}]}))
    p, _ = run_model(proj / "sub", home, guion, tmp / "rec", "hola")
    assert p.returncode == 0, p.stderr
    req = json.loads(sorted((tmp / "rec").glob("peticion-*.json"))[0].read_text())
    system = "\n".join(m.get("content", "") for m in req["messages"] if m.get("role") == "system")
    assert "ROOT RULE" in system and "EXTRA RULE" in system and "SUB RULE" in system, system[-900:]
    assert system.index("ROOT RULE") < system.index("SUB RULE"), "el cwd debe ir al final"

    # --- doom loop: la tercera llamada idéntica no se ejecuta
    (proj / "sub/f.txt").write_text("x\n")
    doom = tmp / "doom.json"
    call = {"type": "tool_calls", "name": "read", "arguments": {"filePath": "f.txt"}}
    doom.write_text(json.dumps({"steps": [call, call, call, {"type": "content", "text": "fin"}]}))
    p, events = run_model(proj / "sub", home, doom, tmp / "rec2", "lee f.txt")
    assert p.returncode == 0, p.stderr
    tools = [e for e in events if e["type"] == "tool_use" and e["part"]["state"]["status"] != "running"]
    assert len(tools) == 3, tools
    assert tools[2]["part"]["state"]["status"] == "error", tools[2]
    assert "Blocked" in json.dumps(tools[2], ensure_ascii=False)

    # --- undo y redo del turno que reescribe el fichero
    (proj / "sub/a.txt").write_text("uno\n")
    write = tmp / "write.json"
    write.write_text(json.dumps({"steps": [
        {"type": "tool_calls", "name": "write", "arguments": {"filePath": "a.txt", "content": "dos\n"}},
        {"type": "content", "text": "hecho"},
    ]}))
    p, _ = run_model(proj / "sub", home, write, tmp / "rec3", "cambia a.txt")
    assert p.returncode == 0, p.stderr
    assert (proj / "sub/a.txt").read_text() == "dos\n"
    assert cli(home, proj / "sub", "undo", "--session", "default").returncode == 0
    assert (proj / "sub/a.txt").read_text() == "uno\n", "undo no restauró el fichero"
    assert cli(home, proj / "sub", "redo", "--session", "default").returncode == 0
    assert (proj / "sub/a.txt").read_text() == "dos\n", "redo no reaplicó el cambio"

print("OK fase 1: secretos, AGENTS.md jerárquico, doom loop y undo/redo")
