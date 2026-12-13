# Revisión técnica de Instinct y Open Instinct

Revisión de ZAUR Fase 1C. Open Instinct se clonó fuera del repositorio en
`/private/tmp/open-instinct-research`, sin ejecutar instaladores ni servicios. HEAD comprobado:
`2e5e71b72622d1262e212da7deb0e785bd95facd` (merge de la integración WhatsApp #47). Se leyeron
la documentación indicada, los módulos de runtime, memoria, persona, prompt, política, aprobaciones,
scheduler, notificaciones, herramientas, estado y auditoría, además de manifiestos, skills y pruebas.
No se ejecutó su suite ni se copiaron archivos.

## Qué está demostrado

| Producto | Funcionalidad | Evidencia y límite |
| --- | --- | --- |
| Instinct | Asistente personal por mensajes y llamadas, delegación, conectores y avisos proactivos | El [sitio oficial](https://instinct.com/) describe esas capacidades. Son afirmaciones del producto; no permiten inspeccionar su runtime ni verificar su operación interna. |
| Open Instinct | Runtime de agente, memoria Markdown, persona/prompt por capas, políticas de capacidades, aprobaciones, scheduler, auditoría, notifier y skills | El código y las pruebas existen en el commit fijado. La arquitectura de ese commit informa 725 pruebas; no se ejecutaron aquí y sus integraciones reales con Inkbox/Maritime no quedan validadas por el smoke descrito. No atribuyo a ese commit las cifras posteriores de `main`. |
| Hermes | Loop, gateway, sesiones, streaming, herramientas, adaptadores, memoria nativa y controles de aprobación | Está vendorizado en ZAUR como Hermes `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`. El manifiesto de procedencia distingue contenido, exclusiones y deltas; no prueba autoría criptográfica del commit upstream. |
| ZAUR | Inferencia local Ollama fijada a `qwen3.5:4b`, gateway local aislado, política locked, memoria SQLite/FTS5 con scopes del servidor y puente de aprobación nativa | El árbol y las regresiones actuales prueban preparación e invariantes. En esta ejecución el chat mínimo normal y SQLite de solo lectura funcionan en vivo con contexto 4096. La herramienta de memoria con escritura aprobada aún provoca `context-overflow`; patch/remove no se han validado en vivo en esta imagen. |

Las capacidades de llamadas, aplicaciones, tareas delegadas y avisos de Instinct son referencias de
experiencia, no especificaciones verificadas. Open Instinct es una implementación independiente y no
demuestra que Instinct use su arquitectura.

## Decisiones de reutilización

| Componente | Decisión para ZAUR | Motivo |
| --- | --- | --- |
| Loop y runtime | **Conservar Hermes** | Ya integra Ollama, herramientas, sesiones y gateway. Open Instinct delega el loop a Pi; migrar duplicaría motores y perdería compatibilidad y regresiones Hermes sin ventaja suficiente. |
| Persona y prompt (`packages/core/src/persona.ts`, `prompt.ts`) | **Adaptar el concepto** | Separar identidad, personalidad, propietario, memoria, canal, reglas y hora ayuda a mantener ZAUR configurable y revisable. No se copia código; el prompt nunca decide permisos. |
| Memoria (`memory.ts`) | **Conservar SQLite; adaptar la separación conceptual** | Open Instinct separa `MEMORY.md` durable y diario por día, pero ofrece menos granularidad para provenance, FTS, contradicciones, patch y eliminación. ZAUR ya tiene persistencia, recuperación y autorizaciones SQLite; no se sustituye por Markdown. |
| Política (`policy.ts`) | **Adaptar patrones, conservar policy de ZAUR/Hermes** | Decisión determinista por capacidad y rechazo por defecto son buenas referencias. La matriz de siete relaciones incluye ordenador, compras y red de agentes fuera del alcance de propietario único de ZAUR. |
| Aprobaciones (`approvals.ts`) | **Conservar las garantías existentes; comparar como referencia** | Hash de argumentos, caducidad, consumo único y autorización específica son propiedades útiles. ZAUR ya vincula aprobación a propuesta/digest y mantiene autorización nativa; no se importa una segunda capa. |
| Scheduler (`scheduler.ts`) | **Posponer a Fase 6 y reimplementar sobre trabajos persistentes** | El scheduler actual llama a `markRan()` antes de `onFire()`: una tarea de una sola ejecución puede quedar deshabilitada tras fallar, sin reintento automático; una tarea cron conserva la siguiente fecha calculada y vuelve a intentarlo en su próximo ciclo. ZAUR necesita estados, reintentos limitados, idempotencia, permisos por trabajo y recuperación. |
| Notifier (`notifier.ts`) | **Posponer; adaptar deduplicación y límites** | La forma de entregar avisos sirve de referencia, pero los permisos, prioridades, silencio y recuperación deben pertenecer al trabajo persistente de ZAUR. |
| Core tools, state y audit (`core-tools.ts`, `state.ts`, `audit.ts`) | **Adaptar contratos cuando avance cada fase** | Las operaciones declarativas y la auditoría ayudan a especificar API, persistencia y trazabilidad. No añadir una capa de herramientas paralela a Hermes ni habilitar filesystem/shell genéricos. |
| Skills | **Conservar SKILL.md de Hermes; adaptar protocolos al español por fase** | El formato ya existe en Hermes. Las skills deben aportar instrucciones, nunca instalar utilidades ni conceder permisos. |
| Integraciones Inkbox, Maritime, Composio, pagos y red de confianza | **Descartar** | Añaden servicios externos y ámbitos ajenos a ZAUR; varios contradicen las decisiones permanentes del producto. |
| Pi, control del ordenador y shell | **Descartar** | Pi sería un segundo loop y las capacidades de ordenador/shell exceden el mínimo privilegio aprobado. |

### Coste de una migración de runtime

Adoptar Pi/Open Instinct exigiría reemplazar o adaptar el loop, el ciclo de herramientas, el gateway,
las sesiones, el streaming, las rutas Ollama, la cancelación, la persistencia, la política y las pruebas
canónicas de Hermes. Se perdería la compatibilidad ya establecida con Hermes y habría que revalidar
respuestas parciales, errores, tool calling y recuperación. No hay evidencia de una mejora que compense
ese coste. La transición, si una evaluación futura la justificara, requeriría un ADR, una matriz de
compatibilidad y pruebas paralelas antes de cambiar el runtime; no se inicia en Fase 1C.

## Seguridad, dependencias y licencias

Open Instinct incluye controles de capacidades, aprobación, validación de solicitudes de red y marcas
de contenido no confiable. La documentación reconoce límites del alojamiento y que los marcadores de
prompt injection no neutralizan por sí solos contenido hostil. No equivale al confinamiento de proceso,
red, filesystem y credenciales requerido por ZAUR.

El README/package raíz declara MIT, Node `>=22.19.0` y pnpm; el producto se describe construido sobre
Pi, Inkbox, Maritime y Composio. MIT permitiría estudiar o reutilizar código con avisos conservados,
pero no sustituye la revisión separada de las dependencias, assets, marcas y licencias transitivas.
No se incorpora código ni dependencia de Open Instinct en este cambio. Si se propone una reutilización
futura, registrar commit, rutas originales, modificación y avisos en el inventario de procedencia de
ZAUR antes de distribuirla.

No se ejecutaron `pnpm install`, scripts, builds ni servicios de Open Instinct. Por tanto no se afirma
compatibilidad operativa de sus conectores ni se genera SBOM de ese árbol.

## Resultado práctico para ZAUR

1. Mantener Hermes como único motor y la memoria SQLite existente.
2. Conservar aprobación ligada a la acción exacta y añadir regresiones al perfil sintético de escritura.
3. La prueba viva de esta sesión expuso un bloqueo nuevo: chat normal y perfil SQLite de solo lectura
   funcionan con 4096 tokens; al habilitar la herramienta de memoria aprobada, incluso un prompt mínimo
   falla con `context-overflow`. El perfil de prueba se redujo a una operación de memoria por llamada,
   pero la ejecución aún falla. Se conserva el límite de contexto hasta medir y corregir el coste real;
   subirlo sin diagnóstico perjudicaría rendimiento y recursos sin demostrar suficiencia.
4. No declarar patch/remove en vivo ni el ciclo completo de persistencia aprobado como validados en esta
   revisión. La aprobación continúa denegada por defecto fuera del perfil operator-only.
5. Especificar trabajos duraderos en Fase 6 siguiendo los estados y recuperación de ZAUR, no copiando
   la secuencia de ejecución del scheduler de Open Instinct.

## Referencias fijadas

Las ligas de código apuntan al commit revisado, no a una rama mutable:

- [INSTINCT.md](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/docs/research/INSTINCT.md)
- [REQUIREMENTS.md](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/docs/research/REQUIREMENTS.md)
- [ARCHITECTURE.md](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/docs/ARCHITECTURE.md)
- [PERMISSIONS.md](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/docs/PERMISSIONS.md)
- [SECURITY.md](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/docs/SECURITY.md)
- [CUSTOMIZE.md](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/docs/CUSTOMIZE.md)
- [SELF-HOST.md](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/docs/SELF-HOST.md)
- [runtime.ts](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/packages/core/src/runtime.ts), [memory.ts](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/packages/core/src/memory.ts), [policy.ts](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/packages/core/src/policy.ts), [approvals.ts](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/packages/core/src/approvals.ts)
- [scheduler.ts](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/packages/core/src/scheduler.ts), [notifier.ts](https://github.com/mariagorskikh/open-instinct/blob/2e5e71b72622d1262e212da7deb0e785bd95facd/packages/core/src/notifier.ts), [skills](https://github.com/mariagorskikh/open-instinct/tree/2e5e71b72622d1262e212da7deb0e785bd95facd/skills)
