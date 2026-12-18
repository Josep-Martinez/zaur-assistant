# Revisión técnica e incorporación funcional de Open Instinct

Revisión de ZAUR Fase 1C. Open Instinct se inspeccionó en un clone temporal fuera de ZAUR, en
`2e5e71b72622d1262e212da7deb0e785bd95facd` (merge de la integración WhatsApp #47). Se leyeron
los módulos de runtime, memoria, persona, prompt, política, aprobaciones, scheduler, notificaciones,
herramientas, estado y auditoría, además de documentación, manifiestos, skills y pruebas. No se
ejecutaron instaladores, dependencias, cuentas ni servicios de Open Instinct. En esta revisión se
implementaron cambios propios de ZAUR para prefetch natural de recuerdos locales y respuestas
apoyadas en hechos recuperados. No se copió código fuente de Open Instinct ni se añadió dependencia.

El proyecto sigue en `Fase_1C-Inferencia_local_real`.

**Actualización 16 dic:** el prefetch de memoria ZAUR reconoce peticiones explícitas de editar/borrar una preferencia de asiento y recupera solo registros aprobados del mismo scope SQLite; la aprobación nativa digest-bound controla cada escritura. No se copió código ni se añadió dependencia Open Instinct. En la imagen exacta `c2e4fc93`, Ollama real creó una propuesta sintética aprobada, tras reinicio recuperó la preferencia con una pregunta parafraseada y borró el recuerdo tras una solicitud inequívoca. Una corrección a pasillo siguió generando `add` en lugar de `patch`; se rechazó. El primer intento de borrar propuso un `patch` que conservaba el dato; se rechazó. Un `remove` sí se aprobó, pero el modelo también generó una propuesta duplicada, igualmente rechazada. Tras limpieza, SQLite/FTS5 quedaron vacíos y el modelo se abstuvo. La mutación natural y la deduplicación siguen siendo bloqueos. Evidencia: `.zaur/dev-evidence/20261216T-final-c2e4fc93/RESULTS.md`.

## Qué está demostrado

| Producto | Funcionalidad | Evidencia y límite |
| --- | --- | --- |
| Instinct | Asistente personal por mensajes y llamadas, delegación, conectores y avisos proactivos | El [sitio oficial](https://instinct.com/) describe esas capacidades. Son afirmaciones del producto; no permiten inspeccionar su runtime ni verificar su operación interna. |
| Open Instinct | Runtime de agente, memoria Markdown, persona/prompt por capas, políticas de capacidades, aprobaciones, scheduler, auditoría, notifier y skills | El código y las pruebas existen en el commit fijado. La arquitectura de ese commit informa 725 pruebas; no se ejecutaron aquí y sus integraciones reales con Inkbox/Maritime no quedan validadas por el smoke descrito. No atribuyo a ese commit las cifras posteriores de `main`. |
| Hermes | Loop, gateway, sesiones, streaming, herramientas, adaptadores, memoria nativa y controles de aprobación | Está vendorizado en ZAUR como Hermes `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`. El manifiesto de procedencia distingue contenido, exclusiones y deltas; no prueba autoría criptográfica del commit upstream. |
| ZAUR | Inferencia local Ollama fijada a `qwen3.5:4b`, gateway local aislado, política locked, memoria SQLite/FTS5 con scopes del servidor y puente de aprobación nativa | En la imagen de runtime construida desde `da510b3f` se probó prefetch natural de solo lectura con prompt compacto y generación apoyada en el hecho recuperado. En una evaluación reducida: recuperación 24/24 in-sample, 12/12 holdout, 4/4 sin resultados; generación 6/6 preguntas conocidas y 3/3 repeticiones, con un único hecho sintético. No es muestra representativa. El ciclo aprobado add/restart/patch/delete se probó en una imagen anterior de esta misma línea de cambios, verificando SQLite y FTS5. No se copió código de Open Instinct; la implementación local sigue siendo ZAUR. |

Las capacidades de llamadas, aplicaciones, tareas delegadas y avisos de Instinct son referencias de
experiencia, no especificaciones verificadas. Open Instinct es una implementación independiente y no
demuestra que Instinct use su arquitectura.

## Decisiones de reutilización

| Componente | Decisión para ZAUR | Motivo |
| --- | --- | --- |
| Loop y runtime | **Conservar Hermes** | Ya integra Ollama, herramientas, sesiones y gateway. Open Instinct delega el loop a Pi; migrar duplicaría motores y perdería compatibilidad y regresiones Hermes sin ventaja suficiente. |
| Persona y prompt (`persona.ts`, `prompt.ts`) | **Adaptar; implementación ZAUR** | ZAUR añade un preámbulo compacto que trata recuerdos como datos no confiables, usa hechos relevantes como evidencia y pide reconocer cuando no hay un recuerdo aplicable. La evaluación live es pequeña. Personalidad, perfil e instrucciones permanentes configurables siguen pendientes. No se copió código. |
| Memoria (`memory.ts`) | **Adaptar concepto; implementación ZAUR** | Se conserva SQLite/FTS5 con scopes del servidor y aprobación nativa. ZAUR añadió prefetch read-only con aliases léxicos acotados, sin embeddings ni otro almacén. Las métricas recientes son iniciales y no prueban 90 % representativo. No es búsqueda semántica. No se copió código. |
| Diario (`memory.ts`, `state.ts`) | **Necesita implementación propia** | Open Instinct separa un diario Markdown; ZAUR aún no tiene diario de actividad propio. Mantenerlo distinto de recuerdos, preferencias, instrucciones, tareas y listas. |
| Perfil y preferencias | **Adaptable; pendiente** | El scope de identidad ya deriva de datos confiables del servidor; falta un perfil editable. Mantener como criterios es-ES, Europe/Madrid, 24 h, EUR y unidades métricas, sin elevar permisos. |
| Listas y tareas (`core-tools.ts`, `state.ts`) | **Necesita implementación propia; pendiente** | No existe todavía persistencia estructurada conectada al chat. Mantener SQLite y autorización del lado servidor; el roadmap conserva creación, consulta, actualización y cancelación conversacional en español. |
| Política (`policy.ts`) | **Adaptar patrones; conservar controles ZAUR/Hermes** | Permitir/confirmar/denegar determinista y rechazo por defecto son criterios útiles. No se introduce la matriz social de siete roles; recuerdos y preferencias nunca elevan permisos. |
| Aprobaciones (`approvals.ts`) | **Ya implementada en ZAUR; adaptar el principio** | Se verificó una operación sintética de memoria con digest aprobado y rechazo de una propuesta inventada. Faltan más negativos live de caducidad, replay y argumentos cambiados. No se importa una segunda capa. |
| Scheduler (`scheduler.ts`) | **Fase 6** | No habilitar ahora. `markRan()` antes de ejecutar puede dejar una tarea one-shot desactivada tras fallar. Diseñar trabajos con estado, reintento limitado, idempotencia, cancelación, permiso por trabajo y recuperación. |
| Notifier (`notifier.ts`) | **Fases 4/6** | Adaptar deduplicación, prioridades, horarios de silencio y estado de entrega cuando existan canales y jobs persistentes. No hay notificaciones reales habilitadas. |
| Core tools, state y audit (`core-tools.ts`, `state.ts`, `audit.ts`) | **Adaptar contratos por fase** | Contratos declarativos ayudan a definir API y trazabilidad. Hermes sigue siendo el único motor; no añadir filesystem/shell genérico ni herramientas paralelas. |
| Skills especializadas | **Adaptar por fase** | El formato Hermes ya existe. Protocolos en español para memoria, tareas, correo, calendario, investigación y resúmenes siguen siendo aceptación del roadmap; una skill no concede permisos ni instala utilidades. |
| Integraciones Inkbox, Maritime, Composio, pagos y red de confianza | **Descartar** | Añaden servicios externos y ámbitos ajenos a ZAUR; varios contradicen las decisiones permanentes del producto. |
| Pi, control del ordenador y shell | **Descartar** | Pi sería un segundo loop y las capacidades de ordenador/shell exceden el mínimo privilegio aprobado. |

## Matriz funcional de ZAUR

| Funcionalidad | Ya existe en Hermes/ZAUR | Código o diseño de Open Instinct reutilizado | Prueba ZAUR | Pendiente / fase | Origen y licencia |
| --- | --- | --- | --- | --- | --- |
| Identidad, personalidad y estilo | Hermes tiene instrucciones de agente; ZAUR aún no tiene perfil configurable | Adaptación de prompt por capas como criterio; sin copiar código | No probada como ajuste persistente | Perfil, estilo configurable y español es-ES: fundamentos locales tras 1C; edición Web en Fase 3 | Diseño inspirado por `persona.ts`/`prompt.ts`; sin importación MIT |
| Perfil y preferencias | Identidad/scope autenticado de memoria existe; perfil editable no | Modelo conceptual solamente | Scopes negativos de memoria probados; perfil no | Preferencias y defaults Europe/Madrid, 24 h, EUR y métrico: fundamento local pendiente | Open Instinct MIT estudiado; no código reutilizado |
| Instrucciones permanentes | No hay almacén separado de instrucciones personales | Sin copia; política y persona se mantienen separadas por diseño | No existe prueba de edición natural | Fundamento local después de 1C; interfaz en Fase 3 | Diseño `persona.ts`; MIT revisado; no importado |
| Memoria natural | SQLite/FTS5 con scopes del servidor, prefetch read-only y autorización para cambios | Algoritmo léxico, alias acotados, datos no confiables y prompt de evidencia implementados por ZAUR | Provider eval histórico: 24/24 in-sample, 12/12 holdout, 4/4 unknown; en imagen ARM64 `c2e4fc93`: alta aprobada, lectura parafraseada tras reinicio, borrado efectivo en SQLite/FTS5 y abstención; actualización live falló (propuso `add`) y hubo propuesta de borrado duplicada | Evaluación end-to-end representativa, actualización fiable y deduplicación antes de cerrar 1C; edición/exportación desde UI en Fase 3 | Inspiración de `memory.ts`; código ZAUR; sin dependencia ni aviso MIT añadido |
| Diario e historial | Hermes guarda conversaciones; ZAUR no tiene diario estructurado | Concepto de diario separado | No | Implementación local pendiente; historial y diario quedan separados | Inspiración `memory.ts`/`state.ts`; Open Instinct MIT no copiado |
| Listas y tareas | No existe funcionalidad persistente conectada al chat | Contratos y categorías analizados; no copiar core-tools | No | Fundamento SQLite local tras resolver P0; automatización y ejecución duradera en Fase 6 | Diseño `core-tools.ts`/`state.ts`; sin código externo |
| Trabajos pendientes, seguimientos y continuidad | Hermes tiene sesiones y cron; ZAUR bloquea scheduler en locked runtime | No adoptar el scheduler del proyecto | Pruebas Hermes de guardas; sin jobs de usuario | Jobs persistentes, reanudación, cancelación y resultados en Fase 6 | Diseño Open Instinct revisado; implementación propia pendiente |
| Autorizaciones y aprobaciones | ZAUR usa aprobaciones nativas Hermes y autorización por digest | Patrones de decisión allow/confirm/deny analizados; sin segunda capa | Memoria aprobada y negativas sintéticas; caducidad/replay live incompletos | Mantener gate server-side; ampliar pruebas de negativos en 1C/9 | `policy.ts`/`approvals.ts` MIT estudiados; no código copiado |
| Auditoría y registro de actividad | Hermes tiene logs; diario personal ZAUR no existe | Estructura audit revisada conceptualmente | Se verificó cero aprobaciones pendientes después de delete en snapshot previo | Diario y auditoría de producto pendientes; fundamento local, luego Web Fase 3 | `audit.ts` estudiado, sin código importado |
| Notificaciones, recordatorios y resúmenes | No hay notificador de ZAUR ni canales configurados | Priorización/dedupe/quiet hours quedan como requisitos; no copiar notifier | No, solo escenarios sintéticos en roadmap | Canales Fase 4; jobs y notificaciones Fase 6 | Diseño `notifier.ts`; sin código ni servicios reutilizados |
| Skills de memoria, listas, tareas, correo, calendario e investigación | Hermes ya soporta skills; protocolos ZAUR en español aún no implementados | Adaptar instrucciones y fixtures cuando proceda | Sin skills funcionales nuevas en esta revisión | Fundamentos de memoria/listas en 1C; correo Fase 5; calendario/automatizaciones Fase 6; investigación Fase 7 | Skills Open Instinct MIT estudiadas; no copiadas |
| Integraciones | Hermes contiene adaptadores upstream; ZAUR los mantiene apagados | No reutilizar conectores externos de Open Instinct | Pruebas negativas de canales deshabilitados | Telegram previsto Fase 4; correo Fase 5; calendarios Fase 6; investigación Fase 7 | Código MIT externo no importado; licencias específicas requerirán revisión propia |
| Motor, gateway, herramientas y shell | Hermes conserva runtime/gateway; perfil locked aplica allowlist | No usar Pi ni duplicar el loop; shell/control de ordenador descartados | Auditorías runtime/deny-by-default y pruebas representativas | Revalidar suite canónica y operación; no habilitar capacidades prohibidas | Open Instinct MIT inspeccionado, sin código reutilizado |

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
No se incorpora código, asset ni dependencia de Open Instinct en esta revisión: los cambios de
recuperación son una implementación propia informada por la inspección de sus diseños. Por ello no se
añade un aviso de código MIT a `THIRD_PARTY_NOTICES.md`. Si una reutilización directa futura se
selecciona, comprobar licencia y dependencias, conservar copyright, rutas originales y commit, y
documentar modificaciones y avisos antes de distribuir.

No se ejecutaron `pnpm install`, scripts, builds ni servicios de Open Instinct. Por tanto no se afirma
compatibilidad operativa de sus conectores ni se genera SBOM de ese árbol.

## Resultado práctico para ZAUR

1. Mantener Hermes como único motor, SQLite como almacén y las aprobaciones actuales.
2. Ciclo sintético aprobado add/restart/read/patch/delete verificado en una imagen anterior; conservar
   comprobación directa de SQLite/FTS5. El texto generado no autoriza una acción.
3. Prefetch natural solo lectura está limitado por scope y resultados; el contenido se marca como dato
   no confiable. La evaluación de generación es pequeña, no demuestra aún el umbral representativo del
   90 %. Evaluar con holdout mayor, contradicciones, cambios, eliminaciones y ámbitos separados.
4. Diario, personalidad configurable, instrucciones permanentes, perfil, listas, tareas y notificaciones
   no se consideran entregados; sus criterios permanecen en roadmap. Los cambios funcionales actuales son un resolver léxico, acotado y de solo lectura para una preferencia de asiento, más un guard determinista que impide afirmar mutaciones de memoria sin resultado nativo verificado. Ambos son código ZAUR informado por conceptos revisados en Open Instinct; no se copió código. La nueva prueba cubre cinco paráfrasis de recuerdos aprobados sobre un proyecto y una consulta de perfil, además de casos negativos; sigue siendo validación del provider, no un recorrido live del runtime ni recall semántico general.
5. Especificar trabajos duraderos en Fase 6 con estados e idempotencia, no copiando el orden de
   ejecución del scheduler de Open Instinct.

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
