#!/usr/bin/env python3
"""Fase 4.4: catálogo de modelos remoto cacheado, alias y precios."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/linux/bin/supercoder"

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("mock_llm", ROOT / "tests/mock_llm.py")
mock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mock)

CATALOG = {
    "acme": {
        "models": {
            "acme-coder": {
                "name": "Acme Coder",
                "cost": {"input": 1.5, "output": 6},
                "limit": {"context": 200000},
            },
            "acme-mini": {
                "name": "Acme Mini",
                "aliases": ["mini"],
                "cost": {"input": 0.2, "output": 0.8},
            },
        }
    },
    "local-llm": {"aliases": ["local"], "cost": {"input": 0, "output": 0}, "context": 32768},
}

hits = {"count": 0}


class CatalogHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        hits["count"] += 1
        body = json.dumps(CATALOG).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def cli(cwd, home, *args):
    env = {**os.environ, "SUPERCODER_HOME": str(home)}
    return subprocess.run([str(BIN), *args], cwd=cwd, env=env, text=True, capture_output=True, timeout=90)


with tempfile.TemporaryDirectory(prefix="supercoder-catalog-") as tmp:
    tmp = Path(tmp)
    home = tmp / "home"
    home.mkdir()
    work = tmp / "work"
    work.mkdir()

    script = tmp / "guion.json"
    script.write_text(json.dumps({"steps": [{"type": "content", "text": "ok"} for _ in range(10)]}))
    state = mock.MockState(mock.load_guion(script), tmp / "rec")
    llm = HTTPServer(("127.0.0.1", 0), mock.make_handler(state))
    threading.Thread(target=llm.serve_forever, daemon=True).start()

    catalog_server = HTTPServer(("127.0.0.1", 0), CatalogHandler)
    threading.Thread(target=catalog_server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{catalog_server.server_port}/api.json"

    config = {
        "model": "acme-coder",
        "models": {
            "acme-coder": {"port": llm.server_port},
            "acme-mini": {"port": llm.server_port},
        },
        "aliases": {"rapido": "acme-coder"},
        "catalog": {"url": url, "ttl_hours": 24},
    }
    (work / "supercoder.json").write_text(json.dumps(config))

    try:
        # --- lista con precios, contexto y alias; descarga única
        r = cli(work, home, "models")
        assert r.returncode == 0, (r.stdout, r.stderr)
        assert "acme-coder" in r.stdout, r.stdout
        assert "1.5/6 USD·1M" in r.stdout and "ctx 200k" in r.stdout, r.stdout
        assert "0.2/0.8 USD·1M" in r.stdout and "alias: mini" in r.stdout, r.stdout
        assert "rapido → acme-coder" in r.stdout and "mini → acme-mini" in r.stdout, r.stdout
        assert "gratis" in r.stdout, r.stdout
        assert hits["count"] == 1, hits

        cache = home / "models-cache.json"
        assert cache.exists(), list(home.iterdir())
        assert cache.read_text().splitlines()[0].endswith(url)

        # --- la caché fresca evita otra descarga
        r = cli(work, home, "models")
        assert r.returncode == 0 and hits["count"] == 1, (r.stdout, r.stderr, hits)

        # --- sin servidor, la caché sigue sirviendo
        catalog_server.shutdown()
        catalog_server.server_close()
        r = cli(work, home, "models")
        assert r.returncode == 0 and "acme-mini" in r.stdout, (r.stdout, r.stderr)

        # --- ttl 0 fuerza refresco; si falla, se usa la copia anterior y se avisa
        config["catalog"]["ttl_hours"] = 0
        (work / "supercoder.json").write_text(json.dumps(config))
        r = cli(work, home, "models")
        assert r.returncode == 0, (r.stdout, r.stderr)
        assert "copia anterior" in r.stdout, r.stdout
        assert "acme-mini" in r.stdout, r.stdout

        # --- los alias resuelven el modelo que se envía al proveedor
        r = cli(work, home, "run", "--format", "json", "--session", "al", "--mode", "read-only", "--model", "mini", "--", "hola")
        assert r.returncode == 0, (r.stdout, r.stderr)
        last = json.loads(sorted((tmp / "rec").glob("peticion-*.json"))[-1].read_text())
        assert last["model"] == "acme-mini", last["model"]

        r = cli(work, home, "run", "--format", "json", "--session", "al2", "--mode", "read-only", "--model", "rapido", "--", "hola")
        assert r.returncode == 0, (r.stdout, r.stderr)
        last = json.loads(sorted((tmp / "rec").glob("peticion-*.json"))[-1].read_text())
        assert last["model"] == "acme-coder", last["model"]
    finally:
        try:
            catalog_server.shutdown()
            catalog_server.server_close()
        except Exception:
            pass
        llm.shutdown()
        llm.server_close()

print("OK test_catalog (catálogo remoto, caché, alias y precios)")
