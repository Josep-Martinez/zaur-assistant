# Arquitectura actual y objetivo de ZAUR

**Revisión:** 7 de diciembre de 2026. **Estado:** la Fase 1B sigue abierta. En esta revisión la suite raíz pasó 71/71, un subset de regresión Hermes pasó 133 pruebas, las cinco pruebas cron pasaron 5/5 en ejecución manual en el host, payload 6/6, layout/preflight Docker 10/10, cleanup del wrapper 1/1 y la verificación oficial de procedencia pasó en una copia limpia temporal. El runner canónico Hermes no llegó a colección por permisos en `/var/tmp/hermes-pytest-*`. La inferencia directa con `qwen3.5:4b` pasó. El CLI Hermes corrió en Python 3.14.2 aislado y listó 56 plugins desactivados; el gateway no pudo arrancar porque el sandbox denegó su socket de control. El build manual inicial construyó backup y relay; Hermes falló por un `COPY` ausente y luego por permisos en la ruta Python de uv. El Dockerfile y el wrapper ya se corrigieron; falta repetir build y smoke. Falta observar imports efectivos, instalación limpia y Linux nativo. La firma upstream no está verificada.

## Objetivos

- Producto propio de asistente y administración, con Hermes como runtime reutilizado, no como identidad o UI final de ZAUR.
- Inferencia exclusivamente local en Ollama, sin fallback a la nube.
- Código común en macOS, Linux AMD64/ARM64 y Docker Ubuntu 24.04; separaciones de host únicamente para instalación/servicios.
- Operaciones de bajo riesgo deterministas; modelos solo para comprensión y lenguaje.
- Integraciones futuras con scopes mínimos, verificaciones y confirmaciones.

## Componentes escritos

| Componente | Ruta | Responsabilidad actual | Estado |
| --- | --- | --- | --- |
| Fuente Hermes | `engine/` | Código fuente fijado por ZAUR como `v0.23.6` / `a6d60eda2aa6d0bf59189a79647ca8e35600a141` | Verificador oficial en copia limpia: 28.327 archivos upstream, 57 deltas (9 adiciones), 44 CRLF normalizados, 28.336 archivos / 277.048.110 bytes. Firma no verificada |
| Configuración Hermes | `config/hermes.yaml` | Perfil `zaur.security_profile: locked-v1`, provider `custom`, endpoint inyectado, modelo desde configuración, fallback vacío, Webapp/MCP apagados, plugins vacíos, aprobaciones y toolsets no admitidos desactivados | Regresiones seleccionadas de RPC/JSON-RPC, sesiones, MCP, cron y política de plugins pasaron; CLI real listó 56 plugins `not enabled` y todos los toolsets CLI como desactivados. Falta la traza de imports del gateway. Inferencia directa `qwen3.5:4b` pasó; Hermes→Ollama no se probó |
| Instalador y payload Hermes | `scripts/install-hermes.sh`, `scripts/stage_hermes_payload.py` | El staging excluye interfaces, `tests/` y `tests-js/`; se conservan la descarga fijada de dependencias y los launchers oficiales | Medición actual: 11.588 archivos runtime / 97.874.220 B de fuente; el árbol staged ocupa 99.557.527 B al incluir el manifiesto y el marcador de vendor. No mide dependencias instaladas ni imagen. Instalación limpia nativa pendiente |
| Relay de inferencia | `scripts/llm_gateway.py` | Mock determinista o proxy a rutas fijas de Ollama; límite de cuerpo, timeout y logs sin cuerpo | La inferencia real directa a Ollama con `qwen3.5:4b` respondió; no se alcanzó Hermes→Ollama. El health del relay Compose dio 503 en un smoke histórico por el bind loopback del Mac |
| Hermes Docker | `Dockerfile` / `compose.yaml` | Etapa `hermes-builder` recibe el árbol fuente, usa un directorio temporal escribible para el Python bootstrap de uv y ejecuta el instalador; la etapa final copia runtime, launcher y árboles generados `tools/` e `installs/`, no `engine/`. El preflight comprueba todos los volúmenes y contenedores etiquetados con el proyecto antes de `up`; un rechazo no lee logs. Ubuntu 24.04, usuario `10001`, rootfs ro, capacidades descartadas, sin puertos | 10 pruebas estructurales/preflight y 1 de cleanup pasaron. El build manual inicial construyó `zaur-backup` y `zaur-llm-gateway`; Hermes falló por `COPY` ausente, y luego por la ruta Python de uv no escribible. Ambos problemas se corrigieron; falta repetir build y smoke. Builds/smokes ARM64/AMD64 anteriores no validan Linux de producción |
| Relay Docker | `Dockerfile.gateway` | Proxy/servidor falso separado, loopback-only en namespace privado | Build, healthcheck e inferencia mock pasaron en el smoke ARM64/AMD64 previo del 6 dic; no se repitió build/smoke con los cambios actuales ni se verificó conexión al Ollama del host |
| Backups | `scripts/backup_tool.py`, `Dockerfile.backup` | Archivo `tar.gz` cifrado con age, validación de rutas/symlinks, staging y reemplazo | Las pruebas de rutas tienen evidencia previa; no se ejecutó age/round-trip en esta revisión |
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

Compose no publica puertos. Hermes y el relay comparten un namespace de red privado de desarrollo; el relay escucha solo en `127.0.0.1:11434` y Hermes llama a ese loopback. El relay usa mock por defecto o intenta únicamente `host.docker.internal:11434` en modo Ollama. El smoke Docker Desktop ARM64/AMD64 descrito fue ejecutado el 6 dic y no se repitió con el Dockerfile actual. El test estructural de esta revisión no ejecuta contenedores. El smoke previo comprobó health, usuario no privilegiado, rootfs de solo lectura, capacidades/puertos, límites, red interna, rutas del host, mock y persistencia; no prueba el alias al host, Ollama real ni Linux de producción. El listener nativo de Ollama debe permanecer en loopback.

El relay mock confirma el contrato con Hermes, pero no valida calidad de modelo. En esta revisión Ollama respondió directamente al prompt sintético con `qwen3.5:4b` y `OLLAMA_NO_CLOUD=1`. El fallo 503 del relay es evidencia histórica del 6 dic; no se pudo volver a probar el relay dentro de Docker porque se denegó el socket del daemon. Hermes→relay→Ollama sigue pendiente.

## Configuración y herramientas

El preset inicial conserva gateway, sesiones y memoria; en `locked-v1` el scheduler y la ejecución cron están bloqueados. Los listados `hermes tools/skills/plugins list` de este párrafo son una ejecución temporal previa del 6 dic, no un inventario del runtime en esta revisión. Entonces `tools list` mostró `todo`, `memory`, `session_search` y `clarify` habilitados; el CLI clasificó 53 de 56 plugins bundled como `enabled` bajo la política previa, y `skills list` mostró cero skills. En el perfil actual, un plugin solo pasa si su identidad exacta figura en `plugins.enabled` y no está en `plugins.disabled`; `enabled` no significa que se haya importado ni activado. El código de diagnóstico resume registros efectivos (comandos, hooks, callbacks, herramientas/prompts diferidos y servidores MCP) y dependencias faltantes, pero no se ha ejecutado para obtener un inventario actual. `messaging` no es toolset Hermes, y los adaptadores del gateway siguen sin configurar ni credenciales. Canales permanecen desactivados. Webapp está desactivada; los writes a memoria/skills requieren aprobación nativa según configuración, no prueba de aislamiento del proceso.

La referencia de Hermes `v0.23.6` y su código no coinciden en cómo se resuelve `coding`: la documentación lo describe como composite, mientras el código lo implementa como postura que no retira herramientas core. `debugging` y `safe` sí son composites y resultan redundantes con los bloqueos atómicos. ZAUR declara nombres atómicos contrastados contra el registro del SHA exacto y una auditoría local que rechaza nombres no revisados. El default upstream es más permisivo (`hermes-cli` con `agent.disabled_toolsets: []`); no depender de ese default. `hermes tools list --platform cli` ya mostró todos los toolsets de CLI desactivados; faltan pruebas negativas con el gateway en marcha y diagnósticos de sus handlers efectivos.

Esto retira herramientas de la petición del agente; **no** impide que el proceso acceda a recursos accesibles por su identidad. El código de seguridad upstream declara que el aislamiento del SO es el límite contra un modelo adversarial; el backend de shell no confina por sí solo `execute_code`, MCP ni plugins/hooks/skills in-process. El inventario CLI histórico clasificó 53 plugins bundled como default-on bajo la política upstream; eso no demuestra qué módulos fueron importados. En el runtime ZAUR `locked-v1`, cada plugin requiere identidad exacta en `plugins.enabled`, y la lista actual está vacía. `scripts/config_audit.py` valida la intención declarativa, no el aislamiento. Antes de datos reales se deben revisar los diagnósticos de activación en runtime y probar denegaciones del SO.

El código auxiliar de Hermes conserva una cadena comercial de descubrimiento, pero en `v0.23.6` solo se permite cuando el proveedor principal está vacío o es `auto`. La configuración ZAUR establece `provider: custom` y `fallback_providers: []`, por lo que bloquea esa cadena para tareas auxiliares `auto`. Sigue pendiente comprobar que `ZAUR_LLM_BASE_URL` resuelva únicamente al endpoint Ollama local y verificar ausencia de egress en runtime.

Los filtros `disabled_toolsets` no son la frontera de autorización. `locked-v1` aplica una allowlist de slash commands (`help`, `status`, `context`, `version`, `whoami`, `stop`) y una allowlist RPC deny-by-default; además, los dispatchers MCP y el scheduler, `cron.fire` y las rutas cron HTTP devuelven denegación. El validador de `AuthorityConnection` rechaza un `method` JSON-RPC que no sea texto antes de consultar políticas o handlers. El código bloquea rutas upstream como `/goal`, `/loop`, `/refine` y `/review`, aunque sigan registradas en Hermes; `/goal gate add` ejecuta texto con `shell=True` si se alcanza fuera de esta política. Estas guardas no equivalen a aislamiento del proceso y su ejecución negativa queda pendiente. No se habilitan canales.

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

La decisión de [ADR 0007](adr/0007-vendor-hermes-source.md) está aplicada al árbol: Hermes se encuentra como archivos normales en `engine/`, sin repositorio Git anidado ni submódulos. El verificador oficial pasó en una copia limpia temporal: 28.327 archivos upstream, 57 deltas (9 adiciones), 44 CRLF normalizados y 28.336 archivos / 277.048.110 bytes en total. El checkout vivo conserva archivos ignorados de venv/caché que el verificador rechaza como extras. GitHub no verificó la firma del commit. La [auditoría](research/hermes-local-audit.md) registra el resultado y sus límites.

`scripts/install-hermes.sh` consume `engine/`, evita las etapas upstream que clonan código o construyen las interfaces de Hermes y deja la actualización bajo control externo de ZAUR. Corrió durante los builds Docker de ambas arquitecturas y una segunda ejecución temporal AMD64 detectó la fuente instalada y terminó por la ruta idempotente. La instalación limpia completa, los launchers en el host, actualización y rollback todavía no se han validado. La dependencia de red restante corresponde a paquetes/bootstraps fijados. Cambios futuros al pin serán manuales, revisados y con rollback; no se actualizará Hermes automáticamente. ADR 0005 conserva la evaluación histórica y está supersedida.

La configuración CodeRabbit se retiró del árbol local a petición del usuario y `engine/.github/` se eliminó en la consolidación. El perfil desactiva las skills upstream `github`, `requesting-code-review`, `simplify-code`, `pr-lens` y `subagent-driven-development`; la regresión de política de plugins pasó, aunque aún no hay inspección del runtime instalado. Las rutas upstream de webhook/Git y módulos de revisión siguen dentro de `engine/`; ZAUR no revisa código y el futuro conector GitHub será de solo lectura de estado/checks.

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
├── engine/                     # fuente Hermes vendorizada; verificador de procedencia disponible, cotejo actual pendiente
├── config/hermes.yaml
├── docs/                       # arquitectura, investigación, roadmap, riesgos, pruebas y ADR
├── scripts/                    # relay, instalación, operación y backup
├── packaging/systemd/          # servicios Linux
├── tests/                      # pruebas stdlib y fixtures sintéticas
├── Dockerfile* / compose*.yaml # pruebas Docker, solo dev/CI
└── versions.env                # pins de base, Hermes, Ollama y age
```

La estructura recoge las responsabilidades que ya existen y los documentos que gobiernan la fase. No se añaden `src/`, app web, FastAPI, SQLite de ZAUR o microservicios hasta que exista código que los necesite. `engine/` tiene manifiesto y verificador; los cinco archivos antes ignorados ya están rastreados. El verificador oficial pasó en una copia limpia con los deltas declarados y normalizó 44 CRLF; la firma del commit no está verificada. El mapa funcional futuro está en [docs/research/feature-map.md](research/feature-map.md).
