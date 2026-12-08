#!/usr/bin/env python3
"""Fase 2 del roadmap: MCP stdio/HTTP, CLI de MCP, hooks y formateador."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/linux/bin/supercoder"


def cli(cwd, home, *args):
    env = {**os.environ, "SUPERCODER_HOME": str(home)}
    return subprocess.run([str(BIN), *args], cwd=cwd, env=env, text=True, capture_output=True)


def write_cfg(path, cfg):
    path.write_text(json.dumps(cfg))


with tempfile.TemporaryDirectory(prefix="supercoder-fase2-") as tmp:
    tmp = Path(tmp)
    home = tmp / "home"
    home.mkdir()

    # --- MCP stdio: alta en la configuración, listado y llamada a una herramienta
    proj = tmp / "mcp"
    proj.mkdir()
    write_cfg(proj / "supercoder.json", {"model": "soso-coder"})
    log = proj / "mcp.log"
    r = cli(proj, home, "mcp", "add", "mock", "python3", str(ROOT / "tests/mock_mcp.py"))
    assert r.returncode == 0, r.stderr
    cfg = json.loads((proj / "supercoder.json").read_text())
    assert cfg["mcp"]["mock"]["command"] == "python3"
    r = cli(proj, home, "mcp", "list")
    assert "mock" in r.stdout and "stdio" in r.stdout, r.stdout
    cfg["mcp"]["mock"]["env"] = {"MOCK_MCP_LOG": str(log)}
    write_cfg(proj / "supercoder.json", cfg)
    r = cli(proj, home, "tool", "mock_echo", '{"text":"hola mcp"}')
    assert r.returncode == 0 and "hola mcp" in r.stdout, (r.stdout, r.stderr)
    assert "tools/call" in log.read_text(), "el servidor no recibió tools/call"
    r = cli(proj, home, "tool", "mock_fail", "{}")
    assert r.returncode != 0 and "boom" in r.stdout, (r.stdout, r.stderr)

    # --- MCP HTTP: sesión y llamada
    port = 7496
    server = subprocess.Popen([sys.executable, str(ROOT / "tests/mock_mcp_http.py"), str(port)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(0.8)
        r = cli(proj, home, "mcp", "add", "remoto", "--url", f"http://127.0.0.1:{port}/mcp")
        assert r.returncode == 0, r.stderr
        r = cli(proj, home, "tool", "remoto_echo", '{"text":"por http"}')
        assert r.returncode == 0 and "por http" in r.stdout, (r.stdout, r.stderr)
    finally:
        server.terminate()
        server.wait(timeout=5)
    r = cli(proj, home, "mcp", "remove", "remoto")
    assert r.returncode == 0, r.stderr
    cfg = json.loads((proj / "supercoder.json").read_text())
    assert "remoto" not in cfg["mcp"], cfg

    # --- hooks: tool.before bloquea y tool.after añade su salida al resultado
    hooks = tmp / "hooks"
    hooks.mkdir()
    write_cfg(hooks / "supercoder.json", {
        "model": "soso-coder",
        "models": {"soso-coder": {"host": "127.0.0.1", "port": 7497}},
        "hooks": {
            "tool.before": f"python3 {ROOT / 'tests/hook_probe.py'} block",
            "tool.after": f"python3 {ROOT / 'tests/hook_probe.py'} echo",
        },
    })
    (hooks / "f.txt").write_text("hola\n")
    guion = hooks / "guion.json"
    guion.write_text(json.dumps({"steps": [
        {"type": "tool_calls", "name": "bash", "arguments": {"command": "rm -rf /tmp/no-borrar"}},
        {"type": "tool_calls", "name": "read", "arguments": {"filePath": "f.txt"}},
        {"type": "content", "text": "fin"},
    ]}))
    rec = hooks / "rec"
    rec.mkdir()
    env = {**os.environ, "RECORD_DIR": str(rec), "SUPERCODER_HOME": str(home)}
    mock = subprocess.Popen([sys.executable, str(ROOT / "tests/mock_llm.py"), "7497", str(guion)], env=env)
    try:
        time.sleep(0.8)
        p = subprocess.run([str(BIN), "run", "--yes", "prueba"], cwd=hooks, env=env,
                           capture_output=True, text=True, timeout=60)
    finally:
        mock.terminate()
        mock.wait(timeout=5)
    assert p.returncode == 0, p.stderr
    reqs = [json.loads(f.read_text()) for f in sorted(rec.glob("peticion-*.json"))]
    last = json.dumps(reqs[-1], ensure_ascii=False)
    assert "no borres eso" in last, "el bloqueo del hook no llegó al modelo"
    assert "HOOK-SAW:read" in last, "la salida de tool.after no llegó al modelo"

    # --- formateador: éxito silencioso y fallo informado
    fmt = tmp / "fmt"
    fmt.mkdir()
    write_cfg(fmt / "supercoder.json", {
        "model": "soso-coder",
        "formatter": {"*.txt": "sed -i s/hola/HOLA/ {file}", "*.log": "false {file}"},
    })
    r = cli(fmt, home, "tool", "write", '{"filePath":"a.txt","content":"hola mundo\\n"}')
    assert r.returncode == 0, r.stdout
    assert (fmt / "a.txt").read_text() == "HOLA mundo\n", "el formateador no se aplicó"
    r = cli(fmt, home, "tool", "write", '{"filePath":"b.log","content":"x\\n"}')
    assert r.returncode == 0 and "formateador falló" in r.stdout, r.stdout
    assert (fmt / "b.log").read_text() == "x\n", "el fallo del formateador no debe deshacer la edición"

print("OK fase 2: MCP stdio/HTTP, CLI mcp, hooks y formateador")
