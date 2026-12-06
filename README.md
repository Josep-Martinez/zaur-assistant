<p align="center">
  <img src="assets/brand/github/avatar.png" alt="" width="112" height="112">
</p>

<h1 align="center">ZAUR</h1>

<p align="center"><strong>Asistente personal local y autohospedado</strong></p>

ZAUR es un asistente autohospedado en desarrollo, basado en Hermes Agent y diseñado para inferencia local. Esta versión prepara su configuración, instalación, servicios Linux, entorno Compose de pruebas y copias cifradas. No incluye conectores personales ni una aplicación web propia.

## Estado de esta versión

- Hermes Agent estable `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.
- El perfil no declara plugins de usuario ni servidores MCP y requiere aprobación nativa para writes de memoria y skills. Hermes puede cargar plugins bundled; la lista runtime aún debe comprobarse. El nombre inválido `messaging` fue retirado del conjunto de toolsets.
- El instalador upstream omite Chromium y CUA, pero instala el extra Python `all` por defecto. Ese footprint no se midió y sigue siendo un coste pendiente de evaluar.
- Ollama fijado en `v0.40.21` para instalaciones Linux; no se instala ni actualiza Ollama en macOS.
- Docker Compose ofrece una ruta simulada para probar el protocolo, sin modelo, y otra ruta opcional al Ollama local.
- El Webapp de Hermes está desactivado: su espacio de trabajo permite ejecutar comandos y acceder a archivos del usuario del proceso. ZAUR necesita una UI propia respaldada por permisos de servidor.
- El runtime macOS de usuario está preparado, pero no se ha instalado ni arrancado en este equipo.
- La estrategia aceptada es incluir Hermes como archivos normales en `engine/`, fijados al commit anterior. El código aún no se ha descargado: el shell de esta sesión no resuelve `github.com`; el instalador actual todavía depende del upstream y debe cambiarse antes de considerar la instalación autocontenida.

## Requisitos

| Entorno | Requisitos |
| --- | --- |
| macOS de desarrollo | Apple Silicon o Intel, Git, Python 3; Ollama opcional y ejecutándose en `127.0.0.1:11434` para inferencia real |
| Docker de desarrollo | Docker Engine/Desktop y Compose v2; Ubuntu 24.04 fijado, ARM64 o AMD64 |
| Linux nativo experimental | Ubuntu 24.04 o Linux Mint 22.3, systemd, AMD64 o ARM64; requiere privilegios para instalar servicios |

La compatibilidad real de Mint, systemd, Docker, ambos procesadores y el servidor Ollama sigue pendiente de pruebas en sus entornos correspondientes. Pasan 22 pruebas offline; cinco pruebas HTTP fallan antes de ejecutarse porque este sandbox prohíbe enlazar sockets loopback.

## Uso en Docker

Las imágenes se construyen desde cero y necesitan acceso a Internet para descargar el código y las dependencias fijadas de Hermes. En este equipo el daemon Docker no está accesible desde la sesión de desarrollo.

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
./zaur dev up ollama NOMBRE_DEL_MODELO
```

Compose no publica puertos. El relay interno solo permite las rutas OpenAI compatibles que necesita Hermes y dirige Ollama a `host.docker.internal:11434`. El acceso real desde Docker Desktop debe probarse; no se afirma aquí que haya funcionado.

## Instalación nativa

En macOS, primero se puede validar la detección sin modificar el sistema:

```bash
./install.sh --dry-run
```

La instalación experimental actual guarda el código y los datos en `~/Library/Application Support/ZAUR` y todavía utiliza el instalador upstream fijado. El diseño final consumirá el código vendorizado en `engine/` y no necesitará descargar Hermes. No usa `sudo`, instala paquetes globales, descarga modelos ni conecta cuentas. No se ha ejecutado en esta fase:

```bash
./install.sh
ZAUR_MODEL_NAME=NOMBRE_DE_MODELO_PREINSTALADO ./zaur macos chat
```

El registro en `launchd` es opcional y requiere indicar un modelo que ya esté instalado en Ollama: `ZAUR_MODEL_NAME=NOMBRE_DE_MODELO_PREINSTALADO ./install.sh --enable-launchd`. Eso inicia un gateway sin canales y sin Webapp; el proceso corre como el usuario macOS y **no es un límite de seguridad suficiente para contenido personal hostil**.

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
- [Mapa funcional y brechas de ZAUR](docs/research/feature-map.md)
- [Proyectos externos candidatos](docs/research/candidate-projects.md)
- [Decisiones de arquitectura](docs/adr/README.md)
- [Riesgos y bloqueos](docs/risk-register.md)
- [Roadmap y aceptación](docs/roadmap.md)
- [Pruebas, CI y resultados de esta sesión](docs/testing-and-ci.md)
- [Avisos de terceros](THIRD_PARTY_NOTICES.md)
- [Skills locales y descubrimiento de Codex](docs/skills.md)
- Skills de trabajo: `.agents/skills/` (ubicación de Codex respetada; los archivos trasladados por el usuario se conservan).
- [Identidad visual, paleta y uso de los iconos](assets/brand/README.md)

## Licencia

ZAUR conserva su licencia MIT para el código propio. Hermes se incorporará en `engine/` bajo su licencia y avisos originales; la importación y la revisión de licencias de cada componente siguen pendientes. Consulta [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) y el [ADR 0007](docs/adr/0007-vendor-hermes-source.md). ZAUR es independiente y no es un producto oficial de Nous Research.
