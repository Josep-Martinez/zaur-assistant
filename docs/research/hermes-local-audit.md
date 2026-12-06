# Auditoría del código local de Hermes

**Fecha:** 6 de diciembre de 2026. **Revisión:** `v0.23.6`, `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.

Esta auditoría usa el árbol presente en `engine/`. La correspondencia de archivos con el árbol GitHub del commit fijado se cotejó mediante la API oficial; GitHub no verificó la firma del commit. `python3 scripts/verify_hermes_vendor.py` pasa desde macOS contra la línea base local: 28.327 archivos verificados, 44 finales CRLF normalizados según atributos Git y 0 diferencias de contenido o modo restantes. Hermes v0.23.6 se instaló en imágenes Docker ARM64/AMD64 y corrió en Compose; una conversación mock y persistencia de sesión pasaron. Una repetición del instalador en contenedor confirmó su salida idempotente. No se conectaron cuentas ni se descargaron modelos. Ollama local ya tenía `qwen3.5:4b` y `qwen2.5:3b`; el primero pasó inferencia directa, pero el relay Compose no alcanzó el Ollama ligado a loopback del Mac. Esto no sustituye verificación criptográfica de autoría ni instalación en host real.

## Integridad del árbol

| Comprobación | Resultado local |
| --- | --- |
| Archivos físicos / archivos rastreados presentes después de la poda GitHub y de añadir los cinco archivos ignorados | 28.327 / 28.327 |
| Tamaño lógico medido después de la poda GitHub | 276.904.974 bytes |
| `.git`, `.gitmodules`, gitlinks | No encontrados en `engine/`; no hay submódulos declarados ni inicializados |
| Enlaces simbólicos / punteros Git LFS | No encontrados |
| Revisión y árbol upstream | GitHub API: commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, árbol `2ff79868c0292a25e97655bb836fc5d36c1839a8` |
| Correspondencia local de contenido | La comparación por API previa confirmó las rutas conservadas salvo `.github/**` y `.coderabbit.yaml`; el verificador inicial reportó 44 diferencias. Una comparación completa con el índice ZAUR demuestra que las 44 son CRLF de los 44 archivos PowerShell: 44/44 coinciden tras normalizar, 0 diferencias de contenido restantes y 0 de modo. La ejecución corregida del verificador local pasa contra su línea base; no demuestra la firma del commit |
| Firma del commit | GitHub `verification.verified=false`; no se presenta como firma válida ni attestation |
| Verificador reproducible | Añadido; compara modos por separado y normaliza CRLF solo si lo indican los atributos EOL efectivos de Git. La ejecución corregida pasa localmente; no depende de DNS al usar la línea base guardada |

El índice de ZAUR contiene el commit de importación del árbol, no el historial de Hermes. La comparación de contenido demuestra que el árbol local conservado corresponde al commit consultado en GitHub. Como GitHub no verificó la firma de ese commit, la conclusión se limita a identidad de contenido respecto de la fuente consultada.

Cinco archivos que existen en este checkout están ignorados por `engine/.gitignore`. Sus Git blob SHA-1 coinciden con los del árbol upstream y ya se añadieron con `git add -f`; están rastreados en el índice y en `HEAD`:

| Ruta | Motivo de ignorado | Efecto observado |
| --- | --- | --- |
| `engine/apps/desktop/electron/get-windows.d.ts` | SHA-1 `5e6449c717a69317091f166142b5d4eeced5db60`; declaración generada | Solo afecta la construcción de Desktop |
| `engine/apps/desktop/src/plugins/hello-runtime/plugin.runtime.js` | SHA-1 `4d9792551d2bd7fc972bc4f66c3896cc2f045f28`; artefacto JavaScript ignorado | Ejemplo de desarrollo de plugins |
| `engine/skills/creative/p5js/references/export-pipeline.md` | SHA-1 `27f0b4cd54966a7983027a28b9f965f6156d9486`; prefijo `export*` | Referenciado por la skill p5.js |
| `engine/skills/creative/p5js/scripts/export-frames.js` | SHA-1 `b02c0a24b79c11ff0af2602da1140094e27a3848`; prefijo `export*` | Referenciado por `render.sh` de esa skill |
| `engine/website/src/data/userStories.json` | SHA-1 `7c8a8580f5da2150e1de8ae294cbef99d43e3260`; directorio `data/` ignorado | Importado por la web del sitio |

Los dos archivos p5.js están presentes y rastreados junto con los otros tres archivos de la tabla. El instalador comprueba solo archivos necesarios para el runtime; no certifica por sí mismo el árbol completo.

## Mapa del código y dependencias internas

| Área | Código local | Papel y dependencia | Decisión inicial ZAUR |
| --- | --- | --- | --- |
| Loop y proveedor | `run_agent.py`, `agent/`, `providers/`, `hermes_agent/`, `hermes_platform/` | Ciclo del agente, contexto, selección de proveedor y despacho de herramientas | Imprescindible; conservar Ollama como único endpoint admitido |
| CLI y arranque | `pyproject.toml:[project.scripts]`, `hermes_cli/`, `hermes_bootstrap.py`, `hermes_constants.py` | `hermes` → `hermes_cli.main:main`; `hermes-agent` → `agent.legacy_cli:main`; `hermes-acp` → `acp_adapter.entry:main` | Conservar el arranque de gateway requerido; excluir ACP y superficies administrativas no necesarias |
| Gateway y sesiones | `gateway/`, `tui_gateway/`, `persistence/`, `session_rules/` | Adaptadores, sesiones, RPC, persistencia y protocolo de transporte | Conservar runtime y sesiones; mantener canales apagados hasta cerrar autorización |
| Herramientas | `tools/`, `terminal_backends/`, `browser/` | Registro de herramientas y adaptadores locales/remotos | Mantener solo las operaciones ZAUR autorizadas; no confundir ocultar una herramienta con aislarla |
| Memoria, jobs y skills | `memory` dentro de CLI/agente, `cron/`, `skills/` | Memoria/sesiones, scheduler, prompts y procedimientos cargables | Reutilizar memoria/scheduler con políticas; no dar al modelo creación libre de jobs ni scripts |
| Extensiones | `plugins/`, `plugin-catalog/`, `optional-mcps/`, `optional-skills/` | Código Python cargable, catálogo de plugins, servidores MCP y contenido opcional | No cargar ni instalar en esta fase; inspeccionar plugins bundled por separado |
| Gestión de dependencias | `pm/`, `pyproject.toml`, `uv.lock`, `pm/lock.json` | Instalación, registro de versiones y selección de extras/herramientas | Reutilizar el flujo oficial; no sustituir aún su selección por una lista inventada |
| Interfaces upstream | `web/`, `apps/desktop/`, `ui-tui/`, `website/` | Dashboard, shell Electron, TUI React/Ink y sitio público | No construir para ZAUR; se desarrollará una UI propia estrecha |
| Material de desarrollo | `tests/`, `tests-js/`, `evals/`, `nix/`, `docker/`, `contributors/` | Pruebas, evaluación, empaquetado y documentación upstream | Mantener las pruebas pertinentes; seleccionar el material de desarrollo que se excluya de una distribución mínima tras validar dependencias |

El grafo funcional observado es: entry point `hermes` → parser/dispatch en `hermes_cli` → `gateway.run` → configuración y perfiles en `hermes_cli`, sesiones/adaptadores en `gateway`, trabajadores de turno en `agent`, registro en `tools.toolsets`/`tools.registry`, proveedor en `providers` y persistencia en `persistence_assembly`/SQLite. `tools.toolsets` mezcla registro estático con herramientas aportadas por plugins y MCP. Este es un mapa de dependencias de paquetes, no un grafo completo: imports condicionales, descubrimiento dinámico y plugins impiden declarar segura una poda solo con imports estáticos.

La dependencia Python declara `>=3.11,<3.15`; el comentario del lock indica que el pin de runtime preferido es Python 3.14. El árbol tiene 47 dependencias Python directas, 56 extras y 338 entradas de paquete en `uv.lock`. `pyproject.toml` define tres scripts de consola: `hermes`, `hermes-agent` y `hermes-acp`.

El extra `all` incluye nueve extras del mismo paquete: `cron`, `pty`, `mcp`, `uvloop`, `sms`, `acp`, `google`, `web` y `youtube`. El instalador upstream ofrece omitir Chromium y Computer Use, pero esos flags no reducen `all`. ZAUR mantiene esa selección para no inventar una instalación mínima sin regresiones; es un riesgo de tamaño y superficie que queda pendiente.

`uv.lock` fija el grafo Python. La instalación nativa también necesita obtener el bootstrap `uv`/Python y paquetes según el flujo de Hermes; por ello, el instalador no necesita el repositorio de Hermes en Internet, pero la instalación de dependencias no es offline. Los manifiestos de Node/PNPM están en la raíz de `engine/`, `web/`, `ui-tui/`, `apps/desktop/`, `apps/shared/`, `website/` y otras áreas. El código de interfaz usa Node `>=26` y PNPM fijado en `pm/lock.json`; no se instala con el nuevo flujo de ZAUR.

## Inventario SPDX y cobertura de licencias

Se generaron cinco inventarios SPDX 2.3 a partir de los locks existentes, disponibles en [`docs/research/sbom/`](sbom/README.md): 338 entradas del lock Python del motor, 5 del lock Python del gestor de paquetes, 1.211 de PNPM, 1.271 del package-lock del sitio y 164 del package-lock del bridge. Cada SBOM incluye además su paquete raíz. Los recuentos se solapan y cubren código/proyectos upstream que ZAUR no instala o construye.

Las dependencias Python y PNPM no llevan declaración de licencia en sus locks: esos 1.554 registros quedan en `NOASSERTION`. Los dos package-lock npm sí tienen declaraciones de licencia para 1.430 de 1.435 dependencias; cinco siguen sin declaración. Estos archivos sirven como base de inventario, no verifican compatibilidad legal ni sustituyen el SBOM de la instalación final. El escaneo de OSV/licencias configurado en CI aún no se ha ejecutado. Los assets y dependencias de sistema se revisan aparte en [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md).

## Interfaz upstream: referencia y componentes reutilizables

| Producto | Implementación y dependencias | Capacidad sensible | Decisión |
| --- | --- | --- | --- |
| Dashboard (`engine/web/`) | Workspace PNPM; React/Vite, `@hermes/shared`, `@nous-research/ui`, xterm.js + addons, Plot/Three.js; backend Python `hermes_cli/web_server.py` y routers | La página de chat incrusta `hermes --tui` por PTY/WebSocket en `/api/pty`; contiene gestión de archivos, cron, skills, plugins, MCP, canales y webhooks | Mantener solo como upstream de referencia; no usar como base de ZAUR Web |
| Webapp de navegador (`apps/desktop` en modo web) | Reutiliza el renderer React de Desktop y `apps/shared`; `apps/desktop/scripts/build-webapp.mjs` construye la variante web sin empaquetar Electron | El bridge del navegador crea `/api/host-terminal`, además de archivos/subidas, plugins Desktop, conexiones/relays y otros RPC. `web_server_surface.py` marca varias de esas capacidades como permitidas; `/api/ws` no aplica una allowlist por superficie | Mejor referencia visual y de interacción. Reutilizar componentes presentacionales o contratos concretos tras revisión; no desplegar la Webapp actual ni conectar su API amplia |
| Desktop nativo | Electron, React, `@hermes/shared`, `node-pty`, `simple-git`, `electron-updater`, Node >=26, PNPM 12 y módulos nativos | IPC accede al host; incluye terminal, Git con escritura y actualización propia | No construir ni ejecutar para ZAUR. La fuente se conserva en `engine/`; el instalador actual copia el árbol Hermes completo, así que excluir Electron del payload instalado queda pendiente de una poda y regresión justificadas |
| TUI | CLI y `ui-tui/` (`@hermes/ink`, Ink/React, `@hermes/shared`), más puente de procesos | Terminal interactiva del host y comandos slash | No es la UI web de ZAUR; tampoco debe quedar disponible por PTY en una interfaz remota |

La UI futura puede tomar componentes visuales seleccionados de `apps/desktop` y tipos/protocolos puntuales de `apps/shared`, después de comprobar cada dependencia y licencia. Debe hablar con un API ZAUR pequeño y con una allowlist aplicada por el servidor: el dispatcher `/api/ws` de Hermes registra métodos amplios y la validación de schemas no autoriza operaciones. El chat podrá reutilizar la autoridad de sesiones de Hermes por un transporte restringido, sin TUI/PTy ni terminal. No copiar el puente de navegador completo, el Dashboard legacy, IPC Desktop, Git local, rutas de administración, relay, túneles o el gateway completo. La escucha deberá fallar si no es loopback o socket Unix.

## CodeRabbit, CI y revisión de PR

`engine/.coderabbit.yaml` ya había sido retirado por el usuario. En la consolidación se eliminó `engine/.github/` completa: 73 archivos versionados, incluidos 48 workflows, 11 acciones compuestas y configuraciones auxiliares. La línea base y los hashes del estado local previo están en [hermes-vendor-baseline.md](hermes-vendor-baseline.md); no prueban identidad con upstream. La única CI de ZAUR vive ahora en `.github/` raíz y no contiene revisiones de código, comentarios, publicación ni credenciales.

Se localizaron las skills upstream `skills/software-development/github` (incluye ciclo de PR, `gh` y revisión), `skills/software-development/requesting-code-review`, `skills/software-development/simplify-code`, `optional-skills/software-development/pr-lens` y `optional-skills/software-development/subagent-driven-development`. El perfil de ZAUR las desactiva por sus nombres mediante la opción `skills.disabled`, cuya semántica existe en `tools/skills_tool.py` y `agent/skill_utils.py`. Esta es una configuración preparada, no una prueba de ejecución; los archivos upstream se conservan porque todavía no se autorizó podar componentes.

El código incorporado conserva `gateway/platforms/webhook.py` con entrega `github_comment` y `hermes_cli/web_routers/git.py` con rutas `/api/git/review/*`, además de operaciones Git en Desktop. La eliminación de CI no borra ni aísla estos módulos. No habilitar esas rutas, credenciales `gh`, comentarios, reviews, commits, merges ni escritura GitHub. El conector ZAUR futuro solo leerá metadatos, fechas y estado de checks.

## Rutas de ejecución y capacidades que deben permanecer bloqueadas

| Ruta real | Código/puntos de entrada | Efecto y decisión |
| --- | --- | --- |
| Tool `terminal` | `tools/terminal_tool.py`, `process_manage` | Ejecuta comandos arbitrarios; puede dejar procesos persistentes. No habilitar para el modelo |
| Tool `code_execution` | `tools/code_execution_tool.py`, `tools/code_kernel.py` | Ejecuta Python en un kernel persistente. El término “sandbox” no acredita una jaula del SO; no habilitar |
| Escritura y lectura de archivos | Herramientas de `tools/file_operations.py` y `agent/file_safety.py` | Leer, escribir, parchear y buscar rutas accesibles al usuario del proceso; las guardas no confinan a nivel del SO. Evitar filesystem general |
| RPC/TUI de comandos | `tui_gateway/methods_tools.py`: `shell.exec`, `cli.exec`, `command.dispatch`, `quick_commands` | Rutas de ejecución desde el protocolo del gateway; algunas usan `shell=True`. No exponer ese RPC a la Web de ZAUR |
| Comando `!` | `gateway/session_shell.py` | Lanza shell en el host desde la sesión; no depende del toolset `terminal` |
| Slash commands | `gateway/slash_commands*.py`, `hermes_cli/commands.py` | `/goal`, `/loop`, `/refine`, `/review`, `/yolo`, `/approvals` y comandos de administración usan un registro separado. `/goal gate add` llega a `hermes_cli/goals.py` y ejecuta el gate con `shell=True`; `/yolo` puede omitir aprobaciones de comandos |
| Cron, loops, delegación y Kanban | `tools/cronjob_tools.py`, herramientas de delegación, `cron/`, `hermes_cli/kanban*` y comandos de goals | Jobs persistentes y rutas de trabajo autónomas; cron puede admitir scripts. Scheduler configurado por usuario no equivale a crear scripts desde el modelo |
| Hooks | `agent/shell_hooks.py`, `gateway/run_inbound_hooks.py`, configuración gestionada desde routers | Hooks de entrada/salida configurados ejecutan shell; no aceptar hooks no revisados |
| Plugins y MCP | `plugins/`, `tools/mcp/`, `optional-mcps/` | Plugins ejecutan Python in-process; MCP puede iniciar comandos/procesos y abrir destinos configurados. `plugins.enabled: []` no prueba que ningún plugin bundled se cargue |
| Navegador y control de escritorio | `tools/browser_use_cli.py`, `tools/browser_vault_tool.py`, `tools/computer_use/` | Código JavaScript en páginas y control de sesión/navegador autenticado o del escritorio; no habilitar en el servicio |
| Webapp/IPC Desktop | `hermes_cli/web_server_surface.py`, `web_routers/`, `apps/desktop/electron/` | Terminal, archivos, enlaces del host, conexiones y Git; no utilizar como frontend ni proxy |
| Webhooks | `gateway/platforms/webhook.py` | La entrega `github_comment` invoca `gh pr comment`; no configurar webhooks ni credenciales GitHub de escritura |
| Gestión de extensiones | CLI/catalog/skill-management y módulos de `plugins_context.py` | Puede descubrir, instalar o ejecutar extensiones según la ruta; mantener instalación lazy y catálogo desactivados y verificar el estado efectivo |

Los bloqueos de `agent.disabled_toolsets` solo cambian la lista de herramientas presentada al agente. No bloquean RPC del gateway, slash commands, plugins, hooks, MCP ni acceso del proceso al host. En `gateway/slash_access.py`, la restricción de slash commands solo se activa cuando se define `allow_admin_from` para el canal; si no está definido, la puerta de administración queda desactivada. Como los canales están vacíos, no hay una ruta de usuario remota configurada ahora. Antes de activar cualquier canal se debe restringir la identidad y, para excluir un comando de todos los administradores, retirarlo/denegarlo server-side o no exponer esa entrada.

La comprobación dinámica en Compose temporal añadió un inventario CLI: `hermes plugins list --plain --json` devolvió 56 plugins bundled, 53 con estado `enabled` y tres `not enabled` (`chronos`, `disk-cleanup`, `security-guidance`); `hermes skills list` mostró cero skills hub-installed, builtin o local y cero activas. El código fuente explica ese estado: `hermes_cli/plugins_cmd.py:_plugin_status` trata bundled `backend`, `platform` y `model-provider` como default-on; `plugins_discovery.py:gate_manifest` auto-carga backends, difiere plataformas y deja providers a su discovery específico. Por tanto, `plugins.enabled: []` no apaga todas las categorías bundled. El listado no prueba qué módulos se importaron durante la ejecución; hacen falta logs/trace de carga, schemas y handlers efectivos y pruebas negativas antes de habilitar canales.

## Aislamiento para un proceso continuo

### Linux nativo

- Usuario de sistema dedicado `zaur`, sin login, `sudo`, grupos personales ni acceso al socket Docker. Código y launchers propiedad de root, sin escritura para el proceso.
- Estado y caché en rutas explícitas bajo `/var/lib/zaur`; configuración administrada de solo lectura; credenciales en proceso/conector separado y con permisos mínimos. No bastan volúmenes separados si el mismo proceso puede leerlos.
- `systemd` con `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`, `PrivateDevices`, `NoNewPrivileges`, `ProtectKernel*`, `ProtectControlGroups`, `RestrictSUIDSGID`, `RestrictRealtime`, `LockPersonality`, `SystemCallArchitectures=native`, `RestrictAddressFamilies` y `ReadWritePaths` mínimos. La unidad actual es una mitigación propuesta, no una prueba de confinamiento; revisar syscall/capabilities/paths con Hermes real en Mint y Ubuntu.
- Gateway ligado a loopback y autenticación/administración restringida; Ollama ligado a `127.0.0.1`. Filtrado de egress por destino. La unidad actual permite loopback completo, que también contiene otros servicios locales: no asumir que `IPAddressAllow=127.0.0.0/8` autoriza solo Ollama.
- Alertas, límites de memoria/CPU/PIDs, rotación y retención de logs, reinicio controlado, backup cifrado y actualización manual con rollback.

### Docker de desarrollo

Rootfs de solo lectura, usuario no root, `cap_drop: ALL`, `no-new-privileges`, sin socket ni home del host, puertos no publicados y volúmenes explícitos. Esta configuración es solo de desarrollo; la red `internal` y la conexión al Ollama del host aún requieren pruebas reales.

### macOS de desarrollo

LaunchAgent ejecuta con el usuario macOS y sus permisos. No constituye un sandbox para contenido adversarial. No conectar correo, navegador autenticado ni documentos reales desde esa sesión.

## Instalación adaptada al árbol local

`scripts/install-hermes.sh` copia el código desde `engine/`, invoca del instalador Hermes únicamente `--stage python-deps` con los flags upstream `--skip-browser` y `--skip-computer-use`, publica los launchers mediante `hermes_cli/_launchers.py` y genera `install-stamp.json` con `update-mechanism external`. Evita la etapa upstream `repository` (que clona) y la etapa `products` (que construye TUI/Dashboard/Webapp/Desktop). `versions.env`, Dockerfile, Compose y CI ya no pasan una URL de repositorio.

El instalador corrió en los builds Docker ARM64/AMD64. En un contenedor temporal AMD64, una segunda ejecución imprimió `Hermes v0.23.6 (...) is already installed from the recorded local source.` y terminó por la ruta idempotente. Esta repetición no prueba instalación limpia, `python-deps` completo ni launcher/stamp en un host. La parte de dependencias aún puede bajar herramientas/paquetes; los builds también descargan Ubuntu/Python/paquetes según el lock. La ruta no ofrece instalación offline. Un directorio previo sin `.zaur-vendor.json` no se sobrescribe y requiere migración explícita. El instalador registra el pin declarado, no comprueba el SHA contra el árbol local.

## Poda progresiva propuesta

No se ha podado código runtime de Hermes. Se retiraron la configuración CodeRabbit (cambio previo del usuario) y, en esta fase, toda la carpeta `engine/.github/`. Orden sugerido:

| Fase | Reducir | Dependencias que deben conservarse | Condición y riesgo |
| --- | --- | --- | --- |
| 1. Exposición | Sin canales, sin Webapp/Dashboard, sin RPC de terminal; bloquear slash commands autónomos y hooks | CLI, gateway de servicio, config/sesiones, proveedor local y runtime | Auditoría efectiva con proceso iniciado; evitar confiar solo en YAML. `/review` de Hermes y `/review` de PR son rutas distintas |
| 2. Distribución | Omitir Desktop/Electron, `web/`, `website/`, `ui-tui/` y artefactos de CI/evals del paquete instalado | Paquete Python, ficheros de skills seleccionados, licencias y runtime | Medir imports dinámicos, assets y scripts; construcción funcional y regresiones ARM64/AMD64 |
| 3. Herramientas | Mantener lectura de correo/documentos/calendario solo cuando se implementen; excluir shell, código, browser-vault, CUA, generación y writes generales | Registro de herramientas, parser/lectores usados, autorización server-side | Probar llamadas permitidas/denegadas, prompt injection, symlinks y límites de datos |
| 4. Dependencias | Pasar de `[all]` a extras explícitos medidos | Bloqueo PM/uv y dependencias cerradas por cada herramienta admitida | El upstream `all` se usa hoy por compatibilidad. Quitar extras puede romper imports tardíos, startup, skills o reparación de dependencias |
| 5. Extensiones/automatización | No instalar plugins/MCP/catálogos; conservar cron solo como scheduler de plantillas creadas por el usuario | Scheduling de Hermes, si la fase de resúmenes lo necesita | Verificar qué plugins bundled se auto-descubren y evitar scripts modelo-generados |
| 6. GitHub de solo lectura | Sin credenciales de escritura, comentarios, revisiones de código, commits o merges; integrar solo estado/checks | Conector GitHub acotado a metadatos, fechas y estado de checks | Las skills están desactivadas por config; webhooks y rutas Git upstream siguen presentes. Validar denegaciones antes de habilitar canales |

Cada poda debe cambiar un componente por vez, registrar el delta sobre el pin, conservar sus avisos aplicables y pasar pruebas negativas y regresiones antes de distribuir.
