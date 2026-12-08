# Cola de trabajo — Fases 1A y 1C

Actualizado: 2026-12-08. Rama `Fase_1C-Inferencia_local_real`. HEAD de referencia: `4317fdcf94696c59bd4fe9fb312607a0ad916efa`; los cambios locales posteriores aún no están comprometidos.

Esta cola conserva el orden de trabajo y diferencia prototipos de aceptación final. No cambia el estado oficial de ninguna fase.

## Hecho en esta ejecución

- Commit local `2619158121e562d3afb9a70de5ed45786aa08da3`: documenta la autorización del usuario para commits locales pequeños; sin push.
- Commit local `4317fdcf94696c59bd4fe9fb312607a0ad916efa`: fuerza `reasoning_effort: none` en el perfil local Qwen; evita respuestas vacías cuando el presupuesto se consume en tokens de pensamiento.
- Prototipo en `.zaur/dev-evidence/20261208T-stdio-prototype/`: intercambio bidireccional sintético por `docker exec -i`, contenedor aislado y una petición real de Qwen al Ollama del host a través del proceso supervisor. **No equivale a conversación de ZAUR Engine.**
- Verificados Ollama 0.40.21, modelo `qwen3.5:4b` (digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`), cuantización NVFP4, cloud apagado en `server.json` y servidor, escucha IPv4 loopback.
- `scripts/macos/stdio_ollama_bridge.py` y sus 20 pruebas ya pasan en el árbol actual. El perfil `compose.macos-isolated.yaml` y las copias del bridge/cliente en la imagen están en integración; aún no se ha construido.
- El helper APT solo reintenta la firma observada de carrera temporal del mirror; sus tres pruebas pasan. Falta build ARM64 y AMD64 emulado.
- Photon se ha retirado físicamente; revisión independiente pidió restaurar `engine/lefthook.yml` (ya restaurado) y añadió una regresión para excluir el sidecar legado de los backups (8 pruebas dirigidas pasan). Falta validar procedencia del árbol actualizado y commit.
- Se identificó superficie separable para retirar el bridge no oficial Baileys preservando WhatsApp Cloud y el renderer genérico; la poda está en curso.
- Suite tests-js de Hermes con Node 26.12.1/PNPM 12.15.0 y Python 3.14.9: 292 pasaron, 4 fallaron, 3 omitidas; se están corrigiendo fixtures/rutas stale sin omitir pruebas.

## Cola priorizada

1. **Relay stdio seguro:** implementar puente interno y broker host; allowlist de operación/modelo/ruta; streaming/cancelación acotados; límites y errores; pruebas unitarias negativas. Después modificar gateway/Compose para `network_mode: none` y añadir ciclo de vida experimental.
2. **Ciclo de vida ZAUR:** adaptar CLI macOS existente para install/start/stop/restart/status/health/logs/chat contra el contenedor; PID/identidad y limpieza verificables; ejecutar ciclo desde cero y sin fallback.
3. **Inferencia Engine:** conversación real en ambos idiomas, turnos/contexto, streaming, persistencia/sesiones, recuperación, schemas y tool calling sintético. Repetir métricas en 4096/8192 con el runtime definitivo.
4. **Photon:** revisar diff del agente, suite afectada, inventario legal/SBOM, exclusiones de procedencia y artefactos; corregir, validar y hacer commit independiente.
5. **WhatsApp no oficial:** retirar adaptador Baileys solo preservando API Cloud oficial y utilidades compartidas; tests negativos y commit independiente.
6. **Dependencias:** revisar en profundidad tar/glob/minimatch. No aplicar override mayor incompatible. Reducir el lock del renderer/tooling sin quitar Webapp reutilizable; ejecutar OSV antes/después.
7. **APT/CI:** revisar helper y ejecutar tests ShellCheck-equivalentes, build ARM64 y AMD64 emulado; conservar logs/exit codes. Preparar CI hosted, sin push hasta autorización.
8. **Calidad y cierre:** suites completas, Ruff/format, tipado, actionlint, ShellCheck, secretos, procedencia, builds/smokes, docs/roadmap; revisar cada commit local.
9. **Cierre del entorno:** cancelar inferencias, comprobar `ollama ps`, descargar modelo de RAM, detener ZAUR/bridge, Docker y Ollama; verificar dos veces procesos/listeners y dejar el estado de LaunchServices como al inicio (job de aplicación Ollama deshabilitado temporalmente).

## Bloqueos explícitos

- CI hosted definitivo requiere publicar la rama; no está autorizado el push.
- Linux Mint/systemd, AMD64 físico, pruebas desde segundo dispositivo y auditoría de seguridad/72 h no pueden inferirse desde el Mac; permanecen pendientes de sus fases/hosts.
- Evidencia local del relay aún no demuestra sesión a través del gateway Hermes; no marcar aceptados los criterios 1C de conversación, persistencia, herramientas o recuperación hasta ejecutar el ciclo real.
