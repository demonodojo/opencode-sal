# Roadmap de supercoder-sal

Carencias frente a opencode, Claude Code, Codex CLI y Gemini CLI, y plan para cubrirlas.
Auditoría sobre el código de este repositorio (julio 2026) más documentación de los
agentes de referencia (julio–noviembre 2026). El estado de los demás agentes cambia
rápido: conviene revisarlo al empezar cada fase.

Tamaños: **S** ≤ 1 día · **M** 2–4 días · **L** 1–2 semanas · **XL** > 2 semanas.

## Estado de partida

Ya cubierto y no requiere trabajo:

- [x] Herramientas base `read`, `edit`, `multiedit`, `write`, `list`, `glob`, `grep`, `bash`, `todo`, `skill`, `memory`, `task`, `question`.
- [x] Bucle con reintentos 429/400, streaming SSE, compactación automática, subagentes y agente `plan`.
- [x] Skills multi-ecosistema (`.agents`, `.supercoder`, `.opencode`, `.claude`) y agentes propios en Markdown.
- [x] Memoria de usuario persistente (`memory.jsonl`, herramienta `memory`, CLI y `/memory`).
- [x] Permisos `allow`/`ask`/`deny` con patrones de bash y grants persistentes.
- [x] TUI con compositor, `--format json`, extensión VS Code, puente `claude -p`, proveedores locales.
- [x] OSC 7501 (estado de agente en el terminal), por delante de la mayoría de competidores.

## Carencias

### A. Uso diario (sin paridad mínima)

- [x] **A1. Continuidad de sesión en la TUI.** Cada arranque genera un id aleatorio y resetea el log; al cerrar se pierde la conversación.
- [x] **A2. Deshacer.** Sin `/undo`, `/redo` ni snapshots por turno.
- [x] **A3. `.env` legible.** No hay reglas por defecto para `.env*`, claves ni certificados.
- [x] **A4. Tokens y contexto invisibles.** Se acumulan en `Ctx.usage` pero la TUI no los muestra ni avisa de compactación.
- [x] **A5. `AGENTS.md` solo en el cwd.** Sin búsqueda ascendente ni imports `@ruta`.

### B. Paridad con los líderes

- [ ] **B1. MCP ausente.** Sin servidores stdio/HTTP, sin `mcp list/add`, sin permisos por servidor.
- [ ] **B2. Diagnósticos.** Nada equivalente a LSP ni a errores de lint/tipos devueltos tras editar.
- [ ] **B3. `webfetch` / `websearch`.** Sin acceso a documentación ni búsqueda web.
- [ ] **B4. Comandos propios.** Sin `.agents/commands/*.md` ni `/init`, `/compact`, `/new`, `/sessions`, `/diff`, `/review`, `/editor`.
- [ ] **B5. Hooks.** Sin eventos de ciclo de vida (session start/stop, pre/post tool, pre-commit).
- [ ] **B6. Sandbox.** Solo permisos por herramienta; `bash` corre con todos los permisos del usuario.
- [ ] **B7. Flujo git.** Sin `/diff`, `/review` ni commit generado.
- [ ] **B8. Formateo tras editar.** El fichero queda como lo escribió el modelo.

### C. Diferenciadores y escala

- [ ] **C1. Sesiones paralelas y worktrees.**
- [ ] **C2. Servidor + SDK** (`serve`, `attach`, protocolo de eventos).
- [ ] **C3. Export/import de sesión.**
- [ ] **C4. Catálogo de modelos** al estilo models.dev.
- [ ] **C5. Plugins** (o consumidor de eventos externo como sustituto realista).
- [ ] **C6. Detección de bucles** (`doom_loop`) al repetir la misma llamada.
- [ ] **C7. Temas, keybindings y notificaciones.**
- [ ] **C8. `/btw`** (pregunta lateral) y resumen estructurado con referencias a ficheros.

---

## Fase 1 — Continuidad y seguridad (~1 semana)

Objetivo: usar a diario sin perder trabajo ni filtrar secretos.

- [x] **1.1 Reanudar sesión en la TUI** (M). Última sesión por defecto, `/new`, `/sessions` con selección por número, `--session` al arrancar la TUI. → `src/tui.sal`, `src/session.sal`, `src/main.sal`.
- [x] **1.2 Snapshots y `/undo`/`/redo`** (M). Diario de escrituras por turno en `sessions/<id>/undo/`: imagen previa y posterior de cada fichero; `supercoder undo|redo` y `/undo`/`/redo` en la TUI. → nuevo `src/undo.sal`, `src/tools/edit.sal`, `src/tools/write.sal`, `src/agent/run.sal`.
- [x] **1.3 Denegar secretos por defecto** (S). `read` deny para `.env`, `.env.*` (salvo `.example`), `**/id_rsa`, `*.pem`, con mensaje al modelo. → `src/perm.sal`.
- [x] **1.4 Tokens y contexto en el footer** (S). Tokens acumulados y % de contexto en la barra superior. Falta el aviso explícito al compactar. → `src/tui.sal`, `src/events.sal`.
- [x] **1.5 `AGENTS.md` ascendente e imports** (S). Hasta la raíz del repo y expansión de `@ruta` (máx. 20 KB). → `src/agent/prompt.sal`.
- [x] **1.6 `doom_loop`** (S). Tres llamadas idénticas seguidas → error al modelo pidiendo otro enfoque. → `src/agent/loop.sal`.
- [x] **1.7 `/compact` y `/init`** (S). Compactación manual e inicialización de `AGENTS.md` desde el árbol y los comandos de build. → `src/tui.sal`.

Criterio de aceptación: cerrar y reabrir la TUI recupera la conversación; editar y `/undo`
deja el fichero como estaba; pedir `.env` devuelve denegación; el footer muestra tokens.

Verificación: ampliar `tests/test_tui_composer.py` y `tests/test_tui_terminal.py`
(reanudación y `/undo`), nuevo `tests/test_checkpoint.py` y un guion en `tests/guiones/`
con `.env` denegado.

## Fase 2 — Integraciones (2–3 semanas)

- [ ] **2.1 MCP stdio** (L). JSON-RPC por tuberías, `initialize`/`tools/list`/`tools/call`, nombres `servidor_herramienta`, timeout y salida acotada. Reutiliza los pipes de `src/agent/child.sal`. → nuevo `src/mcp.sal`, `src/tools/registry.sal`, `src/config.sal`.
- [ ] **2.2 MCP HTTP/SSE** (M). Reutiliza `hs_pump` de `salkit/http.sal`; `mcp.timeout` y cabeceras. → `src/mcp.sal`.
- [ ] **2.3 CLI de MCP** (S). `supercoder mcp list|add|remove` y `permission.mcp.<servidor>`. → `src/main.sal`, `src/perm.sal`.
- [ ] **2.4 Comandos propios** (M). `.agents/commands/*.md` con `description`, `agent`, `model`, `$ARGUMENTS` y `!comando`; autocompletado con Tab. → nuevo `src/commands.sal`, `src/tui.sal`.
- [ ] **2.5 Hooks** (M). `session.start`, `tool.before`, `tool.after`, `edit.after`, `stop`: JSON por stdin, exit 2 bloquea, stdout vuelve al modelo. → nuevo `src/hooks.sal`.
- [ ] **2.6 Formateador tras editar** (S). `formatter` por glob en config; el fallo no rompe la edición, solo se informa. → `src/tools/edit.sal`, `src/tools/write.sal`.

Verificación: servidor MCP de prueba en Python (como `tests/mock_llm.py`) y guion que
llama a una herramienta suya; hooks con exit 2; golden de comandos propios.

## Fase 3 — Calidad y alcance (2–3 semanas)

- [ ] **3.1 Diagnósticos por comando** (M). `diagnostics` por glob (`tsc --noEmit`, `ruff check`, `cargo check`…), solo ficheros tocados, máx. 2 KB, un reintento. → nuevo `src/diagnostics.sal`.
- [ ] **3.2 Cliente LSP** (L, opcional tras 3.1). JSON-RPC con `publishDiagnostics`, servidores por lenguaje en config. → nuevo `src/lsp.sal`.
- [ ] **3.3 `webfetch` y `websearch`** (M). HTTP → texto sin JS; búsqueda con proveedor configurable (SearXNG, Brave o Tavily), permisos propios y caché. → nuevo `src/tools/web.sal`.
- [ ] **3.4 Flujo git** (M). `/diff`, `/review` con el agente `plan` y `supercoder commit` con mensaje generado. → `src/tui.sal`, `src/main.sal`.
- [ ] **3.5 Modos y sandbox** (L). `read-only | ask | auto` por sesión y confinamiento opcional (`bwrap` en Linux, guest en soso). → `src/perm.sal`, `src/tools/bash.sal`.
- [ ] **3.6 Export/import/delete de sesión** (S). Markdown con herramientas plegadas. → `src/session.sal`, `src/main.sal`.

Verificación: fixture con un error de tipos que el agente corrige en un turno; `webfetch`
contra servidor local; PTY de `/review`.

## Fase 4 — Escala (abierto)

- [ ] **4.1 Sesiones paralelas y worktrees** (L). `run --worktree`, varias sesiones vivas en la TUI.
- [ ] **4.2 Servidor + SDK** (XL). `supercoder serve`, `attach`, protocolo de eventos actual como base.
- [ ] **4.3 Subagentes en background** (M) con notificación al terminar.
- [ ] **4.4 Catálogo de modelos** (M). JSON remoto cacheado, aliases y precios.
- [ ] **4.5 Consumidor de eventos externo** (M) como sustituto realista de plugins.
- [ ] **4.6 Temas, keybindings y notificaciones** (S).
- [ ] **4.7 `/btw` y resumen estructurado** (S).

---

## Decisiones pendientes

- [ ] **D1. MCP antes que LSP.** Recomendado: MCP primero y diagnósticos por comando (3.1) como atajo.
- [ ] **D2. Proveedor de `websearch`.** SearXNG autoalojado, Brave/Tavily, o solo `webfetch` en la Fase 3.
- [ ] **D3. Alcance del sandbox.** ¿`bwrap` en Linux y confinamiento del guest en soso, o algo multiplataforma desde el inicio?
- [ ] **D4. Servidor/SDK.** Aplazado hasta que Fases 1–2 estén estables.

## Notas de implementación (Fase 1)

- La TUI guarda la última sesión en `$SUPERCODER_HOME/tui-last` y reconstruye el historial visible desde `messages.json` al arrancar.
- El diario de `undo` solo cubre ficheros escritos por `write`, `edit` y `multiedit` (hasta 4 MB por imagen); los cambios hechos con `bash` no se capturan.
- Los secretos se deniegan también por `grep` (se saltan) y por comandos que imprimen ficheros; `--yes` no salta esta denegación.
- Pruebas añadidas: `tests/test_fase1.py` (secretos, AGENTS.md jerárquico, doom loop, undo/redo).

## Orden recomendado

1. Fase 1 completa (1.1–1.7): son cambios pequeños y localizados, con tests PTY y mock LLM ya disponibles, y eliminan los tres riesgos que más duelen.
2. Después 2.1, 2.4 y 2.5: MCP, comandos propios y hooks dan el mayor salto cualitativo antes de entrar en LSP y sandbox.
3. Fase 3 según las decisiones D1–D3.
