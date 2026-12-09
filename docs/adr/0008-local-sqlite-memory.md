# ADR 0008: Memoria local y explícitamente autorizada

- **Estado:** Aceptada para la implementación experimental; criterios de memoria de largo plazo siguen parciales.
- **Fecha:** 2026-12-09.

## Contexto

El historial de Hermes conserva conversaciones, pero no equivale a memoria duradera y recuperable de ZAUR. ZAUR necesita estado local separado del proveedor de inferencia, límites de almacenamiento, separación por identidad y autorización determinista para mutaciones. El desarrollo de esta fase solo puede usar recuerdos sintéticos en un volumen desechable.

## Decisión

- Usar SQLite local bajo el estado de ZAUR, con FTS5 para recuperación léxica acotada. No declarar búsqueda semántica y no añadir un servicio externo de embeddings.
- Derivar un scope opaco desde rutas e identidad de perfil/usuario confiables del servidor. El modelo y el contenido recordado no pueden seleccionar identidad, scope ni permisos.
- Mantener el proveedor Hermes de ZAUR read-only: prefetch acotado y salida explícitamente etiquetada como dato no confiable, nunca como instrucción ni autorización.
- No guardar automáticamente cada turno. En el perfil experimental, una escritura queda en el mecanismo de aprobación nativo de Hermes; una acción local del operador ligada a un digest exacto autoriza un añadido acotado a SQLite.
- El perfil de pruebas está desactivado por defecto y solo usa datos sintéticos. El modo normal no expone schemas de herramientas. No habilitar memoria de usuario real hasta completar confinamiento OS, autorización, recuperación y controles de privacidad.
- El storage layer tiene operaciones CRUD con callback de autorización por mutación, pero el flujo operativo validado hoy sincroniza solo añadidos aprobados; actualización/borrado como capacidades de runtime requieren una política e interfaz autorizadas independientes.

## Flujo y límites

```mermaid
flowchart LR
    HUMAN[Operador] -->|aprueba ID + SHA-256| HERMES[Comando de aprobación Hermes]
    HERMES -->|callback de añadido aprobado| SQLITE[(SQLite / FTS5)]
    ENGINE[Conversación Hermes] -->|consulta acotada| PROVIDER[Provider read-only]
    PROVIDER -->|coincidencias léxicas, datos no confiables| ENGINE
```

La SQLite local proporciona persistencia y recuperación léxica, no comprensión semántica. El límite de 4096 tokens de contexto no determina la capacidad de almacenamiento: el provider selecciona como máximo cinco registros dentro de un prefijo de contexto acotado. Una instrucción maliciosa almacenada sigue siendo contenido no confiable y no puede cambiar políticas.

## Consecuencias y criterios pendientes

- La imagen Docker experimental conserva el mismo archivo SQLite durante reinicios y el perfil de desarrollo probó un añadido aprobado, recuperación FTS5 y respuesta de Qwen posterior al reinicio.
- El scope divide perfiles autenticados; búsqueda FTS usa tokens controlados y parámetros SQL, con límite de resultados. La prueba live actual es de recuperación léxica, no semántica.
- CRUD está cubierto a nivel del storage API y cada mutación requiere callback; el runtime actual no ofrece update/delete al modelo ni al usuario mediante una API de producto.
- No se ha ejecutado una respuesta Qwen real con JSON Schema ni la matriz completa de errores de disco/SQLite. La base sintética debe eliminarse al cerrar pruebas.
- Producción requerirá las mismas tablas/migraciones, pero un path persistente, backups/restauración, permisos de usuario de servicio y controles Linux validados en Fase 2; no se declara apta para datos personales.

## Evidencia

- Pruebas de storage/provider/aprobación: `.zaur/dev-evidence/20261209T-session-memory-tools-streaming/hermes-memory-runtime-final-rerun.log`.
- Recuperación tras aprobación y reinicio: `.zaur/dev-evidence/20261209T-session-memory-tools-streaming/live-memory-provider-retrieval-after-current-approval.json` y `live-memory-recall-current-image-sanitized.json`.
- Intento negativo: el texto del modelo que afirmó haber guardado algo no creó llamada ni escritura: `live-memory-claim-negative-current-image.json`.
