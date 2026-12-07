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
| `python3.15 -m unittest discover -s tests -v` | **71/71 OK** | Suite raíz ZAUR; no sustituye el runner Hermes ni Docker |
| Subset Hermes de regresiones locked/MCP/cron/sesiones/WebSocket/plugins | **133 passed, 40 warnings** en pytest 9.1.1 | Ejecutado con dependencias en `/tmp/zaur-pytest9`; un shim de teardown evita solo el `ps` de limpieza de procesos, que el sandbox deniega. Las aserciones y código de producción no se modificaron para el shim |
| `tests/gateway/test_cron_fire_control.py` | Sandbox: bloqueadas por `socket.bind`; ejecución manual en el host: **5/5 OK** | La denegación del sandbox ocurrió antes de los casos; la repetición manual sí ejercitó el servidor cron |
| `PYTHONDONTWRITEBYTECODE=1 python3 tests/test_hermes_runtime_payload.py` | **6/6** | Comprueba staging/manifiesto; no instala dependencias |
| `python3 -m unittest discover -s tests -p test_docker_runtime_layout.py -v` | **10/10** | Comprueba Dockerfile, preflight y limpieza del smoke; no construye imágenes |
| `python3 -m unittest discover -s tests -p test_hermes_install_wrapper.py -v` | **1/1** | Simula un fallo de instalación bajo un parent no escribible y comprueba que la limpieza deje reutilizable el directorio |
| `python3 scripts/config_audit.py config/hermes.yaml`; `python3 scripts/validate_github_policy.py`; Compose estático y `scripts/check_compose_resources.py` | Pasa | Validación declarativa; no ejecución de servicios |
| `bash -n` de scripts y `python3 -m py_compile` de scripts, WebSocket y regresiones; `git diff --check` | Pasa | Sintaxis/whitespace; no prueba confinamiento |
| Runner canónico Hermes (`engine/scripts/run_tests.sh`) | Falló antes de colección | El sandbox no dejó crear `/var/tmp/hermes-pytest-*`; el subset Hermes se ejecutó por separado |
| Build manual inicial `docker compose --profile tools build` | Construyó `zaur-backup` y `zaur-llm-gateway`; `hermes` falló porque no se copió `scripts/stage_hermes_payload.py` | El Dockerfile copió luego el script al builder y la regresión estructural lo cubre |
| Build manual tras corregir el `COPY` | Hermes llegó a instalar uv e intentó obtener Python 3.14; falló por permisos en `/home/zaur/.local/share/uv/python`. El trap tampoco podía eliminar `/opt/hermes-agent` desde UID 10001 | Ahora `hermes-builder` fija `UV_PYTHON_INSTALL_DIR=/tmp/zaur-uv-python`; el wrapper limpia el contenido y deja el directorio vacío para poder reintentar. Estas dos correcciones aún no tienen build real |
| Build posterior a ambos fixes | **Pendiente** | Un intento de Codex anterior a la segunda corrección fue denegado al abrir `~/.docker/run/docker.sock`; no se ha repetido desde entonces |
| `ZAUR_COMPOSE_START=true scripts/compose-smoke.sh` | **Pendiente post-fix** | El intento previo de smoke se detuvo en preflight por el socket, sin `up`, lectura de logs ni cambios de recursos. Los builds manuales fallidos saltaron el smoke |
| `python3 scripts/verify_hermes_vendor.py` sobre checkout vivo | Detectó 13.522 archivos ignorados de entorno | No se borraron venvs ni cachés. El verificador oficial se ejecutó en una copia temporal limpia y pasó contra GitHub: 28.327 archivos upstream, 57 deltas (9 adiciones), 44 CRLF normalizados, 28.336 archivos y 277.048.110 bytes verificados |
| Inferencia Ollama real con `qwen3.5:4b` | Prompt sintético respondió el marcador esperado con `OLLAMA_NO_CLOUD=1` | No se descargó ningún modelo. Fue una llamada directa a Ollama, no Hermes→Ollama ni una medición de rendimiento |
| Hermes CLI en entorno aislado | Python 3.14.2 y 105 paquetes fijados instalados en `/tmp/zaur-hermes-runtime`; `hermes --version` y comandos de listado arrancan | `--version` devuelve `vunknown` porque no hay stamp instalado del launcher; el entorno es temporal y no altera `engine/.venv` |
| `hermes plugins list --plain --json` con `config/hermes.yaml` en un `HERMES_HOME` temporal | **56 plugins: 56 `not enabled`**; `hermes tools list --platform cli` muestra todos los toolsets desactivados | Lista CLI/estado de política; no constituye traza de imports, hooks, handlers o servidores MCP del gateway |
| `hermes gateway run -vv` con `HERMES_HOME` temporal | **Bloqueado antes del arranque** | `gateway control socket failed to start: Operation not permitted`; el proceso cerró su SQLite temporal y salió antes de verificar startup MCP/cron/plugin efectivo |

La medición actual, reproducida desde fuente limpia con los deltas declarados, contiene 11.588 archivos runtime y 97.874.220 bytes de código/contenido fuente. El árbol staged ocupa 99.557.527 bytes en 11.590 archivos físicos al incluir `zaur-runtime-payload.json` (1.683.078 bytes) y `.zaur-vendor.json` (229 bytes). Las suites `tests/` y `tests-js/` quedan en la fuente y se excluyen del payload. La línea base de fuente contiene 28.336 archivos y 277.048.110 bytes. Estas cifras no representan dependencias instaladas ni tamaño de imagen. El Dockerfile copia el runtime instalado, launcher y directorios generados requeridos; el build actual no pudo validarse sin acceso al daemon.

El subset Hermes que produjo 133 resultados se ejecutó desde `engine/` con dependencias aisladas en `/tmp/zaur-pytest9`. `zaur_test_no_psutil_cleanup` está en `/tmp/zaur_test_no_psutil_cleanup.py`; reemplaza solo la búsqueda de procesos `ps` del teardown, que el sandbox deniega.

```bash
env -u ZAUR_CONFIG_FILE -u ZAUR_DEFAULT_CONFIG_FILE \
  PYTEST_PLUGINS=zaur_test_no_psutil_cleanup \
  PYTHONPATH=/tmp/zaur-pytest9:/tmp \
  python -m pytest -q \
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
  tests/hermes_cli/test_zaur_plugin_policy.py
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

En la sesión del Mac del 6 de diciembre se documentaron Python 3.15.2, Black 24.8.0, Docker CLI 29.10.1, Compose 5.8.1, Ollama CLI 0.40.21 y uv 0.13.9; actionlint, ShellCheck, Ruff y `ty` no estaban disponibles entonces. Los smokes Docker de aquella sesión son históricos. En la revisión actual se ejecutó inferencia directa con `qwen3.5:4b` y `OLLAMA_NO_CLOUD=1`, pero no se pudo validar el relay del contenedor por el permiso del socket Docker. El Python disponible para esta ejecución tampoco sustituye Python 3.13, fijado por CI. La firma del commit upstream no está verificada. Consulta [hermes-vendor-baseline.md](research/hermes-vendor-baseline.md) para la línea base histórica.

## Validación pendiente

- Ejecutar el workflow en GitHub hosted y corregir incompatibilidades reales de Actions, toolchain, runners y permisos. Hasta entonces no declarar ningún check operativo ni obligatorio. La verificación oficial del árbol sí pasó en una copia limpia, pero no sustituye el workflow.
- Completar la auditoría dinámica de Hermes: schemas efectivos y módulos bundled realmente cargados, skills, canales, slash commands, RPC, hooks y rutas webhook; distinguir los estados CLI default-on de la importación/ejecución efectiva de plugins; añadir pruebas negativas para las entradas no permitidas.
- Instalar/ejecutar `actionlint`, ShellCheck, Ruff y `ty` en los runners; probar la suite completa en Python 3.13 nativo macOS ARM64 y Linux AMD64.
- Ejecutar el runner canónico Hermes y el conjunto completo de regresiones que usa el workflow en Python 3.13 compatible; el subset seleccionado pasó, pero el runner canónico no llegó a colección.
- Construir y ejecutar la matrix de contenedores para el Dockerfile multi-stage actualizado (AMD64 hosted y ARM64 bajo QEMU). Los smokes Docker Desktop ARM64/AMD64 son históricos y anteriores a este cambio; repetirlos en Linux real para validar el entorno de producción y la conectividad al Ollama del host.
- Ejecutar OSV-Scanner/licencias y generar el SBOM del artefacto exacto de distribución, incluidos dependencias de sistema y assets licenciados.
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
