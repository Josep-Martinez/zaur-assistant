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
- Las pruebas deben detectar configuración de proveedor remoto y fallos de Ollama sin fallback.
