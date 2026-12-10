# ADR 0002: Inferencia exclusivamente local

- **Estado:** Aceptada.
- **Fecha:** 2026-12-06.

## Contexto

El requisito es privado y autohospedado, sin APIs comerciales de IA ni fallback cloud. Desarrollo utiliza Ollama en macOS; producción utilizará Ollama local en Linux.

## Decisión

Ollama local es la única ruta de inferencia. No configurar proveedor remoto, proxy de modelos, AI Gateway, respaldo cloud ni failover automático. Búsqueda web, correo y mensajería pueden comunicarse con sus servicios ordinarios, pero esa comunicación no autoriza a enviarles prompts ni contenidos para inferencia.

## Consecuencias

- Si Ollama no está disponible, la operación de IA falla con explicación; tareas deterministas pueden seguir funcionando.
- Selección de modelo, cuantización, contexto y concurrencia requiere benchmark en el hardware destino.
- La política cubre todas las rutas de inferencia, incluidos proveedores/modelos auxiliares, clasificadores y llamadas de resumen. En el SHA fijado, el proveedor principal explícito `custom` más `fallback_providers: []` bloquea la cadena built-in de descubrimiento cloud para auxiliares `auto`. El runtime de imagen y la sesión real host-local ZAUR→Hermes→Ollama resolvieron `http://127.0.0.1:11434/v1`, sin fallback; egress de producción, acceso desde segundo dispositivo y relay Compose siguen sin validarse.
- Ollama macOS v0.40.21 permite desactivar cloud con `disable_ollama_cloud: true` en `~/.ollama/server.json`; se verificó en el código oficial del tag y, tras reiniciar la aplicación, el log del servidor confirmó cloud desactivado. En el host de desarrollo el archivo creado tiene modo 0600 y el listener observado sigue en IPv4 loopback. Esta configuración de usuario no demuestra aislamiento de red para el motor ni sustituye la configuración explícita del servicio Ollama de producción.
- Las pruebas deben detectar URL de proveedor no local, intentos auxiliares a proveedores comerciales y fallos de Ollama sin fallback. Complementar la lectura de configuración con bloqueo/observación de egress y pruebas negativas en el runtime exacto.

## Evidencia experimental (2026-12-07)

El cliente RPC temporal de ZAUR completó turnos del gateway Hermes con `provider=custom`, `model=qwen3.5:4b` y `fallback_model=null`. El proceso servidor Ollama se inició con `OLLAMA_NO_CLOUD=1`, enlazado a `127.0.0.1:11434`; su log reportó la nube desactivada. Un fallo de conexión a Ollama produjo reintentos únicamente hacia la ruta local y terminó por timeout/cancelación del cliente; no se configuró proveedor remoto. Bajo el perfil Seatbelt usado para esta prueba, el intento de socket a IP externa devolvió `EPERM`.

La evidencia demuestra el camino local en este experimento y no cambia la decisión. No valida el confinamiento nativo de macOS, el egress del sistema operativo en producción, la instalación de Linux, la accesibilidad desde un segundo dispositivo ni la conexión Ollama desde Compose. No inferir el entorno de una aplicación Ollama gestionada por el usuario a partir de este proceso temporal controlado.
