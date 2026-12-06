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
| `Containers (linux/amd64)` | Build de las tres imágenes y smoke Compose en AMD64 |
| `Containers (linux/arm64)` | Build y smoke Compose ARM64 bajo QEMU en runner AMD64; no es una medición de rendimiento ARM64 nativo |

Estos nombres son los checks previstos para protección futura de `main`. No se modificó la configuración remota ni se ha observado una ejecución en GitHub; todavía no son resultados verdes. Linux Mint 22.3 XFCE y systemd requieren una máquina real aparte.

### Seguridad y alcance

- `pull_request` no recibe secretos del repositorio; no hay `pull_request_target`, `workflow_run`, permisos de escritura ni pasos de publicación.
- Acciones externas están fijadas a commits completos revisados y se validan con una allowlist en `scripts/validate_github_policy.py`. actionlint se descarga de release y se verifica con SHA-256; OSV-Scanner usa digest OCI.
- Dependabot actualiza Actions semanalmente en la raíz. Un cambio de pin requiere revisar release/commit, código y permisos, actualizar la allowlist y sus atribuciones.
- `scripts/check_secrets.py` es un detector local de patrones de alta confianza y archivos sensibles; distingue corpus de pruebas/documentación de Hermes porque contiene credenciales ficticias deliberadas. No es un scanner forense ni garantiza detectar todos los secretos históricos. No se incorporó Gitleaks v8.30.1 debido a la regresión de detección reportada; se volverá a evaluar con una versión y corpus de regresión verificados.
- OSV-Scanner consulta OSV.dev y deps.dev con metadatos de paquetes; no envía el código fuente. Su resumen de licencias es un inventario, no una aprobación legal ni SBOM completo del artefacto.
- Los canales salientes autorizados a servicios externos no se habilitan desde CI. Ninguna prueba usa cuentas personales, contenido real, Ollama del host ni modelos.

## Validación local ejecutada

| Comando/área | Resultado | Límite |
| --- | --- | --- |
| `python3 scripts/validate_github_policy.py` | Pasa | Validador ZAUR; no equivale a actionlint ni configuración remota |
| `python3 scripts/check_secrets.py` | Pasa | Detector propio con patrones limitados; no escanea historial Git |
| `python3 scripts/config_audit.py config/hermes.yaml` | Pasa | Valida configuración declarativa, no herramientas runtime |
| `python3 -m unittest discover -s tests -v` | 31 tests: 26 pasan y 5 dan `PermissionError` antes de ejecutarse | Las cinco pruebas de `test_llm_gateway` intentan enlazar loopback; el sandbox prohíbe `socket.bind` |
| Ruby `YAML.parse_file` para workflow, Dependabot y Compose | Pasa para `.github/workflows/quality.yml` y `.github/dependabot.yml` | Validación de sintaxis; actionlint no está instalado localmente |
| `black --check scripts tests` | Pasa tras formatear el código ZAUR | Black 24.8.0 es una comprobación compatible de estilo, no el Ruff Formatter usado por CI |
| `docker compose … config --quiet` base y overlay Ollama | Pasa | Render estático, incluida configuración loopback/namespace; el daemon no responde a esta sesión |
| `bash -n` sobre scripts ZAUR mantenidos | Pasa | Solo sintaxis; ShellCheck no está instalado localmente |
| `./install.sh --dry-run` | Pasa en macOS 27.2.1 ARM64 | No instala paquetes, Hermes ni servicios |
| `git diff --check` | Pasa | Revisión de whitespace; no implica que el código compile |

En esta máquina `actionlint`, ShellCheck, Ruff y `ty` no están disponibles. Se formateó el código de ZAUR con Black 24.8.0 y se comprobó con `black --check`; falta la comprobación exacta de Ruff que ejecutará CI. `docker info` falla porque el sandbox no puede acceder al daemon (`~/.docker/run/docker.sock`). Aunque `uv` y `pytest` están presentes, no se instalaron dependencias ni se ejecutó Hermes para respetar el alcance de esta fase.

La copia física de Hermes después de quitar su configuración GitHub tiene 28.327 archivos (276.904.974 bytes); 28.322 son archivos rastreados presentes y cinco son ignorados por el upstream. La línea base previa, el manifest SHA-256 del árbol antes de la poda y las limitaciones de identidad del commit están en [hermes-vendor-baseline.md](research/hermes-vendor-baseline.md). No se afirma que la copia local coincida exactamente con el SHA upstream.

## Validación pendiente

- Ejecutar el workflow en GitHub hosted y corregir incompatibilidades reales de Actions, toolchain, runners y permisos. Hasta entonces no declarar ningún check operativo ni obligatorio.
- Instalar/ejecutar `actionlint`, ShellCheck, Ruff y `ty` en los runners; probar la suite completa en Python 3.13 nativo macOS ARM64 y Linux AMD64.
- Ejecutar el subset Hermes que llama el workflow con sus dependencias ya disponibles, sin saltarse regresiones por fallos.
- Construir y arrancar Compose en Docker para AMD64 y ARM64, con QEMU en CI y ARM64 nativo cuando haya hardware; probar usuario, health, filesystem, capacidades, puertos, red, host paths, mock y persistencia.
- Validar Linux Mint 22.3 XFCE real, systemd/AppArmor, actualización/rollback, backup/restauración cifrada, IPv4/IPv6 y conectividad Ollama de loopback.
- Cuando ZAUR Web exista, añadir pruebas de binding IPv4/IPv6, authn/authz, CSRF, XSS, SSRF, DNS rebinding, Host/Origin, procesos/páginas locales y accesibilidad negativa desde un segundo dispositivo. Los canales de mensajería requieren identidad y permisos independientes.
- Completar la Fase 9 de seguridad del roadmap antes de publicar o conectar cuentas personales; exige pruebas negativas ejecutadas, confinamiento efectivo, recuperación y 72 horas continuas. Escáneres automáticos y análisis estático por sí solos no la satisfacen.

## Comandos reproducibles

```bash
python3 scripts/validate_github_policy.py
python3 scripts/config_audit.py config/hermes.yaml
python3 scripts/check_secrets.py
python3 -m unittest discover -s tests -v
find scripts packaging -type f -name '*.sh' -print0 | xargs -0 -n1 bash -n
docker compose --env-file versions.env -f compose.yaml config --quiet
docker compose --env-file versions.env -f compose.yaml -f compose.ollama.yaml config --quiet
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
