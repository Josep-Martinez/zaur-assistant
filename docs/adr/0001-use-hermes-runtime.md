# ADR 0001: Usar Hermes Agent como runtime

- **Estado:** Aceptada; runtime v0.23.6 validado parcialmente en Docker con modo mock. Inferencia directa Ollama local pasó en macOS; el relay Docker al host falló por bind loopback. La auditoría de rutas/plugins y el confinamiento efectivo siguen pendientes.
- **Fecha:** 2026-12-06.

## Contexto

Hermes ya implementa un loop de agente, registro de herramientas, CLI, gateway, sesiones, memoria, cron, MCP, plugins, skills y adaptadores. Reimplementar estas capas aumentaría duplicación y divergencia. ZAUR debe tener identidad e interfaz propias, pero no necesita otro motor de agente.

La release estable más reciente consultada es `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.

## Decisión

Usar esa versión como pin inicial y reutilizar las capacidades nativas que satisfagan política y permisos. Fijar tag más SHA y distribuir el código como archivos normales bajo `engine/`, según ADR 0007. No depender de una descarga de Hermes upstream durante la instalación ni actualizar el motor automáticamente. Las actualizaciones serán backports manuales con revisión, pruebas y rollback.

La modificación del núcleo está permitida cuando exista una necesidad técnica demostrable. Requiere análisis de dependencias, regresión contra upstream, justificación, licencia y registro del delta. Antes, probar configuración, plugin, skill o hook si aporta el mismo resultado con menos acoplamiento.

## Consecuencias

- El árbol fuente está incorporado bajo `engine/`; el verificador local pasa contra su línea base con CRLF normalizado. Hermes se ejecutó en Docker y respondió al relay mock; el pin upstream no tiene firma verificada.
- Una configuración local puede ocultar herramientas al modelo, pero no restringe el proceso del SO.
- Actualización exige revisión de código, configuración, dependencias, advisories, pruebas y rollback.
- El instalador local usa el árbol incorporado y evita clonar Hermes; se ejecutó en build Docker y pasó la ruta idempotente, pero instalación limpia y ciclo de vida nativo siguen pendientes. Requiere descargar dependencias fijadas.
