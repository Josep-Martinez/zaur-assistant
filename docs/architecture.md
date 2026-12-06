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
| Configuración Hermes | `config/hermes.yaml` | Endpoint local, fallback vacío, Webapp apagada, allowlist de plugins y MCP declarados vacíos, writes de memoria/skills con aprobación y toolsets no admitidos desactivados | Auditoría estática pasa; la superficie runtime y plugins bundled no se han auditado ejecutando Hermes |
| Instalador de Hermes | `scripts/install-hermes.sh` | Clona release exacta, verifica commit, ejecuta instalador upstream con browser/Computer Use omitidos | No ejecutado; GitHub no resuelve en este entorno |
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

La referencia de Hermes `v0.23.6` y su código no coinciden en cómo se resuelve `coding`: la documentación lo describe como composite, mientras el código lo implementa como postura que no retira herramientas core. `debugging` y `safe` sí son composites y resultan redundantes con los bloqueos atómicos. ZAUR usa nombres atómicos contrastados contra el registro del SHA exacto y una auditoría local que rechaza nombres no revisados. Aún hay que ejecutar `hermes tools list` y pruebas negativas con Hermes arrancado.

Esto retira herramientas de la petición del agente; **no** impide que el proceso acceda a recursos accesibles por su identidad. Plugins, skills ejecutables, hooks y servidores MCP in-process heredan esa identidad. El perfil aislado no declara servidores MCP ni plugins de usuario, pero plugins bundled aún pueden cargarse. `scripts/config_audit.py` solo valida la intención declarativa. Antes de datos reales se necesita un listado Hermes efectivo y pruebas negativas del SO.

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

Objetivo recomendado: un espejo privado independiente con un submódulo `upstream/hermes-agent`, conservando historial y upstream. Todavía no hay URL/autenticación; GitHub no permite hacer privado un fork de repositorio público, y el entorno de trabajo no permite escribir `.git` ni contactar GitHub mediante Git.

El estado actual no incluye submódulo y no permite modificar Hermes de forma versionada. `scripts/install-hermes.sh` descarga el upstream oficial, verifica versión y SHA, y lo instala fuera del árbol de ZAUR. Esto fija runtime, pero no satisface todavía el requisito de fork editable dentro del repo. ADR 0005 contiene procedimiento y comparación subtree/submodule.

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

## Estructura existente

```text
.
├── .agents/skills/             # skills movidas por el usuario; preservar
├── config/hermes.yaml
├── docs/adr/                   # decisiones y estrategia pendiente
├── scripts/                    # relay, instalación, operación y backup
├── packaging/systemd/          # servicios Linux
├── tests/                      # pruebas stdlib y fixtures sintéticas
├── Dockerfile* / compose*.yaml # pruebas Docker, solo dev/CI
└── versions.env                # pins de base, Hermes, Ollama y age
```

No se añaden `src/`, app web, FastAPI, SQLite de ZAUR o microservicios hasta que exista código que los necesite.
