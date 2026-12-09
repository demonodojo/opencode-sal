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

- [x] **B1. MCP ausente.** Sin servidores stdio/HTTP, sin `mcp list/add`, sin permisos por servidor.
- [x] **B2. Diagnósticos.** Sin LSP ni errores de lint/tipos tras editar. Hechos los diagnósticos por comando y el cliente LSP.
- [x] **B3. `webfetch` / `websearch`.** Sin acceso a documentación ni búsqueda web.
- [x] **B4. Comandos propios.** `.agents/commands/*.md`, `/init`, `/compact`, `/new`, `/sessions`, `/diff`, `/review` y `/editor` (editor externo).
- [x] **B5. Hooks.** Sin eventos de ciclo de vida (session start/stop, pre/post tool, pre-commit).
- [x] **B6. Sandbox.** Permisos por herramienta y confinamiento opcional de `bash` con `bwrap`.
- [x] **B7. Flujo git.** Sin `/diff`, `/review` ni commit generado.
- [x] **B8. Formateo tras editar.** El fichero queda como lo escribió el modelo.

### C. Diferenciadores y escala

- [ ] **C1. Sesiones paralelas y worktrees.**
- [ ] **C2. Servidor + SDK** (`serve`, `attach`, protocolo de eventos).
- [ ] **C3. Export/import de sesión.**
- [x] **C4. Catálogo de modelos** al estilo models.dev.
- [ ] **C5. Plugins** (o consumidor de eventos externo como sustituto realista).
- [ ] **C6. Detección de bucles** (`doom_loop`) al repetir la misma llamada.
- [x] **C7. Temas, keybindings y notificaciones.**
- [x] **C8. `/btw`** (pregunta lateral) y resumen estructurado con referencias a ficheros.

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

- [x] **2.1 MCP stdio** (L). JSON-RPC por tuberías, `initialize`/`tools/list`/`tools/call`, nombres `servidor_herramienta`, timeout y salida acotada. Reutiliza los pipes de `src/agent/child.sal`. → nuevo `src/mcp.sal`, `src/tools/registry.sal`, `src/config.sal`.
- [x] **2.2 MCP HTTP/SSE** (M). Reutiliza `hs_pump` de `salkit/http.sal`; `mcp.timeout` y cabeceras. → `src/mcp.sal`.
- [x] **2.3 CLI de MCP** (S). `supercoder mcp list|add|remove` y `permission.mcp.<servidor>`. → `src/main.sal`, `src/perm.sal`.
- [x] **2.4 Comandos propios** (M). `.agents/commands/*.md` con `description`, `agent`, `model`, `$ARGUMENTS` y `!comando`; autocompletado con Tab. → nuevo `src/commands.sal`, `src/tui.sal`.
- [x] **2.5 Hooks** (M). `session.start`, `tool.before`, `tool.after`, `edit.after`, `stop`: JSON por stdin, exit 2 bloquea, stdout vuelve al modelo. → nuevo `src/hooks.sal`.
- [x] **2.6 Formateador tras editar** (S). `formatter` por glob en config; el fallo no rompe la edición, solo se informa. → `src/tools/edit.sal`, `src/tools/write.sal`.

Verificación: servidor MCP de prueba en Python (como `tests/mock_llm.py`) y guion que
llama a una herramienta suya; hooks con exit 2; golden de comandos propios.

## Fase 3 — Calidad y alcance (2–3 semanas)

- [x] **3.1 Diagnósticos por comando** (M). `diagnostics` por glob (`tsc --noEmit`, `ruff check`, `cargo check`…), solo ficheros tocados, máx. 2 KB, un reintento. → nuevo `src/diagnostics.sal`.
- [x] **3.2 Cliente LSP** (L, opcional tras 3.1). JSON-RPC con `publishDiagnostics`, servidores por lenguaje en config. → nuevo `src/lsp.sal`.
- [x] **3.3 `webfetch` y `websearch`** (M). HTTP → texto sin JS; búsqueda con proveedor configurable (SearXNG, Brave o Tavily), permisos propios y caché. → nuevo `src/tools/web.sal`.
- [x] **3.4 Flujo git** (M). `/diff`, `/review` con el agente `plan` y `supercoder commit` con mensaje generado. → `src/tui.sal`, `src/main.sal`.
- [x] **3.5 Modos y sandbox** (L). `read-only | ask | auto | full` por sesión y confinamiento opcional con `bwrap` en Linux. → `src/perm.sal`, `src/tools/bash.sal`.
- [x] **3.6 Export/import/delete de sesión** (S). Markdown con herramientas plegadas. → `src/session.sal`, `src/main.sal`.

Verificación: fixture con un error de tipos que el agente corrige en un turno; `webfetch`
contra servidor local; PTY de `/review`.

## Fase 4 — Escala (abierto)

- [ ] **4.1 Sesiones paralelas y worktrees** (L). `run --worktree`, varias sesiones vivas en la TUI.
- [ ] **4.2 Servidor + SDK** (XL). `supercoder serve`, `attach`, protocolo de eventos actual como base.
- [x] **4.3 Subagentes en background** (M) con notificación al terminar.
- [x] **4.4 Catálogo de modelos** (M). JSON remoto cacheado, aliases y precios. → nuevo `src/catalog.sal`, `src/main.sal`, `src/tui.sal`.
- [ ] **4.5 Consumidor de eventos externo** (M) como sustituto realista de plugins.
- [x] **4.6 Temas, keybindings y notificaciones** (S). Presets y tonos en `"theme"`, atajos en `"keys"` y avisos en `"notify"`; `/theme` cambia la paleta en caliente. → nuevos `src/theme.sal`, `src/keys.sal` y `src/notify.sal`.
- [x] **4.7 `/btw` y resumen estructurado** (S).

---

## Decisiones pendientes

- [x] **D1. MCP antes que LSP.** Recomendado: MCP primero y diagnósticos por comando (3.1) como atajo.
- [ ] **D2. Proveedor de `websearch`.** SearXNG autoalojado, Brave/Tavily, o solo `webfetch` en la Fase 3.
- [x] **D3. Alcance del sandbox.** `bwrap` en Linux desde el inicio; el confinamiento del guest en soso se pospone hasta tener una API equivalente.
- [ ] **D4. Servidor/SDK.** Aplazado hasta que Fases 1–2 estén estables.

## Notas de implementación (Fase 1)

- La TUI guarda la última sesión en `$SUPERCODER_HOME/tui-last` y reconstruye el historial visible desde `messages.json` al arrancar.
- El diario de `undo` solo cubre ficheros escritos por `write`, `edit` y `multiedit` (hasta 4 MB por imagen); los cambios hechos con `bash` no se capturan.
- Los secretos se deniegan también por `grep` (se saltan) y por comandos que imprimen ficheros; `--yes` no salta esta denegación.
- Pruebas añadidas: `tests/test_fase1.py` (secretos, AGENTS.md jerárquico, doom loop, undo/redo).

## Notas de implementación (Fase 2)

- MCP: los servidores stdio se lanzan al empezar cada turno (también en `supercoder tool`) y se cierran al terminar; las herramientas se llaman `servidor_herramienta` y se ofrecen con su `inputSchema`. `env` se aplica con `sh -c` + `exec` para que matar el servidor no deje huérfanos. HTTP soporta respuestas JSON y SSE, envía `Mcp-Session-Id` y las cabeceras de `headers`.
- `supercoder mcp add` reescribe la configuración compacta (conserva el resto de claves) en `.supercoder/supercoder.json` si existe, o en `supercoder.json`.
- `/editor [texto]` abre `$VISUAL`/`$EDITOR` (o `vi`) sobre `sessions/<id>/editor.txt` y envía el texto al cerrar; si el editor falla no se envía nada.
- Los comandos propios se expanden antes de abrir el turno; `agent` y `model` del frontmatter se pasan a `supercoder run`. Los cambios de la expansión no se guardan en el historial de pantalla (se muestra la invocación).
- Los hooks se ejecutan con `sh -c` y el JSON por stdin; `tool.before` con código 2 bloquea la llamada y devuelve su salida al modelo. `session.start` y `stop` solo informan con `ev_status`.
- El formateador se aplica antes del hook `edit.after`, así que el hook ve el fichero ya formateado.
- Pruebas añadidas: `tests/test_fase2.py` (MCP stdio/HTTP, CLI, hooks, formateador), `tests/test_tui_commands.py` (Tab, `$ARGUMENTS` y `!comando`), `tests/mock_mcp.py`, `tests/mock_mcp_http.py`, `tests/hook_probe.py` y `tests/guiones/mcp_echo.json`.

## Notas de implementación (Fase 3)

- Diagnósticos: `"diagnostics"` por glob; se ejecutan tras el formateador y solo se informan las líneas que mencionan el fichero tocado (o un extracto corto). `tests/test_fase3.py` cubre el fallo y el éxito silencioso.
- Web: `webfetch` usa `curl` (TLS y compresión) y convierte HTML a texto; `websearch` habla con SearXNG, Brave o Tavily según `"websearch"`, oculta la herramienta si no hay proveedor y cachea en `$SUPERCODER_HOME/webcache` 10 minutos.
- Git: `supercoder diff`, `supercoder commit` (mensaje generado y `git add -A`, sin push) y `/diff`/`/review` en la TUI (`/review` usa el agente `plan`).
- Sesiones: `session export|import|delete`. El export es Markdown con herramientas plegadas y un bloque `<!--sc-json ... -->` que hace la importación exacta; sin él se leen las secciones `## Usuario`/`## Asistente`.
- LSP: `"lsp"` por glob con `"command"` (array). Tras editar se arranca el servidor, se envía `initialize`/`initialized`/`didOpen`, se esperan 5 s los `publishDiagnostics` del fichero y se cierra con `shutdown`/`exit`. Los mensajes usan `Content-Length` y se atienden las peticiones del servidor con `result: null`.
- Modos: `read-only`, `ask`, `auto` y `full` (alias `full-access`). `--mode`, `"mode"` en la configuración y `/mode` en la TUI; el modo se guarda en `sessions/<id>/mode.txt`. `full` no pregunta, permite secretos y desactiva el sandbox; `auto` solo convierte los `ask` en `allow` (mantiene `deny` y secretos).
- Sandbox: `"sandbox"` o `--sandbox` envuelve `bash` con `bwrap` (raíz de solo lectura, cwd escribible, `/tmp` aislado, red compartida). Si `bwrap` falta, la herramienta falla en vez de ejecutarse sin confinar.
- Pruebas añadidas: `tests/test_lsp.py` con `tests/mock_lsp.py`, `tests/test_modes.py` (modos, secretos y sandbox) y `/mode` en `tests/test_tui_commands.py`.

## Notas de implementación (Fase 4)

- `/btw PREGUNTA` lanza `supercoder run` en una sesión temporal sin historial y con modo `ask` (no pregunta: las peticiones de permiso se deniegan), y la borra al terminar; la respuesta se añade solo al historial de pantalla. `/summary` copia los mensajes de la sesión a otra temporal, resume con `--continue` y modo `read-only` y también la borra. Ninguna de las dos contamina `messages.json` ni `mode.txt` de la sesión principal.
- Si el hijo calla 2 minutos, la consulta se corta y se informa; las dos esperan con el mismo indicador que un turno normal.
- El resumen de compactación pide rutas reales con `ruta:línea` en la sección de estado.
- Pruebas: `tests/test_tui_commands.py` cubre `/btw` (sesión aparte sin el historial) y `/summary` (copia con contexto y sin sesiones temporales al final).
- 4.3: `task` acepta `background: true`. El hijo se lanza con un pequeño script `sessions/<id>/bg/<tarea>.sh` dentro de `setsid` (si no existe, con `sh` en la misma sesión), escribe sus eventos en `<tarea>.raw`, su stderr en `<tarea>.err` y el código de salida en `<tarea>.code` (su existencia marca el final). La llamada devuelve el id `bg-<ms>-<call>` sin esperar; el subagente corre sin cliente, así que los permisos `ask` se deniegan.
- La TUI comprueba `bg/` mientras espera al usuario (cada 500 ms) y durante un turno (700 ms): anuncia `· tarea en segundo plano ...` en el historial de pantalla, marca `.seen` y suena la campana.
- El informe entra en el siguiente turno: `run` antepone a la petición del usuario `Background tasks that finished since the last turn:`, marca `.given` y no lo repite. Funciona igual con `--format json`, donde el cliente no puede recibir eventos después del turno.
- Pruebas: `tests/test_fase4.py` (la llamada no espera, `.code`/`.raw`/metadatos, inyección única del informe) y `tests/test_tui_background.py` (aviso en pantalla y marca `.seen`).
- 4.4: `"catalog": { "url": "https://models.dev/api.json", "ttl_hours": 24 }` acepta el formato de [models.dev](https://models.dev) (`proveedor → models → modelo`, con `cost.input/output` y `limit.context`) y uno plano (`modelo → { cost, context, aliases }`); los precios son USD por millón de tokens. `supercoder models [--refresh]` y `/models` listan configurados y catálogo, y `--model` resuelve primero `"aliases"` de la configuración y después los `aliases` del catálogo cacheado (sin descargar en mitad de un turno).
- La descarga usa `curl` con 8 s de espera (la TUI, 2,5 s) y se guarda en `$SUPERCODER_HOME/models-cache.json`, cuya primera línea lleva marca de tiempo y URL; sin red se muestra la copia anterior con un aviso. El catálogo solo se descarga al listar o al refrescar, nunca al arrancar.
- Pruebas: `tests/sal/test_catalog.sal` (ambos formatos, precios, contexto y alias) y `tests/test_catalog.py` (descarga única, caché sin servidor, refresco fallido y alias aplicado al modelo enviado).
- 4.6: la paleta se guarda en `$SUPERCODER_HOME/tui-theme` (seis índices de 256 colores: accent, ok, info, warn, err, dim) y los atajos en `$SUPERCODER_HOME/tui-keys` (una línea `acción byte`); ambos ficheros se escriben al arrancar la TUI desde la configuración, y las funciones de dibujo y el compositor los leen de disco. Así `/theme` y los atajos cambian sin arrastrar estado por el bucle ni reiniciar. Un tono a `0` desactiva ese color (`mono` deja solo la negrita) y un atajo no válido vuelve al de por defecto.
- Los avisos (`bell`, `osc` con `OSC 9`, `command` con `sh -c` y el texto en `$1`) se envían por stderr al terminar un turno (o con error) y al terminar una tarea en segundo plano; sin `"notify"` se mantiene la campana.
- Pruebas: `tests/sal/test_theme.sal` (presets, tonos, parseo de `theme`/`keys`, texto de aviso) y `tests/test_tui_theme.py` (ficheros generados, `/theme`, Ctrl-X como cancelar y `OSC 9` al acabar el turno).

## Orden recomendado

1. Fase 1 completa (1.1–1.7): son cambios pequeños y localizados, con tests PTY y mock LLM ya disponibles, y eliminan los tres riesgos que más duelen.
2. Después 2.1, 2.4 y 2.5 (hechos): MCP, comandos propios y hooks dan el mayor salto cualitativo antes de entrar en LSP y sandbox.
3. Fase 3 según las decisiones D1–D3.
