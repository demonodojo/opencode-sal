#!/usr/bin/env python3
"""Cliente LSP: diagnósticos tras editar con un servidor simulado."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/linux/bin/supercoder"
MOCK = ROOT / "tests/mock_lsp.py"


def cli(cwd, home, *args):
    env = {**os.environ, "SUPERCODER_HOME": str(home)}
    return subprocess.run([str(BIN), *args], cwd=cwd, env=env, text=True, capture_output=True, timeout=60)


with tempfile.TemporaryDirectory(prefix="supercoder-lsp-") as tmp:
    tmp = Path(tmp)
    home = tmp / "home"
    home.mkdir()
    work = tmp / "work"
    work.mkdir()
    (work / "supercoder.json").write_text(json.dumps({
        "model": "soso-coder",
        "lsp": {"*.txt": {"command": [sys.executable or "python3", str(MOCK)]}},
    }))

    r = cli(work, home, "tool", "write", '{"filePath":"a.txt","content":"hola\\n"}')
    assert r.returncode == 0, (r.stdout, r.stderr)
    assert "LSP a.txt" in r.stdout and "mock: algo va mal" in r.stdout, r.stdout

    # Sin LSP configurado no se arranca ningún servidor ni se añade ruido.
    plain = tmp / "plain"
    plain.mkdir()
    (plain / "supercoder.json").write_text(json.dumps({"model": "soso-coder"}))
    r = cli(plain, home, "tool", "write", '{"filePath":"b.txt","content":"hola\\n"}')
    assert r.returncode == 0 and "LSP" not in r.stdout, r.stdout

print("OK test_lsp")
