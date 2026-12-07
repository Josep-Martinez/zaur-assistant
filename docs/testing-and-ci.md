# Pruebas, CI y estado de validación

**Revisión:** 7 de diciembre de 2026. Los resultados se separan por fecha y modalidad. Los resultados Docker y de runtime del 6 de diciembre son históricos; las pruebas raíz y regresiones Hermes indicadas abajo sí se ejecutaron después de los cambios actuales.

## CI centralizada

ZAUR mantiene una sola carpeta `.github/` en la raíz y un workflow de calidad. `engine/.github/` debe permanecer ausente; `tests/test_github_layout.py` y `scripts/validate_github_policy.py` imponen esta regla. No se copian automatizaciones de publicación, revisión de código ni servicios de Nous Research.

`.github/workflows/quality.yml` corre en pull request, push a `main` y ejecución manual. Usa runners hosted, `contents: read` por defecto, `persist-credentials: false`, concurrencia cancelable, límites de tiempo por job y acciones fijadas por SHA completo y versión revisada. No usa secretos, servicios de terceros de revisión, modelos externos ni runners personales.

| Check estable del job | Cobertura |
| --- | --- |
| `Policy and scripts` | Sintaxis YAML, política root-only y pins, Bash, ShellCheck, actionlint, auditoría de configuración, detector de secretos y Compose estático |
| `Native tests (Linux AMD64)` | Ruff, formato, ty, pruebas ZAUR, dry-run del instalador y regresiones runtime seleccionadas de Hermes |
| `Native tests (macOS ARM64)` | Las mismas comprobaciones Python y dry-run; runner Apple Silicon hosted; no valida Ollama Metal/M5 |
| `Dependencies and licenses` | OSV-Scanner fijado por digest: dependencias vulnerables conocidas e inventario de licencias |
| `Containers (linux/amd64)` | Build de las tres imágenes y smoke Compose en AMD64; usa un proyecto temporal aislado y compara límites configurados de CPU, RAM y PIDs con los valores efectivos de Docker |
| `Containers (linux/arm64)` | Build y smoke Compose ARM64 bajo QEMU en runner AMD64 con las mismas comprobaciones; no es una medición de rendimiento ARM64 nativo |

Estos nombres son los checks previstos para protección futura de `main`. No se modificó la configuración remota ni se ha observado una ejecución en GitHub; todavía no son resultados verdes. Linux Mint 22.3 XFCE y systemd requieren una máquina real aparte.

### Seguridad y alcance

- `pull_request` no recibe secretos del repositorio; no hay `pull_request_target`, `workflow_run`, permisos de escritura ni pasos de publicación.
- Acciones externas están fijadas a commits completos revisados y se validan con una allowlist en `scripts/validate_github_policy.py`. actionlint se descarga de release y se verifica con SHA-256; OSV-Scanner usa digest OCI.
- Dependabot actualiza Actions semanalmente en la raíz. Un cambio de pin requiere revisar release/commit, código y permisos, actualizar la allowlist y sus atribuciones.
- `scripts/check_secrets.py` es un detector local de patrones de alta confianza y archivos sensibles; distingue corpus de pruebas/documentación de Hermes porque contiene credenciales ficticias deliberadas. No es un scanner forense ni garantiza detectar todos los secretos históricos. No se incorporó Gitleaks v8.30.1 debido a la regresión de detección reportada; se volverá a evaluar con una versión y corpus de regresión verificados.
- OSV-Scanner consulta OSV.dev y deps.dev con metadatos de paquetes; no envía el código fuente. Su resumen de licencias es un inventario, no una aprobación legal ni SBOM completo del artefacto. Se generaron cinco inventarios SPDX 2.3 desde locks; su alcance y licencias desconocidas están documentados en [`research/sbom/README.md`](research/sbom/README.md).
- Los canales salientes autorizados a servicios externos no se habilitan desde CI. Ninguna prueba usa cuentas personales, contenido real, Ollama del host ni modelos.

## Validación de esta revisión (7 de diciembre)

| Comando/área | Resultado | Límite |
| --- | --- | --- |
| `python3.15 -m unittest discover -s tests -v` | **71/71 OK** en esta ejecución | Suite raíz ZAUR; no sustituye runner Hermes ni Docker |
| `engine/scripts/run_tests.sh -j 4` con 12 regresiones de locked/MCP/cron/sesiones/WebSocket/plugins | **138 passed, 0 failed** | Runner canónico, pytest aislado con locks Hermes; incluye sobres JSON-RPC no válidos y registro efectivo de plugins/providers en fixtures sintéticas |
| `engine/scripts/run_tests.sh -j 4 tests/hermes_cli/test_relay_shared_metrics_runtime.py tests/hermes_cli/test_shared_metrics_update_stop_reasons.py tests/hermes_cli/test_shared_metrics_desktop.py` | **116 passed, 0 failed** | Comprueba consentimiento, migración de configuración, colección y export de telemetría con stores y sinks de prueba; no envía datos fuera |
| `PYTHONDONTWRITEBYTECODE=1 python3 tests/test_hermes_runtime_payload.py` | **6/6** | Comprueba staging/manifiesto; no instala dependencias |
| `python3 -m unittest discover -s tests -p test_docker_runtime_layout.py -v` | **10/10** | Comprueba Dockerfile, preflight y limpieza del smoke; no construye imágenes |
| `python3 -m unittest discover -s tests -p test_hermes_install_wrapper.py -v` | **1/1** | Simula un fallo de instalación bajo un parent no escribible y comprueba que la limpieza deje reutilizable el directorio |
| `python3 scripts/config_audit.py config/hermes.yaml`; `python3 scripts/validate_github_policy.py`; Compose estático y `scripts/check_compose_resources.py` | Pasa | Validación declarativa; no ejecución de servicios |
| `bash -n` de scripts y `python3 -m py_compile` de scripts, WebSocket y regresiones; `git diff --check` | Pasa | Sintaxis/whitespace; no prueba confinamiento |
| `BUILDX_CONFIG=/tmp/zaur-phase-1b-buildx-config docker compose --env-file versions.env -f compose.yaml --profile tools build` | **Exit 0**; creó `zaur-hermes:dev`, `zaur-llm-gateway:dev`, `zaur-backup:dev`, todas `linux/arm64` | Build ARM64 en Docker Desktop Apple Silicon; no es build AMD64 ni Linux nativo |
| Primeros builds manuales informados antes de esta ejecución | Falló primero `COPY scripts/stage_hermes_payload.py`; tras copiarlo, uv intentó escribir en `/home/zaur/.local/share/uv/python` y falló por permisos | Se copió el script al stage `hermes-builder`, se fijó destino escribible para uv y se corrigió cleanup del wrapper; el build final de arriba valida esas correcciones junto con la ruta persistente final |
| Build anterior tras mover el Python bootstrap | Falló el primer smoke: el Python PM seleccionado enlazaba a `/tmp/zaur-uv-python`, ausente en la imagen final | Se movió `UV_PYTHON_INSTALL_DIR` a `/var/lib/zaur/hermes/tools/uv-bootstrap-python` y se añadió una regresión estructural; rebuild real posterior exit 0 |
| `ZAUR_COMPOSE_START=true scripts/compose-smoke.sh` | **Exit 0** en la repetición final; health, usuario 10001, rootfs ro, `cap_drop: ALL`, límites, namespace de red, red interna, puertos/mounts, artefactos, relay y persistencia pasaron | La primera repetición tras el rebuild reveló que el CLI clásico se deniega por `locked-v1`. El smoke ahora comprueba esa denegación y prueba el relay mock con un POST sintético directo. Todos los recursos únicos del smoke se retiraron al final |
| `python3 scripts/verify_hermes_vendor.py` sobre checkout vivo | Detectó 13.522 archivos ignorados de entorno | No se borraron venvs ni cachés. El verificador oficial se ejecutó en una copia temporal limpia y pasó contra GitHub: 28.327 archivos upstream, 57 deltas (9 adiciones), 44 CRLF normalizados, 28.336 archivos y 277.048.110 bytes verificados |
| `OLLAMA_NO_CLOUD=1 OLLAMA_NOHISTORY=1 ollama run qwen3.5:4b --think=false --hidethinking …` | Respondió `4`; exit 0 | Prompt aritmético sintético; inferencia directa, no Hermes→Ollama ni medición de rendimiento. Un `ollama list` posterior mostró 4,0 GB y modificación hace 12 días; no se registró inventario previo a la ejecución, así que no prueba por sí solo si hubo pull durante la prueba |
| Hermes CLI en entorno aislado (ejecución previa del 7 dic) | Python 3.14.2 y 105 paquetes fijados instalados en `/tmp/zaur-hermes-runtime`; `hermes --version` y comandos de listado arrancaron | `--version` devuelve `vunknown` sin stamp instalado del launcher. El sondeo posterior con un home vacío falló por `ruamel` ausente y no se usa como evidencia de la imagen |
| Auditoría dinámica del manager de plugins en `zaur-hermes:dev`, `docker run --network none --read-only` | **55 manifests descubiertos; 0 imports/inicializaciones por el `PluginManager`** | Runtime empaquetado con `plugins.enabled: []`; red desactivada, HOME sintético y rootfs de solo lectura. El primer intento falló por un comando de shell vacío; se repitió resolviendo la ruta de Python y pasó. El provider `custom` se carga por la ruta de proveedores como excepción local explícita |
| Resolución efectiva de schemas en `zaur-hermes:dev` | `cli_enabled=[]`, 22 toolsets denegados, **0 schemas expuestos** | `tools.schemas.get_tool_definitions()` sobre config efectiva del runtime, no solo el YAML ni listado CLI |
| Auditoría dinámica de proveedores en `zaur-hermes:dev` | `custom` presente; `openai=None`; config efectiva `qwen3.5:4b`, `http://127.0.0.1:11434/v1`, fallback vacío | La detección necesitó sembrar configuración sintética en `HERMES_HOME`; proceso aislado sin red. No prueba ausencia de egress de producción ni llamada a modelo desde Hermes |
| Gateway de imagen en Compose | Health healthy; el log de inicio indica que no hay adaptadores de mensajería; el smoke valida denegación de CLI clásico | No se configuraron canales, MCP servers, plugins ni credenciales; el smoke ejecuta el modo mock |
| Sondeo CLI suplementario con `HERMES_HOME` vacío | **No válido**: `ModuleNotFoundError: No module named 'ruamel'` | El launcher encontró un home sintético sin el store PM y cayó a Python base; las auditorías directas anteriores usaron la venv instalada de la imagen. Se conserva el error en `/tmp/zaur-phase-1b-final.log` |

El manifest dentro de la imagen aprobada contiene 11.594 archivos runtime; excluye Desktop/Electron, `apps/shared`, TUI, Web, Website, `tests/` y `tests-js/`. El builder informó 97.874.220 bytes en la medición de fuente limpia anterior; esa cifra no incluye dependencias instaladas ni representa tamaño de imagen. El build copia runtime, launcher, `tools/` e `installs/` requeridos, no el árbol de fuente Hermes.

Las suites Hermes se ejecutaron mediante el runner canónico con sus dependencias y políticas de aislamiento fijadas; no se sustituyeron asserts ni tests con shims.

```bash
env -u ZAUR_CONFIG_FILE -u ZAUR_DEFAULT_CONFIG_FILE \
  engine/scripts/run_tests.sh -j 4 \
  tests/gateway/test_zaur_locked_runtime_gates.py \
  tests/gateway/test_zaur_locked_session_policy.py \
  tests/gateway/test_zaur_locked_hooks.py \
  tests/gateway/test_api_server_jobs.py \
  tests/gateway/test_cron_fire_webhook.py \
  tests/gateway/test_cron_ticks_every_profile.py \
  tests/gateway/test_gateway_mcp_oauth_unattended.py \
  tests/gateway/test_multiplex_mcp_discovery_lease.py \
  tests/tools/mcp/test_mcp_reconcile_with_config.py \
  tests/tui_gateway/test_tui_gateway_ws.py \
  tests/hermes_cli/test_zaur_plugin_policy.py \
  tests/gateway/test_cron_fire_control.py
```

## Evidencia histórica (6 de diciembre; no valida los cambios de esta revisión)

| Comando/área | Resultado | Límite |
| --- | --- | --- |
| `python3 scripts/validate_github_policy.py` | Pasa | Validador ZAUR; no equivale a actionlint ni configuración remota |
| `python3 scripts/check_secrets.py` | Pasa | Detector propio con patrones limitados; no escanea historial Git |
| `python3 scripts/config_audit.py config/hermes.yaml` | Pasa | Valida configuración declarativa, no herramientas runtime |
| `python3 -m unittest discover -s tests -v` | Una ejecución anterior se documentó con 42 pruebas en macOS, Python 3.15.2; otra salida nativa posterior mostró 43 correctas. También se conserva la ejecución inicial del usuario: 39 pruebas con 1 error JSON | Son resultados de sesiones anteriores y no incluyen los cambios de esta revisión; la suite en el sandbox del 7 dic se registra arriba |
| Ruby `YAML.parse_file` para workflow, Dependabot y Compose | Pasa para `.github/workflows/quality.yml` y `.github/dependabot.yml` | Validación de sintaxis; actionlint no está instalado localmente |
| `black --check scripts tests` | Pasa tras formatear el código ZAUR | Black 24.8.0 es una comprobación compatible de estilo, no el Ruff Formatter usado por CI |
| `docker compose … config --quiet` base y overlay Ollama | Pasa | Render estático; Docker Desktop también respondió desde la terminal integrada de Antigravity |
| `docker compose … --profile tools config --format json` + `check_compose_resources.py` | Pasa | Comprueba límites finitos de CPU, RAM y PIDs en los tres servicios; el smoke compara límites de ejecución mediante Docker inspect |
| Tests de `test_compose_resource_check.py` y `test_hermes_provenance_inventory.py` | 5 pruebas de provenance pasan después del cambio; los tests de Compose pasaron en la ejecución previa | Fixtures para límites, Git blob SHA-1, atributos EOL, exclusiones y lock SBOM; no sustituyen Docker ni una consulta en red |
| SBOM SPDX Python, PNPM y npm | Generados | Inventarios de locks, no SBOM de instalación; licencias `NOASSERTION` según [`research/sbom/README.md`](research/sbom/README.md) |
| `python3 scripts/verify_hermes_vendor.py` | La ejecución histórica comparó 28.327 archivos con la línea base local. En esta revisión, la ejecución oficial en copia temporal limpia verificó 28.327 archivos upstream y 57 deltas ZAUR; 44 finales CRLF se normalizaron | La firma del commit no está verificada. La copia temporal excluyó los archivos locales ignorados del checkout, que siguen intactos |
| Hermes v0.23.6 en Compose temporal, modo mock | Pasa: servicio healthy, `hermes chat -q` devuelve `ZAUR_INFRA_MOCK_OK`, la sesión aparece con `hermes sessions list --all` y sigue tras recrear Hermes; logs del relay muestran ruta/estado sin contenido del prompt | AMD64 bajo emulación en macOS; mock, no Ollama/modelo real. Se desmontaron contenedores, red y volúmenes al terminar |
| Ollama macOS | Evidencia previa del 6 dic registró `qwen3.5:4b` y `qwen2.5:3b`; en esta revisión solo se usó `qwen3.5:4b` y devolvió el marcador sintético con `OLLAMA_NO_CLOUD=1` | Inferencia directa del modelo ya instalado; no se descargó otro modelo. No se midieron tokens/s, memoria ni latencia formal |
| Hermes/relay Compose en modo `ollama` | **Falla histórica (6 dic):** healthcheck del relay devuelve HTTP 503; Compose no inicia Hermes porque el contenedor no alcanza Ollama del host por `host.docker.internal:11434` cuando el servidor escucha solo en `127.0.0.1`. El stack temporal se retiró con sus volúmenes y red | En esta revisión no se pudo repetir el camino de contenedor porque el daemon Docker fue denegado. No se cambió el bind del Ollama del Mac; Hermes→Ollama sigue sin probarse |
| Compatibilidad `OLLAMA_NO_CLOUD` | El código fuente oficial fijado de Ollama `v0.40.21` incluye la lectura de `OLLAMA_NO_CLOUD`; el unit systemd de ZAUR fija `OLLAMA_NO_CLOUD=1` | Compatible según el código del pin; no se inspeccionó ni modificó el entorno del Ollama app de macOS. El unit no se instaló en Linux |
| `hermes tools list` en el runtime temporal | En la ejecución previa aparecieron habilitados `todo`, `memory`, `session_search`, `clarify`; deshabilitados `kanban`, `context_engine`, `connections`, `delegation`, `cronjob`, `computer_use` y el toolset de plugin A2A | Inventario histórico de toolsets CLI. No enumera schemas por sesión ni audita slash commands, RPC, hooks, adaptadores, plugins bundled o denegaciones. No se repitió en esta revisión |
| `hermes skills list` en el runtime temporal | En la ejecución previa: 0 skills hub-installed, builtin o local; 0 enabled y 0 disabled | No demuestra estado actual. La configuración nombra cinco skills upstream en `skills.disabled`; las skills Codex del repo no aparecen en el inventario Hermes |
| `hermes plugins list --plain --json` y gateway temporal | En la ejecución previa: 56 plugins bundled; el CLI marcó 53 `enabled` y 3 `not enabled` (`chronos`, `disk-cleanup`, `security-guidance`). El gateway mock registró `No messaging platforms enabled` | Evidencia histórica. En v0.23.6 algunas categorías bundled tienen comportamiento default-on aunque `plugins.enabled: []`; el listado CLI y el log de arranque no son traza de imports. La regresión de política de plugins pasó en esta revisión, pero el inventario real de módulos sigue pendiente |
| `ZAUR_COMPOSE_START=true ZAUR_COMPOSE_PLATFORM=linux/arm64 scripts/compose-smoke.sh` | Pasó en Docker Desktop ARM64 en una sesión previa | Smoke de desarrollo sobre macOS Apple Silicon; no es del Dockerfile actual ni valida Linux nativo |
| `ZAUR_COMPOSE_START=true ZAUR_COMPOSE_PLATFORM=linux/amd64 scripts/compose-smoke.sh` | Pasó en Docker Desktop AMD64 bajo emulación en una sesión previa | Smoke histórico; no es del Dockerfile actual y no sustituye runner AMD64 nativo ni CI hosted |
| `bash -n` sobre scripts ZAUR mantenidos | Pasa | Solo sintaxis; ShellCheck no está instalado localmente |
| `./install.sh --dry-run` | Pasa en macOS 27.2.1 ARM64 | No instala paquetes, Hermes ni servicios |
| `scripts/install-hermes.sh` durante build Docker y repetición temporal | Los builds ARM64/AMD64 y una repetición idempotente pasaron en una sesión previa | No prueba el Dockerfile multi-stage actual, instalación limpia, flujo completo de dependencias, launchers del host, actualización ni rollback |
| `git diff --check` | Pasa | Revisión de whitespace; no implica que el código compile |

En la sesión del Mac del 6 de diciembre se documentaron Python 3.15.2, Black 24.8.0, Docker CLI 29.10.1, Compose 5.8.1, Ollama CLI 0.40.21 y uv 0.13.9; actionlint, ShellCheck, Ruff y `ty` no estaban disponibles entonces. Esos datos y los smokes de esa sesión son históricos. En la validación del 7 de diciembre, el build y el smoke actuales pasaron en Docker Desktop ARM64; el smoke consultó directamente el relay mock desde el contenedor Hermes, pero no probó la conversación Hermes→Ollama. La inferencia directa de `qwen3.5:4b` con `OLLAMA_NO_CLOUD=1` respondió `4`. Una consulta read-only posterior de `ollama list` mostró el modelo con 4,0 GB y fecha de modificación de hace 12 días; el log no contiene una lista anterior a la inferencia, así que esa consulta es consistente con que ya estuviera instalado, pero no demuestra por sí sola el estado previo exacto. La suite raíz se ejecutó con Python 3.15.2 y las regresiones canónicas Hermes con Python 3.14.9; ninguna sustituye la suite completa en Python 3.13 fijada por CI. La firma del commit upstream no está verificada. Consulta [hermes-vendor-baseline.md](research/hermes-vendor-baseline.md) para la línea base histórica.

## Validación pendiente

- Ejecutar el workflow en GitHub hosted y corregir incompatibilidades reales de Actions, toolchain, runners y permisos. Hasta entonces no declarar ningún check operativo ni obligatorio. La verificación oficial del árbol sí pasó en una copia limpia, pero no sustituye el workflow.
- Completar auditoría dinámica para cualquier canal o conector antes de habilitarlo: skills, rutas webhook/Git, identidad de canal, RPC administrativas y hooks asociados. Para el perfil sin canales de esta fase ya se observó el manager real de plugins (0 imports/activaciones), cero schemas CLI, configuración efectiva de proveedor y la denegación CLI.
- Instalar/ejecutar `actionlint`, ShellCheck, Ruff y `ty` en los runners; probar la suite completa en Python 3.13 nativo macOS ARM64 y Linux AMD64.
- Ejecutar la suite completa en Python 3.13 nativo macOS ARM64 y Linux AMD64, y el workflow consolidado en GitHub hosted. Las regresiones canónicas seleccionadas pasaron en Python 3.14.9.
- Construir y ejecutar la matrix de contenedores para el Dockerfile multi-stage actualizado (AMD64 hosted y ARM64 bajo QEMU), además de Linux nativo. Este build y smoke fueron ARM64 Docker Desktop, no validan AMD64 nativo ni Linux de producción ni conectividad al Ollama del host.
- Ejecutar OSV-Scanner/licencias y generar el SBOM del artefacto exacto de distribución, incluidos dependencias de sistema y assets licenciados.
- Resolver licencias de fuentes y assets upstream antes de redistribuirlos; la decisión de no reutilizar la UI Hermes evita empaquetar el renderer Desktop/Webapp.
- Validar Linux Mint 22.3 XFCE real, systemd/AppArmor, actualización/rollback, backup/restauración cifrada, IPv4/IPv6 y conectividad Ollama de loopback.
- Cuando ZAUR Web exista, añadir pruebas de binding IPv4/IPv6, authn/authz, CSRF, XSS, SSRF, DNS rebinding, Host/Origin, procesos/páginas locales y accesibilidad negativa desde un segundo dispositivo. Los canales de mensajería requieren identidad y permisos independientes.
- Completar la Fase 9 de seguridad del roadmap antes de publicar o conectar cuentas personales; exige pruebas negativas ejecutadas, confinamiento efectivo, recuperación y 72 horas continuas. Escáneres automáticos y análisis estático por sí solos no la satisfacen.

## Comandos reproducibles

```bash
python3 scripts/validate_github_policy.py
python3 scripts/config_audit.py config/hermes.yaml
python3 scripts/check_secrets.py
python3 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 python3 tests/test_hermes_runtime_payload.py
python3 -m unittest discover -s tests -p test_docker_runtime_layout.py -v
python3 scripts/verify_hermes_vendor.py
find scripts packaging -type f -name '*.sh' -print0 | xargs -0 -n1 bash -n
docker compose --env-file versions.env -f compose.yaml config --quiet
docker compose --env-file versions.env -f compose.yaml -f compose.ollama.yaml config --quiet
docker compose --env-file versions.env -f compose.yaml --profile tools config --format json > /tmp/zaur-compose-config.json
python3 scripts/check_compose_resources.py --config /tmp/zaur-compose-config.json
python3 scripts/generate_python_lock_sbom.py
./install.sh --dry-run
git diff --check
```

## Convenciones

- Python: stdlib primero, tipos explícitos, fixtures sintéticas y temporales; no incluir credenciales, cuentas o modelos reales.
- Bash: `set -Eeuo pipefail`, comillas, argumentos validados; no `eval` ni texto no confiable como shell.
- Configuración Hermes: nombres y semántica se contrastan con el código local del pin; las decisiones estáticas se validan con herramientas efectivas y pruebas negativas al ejecutar Hermes.
- Los efectos requieren pruebas de identidad, objetivo, argumentos, autorización de servidor, idempotencia, fallo parcial y cancelación.
- Actualizar AGENTS, ADR, arquitectura, riesgos y roadmap al cambiar una decisión estable. Registrar comandos, salida y restricciones reales.
- Sin commit, push, merge, PR, configuración remota o publicación sin instrucción explícita.
