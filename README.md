# supercoder-sal

Reimplementación de OpenCode en Sal para soso ([D12](https://github.com/demonodojo/soso/blob/main/docs/self-improvement/DECISIONES.md)).

## Build

```bash
./build.sh
```

Genera:

- `out/bin/*` — ELF **soso** (guest; requiere SDK: `cargo xtask sal-build --cross-only` en repo `soso`).
- `out/linux/bin/*` — binarios **Linux** nativos (`sal build --target linux`); misma fuente, `import "io/…"`, con shim de syscalls en el runtime Sal.

Requiere `sal` en PATH (repo hermano `../sal`) y el repo hermano [`../salkit`](https://github.com/demonodojo/salkit) (JSON, regex, glob, HTTP, procesos…). `build.sh` ejecuta `sal install`, que enlaza en `sal_modules/` la librería estándar `io` y `salkit` según [`Sal.toml`](Sal.toml).

## Instalación en soso

Desde el monorepo soso:

```bash
cargo xtask pkg-pack supercoder-sal
soso-pkg instalar supercoder-sal
```

## Comandos

- `supercoder` — TUI (logo, sesión y compositor, como OpenCode); `exit`/`quit`/EOF para salir; el primer Ctrl-C cancela el turno en marcha (o pide confirmación si la TUI está parada) y el segundo sale. Ctrl-V pega una imagen del portapapeles (se ve como `[Image]` y el retroceso quita la última); sin portapapeles gráfico (soso), escribe o pega la ruta de la imagen y pulsa Intro, o menciónala con `@ruta` en el mensaje. Las flechas ↑/↓ recorren los mensajes ya enviados y PgUp/PgDn el historial de la pantalla. El compositor muestra una ayuda cuando está vacío; Ctrl-U borra la línea y Ctrl-W la palabra anterior. Lo que escribes mientras el agente trabaja se ve en el compositor (las flechas no se cuelan como texto) y pasa al siguiente mensaje. Cada turno corre en un proceso `supercoder run` aparte y los permisos se preguntan en línea (`[s]i / [a]siempre / [N]o`). La TUI reanuda al arrancar la última sesión (o la de `--session ID`); `/new` empieza otra, `/sessions` las lista y `/sessions N` cambia, `/undo` y `/redo` revierten o restauran el último turno, `/compact` e `/init` resumen el historial y crean `AGENTS.md`, `/comandos` lista los comandos propios y `/NOMBRE [args]` ejecuta uno, `/diff` muestra el diff de git, `/review` lo revisa con el agente plan y `/editor [texto]` redacta el mensaje en `$EDITOR` (o `$VISUAL`) y lo envía al cerrar. `/btw PREGUNTA` responde una consulta lateral en una sesión desechable y sin el historial (solo se muestra) y `/summary` pide un resumen estructurado (Objetivo, Hecho, Ficheros, Estado, Pendiente) con rutas `ruta:línea`, también fuera del historial. La barra superior muestra los tokens acumulados y el porcentaje de contexto usado.
- `supercoder --version` (0.5.0)
- `supercoder run [opciones] <prompt>` — agente de código con herramientas, historial real, permisos, subagentes e imágenes (ver abajo)
- `supercoder session list | export ID [--out RUTA] | import RUTA [--session ID] | delete ID` — sesiones guardadas, exportación a Markdown e importación
- `supercoder diff` — estado y diff pendiente de git
- `supercoder commit [--model MODELO]` — añade todo y crea un commit con un mensaje generado (no hace push)
- `supercoder undo|redo [--session ID]` — deshace o rehace las escrituras del último turno
- `supercoder compact [--session ID]` — resume el historial a mano
- `supercoder init` — crea `AGENTS.md` con los comandos de build y test detectados
- `supercoder models [--refresh]` — modelos configurados y catálogo remoto, con precios y alias
- `supercoder agents` — agentes disponibles
- `supercoder skills` — skills descubiertos (proyecto y usuario)
- `supercoder mcp list | add NOMBRE COMANDO [ARGS...] | add NOMBRE --url URL | remove NOMBRE` — servidores MCP en la configuración del proyecto
- `supercoder tool NOMBRE JSON [--yes]` — ejecuta una herramienta sin modelo (depuración)
- `soso-improve-sal campana <dir>` — coordinador (captura, diez pasos, validación); lanza `supercoder run --format json --yes`
- `supercoder reinstalar` — reinstala vía `soso-pkg` (borrador)

### `supercoder run`

| Opción | Efecto |
|--------|--------|
| `--format json` | Eventos JSON por líneas (si no, solo el texto final) |
| `--session ID` / `--continue` | Sesión (por defecto `default`); `--continue` recarga el historial |
| `--max-turns N` | Vueltas del bucle (por defecto 60) |
| `--model M` / `-m M` | Modelo (`supercoder.json`, `claude:<alias>`) |
| `--agent NOMBRE` | Agente (`build`, `plan`, `general`, `explore` o uno propio) |
| `--interactive` | Pregunta los permisos `ask` al cliente (evento `permission_request`, respuesta por stdin) |
| `--yes` | Aprueba sin preguntar los permisos `ask` |
| `--mode MODO` | `read-only`, `ask`, `auto` o `full` (también `full-access`); se guarda en la sesión |
| `--sandbox` | Ejecuta `bash` dentro de `bwrap` (raíz de solo lectura, cwd escribible) |
| `--osc7501` | Con `--format json`, emite los informes OSC 7501 por stderr (lo usa la TUI) |
| `--file RUTA` | Adjunta un fichero o una imagen (repetible); también `@ruta` en el prompt |
| `--` | Lo que sigue es el prompt |

El historial completo se guarda en `$SUPERCODER_HOME/sessions/<id>/messages.json` (por defecto `~/.local/share/supercoder`, `/var/supercoder` en soso), junto con las tareas (`todos.json`), el modo de permisos (`mode.txt`), los permisos concedidos con «siempre» (`grants.txt`) y las imágenes previas y posteriores de cada turno en `undo/` (hasta 4 MB por fichero) para `undo`/`redo`.

### Herramientas

`read` (líneas numeradas, directorios, imágenes; si el fichero no existe sugiere nombres parecidos), `write`, `edit` (texto exacto, tolera la sangría y los finales CRLF, `replaceAll`; devuelve un fragmento del resultado y, si falla, dónde aparece la primera línea), `multiedit` (varias sustituciones atómicas en un fichero), `list`, `glob`, `grep` (regex o literal, `include`, `ignoreCase`, `context`), `bash` (timeout, salida recortada; un proceso en segundo plano no bloquea la orden), `todowrite`/`todoread`, `skill`, `memory`, `webfetch` (URL → texto, con caché), `websearch` (si hay proveedor configurado) y `task` (subagentes). Los esquemas JSON se envían al modelo y los argumentos se validan; los errores vuelven al modelo para que corrija.

### Instrucciones del proyecto

`AGENTS.md` o, si no existe, `CLAUDE.md`, se buscan desde el directorio de trabajo hasta la raíz del repositorio (donde está `.git`, o la raíz del sistema si no hay); se cargan de la raíz al cwd, y el más cercano va al final y manda. Un fichero puede incluir otros con una línea `@ruta` (relativa a él, hasta dos niveles). Cada fichero se corta a 20000 bytes.

### Skills

Un skill es una carpeta con un `SKILL.md` (frontmatter `name`, `description`, y opcionalmente `disable-model-invocation: true`; admite `description: >-` y `|`). Se buscan, y gana el primero con un nombre dado, en:

1. el directorio de trabajo y sus ascendientes hasta la raíz del repositorio: `.agents/skills`, `.supercoder/skills`, `.opencode/skills`, `.claude/skills`;
2. el directorio del usuario: `~/.agents/skills`, `~/.supercoder/skills`, `~/.config/opencode/skills`, `~/.claude/skills` (se siguen los enlaces simbólicos).

El prompt de sistema lista cada skill con su descripción (recortada) y el modelo lo carga con la herramienta `skill` antes de empezar la tarea: recibe el cuerpo, el directorio base y los ficheros que lo acompañan, que puede leer sin pedir permiso. El usuario también puede invocar uno escribiendo `/nombre argumentos` al principio del prompt (`$ARGUMENTS` se sustituye en el cuerpo). `supercoder skills` los lista; las reglas `permission.skill` permiten `allow`/`ask`/`deny` por nombre.

### Servidores MCP

`"mcp"` en `supercoder.json` declara servidores [MCP](https://modelcontextprotocol.io):

```json
{
  "mcp": {
    "fs": { "command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "."],
            "env": { "API_KEY": "..." }, "timeout_ms": 30000 },
    "docs": { "url": "http://127.0.0.1:8765/mcp", "headers": { "Authorization": "Bearer ..." } }
  }
}
```

Los servidores `command` hablan JSON-RPC por stdio (se lanzan al empezar el turno y se cierran al terminar); los de `url` usan Streamable HTTP, con `Mcp-Session-Id` y cabeceras propias. Tras `initialize` y `tools/list`, cada herramienta se ofrece al modelo como `servidor_herramienta` (minúsculas; lo que no sea letra, dígito o `_` pasa a `_`), con su esquema y su descripción. `supercoder mcp add` escribe en `.supercoder/supercoder.json` (o `supercoder.json`) y `remove` la quita; las reglas `permission.mcp.<servidor>` deciden `allow`/`ask`/`deny` por servidor.

### Comandos propios

Un fichero `NOMBRE.md` en `.agents/commands`, `.supercoder/commands`, `.opencode/commands` o `.claude/commands` (también bajo `$HOME`) define `/NOMBRE` en la TUI. El frontmatter admite `description`, `agent` y `model`; en el cuerpo, `$ARGUMENTS` se sustituye por el texto que sigue al comando (si no aparece, se añade al final) y cada línea que empieza por `!` se ejecuta con el shell del proyecto y se reemplaza por su salida. Tab completa los nombres y `/comandos` los lista.

### Hooks

`"hooks"` asocia eventos con un comando (o una lista): `session.start`, `tool.before`, `tool.after`, `edit.after` y `stop`. Cada hook recibe un objeto JSON por stdin (`event`, `session`, `tool`, `input`, `output`, `cwd`…). Si un `tool.before` sale con código 2, la herramienta no se ejecuta y su salida vuelve al modelo como motivo; la salida del resto de hooks se añade al resultado de la herramienta.

```json
{ "hooks": { "tool.before": "python3 .agents/hooks/check.py", "stop": ["say listo"] } }
```

### Formateador tras editar

`"formatter"` asocia un glob con un comando; tras `write`, `edit` o `multiedit` se ejecuta el primero que casa (en el orden del fichero) con `{file}` sustituido por la ruta absoluta. Un fallo no deshace la edición: se informa al modelo en el resultado.

```json
{ "formatter": { "*.sal": "sal fmt {file}", "*.ts": "npx prettier --write {file}" } }
```

### Diagnósticos tras editar

`"diagnostics"` asocia un glob con un comando de comprobación:

```json
{ "diagnostics": { "*.ts": "tsc --noEmit", "*.py": "ruff check {file}", "*.rs": "cargo check --message-format short" } }
```

Tras `write`, `edit` o `multiedit` se ejecuta el primer comando que casa (con `{file}` sustituido por la ruta absoluta). Solo se devuelven al modelo las líneas que mencionan ese fichero, o un extracto corto si el comando falla sin nombrarlo; el resultado se corta a 2 KB y un fallo no deshace la edición. Se ejecuta después del formateador y antes del hook `edit.after`.

### Diagnósticos LSP

`"lsp"` asocia un glob con un servidor LSP que hable JSON-RPC por stdio con `Content-Length`:

```json
{ "lsp": { "*.py": { "command": ["pylsp"] }, "*.ts": { "command": ["typescript-language-server", "--stdio"] } } }
```

Tras editar se arranca el primer servidor que casa, se abre el documento y se esperan sus `publishDiagnostics` (5 s como mucho); el servidor se cierra después. Los diagnósticos del fichero se añaden al resultado, cortados a 2 KB. Si el servidor no está instalado o no responde, la edición sigue igual. Se ejecuta después de `diagnostics`.

### Web

`webfetch` descarga una URL http/https con `curl` y la convierte a texto (quita scripts, estilos y etiquetas, decodifica entidades). Las respuestas se cachean 10 minutos en `$SUPERCODER_HOME/webcache`. `websearch` consulta el proveedor configurado:

```json
{ "websearch": { "provider": "searxng", "url": "http://127.0.0.1:8888", "max_results": 5 } }
```

También `"provider": "brave"` (token en `token` o `token_env`, cabecera `X-Subscription-Token`) y `"provider": "tavily"` (`token`/`token_env`). Sin proveedor configurado, la herramienta no se ofrece al modelo. Las reglas `permission.webfetch` y `permission.websearch` permiten restringirlas.

### Git

`/diff` en la TUI (o `supercoder diff`) muestra el estado y el diff pendiente, acotado. `/review` manda ese diff al agente `plan` para que señale errores y riesgos sin tocar nada. `supercoder commit` pide al modelo un mensaje con el estilo del repositorio, hace `git add -A` y crea el commit; nunca hace push.

### Exportar e importar sesiones

`supercoder session export ID` escribe un Markdown con la conversación (las herramientas plegadas en `<details>`) y, al final, un bloque `<!--sc-json ... -->` con los mensajes originales. `supercoder session import RUTA [--session ID]` recupera ese bloque (o, si falta, las secciones `## Usuario`/`## Asistente`) y `supercoder session delete ID` borra la carpeta de la sesión.

### Memoria de usuario

Las notas duraderas sobre el usuario (preferencias, decisiones, datos personales) se guardan entre sesiones en `$SUPERCODER_HOME/memory.jsonl`, una entrada por línea con texto, etiquetas y fecha. Las más recientes (hasta 20, con presupuesto de 3000 caracteres) se inyectan en el prompt de sistema bajo `# User memory`, así que cualquier proyecto y cualquier sesión las ve.

El modelo las gestiona con la herramienta `memory`: `add` guarda una nota (no duplica textos idénticos y conserva las 200 últimas), `search` busca por palabras en el texto y las etiquetas, `list` muestra las recientes y `remove` borra las que contienen una consulta. También hay `supercoder memory [add TEXTO | search CONSULTA | remove CONSULTA]` y, en la TUI, `/memory`. No se guardan secretos.

## Permisos

```json
{ "permission": { "edit": "allow", "bash": { "git status*": "allow", "rm *": "deny", "*": "ask" }, "external_directory": "ask" } }
```

Valores `allow`, `ask`, `deny`; en un objeto de patrones gana la última regla que casa. Por defecto: leer y editar `allow`, `bash` solo `allow` para comandos de lectura (`ls`, `git status`…), rutas fuera del directorio de trabajo `ask`. Sin cliente (`--interactive`) ni `--yes`, un `ask` se rechaza con un mensaje para el modelo. Los ficheros que parecen contener secretos (`.env` y `.env.*` salvo `.example`/`.sample`/`.template`, `id_rsa`, `*.pem`, `*.p12`, `*.pfx`, `.netrc`, `.git-credentials`, `.npmrc`, `.pypirc`) están **denegados** a `read`, a `grep` y a los comandos que los imprimen (`cat`, `grep`, `cp`…), también con `--yes`; se permiten explícitamente con `permission` o `permission.bash`.

### Modos de sesión y sandbox

Cada sesión tiene un modo (`--mode`, `/mode` en la TUI o `"mode"` en la configuración) que se guarda en `sessions/<id>/mode.txt`:

| Modo | Efecto |
|------|--------|
| `read-only` | Deniega editar, escribir, los comandos `bash` que no son de lectura y las herramientas MCP |
| `ask` | Comportamiento por defecto: pregunta los permisos `ask` |
| `auto` | Ejecuta sin preguntar salvo reglas `deny` y la protección de secretos |
| `full` (o `full-access`) | Sin preguntas ni restricciones: permite secretos y rutas denegadas, y desactiva el sandbox. Úsalo solo en entornos de confianza |

Con `"sandbox": true` (o `--sandbox`) los comandos de `bash` se ejecutan dentro de [bubblewrap](https://github.com/containers/bubblewrap): raíz de solo lectura, el directorio de trabajo escribible, `/tmp` aislado y sin PID/IPC/UTS compartidos; la red sigue disponible. En modo `full` el sandbox se desactiva. Si `bwrap` no está instalado, el comando falla con un mensaje claro en vez de ejecutarse sin confinar.

### Agentes y subagentes

Integrados: `build` (todo), `plan` (solo lectura), `general` y `explore` (subagentes). Propios en `.supercoder/agents/NOMBRE.md`, `.opencode/agents/NOMBRE.md` o `.claude/agents/NOMBRE.md` con frontmatter (`description`, `mode: primary|subagent|all`, `model`, `tools`, `permission`) y el prompt en el cuerpo. La herramienta `task` lanza un subagente como proceso hijo (profundidad 1); sus eventos llegan al cliente anidados como `subagent` y sus permisos se reenvían. Con `background: true` el subagente queda desacoplado del turno (`setsid`) y la llamada vuelve al instante: corre sin cliente (los permisos `ask` se deniegan), deja su estado en `sessions/<id>/bg/`, la TUI anuncia el final con una campana y el informe entra una sola vez en el siguiente turno (también con `--format json`).

### Imágenes

Un modelo con `"vision": true` recibe las imágenes como partes `image_url`. Los demás nunca las reciben (soso-llm responde 422): si hay `"vision_model": "<id>"` en `supercoder.json`, ese modelo las describe y la descripción sustituye a la imagen.

### Contexto y streaming

Antes de cada petición se compacta el historial si pasa de 56 mensajes o de `"context_chars"` (recorta salidas antiguas y, si no basta, las resume con el modelo); `/compact` o `supercoder compact` lo fuerzan. `"stream": true` en un modelo usa SSE y emite eventos `text_delta`, y `step_finish` incluye `context.used`/`context.limit`.

Si el modelo repite tres veces seguidas la misma llamada con los mismos argumentos, la tercera no se ejecuta: recibe un error que le obliga a cambiar de enfoque.

### Tema, atajos y avisos

La TUI admite tres presets de color además del de por defecto, y permite cambiar cada tono (índices de la paleta de 256 colores; `0` desactiva ese color):

```json
{
  "theme": "default",
  "keys": { "cancel": "ctrl-x", "clear_line": "ctrl-u" },
  "notify": "osc"
}
```

`"theme"` es `default`, `light`, `solarized` o `mono` (sin color), o un objeto `{ "accent": 81, "ok": 114, "info": 75, "warn": 221, "err": 203, "dim": 245 }`. En la TUI, `/theme` lista los presets y `/theme NOMBRE` cambia la paleta al momento. `"keys"` sobrescribe los atajos `cancel` (Ctrl-C), `eof` (Ctrl-D), `clear_line` (Ctrl-U), `delete_word` (Ctrl-W) y `paste_image` (Ctrl-V) con `ctrl-a`…`ctrl-z`, `tab`, `enter`, `esc`, `space` o un carácter suelto. `"notify"` decide cómo avisar al terminar un turno o una tarea de fondo: `bell` (por defecto), `off`, `osc` (secuencia `OSC 9`, que los terminales modernos muestran como notificación del sistema) o `command`, que ejecuta `"notify_command"` con el texto como `$1`.

### Estado en el terminal (OSC 7501)

El protocolo [OSC 7501](https://gist.github.com/mitchellh/7acae3abd8355c1c00287d67e96c913a) (Program Status Protocol) permite que el terminal sepa qué hace el agente y avise cuando necesita algo. `supercoder run` escribe un informe por stderr antes de cada paso (`state=working:app=supercoder:msg=<base64>`), al pedir un permiso (`state=blocked:kind=permission`) y al terminar (`done` o `error`), de modo que la pestaña o el panel del terminal muestra el estado aunque esté en segundo plano. La TUI informa además `state=idle` al arrancar, para que el terminal (p. ej. Herdr) la reconozca como agente antes del primer turno; después de cada turno no lo repite, para no pisar el `done` del hijo.

Se activa cuando `$TERM` está definido y no es `dumb`; se desactiva con `SUPERCODER_OSC7501=0`. Con `--format json` no se emite salvo que se pase `--osc7501` (la TUI lo hace para el proceso hijo de cada turno), y los subagentes nunca informan. No se envía la consulta `OSC 7501;?` porque su respuesta llegaría por stdin junto con la del usuario.

### Eventos `--format json`

Una línea por evento, con `timestamp` y `sessionID`. Compatibles con el ejecutor Rust (`runner.rs`): `step_start`, `tool_use` (`state.status` running/completed/error con `input`, `output`, `title`), `text`, `step_finish` (`tokens`), `error` (`error.data.message`). Ampliados (el ejecutor los ignora): `text_delta`, `permission_request`, `todo`, `subagent`.

### Prueba local (host Linux)

```bash
./tests/probar_http.sh   # build linux + soso, unitarios y E2E contra tests/mock_llm.py
./tests/probar_tui.sh    # sesión interactiva sin args, mock en 7422
python3 tests/mock_llm.py 7422 tests/guiones/read_edit_stop.json   # mock guionizado
out/linux/bin/supercoder run --format json "prompt"
```

En el guest, con `soso-llm serve` (token en `SOSO_LLM_API_KEY`) o un modelo real:

```sh
supercoder run --format json "lee /tmp/oc-fixture.txt"
```

## Modelos

`supercoder run --model MODELO …` (o `-m`) elige el modelo; si no se indica, se usa `"model"` de la configuración y, en su defecto, `soso-coder`. La configuración se lee primero de `.supercoder/supercoder.json` en el directorio de trabajo; si no existe, se usa `supercoder.json` en ese directorio. Si existen ambos, prevalece el archivo de `.supercoder/`. Cada modelo puede hablar con su propio `soso-llm` (puerto en loopback):

```json
{
  "model": "soso-coder",
  "models": {
    "soso-coder": { "host": "127.0.0.1", "port": 7422, "token_env": "SOSO_LLM_API_KEY", "max_tokens": 4096 },
    "otro-modelo": { "port": 7442, "vision": true, "stream": true, "context_chars": 120000 }
  }
}
```

Un modelo sin entrada en `"models"` usa 127.0.0.1:7422. El token Bearer sale de `token`, `token_env`, `token_file` o `$SOSO_LLM_API_KEY`. Sin bloque `"models"` se mantiene el comportamiento anterior (`:7442` en el fichero selecciona 7442).

### Catálogo y alias

`"catalog"` descarga un JSON con modelos, precios y contexto, y lo cachea en `$SUPERCODER_HOME/models-cache.json` (por defecto 24 h):

```json
{
  "catalog": { "url": "https://models.dev/api.json", "ttl_hours": 24 },
  "aliases": { "rapido": "soso-coder", "sonnet": "claude:sonnet" }
}
```

Se entiende el formato de [models.dev](https://models.dev) (`proveedor → models → modelo`, con `cost.input`/`cost.output` y `limit.context`) y uno plano (`modelo → { "cost": { "input", "output" }, "context", "aliases" }`). Los precios son dólares por millón de tokens. `supercoder models [--refresh]` y `/models` listan los configurados y los del catálogo con precio, contexto y alias; `--refresh` fuerza la descarga y, si falla, se usa la copia anterior con un aviso. El catálogo solo se descarga al listar, nunca al arrancar, y `--model`/`/model` resuelven los alias (primero los de la configuración y después los del catálogo cacheado).

### Ollama, LM Studio y soso-llm

Los tres hablan `POST /v1/chat/completions` con herramientas, así que no hace falta nada más que apuntar al servidor:

- **soso-llm**: el modelo por defecto (`soso-coder`, 127.0.0.1:7422, token Bearer de `token`/`token_env`/`token_file`/`$SOSO_LLM_API_KEY`).
- **Ollama**: `supercoder run --model ollama:qwen2.5-coder:7b "prompt"`. Sin configuración usa `$OLLAMA_HOST` (`host`, `host:port` o `http://host:port`; `0.0.0.0` se conecta como loopback) o `127.0.0.1:11434`, sin `Authorization` (el token de soso-llm nunca se envía a Ollama). Si no responde, el error recuerda `ollama serve` y `ollama pull`. El modelo debe soportar herramientas (Qwen2.5-Coder, Llama 3.1+, Mistral…).

- **LM Studio**: `supercoder run --model lmstudio:qwen/qwen3-coder "prompt"` (el id del modelo cargado, como lo muestra `lms ls`). Con el servidor local activo (`lms server start`) usa `$LMSTUDIO_HOST` o `127.0.0.1:1234`, sin token; si el servidor exige clave, `"token"`/`"token_env"` en el modelo. En `supercoder.json`: `"provider": "lmstudio"`.

Para fijar el modelo por defecto o las opciones, en `supercoder.json`:

```json
{
  "model": "qwen",
  "models": {
    "qwen":  { "provider": "ollama", "model_id": "qwen2.5-coder:7b", "context_chars": 60000 },
    "vl":    { "provider": "ollama", "model_id": "qwen2.5vl:7b", "vision": true },
    "otro":  { "provider": "ollama", "host": "192.168.1.20", "port": 11434, "model_id": "llama3.1:8b" }
  }
}
```

`"model_id"` es el nombre que se envía al servidor (también sirve para soso-llm); `host`/`port` mandan sobre `$OLLAMA_HOST`.

### Modelos de Anthropic (`claude -p`)

Un modelo puede ejecutarse con la CLI `claude` (Claude Code) en modo no interactivo, sin `soso-llm`:

- `supercoder run --model claude:sonnet "prompt"` (alias o id: `claude:haiku`, `claude:claude-opus-5-5`…), o
- en `supercoder.json`: `"models": { "mi-claude": { "provider": "claude" } }` y `--model mi-claude`.

Se lanza `claude -p --model <modelo> -- <prompt>` (se busca `claude` en el `PATH`) y su respuesta se emite como `text`. En este modo el bucle de herramientas, el prompt de sistema y los permisos los gestiona Claude Code, no supercoder; los tokens salen del `result` de `claude`.

## Extensión de VS Code

`vscode/` contiene una extensión con un panel de chat (barra lateral secundaria, junto al Chat → SuperCoder) que lanza `supercoder run --format json --interactive` en la carpeta del workspace con una sesión por chat y pinta los eventos: herramientas plegables con entrada y salida, lista de tareas, subagentes anidados, botones Permitir/Siempre/Rechazar para los permisos, imágenes pegadas (Ctrl+V) o adjuntas.

```bash
cd vscode && npm install
npm test                  # parser de eventos y runner (usa out/linux/bin/supercoder si existe)
npm run package           # genera supercoder-<ver>.vsix
code --install-extension supercoder-*.vsix
```

También se registra como participante del Chat nativo de VS Code: `@supercoder <mensaje>` y `@supercoder /model <nombre>` (o sin argumento para el selector). Los modelos de supercoder (`supercoder.json`, `claude:*` y `supercoder.models`) aparecen además en el desplegable de modelos del Chat (proveedor «SuperCoder»); `@supercoder` usa el que elijas ahí. Comparte modelo con el panel.

El binario se toma de `supercoder.binaryPath`; si está vacío, de `out/linux/bin/supercoder` del workspace (donde compila `build.sh`) y, si no existe, de `supercoder` en el `PATH`.

Ajustes: `supercoder.binaryPath`, `supercoder.model`, `supercoder.models` (extra del selector; los de `models` en `supercoder.json` se añaden solos), `supercoder.maxTurns`, `supercoder.autoApprove` (`--yes`), `supercoder.historyTurns` (solo `@supercoder`). Comandos: abrir chat, nuevo chat, elegir modelo, enviar selección (también en el menú contextual del editor) adjuntar ficheros y detener. El panel usa la sesión de supercoder (historial real); `@supercoder` reenvía el historial del Chat nativo.

Pruebas HTTP usan servidor mock local; no llaman a modelos reales en CI.

## Release (CI)

La versión canónica está en [`Sal.toml`](Sal.toml) (y en `version_str` de [`src/main.sal`](src/main.sal)).

1. Sube la versión en `Sal.toml` y `src/main.sal`.
2. Crea y empuja el tag que coincida: `git tag v0.5.0 && git push origin v0.5.0`.

El workflow [`.github/workflows/release.yml`](.github/workflows/release.yml) construye y adjunta:

| Artefacto | Contenido |
|-----------|-----------|
| `supercoder-sal-<ver>-linux-x86_64.tar.gz` | `out/linux/bin/supercoder`, `soso-improve-sal`, `VERSION` |
| `supercoder-sal-<ver>-soso-pkg.tar.gz` | Paquete `soso-pkg` (`paquete.txt`, `paquete.pack`, `bin/`, `share/supercoder/VERSION`) |

Empaquetado local: `./scripts/release-build.sh` (requiere repos hermanos `../sal`, `../soso` y `../salkit`).
