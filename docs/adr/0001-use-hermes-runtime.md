# ADR 0001: Usar Hermes como runtime de agente

- **Estado:** Aceptada como dirección; pin y validación de seguridad pendientes.
- **Fecha:** 2026-12-06.

## Contexto

Hermes ya ofrece runtime, registro de herramientas, sesiones, memoria, cron, MCP y adaptadores de mensajería. Reimplementar estas áreas aumentaría mantenimiento y divergencia upstream. El usuario ha elegido Hermes como motor de ZAUR.

## Decisión

Integrar Hermes upstream como runtime fijado a una release/commit exactos. Reusar primero sus capacidades; adaptar configuración y añadir conectores/políticas ZAUR solo ante una brecha probada. No mantener fork ni modificar core salvo una excepción documentada y aprobada.

## Consecuencias

- Actualizaciones requieren revisión de cambios y advisories.
- Los nombres y opciones deben verificarse contra el pin elegido.
- No implica que todos los toolsets/gateways sean apropiados o seguros para ZAUR.
- La prueba de confinamiento nativo es requisito previo para datos reales.
