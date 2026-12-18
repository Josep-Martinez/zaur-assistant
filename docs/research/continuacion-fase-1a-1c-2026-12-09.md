# Continuación ZAUR — 9 de diciembre de 2026

## Estado comprobado

- Rama: `Fase_1C-Inferencia_local_real`.
- Código y pruebas de runtime validados en `ea43393e9551ce46be1efe3c5bf52be78dde8df1`.
- Commits locales posteriores solo documentan la evidencia: `e7979327ef3e3222d4a6c54bbf8abe2fd15ceaa2` y `164128a6697c0b0fbc5e67c141f2688da57c9a27`.
- Sin push, merge ni cambios remotos.
- Fase 1A parcial; Fase 1B completada para infraestructura de desarrollo; Fase 1C parcial; Fase 2 no iniciada formalmente.
- La verificación de procedencia pasa en snapshot de 28.216 archivos de `engine/`: 28.203 upstream, 279 deltas exactos (13 adiciones), 198 exclusiones deliberadas, 44 archivos normalizados CRLF y cero diferencias inesperadas. SHA del snapshot: `7f656be494e59db3a0e8ef7caa2d39054065e8d9e2c8b4524690786972f708d3`. La firma upstream sigue sin verificarse.

## Cambios realizados

- Limita el perfil local a contexto efectivo de 4096 y salida de hasta 768 tokens; el broker valida eventos finales y no emite texto antes de comprobar el límite de salida.
- Adapta el relay al endpoint nativo `/api/chat` de Ollama con modelo/end-point fijados y validación de mensajes.
- Retira cinco manifests de catálogo de WhatsApp. No quedan habilitadores de WhatsApp; algunos helpers de identidad y fixtures sintéticos upstream permanecen. Telegram sigue previsto, aún no implementado.
- Actualiza las versiones de ESLint/TypeScript-ESLint de desarrollo; el lock pasa la política PNPM de cuarentena. Regenera el SPDX PNPM actual.
- Actualiza arquitectura, riesgos, roadmap, inventario de licencias, SBOM, procedencia y estado de pruebas.

## Evidencia persistente

Directorio: `.zaur/dev-evidence/20261209T-final-validation-post-cap/`.

- Suite raíz: 238/238.
- Hermes dirigido: 113/113 en cinco archivos; no equivale a toda la suite Hermes.
- Bridge: 35/35; extracción del catálogo: 14/14; telemetría: 116/116.
- Ruff, formato, `ty`, actionlint 1.7.12, ShellCheck 0.9.0, policy, config, secret scan y `git diff --check`: pasan.
- Build de imagen aislada, start/health/chat y conversación sintética final: pasaron antes del cierre. Qwen respondió `42` mediante ZAUR Engine; modelo `qwen3.5:4b`, digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, `nvfp4`, contexto efectivo 4096.
- El runner de respuesta retiene SSE hasta validar la respuesta final; no es streaming en vivo.
- OSV posterior al SPDX actual: 12 ocurrencias en 11 grupos únicos (5 altos, 5 moderados, 1 bajo). Diez grupos apuntan al sentinel `hermes-agent==0.0.0`; el advisory minimatch real restante es bajo en `11.0.9`. `11.0.10` sigue bajo cuarentena. No desactivar la política.
- El CI hosted disponible es anterior a estos commits. No hacer push hasta obtener autorización específica.

## Pendientes para reanudar

1. Implementar un perfil explícito de pruebas con una herramienta sintética de suma, con allowlist tanto en schemas como en dispatch; ejecutar una llamada real de Qwen y pruebas negativas. Perfil normal siempre sin herramientas.
2. Evaluar/reutilizar la persistencia SQLite de Hermes para memoria de largo plazo con datos ficticios: escritura autorizada, recuperación, separación, actualización, eliminación, límites e inyección almacenada. Transcript persistente no cuenta como memoria semántica.
3. Implementar validación JSON estricta del lado servidor y pruebas para esquema, tamaños, JSON inválido, campos extra y respuestas incompletas.
4. Probar recuperación integrada ante Ollama/modelo ausentes, timeout, cierre inesperado y concurrencia limitada; agregar streaming de baja latencia solo si se puede respetar el límite de salida.
5. Hacer mediciones comparables en frío/caliente; hoy la inferencia solo tiene mediciones breves a 4096 tokens.
6. Clasificar los diez hallazgos del placeholder Hermes contra el pin/código real; conservar el aviso bajo minimatch hasta que salga de cuarentena. eSpeak opcional, assets y licencias continúan abiertos; no afirmar redistribución aprobada. SBOM runtime Python e imágenes actuales pendientes.
7. Solicitar autorización para push únicamente cuando el código local esté preparado para repetir CI hosted. No hacer merge.
8. Mantener Fase 2 como no iniciada formalmente; Linux Mint/systemd/AppArmor/hardware real, auditoría integral y validación 72 h siguen pendientes.

## Cierre del entorno realizado

- `./zaur macos stop` salió 0; `docker compose ... down -v --remove-orphans` retiró solo el contenedor y volumen sintético del proyecto `zaur-macos-isolated`.
- `ollama ps` estaba vacío antes de apagar el servidor. El servidor volvió a arrancar una vez mediante LaunchServices; se identificó el job exacto `application.com.electron.ollama.38369002.38369008`, se deshabilitó temporalmente en `gui/501` y se detuvo. Segunda comprobación 10 segundos después: sin proceso ni listener en `11434`; los puertos ZAUR revisados tampoco tenían listeners.
- Comando reversible para restaurar el job cuando se quiera volver a iniciar Ollama: `launchctl enable gui/501/application.com.electron.ollama.38369002.38369008`.
- Docker Desktop fue cerrado; al verificar, el daemon no estaba disponible y no había contenedores ZAUR.
- Los subagentes terminaron. No se borraron modelo Ollama ni imágenes útiles.
- La política del terminal rechazó el comando `rm -rf /var/folders/m_/zhwl19310j9_8blz6q3rsmtw0000gn/T/zaur-hermes-committed-snapshot-872oqbwn /var/folders/m_/zhwl19310j9_8blz6q3rsmtw0000gn/T/zaur-hermes-current-snapshot-nye523ei /tmp/zaur-hermes-pnpm-current.spdx.json /tmp/zaur-hermes-provenance-20261209.git` con el mensaje literal `rm -f style commands are not permitted. Use a safer approach`. Quedaron esos cuatro artefactos; no se intentó eludir el rechazo. No contienen datos personales ni secretos conocidos.

## Reanudación

Leer este documento y `.zaur/dev-evidence/20261209T-final-validation-post-cap/identity-final.json`; comprobar primero rama, HEAD y `git status`. No arrancar Ollama ni Docker hasta que sean necesarios. Comenzar por la herramienta sintética autorizada y revisar `engine/tools/registry.py`, `engine/tools/schemas.py`, `engine/tools/calls.py`, `engine/gateway/run.py` y `engine/hermes_cli/zaur_policy.py` antes de cambiar el runtime.
