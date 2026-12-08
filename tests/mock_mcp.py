#!/usr/bin/env python3
"""Servidor MCP mínimo por stdio para las pruebas (JSON-RPC 2.0, una línea por mensaje).

Herramientas: `echo` ({text}) devuelve el texto, y `fail` (sin argumentos) devuelve isError.
Con MOCK_MCP_LOG=archivo se registran las peticiones recibidas.
"""
import json
import os
import sys

LOG = os.environ.get("MOCK_MCP_LOG", "")

TOOLS = [
    {
        "name": "echo",
        "description": "Devuelve el texto recibido.",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string", "description": "Texto a devolver"}},
            "required": ["text"],
        },
    },
    {
        "name": "fail",
        "description": "Falla siempre.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def log(msg):
    if not LOG:
        return
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(msg, ensure_ascii=False) + "\n")


def send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        log(msg)
        method = msg.get("method", "")
        if method == "notifications/initialized":
            continue
        if "id" not in msg:
            continue
        mid = msg["id"]
        if method == "initialize":
            send({
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "mock-mcp", "version": "0.1"},
                },
            })
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            params = msg.get("params", {})
            name = params.get("name", "")
            args = params.get("arguments", {})
            if name == "echo":
                send({
                    "jsonrpc": "2.0",
                    "id": mid,
                    "result": {"content": [{"type": "text", "text": args.get("text", "")}]},
                })
            elif name == "fail":
                send({
                    "jsonrpc": "2.0",
                    "id": mid,
                    "result": {"isError": True, "content": [{"type": "text", "text": "boom"}]},
                })
            else:
                send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name}"}})
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}})


if __name__ == "__main__":
    main()
