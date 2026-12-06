# Pruebas, CI y estado de validación

**Revisión:** 6 de diciembre de 2026. Este documento separa archivos preparados, validación local ejecutada y comprobaciones pendientes en GitHub o en hosts reales.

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

## Validación local ejecutada

| Comando/área | Resultado | Límite |
| --- | --- | --- |
| `python3 scripts/validate_github_policy.py` | Pasa | Validador ZAUR; no equivale a actionlint ni configuración remota |
| `python3 scripts/check_secrets.py` | Pasa | Detector propio con patrones limitados; no escanea historial Git |
| `python3 scripts/config_audit.py config/hermes.yaml` | Pasa | Valida configuración declarativa, no herramientas runtime |
| `python3 -m unittest discover -s tests -v` | Pasa: 42 pruebas en 3,181 s en macOS, Python 3.15.2 | La suite local no sustituye la ejecución en Python 3.13 fijada por CI |
| Ruby `YAML.parse_file` para workflow, Dependabot y Compose | Pasa para `.github/workflows/quality.yml` y `.github/dependabot.yml` | Validación de sintaxis; actionlint no está instalado localmente |
| `black --check scripts tests` | Pasa tras formatear el código ZAUR | Black 24.8.0 es una comprobación compatible de estilo, no el Ruff Formatter usado por CI |
| `docker compose … config --quiet` base y overlay Ollama | Pasa | Render estático; Docker Desktop también respondió desde la terminal integrada de Antigravity |
| `docker compose … --profile tools config --format json` + `check_compose_resources.py` | Pasa | Comprueba límites finitos de CPU, RAM y PIDs en los tres servicios; el smoke compara límites de ejecución mediante Docker inspect |
| Tests de `test_compose_resource_check.py` y `test_hermes_provenance_inventory.py` | 5 pruebas de provenance pasan después del cambio; los tests de Compose pasaron en la ejecución previa | Fixtures para límites, Git blob SHA-1, atributos EOL, exclusiones y lock SBOM; no sustituyen Docker ni una consulta en red |
| SBOM SPDX Python, PNPM y npm | Generados | Inventarios de locks, no SBOM de instalación; licencias `NOASSERTION` según [`research/sbom/README.md`](research/sbom/README.md) |
| `python3 scripts/verify_hermes_vendor.py` | Pasa en macOS contra la línea base local: 28.327 archivos verificados, 44 finales CRLF normalizados, 0 diferencias restantes de contenido o modo | No verifica criptográficamente la firma del commit; la API upstream había confirmado el árbol por separado |
| Hermes v0.23.6 en Compose temporal, modo mock | Pasa: servicio healthy, `hermes chat -q` devuelve `ZAUR_INFRA_MOCK_OK`, la sesión aparece con `hermes sessions list --all` y sigue tras recrear Hermes; logs del relay muestran ruta/estado sin contenido del prompt | AMD64 bajo emulación en macOS; mock, no Ollama/modelo real. Se desmontaron contenedores, red y volúmenes al terminar |
| Ollama macOS v0.40.21 | `ollama list` y `GET /api/tags` confirman `qwen3.5:4b` (4,0 GB) y `qwen2.5:3b` (1,9 GB); `lsof` confirma `127.0.0.1:11434`; `ollama run qwen3.5:4b` devuelve exactamente `ZAUR_OLLAMA_LOCAL_OK` con un prompt sintético | Inferencia real del modelo ya instalado; no se descargó nada. No se midieron tokens/s, memoria ni latencia formal |
| Hermes/relay Compose en modo `ollama` | **Falla:** healthcheck del relay devuelve HTTP 503; Compose no inicia Hermes porque el contenedor no alcanza Ollama del host por `host.docker.internal:11434` cuando el servidor escucha solo en `127.0.0.1`. El stack temporal se retiró con sus volúmenes y red | El chat de Hermes con Ollama real no llegó a ejecutarse. No se cambió el bind del Ollama del Mac. Resolver el puente sin abrirlo a la LAN antes de considerar probada esta integración |
| Compatibilidad `OLLAMA_NO_CLOUD` | El código fuente oficial fijado de Ollama `v0.40.21` incluye la lectura de `OLLAMA_NO_CLOUD`; el unit systemd de ZAUR fija `OLLAMA_NO_CLOUD=1` | Compatible según el código del pin; no se inspeccionó ni modificó el entorno del Ollama app de macOS. El unit no se instaló en Linux |
| `hermes tools list` en el runtime temporal | Pasa como inventario de toolsets CLI: habilitados `todo`, `memory`, `session_search`, `clarify`; deshabilitados `kanban`, `context_engine`, `connections`, `delegation`, `cronjob`, `computer_use` y el toolset de plugin A2A | No enumera todos los schemas por sesión ni audita slash commands, RPC, hooks, adaptadores, plugins bundled o denegaciones. La salida no lista un toolset `skills`; la introspección detallada de schemas no se pudo completar |
| `hermes skills list` en el runtime temporal | Pasa: 0 skills hub-installed, builtin o local; 0 enabled y 0 disabled | No había skills Hermes instaladas/activas en el inventario. La configuración nombra cinco skills upstream en `skills.disabled`, pero eso no demuestra que estén instaladas. Las skills Codex del repositorio no aparecen en este inventario Hermes |
| `hermes plugins list --plain --json` y gateway temporal | Pasa como inventario: 56 plugins bundled; el CLI marca 53 `enabled` y 3 `not enabled` (`chronos`, `disk-cleanup`, `security-guidance`). Se inició el gateway mock y sus logs confirmaron `No messaging platforms enabled` | El código de v0.23.6 clasifica backends/platforms/model providers bundled como default-on aunque `plugins.enabled: []`; `plugins_discovery.py` auto-carga backends y difiere plataformas. Los logs de inicio no enumeran módulos cargados y el estado CLI no es una traza de imports; no se midieron módulos realmente activos ni se probaron denegaciones. Antes de canales/UI, completar ese inventario y validar efectos y toolsets efectivos |
| `ZAUR_COMPOSE_START=true ZAUR_COMPOSE_PLATFORM=linux/arm64 scripts/compose-smoke.sh` | Pasa en Docker Desktop ARM64 | Smoke de desarrollo sobre macOS Apple Silicon; no valida Linux nativo de producción |
| `ZAUR_COMPOSE_START=true ZAUR_COMPOSE_PLATFORM=linux/amd64 scripts/compose-smoke.sh` | Pasa en Docker Desktop AMD64 bajo emulación | Smoke de desarrollo; no sustituye un runner AMD64 nativo ni CI hosted |
| `bash -n` sobre scripts ZAUR mantenidos | Pasa | Solo sintaxis; ShellCheck no está instalado localmente |
| `./install.sh --dry-run` | Pasa en macOS 27.2.1 ARM64 | No instala paquetes, Hermes ni servicios |
| `scripts/install-hermes.sh` durante build Docker y repetición temporal | Los builds ARM64/AMD64 completaron; la segunda ejecución AMD64 devolvió `Hermes v0.23.6 (...) is already installed from the recorded local source.` | La repetición solo ejercita la ruta idempotente sobre una imagen ya instalada; no prueba instalación limpia, el flujo completo de dependencias, launchers del host, actualización ni rollback. Proyecto/volúmenes/red temporales eliminados |
| `git diff --check` | Pasa | Revisión de whitespace; no implica que el código compile |

En el Mac del usuario corren Python 3.15.2, Black 24.8.0, Docker CLI 29.10.1, Compose 5.8.1, Ollama CLI 0.40.21 y uv 0.13.9. `actionlint`, ShellCheck, Ruff y `ty` no están disponibles. `black --check scripts tests` pasa, pero no sustituye Ruff. Docker Desktop respondió desde la terminal integrada de Antigravity; ambos smokes pasaron. El entorno de ejecución aislado de Codex no puede acceder al socket Docker, lo que no refleja el resultado medido en el Mac. Ollama y los dos modelos ya existentes se consultaron; `qwen3.5:4b` pasó una inferencia directa con un marcador sintético. No se descargó ningún modelo. El intérprete disponible no es Python 3.13, versión fijada en CI.

La copia física de Hermes tras la poda GitHub tiene 28.327 archivos (276.904.974 bytes); los 28.327 están rastreados. La comparación recursiva por API se hizo previamente y el verificador automatizado pasa contra la línea base local, normalizando CRLF. La firma del commit no está verificada. El detalle está en [hermes-vendor-baseline.md](research/hermes-vendor-baseline.md).

## Validación pendiente

- Ejecutar el workflow en GitHub hosted y corregir incompatibilidades reales de Actions, toolchain, runners y permisos. Hasta entonces no declarar ningún check operativo ni obligatorio.
- Completar la auditoría dinámica de Hermes: schemas efectivos y módulos bundled realmente cargados, skills, canales, slash commands, RPC, hooks y rutas webhook; distinguir los estados CLI default-on de la importación/ejecución efectiva de plugins; añadir pruebas negativas para las entradas no permitidas.
- Instalar/ejecutar `actionlint`, ShellCheck, Ruff y `ty` en los runners; probar la suite completa en Python 3.13 nativo macOS ARM64 y Linux AMD64.
- Ejecutar el subset Hermes que llama el workflow con sus dependencias ya disponibles, sin saltarse regresiones por fallos.
- Ejecutar la matrix de contenedores en GitHub CI (AMD64 hosted y ARM64 bajo QEMU). Los smokes locales en Docker Desktop para ARM64 y AMD64 ya pasan; repetirlos en Linux real para validar el entorno de producción y la conectividad al Ollama del host.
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
