# Pruebas, CI y estado de validación

**Revisión:** 2026-12-06. La diferencia entre scripts preparados y pruebas realmente ejecutadas es parte del resultado.

## Comprobaciones locales realizadas

| Comprobación | Resultado en esta sesión | Alcance |
| --- | --- | --- |
| Pruebas offline (backup, config, secretos, LaunchAgent, política endpoint) | 22 pasan | Fixtures locales; no inicia servicios |
| `python3 -m unittest discover -s tests -v` | 27 pruebas; 22 pasan y 5 dan error al crear sockets loopback | El sandbox devuelve `PermissionError: [Errno 1] Operation not permitted` antes de ejecutar esas cinco pruebas |
| `bash -n` sobre todos los `.sh` | Pasa | Análisis de sintaxis solamente |
| `python3 scripts/config_audit.py config/hermes.yaml` | Pasa | Auditoría estática de política/nombres por pin y MCP declarados; no parseo upstream ni `hermes tools list` |
| `python3 scripts/check_secrets.py` | Pasa | Busca patrones comunes y nombres de archivos; no equivale a escáner de proveedor |
| Docker Compose `config --quiet` (base y overlay Ollama) | Pasa | Valida interpolación/modelo, no runtime/daemon |
| Hermes Docker build/health/chat/tools | No ejecutado: acceso denegado al Docker socket | No validar proceso, arquitectura, mounts o conexión Ollama |
| Ollama endpoint | No accesible en `127.0.0.1:11434`; CLI `0.40.19` no conecta al servidor | No hubo inferencia real ni inventario de modelos |
| Instalador macOS `--dry-run` | Pasa en macOS `27.2.1 arm64` | No crea servicio ni instala paquetes |
| Ayuda de `./zaur` y `./zaur macos` | Pasa | Solo verifica que los comandos se presentan |
| `git diff --check` | Pasa | No ejecuta ni publica cambios |
| Mint/systemd/ARM64 nativo | Pendiente; no hay host/VM apropiado | Docker no sustituye esta prueba |
| ShellCheck y `age` | No disponibles localmente; no se añadieron dependencias al Mac | ShellCheck está configurado en CI; cifrado/restauración con `age` queda pendiente |

El equipo ofrece Docker `29.10.1` y Compose `5.8.1`, diferentes a las versiones indicadas como objetivo. El daemon devuelve `permission denied` para `~/.docker/run/docker.sock`. La suite completa encontró cinco `PermissionError` al enlazar loopback en `test_llm_gateway`; no son respuestas de negocio ni una prueba aprobada. No se ocultaron con skips. Python local es `3.15.2`.

## Comandos reproducibles

```bash
# Pruebas offline en la instalación actual de Python
python3 -m unittest discover -s tests -p 'test_backup_tool.py' -v
python3 -m unittest discover -s tests -p 'test_config_audit.py' -v
python3 -m unittest discover -s tests -p 'test_secrets_scan.py' -v
python3 -m unittest discover -s tests -p 'test_macos_launch_agent.py' -v

# Todo; requiere permiso del entorno para loopback
python3 -m unittest discover -s tests -v

# Static checks (ShellCheck se instala/ejecuta solo en CI)
find . -type f -name '*.sh' -print0 | xargs -0 -n1 bash -n
python3 scripts/config_audit.py config/hermes.yaml
python3 scripts/check_secrets.py
docker compose --env-file versions.env -f compose.yaml config --quiet
docker compose --env-file versions.env -f compose.yaml -f compose.ollama.yaml config --quiet
```

Para el runtime CI se construyen Hermes, relay y backup en `linux/amd64` y `linux/arm64`; luego se construye AMD64 y `scripts/compose-smoke.sh` comprueba health, usuario 10001, rootfs RO, capacidades descartadas, sin puertos, red interna, falta de acceso a home/socket, conversación con el mock y persistencia de volumen tras recrear el contenedor. Esa prueba incluye solo infraestructura; el mock no demuestra inferencia. Este workflow no se ejecutó en GitHub.

## CI

`.github/workflows/quality.yml` está preparado para pull request, push a `main` y ejecución manual. Usa permisos `contents: read`, acciones fijadas por SHA completo, ShellCheck fijado a la versión de Ubuntu 24.04, unittest, auditoría de config/secretos, validación Compose y buildx multiarch. No publica imágenes ni consulta secretos.

La acción CI no se ejecutó: la sesión no publica ni crea PR y no puede escribir `.git`. Su existencia no constituye un resultado verde.

## Pruebas que siguen siendo necesarias

- Runtime: herramientas Hermes efectivas, gateway, mock, formato de petición, conversación, persistencia real, estado de servicio y logs sin prompts.
- Seguridad contenedor: `cap_drop`, UID real, readonly, mounts, socket, host paths y red/egress negativos.
- Backup: cifrar, verificar artefacto, descifrar/restaurar, owner/mode, backup de seguridad y fallo a mitad de copia.
- Ollama: server real solo en loopback, alias desde Docker Desktop, modelos existentes, error cerrado y sin salida a un proveedor remoto.
- Linux: Mint limpio, systemd/launchd, permisos, actualización/rollback, backup/restauración, IPv4/IPv6, acceso de red y pruebas negativas del proceso.
- Portabilidad: builds de imagen real AMD64/ARM64 y prueba ARM64 no emulada sobre hardware cuando esté disponible.
- Rendimiento: RSS, carga CPU/GPU, startup, inferencia fría/caliente, contexto y concurrencia en mini-PC real.

## Convenciones de código y pruebas

- Python: stdlib antes de dependencias, tipos explícitos, fixtures sintéticas y temporales; no guardar cuentas, modelo ni credenciales reales.
- Bash: `set -Eeuo pipefail`, comillas, argumentos validados, no `eval`, no texto no confiable como shell; ShellCheck en CI.
- Configuración Hermes: nombres y semántica deben coincidir con `v0.23.6`, y se inspecciona el conjunto efectivo desde Hermes una vez ejecutable.
- Cada operación con efecto necesita pruebas de permiso, identidad, objetivo, argumentos, idempotencia, fallo parcial y cancelación.
- No se afirma que Mint, macOS LaunchAgent, Ollama Metal, o Docker Desktop hayan pasado pruebas sin ejecutarlos.

## Git

- Rama propuesta: `feat/hermes-infra-runtime`. Este entorno deniega escritura de metadatos Git, así que la rama no se creó y no se cambió de `main`.
- Convención: Conventional Commits (`build:`, `fix:`, `test:`, `docs:`, `security:`).
- Sin push, merge, PR ni publicación de imágenes.
