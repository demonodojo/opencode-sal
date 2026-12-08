#!/usr/bin/env python3
"""Hook de prueba: recibe el evento por stdin y actúa según el primer argumento.

modo `block`: sale con 2 si el comando de bash contiene "rm -rf" (bloquea la herramienta);
              si no, sale con 0.
modo `echo`:  imprime "HOOK-SAW:<herramienta>" y sale con 0.
"""
import json
import sys

mode = sys.argv[1] if len(sys.argv) > 1 else "echo"
data = json.load(sys.stdin)
tool = data.get("tool", "?")
if mode == "block":
    command = data.get("input", {}).get("command", "")
    if "rm -rf" in command:
        print("no borres eso")
        sys.exit(2)
    sys.exit(0)
print(f"HOOK-SAW:{tool}")
