# ZAUR — punto de continuación

Actualizado: 2026-12-13 (Europe/Madrid).

## Estado confirmado

- Rama: `Fase_1C-Inferencia_local_real`.
- Base al iniciar esta ejecución: `848a67ab`; commit local nuevo: `06e76cf9 feat: add gated sqlite memory test profile`.
- No se hizo push, merge ni publicación.
- Docker Desktop está iniciado con autorización del usuario. El único contenedor activo observado fue `zaur-macos-isolated-hermes-1`. Imagen actual `sha256:ecdf6f11bd9e4e962cf8142ddb3fd17bb97bbcfaeb62e4da1faa4f09e001a585`.
- El servicio Ollama preexistía. `ollama ps` estaba vacío en el último chequeo; no se descargó ningún modelo.
- Suite raíz: 299 pasadas y 172 subpruebas. Regresión de memoria/aprobaciones/provider/contexto/streaming: 331 pasadas y 1 omitida. Suite perfil/contexto: 40 pasadas. Ruff, formato y escaneo de secretos pasaron.
- El chat normal y SQLite de solo lectura contestan en vivo con `qwen3.5:4b`, `custom`, fallback vacío y contexto 4096.
- `sqlite-approved` sigue bloqueado por `context-overflow`. El log registra `api_calls=1` y una respuesta de error local de 221 caracteres, pero no conserva `prompt_eval_count`, tamaño de prompt/schema ni `num_ctx` efectivo por solicitud. No es posible distinguir overflow real del contexto y discrepancia de plantilla solo con esta evidencia. `memory pending` devolvió 0; no hubo escritura SQLite. No declarar add/restart/recall/patch/remove validado ni repetir la solicitud antes de añadir telemetría numérica sanitizada.
- El árbol staged de `engine/` `6639c6581516f690b6f5bb48660116b6fbd6c22a` pasó el verificador Hermes: 28.203 archivos upstream, 198 exclusiones, 305 deltas, 44 normalizaciones CRLF, 28.226 archivos, cero diferencias inesperadas. Inventario SHA-256 `93c0ba2c2f53d5e9765a8d130db6085721c62bf7409d468650b3a1156741a056`. La firma del commit upstream sigue sin verificarse.
- Docker Scout generó SBOM actual de la imagen ARM64 (1.728 registros; 1.148 `NOASSERTION`) y SARIF de vulnerabilidades: 51 PURLs afectados, 175 advisory IDs únicos (40 altos, 86 medios, 17 bajos, 32 sin severidad). Node 26.12.1 está instalado, pero no se observó proceso Node en la inferencia; el perfil locked desactiva rutas de agente actuales que lo invocarían. npm/PNPM incluyen `tar@7.5.22`; la extracción de paquetes puede alcanzarlo cuando se ejecutan. Diez findings son sobre metadata placeholder `hermes-agent@0.0.0` y no se atribuyen al runtime sin revisar cada advisory. Evidencia bajo `.zaur/dev-evidence/20261213T-memory-approved-context-block/`.
- La cuarentena de `minimatch@11.0.9` vence `2026-12-14T19:39:15.988Z`; no actualizar ni eludirla antes.
- Cierre de esta ejecución: contenedor ZAUR detenido; no hubo contenedores activos antes de parar Docker Desktop; Ollama estaba sin modelos cargados y su job `gui/<uid>/com.ollama.ollama` se descargó temporalmente porque launchd lo relanzó tras la señal de parada. Se enviaron SIGTERM solo a los procesos exactos `Ollama` y `ollama`; dos comprobaciones finales no hallaron esos procesos ni listeners de ZAUR/Ollama/Docker. Para restaurar Ollama, abrir la app con `open -a Ollama`; no se cambió su configuración persistente de inicio.

## Cola obligatoria

1. **Investigar un bloqueo medible de memoria:** instrumentar solo conteos de tokens/prompt/schema, reserva de salida y `num_ctx` efectivo; mantener 4096 hasta demostrar necesidad. Después corregir, reconstruir y completar add → restart → conversación nueva/recall → patch → remove → no recall, scopes, errores, duplicados, conflictos, rechazo y caducidad.
2. **Resolver findings del SBOM:** revisar los 40 advisories altos por paquete/ruta y su alcanzabilidad; separar binarios instalados, herramientas invocables, paquetes OS y los findings del placeholder. No actualizar ni podar dependencias sin compatibilidad/regresiones; no tocar minimatch antes de su cuarentena.
3. **Validación final y commits:** documentación comparativa y actualización de estado listas para revisar; ejecutar diff, secret scan y `git diff --check`, hacer commits locales Conventional Commits. CI hosted sigue pendiente y no se autoriza push.
4. **Cierre del entorno:** detener ZAUR; comprobar `ollama ps` y descargar solo `qwen3.5:4b` si aparece; comprobar procesos/listeners dos veces; preservar otros proyectos. Cerrar Docker Desktop solo si no queda otro contenedor activo. Borrar únicamente el clone temporal `/private/tmp/open-instinct-research` y archives temporales exactos cuando ya no se necesiten.

Fase 1C continúa abierta. No se conectaron cuentas ni datos personales, no se descargaron modelos y la Fase 2 no se ha iniciado formalmente.
