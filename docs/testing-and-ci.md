# Pruebas, CI y estado de validación

**Revisión:** 8 de diciembre de 2026. Los resultados se separan por fecha y modalidad. El build/smoke Docker y la conversación local de 1C son evidencias de ejecuciones previas; en esta revisión no se inició runtime ni se ejecutó inferencia, debido a la falta de confinamiento nativo verificable.


## Verificación de cierre — 8 de diciembre de 2026

Identificación del código: branch `Fase_1C-Inferencia_local_real`, HEAD `c07ccd1ce80c1619f5f4276a9e22db9d8c86f131`, tree Git `1fb63f6d64f085fc4970045e2ebc863928b0ac67`; parent `59696e0528d5b6a46abdb2d2a66788c3d0c4db01`. El working tree conserva cambios staged/unstaged sin commit. Las pruebas siguientes se ejecutaron después de los cambios de código de esta revisión; el SHA-256 por archivo y el log de ejecución se guardan en `/tmp/zaur-phase1a1c-close-final-evidence.json`.

| Comando / comprobación | Resultado | Límite |
| --- | --- | --- |
| `python3 -m unittest discover -s tests -v` | 113/113, exit 0 (`/tmp/zaur-phase1a1c-close-root-final2.log`) | Suite ZAUR local; no es CI hosted. |
| `engine/scripts/run_tests.sh -j 1 tests/agent/test_compaction_prompt_rebuild.py tests/agent/test_coding_context.py tests/agent/test_system_prompt_restore.py tests/agent/test_prompt_builder.py` | 127 pasadas, 0 fallos, 1 skip de plataforma, exit 0 (`/tmp/zaur-phase1a1c-close-engine-prompt-final.log`) | Runner canónico; un fallo reproducido por alias `/var/tmp`/`/private/var/tmp` se corrigió canonicalizando la identidad del workspace. |
| Regresiones locked/MCP/cron/RPC/WebSocket/plugins, 12 archivos | 138/138, exit 0 (`/tmp/zaur-phase1a1c-close-hermes-final-current.log`) | Selección canónica; no es suite completa de Hermes. |
| Regresiones de telemetría, 3 archivos | 116/116, exit 0 (`/tmp/zaur-phase1a1c-close-telemetry-final-current.log`) | No realiza export externo. |
| `uv lock --upgrade-package filelock --upgrade-package semver`; `uv lock --check` | `filelock` 4.2.6→4.3.3 y `semver` 3.1.0→3.2.0; lock coherente, exit 0 (`/tmp/zaur-phase1a1c-close-uv-targeted-upgrade.log`, `...-uv-lock-check.log`) | Extras `trace-upload` y `vercel`, no `all`; se regeneró SBOM del lock. |
| OSV-Scanner 2.7.1 standalone ARM64, recursivo sobre locks/SBOM | Exit 1 por hallazgos; deduplicación por aliases y tupla (ID/ecosistema/paquete/versión): 74 tuplas, 63 IDs canónicos, 17 package@version; 10 tuplas del root `hermes-agent==0.0.0` no aplican por identidad, 64 atribuibles (53 IDs/16 package@version: 2 críticas, 39 altas, 21 moderadas, 2 bajas). JSON `/tmp/zaur-phase1a1c-close-osv-recursive-updated.json`; 63/63 IDs cotejados con `https://api.osv.dev/v1/vulns/{id}` en `/tmp/zaur-phase1a1c-close-osv-official-verification.json`; CSV en `research/osv-unique-findings-2026-12-08.csv`. | Sigue exit 1. Los hallazgos atribuibles están en locks/SBOM de build/frontend/Nix/bridge; no se inventarió la instalación o imagen actual. Dos críticos permanecen. Scanner v2.7.1 binario oficial SHA-256 `b22c02877a811c8f78956e8643efa554932b7378f590d13f8e97d4e9448a29f3`; se descargó a `TemporaryDirectory`, se comprobó contra `SHA256SUMS` upstream y no se usó Docker. |
| DCF OSV source + lock compilado | Cero hallazgos, ambos exit 0 (`/tmp/zaur-phase1a1c-close-osv-dcf-final-source.log`, `...-compiled-lock.log`) | Solo prueba esas dos dependencias/versiones. |
| `python3 scripts/validate_github_policy.py`; actionlint 1.7.12 | La política pasa en esta repetición. actionlint pasó usando un binario temporal verificado por SHA-256 `aba9ced2dee8d27fecca3dc7feb1a7f9a52caefa1eb46f3271ea66b6e0e6953f` (log `/tmp/zaur-phase1a1c-close-actionlint-final.log`); al repetir `actionlint .github/workflows/quality.yml` desde PATH local devolvió exit 127 porque no está instalado globalmente. | ShellCheck no está disponible en PATH local. GitHub Actions hosted no se ejecutó. |
| Correspondencia Hermes sobre archive limpio | HEAD `c07ccd1ce80c1619f5f4276a9e22db9d8c86f131`; commit `a6d60eda…`, tree `2ff79868…`; 28.327 upstream verificados, 74 exclusiones, 70 deltas (9/61), 44 EOL, 28.336 archivos, 277.050.806 bytes; cero faltantes/extra/mismatch inesperados. Resultado `/tmp/zaur-phase1a-vendor-final-result.json` y log `/tmp/zaur-phase1a-vendor-final.log`. | La REST API de GitHub devolvió literalmente `HTTP Error 403: rate limit exceeded`; el verificador usó metadata de commit/tree/blob obtenida con `git fetch --depth=1 --filter=blob:none` del commit oficial. La firma sigue sin verificar. |
| Build Compose, smoke de runtime, inferencia real | No se ejecutaron en esta revisión. | Los builds/smoke de 1B y la inferencia Qwen de 7 dic son evidencia histórica; no tienen tree hash de artefacto. El runtime macOS `start`/`restart` falla cerrado (65), `--enable-launchd` 17; no es seguro arrancar un gateway manual para probar inferencia. |

La prueba específica de escrituras de memoria terminó 67/67, exit 0 (`/tmp/zaur-phase1a1c-close-memory-final.log`). Un intento de ejecutar todos los directorios `tests/agent`, `approval`, `cron`, `gateway`, `persistence_sqlite`, `security` y `tools` descubriría ~35.715 tests y se interrumpió al 13,7 % para limitar recursos; el archivo `test_compaction_prompt_rebuild.py` tuvo tres fallos reproducibles. Tras corregir el alias de ruta, sus 9 tests y 127 pruebas dirigidas de prompt/workspace pasaron. No se presenta la ejecución amplia interrumpida como aprobada. El workflow alojado no se ejecutó; no se hizo push ni se cambió GitHub remoto.

| Ollama macOS, solo lectura antes del cierre | Ollama `0.40.21`; `qwen3.5:4b` digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, runner MLX, cuantización `nvfp4`, 3.973.305.013 bytes. También está instalado `qwen2.5:3b`, pero no se usó. `ollama ps` vacío; proceso servidor observado con `OLLAMA_NO_CLOUD=0`; `/api/tags` consultado por loopback. | El servidor activo no tenía desactivadas las capacidades cloud. El listener se observó en `127.0.0.1:11434`; no se inició inferencia ni se cambió configuración persistente. El cierre de Ollama se registra más abajo tras completarlo. |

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
- OSV-Scanner consulta OSV.dev y deps.dev con metadatos de paquetes; no envía el código fuente. Su resumen de licencias es un inventario, no una aprobación legal ni SBOM completo del artefacto. Se mantienen siete inventarios SPDX 2.3 desde locks; su alcance, alertas y licencias desconocidas están documentados en [`research/sbom/README.md`](research/sbom/README.md) y el [informe de dependencias](research/dependency-audit-2026-12-07.md).
- Los canales salientes autorizados a servicios externos no se habilitan desde CI. Ninguna prueba usa cuentas personales, contenido real, Ollama del host ni modelos.

## Build y regresiones de Fase 1B (7 de diciembre; ejecución histórica)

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
| `python3 scripts/verify_hermes_vendor.py` sobre checkout vivo | Detectó 13.522 archivos ignorados de entorno | No se borraron venvs ni cachés. Esa comprobación inicial quedó superada por el cotejo final del 8 dic: 28.327 archivos upstream, 70 deltas (9 adiciones/61 modificaciones), 44 CRLF normalizados, 28.336 archivos y 277.050.806 bytes; resultado `/tmp/zaur-phase1a-vendor-final-result.json` y log `/tmp/zaur-phase1a-vendor-final.log`. |
| `OLLAMA_NO_CLOUD=1 OLLAMA_NOHISTORY=1 ollama run qwen3.5:4b --think=false --hidethinking …` | Respondió `4`; exit 0 | Prompt aritmético sintético; inferencia directa, no Hermes→Ollama ni medición de rendimiento. Un `ollama list` posterior mostró 4,0 GB y modificación hace 12 días; no se registró inventario previo a la ejecución, así que no prueba por sí solo si hubo pull durante la prueba |
| Hermes CLI en entorno aislado (ejecución previa del 7 dic) | Python 3.14.2 y 105 paquetes fijados instalados en `/tmp/zaur-hermes-runtime`; `hermes --version` y comandos de listado arrancaron | `--version` devuelve `vunknown` sin stamp instalado del launcher. El sondeo posterior con un home vacío falló por `ruamel` ausente y no se usa como evidencia de la imagen |
| Auditoría dinámica del manager de plugins en `zaur-hermes:dev`, `docker run --network none --read-only` | **55 manifests descubiertos; 0 imports/inicializaciones por el `PluginManager`** | Runtime empaquetado con `plugins.enabled: []`; red desactivada, HOME sintético y rootfs de solo lectura. El primer intento falló por un comando de shell vacío; se repitió resolviendo la ruta de Python y pasó. El provider `custom` se carga por la ruta de proveedores como excepción local explícita |
| Resolución efectiva de schemas en `zaur-hermes:dev` | `cli_enabled=[]`, 22 toolsets denegados, **0 schemas expuestos** | `tools.schemas.get_tool_definitions()` sobre config efectiva del runtime, no solo el YAML ni listado CLI |
| Auditoría dinámica de proveedores en `zaur-hermes:dev` | `custom` presente; `openai=None`; config efectiva `qwen3.5:4b`, `http://127.0.0.1:11434/v1`, fallback vacío | La detección necesitó sembrar configuración sintética en `HERMES_HOME`; proceso aislado sin red. No prueba ausencia de egress de producción ni llamada a modelo desde Hermes |
| Gateway de imagen en Compose | Health healthy; el log de inicio indica que no hay adaptadores de mensajería; el smoke valida denegación de CLI clásico | No se configuraron canales, MCP servers, plugins ni credenciales; el smoke ejecuta el modo mock |
| Sondeo CLI suplementario con `HERMES_HOME` vacío | **No válido**: `ModuleNotFoundError: No module named 'ruamel'` | El launcher encontró un home sintético sin el store PM y cayó a Python base; las auditorías directas anteriores usaron la venv instalada de la imagen. Se conserva el error en `/tmp/zaur-phase-1b-final.log` |

El manifest dentro de la imagen aprobada contiene 11.594 archivos runtime; excluye Desktop/Electron, `apps/shared`, TUI, Web, Website, `tests/` y `tests-js/`. El builder informó 97.874.220 bytes en la medición de fuente limpia anterior; esa cifra no incluye dependencias instaladas ni representa tamaño de imagen. El build copia runtime, launcher, `tools/` e `installs/` requeridos, no el árbol de fuente Hermes.

## Inferencia y rendimiento de Fase 1C (7 de diciembre; ejecución histórica)

| Área | Comprobación ejecutada | Resultado y límite |
| --- | --- | --- |
| Ollama y modelo | Inventario `ollama list/show`, versión y proceso server; `ollama ps` mientras infería | Ollama `0.40.21`; solo se usó `qwen3.5:4b`, model ID `qwen3.5:4b`, digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, `nvfp4`, arquitectura `qwen3_5`, 4.539B parámetros, 3.973.305.013 bytes. El metadato máximo es 262.144 tokens; no equivale al contexto cargado. No se descargó modelo. |
| Instalación macOS | `./install.sh` desde una extracción limpia de `git archive HEAD` | Exit 0; verificó el payload filtrado de `engine/` y publicó launchers. No clonó Hermes ni construyó UI. Descargó bootstraps y dependencias fijadas; no es offline. La instalación desde el checkout vivo sale con código 4 al detectar symlinks locales ignorados de `engine/.venv`, preservados intactos. |
| Flujo real | `ZAUR_HOME=<instalación> ZAUR_MODEL_NAME=qwen3.5:4b scripts/macos/zaur health`; luego `scripts/macos/zaur chat --prompt 'Responde exactamente ZAUR_PHASE1C_FINAL_OK.' --metrics-json --timeout 120` | Ambos exit 0. Health observó Ollama, gateway, `model=qwen3.5:4b`, `provider=custom`, `fallback=none`, `tools=0`, `mcp=0`, `yolo=false`. El chat respondió `ZAUR_PHASE1C_FINAL_OK`; métricas finales: primera delta visible 3,9868 s, turno con consulta de estadísticas 4,3446 s, 90 tokens de salida, provider `custom`, fallback nulo. |
| Interacción, sesiones y persistencia | Conversación real de cuatro turnos en español/inglés; JSON sintético; dos sesiones aisladas; reinicio del gateway y `session.resume` | El modelo produjo `recorded`, el objeto sintético `{"animal":"violet marmot","code":"BIRCH-73"}` (con fences en una respuesta), `ZAUR_LOCAL_EN_OK` y JSON sin fences `{"status":"local"}`. La sesión con `PLUM-CEDAR-872` lo recuperó tras reiniciar el gateway; su historia independiente no incluyó el marcador de otra sesión. Un intento semántico distinto respondió que no recordaba el dato, por lo que memoria conversacional no es determinista. |
| Seguridad runtime | Evidencia de arranque/log del servidor, listeners, health RPC, `tools.show`, estadísticas de sesión, log del gateway y sondeo externo desde Seatbelt | El servidor de inferencia se arrancó con `OLLAMA_NO_CLOUD=1` y `OLLAMA_HOST=127.0.0.1:11434`; su log dijo `cloud disabled`. Listener IPv4 `127.0.0.1` y ningún listener IPv6. El chequeo `ollama-check` valida bind, versión y modelo mediante API, pero Ollama no expone el estado cloud por API y el chequeo no lee el entorno completo del proceso. Gateway ligado a loopback dinámico. Egress a IP literal externa denegado por Seatbelt (`EPERM`); no es un test desde segundo dispositivo ni una política de producción. MCP vacío, cero schemas, `yolo=false`; plugin allowlist vacía, descubrimiento MCP y cron apagados. No se probaron herramientas porque no hay ninguna autorizada. |
| Caída, cancelación y concurrencia | Se detuvo el listener Ollama, se envió un prompt y se probó timeout de 30 s; cancelación de prompt; 2 chats simultáneos con Ollama `NUM_PARALLEL=1`, cola 2 | La caída produjo solo reintentos contra la ruta local y no fallback; el cliente agotó sus 30 s y solicitó cancelación. El resultado terminal puede tardar después de cancelar, por lo que la respuesta final de disponibilidad legible y todos los ciclos de recuperación quedan pendientes. Dos solicitudes concurrentes devolvieron marcadores sintéticos distintos y completaron por cola. Restart/resume del gateway pasó. No se interrumpieron servicios externos al proyecto. |
| Pruebas adversas de cliente | Timeout, cancelación confirmada/no confirmada, sobre de eventos/replay, proveedor/modelo incorrecto, fallback, tools/MCP/yolo, prompt >20.000 caracteres y fallo RPC simulado | Cliente actualizado con límites finitos, buffer de replay acotado y fallos cerrados. Ver tests `tests.test_zaur_live_chat`; no simulan inferencia real. JSON inválido como objeto estructurado no aplica al transporte actual de texto y no hay validador de schema implementado. Contexto de modelo excesivo queda pendiente de prueba con error final controlado. |
| Aislamiento nativo experimental | Gateway corrido bajo `/usr/bin/sandbox-exec` con perfil temporal, `ulimit -t 7200 -u 1024 -n 256 -s 8192 -c 0 -f 1048576` y HOME/estado sintéticos | Socket externo fue denegado. No existió límite efectivo de RAM ni PIDs aislado de los procesos ya existentes; la regla de red permitió loopback general, no solo el puerto Ollama. Hermes registró `PermissionError` en el socket auxiliar de watchdog. Un venv no se considera sandbox. No usar con contenido personal hostil ni como confinamiento persistente. |
| Rendimiento | Tres turnos de prompt sintético por contexto, la primera ejecución con modelo descargado de memoria y dos calientes; capturas de proceso y `/api/ps` guardadas como JSONL en `/tmp/zaur-phase-1c-perf-{4096,8192}.jsonl` | En M5/24 GiB, runner MLX/Metal mostró `100% GPU` en `ollama ps`; no se tomó telemetría continua de GPU. Engine RSS máximo muestreado 359 MiB; runner RSS 3,58–3,64 GiB (memoria unificada; no equivale a uso exclusivo); Ollama server RSS 25–34 MiB. CPU peak muestreado: engine 11–21%, runner hasta 88%/118% (unidades tipo core de `ps`). El tiempo de arranque de gateway observado fue ~0,6 s; inicio de runner/carga fría ~0,9 s en logs. No hubo medición de idle aislado; no extrapolar a AMD64. |
| Comandos de administración | `ollama-check`, `health`, `chat`, `logs`, `start`, `restart`, `install --dry-run` | `health`, `chat`, `ollama-check`, `logs` funcionan con runtime adecuado. `install.sh --dry-run` exit 0; `start` y `restart` exit 65, `--enable-launchd` exit 17 para impedir ejecución Hermes no confinada. La orden estable de stop de un gateway experimental aún no está integrada. |
| Cierre | `ollama stop qwen3.5:4b`; `ollama ps`; Ctrl-C a sesiones controladas; `launchctl bootout` del job Ollama; `docker desktop stop`; salida normal de Docker Desktop y `SIGTERM` solo a PID verificados de sus helpers | `ollama stop` exit 0 y `ollama ps` vacío antes de parar el servidor; gateway/servidor controlados finalizaron exit 0. macOS relanzó Ollama una vez (`launch job demand`); el job `com.ollama.ollama` se deshabilitó temporalmente, se descargó el proceso y se restauró su estado original `enabled`. Tras 20 s no había proceso ni listener en 11434. `docker desktop stop` agotó 25 s (exit 124) con helpers aún vivos; `osascript` cerró el GUI y `SIGTERM` dirigido los terminó. El GUI indicó `false`, el daemon ya no respondía y no había contenedores activos al cierre del runtime; se conservaron imágenes y volúmenes. El log de cierre es `/tmp/zaur-phase1c-cleanup.log`. |

Las mediciones de duración y tasa vienen de sesiones Hermes separadas de un único turno: `first_delta_seconds` es primera salida visible, `turn_seconds` incluye una consulta posterior de estadísticas y `tokens_per_second`/`avg_latency_seconds` son agregados de estadísticas de sesión, no contadores crudos del tokenizador del servidor. El cliente ahora publica nombres que explicitan esas semánticas. `context_length=262144` proviene de metadatos de Hermes; el contexto activo verificado por `/api/ps` fue 4096 u 8192.

| Contexto activo Ollama | Repetición fría (wall / primera delta / tok/s sesión) | Repeticiones calientes | Mediana de wall/primera delta/tok/s |
| --- | --- | --- | --- |
| 4096 | 5,457 / 4,567 s / 16,27 | 3,164 y 2,169 s; 2,215 y 1,456 s; 24,60 y 25,51 tok/s | 3,164 s / 2,215 s / 24,60 |
| 8192 | 6,323 / 5,253 s / 15,33 | 3,972 y 3,988 s; 2,897 y 2,954 s; 20,49 y 20,75 tok/s | 3,988 s / 2,954 s / 20,49 |

Las respuestas tuvieron longitudes distintas y el conjunto es pequeño; usarlo como primera medida y no como benchmark comparativo. El primer turno de la conversación larga mostró 102,14 s hasta la primera delta visible, asociado a 2.619 tokens de salida, lo que demuestra variabilidad por razonamiento/longitud.

## Cierre parcial de criterios de Fase 1A (7 de diciembre)

| Área | Comprobación y resultado | Pendiente/límite |
| --- | --- | --- |
| Suite del árbol actual | `python3 -m unittest discover -s tests -v`: **115/115**, exit 0. `engine/scripts/run_tests.sh -j 4` con 12 regresiones: **138/138**, exit 0; suite de telemetría: **116/116**, exit 0. | No sustituye Linux nativo, macOS hosted ni AMD64 físico. |
| Política de CI | `python3 scripts/validate_github_policy.py`, layout root-only y `actionlint` 1.7.12: exit 0. Se corrigió el pin QEMU a SHA oficial v4.4.0 y se añadió la regresión del validador. | GitHub Actions hosted no se ejecutó; ShellCheck no está instalado localmente. |
| Licencia en CI | El paso anterior `--licenses /src` dio exit 128, `No package sources found`, porque no recorría los lockfiles anidados. El workflow se actualizó a `scan source --recursive --licenses='' /src` y `if: always()` para producir el inventario aunque falle el paso de vulnerabilidades; actionlint valida el YAML actual. | El comando combinado informa licencia y vulnerabilidades y devuelve exit 1 por los avisos; no es un gate de compatibilidad legal ni separa el resultado por runtime. |
| Escaneo OSV recursivo | `timeout 60 docker run --rm -v "$PWD:/src:ro" ghcr.io/google/osv-scanner:v2.7.1@sha256:a70ffffc2bfd33482953e5d6b64c6fcdb30239717a07b0f0d3ab2859ce3e4cde scan source --recursive --licenses='' /src`: exit 1; recorrió seis lockfiles principales y dos SBOM SPDX Python e informó 45 package versions afectados, 198 entradas advisory (7 críticas, 91 altas, 50 medias, 50 bajas). Resumen/licencias en `/tmp/zaur-phase1a-osv-licenses.log`. | Entradas duplicadas por lock/SBOM no son 198 vulnerabilidades únicas. Se identificaron avisos en PNPM/website/bridge y tres coincidencias del lock Python, dos no instaladas y una raíz editable inaplicable. Locks Nix y optional skills no tuvieron escaneo independiente. |
| SBOM actuales | Seis SPDX 2.3 de uv, pm-uv, PNPM, website, WhatsApp bridge y Photon sidecar; la nueva generación Photon tiene 107 registros, SHA del lock verificado y validación JSON. | Son inventarios de locks, con dependencias dev/opcionales y plataformas alternativas; no describen la instalación concreta ni el artefacto final. Lock Nix de `node-gyp` (366 entradas) aún sin SBOM incorporado. |
| Instalación limpia y runtime payload | `./install.sh` en una extracción limpia de `git archive HEAD` pasó en macOS ARM64, consumió el árbol `engine/` y no clonó Hermes/submódulos ni construyó UI. El payload verificado contenía 11.588 rutas. | Se descargaron bootstraps y dependencias fijadas; no es offline. Checkout vivo falla cerrado ante symlinks ignorados del `.venv`; no se borraron. No valida Linux/systemd/update/rollback ni confinamiento. |
| Correspondencia del vendor | Repetición final de `scripts/verify_hermes_vendor.py` en un archive Git temporal limpio: exit 0, 28.327 archivos upstream, 74 exclusiones, 70 deltas (9 nuevas/61 modificaciones), 44 EOL, 28.336 archivos y 277.050.806 bytes, cero diferencias no declaradas. | Tag/commit no llevan firma verificable (`git verify-tag`: `error: no signature found`). La comparación identifica contenido publicado, no autoría criptográfica. Resultado `/tmp/zaur-phase1a-vendor-final-result.json`; log `/tmp/zaur-phase1a-vendor-final.log`. |
| Licencias/activos | WOFF2 JetBrains Mono identificados por metadata OFL-1.1 y SHA por estilo; texto oficial añadido a `docs/licenses/`. Se resolvieron las cinco declaraciones npm anteriores; Photon mantiene dos SDK sin licencia raíz, eSpeak wrapper incluye biblioteca GPL sin aviso en el wheel, y WhatsApp bridge incluye GPL/LGPL. | No son licencia incompatible automática, pero Photon/eSpeak/WhatsApp, marcas/imágenes individuales y otras dependencias `NOASSERTION` requieren dictamen antes de activar o redistribuir. Ver [informe de dependencias](research/dependency-audit-2026-12-07.md). |

No se ejecutó GitHub Actions remoto ni se modificó configuración remota. La aceptación de Fase 1A sigue **parcial** hasta resolver el cierre legal/dependencias aplicable, completar el inventario/escaneo Nix y opcionales, obtener CI hosted y definir el SBOM de distribución. Las validaciones Linux Mint, AMD64 físico, update/rollback nativos y confinamiento quedan en la Fase 2 correspondiente; esta revisión no la inicia.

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
| `python3 scripts/verify_hermes_vendor.py` | La ejecución histórica comparó 28.327 archivos con la línea base local. La repetición final del 8 dic verificó desde una extracción temporal limpia 28.327 archivos upstream y 70 deltas ZAUR (9 adiciones/61 modificaciones), 44 finales CRLF normalizados, 28.336 archivos y 277.050.806 bytes | La firma del commit no está verificada. El checkout vivo conserva los archivos ignorados; no se modificaron. Evidencia: `/tmp/zaur-phase1a-vendor-final-result.json` |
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
- Completar auditoría dinámica para cualquier canal o conector antes de habilitarlo: skills, rutas webhook/Git, identidad de canal, RPC administrativas y hooks asociados. En la imagen 1B sin canales se observó el manager de plugins (0 imports/activaciones) y cero schemas CLI; durante la inferencia host-local 1C se verificaron cero schemas/MCP, `yolo=false` y provider local, pero no se midieron imports del manager.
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
