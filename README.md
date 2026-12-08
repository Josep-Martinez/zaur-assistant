<p align="center">
  <img src="assets/brand/github/avatar.png" alt="" width="112" height="112">
</p>

<h1 align="center">ZAUR</h1>

<p align="center"><strong>Asistente personal local y autohospedado</strong></p>

ZAUR es un asistente autohospedado en desarrollo, basado en Hermes Agent y diseñado para inferencia local. Esta versión prepara su configuración, instalación, servicios Linux, entorno Compose de pruebas y copias cifradas. No incluye conectores personales ni una aplicación web propia.

## Estado de esta versión

- Hermes Agent estable `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.
- La Fase 1B se completó para infraestructura de desarrollo el 7 de diciembre: su suite base fue 71/71, Hermes 138/138 y telemetría 116/116, con build/smoke ARM64. En el cierre previo se reportó suite raíz 113/113; el log ya no está disponible al reanudar, por lo que queda como resultado reportado, no como evidencia recuperable. El estado 1B no se reconstruyó. La imagen de 1B auditó `locked-v1`, 55 manifests con cero imports/inicializaciones y cero schemas CLI; es evidencia histórica de Docker, no auditoría runtime nativa actual.
- El staging de fuente limpia medido contiene 11.588 archivos seleccionados para runtime y 97.874.220 bytes de código/contenido fuente. El árbol staged ocupa 99.557.527 bytes en 11.590 archivos físicos al incluir `zaur-runtime-payload.json` (1.683.078 bytes) y `.zaur-vendor.json` (229 bytes). La verificación del árbol completo actual contiene 28.336 archivos y 277.050.746 bytes; el archivo `styles.css` de Desktop queda fuera del payload y los valores del staging no cambian. Estas cifras no representan dependencias instaladas ni tamaño de imagen. El manifiesto de la imagen runtime construida contiene 11.594 archivos. La fuente permanece en el repo; no se redujo el extra Python `all` ni se midió el tamaño de las dependencias instaladas o del disco ocupado.
- Ollama fijado en `v0.40.21` para instalaciones Linux; no se instala ni actualiza Ollama en macOS.
- El build real ARM64 creó `zaur-hermes:dev`, `zaur-llm-gateway:dev` y `zaur-backup:dev`; `ZAUR_COMPOSE_START=true scripts/compose-smoke.sh` pasó health, usuario 10001, rootfs de solo lectura, capacidades, límites, red interna, ausencia de puertos y mounts de host, relay mock y persistencia sintética. Se corrigió el destino del Python bootstrap de uv para conservar la generación PM en el volumen de runtime. En la Fase 1C (en curso) un cliente temporal completó inferencia real por Hermes→Ollama con el `qwen3.5:4b` preinstalado; no se descargó ningún modelo. Persisten bloqueos del launcher/confinamiento macOS, memoria/herramientas, respuesta de recuperación final y CI remoto.
- La Webapp actual de Hermes está desactivada. Se revisó el renderer de Desktop/Webapp y no se extrajo UI: sus componentes dependen del workspace compartido, del estado y API del Desktop y de bridges de host; no hay una frontera reutilizable revisada para ZAUR. El Dashboard legacy tampoco es una base adecuada. La futura web requiere un API allowlist propio en servidor.
- El gateway se ejecutó dentro de la imagen construida. En una inspección aislada, con red desactivada y rootfs de solo lectura, el proveedor efectivo fue `custom`, `openai` no se descubrió, el endpoint fue `127.0.0.1:11434`, el fallback quedó vacío y no se configuraron MCP ni toolsets CLI.
- Hermes está presente en `engine/` con un manifiesto de procedencia y un verificador. La verificación final de `git archive HEAD` sobre HEAD `3d724ab387a2d4b41cec21d3946ef7ce6c07b069` (tree `52857b8d2e3f6148724771aeff57b19a40f6e284`) cotejó el pin oficial mediante objetos Git: 28.327 archivos upstream, 74 exclusiones, 71 deltas ZAUR (9 adiciones, 62 modificaciones), 44 normalizaciones CRLF y 28.336 archivos / 277.050.746 bytes, sin diferencias de ruta, contenido o modo. El lock Nix figura en el delta verificado. La REST API de GitHub falló por rate limit; `git fetch` parcial confirmó árbol y blobs. La firma sigue sin verificarse (`error: no signature found`).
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

La ejecución previa reportó 113 pruebas raíz, 138 regresiones Hermes locked/MCP/cron/RPC, 116 de telemetría y 127 pruebas dirigidas de prompt/workspace (1 skip de plataforma); los logs originales ya no existen en `/tmp` y esos resultados no se repitieron. La conversación real Hermes→Ollama→`qwen3.5:4b` y sus mediciones proceden de una ejecución anterior; esta revisión no repitió inferencia porque el confinamiento nativo sigue insuficiente y el cliente usado entonces no coincide byte a byte con `scripts/zaur_live_chat.py` actual. La Fase 1C sigue parcial por lifecycle confinado, herramientas, memoria larga, esquemas, recuperación y auditoría runtime. La Fase 1A sigue parcial por licencias, SBOM instalado/imagen, firma no verificada y CI hosted; el rescan OSV posterior al lock Nix encontró 67 filas advisory/paquete (60 advisories canónicos: 2 críticas, 33 altas, 20 moderadas y 5 bajas); 10 filas corresponden al placeholder local y 57 quedan atribuibles (50 advisories: 2 críticas, 32 altas, 15 moderadas y 1 baja). No acredita instalación ni alcanzabilidad en runtime. Consulta [testing-and-ci.md](docs/testing-and-ci.md).

## Uso en Docker

El Dockerfile instala Hermes en `hermes-builder`; la imagen final copia el runtime y sus artefactos fijados, no el árbol fuente ni las interfaces excluidas. Se construyeron las tres imágenes ARM64 y el smoke Compose pasó tras corregir la ubicación del Python PM para volúmenes nuevos. Necesita acceso a los paquetes fijados; no clona Hermes upstream. El smoke es de desarrollo en Docker Desktop y no valida Linux nativo ni el aislamiento del sistema operativo.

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

La Fase 1C está en curso. Hermes ya completó conversación local en el host, pero el relay Ollama de Compose no se validó en esta ejecución y una prueba anterior devolvió HTTP 503. No abras el bind del servidor a LAN para sortearlo. La ejecución host anterior usó únicamente `qwen3.5:4b`, con `OLLAMA_NO_CLOUD=1` en el proceso servidor y fallback vacío; en esta revisión no se verificó cloud-off del servicio GUI actual ni se realizó inferencia.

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
