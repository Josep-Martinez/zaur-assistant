# Arquitectura actual y objetivo de ZAUR

**Revisión:** 6 de diciembre de 2026. **Estado:** auditoría estática y comparación de blobs con el árbol oficial de Hermes completadas; verificador de procedencia, suite local y smoke Docker ARM64/AMD64 ejecutados en macOS. El instalador corrió durante ambos builds y pasó una comprobación de idempotencia en un contenedor temporal. Ollama v0.40.21 respondió directamente en el Mac, pero el relay Docker no alcanza el listener loopback del host (health 503). Instalación limpia y validación en Linux nativo siguen pendientes; la firma del commit upstream no está verificada.

## Objetivos

- Producto propio de asistente y administración, con Hermes como runtime reutilizado, no como identidad o UI final de ZAUR.
- Inferencia exclusivamente local en Ollama, sin fallback a la nube.
- Código común en macOS, Linux AMD64/ARM64 y Docker Ubuntu 24.04; separaciones de host únicamente para instalación/servicios.
- Operaciones de bajo riesgo deterministas; modelos solo para comprensión y lenguaje.
- Integraciones futuras con scopes mínimos, verificaciones y confirmaciones.

## Componentes escritos

| Componente | Ruta | Responsabilidad actual | Estado |
| --- | --- | --- | --- |
| Fuente Hermes | `engine/` | Código fuente fijado por ZAUR como `v0.23.6` / `a6d60eda2aa6d0bf59189a79647ca8e35600a141` | Rutas y blobs cotejados con el árbol GitHub `2ff79868c0292a25e97655bb836fc5d36c1839a8`; verificador pasa en macOS con 44 finales CRLF normalizados; firma no verificada |
| Configuración Hermes | `config/hermes.yaml` | Perfil `zaur.security_profile: locked-v1`, provider `custom`, endpoint inyectado, modelo desde configuración, fallback vacío, Webapp/MCP apagados, plugins vacíos, aprobaciones y toolsets no admitidos desactivados | Config auditado. Se están añadiendo denegaciones en los puntos de carga y ejecución de Hermes; aún faltan las pruebas de runtime. Ollama directo respondió con `qwen3.5:4b`, pero el relay Docker no alcanza el bind loopback del Mac |
| Instalador de Hermes | `scripts/install-hermes.sh` | Copia `engine/`, llama la etapa oficial `python-deps`, publica launchers oficiales y escribe stamp con actualización externa | Se ejecutó en los builds Docker ARM64/AMD64; una segunda ejecución en contenedor AMD64 salió por la ruta idempotente. No valida instalación limpia ni launchers en host; no clona Hermes ni construye TUI/Dashboard/Webapp/Desktop; la descarga de dependencias Python sigue siendo necesaria |
| Relay de inferencia | `scripts/llm_gateway.py` | Mock determinista o proxy a rutas fijas de Ollama; límite de cuerpo, timeout y logs sin cuerpo | La suite y el relay mock pasan; modo Ollama en Compose devolvió health 503 porque `host.docker.internal` no alcanza el servicio Mac ligado a `127.0.0.1`. No publicar el bind para sortearlo |
| Hermes Docker | `Dockerfile` / `compose.yaml` | Ubuntu 24.04 fijado, usuario `10001`, rootfs ro, capacidades descartadas, sin puertos; comparte namespace loopback del relay | Build y smoke pasan en Docker Desktop para ARM64 y AMD64; AMD64 bajo emulación en el Mac Apple Silicon. Se añadió `libatomic1` tras detectar que Node del instalador lo requiere. No valida Linux de producción |
| Relay Docker | `Dockerfile.gateway` | Proxy/servidor falso separado, loopback-only en namespace privado | Build, healthcheck e inferencia mock pasan en el smoke ARM64/AMD64; no se verificó conexión al Ollama del host |
| Backups | `scripts/backup_tool.py`, `Dockerfile.backup` | Archivo `tar.gz` cifrado con age, validación de rutas/symlinks, staging y reemplazo | Validación de rutas probada; age/round-trip no ejecutados |
| Operación Docker | `scripts/zaur` | `up`, `stop`, `status`, logs, rebuild, chat, smoke, auditoría tools, backup/restore/purge | No ejecutada |
| Instalación Linux | `scripts/native/*`, `packaging/systemd/*` | Usuario de servicio, config/datos, Ollama en loopback, systemd y desinstalación | No ejecutada en Linux |
| Instalación macOS | `scripts/macos/*` | Instalación de usuario, LaunchAgent opcional y comandos locales | Dry-run pasa; no instalado ni arrancado |
| CI/CD | `.github/workflows/quality.yml`, `.github/dependabot.yml` | Política y actionlint, lint/tipado, unit/integration, regresiones Hermes, dry-run instaladores, OSV/licencias, Compose y build/smoke multiarch | Centralizado en raíz; preparado, sin ejecución en GitHub |
| Inventario de dependencias | `docs/research/sbom/` | Cinco SBOM SPDX basados en locks Python, PNPM y npm | Generados localmente; lock Python/PNPM carece de licencias por paquete y falta SBOM del artefacto exacto |

## Flujo de inferencia

```mermaid
flowchart LR
    CLI["Hermes CLI / Gateway"] --> RELAY["Relay fijo ZAUR"]
    RELAY --> OLLAMA["Ollama local"]
    RELAY -. "solo modo de pruebas" .-> MOCK["Servidor simulado"]
```

Compose no publica puertos. Hermes y el relay comparten un namespace de red privado de desarrollo; el relay escucha solo en `127.0.0.1:11434` y Hermes llama a ese loopback. El relay usa mock por defecto o intenta únicamente `host.docker.internal:11434` en modo Ollama. El smoke ejecutado en Docker Desktop para ARM64 y AMD64 validó health, usuario no privilegiado, rootfs de solo lectura, capacidades/puertos, límites efectivos, red interna, rutas del host denegadas, inferencia mock y persistencia de volúmenes. No probó el alias al host ni la conexión a Ollama real, ni demuestra aislamiento en Linux de producción. El listener Ollama nativo del host debe permanecer en loopback.

El relay mock confirma el contrato con Hermes, pero no valida calidad de modelo. En macOS Ollama v0.40.21 ejecutó correctamente un prompt sintético con `qwen3.5:4b` ya instalado; no se descargó ningún modelo. El paso final Hermes→relay→Ollama falló por el bind loopback del host y queda pendiente.

## Configuración y herramientas

El preset inicial conserva gateway, sesiones, memoria y cron. Desactiva los toolsets de terminal, filesystem, código, delegación, cronjob gestionado por el agente, browser/web, Computer Use, generación, conexiones/catálogo y administración del escritorio. En `hermes tools list`, `todo`, `memory`, `session_search` y `clarify` aparecen habilitados; `kanban`, `context_engine`, `connections`, `delegation`, `cronjob`, `computer_use` y el toolset de plugin A2A aparecen deshabilitados. La salida no enumera un toolset `skills`. `messaging` tampoco existe como toolset en `v0.23.6`; los adaptadores del gateway se mantienen apagados por no configurarlos ni aportar credenciales. ZAUR no declara MCP servers. `hermes plugins list --plain --json` en Compose temporal clasificó 53 de 56 plugins bundled como `enabled`; en el pin, `_plugin_status` los considera default-on por sus tipos y `gate_manifest` auto-carga backends bundled, difiere plataformas y delega model providers a su discovery específico. Esto confirma que `plugins.enabled: []` no desactiva todas las extensiones bundled; el estado del CLI no es una traza de módulos realmente importados. Falta medir qué se carga en el proceso y qué efectos registra. Mantener canales vacíos hasta probar sus efectos y denegaciones. `hermes skills list` mostró 0 skills hub-installed, builtin o local; la configuración nombra cinco skills en `skills.disabled`, sin probar que estén instaladas. Webapp está desactivada. Las escrituras del modelo a memoria o skills requieren aprobación nativa y el escáner de contenido de skills está activado. El instalador no incorpora plugins de usuario ni se permite la instalación lazy.

La referencia de Hermes `v0.23.6` y su código no coinciden en cómo se resuelve `coding`: la documentación lo describe como composite, mientras el código lo implementa como postura que no retira herramientas core. `debugging` y `safe` sí son composites y resultan redundantes con los bloqueos atómicos. ZAUR declara nombres atómicos contrastados contra el registro del SHA exacto y una auditoría local que rechaza nombres no revisados. El default upstream es más permisivo (`hermes-cli` con `agent.disabled_toolsets: []`); no depender de ese default. Aún hay que ejecutar `hermes tools list` y pruebas negativas con Hermes arrancado.

Esto retira herramientas de la petición del agente; **no** impide que el proceso acceda a recursos accesibles por su identidad. El código de seguridad upstream declara que el aislamiento del SO es el límite contra un modelo adversarial; el backend de shell no confina por sí solo `execute_code`, MCP ni plugins/hooks/skills in-process. El inventario CLI clasificó 53 plugins bundled como default-on; eso es coherente con la lógica upstream y demuestra que `plugins.enabled: []` no basta para apagar todas las categorías bundled, aunque no prueba qué módulos fueron importados en la ejecución auditada. `scripts/config_audit.py` solo valida la intención declarativa. Antes de datos reales se deben inventariar módulos/handlers realmente activos y probar denegaciones del SO.

El código auxiliar de Hermes conserva una cadena comercial de descubrimiento, pero en `v0.23.6` solo se permite cuando el proveedor principal está vacío o es `auto`. La configuración ZAUR establece `provider: custom` y `fallback_providers: []`, por lo que bloquea esa cadena para tareas auxiliares `auto`. Sigue pendiente comprobar que `ZAUR_LLM_BASE_URL` resuelva únicamente al endpoint Ollama local y verificar ausencia de egress en runtime.

Los filtros `disabled_toolsets` tampoco controlan slash commands del gateway. El pin registra `/goal`, `/loop`, `/refine` y `/review` por una ruta separada; `/goal gate add` llega a `hermes_cli/goals.py` y ejecuta el texto del gate con `shell=True`, con controles de actor/admin. Como ZAUR prohíbe programación autónoma y comandos arbitrarios, esas rutas deben quedar desactivadas y probarse desde el gateway real antes de exponer canales o una interfaz. Los canales se mantienen sin configurar.

La puerta de slash commands de Hermes solo se activa si el canal declara `allow_admin_from`; la ausencia de esa lista no significa denegación. Hasta eliminar o denegar server-side las rutas no deseadas, no habilitar canales. El inventario de `terminal`, código, archivos, RPC/TUI, hooks, plugins, MCP, navegador, Desktop y webhooks está en la [auditoría local](research/hermes-local-audit.md).

La programación por el usuario final sigue pendiente. El runtime cron no se elimina, pero `cronjob` no se expone al modelo; la administración mediante UI tendrá que validar propietario, zona horaria, horario y plantillas permitidas. No se habilitarán scripts enviados por el modelo.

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

La decisión de [ADR 0007](adr/0007-vendor-hermes-source.md) está aplicada al árbol: Hermes se encuentra como archivos normales en `engine/`, sin repositorio Git anidado ni submódulos. Tras eliminar `engine/.github/`, el checkout local tiene 28.327 archivos físicos y 28.327 rastreados. Los cinco archivos que upstream ignora se añadieron con `git add -f` y ya forman parte del estado versionado. El pin `v0.23.6` / `a6d60eda2aa6d0bf59189a79647ca8e35600a141` se cotejó con el árbol GitHub por API; el verificador repetible pasa y normaliza finales de línea según los atributos Git. GitHub no verificó la firma del commit. La [auditoría](research/hermes-local-audit.md) documenta el detalle.

`scripts/install-hermes.sh` consume `engine/`, evita las etapas upstream que clonan código o construyen las interfaces de Hermes y deja la actualización bajo control externo de ZAUR. Corrió durante los builds Docker de ambas arquitecturas y una segunda ejecución temporal AMD64 detectó la fuente instalada y terminó por la ruta idempotente. La instalación limpia completa, los launchers en el host, actualización y rollback todavía no se han validado. La dependencia de red restante corresponde a paquetes/bootstraps fijados. Cambios futuros al pin serán manuales, revisados y con rollback; no se actualizará Hermes automáticamente. ADR 0005 conserva la evaluación histórica y está supersedida.

La configuración CodeRabbit se retiró del árbol local a petición del usuario y `engine/.github/` se eliminó en la consolidación. El perfil desactiva las skills upstream `github`, `requesting-code-review`, `simplify-code`, `pr-lens` y `subagent-driven-development`; ese gate aún no se ha validado en runtime. Las rutas upstream de webhook/Git y módulos de revisión siguen dentro de `engine/`; ZAUR no revisa código y el futuro conector GitHub será de solo lectura de estado/checks.

## Interfaz

El Webapp actual de Hermes permanece desactivado: el renderer comparte terminal, archivos/subidas, plugins, conexiones guardadas y un dispatcher RPC amplio. La investigación identificó `apps/desktop` en modo Webapp como la mejor fuente para revisar componentes visuales y contratos seleccionados; eso no autoriza a reutilizar el backend o el bridge actual. `engine/web` es otro producto: Dashboard legacy con configuración, plugins, MCP, cron y chat por PTY. El gateway y sus sesiones se reutilizan como runtime, no se expone su API completa.

ZAUR Web futura: renderer propio a partir de componentes revisados de Desktop y `apps/shared`, con API/backend ZAUR estrecho y autorización server-side por allowlist. El chat podrá reutilizar la autoridad de sesiones Hermes sin PTY, terminal, acceso general a files, Git, marketplace, webhooks ni routers de administración. No crear un segundo loop de agente. Aún no se implementa el frontend completo ni existe evidencia de autenticación local, CSRF, XSS, SSRF, DNS rebinding, Host/Origin o accesibilidad negativa desde otro dispositivo.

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
├── engine/                     # fuente Hermes vendorizada; verificador local de procedencia pasa
├── config/hermes.yaml
├── docs/                       # arquitectura, investigación, roadmap, riesgos, pruebas y ADR
├── scripts/                    # relay, instalación, operación y backup
├── packaging/systemd/          # servicios Linux
├── tests/                      # pruebas stdlib y fixtures sintéticas
├── Dockerfile* / compose*.yaml # pruebas Docker, solo dev/CI
└── versions.env                # pins de base, Hermes, Ollama y age
```

La estructura recoge las responsabilidades que ya existen y los documentos que gobiernan la fase. No se añaden `src/`, app web, FastAPI, SQLite de ZAUR o microservicios hasta que exista código que los necesite. `engine/` tiene manifiesto de procedencia y verificador; los cinco archivos antes ignorados ya están rastreados y la ejecución automatizada pasa tras normalizar CRLF. El mapa funcional futuro está en [docs/research/feature-map.md](research/feature-map.md).
