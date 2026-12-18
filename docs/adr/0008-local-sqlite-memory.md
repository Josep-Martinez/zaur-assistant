# ADR 0008: Memoria local y explícitamente autorizada

- **Estado:** Aceptada para implementación experimental; recuperación y mutaciones live siguen parcialmente validadas.
- **Fecha:** 2026-12-09; actualización de evidencia 2026-12-14.

## Contexto

El historial de Hermes conserva conversaciones, pero no equivale a memoria duradera y recuperable de ZAUR. ZAUR necesita estado local separado del proveedor de inferencia, límites de almacenamiento, separación por identidad y autorización determinista para mutaciones. El desarrollo de esta fase solo puede usar recuerdos sintéticos en un volumen desechable.

## Decisión

- Usar SQLite local bajo el estado de ZAUR, con FTS5 para recuperación léxica acotada. No declarar búsqueda semántica y no añadir un servicio externo de embeddings.
- Derivar un scope opaco desde rutas e identidad de perfil/usuario confiables del servidor. El modelo y el contenido recordado no pueden seleccionar identidad, scope ni permisos.
- Mantener el proveedor Hermes de ZAUR read-only: prefetch acotado y salida explícitamente etiquetada como dato no confiable, nunca como instrucción ni autorización.
- En perfil locked local del propietario, prefetch read-only se permite automáticamente aunque Hermes omita memoria por `skip_memory`; se activa únicamente el proveedor `zaur_sqlite`, sin schemas de herramientas y bajo scope local canónico. Esto no añade una capacidad de escritura ni altera autorización.
- No guardar automáticamente cada turno. En el perfil experimental, una escritura queda en el mecanismo de aprobación nativo de Hermes; una acción local del operador ligada a un digest exacto autoriza un añadido acotado a SQLite.
- El perfil de pruebas está desactivado por defecto y solo usa datos sintéticos. El modo normal no expone schemas de herramientas. No habilitar memoria de usuario real hasta completar confinamiento OS, autorización, recuperación y controles de privacidad.
- El storage layer aplica autorización por mutación. El perfil experimental valida cada escritura con el gate nativo y digest exacto; las operaciones se contrastan directamente con SQLite y FTS5. Esto no autoriza guardar automáticamente turnos ni hace que el modelo pueda aprobarse a sí mismo.
- Las preguntas de asiento reconocidas por el resolver local pueden obtener una respuesta determinista de solo lectura desde registros de perfil aprobados. Si no hay dato, hay conflicto o el almacén no está disponible, el resolver se abstiene en vez de pedir a Qwen que complete la respuesta. Esta ruta es acotada y no representa recuperación natural general.
- Para peticiones reconocidas de cambio de memoria, ZAUR retiene la respuesta en streaming hasta revisar el resultado del tool Hermes `memory`. `staged=true` solo permite decir que hay una propuesta pendiente; un resultado fallido, una llamada ausente o un turno incompleto no se presenta como operación realizada. Esta defensa no reemplaza el gate de autorización ni escribe en la base.

## Flujo y límites

```mermaid
flowchart LR
    HUMAN[Operador] -->|aprueba ID + SHA-256| HERMES[Comando de aprobación Hermes]
    HERMES -->|callback de añadido aprobado| SQLITE[(SQLite / FTS5)]
    ENGINE[Conversación Hermes] -->|consulta acotada| PROVIDER[Provider read-only]
    PROVIDER -->|coincidencias léxicas, datos no confiables| ENGINE
```

La SQLite local proporciona persistencia y recuperación léxica, no comprensión semántica. El provider selecciona como máximo cinco registros dentro de un prefijo de contexto acotado y puede expandir un conjunto pequeño de alias de consulta. El prompt instruye al modelo a usar un hecho pertinente como evidencia y a no inventar memoria desconocida; no es una frontera de autorización. Una instrucción maliciosa almacenada sigue siendo contenido no confiable y no puede cambiar políticas.

## Consecuencias y criterios pendientes

- En la imagen ARM64 `bd6d4ede` se aprobó un add sintético, se recuperó desde una pregunta parafraseada con cero tokens Qwen y se aprobó el borrado; SQLite y FTS5 quedaron sin filas activas, `quick_check=ok`, y tras reiniciar el resolver se abstuvo. Se probó también que una propuesta guardada como `target=user` no se borra al fallar Qwen con `target=memory`.
- En esta imagen Qwen propuso `add` en vez de `patch` para cambiar ventana a pasillo y eligió el target incorrecto; las propuestas se rechazaron. Una actualización natural no se considera resuelta aunque el almacenamiento y sus transacciones admitan patch.
- Una evaluación pequeña anterior de recuperación léxica obtuvo 24/24 in-sample, 12/12 holdout y 4/4 sin resultados; generación Qwen respondió 6/6 preguntas conocidas con un único hecho, más 3/3 repeticiones. El nuevo recorrido live añade un solo hecho sintético y no demuestra el umbral representativo del 90 %.
- La identidad local canónica se comparte entre CLI y gateway local; identificadores de usuarios remotos siguen separados. Los casos de regresión prueban que los recuerdos de otro scope no aparecen.
- La prueba de JSON Schema pasó en una ruta auxiliar de títulos. No implica una API general ni reemplaza pruebas de respuestas inválidas/incompletas y validación antes de acciones.
- La cancelación controlada RPC durante inferencia dejó recibo terminal `interrupted` y sesión posterior operativa. Ctrl-C del host dejó health colgado hasta reiniciar Compose; la limpieza de cancelación durante `prompt.submit` tiene cobertura unitaria, aún sin la misma carrera live.
- La matriz integrada de fallos SQLite/timeout/Ollama/modelo/concurrencia sigue pendiente. La base sintética debe eliminarse al cerrar pruebas.
- Producción requerirá las mismas tablas/migraciones, pero un path persistente, backups/restauración, permisos de usuario de servicio y controles Linux validados en Fase 2; no se declara apta para datos personales.

## Evidencia

- Pruebas de storage/provider/aprobación: `.zaur/dev-evidence/20261209T-session-memory-tools-streaming/hermes-memory-runtime-final-rerun.log`.
- Recuperación tras aprobación y reinicio: `.zaur/dev-evidence/20261209T-session-memory-tools-streaming/live-memory-provider-retrieval-after-current-approval.json` y `live-memory-recall-current-image-sanitized.json`.
- Intento negativo: el texto del modelo que afirmó haber guardado algo no creó llamada ni escritura: `live-memory-claim-negative-current-image.json`.
