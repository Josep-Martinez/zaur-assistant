# ADR 0001: Usar Hermes Agent como runtime

- **Estado:** Aceptada; ejecución del pin no validada en este entorno.
- **Fecha:** 2026-12-06.

## Contexto

Hermes ya implementa un loop de agente, registro de herramientas, CLI, gateway, sesiones, memoria, cron, MCP, plugins, skills y adaptadores. Reimplementar estas capas aumentaría duplicación y divergencia. ZAUR debe tener identidad e interfaz propias, pero no necesita otro motor de agente.

La release estable más reciente consultada es `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.

## Decisión

Usar esa versión como pin inicial y reutilizar las capacidades nativas que satisfagan política y permisos. Fijar tag más SHA, instalar desde su propio checkout y revisar todos los cambios en futuras actualizaciones. La instalación actual clona upstream y verifica el commit. La incorporación de un fork/mirror privado mediante submódulo se resuelve en ADR 0005 y sigue bloqueada por falta de URL/acceso y permisos de escritura al índice Git.

La modificación del núcleo está permitida cuando exista una necesidad técnica demostrable. Requiere análisis de dependencias, regresión contra upstream, justificación, licencia y registro del delta. Antes, probar configuración, plugin, skill o hook si aporta el mismo resultado con menos acoplamiento.

## Consecuencias

- La versión es estable y fijada, pero Hermes aún no se ejecutó en este workspace.
- Una configuración local puede ocultar herramientas al modelo, pero no restringe el proceso del SO.
- Actualización exige revisión de código, configuración, dependencias, advisories, pruebas y rollback.
- El código fuente no queda versionado en ZAUR hasta incorporar el espejo privado/submódulo.
