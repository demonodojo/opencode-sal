#!/usr/bin/env python3
"""Modos de sesión (read-only/ask/auto/full) y sandbox con bwrap."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/linux/bin/supercoder"


def cli(cwd, home, *args):
    env = {**os.environ, "SUPERCODER_HOME": str(home)}
    return subprocess.run([str(BIN), *args], cwd=cwd, env=env, text=True, capture_output=True, timeout=60)


with tempfile.TemporaryDirectory(prefix="supercoder-modes-") as tmp:
    tmp = Path(tmp)
    home = tmp / "home"
    home.mkdir()
    work = tmp / "work"
    work.mkdir()
    (work / "supercoder.json").write_text(json.dumps({"model": "soso-coder"}))
    (work / ".env").write_text("SECRETO=1\n")

    # --- read-only: no escribe, pero sí lee
    r = cli(work, home, "tool", "write", '{"filePath":"a.txt","content":"hola\\n"}', "--mode", "read-only")
    assert r.returncode == 1 and "read-only" in r.stdout, (r.stdout, r.stderr)
    assert not (work / "a.txt").exists()
    r = cli(work, home, "tool", "bash", '{"command":"ls"}', "--mode", "read-only")
    assert r.returncode == 0 and "supercoder.json" in r.stdout, (r.stdout, r.stderr)

    # --- ask (por defecto): un comando que escribe sin --yes se rechaza
    r = cli(work, home, "tool", "bash", '{"command":"echo hola > b.txt"}', "--mode", "ask")
    assert r.returncode == 1 and "no user is available" in r.stdout, (r.stdout, r.stderr)
    assert not (work / "b.txt").exists()

    # --- auto: escribe sin preguntar
    r = cli(work, home, "tool", "bash", '{"command":"echo hola > b.txt"}', "--mode", "auto")
    assert r.returncode == 0 and (work / "b.txt").read_text() == "hola\n", (r.stdout, r.stderr)

    # --- auto conserva la denegación de secretos
    r = cli(work, home, "tool", "bash", '{"command":"cat .env"}', "--mode", "auto")
    assert r.returncode == 1 and "secrets" in r.stdout, (r.stdout, r.stderr)

    # --- full: acceso total, también a secretos y ficheros
    r = cli(work, home, "tool", "bash", '{"command":"cat .env"}', "--mode", "full-access")
    assert r.returncode == 0 and "SECRETO=1" in r.stdout, (r.stdout, r.stderr)
    r = cli(work, home, "tool", "write", '{"filePath":"c.txt","content":"x\\n"}', "--mode", "full")
    assert r.returncode == 0 and (work / "c.txt").exists(), (r.stdout, r.stderr)

    # --- el modo por defecto puede venir de la configuración
    (work / "supercoder.json").write_text(json.dumps({"model": "soso-coder", "mode": "auto"}))
    home2 = tmp / "home2"
    home2.mkdir()
    r = cli(work, home2, "tool", "bash", '{"command":"echo cfg > d.txt"}')
    assert r.returncode == 0 and (work / "d.txt").exists(), (r.stdout, r.stderr)

    # --- sandbox: cwd escribible, raíz de solo lectura (se salta si no hay bwrap)
    if shutil.which("bwrap"):
        r = cli(work, home, "tool", "bash", '{"command":"echo box > e.txt"}', "--sandbox", "--mode", "auto")
        assert r.returncode == 0 and (work / "e.txt").read_text() == "box\n", (r.stdout, r.stderr)
        target = f"/etc/sc_sandbox_{os.getpid()}"
        r = cli(work, home, "tool", "bash", f'{{"command":"touch {target}"}}', "--sandbox", "--mode", "auto")
        assert "Permission denied" in r.stdout or "Read-only" in r.stdout, (r.stdout, r.stderr)
        assert not Path(target).exists()
    else:
        print("SKIP sandbox (bwrap no instalado)")

print("OK test_modes")
