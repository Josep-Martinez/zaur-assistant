<p align="center">
  <img src="assets/brand/github/avatar.png" alt="" width="112" height="112">
</p>

<h1 align="center">ZAUR</h1>

<p align="center"><strong>Asistente personal local y autohospedado</strong></p>

ZAUR es un asistente autohospedado en desarrollo, basado en Hermes Agent y diseñado para inferencia local. Esta versión prepara su configuración, instalación, servicios Linux, entorno Compose de pruebas y copias cifradas. No incluye conectores personales ni una aplicación web propia.

## Estado de esta versión

- Hermes Agent estable `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.
- El perfil declara `locked-v1`, no configura plugins de usuario ni servidores MCP, y requiere aprobación nativa para writes de memoria y skills. Hay denegaciones deterministas preparadas en puntos de carga, CLI y gateway. Su regresión completa, la lista efectiva de herramientas/plugins y las solicitudes RPC directas siguen pendientes de ejecución en esta revisión; no equivale a aislamiento del proceso.
- El staging medido en esta revisión contiene 21.356 archivos y 184.749.775 bytes de contenido, frente a una línea base de fuente de 28.334 archivos y 276.996.670 bytes. Es una medición del payload de archivos, no del tamaño de una imagen o instalación. La fuente permanece en el repo; no se redujo el extra Python `all` ni se midió el tamaño de las dependencias instaladas o del disco ocupado.
- Ollama fijado en `v0.40.21` para instalaciones Linux; no se instala ni actualiza Ollama en macOS.
- En una sesión previa se probó el protocolo con el simulador y se obtuvo persistencia de sesión tras recrear el contenedor. Ollama local ya tenía `qwen3.5:4b`; una inferencia directa respondió un marcador sintético. Hermes todavía no completó una conversación integrada con Ollama: el relay Docker devolvió health 503 al no alcanzar el servicio del Mac en loopback.
- La Webapp actual de Hermes está desactivada. El renderer del Webapp de navegador de Desktop es candidato para reutilizar componentes visuales en ZAUR Web, pero hoy comparte terminal, acceso a archivos y un API RPC amplio. Su Dashboard legacy es otra aplicación y no es una base adecuada. La futura web requiere un API allowlist propio en servidor.
- El runtime macOS de usuario está preparado, pero no se ha instalado ni arrancado en este equipo.
- Hermes está presente en `engine/` con un manifiesto de procedencia y un verificador. En una ejecución previa del 6 de diciembre se cotejaron 28.327 archivos con la línea base local, normalizando 44 CRLF; no quedaron diferencias de contenido o modo. El 7 de diciembre el verificador no pudo llegar a GitHub por falta de DNS/red, así que los cambios locales de esta revisión no se han vuelto a cotejar. Esto tampoco verifica la autoría criptográfica del commit, que GitHub marca como no verificada.
- Hermes ya se instaló dentro de imágenes Docker en pruebas anteriores. En esta revisión no se construyó la nueva imagen ni se hizo una instalación limpia en el host. La descarga de Hermes upstream se ha retirado; la preparación de dependencias todavía necesita acceso a los paquetes fijados.
- CodeRabbit y las automatizaciones GitHub de Hermes no forman parte de ZAUR. `engine/.github/` se eliminó; toda la infraestructura GitHub se administra en `.github/` de la raíz. El workflow unificado ya está preparado, pero no se ha ejecutado en GitHub. Hermes aún contiene rutas y código de revisión/webhook, por lo que no se configurarán credenciales hasta bloquear y probar esas rutas en runtime.
- ZAUR Web será una interfaz administrativa solo local. Frontend, backend, gateway administrativo y Ollama escucharán únicamente en loopback o sockets Unix. No habrá acceso desde LAN/Internet, túneles, proxies inversos externos ni Tailscale. Las conexiones salientes de conectores autorizados no abren acceso al panel; los canales de mensajería tienen controles de identidad independientes.
- La seguridad se trabaja desde el inicio. La publicación y el uso de cuentas personales requieren además completar la Fase 9 del roadmap con pruebas de ejecución, pentest controlado, confinamiento efectivo, recuperación y al menos 72 horas de operación continua.

## Requisitos

| Entorno | Requisitos |
| --- | --- |
| macOS de desarrollo | Apple Silicon o Intel, Git, Python 3; Ollama opcional y ejecutándose en `127.0.0.1:11434` para inferencia real |
| Docker de desarrollo | Docker Engine/Desktop y Compose v2; Ubuntu 24.04 fijado, ARM64 o AMD64 |
| Linux nativo experimental | Ubuntu 24.04 o Linux Mint 22.3, systemd, AMD64 o ARM64; requiere privilegios para instalar servicios |

En esta revisión (7 de diciembre) pasaron la auditoría declarativa de configuración, 6 pruebas de payload, 2 pruebas estructurales del layout Docker, `bash -n scripts/compose-smoke.sh` y `git diff --check`. La suite raíz ejecutó 58 pruebas: 53 pasaron y 5 dieron error porque el sandbox denegó `socket.bind` antes de probar los gateways. El runner canónico Hermes no llegó a colección porque no pudo crear `/var/tmp/hermes-pytest-*`. Docker, Ollama y la verificación remota de Hermes no fueron accesibles desde este entorno. Los smokes Docker, la prueba directa de Ollama y las ejecuciones nativas de suites del 6 de diciembre son evidencia histórica y no validan estos cambios. Consulta [testing-and-ci.md](docs/testing-and-ci.md) para resultados y límites detallados. No se han conectado cuentas ni descargado modelos.

## Uso en Docker

El Dockerfile actual usa una etapa `hermes-builder` que recibe el código de `engine/` e instala Hermes; la imagen final copia el runtime instalado y su launcher, no el árbol fuente. La prueba estructural de ese layout pasó (2 pruebas), pero la imagen no se construyó en esta revisión porque el sandbox no permite acceder al socket Docker. El build necesita acceso a Internet para Ubuntu y las dependencias fijadas; no clona Hermes upstream. Los smokes descritos en la documentación se ejecutaron en una sesión previa de Docker Desktop y no validan este Dockerfile.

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
