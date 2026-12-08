#!/usr/bin/env python3
"""Servidor MCP de prueba por HTTP (Streamable HTTP sin SSE) para las pruebas.

Escucha en 127.0.0.1:PUERTO/mcp. Devuelve un id de sesión en la respuesta de
`initialize` y exige `Mcp-Session-Id` en las peticiones siguientes.
Herramienta: `echo` ({text}).
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

SESSION = "sesion-de-prueba"
TOOLS = [
    {
        "name": "echo",
        "description": "Devuelve el texto recibido.",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    }
]


def reply(mid, result=None, error=None, extra_headers=None):
    body = {"jsonrpc": "2.0", "id": mid}
    if error is not None:
        body["error"] = error
    else:
        body["result"] = result
    return body, extra_headers or {}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        msg = json.loads(self.rfile.read(length) or b"{}")
        method = msg.get("method", "")
        if "id" not in msg:
            self.send_response(202)
            self.end_headers()
            return
        mid = msg["id"]
        headers = {}
        if method == "initialize":
            result = {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "mock-mcp-http", "version": "0.1"},
            }
            headers["Mcp-Session-Id"] = SESSION
        elif method == "tools/list":
            if self.headers.get("Mcp-Session-Id") != SESSION:
                body, _ = reply(mid, error={"code": -32600, "message": "missing session"})
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())
                return
            result = {"tools": TOOLS}
        elif method == "tools/call":
            name = msg.get("params", {}).get("name", "")
            args = msg.get("params", {}).get("arguments", {})
            if name == "echo":
                result = {"content": [{"type": "text", "text": args.get("text", "")}]}
            else:
                result = {"content": [{"type": "text", "text": "?"}]}
        else:
            body, _ = reply(mid, error={"code": -32601, "message": "unknown method"})
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())
            return
        body, extra = reply(mid, result=result, extra_headers=headers)
        payload = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        for key, value in extra.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
