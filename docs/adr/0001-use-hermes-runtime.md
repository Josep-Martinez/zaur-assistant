# ADR 0001: Usar Hermes Agent como runtime

- **Estado:** Aceptada; runtime v0.23.6 se probó en el perfil Docker aislado macOS y realizó inferencia real local con `qwen3.5:4b`. En la imagen de desarrollo actual, la herramienta sintética de suma se solicitó y despachó mediante allowlist; SQLite guardó un recuerdo solo tras aprobación nativa del operador y se recuperó léxicamente tras reinicio. Esto no valida confinamiento Linux de producción, memoria semántica, gestión de recuerdo desde UI, esquema live ni la matriz completa de recuperación.
- **Fecha:** 2026-12-06.

## Contexto

Hermes ya implementa un loop de agente, registro de herramientas, CLI, gateway, sesiones, memoria, cron, MCP, plugins, skills y adaptadores. Reimplementar estas capas aumentaría duplicación y divergencia. ZAUR debe tener identidad e interfaz propias, pero no necesita otro motor de agente.

La release estable más reciente consultada es `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.

## Decisión

Usar esa versión como pin inicial y reutilizar las capacidades nativas que satisfagan política y permisos. Fijar tag más SHA y distribuir el código como archivos normales bajo `engine/`, según ADR 0007. No depender de una descarga de Hermes upstream durante la instalación ni actualizar el motor automáticamente. Las actualizaciones serán backports manuales con revisión, pruebas y rollback.

La modificación del núcleo está permitida cuando exista una necesidad técnica demostrable. Requiere análisis de dependencias, regresión contra upstream, justificación, licencia y registro del delta. Antes, probar configuración, plugin, skill o hook si aporta el mismo resultado con menos acoplamiento.

## Consecuencias

- El árbol fuente está incorporado bajo `engine/`; el snapshot actual pasa el cotejo de contenido/rutas/modos con los deltas declarados y CRLF normalizado. El pin upstream no tiene firma verificable.
- Una configuración local puede ocultar herramientas al modelo, pero no restringe el proceso del SO. El smoke Docker probó controles del contenedor de desarrollo, no aislamiento frente a contenido hostil en Linux/macOS nativo.
- Actualización exige revisión de código, configuración, dependencias, advisories, pruebas y rollback.
- El instalador experimental local usa el árbol incorporado y evita clonar Hermes. `./zaur macos install/start/status/health/chat/restart/stop` pasaron en contenedor de desarrollo con red deshabilitada y broker de inferencia por stdio; no es una instalación nativa persistente ni valida Linux de producción.
