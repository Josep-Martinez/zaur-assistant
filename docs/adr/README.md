# Architecture Decision Records (ADR)

Los ADR registran decisiones de largo plazo. `Aceptada` significa que guía el diseño, no que la implementación esté terminada. Los detalles marcados como “prueba pendiente” no deben darse por resueltos por agentes futuros.

| ID | Decisión | Estado |
| --- | --- | --- |
| [0001](0001-use-hermes-runtime.md) | Usar Hermes como runtime de agente upstream | Aceptada; versión exacta pendiente |
| [0002](0002-local-inference-only.md) | IA local como única ruta de inferencia | Aceptada |
| [0003](0003-native-linux-production.md) | Producción nativa Linux; Docker solo dev/test | Aceptada; confinamiento pendiente |
| [0004](0004-least-privilege.md) | Permisos mínimos y operaciones de solo lectura por defecto | Aceptada |

Crear ADR nuevo cuando cambie runtime, frontera de seguridad, persistencia, método de instalación, permisos externos, soporte de plataforma o modelo de datos relevante.
