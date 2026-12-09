# Arquitectura actual y objetivo de ZAUR

**Revisión:** 9 de diciembre de 2026. **Estado:** Fase 1B completada para infraestructura de desarrollo; Fase 1C parcial. Se usó un contenedor Linux aislado en macOS y un broker anfitrión por Docker exec stdio para alcanzar Ollama nativo enlazado a loopback. Dos chats ZAUR→Engine→broker→Ollama→`qwen3.5:4b` respondieron; sesión sintética se reanudó tras `restart`. El contexto efectivo fue 4096. El broker ahora retiene streams acotados hasta validar el evento final, con pérdida de entrega en tiempo real. Esto no es confinamiento nativo de macOS ni validación de producción Linux. OSV, licencias, tool calling, memoria semántica, esquema estructurado, recuperación completa y CI hosted siguen pendientes. El tag Hermes no tiene firma verificable. Evidencias y límites en [testing-and-ci.md](testing-and-ci.md).

## Objetivos

- Producto propio de asistente y administración, con Hermes como runtime reutilizado, no como identidad o UI final de ZAUR.
- Inferencia exclusivamente local en Ollama, sin fallback a la nube.
- Código común en macOS, Linux AMD64/ARM64 y Docker Ubuntu 24.04; separaciones de host únicamente para instalación/servicios.
- Operaciones de bajo riesgo deterministas; modelos solo para comprensión y lenguaje.
- Integraciones futuras con scopes mínimos, verificaciones y confirmaciones.

## Componentes escritos

| Componente | Ruta | Responsabilidad actual | Estado |
| --- | --- | --- | --- |
| Fuente Hermes | `engine/` | Código fuente fijado por ZAUR como `v0.23.6` / `a6d60eda2aa6d0bf59189a79647ca8e35600a141` | Verificación actual en snapshot limpio de HEAD 62a2bcd: 28.323 upstream, 78 exclusiones, 92 deltas (9 adiciones/83 modificaciones), 44 CRLF, 28.332 archivos / 276.855.151 bytes; 0 diferencias inesperadas. Firma no verificada |
| Configuración Hermes | `config/hermes.yaml` | Perfil `zaur.security_profile: locked-v1`, provider `custom`, endpoint inyectado, modelo desde configuración, fallback vacío, Webapp/MCP apagados, plugins vacíos, aprobaciones y toolsets no admitidos desactivados | La imagen construida se auditó separadamente en 1B. Después, el gateway host-local real negoció `custom`, `qwen3.5:4b`, `http://127.0.0.1:11434/v1`, fallback vacío, MCP vacío, cero schemas y `yolo=false`; 138 regresiones canónicas cubren gates MCP/cron/RPC. |
| Instalador y payload Hermes | `scripts/install-hermes.sh`, `scripts/stage_hermes_payload.py` | El staging excluye interfaces, `tests/` y `tests-js/`; se conservan la descarga fijada de dependencias y los launchers oficiales | Manifest de la imagen construida: 11.594 archivos runtime. No mide dependencias instaladas ni tamaño de imagen. Instalación experimental macOS desde archive limpio se comprobó en una revisión anterior; no se repitió contra el fingerprint actual |
| Relay de inferencia | `scripts/llm_gateway.py` | Mock determinista o proxy a rutas fijas de Ollama; límite de cuerpo, timeout y logs sin cuerpo | La conversación comunicada en una revisión previa es histórica, no revalidada para este HEAD. El intento actual desde Compose falló health 503 antes de arrancar Hermes, porque el relay contenedor no alcanza Ollama loopback del Mac. No hubo inferencia ZAUR en esta revisión |
| Hermes Docker | `Dockerfile` / `compose.yaml` | Etapa `hermes-builder` instala dependencias; Python PM queda bajo `HERMES_HOME/tools/uv-bootstrap-python` para conservar el destino de sus symlinks. La etapa final copia runtime, launcher y árboles `tools/` e `installs/`, no `engine/`. El preflight comprueba recursos del proyecto antes de `up`. Ubuntu 24.04, UID 10001, rootfs ro, capacidades descartadas, sin puertos | Tres imágenes ARM64 y AMD64 emulado construidas; smokes pasan health, UID, rootfs ro, capacidades, límites, red privada sin puertos, mock y persistencia. No valida Linux de producción ni AMD64 físico |
| Relay Docker | `Dockerfile.gateway` | Proxy/servidor falso separado, loopback-only en namespace privado | Build y mock pasan en ARM64 y AMD64 emulado. La conexión de Ollama desde el contenedor devolvió health 503; el probe de socket Unix devolvió Errno 95. No hubo flujo Hermes→Ollama |
| Backups | `scripts/backup_tool.py`, `Dockerfile.backup` | Archivo `tar.gz` cifrado con age, validación de rutas/symlinks, staging y reemplazo | Las pruebas de rutas tienen evidencia previa; no se ejecutó age/round-trip en esta revisión |
| Operación Docker | `scripts/zaur` | `up`, `stop`, `status`, logs, rebuild, chat, smoke, auditoría tools, backup/restore/purge | No ejecutada |
| Instalación Linux | `scripts/native/*`, `packaging/systemd/*` | Usuario de servicio, config/datos, Ollama en loopback, systemd y desinstalación | No ejecutada en Linux |
| Instalación macOS | `scripts/macos/*` | Instalación de usuario, comprobaciones Ollama/runtime y cliente local; start/restart protegidos | Instalación experimental limpia desde `git archive` pasó. Gateway solo se arrancó manualmente bajo Seatbelt temporal; no hay LaunchAgent/arranque persistente confinado y start/restart se deniegan |
| CI/CD | `.github/workflows/quality.yml`, `.github/dependabot.yml` | Política y actionlint, lint/tipado, unit/integration, regresiones Hermes, dry-run instaladores, OSV/licencias, Compose y build/smoke multiarch | Centralizado en raíz; preparado, sin ejecución en GitHub |
| Inventario de dependencias | `docs/research/sbom/` | Seis SPDX de locks, venv Python dev CycloneDX y snapshots SPDX actuales de tres imágenes AMD64 | El venv es desarrollo; AMD64 emulado; runtime Python nativo, ARM64 actual y distribución final pendientes |

## Flujo de inferencia real (Fase 1C)

```mermaid
flowchart LR
    CLIENT["Cliente ZAUR"] --> ENGINE["Hermes Gateway, locked-v1"]
    ENGINE --> RELAY["Relay Docker/host"]
    RELAY --> OLLAMA["Ollama 127.0.0.1:11434"]
    OLLAMA --> MODEL["qwen3.5:4b"]
```

La ruta usa provider `custom`, endpoint centralizado y `fallback_providers: []`. El contenedor no tiene red y conversa con el broker anfitrión mediante stdin/stdout de Docker exec; el broker fija `127.0.0.1:11434/api/chat` y el modelo configurado, y niega URLs y operaciones administrativas. Ollama está cloud-off y enlazado a loopback. La inferencia se comprobó en ZAUR Engine; el host nativo permanece fuera de confinamiento y este modo es una solución experimental para desarrollo. La inspección del contenedor verificó UID 10001, rootfs RO, límites, `NetworkMode=none`, sin puertos ni mounts personales y pruebas negativas de red/escritura. La respuesta streaming se almacena hasta verificar `eval_count`, de modo que no hay emisión de primer token en vivo.

La evidencia histórica de una conversación previa por provider `custom` no demuestra el flujo del HEAD actual. No se probaron en el runtime actual tool calling, memoria semántica, esquema JSON, streaming, recuperación ni rendimiento. Mantener el motor sin datos personales y sin herramientas hasta superar aislamiento efectivo.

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

La decisión de [ADR 0007](adr/0007-vendor-hermes-source.md) está aplicada al árbol: Hermes se encuentra como archivos normales en `engine/`, sin repositorio Git anidado ni submódulos. Se cotejó el tag v0.23.6, el objeto de commit y su árbol Git oficial. La última verificación sobre archive limpio del HEAD actual comprobó 28.327 archivos upstream, 71 deltas locales (9 adiciones y 62 modificaciones), 44 normalizaciones CRLF y 28.336 archivos / 277.050.746 bytes; no quedaron rutas, contenidos o modos inesperados. El checkout vivo conserva symlinks/cachés ignorados en `.venv`, fuera del árbol versionado. El commit y tag no tienen firma verificable. La [auditoría](research/hermes-local-audit.md) y el [manifiesto](research/hermes-provenance.json) registran método y límites.

`scripts/install-hermes.sh` consume `engine/`, evita las etapas upstream que clonan código o construyen las interfaces de Hermes y deja la actualización bajo control externo de ZAUR. Una instalación experimental desde `git archive HEAD` pasó en macOS ARM64 y publicó launchers usando dependencias fijadas sin un segundo clone. No es offline: descargó bootstraps y dependencias pinneadas. El checkout de desarrollo actual falla antes de instalar (exit 4) por symlinks ignorados de `engine/.venv`, que se preservaron. Los launchers operativos macOS, actualización/rollback y Linux Mint/systemd no están validados; `start`/`restart` se bloquean por seguridad. ADR 0005 conserva la evaluación histórica y está supersedida.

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
