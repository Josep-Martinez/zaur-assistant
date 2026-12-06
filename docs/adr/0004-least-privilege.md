# ADR 0004: Permisos mínimos y operaciones limitadas

- **Estado:** Aceptada.
- **Fecha:** 2026-12-06.

## Contexto

ZAUR procesa correo, adjuntos, mensajes y páginas web potencialmente maliciosas. El acceso de escritura innecesario incrementa el impacto de una salida errónea o prompt injection.

## Decisión

- Correo Gmail/Outlook y Outlook Calendar son de solo lectura.
- Apple/iCloud Calendar empieza en lectura; crear/modificar requiere confirmación del usuario ligada a los detalles concretos de la acción.
- No exponer al agente shell, ejecución de código, delegación autónoma, escritura arbitraria de archivos, envío de correo, instalación de extensiones ni acceso general a archivos.
- Cada conector expone acciones estrechas, scopes mínimos, rutas/recursos allowlisted y validación determinista.

## Consecuencias

- Los scopes OAuth y las herramientas se auditan por acción, no solo por nombre de integración.
- Los filtros de Hermes son defensa en profundidad, no el límite OS.
- Algunas funciones se posponen hasta tener una autorización verificable y pruebas negativas.
