<p align="center">
  <img src="assets/brand/github/avatar.png" alt="" width="112" height="112">
</p>

<h1 align="center">ZAUR</h1>

<p align="center"><strong>Asistente personal local y autohospedado</strong></p>

ZAUR es un asistente autohospedado en desarrollo, basado en Hermes Agent y diseñado para inferencia local. Esta versión prepara su configuración, instalación, servicios Linux, entorno Compose de pruebas y copias cifradas. No incluye conectores personales ni una aplicación web propia.

## Estado de esta versión

- Hermes Agent estable `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.
- La Fase 1B se completó para infraestructura de desarrollo el 7 de diciembre: su suite base fue 71/71, Hermes 138/138 y telemetría 116/116, con build/smoke ARM64. En el cierre previo se reportó suite raíz 113/113; el log ya no está disponible al reanudar, por lo que queda como resultado reportado, no como evidencia recuperable. El estado 1B no se reconstruyó. La imagen de 1B auditó `locked-v1`, 55 manifests con cero imports/inicializaciones y cero schemas CLI; es evidencia histórica de Docker, no auditoría runtime nativa actual.
- En el snapshot actual se cotejaron 28.327 archivos upstream, 74 exclusiones y 84 deltas locales (9 adiciones/75 modificaciones), con 44 normalizaciones CRLF y cero diferencias inesperadas. Se preservaron 74.975 rutas ignoradas del checkout y no se copiaron al snapshot. Huella del snapshot de worktree rastreado: `4bc2c1d3dcdfd0d6e0de80cd36066deb2d8d67e6699473b2b0ae6f281a6e6d60`; evidencia `.zaur/dev-evidence/20261208T170100Z-vendor-snapshot/`. La firma oficial no es verificable.
- Ollama fijado en `v0.40.21` para instalaciones Linux; no se instala ni actualiza Ollama en macOS.
- Build y smoke ARM64 se repitieron sobre el árbol actual. El runtime pasó salud, UID 10001, rootfs de solo lectura, capacidades retiradas, límites finitos, red interna sin puertos, rutas del host denegadas, relay mock y persistencia sintética. La imagen recién construida no contiene Photon ni el bridge de WhatsApp no oficial; evidencia `.zaur/dev-evidence/20261208T170000Z-compose-build-arm64-photon-removed/` y `20261208T170000Z-compose-smoke-arm64-photon-removed/`. No hubo inferencia real a través de ZAUR en esta revisión: start/restart siguen cerrados por falta de un confinamiento macOS con límites efectivos. Fase 1C permanece parcial.
- La Webapp actual de Hermes está desactivada. Se revisó el renderer de Desktop/Webapp y no se extrajo UI: sus componentes dependen del workspace compartido, del estado y API del Desktop y de bridges de host; no hay una frontera reutilizable revisada para ZAUR. El Dashboard legacy tampoco es una base adecuada. La futura web requiere un API allowlist propio en servidor.
- El gateway se ejecutó dentro de la imagen construida. En una inspección aislada, con red desactivada y rootfs de solo lectura, el proveedor efectivo fue `custom`, `openai` no se descubrió, el endpoint fue `127.0.0.1:11434`, el fallback quedó vacío y no se configuraron MCP ni toolsets CLI.
- El último escaneo de dependencias atribuyó cero avisos críticos tras corregir `cross-spawn` y `websocket-driver`, pero conserva 44 filas altas, 13 moderadas y 2 bajas atribuibles; el escáner sale con código 1. El árbol npm del website tiene dependencias de desarrollo y no equivale al runtime. El escaneo legal sigue con 919 registros desconocidos. Consulta [testing-and-ci.md](docs/testing-and-ci.md), [SBOM](docs/research/sbom/README.md) y [avisos de terceros](THIRD_PARTY_NOTICES.md).
- El primer smoke posterior al build encontró que el Python PM seleccionado apuntaba a `/tmp`, ruta que no sobrevivía al builder. Se movió `UV_PYTHON_INSTALL_DIR` a `/var/lib/zaur/hermes/tools/uv-bootstrap-python` y se añadió una regresión; el segundo build y smoke pasaron. Esto no valida instalación nativa Linux/macOS, hardware AMD64 ni el confinamiento del sistema operativo.
- CodeRabbit y las automatizaciones GitHub de Hermes no forman parte de ZAUR. `engine/.github/` se eliminó; toda la infraestructura GitHub se administra en `.github/` de la raíz. El workflow unificado ya está preparado, pero no se ha ejecutado en GitHub. Hermes aún contiene rutas y código de revisión/webhook, por lo que no se configurarán credenciales hasta bloquear y probar esas rutas en runtime.
- ZAUR Web será una interfaz administrativa solo local. Frontend, backend, gateway administrativo y Ollama escucharán únicamente en loopback o sockets Unix. No habrá acceso desde LAN/Internet, túneles, proxies inversos externos ni Tailscale. Las conexiones salientes de conectores autorizados no abren acceso al panel; los canales de mensajería tienen controles de identidad independientes.
- La seguridad se trabaja desde el inicio. La publicación y el uso de cuentas personales requieren además completar la Fase 9 del roadmap con pruebas de ejecución, pentest controlado, confinamiento efectivo, recuperación y al menos 72 horas de operación continua.

## Requisitos

| Entorno | Requisitos |
| --- | --- |
| macOS de desarrollo | Apple Silicon o Intel, Git, Python 3; Ollama opcional y ejecutándose en `127.0.0.1:11434` para inferencia real |
| Docker de desarrollo | Docker Engine/Desktop y Compose v2; Ubuntu 24.04 fijado, ARM64 o AMD64 |
| Linux nativo experimental | Ubuntu 24.04 o Linux Mint 22.3, systemd, AMD64 o ARM64; requiere privilegios para instalar servicios |

En este árbol se ejecutaron 137/137 pruebas raíz y 166/166 pruebas en siete módulos modificados. El runner Hermes completo agotó previamente 900 s; su fixture defectuoso ya se corrigió sin debilitar el guard y su módulo canónico pasó 18/18. La repetición del subconjunto CI está en curso. No se repitió inferencia por ZAUR: la evidencia histórica de una conversación previa no valida este árbol. Fase 1C permanece parcial por falta de ciclo de vida confinado, tool calling/memoria/esquemas dinámicos y recuperación real. Fase 1A permanece parcial por avisos de dependencias, licencias, SBOM de distribución y CI hosted. El estado detallado, modalidades y exit codes están en [testing-and-ci.md](docs/testing-and-ci.md).

## Uso en Docker

El Dockerfile instala Hermes en `hermes-builder`; la imagen final copia el runtime y sus artefactos fijados, no el árbol fuente ni las interfaces excluidas. Build y smoke ARM64 actuales pasaron; un contenedor de inspección con red desactivada confirmó que Photon y WhatsApp bridge no están en la imagen. Se necesita acceso a paquetes fijados; no se clona Hermes upstream. Es prueba Docker Desktop de desarrollo, no valida Linux nativo, inferencia real ni aislamiento del sistema operativo del host.

```bash
./zaur dev up mock       # proxy de inferencia simulado; no ejecuta un modelo
./zaur dev smoke         # consulta de prueba contra el simulador
./zaur dev chat          # denegado por locked-v1; todavía no hay interfaz de chat ZAUR
./zaur dev status
./zaur dev logs
./zaur dev stop          # detiene los contenedores
./zaur dev down          # elimina contenedores/red; conserva volúmenes
./zaur dev rebuild       # reconstruye las imágenes
./zaur dev audit-tools   # muestra herramientas efectivas de Hermes
```

La Fase 1C está en curso. Esta revisión no ejecutó conversación a través de ZAUR. La configuración local de Ollama previamente verificada usa `qwen3.5:4b`, cloud desactivado y listener loopback; el smoke Compose usa un relay mock. No abras el bind a la LAN para conectar Docker con Ollama.

## Instalación nativa

En macOS, primero se puede validar la detección sin modificar el sistema:

```bash
./install.sh --dry-run
```

La instalación experimental guarda el código y los datos en `~/Library/Application Support/ZAUR`. En una extracción limpia de `git archive HEAD`, el instalador consumió `engine/`, pasó la verificación del payload y no clonó Hermes; dependencias y bootstraps fijados sí se descargaron. El checkout vivo tiene symlinks ignorados en `engine/.venv`, por los que la instalación desde ese checkout falla cerradamente; no se borraron. No se instalaron modelos ni se conectaron cuentas:

```bash
./install.sh
ZAUR_MODEL_NAME=qwen3.5:4b ./zaur macos ollama-check
ZAUR_MODEL_NAME=qwen3.5:4b ./zaur macos health
ZAUR_MODEL_NAME=qwen3.5:4b ./zaur macos chat --prompt 'Responde exactamente ZAUR_LOCAL_OK.'
./zaur macos logs
./zaur macos status
```

`health` y `chat` se conectan a un gateway ya confinado y no lo arrancan. `start` y `restart` devuelven exit 65, y `--enable-launchd` exit 17, porque todavía no existe un confinador macOS persistente probado. Para la prueba temporal ejecutada, el gateway se lanzó bajo un perfil Seatbelt sintético descrito en [testing-and-ci.md](docs/testing-and-ci.md). No uses el arranque Hermes sin confinamiento con contenido personal hostil. El stop/status heredado de LaunchAgent no habilita ni arranca el gateway.

En Ubuntu/Mint, el instalador nativo configura un usuario de servicio, permisos, Ollama en loopback y systemd. No lo ejecutes sobre este Mac:

```bash
./install.sh --dry-run
./install.sh
zaur native status
```

El confinamiento del servicio debe validarse en una máquina Linux antes de conectar cuentas. El instalador conserva los datos al desinstalar; la purga requiere confirmación adicional.

## Copias, restauración y eliminación

En Docker, las copias se cifran con `age` y se guardan bajo `.zaur/backups/`. El archivo de claves/contraseñas no se incluye en el repositorio.

```bash
./zaur dev backup
./zaur dev restore NOMBRE_DEL_BACKUP.tar.gz.age
./zaur dev down          # conserva volúmenes
./zaur dev purge         # pregunta DELETE ZAUR DATA; borra volúmenes
```

En Linux nativo:

```bash
sudo zaur native backup
sudo zaur native restore /var/lib/zaur/backups/NOMBRE.tar.gz.age
sudo zaur native update
sudo zaur native uninstall
```

La restauración reemplaza estado/configuración/credenciales tras crear antes una copia de seguridad cifrada y pedir confirmación. La opción de purga durante desinstalación requiere una segunda confirmación.

## Arquitectura

- [Arquitectura actual y límites](docs/architecture.md)
- [Evaluación de Hermes y fuentes oficiales](docs/research/hermes.md)
- [Auditoría del árbol Hermes local, dependencias, interfaces y rutas de ejecución](docs/research/hermes-local-audit.md)
- [Mapa funcional y brechas de ZAUR](docs/research/feature-map.md)
- [Proyectos externos candidatos](docs/research/candidate-projects.md)
- [Decisiones de arquitectura](docs/adr/README.md)
- [Riesgos y bloqueos](docs/risk-register.md)
- [Roadmap y aceptación](docs/roadmap.md)
- [Pruebas, CI y resultados de esta sesión](docs/testing-and-ci.md)
- [Auditoría y consolidación de GitHub Actions](docs/research/github-actions-audit.md)
- [Línea base previa a la poda CI de Hermes](docs/research/hermes-vendor-baseline.md)
- [Avisos de terceros](THIRD_PARTY_NOTICES.md)
- [Skills locales y descubrimiento de Codex](docs/skills.md)
- Skills de trabajo: `.agents/skills/` (ubicación de Codex respetada; los archivos trasladados por el usuario se conservan).
- [Identidad visual, paleta y uso de los iconos](assets/brand/README.md)

## Licencia

ZAUR conserva su licencia MIT para el código propio. Hermes está incorporado en `engine/`; su correspondencia de archivos con los objetos Git oficiales se verificó en copia limpia, pero el tag/commit no tienen firma verificable. Los avisos anidados se conservan; licencias de algunos assets/dependencias y el SBOM del artefacto distribuible siguen pendientes. Consulta [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), la [auditoría local](docs/research/hermes-local-audit.md) y el [ADR 0007](docs/adr/0007-vendor-hermes-source.md). ZAUR es independiente y no es un producto oficial de Nous Research.
