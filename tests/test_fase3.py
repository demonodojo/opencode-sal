#!/usr/bin/env python3
"""Fase 3 del roadmap: diagnósticos, webfetch/websearch, git y export/import de sesiones."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/linux/bin/supercoder"


def cli(cwd, home, *args):
    env = {**os.environ, "SUPERCODER_HOME": str(home)}
    return subprocess.run([str(BIN), *args], cwd=cwd, env=env, text=True, capture_output=True, timeout=90)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(handler):
    server = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def searx_handler(results):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = json.dumps({"results": results}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return H


with tempfile.TemporaryDirectory(prefix="supercoder-fase3-") as tmp:
    tmp = Path(tmp)
    home = tmp / "home"
    home.mkdir()

    # --- webfetch: HTML a texto, sin scripts ni etiquetas
    site = tmp / "site"
    site.mkdir()
    (site / "a.html").write_text(
        "<html><head><style>.x{color:red}</style><script>var secreto=1</script></head>"
        "<body><h1>Titulo &amp; mas</h1><p>Hola&nbsp;mundo&lt;3</p></body></html>"
    )
    server = serve(partial(Quiet, directory=str(site)))
    try:
        (site / "supercoder.json").write_text(json.dumps({"model": "soso-coder"}))
        url = f"http://127.0.0.1:{server.server_port}/a.html"
        r = cli(site, home, "tool", "webfetch", json.dumps({"url": url}))
        assert r.returncode == 0, (r.stdout, r.stderr)
        assert "Hola mundo<3" in r.stdout and "secreto" not in r.stdout, r.stdout
    finally:
        server.shutdown()
        server.server_close()

    # --- websearch con un proveedor SearXNG simulado
    search_dir = tmp / "search"
    search_dir.mkdir()
    sx = serve(searx_handler([
        {"title": "Sal lenguaje", "url": "https://sal.example/docs", "content": "Documentacion"},
        {"title": "Otro", "url": "https://otro.example", "content": "Nada"},
    ]))
    try:
        (search_dir / "supercoder.json").write_text(json.dumps({
            "model": "soso-coder",
            "websearch": {"provider": "searxng", "url": f"http://127.0.0.1:{sx.server_port}", "max_results": 3},
        }))
        r = cli(search_dir, home, "tool", "websearch", '{"query":"sal lenguaje"}')
        assert r.returncode == 0 and "Sal lenguaje" in r.stdout, (r.stdout, r.stderr)
    finally:
        sx.shutdown()
        sx.server_close()

    # --- diagnósticos tras editar: éxito silencioso y fallo informado
    diag = tmp / "diag"
    diag.mkdir()
    (diag / "supercoder.json").write_text(json.dumps({
        "model": "soso-coder",
        "diagnostics": {"*.txt": "grep -n NOEXISTE {file}", "*.ok": "grep -n hola {file}"},
    }))
    r = cli(diag, home, "tool", "write", '{"filePath":"a.txt","content":"hola\\n"}')
    assert r.returncode == 0 and "diagnósticos" in r.stdout, r.stdout
    assert (diag / "a.txt").read_text() == "hola\n"
    r = cli(diag, home, "tool", "write", '{"filePath":"b.ok","content":"hola\\n"}')
    assert r.returncode == 0 and "diagnósticos" not in r.stdout, r.stdout

    # --- git: diff pendiente y commit con mensaje generado
    repo = tmp / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
    (repo / "a.txt").write_text("uno\n")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "inicial"], cwd=repo, check=True)
    (repo / "a.txt").write_text("dos\n")
    r = cli(repo, home, "diff")
    assert r.returncode == 0 and "a.txt" in r.stdout and "-uno" in r.stdout, r.stdout

    spec = importlib.util.spec_from_file_location("mock_llm", ROOT / "tests/mock_llm.py")
    mock = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mock)
    guion = tmp / "commit_guion.json"
    guion.write_text(json.dumps({"steps": [{"type": "content", "text": "Actualiza a.txt\n\nExplica el cambio."}]}))
    state = mock.MockState(mock.load_guion(guion), tmp / "commit_rec")
    llm = HTTPServer(("127.0.0.1", 0), mock.make_handler(state))
    threading.Thread(target=llm.serve_forever, daemon=True).start()
    try:
        (repo / "supercoder.json").write_text(json.dumps({"models": {"soso-coder": {"port": llm.server_port}}}))
        (repo / ".gitignore").write_text("supercoder.json\n")
        r = cli(repo, home, "commit")
        assert r.returncode == 0, (r.stdout, r.stderr)
        log = subprocess.run(["git", "log", "-1", "--pretty=%s"], cwd=repo, text=True, capture_output=True)
        assert log.stdout.strip() == "Actualiza a.txt", log.stdout
        status = subprocess.run(["git", "status", "--porcelain"], cwd=repo, text=True, capture_output=True)
        assert status.stdout.strip() == "", status.stdout
    finally:
        llm.shutdown()
        llm.server_close()

    # --- export, import y delete de sesiones
    sess_home = tmp / "seshome"
    sdir = sess_home / "sessions" / "demo"
    sdir.mkdir(parents=True)
    (sdir / "messages.json").write_text(json.dumps([
        {"role": "user", "content": "hola"},
        {"role": "assistant", "content": "mundo"},
    ]))
    out = tmp / "demo.md"
    r = cli(tmp, sess_home, "session", "export", "demo", "--out", str(out))
    assert r.returncode == 0 and out.exists(), (r.stdout, r.stderr)
    md = out.read_text()
    assert "## Usuario" in md and "hola" in md and "<!--sc-json" in md, md
    r = cli(tmp, sess_home, "session", "import", str(out), "--session", "copia")
    assert r.returncode == 0, (r.stdout, r.stderr)
    (tmp / "copia.md").write_text("")
    r = cli(tmp, sess_home, "session", "export", "copia", "--out", str(tmp / "copia.md"))
    assert r.returncode == 0, r.stderr
    assert json.loads((sess_home / "sessions/copia/messages.json").read_text()) == [
        {"role": "user", "content": "hola"},
        {"role": "assistant", "content": "mundo"},
    ]
    r = cli(tmp, sess_home, "session", "delete", "demo")
    assert r.returncode == 0, r.stderr
    assert not (sess_home / "sessions/demo").exists(), "delete no borró la sesión"

print("OK fase 3: diagnósticos, web, git y sesiones")
