# ADR 0001: Usar Hermes Agent como runtime

- **Estado:** Aceptada; runtime v0.23.6 validado en Docker ARM64 y mediante inferencia experimental host-local ZAUR→Hermes→Ollama→Qwen. La imagen de 1B pasó build/smoke y una inspección aislada del `PluginManager` descubrió 55 manifests y no importó/inicializó plugins generales. Por separado, `tools.show` del gateway host-local real devolvió cero schemas y la conexión completó sesiones con `custom`, modelo `qwen3.5:4b` y fallback vacío. Instalación nativa limpia experimental pasó desde `git archive`; el ciclo de vida persistente, el confinamiento nativo, memoria/herramientas y recuperación completa siguen pendientes.
- **Fecha:** 2026-12-06.

## Contexto

Hermes ya implementa un loop de agente, registro de herramientas, CLI, gateway, sesiones, memoria, cron, MCP, plugins, skills y adaptadores. Reimplementar estas capas aumentaría duplicación y divergencia. ZAUR debe tener identidad e interfaz propias, pero no necesita otro motor de agente.

La release estable más reciente consultada es `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.

## Decisión

Usar esa versión como pin inicial y reutilizar las capacidades nativas que satisfagan política y permisos. Fijar tag más SHA y distribuir el código como archivos normales bajo `engine/`, según ADR 0007. No depender de una descarga de Hermes upstream durante la instalación ni actualizar el motor automáticamente. Las actualizaciones serán backports manuales con revisión, pruebas y rollback.

La modificación del núcleo está permitida cuando exista una necesidad técnica demostrable. Requiere análisis de dependencias, regresión contra upstream, justificación, licencia y registro del delta. Antes, probar configuración, plugin, skill o hook si aporta el mismo resultado con menos acoplamiento.

## Consecuencias

- El árbol fuente está incorporado bajo `engine/`; el verificador local pasa contra su línea base con CRLF normalizado. Hermes se ejecutó en Docker y respondió al relay mock; el pin upstream no tiene firma verificada.
- Una configuración local puede ocultar herramientas al modelo, pero no restringe el proceso del SO. El smoke Docker probó controles del contenedor de desarrollo, no aislamiento frente a contenido hostil en Linux/macOS nativo.
- Actualización exige revisión de código, configuración, dependencias, advisories, pruebas y rollback.
- El instalador local usa el árbol incorporado y evita clonar Hermes. Build/smoke ARM64 e instalación experimental limpia en macOS desde `git archive` pasaron; esta última descarga bootstraps y dependencias fijadas. El gateway inició bajo Seatbelt temporal para una conversación real con Ollama; ese perfil no prueba confinamiento suficiente ni ciclo de vida persistente. El launcher administrativo mantiene `start`/`restart` cerrados.
