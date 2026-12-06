# Arquitectura actual y objetivo de ZAUR

**Revisión:** 6 de diciembre de 2026. **Estado:** primera infraestructura escrita; las pruebas de runtime y del host están pendientes.

## Objetivos

- Producto propio de asistente y administración, con Hermes como runtime reutilizado, no como identidad o UI final de ZAUR.
- Inferencia exclusivamente local en Ollama, sin fallback a la nube.
- Código común en macOS, Linux AMD64/ARM64 y Docker Ubuntu 24.04; separaciones de host únicamente para instalación/servicios.
- Operaciones de bajo riesgo deterministas; modelos solo para comprensión y lenguaje.
- Integraciones futuras con scopes mínimos, verificaciones y confirmaciones.

## Componentes escritos

| Componente | Ruta | Responsabilidad actual | Estado |
| --- | --- | --- | --- |
| Configuración Hermes | `config/hermes.yaml` | Proveedor principal `custom`, endpoint inyectado por entorno, fallback vacío, Webapp apagada, plugins/MCP declarados vacíos, aprobaciones y toolsets no admitidos desactivados | Auditoría estática pasa; falta confirmar ruta de proveedor auxiliar, herramientas runtime, plugins bundled y egress con Hermes ejecutado |
| Instalador de Hermes | `scripts/install-hermes.sh` | Actualmente clona/verifica upstream y ejecuta el instalador fijado | No ejecutado; no cumple la estrategia vendorizada y debe adaptarse para usar `engine/` |
| Relay de inferencia | `scripts/llm_gateway.py` | Mock determinista o proxy a rutas fijas de Ollama; límite de cuerpo, timeout y logs sin cuerpo | Pruebas requieren sockets locales, bloqueados en la sesión |
| Hermes Docker | `Dockerfile` / `compose.yaml` | Ubuntu 24.04 fijado, usuario `10001`, rootfs ro, capacidades descartadas, sin puertos y volúmenes de estado/config | Daemon Docker inaccesible |
| Relay Docker | `Dockerfile.gateway` | Proxy/servidor falso en un contenedor separado | No construido |
| Backups | `scripts/backup_tool.py`, `Dockerfile.backup` | Archivo `tar.gz` cifrado con age, validación de rutas/symlinks, staging y reemplazo | Validación de rutas probada; age/round-trip no ejecutados |
| Operación Docker | `scripts/zaur` | `up`, `stop`, `status`, logs, rebuild, chat, smoke, auditoría tools, backup/restore/purge | No ejecutada |
| Instalación Linux | `scripts/native/*`, `packaging/systemd/*` | Usuario de servicio, config/datos, Ollama en loopback, systemd y desinstalación | No ejecutada en Linux |
| Instalación macOS | `scripts/macos/*` | Instalación de usuario, LaunchAgent opcional y comandos locales | Dry-run pasa; no instalado ni arrancado |
| Quality CI | `.github/workflows/quality.yml` | ShellCheck, unittest, auditoría, Compose, builds multiarch y smoke Docker | Añadido, no ejecutado en GitHub |

## Flujo de inferencia

```mermaid
flowchart LR
    CLI["Hermes CLI / Gateway"] --> RELAY["Relay fijo ZAUR"]
    RELAY --> OLLAMA["Ollama local"]
    RELAY -. "solo modo de pruebas" .-> MOCK["Servidor simulado"]
```

Compose no publica puertos. Hermes solo comparte la red interna con el relay; el relay usa mock por defecto o intenta únicamente `host.docker.internal:11434` en modo Ollama. No se conectó Ollama desde el contenedor. Sin listener en `127.0.0.1:11434` en la sesión y sin Docker daemon, la conectividad real permanece pendiente.

El relay mock confirma que Hermes puede emitir/consumir el contrato de inferencia local, pero no es una inferencia ni valida calidad/modelo. No se instaló ningún modelo.

## Configuración y herramientas

El preset inicial conserva gateway, sesiones, memoria, cron y la carga de skills. Desactiva los toolsets de terminal, filesystem, código, delegación, cronjob gestionado por el agente, browser/web, Computer Use, generación, conexiones/catálogo y administración del escritorio. `messaging` no existe como toolset en `v0.23.6`; los adaptadores del gateway se mantienen apagados por no configurarlos ni aportar credenciales. ZAUR no declara MCP servers. El allowlist `plugins.enabled: []` bloquea plugins que requieren habilitación explícita, pero el código upstream puede cargar plugins bundled de backend; esto debe inspeccionarse desde el runtime. Webapp está desactivada. Las escrituras del modelo a memoria o skills requieren aprobación nativa y el escáner de contenido de skills está activado. El instalador no incorpora plugins de usuario ni se permite la instalación lazy.

La referencia de Hermes `v0.23.6` y su código no coinciden en cómo se resuelve `coding`: la documentación lo describe como composite, mientras el código lo implementa como postura que no retira herramientas core. `debugging` y `safe` sí son composites y resultan redundantes con los bloqueos atómicos. ZAUR declara nombres atómicos contrastados contra el registro del SHA exacto y una auditoría local que rechaza nombres no revisados. El default upstream es más permisivo (`hermes-cli` con `agent.disabled_toolsets: []`); no depender de ese default. Aún hay que ejecutar `hermes tools list` y pruebas negativas con Hermes arrancado.

Esto retira herramientas de la petición del agente; **no** impide que el proceso acceda a recursos accesibles por su identidad. El código de seguridad upstream declara que el aislamiento del SO es el límite contra un modelo adversarial; el backend de shell no confina por sí solo `execute_code`, MCP ni plugins/hooks/skills in-process. Plugins bundled y perfiles de proveedores pueden descubrirse aparte de `plugins.enabled: []`. `scripts/config_audit.py` solo valida la intención declarativa. Antes de datos reales se necesita un listado Hermes efectivo, revisar efectos de arranque/instalación y probar denegaciones del SO.

El código auxiliar de Hermes conserva una cadena comercial de descubrimiento, pero en `v0.23.6` solo se permite cuando el proveedor principal está vacío o es `auto`. La configuración ZAUR establece `provider: custom` y `fallback_providers: []`, por lo que bloquea esa cadena para tareas auxiliares `auto`. Sigue pendiente comprobar que `ZAUR_LLM_BASE_URL` resuelva únicamente al endpoint Ollama local y verificar ausencia de egress en runtime.

Los filtros `disabled_toolsets` tampoco controlan slash commands del gateway. El pin registra `/goal`, `/loop`, `/refine` y `/review` por una ruta separada; `/goal gate add` llega a `hermes_cli/goals.py` y ejecuta el texto del gate con `shell=True`, con controles de actor/admin. Como ZAUR prohíbe programación autónoma y comandos arbitrarios, esas rutas deben quedar desactivadas y probarse desde el gateway real antes de exponer canales o una interfaz. Los canales se mantienen sin configurar.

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

La decisión aceptada en [ADR 0007](adr/0007-vendor-hermes-source.md) es distribuir la revisión oficial `v0.23.6` (`a6d60eda2aa6d0bf59189a79647ca8e35600a141`) como archivos normales bajo `engine/`, sin submódulo, subtree ni repositorio separado. El árbol no se incorporó en esta sesión: `git ls-remote` falla porque el entorno no resuelve `github.com`, y la conexión a GitHub disponible solo devuelve texto, no un archivo fuente binario. El tag anotado apunta al SHA indicado, pero GitHub marca su verificación como `unsigned`.

El instalador actual todavía obtiene Hermes de upstream; debe modificarse para consumir `engine/` y no requerir esa red. No hay conteo local, auditoría completa de licencias/recursos ni código Hermes modificado en el checkout actual. Los cambios al pin serán manuales, revisados y con rollback; no se actualizará Hermes automáticamente. ADR 0005 conserva la evaluación histórica de alternativas y está supersedida.

## Interfaz

El Webapp de Hermes permanece desactivado porque su sesión autenticada puede alcanzar terminal, archivos del host, Git y entorno/credenciales del usuario del proceso. Dashboard legado está deprecado. El gateway y sus API se reutilizan para el motor; no se expone el servicio en red.

ZAUR Web futura: aplicación propia para administrar modelo, integraciones, permisos y jobs, y consumir chat/sesiones del gateway por un contrato estrecho. No crear un segundo loop de agente. Un backend complementario solo se añadirá si necesita autorizar o persistir operaciones que el gateway no expone de forma segura. No se ha elegido framework ni hay frontend implementado.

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
├── engine/                     # fuente Hermes vendorizada; incorporación pendiente
├── config/hermes.yaml
├── docs/                       # arquitectura, investigación, roadmap, riesgos, pruebas y ADR
├── scripts/                    # relay, instalación, operación y backup
├── packaging/systemd/          # servicios Linux
├── tests/                      # pruebas stdlib y fixtures sintéticas
├── Dockerfile* / compose*.yaml # pruebas Docker, solo dev/CI
└── versions.env                # pins de base, Hermes, Ollama y age
```

La estructura recoge las responsabilidades que ya existen y los documentos que gobiernan la fase. `engine/` sigue pendiente de importación. No se añaden `src/`, app web, FastAPI, SQLite de ZAUR o microservicios hasta que exista código que los necesite. El mapa funcional futuro está en [docs/research/feature-map.md](research/feature-map.md).
