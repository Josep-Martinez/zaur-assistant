# Arquitectura actual y objetivo de ZAUR

**Revisión:** 7 de diciembre de 2026. **Estado:** la auditoría estática sigue en curso. Los builds/smokes Docker ARM64/AMD64, la instalación en contenedor, el inventario CLI de plugins y la prueba directa de Ollama documentados abajo pertenecen a la sesión previa del 6 de diciembre, antes de los cambios actuales. En esta revisión pasaron config audit, 6 pruebas de staging, 2 pruebas estructurales Docker, `bash -n` de `compose-smoke.sh` y `git diff --check`. La suite raíz registró 58 casos: 53 pasaron y 5 encontraron `PermissionError` en `socket.bind` antes de probar gateways. El runner canónico Hermes no llegó a colección al no poder crear `/var/tmp/hermes-pytest-*`. Docker, Ollama y GitHub no fueron accesibles desde este sandbox; no se construyó la imagen ni se comprobó el delta actual contra upstream. Instalación limpia y Linux nativo siguen pendientes; la firma del commit upstream no está verificada.

## Objetivos

- Producto propio de asistente y administración, con Hermes como runtime reutilizado, no como identidad o UI final de ZAUR.
- Inferencia exclusivamente local en Ollama, sin fallback a la nube.
- Código común en macOS, Linux AMD64/ARM64 y Docker Ubuntu 24.04; separaciones de host únicamente para instalación/servicios.
- Operaciones de bajo riesgo deterministas; modelos solo para comprensión y lenguaje.
- Integraciones futuras con scopes mínimos, verificaciones y confirmaciones.

## Componentes escritos

| Componente | Ruta | Responsabilidad actual | Estado |
| --- | --- | --- | --- |
| Fuente Hermes | `engine/` | Código fuente fijado por ZAUR como `v0.23.6` / `a6d60eda2aa6d0bf59189a79647ca8e35600a141` | Línea base actual medida: 28.334 archivos / 276.996.670 bytes. El cotejo local normalizado de 28.327 archivos y 44 CRLF es evidencia previa del 6 dic; esta revisión no pudo consultar GitHub. Firma no verificada |
| Configuración Hermes | `config/hermes.yaml` | Perfil `zaur.security_profile: locked-v1`, provider `custom`, endpoint inyectado, modelo desde configuración, fallback vacío, Webapp/MCP apagados, plugins vacíos, aprobaciones y toolsets no admitidos desactivados | La auditoría declarativa pasó el 7 dic. Los gates de RPC/sesión están preparados; pruebas runtime y lista efectiva de herramientas/plugins pendientes. Ollama directo y fallo 503 del relay son evidencia previa, no repetida ahora |
| Instalador y payload Hermes | `scripts/install-hermes.sh`, `scripts/stage_hermes_payload.py` | El staging filtra el árbol antes de instalar; se conservan la descarga fijada de dependencias y los launchers oficiales | Stage medido: 21.356 archivos / 184.749.775 B; no mide dependencias instaladas. La instalación/idempotencia dentro de imágenes es evidencia previa. No hay instalación limpia nativa ni build Docker actual |
| Relay de inferencia | `scripts/llm_gateway.py` | Mock determinista o proxy a rutas fijas de Ollama; límite de cuerpo, timeout y logs sin cuerpo | El mock y las pruebas de gateway se ejercitaron en sesiones previas; en esta revisión varios tests de gateway no pudieron abrir sockets en el sandbox. El modo Ollama Compose devolvió health 503 en la prueba anterior porque `host.docker.internal` no alcanzó el Mac ligado a `127.0.0.1`. No publicar el bind para sortearlo |
| Hermes Docker | `Dockerfile` / `compose.yaml` | Etapa `hermes-builder` recibe el árbol fuente y ejecuta el instalador; la etapa final copia el runtime Hermes instalado y el launcher, no `engine/`. Ubuntu 24.04, usuario `10001`, rootfs ro, capacidades descartadas, sin puertos | 2 pruebas estructurales del layout pasaron el 7 dic. La imagen actual no se construyó porque el socket Docker no es accesible. Los builds/smokes ARM64/AMD64 y el uso de `libatomic1` son evidencia histórica previa; no valida Linux de producción |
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

El relay mock confirma el contrato con Hermes, pero no valida calidad de modelo. La inferencia directa de Ollama v0.40.21 con `qwen3.5:4b` y el fallo 503 del relay son resultados históricos del 6 dic. El 7 dic el sandbox no pudo acceder a Ollama; Hermes→relay→Ollama no se probó en esta revisión y sigue pendiente.

## Configuración y herramientas

El preset inicial conserva gateway, sesiones, memoria y cron y configura toolsets no autorizados como desactivados. Los listados `hermes tools/skills/plugins list` de este párrafo son una ejecución temporal previa del 6 dic, no un inventario del runtime en esta revisión. Entonces `tools list` mostró `todo`, `memory`, `session_search` y `clarify` habilitados; el CLI clasificó 53 de 56 plugins bundled como `enabled`, y `skills list` mostró cero skills. Eso no demuestra qué plugins se descubren, importan, inicializan, activan ni qué handlers/dependencias quedan registrados. En v0.23.6 algunas categorías bundled son default-on aunque `plugins.enabled: []`; falta observar la carga real. `messaging` no es toolset Hermes, y los adaptadores del gateway siguen sin configurar ni credenciales. Canales permanecen desactivados. Webapp está desactivada; los writes a memoria/skills requieren aprobación nativa según configuración, no prueba de aislamiento del proceso.

La referencia de Hermes `v0.23.6` y su código no coinciden en cómo se resuelve `coding`: la documentación lo describe como composite, mientras el código lo implementa como postura que no retira herramientas core. `debugging` y `safe` sí son composites y resultan redundantes con los bloqueos atómicos. ZAUR declara nombres atómicos contrastados contra el registro del SHA exacto y una auditoría local que rechaza nombres no revisados. El default upstream es más permisivo (`hermes-cli` con `agent.disabled_toolsets: []`); no depender de ese default. Aún hay que ejecutar `hermes tools list` y pruebas negativas con Hermes arrancado.

Esto retira herramientas de la petición del agente; **no** impide que el proceso acceda a recursos accesibles por su identidad. El código de seguridad upstream declara que el aislamiento del SO es el límite contra un modelo adversarial; el backend de shell no confina por sí solo `execute_code`, MCP ni plugins/hooks/skills in-process. El inventario CLI clasificó 53 plugins bundled como default-on; eso es coherente con la lógica upstream y demuestra que `plugins.enabled: []` no basta para apagar todas las categorías bundled, aunque no prueba qué módulos fueron importados en la ejecución auditada. `scripts/config_audit.py` solo valida la intención declarativa. Antes de datos reales se deben inventariar módulos/handlers realmente activos y probar denegaciones del SO.

El código auxiliar de Hermes conserva una cadena comercial de descubrimiento, pero en `v0.23.6` solo se permite cuando el proveedor principal está vacío o es `auto`. La configuración ZAUR establece `provider: custom` y `fallback_providers: []`, por lo que bloquea esa cadena para tareas auxiliares `auto`. Sigue pendiente comprobar que `ZAUR_LLM_BASE_URL` resuelva únicamente al endpoint Ollama local y verificar ausencia de egress en runtime.

Los filtros `disabled_toolsets` tampoco controlan por sí mismos slash commands del gateway. El pin registra `/goal`, `/loop`, `/refine` y `/review` por una ruta separada; `/goal gate add` llega a `hermes_cli/goals.py` y ejecuta el texto del gate con `shell=True`, con controles de actor/admin. Los cambios locked de esta revisión incluyen una allowlist RPC, un gate de recibo durable antes de adoptar/reanudar sesiones y regresiones para sesiones sin recibo; esas pruebas no llegaron a ejecutarse. Las denegaciones de slash/RPC restantes requieren pruebas desde sus entradas reales. No se habilitan canales.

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

La decisión de [ADR 0007](adr/0007-vendor-hermes-source.md) está aplicada al árbol: Hermes se encuentra como archivos normales en `engine/`, sin repositorio Git anidado ni submódulos. La medición actual del agente contó 28.334 archivos rastreados / 276.996.670 bytes. La ejecución previa del 6 dic cotejó 28.327 archivos con la línea base local y normalizó 44 CRLF. En esta revisión el verificador no pudo llegar a GitHub por DNS/red, así que no coteja los deltas actuales. GitHub no verificó la firma del commit. La [auditoría](research/hermes-local-audit.md) documenta la evidencia histórica.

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
├── engine/                     # fuente Hermes vendorizada; verificador de procedencia disponible, cotejo actual pendiente
├── config/hermes.yaml
├── docs/                       # arquitectura, investigación, roadmap, riesgos, pruebas y ADR
├── scripts/                    # relay, instalación, operación y backup
├── packaging/systemd/          # servicios Linux
├── tests/                      # pruebas stdlib y fixtures sintéticas
├── Dockerfile* / compose*.yaml # pruebas Docker, solo dev/CI
└── versions.env                # pins de base, Hermes, Ollama y age
```

La estructura recoge las responsabilidades que ya existen y los documentos que gobiernan la fase. No se añaden `src/`, app web, FastAPI, SQLite de ZAUR o microservicios hasta que exista código que los necesite. `engine/` tiene manifiesto y verificador; los cinco archivos antes ignorados ya están rastreados. La ejecución previa normalizó CRLF contra la línea base local; el cotejo de esta revisión sigue pendiente. El mapa funcional futuro está en [docs/research/feature-map.md](research/feature-map.md).
