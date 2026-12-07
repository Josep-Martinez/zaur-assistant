<p align="center">
  <img src="assets/brand/github/avatar.png" alt="" width="112" height="112">
</p>

<h1 align="center">ZAUR</h1>

<p align="center"><strong>Asistente personal local y autohospedado</strong></p>

ZAUR es un asistente autohospedado en desarrollo, basado en Hermes Agent y diseñado para inferencia local. Esta versión prepara su configuración, instalación, servicios Linux, entorno Compose de pruebas y copias cifradas. No incluye conectores personales ni una aplicación web propia.

## Estado de esta versión

- Hermes Agent estable `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.
- La Fase 1B se completó para el alcance de infraestructura de desarrollo el 7 de diciembre. El runner canónico Hermes pasó 138 regresiones de gates y RPC y 116 pruebas de telemetría; la suite raíz pasó 71/71. El gateway arrancó en Compose con `locked-v1`; el CLI clásico se denegó, el `PluginManager` descubrió 55 manifests sin importar ni inicializar plugins generales y la resolución efectiva produjo cero schemas CLI. El subsistema de proveedores cargó solo la excepción local `custom`.
- El staging de fuente limpia medido contiene 11.588 archivos seleccionados para runtime y 97.874.220 bytes de código/contenido fuente. El árbol staged ocupa 99.557.527 bytes en 11.590 archivos físicos al incluir `zaur-runtime-payload.json` (1.683.078 bytes) y `.zaur-vendor.json` (229 bytes). La verificación del árbol completo actual contiene 28.336 archivos y 277.048.108 bytes; el archivo `styles.css` de Desktop queda fuera del payload y los valores del staging no cambian. Estas cifras no representan dependencias instaladas ni tamaño de imagen. El manifiesto de la imagen runtime construida contiene 11.594 archivos. La fuente permanece en el repo; no se redujo el extra Python `all` ni se midió el tamaño de las dependencias instaladas o del disco ocupado.
- Ollama fijado en `v0.40.21` para instalaciones Linux; no se instala ni actualiza Ollama en macOS.
- El build real ARM64 creó `zaur-hermes:dev`, `zaur-llm-gateway:dev` y `zaur-backup:dev`; `ZAUR_COMPOSE_START=true scripts/compose-smoke.sh` pasó health, usuario 10001, rootfs de solo lectura, capacidades, límites, red interna, ausencia de puertos y mounts de host, relay mock y persistencia sintética. Se corrigió el destino del Python bootstrap de uv para conservar la generación PM en el volumen de runtime. En la Fase 1C (en curso) un cliente temporal completó inferencia real por Hermes→Ollama con el `qwen3.5:4b` preinstalado; no se descargó ningún modelo. Persisten bloqueos del launcher/confinamiento macOS, memoria/herramientas, respuesta de recuperación final y CI remoto.
- La Webapp actual de Hermes está desactivada. Se revisó el renderer de Desktop/Webapp y no se extrajo UI: sus componentes dependen del workspace compartido, del estado y API del Desktop y de bridges de host; no hay una frontera reutilizable revisada para ZAUR. El Dashboard legacy tampoco es una base adecuada. La futura web requiere un API allowlist propio en servidor.
- El gateway se ejecutó dentro de la imagen construida. En una inspección aislada, con red desactivada y rootfs de solo lectura, el proveedor efectivo fue `custom`, `openai` no se descubrió, el endpoint fue `127.0.0.1:11434`, el fallback quedó vacío y no se configuraron MCP ni toolsets CLI.
- Hermes está presente en `engine/` con un manifiesto de procedencia y un verificador. El 7 de diciembre el verificador oficial pasó en una copia limpia temporal contra GitHub: 28.327 archivos upstream, 58 deltas ZAUR (9 adiciones, 49 modificaciones), 44 finales CRLF normalizados y 28.336 archivos / 277.048.108 bytes verificados. El checkout vivo contiene archivos ignorados de entorno que impiden usarlo directamente como staging/verificación limpia; no se borraron. Esto tampoco verifica la autoría criptográfica del commit, que GitHub marca como no verificada.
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

En la ejecución del 7 de diciembre pasaron 115 pruebas raíz, 30 pruebas del cliente ZAUR, 138 regresiones Hermes canónicas y 116 de telemetría. La Fase 1C está en curso: el flujo Engine→Ollama→Qwen respondió prompts sintéticos en español e inglés, mantuvo un transcript reanudable tras reiniciar y devolvió JSON; el runtime efectivo no expuso herramientas/MCP ni yolo. La instalación macOS fue experimental y `start`/`restart` se bloquean al no existir confinamiento persistente aprobado. Las mediciones 4096/8192 y límites están en el registro de pruebas. La Fase 1A queda parcial por licencias/assets, alertas de dependencias, SBOM exacto de distribución, firma no verificada, CI remoto y compatibilidad real AMD64; 1C conserva pendientes de herramientas/memoria, recuperación y confinamiento nativo. Consulta [testing-and-ci.md](docs/testing-and-ci.md).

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

La Fase 1C está en curso. Hermes ya completó conversación local en el host, pero el relay Ollama de Compose no se validó en esta ejecución y una prueba anterior devolvió HTTP 503. No abras el bind del servidor a LAN para sortearlo. La ruta host usó únicamente `qwen3.5:4b`, con `OLLAMA_NO_CLOUD=1` en el proceso del servidor Ollama y fallback vacío.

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
