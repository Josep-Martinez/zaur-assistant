<p align="center">
  <img src="assets/brand/github/avatar.png" alt="" width="112" height="112">
</p>

<h1 align="center">ZAUR</h1>

<p align="center"><strong>Asistente personal local y autohospedado</strong></p>

ZAUR es un asistente autohospedado en desarrollo, basado en Hermes Agent y diseñado para inferencia local. Esta versión prepara configuración, instalación, servicios Linux, entorno Compose de pruebas y copias cifradas. No incluye conectores personales ni una aplicación web propia.

## Estado de esta versión

- Hermes Agent `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`; la comparación de contenido upstream pasa en snapshot limpio actual. La firma del tag no es verificable.
- HEAD inicial de la revalidación: `a7f0b61d9b1cc254997de841caf14997448f92da`, rama `Fase_1C-Inferencia_local_real`; los cambios de trabajo/evidencias se identifican en `.zaur/dev-evidence/20261209T-final-validation-post-cap/`.
- Fase 1B — Simplificación del motor completada para infraestructura de desarrollo. En este snapshot: suite raíz 238/238, regresiones Hermes dirigidas 113/113, bridge 35/35 y catálogo 14/14. El CI hosted `48131939372` se refiere a HEAD anterior `62a2bcd` y falló en Linux, ARM64 por mirror APT y dependencias/licencias. Este árbol no se publicó, por lo que GitHub Actions no se repitió.
- La imagen experimental macOS corrió como UID 10001, rootfs de solo lectura, red `none`, 4 GiB, 2 CPU, 128 PID, capacidades retiradas, sin puertos, socket Docker ni mounts personales. Se comprobó rechazo de egress y escritura bajo `/opt`; `/tmp` es tmpfs escribible y acotado.
- Fase 1C — Inferencia local real continúa parcial. `qwen3.5:4b` respondió en español e inglés mediante ZAUR Engine; una sesión sintética conservó contexto tras restart. Ollama reportó digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, `nvfp4`, runner MLX, GPU y contexto efectivo 4096. El relay valida la respuesta antes de emitirla, por lo que el stream se entrega buffered y no en tiempo real.
- El rescan OSV posterior a regenerar el SBOM PNPM produjo 12 ocurrencias en las fuentes (11 grupos únicos por paquete/versión/advisory: 5 altos, 5 moderados, 1 bajo). Diez son alertas del placeholder editable `hermes-agent==0.0.0`; la única alerta de tercero vigente es el advisory bajo de `minimatch@11.0.9`, duplicado entre lock y SBOM. La versión corregida indicada está bajo cuarentena. Quedan riesgos de dependencias y licencias; el inventario no aprueba la redistribución general.
- Fase 1A — Incorporación de Hermes sigue parcial por avisos, licencias, inventario de distribución y CI hosted. Fase 2 — Confinamiento y operación no iniciada.
- Hermes Desktop/Electron y Nix node-gyp innecesarios se quitaron; el renderer Webapp upstream se conserva para su evaluación futura. Ningún frontend Hermes ni asset de marca se reutiliza como interfaz ZAUR.
- ZAUR Web será exclusivamente local: sin LAN/Internet, túneles, proxies externos ni Tailscale. La auditoría integral y el periodo de validación de 72 horas siguen bloqueantes antes de producción/publicación.
- Evidencia, comandos y límites exactos en [testing-and-ci.md](docs/testing-and-ci.md); procedencia, riesgos y licencias en los documentos de investigación.

## Requisitos

| Entorno | Requisitos |
| --- | --- |
| macOS de desarrollo | Apple Silicon o Intel, Git, Python 3; Ollama opcional y ejecutándose en `127.0.0.1:11434` para inferencia real |
| Docker de desarrollo | Docker Engine/Desktop y Compose v2; Ubuntu 24.04 fijado, ARM64 o AMD64 |
| Linux nativo experimental | Ubuntu 24.04 o Linux Mint 22.3, systemd, AMD64 o ARM64; requiere privilegios para instalar servicios |

La validación actual ejecutó 138 pruebas raíz, 176 regresiones Hermes dirigidas (13 skips por plataforma) y 116 pruebas de telemetría. El subset CI amplio no se repitió hasta verde. El último run hosted `48131939372` se ejecutó en el HEAD comprometido; no hay una ejecución hosted que incluya la corrección local del fixture. La integración ZAUR→Ollama falla antes de iniciar Hermes, por lo que 1C sigue parcial. Fase 1A sigue parcial por advisories atribuibles, licencias, SBOM de distribución y CI hosted. Véase [testing-and-ci.md](docs/testing-and-ci.md).

## Uso en Docker

El Dockerfile instala Hermes en `hermes-builder`; la imagen final copia el runtime y sus artefactos fijados, no el árbol fuente ni las interfaces excluidas. Build y smoke de las tres imágenes pasaron en ARM64 y AMD64 emulado. El modo `mock` no ejecuta modelo; el intento con Ollama real falló en health 503 por loopback del host. Es prueba Docker Desktop de desarrollo, no Linux nativo, AMD64 físico ni aislamiento del host.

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

La Fase 1C está en curso. Ollama cloud-off/loopback y `qwen3.5:4b` están configurados, pero este árbol no completó la conversación por ZAUR. No abras el bind a la LAN para conectar Docker con Ollama.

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
