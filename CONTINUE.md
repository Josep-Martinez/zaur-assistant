# ZAUR — punto de continuación

Actualizado: 13 de diciembre de 2026 (Europe/Madrid).

## Snapshot actual

- Rama: `Fase_1C-Inferencia_local_real`; el código fuente del snapshot de runtime probado corresponde al commit `78ac8161 fix: pin patched glibc in runtime image` (los cambios posteriores de esta continuación son de documentación/evidencias). No se hizo push, merge ni cambio de rama.
- Fase 1C permanece abierta; Fase 2 no se ha iniciado formalmente.
- Imagen experimental ARM64 del último rebuild: `sha256:8ad1fb01ff28d80e3fceb1e7799c9aad823e1fe7b6806db9a15c7549c8c85de3`, 1.968.500.098 bytes; el ciclo completo de memoria se probó en el rebuild previo de 1.968.500.093 bytes con el mismo código. Build sin caché; `libc6/libc-bin 2.39-0ubuntu8.13`.
- Se probó con datos sintéticos `qwen3.5:4b`, provider `custom`, fallback vacío, contexto reportado/configurado/enviado 4096. Chat español emitió streaming real.
- El `context-overflow` previo era una denegación del schema de memoria en el bridge antes de Ollama; no prueba que el runner agotara su contexto. El registro actual distingue estimaciones y contadores de Ollama, pero el contexto efectivo por solicitud sigue sin medirse y el estimador por caracteres no es un tokenizador Qwen.
- Memoria live en la imagen final: add → aprobación exacta → reinicio → patch → aprobación exacta → remove → cero filas activas/FTS y cero aprobaciones pendientes. Una consulta natural después del reinicio se canceló tras argumentos de herramienta inválidos repetidos; la recuperación natural no está validada de forma fiable.
- Calculadora `17 + 25 = 42` se revalidó en el último rebuild con evento de dispatcher `zaur_test_add completed` y streaming de 2 deltas. Rechazo de memoria y tests del supervisor también pasaron en la compilación previa del mismo código.
- Suite raíz final tras corregir supervisor: 318 pasadas, 176 subpruebas. Regresión de entorno Hermes: 97 pasadas, 4 omitidas. Ruff, formato, Shell syntax, escaneo de secretos y `git diff --check` pasaron. Suite canónica Hermes fue interrumpida tras ~4,5% y seis fallos del blocklist; subset focal pasó tras la corrección. El run remoto `49122437554` (HEAD `848a67ab`) se reconsultó: ARM64/AMD64 containers y Policy/scripts PASS; Native tests Linux/macOS y Dependencies/licenses FAIL. No cubre estos commits locales y no se hizo push.
- Procedencia de `engine/`: 28.203 archivos upstream, 198 exclusiones, 306 deltas, 44 normalizaciones CRLF, 28.226 archivos; cero diferencias inesperadas. Inventario SHA-256 `f368c586ea6fef2fa23e8ad9f914ce9ad0ffb9fe2b3005a8073608e201ce18bd`. Firma upstream no verificada.
- Runtime: Node/npm/PNPM, `node-tar` y minimatch no están en la imagen final; permanecen Python, uv, ffmpeg y ripgrep. Imagen final 15,6% menor que la base medida. El builder conserva toolchains de build.
- SBOM ARM64 del último rebuild: 1.413 paquetes; 1.145 `NOASSERTION` (SHA-256 SPDX `487e73cfad4846dd0cb520068aeceb81ac6d58801338f37d22165e46053a9c9d`); Scout: 44 paquetes vulnerables y 126 advisories únicos (SARIF SHA-256 `b5b3bbe97fd37660114461daa95dceaea54e78cb19482fbe7d719d7a6c2625ba`); el hallazgo de glibc ya no aparece. `pip/_vendor` y el placeholder `hermes-agent@0.0.0` siguen bajo revisión. Licencias no cerradas y no aprobadas para redistribución.
- La cuarentena de `minimatch@11.0.9` vence `2026-12-14T19:39:15.988Z`; no se eludió. Hosted CI remoto sigue rojo en los jobs detallados arriba.
- Evidencia principal: `.zaur/dev-evidence/20261213T-runtime-min-memory-flow/`; snapshot y pruebas en `docs/testing-and-ci.md`.

## Cola de continuidad

1. Validar JSON estructurado en el rebuild actual y comprobar cancelación en vuelo con Ollama; ya se revalidaron streaming y el tool call de calculadora. No repetir el ciclo de memoria sin un cambio que justifique la prueba.
2. Mejorar recuperación natural de memoria: aislar schema/contexto de la herramienta, probar varias reformulaciones sintéticas, mantener FTS5 descrito como léxico y no ampliar permisos. Añadir trazas numéricas que atribuyan llamadas por tipo de perfil sin registrar contenido.
3. Completar diagnóstico de contexto: medir contexto efectivo del runner por petición cuando la API lo permita; mantener 4096 mientras baste. No reducir controles de seguridad.
4. Completar revisión individual de findings reales en `pip/_vendor` y de advisories del placeholder Hermes; volver a revisar minimatch solo tras vencer la cuarentena oficial.
5. Resolver las licencias/atribuciones `NOASSERTION`, eSpeak y assets; no declarar autorización de redistribución mientras queden incertidumbres relevantes.
6. Ejecutar validaciones completas compatibles: suites raíz y focales, linters, escáneres y build/smoke AMD64 emulado si hay capacidad. No presentar AMD64 emulado como hardware real ni pruebas locales como CI hosted.
7. Mantener bloqueadas instalación Linux Mint/systemd, AMD64 físico, auditoría de seguridad 24/7, producción y conexión de cuentas; son validaciones posteriores obligatorias. No iniciar formalmente Fase 2 sin autorización.
8. Entorno cerrado y evidenciado en `.zaur/dev-evidence/20261213T-runtime-min-memory-flow/environment-close.txt`; restore temporal Ollama con `open -a Ollama`.

No se usaron datos personales, no se descargaron modelos y no se hizo push. Para retomar, comprobar primero `git status`, procesos, Docker y Ollama antes de ejecutar trabajo o cleanup.
