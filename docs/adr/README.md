# Architecture Decision Records

Los ADR registran decisiones estables. Una decisión aceptada no prueba que la implementación esté completa; las restricciones de prueba se indican en cada documento.

| ID | Decisión | Estado |
| --- | --- | --- |
| [0001](0001-use-hermes-runtime.md) | Reutilizar Hermes como runtime y fijar un pin | Aceptada; la inferencia documentada es histórica. Suite/regresiones y builds/smokes ARM64 y AMD64 emulado pasan en la continuación; confinamiento nativo y ciclo de vida persistente pendientes |
| [0002](0002-local-inference-only.md) | Inferencia exclusivamente local en Ollama | Aceptada; la conversación Hermes→Ollama documentada es histórica. El servidor GUI actual reporta `OLLAMA_NO_CLOUD=0`; inferencia actual bloqueada. Relay Compose y egress productivo pendientes |
| [0003](0003-native-linux-production.md) | Producción nativa Linux, Docker solo dev/test | Aceptada; confinamiento sin validar |
| [0004](0004-least-privilege.md) | Permisos mínimos y efectos autorizados | Aceptada |
| [0005](0005-hermes-source-management.md) | Propuesta histórica de espejo Hermes y submódulo | Supersedida por ADR 0007 |
| [0006](0006-zaur-webapp-boundary.md) | UI propia y frontera local-only con Hermes Webapp | Aceptada; UI no implementada, validación de red pendiente |
| [0007](0007-vendor-hermes-source.md) | Incorporar Hermes como fuente vendorizada en `engine/` | Verificación del archive limpio HEAD `3d724ab`: 71 deltas, 28.336 archivos; firma no verificada. Esta continuación actualizó hashes de tres deltas estilísticos, pero el verificador no comparó el árbol vivo por artefactos ignorados en `engine/`; revalidar en archive limpio. Licencias/SBOM, CI remoto y lifecycle nativo pendientes |

Crear ADR cuando cambie runtime, fuente/actualización, frontera de seguridad, persistencia, método de instalación, permisos externos o arquitectura de interfaz.
