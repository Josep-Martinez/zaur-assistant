<p align="center">
  <img src="assets/brand/github/avatar.png" alt="" width="112" height="112">
</p>

<h1 align="center">ZAUR</h1>

<p align="center"><strong>Asistente personal local y autohospedado</strong></p>

ZAUR es un asistente autohospedado en desarrollo, basado en Hermes Agent y diseñado para inferencia local. Esta versión prepara su configuración, instalación, servicios Linux, entorno Compose de pruebas y copias cifradas. No incluye conectores personales ni una aplicación web propia.

## Estado de esta versión

- Hermes Agent estable `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.
- El perfil declara `locked-v1`, no configura plugins de usuario ni servidores MCP, y requiere aprobación nativa para writes de memoria y skills. Las regresiones seleccionadas de MCP, cron, sesiones, WebSocket JSON-RPC y política de plugins pasaron. En el runtime temporal, el CLI mostró 56 plugins `not enabled` y todos los toolsets de CLI desactivados; falta observar módulos efectivamente cargados por un gateway y probar aislamiento de proceso.
- El staging actual verificado contiene 11.588 archivos runtime y 97.874.220 bytes de código/contenido fuente. El árbol staged ocupa 99.557.527 bytes en 11.590 archivos físicos al incluir `zaur-runtime-payload.json` (1.683.078 bytes) y `.zaur-vendor.json` (229 bytes). La fuente medida contiene 28.336 archivos y 277.048.110 bytes. Estas cifras no representan dependencias instaladas ni tamaño de imagen. La fuente permanece en el repo; no se redujo el extra Python `all` ni se midió el tamaño de las dependencias instaladas o del disco ocupado.
- Ollama fijado en `v0.40.21` para instalaciones Linux; no se instala ni actualiza Ollama en macOS.
- En una sesión previa se probó el protocolo con el simulador y se obtuvo persistencia de sesión tras recrear el contenedor. Ollama local ya tenía `qwen3.5:4b`; una inferencia directa respondió un marcador sintético. Hermes todavía no completó una conversación integrada con Ollama: el relay Docker devolvió health 503 al no alcanzar el servicio del Mac en loopback.
- La Webapp actual de Hermes está desactivada. Se revisó el renderer de Desktop/Webapp y no se extrajo UI: sus componentes dependen del workspace compartido, del estado y API del Desktop y de bridges de host; no hay una frontera reutilizable revisada para ZAUR. El Dashboard legacy tampoco es una base adecuada. La futura web requiere un API allowlist propio en servidor.
- No se instaló Hermes mediante el instalador ni el LaunchAgent de macOS. El CLI sí arrancó desde un entorno temporal aislado con Python 3.14.2; `gateway run` no pudo iniciar porque el entorno denegó su socket Unix de control.
- Hermes está presente en `engine/` con un manifiesto de procedencia y un verificador. El 7 de diciembre el verificador oficial pasó en una copia limpia temporal contra GitHub: 28.327 archivos upstream, 57 deltas ZAUR (9 adiciones), 44 finales CRLF normalizados y 28.336 archivos / 277.048.110 bytes verificados. El checkout vivo contiene archivos ignorados de entorno que impiden usarlo directamente como staging/verificación limpia; no se borraron. Esto tampoco verifica la autoría criptográfica del commit, que GitHub marca como no verificada.
- Hermes ya se instaló dentro de imágenes Docker en pruebas anteriores. En esta revisión, un build manual construyó `zaur-backup` y `zaur-llm-gateway`; `hermes` falló primero por un `COPY` ausente de `scripts/stage_hermes_payload.py`. Tras corregirlo, el build llegó a `uv python install` y falló por permisos en `/home/zaur/.local/share/uv/python`; la limpieza tampoco pudo eliminar `/opt/hermes-agent`. El Dockerfile ya fija `UV_PYTHON_INSTALL_DIR=/tmp/zaur-uv-python` solo en `hermes-builder`, y el wrapper vacía el árbol de Hermes antes de dejarlo vacío. Pasaron 10 pruebas de layout y 1 de limpieza; aún no se ha repetido el build tras ambos fixes ni hecho una instalación limpia en el host. La descarga de Hermes upstream se ha retirado; la preparación de dependencias todavía necesita acceso a los paquetes fijados.
- CodeRabbit y las automatizaciones GitHub de Hermes no forman parte de ZAUR. `engine/.github/` se eliminó; toda la infraestructura GitHub se administra en `.github/` de la raíz. El workflow unificado ya está preparado, pero no se ha ejecutado en GitHub. Hermes aún contiene rutas y código de revisión/webhook, por lo que no se configurarán credenciales hasta bloquear y probar esas rutas en runtime.
- ZAUR Web será una interfaz administrativa solo local. Frontend, backend, gateway administrativo y Ollama escucharán únicamente en loopback o sockets Unix. No habrá acceso desde LAN/Internet, túneles, proxies inversos externos ni Tailscale. Las conexiones salientes de conectores autorizados no abren acceso al panel; los canales de mensajería tienen controles de identidad independientes.
- La seguridad se trabaja desde el inicio. La publicación y el uso de cuentas personales requieren además completar la Fase 9 del roadmap con pruebas de ejecución, pentest controlado, confinamiento efectivo, recuperación y al menos 72 horas de operación continua.

## Requisitos

| Entorno | Requisitos |
| --- | --- |
| macOS de desarrollo | Apple Silicon o Intel, Git, Python 3; Ollama opcional y ejecutándose en `127.0.0.1:11434` para inferencia real |
| Docker de desarrollo | Docker Engine/Desktop y Compose v2; Ubuntu 24.04 fijado, ARM64 o AMD64 |
| Linux nativo experimental | Ubuntu 24.04 o Linux Mint 22.3, systemd, AMD64 o ARM64; requiere privilegios para instalar servicios |

En esta revisión (7 de diciembre) pasaron la auditoría de configuración, 6 pruebas de payload, 10 pruebas del layout/preflight Docker, 1 prueba de limpieza del wrapper, las verificaciones estáticas y la suite raíz (71/71). Un subset de regresión Hermes pasó 133 pruebas; las 5 pruebas de `cron_fire_control` pasaron en ejecución manual en el host. La verificación oficial de procedencia pasó en una copia limpia temporal. La inferencia local sintética con `qwen3.5:4b` respondió correctamente. El CLI Hermes se instaló en un entorno temporal, pero el gateway no pudo arrancar porque el sandbox denegó el socket Unix de control. En el primer build Docker manual se construyeron `zaur-backup` y `zaur-llm-gateway`; Hermes falló por no copiar `scripts/stage_hermes_payload.py`. Tras corregirlo, el build llegó a `uv python install` y falló por permisos en `/home/zaur/.local/share/uv/python`; el cleanup tampoco pudo eliminar `/opt/hermes-agent`. El Dockerfile ahora fija `UV_PYTHON_INSTALL_DIR=/tmp/zaur-uv-python` solo en `hermes-builder`, y el wrapper vacía el árbol de Hermes para permitir reintentos. Las regresiones pasan (layout 10/10 y cleanup 1/1), pero aún no se ha construido con ambos fixes ni ejecutado el smoke. Hermes→Ollama y el inventario de módulos cargados siguen sin probarse. Consulta [testing-and-ci.md](docs/testing-and-ci.md) para los comandos, resultados y límites. No se han conectado cuentas ni descargado modelos.

## Uso en Docker

El Dockerfile actual usa una etapa `hermes-builder` que recibe el código de `engine/` e instala Hermes; la imagen final copia el runtime instalado y su launcher, no el árbol fuente. Pasaron 10 pruebas de layout/preflight y 1 de limpieza del wrapper. El primer build manual construyó backup y relay, pero Hermes falló por un `COPY` ausente. Tras arreglarlo, un segundo build llegó a `uv python install` y falló por permisos en `/home/zaur/.local/share/uv/python`; la limpieza tampoco pudo eliminar `/opt/hermes-agent`. Ya se corrigió la ruta de instalación de uv para `hermes-builder` y el cleanup del wrapper, pero aún no se ha ejecutado un build con ambos arreglos ni un smoke. El build necesita acceso a Internet para Ubuntu y las dependencias fijadas; no clona Hermes upstream. Los smokes descritos en la documentación se ejecutaron en una sesión previa de Docker Desktop y no validan este Dockerfile.

```bash
./zaur dev up mock       # proxy de inferencia simulado; no ejecuta un modelo
./zaur dev smoke         # consulta de prueba contra el simulador
./zaur dev chat          # chat en terminal
./zaur dev status
./zaur dev logs
./zaur dev stop          # detiene los contenedores
./zaur dev down          # elimina contenedores/red; conserva volúmenes
./zaur dev rebuild       # reconstruye las imágenes
./zaur dev audit-tools   # muestra herramientas efectivas de Hermes
```

Para usar Ollama de macOS, inicia primero el servidor nativo y confirma que escucha solo en loopback. Comprueba que ya exista un modelo; ZAUR no descarga ninguno:

```bash
./zaur dev up ollama qwen3.5:4b
```

Compose no publica puertos. El relay escucha en loopback y Hermes comparte su namespace privado para usar ese endpoint. El relay solo permite rutas OpenAI compatibles predefinidas y dirige Ollama a `host.docker.internal:11434`. En el smoke previo el modo Ollama falló con HTTP 503 porque el servidor del Mac escuchaba en loopback; no abrir el bind a LAN para sortearlo.

## Instalación nativa

En macOS, primero se puede validar la detección sin modificar el sistema:

```bash
./install.sh --dry-run
```

La instalación experimental guarda el código y los datos en `~/Library/Application Support/ZAUR`. El instalador consume el árbol local y su staging filtrado; no se ha validado una instalación limpia nativa de macOS. No necesita descargar el repositorio Hermes, pero la preparación de Python y dependencias puede descargar paquetes fijados. No se instalaron modelos ni se conectaron cuentas:

```bash
./install.sh
ZAUR_MODEL_NAME=qwen3.5:4b ./zaur macos chat
```

El registro en `launchd` es opcional y requiere indicar un modelo que ya esté instalado en Ollama: `ZAUR_MODEL_NAME=qwen3.5:4b ./install.sh --enable-launchd`. ZAUR no descarga el modelo. Eso inicia un gateway sin canales y sin Webapp; el proceso corre como el usuario macOS y **no es un límite de seguridad suficiente para contenido personal hostil**.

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

ZAUR conserva su licencia MIT para el código propio. Hermes está incorporado en `engine/`; conserva su licencia raíz MIT y avisos anidados detectados. La identidad exacta del árbol, fonts y algunos assets aún requieren verificación antes de redistribuirlos. Consulta [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), la [auditoría local](docs/research/hermes-local-audit.md) y el [ADR 0007](docs/adr/0007-vendor-hermes-source.md). ZAUR es independiente y no es un producto oficial de Nous Research.
