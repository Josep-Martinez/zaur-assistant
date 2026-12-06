# ADR 0005: Gestionar el código fuente de Hermes

- **Estado:** Supersedida por [ADR 0007](0007-vendor-hermes-source.md).
- **Fecha:** 2026-12-06.

## Contexto histórico

Esta propuesta se escribió cuando ZAUR era un repositorio privado y el objetivo era modificar Hermes conservando un remoto downstream privado. Advertía correctamente que un fork de GitHub no se puede convertir en privado, pero su supuesto sobre la privacidad futura de ZAUR ya no aplica: ZAUR será público y open source.

## Alternativas evaluadas entonces

| Alternativa | Ventajas | Costes/riesgos |
| --- | --- | --- |
| Fork público GitHub + submódulo | Vínculo de fork y flujo GitHub upstream directo | Añade un segundo repositorio y un submódulo; no cumple el requisito actual de repositorio único |
| Espejo privado separado + submódulo | Historial separado y pin visible como gitlink | Requiere segundo repositorio, credenciales y acceso de CI; no cumple el requisito actual |
| Git subtree en ZAUR privado | Un solo clone y posibilidad de portar cambios | Conserva complejidad de import/export de historial y mezcla ciclos de vida; no se requiere con la nueva estrategia |
| Clonar upstream al instalar | No añade fuente al checkout | Requiere upstream y red durante la instalación; no permite distribuir cambios de ZAUR dentro del checkout |

La comparación y el procedimiento que proponía un espejo privado/submódulo quedan archivados como razonamiento histórico, no como instrucciones vigentes. No ejecutar el procedimiento antiguo.
