# Auditoría del código local de Hermes

**Fecha:** 7 de diciembre de 2026. **Revisión:** `v0.23.6`, `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.

**Nota de vigencia — 14 de diciembre de 2026:** gran parte de este informe conserva métricas históricas de procedencia, inventario SPDX y `NOASSERTION`; las cifras están supersedidas por el snapshot actual. El inventario vigente mantiene tres SBOM de lock después de retirar website promocional, Nix/node-gyp Desktop, Photon y Baileys; distingue esos locks de los snapshots históricos de Python e imágenes. Consulta la [verificación histórica de pruebas y OSV](../testing-and-ci.md#validación-incremental-histórica--snapshot-de-trabajo-sobre-head-a556171-9-de-diciembre), el estado actual al inicio de [testing-and-ci.md](../testing-and-ci.md) y el [inventario SBOM vigente](sbom/README.md#estado-vigente--9-de-diciembre-de-2026); las cifras históricas se conservan para trazabilidad.

Esta auditoría usa el árbol versionado en `engine/` y separa los cambios ZAUR registrados en el manifiesto. La verificación intermedia del 7 de diciembre encontró 58 deltas; el cotejo final del 8 de diciembre actualiza esa cifra: tag/commit/tree, blobs, modos y rutas Git oficiales contra una extracción limpia, 28.327 archivos upstream, 74 exclusiones deliberadas, 71 deltas (9 adiciones y 62 modificaciones), 44 EOL normalizados y 28.336 archivos / 277.050.746 bytes verificados, sin diferencias inesperadas. Las cinco rutas previamente ignoradas están rastreadas. Las extracciones no tienen gitlinks, symlinks ni punteros LFS; el checkout de desarrollo sí contiene symlinks/cachés ignorados en `engine/.venv`, preservados y fuera de `git archive`. El commit/tag no tienen firma verificable (`git verify-tag`: `error: no signature found`). Esta comparación demuestra correspondencia de contenido con objetos Git publicados, no identidad del autor. La instalación macOS experimental de Hermes desde `engine/` y la conversación real ZAUR→Ollama se registran en [testing-and-ci.md](../testing-and-ci.md); no validan confinamiento persistente, producción ni licencias/SBOM de distribución.

### Actualización de validación (7 de diciembre de 2026)

El cotejo final por objetos Git oficiales en copia temporal verificó 28.327 archivos upstream, 74 exclusiones y 71 deltas ZAUR (9 adiciones, 62 modificaciones), 44 CRLF normalizados y 28.336 archivos / 277.050.746 bytes verificados. No se encontraron rutas, contenido o modos inesperados, gitlinks, symlinks o punteros LFS en las extracciones. Ejecutarlo directamente en el checkout vivo puede detectar archivos ignorados de venv/caché; se conservaron y se excluyeron de los archives. El commit/tag no tienen firma verificable. La corrección del comentario de licencia de JetBrains Mono tiene blob upstream y hash local declarados; el verificador pasó en una extracción Git temporal limpia con esa corrección.

Este informe conserva la evidencia intermedia anterior al cierre de la Fase 1B. Sus resultados y pendientes de build, smoke y runner canónico quedaron superados por las ejecuciones finales registradas en [testing-and-ci.md](../testing-and-ci.md): el runner canónico pasó 138 regresiones y 116 pruebas de telemetría, las tres imágenes ARM64 se construyeron y el smoke pasó. Los errores de aquella ejecución se corrigieron. En esa sesión intermedia Hermes→Ollama no se probó; la inferencia host-local real se completó después y sus límites están registrados en la sección de validación 1C.

En aquella ejecución intermedia, después de los cambios `locked-v1`, pasaron la suite raíz (71/71), el subset seleccionado de regresiones Hermes (133 passed, 40 warnings), payload (6/6), Docker layout/preflight (10/10), cleanup del wrapper (1/1) y las cinco pruebas de `cron_fire_control` en ejecución manual en el host (5/5). El runner canónico Hermes tampoco llegó a colección por permisos en `/var/tmp/hermes-pytest-*`. Un CLI Hermes aislado con Python 3.14.2 listó 56 plugins como `not enabled` y todos los toolsets de CLI como desactivados. `gateway run` no arrancó porque el sandbox denegó el socket Unix de control, así que no había traza de imports efectivos. El build Docker inicial construyó backup y relay, pero Hermes falló por un `COPY` ausente; tras corregirlo, el siguiente build falló porque uv no podía escribir Python 3.14 en la ruta predeterminada de `/home/zaur`. La inferencia local directa con el único modelo probado en esa revisión, `qwen3.5:4b`, respondió al prompt sintético con `OLLAMA_NO_CLOUD=1`; Hermes→Ollama no se probó.

El staging actual excluye Desktop/Electron, `apps/shared`, TUI, Web, `tests/` y `tests-js/`; el website promocional ya no está en la fuente. El staging documentado en esta línea corresponde a una medición histórica de 11.588 archivos runtime / 97.874.220 bytes de fuente. El árbol staged ocupa 99.557.527 bytes en 11.590 archivos físicos al incluir `zaur-runtime-payload.json` y `.zaur-vendor.json`. Las pruebas upstream siguen en la fuente. La revisión de Webapp/Desktop no identificó un componente visual con frontera ZAUR revisada: los candidatos dependen del workspace compartido, del estado/API del Desktop y de bridges de host, así que no se extrajo UI.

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
| Interfaces upstream | `web/`, `apps/desktop/`, `ui-tui/` | Dashboard, shell Electron, TUI React/Ink y sitio público | No construir para ZAUR; se desarrollará una UI propia estrecha |
| Material de desarrollo | `tests/`, `tests-js/`, `evals/`, `nix/`, `docker/`, `contributors/` | Pruebas, evaluación, empaquetado y documentación upstream | Mantener las suites en la fuente; el staging de instalación omite `tests/` y `tests-js/` además del material de desarrollo excluido |

El grafo funcional observado es: entry point `hermes` → parser/dispatch en `hermes_cli` → `gateway.run` → configuración y perfiles en `hermes_cli`, sesiones/adaptadores en `gateway`, trabajadores de turno en `agent`, registro en `tools.toolsets`/`tools.registry`, proveedor en `providers` y persistencia en `persistence_assembly`/SQLite. `tools.toolsets` mezcla registro estático con herramientas aportadas por plugins y MCP. Este es un mapa de dependencias de paquetes, no un grafo completo: imports condicionales, descubrimiento dinámico y plugins impiden declarar segura una poda solo con imports estáticos.

La dependencia Python declara `>=3.11,<3.15`; el comentario del lock indica que el pin de runtime preferido es Python 3.14. El árbol tiene 47 dependencias Python directas, 56 extras y 338 entradas de paquete en `uv.lock`. `pyproject.toml` define tres scripts de consola: `hermes`, `hermes-agent` y `hermes-acp`.

El extra `all` incluye nueve extras del mismo paquete: `cron`, `pty`, `mcp`, `uvloop`, `sms`, `acp`, `google`, `web` y `youtube`. El instalador upstream ofrece omitir Chromium y Computer Use, pero esos flags no reducen `all`. ZAUR mantiene esa selección para no inventar una instalación mínima sin regresiones; es un riesgo de tamaño y superficie que queda pendiente.

`uv.lock` fija el grafo Python. La instalación nativa también necesita obtener el bootstrap `uv`/Python y paquetes según el flujo de Hermes; por ello, el instalador no necesita el repositorio de Hermes en Internet, pero la instalación de dependencias no es offline. Los manifiestos de Node/PNPM están en la raíz de `engine/`, `web/`, `ui-tui/`, `apps/desktop/`, `apps/shared/`, y otras áreas. El código de interfaz usa Node `>=26` y PNPM fijado en `pm/lock.json`; no se instala con el nuevo flujo de ZAUR.

## Inventario SPDX y cobertura de licencias

La generación inicial del 6 de diciembre produjo cinco inventarios SPDX 2.3 a partir de locks: 338 entradas del lock Python del motor, 5 del lock Python del gestor, 1.211 de PNPM, 1.271 del package-lock del sitio y 164 del package-lock del bridge; cada SBOM incluye paquete raíz. El 7 de diciembre se añadió el SBOM SPDX del sidecar Photon (106 dependencias y raíz). El inventario actual de siete SBOM (incluido node-gyp Nix), su alcance y los lockfiles no cubiertos están en [`docs/research/sbom/`](sbom/README.md). Los recuentos se solapan y cubren proyectos que ZAUR no instala o construye.

Las dependencias Python y PNPM no llevan declaración de licencia en sus locks: esos 1.554 registros quedan en `NOASSERTION`. Tres package-lock npm inventariados declaran licencia para 1.534 de 1.541 dependencias; siete quedan como `NOASSERTION`. El Photon sidecar es opcional/desactivado. OSV-Scanner v2.7.1 se ejecutó localmente el 7 de diciembre contra locks seleccionados y encontró alertas; sus resultados no equivalen a vulnerabilidades confirmadas del runtime instalado y requieren triage. El job hosted de CI no se ejecutó. Estos inventarios no verifican compatibilidad legal ni sustituyen el SBOM de la instalación final. Los assets, dependencias ausentes de los SBOM y detalles OSV se revisan aparte en [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md) y [el inventario SBOM](sbom/README.md).

## Interfaz upstream: referencia y componentes reutilizables

| Producto | Implementación y dependencias | Capacidad sensible | Decisión |
| --- | --- | --- | --- |
| Dashboard (`engine/web/`) | Workspace PNPM; React/Vite, `@hermes/shared`, `@nous-research/ui`, xterm.js + addons, Plot/Three.js; backend Python `hermes_cli/web_server.py` y routers | La página de chat incrusta `hermes --tui` por PTY/WebSocket en `/api/pty`; contiene gestión de archivos, cron, skills, plugins, MCP, canales y webhooks | Mantener solo como upstream de referencia; no usar como base de ZAUR Web |
| Webapp de navegador (`apps/desktop` en modo web) | Reutiliza el renderer React de Desktop y `apps/shared`; `apps/desktop/scripts/build-webapp.mjs` construye la variante web sin empaquetar Electron | El bridge del navegador crea `/api/host-terminal`, además de archivos/subidas, plugins Desktop, conexiones/relays y otros RPC. `web_server_surface.py` marca varias de esas capacidades como permitidas; `/api/ws` no aplica una allowlist por superficie | No se extrajo UI: los componentes están acoplados a `apps/shared`, paquetes de workspace, estado/API del Desktop y bridges de host. Revisar una frontera de dependencias estrecha antes de seleccionar componentes; no desplegar la Webapp actual ni conectar su API amplia |
| Desktop nativo | Electron, React, `@hermes/shared`, `node-pty`, `simple-git`, `electron-updater`, Node >=26, PNPM 12 y módulos nativos | IPC accede al host; incluye terminal, Git con escritura y actualización propia | No construir ni ejecutar para ZAUR. La fuente se conserva en `engine/`; el staging omite `apps/desktop` y `apps/shared` del payload instalado, sin podar la fuente |
| TUI | CLI y `ui-tui/` (`@hermes/ink`, Ink/React, `@hermes/shared`), más puente de procesos | Terminal interactiva del host y comandos slash | No es la UI web de ZAUR; tampoco debe quedar disponible por PTY en una interfaz remota |

No se extrajo ni reutilizó un componente visual en esta fase. El renderer depende de paquetes de workspace, estado/API del Desktop, `apps/shared` y bridges de navegador/Electron; no se encontró una frontera aislada que pudiera incorporarse sin arrastrar esas dependencias. Una futura UI ZAUR podrá reconsiderar tipos o componentes tras revisar cada dependencia y licencia. Debe hablar con un API ZAUR pequeño y con una allowlist aplicada por el servidor: el dispatcher `/api/ws` de Hermes registra métodos amplios y la validación de schemas no autoriza operaciones. El chat podrá reutilizar la autoridad de sesiones de Hermes por un transporte restringido, sin TUI/PTy ni terminal. No copiar el puente de navegador completo, el Dashboard legacy, IPC Desktop, Git local, rutas de administración, relay, túneles o el gateway completo. La escucha deberá fallar si no es loopback o socket Unix.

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
| RPC/TUI de comandos | `tui_gateway/rpc_dispatch.py`, `gateway/session_controls.py`, `tui_gateway/methods_tools.py` | `locked-v1` usa una allowlist RPC y rechaza un `method` JSON-RPC que no sea string antes del despacho. Rutas como `shell.exec`, `cli.exec` y comandos autónomos permanecen denegadas; algunas rutas upstream usan `shell=True`. Verificar las denegaciones desde ambos transportes |
| Comando `!` | `gateway/session_shell.py` | Lanza shell en el host desde la sesión; no depende del toolset `terminal` |
| Slash commands | `gateway/slash_commands*.py`, `hermes_cli/commands.py`, `hermes_cli/zaur_policy.py` | `/goal`, `/loop`, `/refine`, `/review`, `/yolo`, `/approvals` y comandos de administración usan un registro separado; `locked-v1` permite solo su allowlist informativa/stop. `/goal gate add` llega a `hermes_cli/goals.py` y ejecutaría el gate con `shell=True` si se alcanzase fuera de esa política; verificar la denegación desde runtime |
| Cron, loops, delegación y Kanban | `tools/cronjob_tools.py`, `cron/`, `gateway/run_bootstrap.py`, `gateway/cron_fire.py`, `hermes_cli/kanban*` | `locked-v1` evita iniciar el scheduler y deniega cron fire/webhooks y mutaciones cron por RPC; persisten rutas upstream y debe probarse cada entrada. Cron puede admitir scripts fuera de este perfil |
| Hooks | `agent/shell_hooks.py`, `gateway/run_inbound_hooks.py`, configuración gestionada desde routers | Hooks de entrada/salida configurados ejecutan shell; no aceptar hooks no revisados |
| Plugins y MCP | `plugins/`, `tools/mcp/`, `optional-mcps/`, `hermes_cli/zaur_policy.py` | En `locked-v1`, solo una identidad exacta de plugin en `plugins.enabled` puede cargarse; MCP discovery, registro y reconciliación están bloqueados. Los diagnósticos de activación describen registros efectivos y dependencias, pero el runtime actual no se ha inventariado. Plugins ejecutan Python in-process; MCP puede iniciar procesos fuera de este perfil |
| Navegador y control de escritorio | `tools/browser_use_cli.py`, `tools/browser_vault_tool.py`, `tools/computer_use/` | Código JavaScript en páginas y control de sesión/navegador autenticado o del escritorio; no habilitar en el servicio |
| Webapp/IPC Desktop | `hermes_cli/web_server_surface.py`, `web_routers/`, `apps/desktop/electron/` | Terminal, archivos, enlaces del host, conexiones y Git; no utilizar como frontend ni proxy |
| Webhooks | `gateway/platforms/webhook.py` | La entrega `github_comment` invoca `gh pr comment`; no configurar webhooks ni credenciales GitHub de escritura |
| Gestión de extensiones | CLI/catalog/skill-management y módulos de `plugins_context.py` | Puede descubrir, instalar o ejecutar extensiones según la ruta; mantener instalación lazy y catálogo desactivados y verificar el estado efectivo |

Los bloqueos de `agent.disabled_toolsets` solo cambian la lista de herramientas presentada al agente y no son la frontera de autorización. El código `locked-v1` añade una allowlist de slash y RPC, deniega MCP y cron, y valida la forma del método JSON-RPC antes del despacho. La autorización específica por canal (`allow_admin_from`) sigue siendo otro control; los canales actuales permanecen sin configurar. Las guardas de código no confinan el proceso y deben probarse desde sus entradas reales antes de habilitar canales.

La comprobación dinámica en Compose temporal añadió un inventario CLI histórico: `hermes plugins list --plain --json` devolvió 56 plugins bundled, 53 con estado `enabled` y tres `not enabled` (`chronos`, `disk-cleanup`, `security-guidance`); `hermes skills list` mostró cero skills hub-installed, builtin o local y cero activas. Ese estado corresponde a la política anterior: en `locked-v1`, la admisión del manager exige identidad exacta en `plugins.enabled` y la configuración actual está vacía. La regresión de política de plugins pasó en el subset actual, pero no hay una salida de runtime instalado para declarar qué módulos se cargaron. Revisar los diagnósticos, schemas y handlers efectivos antes de habilitar canales.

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

### Delta de payload y runtime `locked-v1`

El staging de instalación omite `apps/desktop`, `apps/shared`, `ui-tui`, `web`, `tests/` y `tests-js/`; esas rutas y sus pruebas permanecen en la fuente vendorizada bajo `engine/`. El website promocional ya se retiró de la fuente. El payload medido actualmente contiene 11.588 archivos runtime y 97.874.220 bytes de fuente; el árbol staged ocupa 99.557.527 bytes al incluir el manifiesto y el marcador de vendor. Estas cifras no miden dependencias instaladas ni tamaño de imagen.

El Dockerfile de dos etapas copia desde `hermes-builder` a la etapa final el runtime instalado, el launcher y `/var/lib/zaur/hermes/tools/` junto con `/var/lib/zaur/hermes/installs/`, requeridos por los lanzadores de Hermes. El preflight de Compose inspecciona todos los volúmenes del modelo renderizado y todos los contenedores etiquetados con el proyecto de smoke; si no puede inspeccionarlos o encuentra recursos existentes, rechaza la operación sin leer logs.

En `locked-v1`, las entradas RPC aplican una allowlist por método; el WebSocket valida versión, tipo de método, params, IDs y sobres de respuesta/error JSON-RPC, y las notificaciones no reciben respuesta. La allowlist de slash conserva solo `help`, `status`, `context`, `version`, `whoami` y `stop`. MCP no descubre, registra ni reconcilia servidores. El scheduler no arranca y las entradas de cron fire/webhook y mutación RPC se deniegan antes del acceso al provider. La regresión actual cubre estos guards y los plugins admitidos por identidad exacta en `plugins.enabled`; aún falta observar los módulos efectivos desde un runtime instalado. Estas pruebas de regresión no demuestran aislamiento del proceso.

## Poda progresiva propuesta

No se ha podado código runtime de Hermes. Se retiraron la configuración CodeRabbit (cambio previo del usuario) y, en esta fase, toda la carpeta `engine/.github/`. Orden sugerido:

| Fase | Reducir | Dependencias que deben conservarse | Condición y riesgo |
| --- | --- | --- | --- |
| 1. Exposición | Sin canales, sin Webapp/Dashboard, sin RPC de terminal; bloquear slash commands autónomos y hooks | CLI, gateway de servicio, config/sesiones, proveedor local y runtime | Auditoría efectiva con proceso iniciado; evitar confiar solo en YAML. `/review` de Hermes y `/review` de PR son rutas distintas |
| 2. Distribución | Omitir Desktop/Electron, `apps/shared`, `web/`, `ui-tui/`, `tests/`, `tests-js/` y artefactos de CI/evals del paquete instalado | Paquete Python, ficheros de skills seleccionados, licencias y runtime; mantener la fuente completa en `engine/` | Medir imports dinámicos, assets y scripts; construcción funcional y regresiones ARM64/AMD64 |
| 3. Herramientas | Mantener lectura de correo/documentos/calendario solo cuando se implementen; excluir shell, código, browser-vault, CUA, generación y writes generales | Registro de herramientas, parser/lectores usados, autorización server-side | Probar llamadas permitidas/denegadas, prompt injection, symlinks y límites de datos |
| 4. Dependencias | Pasar de `[all]` a extras explícitos medidos | Bloqueo PM/uv y dependencias cerradas por cada herramienta admitida | El upstream `all` se usa hoy por compatibilidad. Quitar extras puede romper imports tardíos, startup, skills o reparación de dependencias |
| 5. Extensiones/automatización | No instalar plugins/MCP/catálogos; `locked-v1` bloquea MCP y cron, incluida la ejecución scheduler/fire | Revisión futura explícita antes de reactivar scheduling de plantillas creadas por operador | Ejecutar allowlist de plugins y denegaciones MCP/cron; evitar scripts modelo-generados |
| 6. GitHub de solo lectura | Sin credenciales de escritura, comentarios, revisiones de código, commits o merges; integrar solo estado/checks | Conector GitHub acotado a metadatos, fechas y estado de checks | Las skills están desactivadas por config; webhooks y rutas Git upstream siguen presentes. Validar denegaciones antes de habilitar canales |

Cada poda debe cambiar un componente por vez, registrar el delta sobre el pin, conservar sus avisos aplicables y pasar pruebas negativas y regresiones antes de distribuir.


### Retirada del website promocional (14 dic 2026)

`engine/website/` era un sitio Docusaurus de 777 archivos rastreados (29,2 MB); sus 564 MB locales incluían `node_modules`, `.docusaurus` y `build`. No era Hermes Webapp (`engine/web/`) y el runtime/staging ya lo excluía. Se retiraron sitio, lockfile, SBOM vigente y artwork del catálogo sin licencia/marca verificable. Se mantiene Hermes Webapp y Desktop; su catálogo funciona sin arte editorial opcional. La procedencia declara `website/**` como exclusión intencional; snapshots antiguos de SBOM/auditoría siguen históricos.
