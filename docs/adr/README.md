# Architecture Decision Records

Los ADR registran decisiones estables. Una decisión aceptada no prueba que la implementación esté completa; las restricciones de prueba se indican en cada documento.

| ID | Decisión | Estado |
| --- | --- | --- |
| [0001](0001-use-hermes-runtime.md) | Reutilizar Hermes como runtime y fijar un pin | Aceptada; conversación, tool call y memoria léxica de prueba mediante Engine local aislado comprobados. Producción Linux y matriz completa pendientes |
| [0002](0002-local-inference-only.md) | Inferencia exclusivamente local en Ollama | Aceptada; Qwen 3.5 4B respondió mediante ZAUR con provider custom/fallback vacío; cloud-off y loopback en esta ejecución. Egress productivo pendiente |
| [0003](0003-native-linux-production.md) | Producción nativa Linux, Docker solo dev/test | Aceptada; confinamiento sin validar |
| [0004](0004-least-privilege.md) | Permisos mínimos y efectos autorizados | Aceptada |
| [0005](0005-hermes-source-management.md) | Propuesta histórica de espejo Hermes y submódulo | Supersedida por ADR 0007 |
| [0006](0006-zaur-webapp-boundary.md) | UI propia y frontera local-only con Hermes Webapp | Aceptada; UI no implementada, validación de red pendiente |
| [0007](0007-vendor-hermes-source.md) | Incorporar Hermes como fuente vendorizada en `engine/` | Snapshot actual limpio HEAD base `a556171` + cambios locales: 303 deltas, 28.225 archivos, cero diferencias inesperadas; firma no verificada. Licencias/SBOM y CI remoto pendientes |
| [0008](0008-local-sqlite-memory.md) | Memoria local SQLite con autorización explícita | Aceptada experimentalmente: añadido sintético aprobado y recuperado por FTS5; schema auxiliar live validado con Qwen; semántica y update/delete operativos pendientes |

Crear ADR cuando cambie runtime, fuente/actualización, frontera de seguridad, persistencia, método de instalación, permisos externos o arquitectura de interfaz.
