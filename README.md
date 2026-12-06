<p align="center">
  <img src="assets/brand/github/avatar.png" alt="" width="112" height="112">
</p>

<h1 align="center">ZAUR</h1>

<p align="center"><strong>Asistente personal local y autohospedado</strong></p>

ZAUR es un asistente autohospedado en desarrollo, basado en Hermes Agent y diseñado para inferencia local. Esta versión prepara su configuración, instalación, servicios Linux, entorno Compose de pruebas y copias cifradas. No incluye conectores personales ni una aplicación web propia.

## Estado de esta versión

- Hermes Agent estable `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.
- El perfil activa el bloqueo `locked-v1`, no declara plugins de usuario ni servidores MCP y requiere aprobación nativa para writes de memoria y skills. La lista vacía de plugins por sí sola no prueba que Hermes no importe plugins bundled; las puertas server-side y sus pruebas se están cerrando en la Fase 1B.
- El instalador ZAUR ya está preparado para copiar el código local de `engine/` y ejecutar únicamente la etapa upstream de dependencias, sin clonar Hermes ni construir sus interfaces. Omite Chromium y CUA; el cierre Python `all` sigue instalado por compatibilidad y su footprint no se midió.
- Ollama fijado en `v0.40.21` para instalaciones Linux; no se instala ni actualiza Ollama en macOS.
- Docker Compose ofrece una ruta simulada para probar el protocolo, sin modelo, y otra ruta opcional al Ollama local.
- La Webapp actual de Hermes está desactivada. El renderer del Webapp de navegador de Desktop es candidato para reutilizar componentes visuales en ZAUR Web, pero hoy comparte terminal, acceso a archivos y un API RPC amplio. Su Dashboard legacy es otra aplicación y no es una base adecuada. La futura web requiere un API allowlist propio en servidor.
- El runtime macOS de usuario está preparado, pero no se ha instalado ni arrancado en este equipo.
- Hermes está presente en `engine/` con un manifiesto de procedencia y un verificador contra el árbol GitHub fijado. Los cinco archivos antes ignorados ya están rastreados. Las 44 diferencias iniciales eran exactamente archivos PowerShell con CRLF: al compararlos con el índice local, las 44 pasan tras normalizar EOL, sin diferencias de contenido restantes ni de modo. Se corrigió el verificador; falta repetir el cotejo automatizado contra GitHub porque esta sesión no tiene red. GitHub no verificó la firma del commit. La inspección y sus límites están documentados en la auditoría.
- No se instala Hermes en esta fase. Los cambios al instalador están escritos pero no ejecutados; la descarga de Hermes upstream se ha retirado. La preparación futura de dependencias todavía necesita acceso a los paquetes fijados.
- CodeRabbit y las automatizaciones GitHub de Hermes no forman parte de ZAUR. `engine/.github/` se eliminó; toda la infraestructura GitHub se administra en `.github/` de la raíz. El workflow unificado ya está preparado, pero no se ha ejecutado en GitHub. Hermes aún contiene rutas y código de revisión/webhook, por lo que no se configurarán credenciales hasta bloquear y probar esas rutas en runtime.
- ZAUR Web será una interfaz administrativa solo local. Frontend, backend, gateway administrativo y Ollama escucharán únicamente en loopback o sockets Unix. No habrá acceso desde LAN/Internet, túneles, proxies inversos externos ni Tailscale. Las conexiones salientes de conectores autorizados no abren acceso al panel; los canales de mensajería tienen controles de identidad independientes.
- La seguridad se trabaja desde el inicio. La publicación y el uso de cuentas personales requieren además completar la Fase 9 del roadmap con pruebas de ejecución, pentest controlado, confinamiento efectivo, recuperación y al menos 72 horas de operación continua.

## Requisitos

| Entorno | Requisitos |
| --- | --- |
| macOS de desarrollo | Apple Silicon o Intel, Git, Python 3; Ollama opcional y ejecutándose en `127.0.0.1:11434` para inferencia real |
| Docker de desarrollo | Docker Engine/Desktop y Compose v2; Ubuntu 24.04 fijado, ARM64 o AMD64 |
| Linux nativo experimental | Ubuntu 24.04 o Linux Mint 22.3, systemd, AMD64 o ARM64; requiere privilegios para instalar servicios |

La compatibilidad real de Mint, systemd, Docker, ambos procesadores y el servidor Ollama sigue pendiente. Política, configuración, secretos, YAML, Compose estático, sintaxis Bash y dry-run del instalador pasan. El usuario ejecutó la suite antes de la última corrección: 38 de 39 pruebas pasaron y falló el fixture del proxy Ollama, que ya se corrigió; hay que repetir las 41 pruebas actuales fuera de este sandbox porque aquí `socket.bind` está bloqueado. `actionlint`, ShellCheck, Ruff y `ty` no están instalados en esta sesión; el daemon Docker y Ollama tampoco son accesibles desde ella. El detalle está en [testing-and-ci.md](docs/testing-and-ci.md). Ningún workflow se ejecutó en GitHub.

## Uso en Docker

Las imágenes se construyen desde el código Hermes que ya está dentro de `engine/`. El build todavía necesita acceso a Internet para Ubuntu y para las dependencias fijadas del runtime; no clona Hermes upstream. En este equipo el daemon Docker no está accesible desde la sesión de desarrollo.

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

Compose no publica puertos. El relay escucha en loopback y Hermes comparte su namespace de red para usar ese endpoint. El relay solo permite las rutas OpenAI compatibles que necesita Hermes y dirige Ollama a `host.docker.internal:11434`. El acceso real desde Docker Desktop debe probarse; no se afirma aquí que haya funcionado.

## Instalación nativa

En macOS, primero se puede validar la detección sin modificar el sistema:

```bash
./install.sh --dry-run
```

La instalación experimental guarda el código y los datos en `~/Library/Application Support/ZAUR`. El instalador ya consume el código local de `engine/`; esta versión adaptada no se ha ejecutado. No necesita descargar el repositorio Hermes, aunque la preparación de Python y sus dependencias puede descargar paquetes fijados. No se ejecutó instalación en esta fase, no se instalaron dependencias en este Mac, no se descargaron modelos ni se conectaron cuentas:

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
