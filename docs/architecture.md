# Arquitectura actual y objetivo de ZAUR

**Revisión:** 14 de diciembre de 2026. **Estado:** Fase 1B completada para infraestructura de desarrollo; Fase 1C parcial. El snapshot de código evaluado llega a `ba2af33e`; imagen experimental ARM64 `sha256:002bc5c477953f413ae5699919f238cf54b334217c25b342d94d17afbe4c0670`, construida desde `c6bf2543` en Docker Desktop/macOS arm64. ZAUR Engine corre en contenedor sin red; un broker del anfitrión accede solo a Ollama loopback por Docker exec stdio. En esa imagen se comprobaron chat español, streaming antes del evento terminal, cancelación Ctrl-C durante inferencia y una solicitud posterior correcta; también tool calling real y JSON validado en la ruta auxiliar de Ollama. Sobre la misma imagen, la preferencia sintética se aprobó con digest, sobrevivió a reinicio, fue recuperada por una paráfrasis y se eliminó de SQLite/FTS5. El modelo produjo un alta errónea al intentar actualizarla, duplicó la propuesta de borrado y al consultar tras olvidar el recuerdo inventó datos personales. Las evaluaciones léxicas previas de store (24/24 y 12/12) no demuestran recall conversacional ≥90 %. Ollama reporta `prompt_eval_count`; el estimador no es un tokenizador Qwen y el contexto efectivo por solicitud sigue sin medirse. La cancelación por RPC tiene evidencia previa; desconexión del cliente, backpressure, matriz de fallos y confinamiento Linux de producción siguen pendientes. Resultados y límites en [testing-and-ci.md](testing-and-ci.md).

## Objetivos

- Producto propio de asistente y administración, con Hermes como runtime reutilizado, no como identidad o UI final de ZAUR.
- Inferencia exclusivamente local en Ollama, sin fallback a la nube.
- Código común en macOS, Linux AMD64/ARM64 y Docker Ubuntu 24.04; separaciones de host únicamente para instalación/servicios.
- Operaciones de bajo riesgo deterministas; modelos solo para comprensión y lenguaje.
- Integraciones futuras con scopes mínimos, verificaciones y confirmaciones.

## Componentes escritos

| Componente | Ruta | Responsabilidad actual | Estado |
| --- | --- | --- | --- |
| Fuente Hermes | `engine/` | Código fuente fijado por ZAUR como `v0.23.6` / `a6d60eda2aa6d0bf59189a79647ca8e35600a141` | El snapshot staged verificado del 14 dic tiene 28.203 archivos upstream, 198 exclusiones, 310 deltas (23 adiciones), 44 normalizaciones CRLF, 28.226 archivos / 275.500.056 bytes y 0 diferencias inesperadas. Inventario SHA `469710e5…e249d7`; firma no verificada |
| Configuración Hermes | `config/hermes.yaml` | Perfil `zaur.security_profile: locked-v1`, provider `custom`, endpoint inyectado, modelo desde configuración, fallback vacío, Webapp/MCP apagados, plugins vacíos, aprobaciones y toolsets no admitidos desactivados | La imagen construida se auditó separadamente en 1B. Después, el gateway host-local real negoció `custom`, `qwen3.5:4b`, `http://127.0.0.1:11434/v1`, fallback vacío, MCP vacío, cero schemas y `yolo=false`; 138 regresiones canónicas cubren gates MCP/cron/RPC. |
| Instalador y payload Hermes | `scripts/install-hermes.sh`, `scripts/stage_hermes_payload.py` | El staging excluye interfaces, `tests/` y `tests-js/`; se conservan la descarga fijada de dependencias y los launchers oficiales | Manifest de la imagen construida: 11.594 archivos runtime. No mide dependencias instaladas ni tamaño de imagen. Instalación experimental macOS desde archive limpio se comprobó en una revisión anterior; no se repitió contra el fingerprint actual |
| Relay de inferencia | `scripts/macos/stdio_ollama_bridge.py` | Broker anfitrión de destino fijo `127.0.0.1:11434`, una inferencia concurrente, límites de petición/tiempo/tamaño, cancelación y validación del evento terminal | La imagen actual respondió chat español con streaming y completó add/restart/patch/remove de memoria bajo aprobación; calculadora tiene evidencia live de la imagen previa. Un test de 32 solicitudes confirma limpieza de workers completados. Las métricas distinguen estimaciones y contadores de Ollama; `context_effective` aún no está disponible en el evento del runner. Faltan pruebas live de indisponibilidad extensa y del modelo/servidor hostil |
| Hermes Docker | `Dockerfile` / `compose.yaml` | Etapa `hermes-builder` instala dependencias. El perfil ZAUR elimina Node/npm/PNPM de los artifacts finales; `tools` y venv quedan en `/opt/zaur/hermes-runtime` de solo lectura. El volumen almacena datos y locks/leases limitados. Se rechazan volúmenes heredados con ejecutables para evitar migración automática | Build y chat en vivo ARM64 pasaron; imagen final 1.968.500.093 bytes, 15,6% menor que los 2.333.619.025 bytes de la imagen base medida. Hermes v0.23.6 arranca y usa Python 3.14.9; `node`, `npm` y `pnpm` ausentes del tool store; `libc6/libc-bin` fijados a 2.39-0ubuntu8.13 tras un finding del SBOM. Esto es un smoke experimental de macOS, no Linux de producción ni AMD64 físico |
| Relay Docker legacy | `Dockerfile.gateway` | Proxy/servidor falso separado, loopback-only en namespace privado | El intento histórico de conexión directa a Ollama desde Docker falló (health 503; socket Unix Errno 95). Fue sustituido para la prueba macOS por broker anfitrión vía Docker exec stdio, que sí completó el flujo Hermes→Ollama. El gateway mock sigue aislado y no participa en esa inferencia |
| Backups | `scripts/backup_tool.py`, `Dockerfile.backup` | Archivo `tar.gz` cifrado con age, validación de rutas/symlinks, staging y reemplazo | Las pruebas de rutas tienen evidencia previa; no se ejecutó age/round-trip en esta revisión |
| Operación Docker | `scripts/zaur` | `up`, `stop`, `status`, logs, rebuild, chat, smoke, auditoría tools, backup/restore/purge | No ejecutada |
| Instalación Linux | `scripts/native/*`, `packaging/systemd/*` | Usuario de servicio, config/datos, Ollama en loopback, systemd y desinstalación | No ejecutada en Linux |
| Instalación macOS | `scripts/macos/*` | CLI de instalación y ciclo de vida experimental aislado; no cambia servicios permanentes del host | `./zaur macos install/start/status/health/chat/restart/stop` ejecutados con Docker Desktop local y datos sintéticos. No es instalación nativa persistente, no valida Linux/systemd y requiere Docker para este perfil de desarrollo |
| CI/CD | `.github/workflows/quality.yml`, `.github/dependabot.yml` | Política y actionlint, lint/tipado, unit/integration, regresiones Hermes, dry-run instaladores, OSV/licencias, Compose y build/smoke multiarch | Centralizado en raíz; preparado, sin ejecución en GitHub |
| Inventario de dependencias | `docs/research/sbom/` | SPDX de locks, SBOM Python de desarrollo y SBOM/SARIF de la imagen runtime ARM64 bajo `.zaur/dev-evidence/`; fingerprints en el inventario | No describen una instalación nativa ni la distribución final; OSV actual deja minimatch `11.0.9` bajo cuarentena y las licencias UNKNOWN/NOASSERTION abiertas |

## Flujo de inferencia real (Fase 1C)

```mermaid
flowchart LR
    CLIENT["Cliente ZAUR"] --> ENGINE["Hermes Gateway, locked-v1"]
    ENGINE --> RELAY["Relay Docker/host"]
    RELAY --> OLLAMA["Ollama 127.0.0.1:11434"]
    OLLAMA --> MODEL["qwen3.5:4b"]
```

La ruta usa provider `custom`, endpoint centralizado y `fallback_providers: []`. El contenedor no tiene red y conversa con el broker anfitrión mediante stdin/stdout de Docker exec; el broker fija `127.0.0.1:11434/api/chat` y el modelo configurado, y niega URLs y operaciones administrativas. Ollama está cloud-off y enlazado a loopback. La imagen es un modo de desarrollo aislado, no un confinamiento nativo completo; datos sintéticos solamente. La inspección verificó UID 10001, rootfs RO, límites, `NetworkMode=none`, cero puertos, volumen ZAUR único y pruebas negativas de egress/escritura.

En la imagen ARM64 `bd6d4ede`, el provider SQLite abrió la base read-only y una pregunta de asiento parafraseada se resolvió por una ruta determinista con cero tokens Qwen. La escritura continuó requiriendo aprobación por digest. Se añadió un guard que retiene el streaming de peticiones de cambio hasta comprobar el resultado del tool nativo: `staged` solo comunica que falta aprobación; sin éxito verificado, no se afirma que el dato se haya modificado. Una pregunta después de aprobar un borrado y reiniciar volvió a abstenerse con cero tokens. Aún se observaron errores de Qwen al elegir el target y la acción para cambios naturales; el porcentaje de recall no se ha medido en un corpus representativo. Esto no cubre desconexión de cliente, backpressure, todos los cierres de socket ni la matriz integral de fallos. La validación y sus límites constan en `.zaur/dev-evidence/20261214T-memory-resolver-output-guard.md`.

El detalle de imagen, modelo, runtime y evidencia sanitizada está en [testing-and-ci.md](testing-and-ci.md) y `.zaur/dev-evidence/20261209T-session-memory-tools-streaming/`.

## Memoria local y autorización

`engine/agent/zaur_memory_store.py` administra SQLite dentro del estado propio de ZAUR; el historial Hermes sigue separado. El provider `zaur_sqlite` solo lee y prefetch hasta cinco resultados FTS5 léxicos dentro de un prefijo de contexto con límite. El scope es opaco y se deriva de identidad/ruta confiable del proceso; no se aceptan scopes del modelo. Los registros recuperados se envuelven como datos no confiables.

Las mutaciones pasan por callback determinista de autorización. Hermes crea una aprobación pendiente y el operador revisa contenido y digest; no se ingieren conversaciones automáticamente. El perfil ordinario mantiene los writes deshabilitados. El perfil de pruebas `sqlite-approved` permite una operación fijada a la entrada revisada; preview expone before/after y el digest, y el dispatcher valida otra vez. El guard de respuesta consulta solo los resultados del tool `memory` del turno actual y retiene la salida durante las mutaciones, de modo que un fallo, una propuesta sin aprobar o una llamada ausente no se presenta como cambio realizado. El guard no modifica datos ni eleva permisos. El journal conserva recuperación ante interrupción, limpia texto aplicado y solo descarta un prepared rechazado si el estado previo canónico/SQLite coincide exactamente. Las pruebas deterministas cubren concurrencia, límites, rollback, retry y rechazo. La búsqueda FTS5 es léxica, no semántica. Véase [ADR 0008](adr/0008-local-sqlite-memory.md).

## Flujo de inferencia en Docker

Compose mantiene la red interna sin puertos publicados y usa mock por defecto. Los smokes ARM64 y AMD64 emulado validaron límites, UID no privilegiado, rootfs de solo lectura, `cap_drop: ALL`, salud, persistencia y el mock. El perfil Ollama no puede llegar al servicio host que escucha solo en loopback: health 503, Hermes no inicia. La prueba AF_UNIX dentro de un contenedor sin red falló con `OSError: [Errno 95] Operation not supported`. No se debe cambiar Ollama a `0.0.0.0`, usar host networking o túneles para sortearlo. Docker sirve para compatibilidad/pruebas; no es la solución productiva de Linux Mint.

## Configuración y herramientas

El preset inicial conserva gateway, sesiones y memoria; en `locked-v1` scheduler, ejecución cron y superficies CLI clásicas quedan bloqueadas. En el runtime de la imagen se ejecutó el manager de plugins: descubrió 55 manifests y reportó 0 imports/inicializaciones del manager; la ruta provider cargó la excepción local `custom`, mientras `openai` no se descubrió. La resolución real de schemas para CLI devolvió 0 herramientas. La configuración efectiva tenía fallback/MCP/toolsets CLI vacíos. Los tests canónicos prueban las denegaciones de MCP/cron y sobres JSON-RPC inválidos. Canales y Webapp siguen desactivados. Los writes a memoria/skills requieren aprobación nativa según configuración; esto no aísla el proceso del sistema operativo.

La referencia de Hermes `v0.23.6` y su código no coinciden en cómo se resuelve `coding`: la documentación lo describe como composite, mientras el código lo implementa como postura que no retira herramientas core. `debugging` y `safe` sí son composites y resultan redundantes con los bloqueos atómicos. ZAUR declara nombres atómicos contrastados contra el registro del SHA exacto y una auditoría local que rechaza nombres no revisados. El default upstream es más permisivo (`hermes-cli` con `agent.disabled_toolsets: []`); no depender de ese default. En el runtime construido, `get_tool_definitions()` resolvió cero schemas CLI con locked-v1, y el smoke confirmó que el launcher de chat clásico se deniega.

Esto retira herramientas de la petición del agente; **no** impide que el proceso acceda a recursos accesibles por su identidad. El código de seguridad upstream declara que el aislamiento del SO es el límite contra un modelo adversarial; el backend de shell no confina por sí solo `execute_code`, MCP ni plugins/hooks/skills in-process. El inventario CLI histórico clasificó 53 plugins bundled como default-on bajo la política upstream; eso no demuestra qué módulos fueron importados. En el runtime ZAUR `locked-v1`, cada plugin requiere identidad exacta en `plugins.enabled`, y la lista actual está vacía. `scripts/config_audit.py` valida la intención declarativa, no el aislamiento. Antes de datos reales se deben revisar los diagnósticos de activación en runtime y probar denegaciones del SO.

El código auxiliar de Hermes conserva una cadena comercial de descubrimiento, pero en `v0.23.6` solo se permite cuando el proveedor principal está vacío o es `auto`. La configuración de runtime probada establece `provider: custom`, `base_url: http://127.0.0.1:11434/v1` y `fallback_providers: []`; el proveedor comercial `openai` no se descubrió en el audit aislado sin red. No es una prueba de egress del gateway en producción ni una integración Hermes→Ollama.

Los filtros `disabled_toolsets` no son la frontera de autorización. `locked-v1` aplica allowlist de slash commands y RPC deny-by-default; los dispatchers MCP, scheduler, `cron.fire` y rutas cron HTTP deniegan ejecución. El validador de `AuthorityConnection` rechaza `method` JSON-RPC que no sea texto antes de políticas o handlers. El código bloquea `/goal`, `/loop`, `/refine` y `/review`. La suite canónica ejecutada cubrió sobres, métodos/params inválidos y guards MCP/cron; el smoke del gateway comprobó el rechazo de la CLI clásica. Estas guardas no equivalen a aislamiento del proceso, ni se habilitan canales.

Las reglas de autorización nativas por canal y la allowlist global `locked-v1` son controles distintos. La ausencia de `allow_admin_from` no sustituye la política de slash, RPC, MCP y cron. Hasta ejecutar pruebas negativas desde esas entradas y habilitar canales solo con identidad restringida, no configurar canales. El inventario de `terminal`, código, archivos, RPC/TUI, hooks, plugins, MCP, navegador, Desktop y webhooks está en la [auditoría local](research/hermes-local-audit.md).

La programación por el usuario final sigue pendiente. En `locked-v1` no se inicia el scheduler y se deniegan las rutas HTTP y RPC que mutan o ejecutan trabajos cron; la lectura/lista RPC queda disponible. `cronjob` tampoco se expone al modelo. Una futura reactivación mediante UI tendrá que validar propietario, zona horaria, horario y plantillas permitidas. No se habilitarán scripts enviados por el modelo.

## Datos y privilegios

| Entorno | Runtime | Estado | Configuración | Credenciales | Logs/backups |
| --- | --- | --- | --- | --- | --- |
| Docker | usuario no root dentro de `hermes` | Volumen `zaur_data` | Volumen `zaur_config` | Volumen `zaur_credentials` reservado y no montado al proceso Hermes; montado read-only al servicio de backup | `.zaur/backups` local cifrado; logs por Compose |
| Linux | usuario sistema `zaur` (`nologin`) | `/var/lib/zaur/hermes` | `/var/lib/zaur/config` (root:grupo, solo lectura para ZAUR) | `/var/lib/zaur/credentials` (root-only) | journal + `/var/lib/zaur/backups` |
| macOS | usuario interactivo | `~/Library/Application Support/ZAUR/hermes` | directorio user-local de config | directorio user-local reservado; no hay credenciales reales | logs user-local; backup aún no integrado |

Docker separa el directorio de credenciales, pero no constituye un conector aislado: por eso las credenciales se excluyen del runtime Hermes. No afirmes que separar volúmenes equivale a aislar un proceso que los tiene montados con permisos de lectura.

El servicio Linux usa `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`, `NoNewPrivileges`, `IPAddressDeny=any`, allowlist loopback y rutas de escritura concretas. Esto puede impedir llamadas a servicios externos permitidos en fases futuras; antes de habilitar canales debe revisarse por servicio y probarse en Linux. La app no se conectará a Internet en modo base, salvo comunicaciones explícitamente diseñadas.

macOS no cuenta con confinamiento de aplicación implementado. LaunchAgent ejecuta Hermes como el usuario; no procesar correo, navegador ni archivos personales hostiles en ese modo.

## Estrategia de fuente Hermes

La decisión de [ADR 0007](adr/0007-vendor-hermes-source.md) está aplicada al árbol: Hermes se encuentra como archivos normales en `engine/`, sin repositorio Git anidado ni submódulos. El snapshot staged verificado el 14 dic contiene 28.203 coincidencias upstream, 198 exclusiones, 310 deltas (23 adiciones), 44 normalizaciones CRLF, 28.226 archivos y cero diferencias inesperadas. SHA-256 del inventario path/modo/hash `469710e5307502dc91573268eb06ad95974a313f0c2ec9f4e7114c7b84e249d7`. Los artefactos ignorados del checkout se excluyeron del snapshot y se conservaron. La firma upstream no está disponible y la comparación no acredita autoría. Ver [inventario](../.zaur/dev-evidence/20261214T-final-live-p0/hermes-source-inventory.jsonl) y [resultado](../.zaur/dev-evidence/20261214T-final-live-p0/hermes-provenance.json).

`scripts/install-hermes.sh` consume `engine/`, evita las etapas upstream que clonan código o construyen las interfaces de Hermes y deja la actualización bajo control externo de ZAUR. `./zaur macos install` construyó la imagen desde el vendor local; descargó dependencias fijadas y requirió Docker. No es una instalación offline ni valida launchers persistentes, Linux Mint/systemd o rollback. ADR 0005 conserva la evaluación histórica y está supersedida.

La configuración CodeRabbit se retiró del árbol local a petición del usuario y `engine/.github/` se eliminó en la consolidación. El perfil desactiva las skills upstream `github`, `requesting-code-review`, `simplify-code`, `pr-lens` y `subagent-driven-development`; la imagen construida inspeccionó el manager real y observó cero imports/activaciones de plugins. Las rutas upstream webhook/Git y módulos de revisión siguen dentro de `engine/`; ZAUR no revisa código y el futuro conector GitHub será de solo lectura de estado/checks. Auditar handlers específicos antes de habilitar canales.

## Interfaz

El Webapp actual de Hermes permanece desactivado: el renderer comparte terminal, archivos/subidas, plugins, conexiones guardadas y un dispatcher RPC amplio. No se extrajo ni reutilizó ningún componente visual: el renderer depende de `apps/shared`, paquetes de workspace, estado/API de Desktop y bridges de Electron/navegador, y no se ha validado una frontera de dependencias estrecha para ZAUR. `engine/web` es otro producto: Dashboard legacy con configuración, plugins, MCP, cron y chat por PTY. El gateway y sus sesiones se reutilizan como runtime, no se expone su API completa.

ZAUR Web futura: renderer propio; cualquier reutilización de componentes de Desktop o `apps/shared` requiere aislar y revisar sus dependencias primero. El API/backend ZAUR tendrá autorización server-side por allowlist. El chat podrá reutilizar la autoridad de sesiones Hermes sin PTY, terminal, acceso general a files, Git, marketplace, webhooks ni routers de administración. No crear un segundo loop de agente. Aún no se implementa el frontend completo ni existe evidencia de autenticación local, CSRF, XSS, SSRF, DNS rebinding, Host/Origin o accesibilidad negativa desde otro dispositivo.

### Frontera de red administrativa

El panel solo se podrá usar en el propio dispositivo. Frontend, backend, gateway administrativo y Ollama deben enlazarse a loopback IPv4/IPv6 o sockets Unix. Queda prohibido escuchar en `0.0.0.0`, interfaces LAN o direcciones públicas y publicar ZAUR Web mediante túneles, proxies inversos externos o Tailscale. Las conexiones salientes hacia correo, calendarios, GitHub, mensajería, educación e investigación son independientes, autorizadas y restringidas por destino/operación.

La web requiere autenticación local y autorización server-side, con defensas contra CSRF, XSS, SSRF, DNS rebinding, Host/Origin hostiles y accesos locales iniciados por otros procesos o páginas. El loopback no aísla procesos del mismo host ni sustituye autenticación. Cada canal de mensajería tiene su propio control de identidad y permisos, sin exponer la administración. La aceptación exige inspección de sockets IPv4/IPv6 y una prueba desde otro dispositivo que confirme que la web y Ollama no son alcanzables.

La regla aplica desde la primera implementación. No hay evidencia de ejecución para estos controles todavía; la fase final de seguridad debe validarlos junto con autenticación, permisos, APIs, red y confinamiento OS en Linux real.

## Instalación, actualización y backup

- `./install.sh` despacha al instalador macOS user-local o Linux nativo.
- Linux crea versiones bajo `/opt/zaur/releases/<hash>` y cambia `/opt/zaur/current` tras staging; update crea backup antes y reinicia systemd.
- Las copias cifradas usan `age`; restore valida archivo, symlinks y tipos antes de cambiar datos, y crea una copia de recuperación.
- Docker `dev down` conserva volúmenes; `dev purge` los borra tras confirmación.
- Desinstalación Linux conserva estado/secretos por defecto; `--purge-data` exige confirmación adicional.
- Los procedimientos macOS de backup/restore/uninstall todavía no están completos.

## Estructura existente y propuesta mínima

```text
.
├── .agents/skills/             # skills movidas por el usuario; preservar
├── engine/                     # fuente Hermes vendorizada; verificador oficial pasó en copia limpia (71 deltas declarados)
├── config/hermes.yaml
├── docs/                       # arquitectura, investigación, roadmap, riesgos, pruebas y ADR
├── scripts/                    # relay, instalación, operación y backup
├── packaging/systemd/          # servicios Linux
├── tests/                      # pruebas stdlib y fixtures sintéticas
├── Dockerfile* / compose*.yaml # pruebas Docker, solo dev/CI
└── versions.env                # pins de base, Hermes, Ollama y age
```

La estructura recoge las responsabilidades que ya existen y los documentos que gobiernan la fase. No se añaden `src/`, app web, FastAPI, SQLite de ZAUR o microservicios hasta que exista código que los necesite. `engine/` tiene manifiesto y verificador; los cinco archivos antes ignorados ya están rastreados. El verificador oficial pasó en una copia limpia con los deltas declarados y normalizó 44 CRLF; la firma del commit no está verificada. El mapa funcional futuro está en [docs/research/feature-map.md](research/feature-map.md).
