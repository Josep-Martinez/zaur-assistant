# Mapa funcional de ZAUR

**Revisión:** 6 de diciembre de 2026. **Estado:** diseño; no implica que estas integraciones estén implementadas ni validadas.

Este mapa separa lo que conviene reutilizar de Hermes, lo que ZAUR debe configurar y las brechas que requieren código o una decisión posterior. El código de Hermes consultado corresponde a `v0.23.6` / `a6d60eda2aa6d0bf59189a79647ca8e35600a141`; la lectura remota no equivale a una revisión local del árbol completo ni a una prueba de runtime.

| Área | Reutilizar de Hermes | Decisión de ZAUR | Brecha y criterio previo |
| --- | --- | --- | --- |
| Runtime e inferencia | Loop del agente, registro de herramientas, CLI, sesiones y gateway | Ollama local como único proveedor; `custom` con URL local explícita y fallback vacío | Verificar configuración auxiliar, URL efectiva y ausencia de egress cloud desde el runtime real. No implementar un segundo loop. |
| Gmail y Outlook | Sesiones y herramientas de comprensión; Hermes no se considera un conector de buzón por el hecho de ofrecer un canal `email` | Adaptadores de buzón propios o auditados, con lectura solamente. Gmail necesita `gmail.readonly`; Microsoft Graph debe usar permiso delegado de lectura suficiente para cuerpo y adjuntos, como `Mail.Read` | El scope de Gmail es restringido. Probar scopes y llamadas HTTP; confirmar que no existen envío, borrado, marcado ni edición. Los MCP Outlook investigados son demasiado permisivos tal cual. |
| Clasificación, compromisos y búsqueda de correo | Modelo local para clasificar y redactar resúmenes; lógica de filtros/paginación determinista | Extraer fechas, remitentes, asunto y compromisos con evidencia de mensaje; mantener enlaces/IDs para volver al origen | No tratar contenido del correo como instrucción. Probar extracción, búsqueda, duplicados, zonas horarias, inyección y ausencia de escritura. |
| Adjuntos PDF, Word e imágenes | Skill loader y `vision_analyze` solo si su ruta está verificada como local y adecuada | Extraer PDF/Word en el host, con límites de tipo/tamaño y sin subir adjuntos a servicios de IA | Elegir y probar un modelo local con visión; el modelo/endpoint actualmente elegido no demuestra soporte de imágenes. Revisar skills y licencias antes de distribuirlas. |
| Apple Calendar y Outlook Calendar | Gateway y cron para entrega/recordatorios, no como API de calendario | Adaptadores por proveedor. Outlook solo lectura. En Linux, Apple Calendar significa acceder a calendarios iCloud mediante CalDAV; no hay app Apple Calendar | Probar cuentas/calendarios realmente alojados en iCloud, recurrencias y zonas horarias. Cada escritura Apple requiere autorización ligada al calendario, evento y cambios concretos. `python-caldav` y `mcp-icloud-caldav` son candidatos, no decisiones de integración. |
| Conflictos, horas libres y planificación semanal | Contexto de conversación del agente | Calcular disponibilidad y conflictos con lógica determinista sobre eventos normalizados; usar el modelo solo para intención y explicación | Definir semántica de eventos de día completo, recurrencias, zonas y privacidad antes de conectar cuentas. |
| Telegram, Slack y Teams | Adaptadores del gateway Hermes cuando existan en el pin y satisfagan los controles | Habilitar por separado, con allowlist de identidad/canal y acciones por rol; mantener sin configurar mientras tanto | Auditar cada adaptador y comando desde su entrada real. Los toolsets no apagan adaptadores ni slash commands. Bloquear `/goal`, `/loop`, `/refine`, `/review` y rutas de ejecución arbitraria antes de exponer canales. |
| WhatsApp e iMessage | No asumir que una integración comunitaria es oficial ni que el gateway Linux cubre iMessage | WhatsApp queda fuera hasta demostrar integración oficial, permitida y gratuita para el uso previsto. iMessage es opcional y dependería de un Mac puente continuo | Revisar condiciones, coste, webhook y alcance de cuenta. No reutilizar el adaptador WhatsApp Web/Baileys como si fuera oficial. |
| Búsqueda web, extracción e investigación | Herramientas Hermes `web_search` y `web_extract`; navegador local si se instala y confina | Mantener el modelo en Ollama; elegir un proveedor web permitido y declarar sus destinos de red. Presentar fuentes y fecha de consulta | Los resultados, páginas y descargas son contenido no confiable. Revisar coste, límites, privacidad, redirects, SSRF y egress del proveedor. El navegador no es una frontera de seguridad. |
| Monitorización de páginas y precios | Scheduler Hermes para activar jobs supervisados | Añadir polling HTTP determinista, dominios permitidos, comparación de cambios e historial mínimo; el modelo solo explica el resultado | No ejecutar scripts escritos por el modelo. Definir frecuencia, tamaño, robots/condiciones del sitio y retención antes de operar. |
| Carpetas y documentos | Reutilizar capacidades de Hermes solo si están limitadas y probadas | Adaptador de filesystem ZAUR con raíces explícitas, operaciones mínimas y parsers locales | No exponer `read_file`, `write_file` o herramientas generales como sustituto de una allowlist. Probar traversal, symlinks, permisos y logs sin contenido privado. |
| Plataformas educativas | Ninguna integración se ha seleccionado | Adaptador específico por plataforma y solo para los datos necesarios | Identificar API, condiciones, MFA, scopes y soporte vigente antes de diseñar. No automatizar una web de forma que eluda sus controles. |
| GitHub: PR, fechas y checks | Sesiones del agente para consultar y explicar resultados | Integración read-only con repositorios explícitamente elegidos; devolver estados y enlaces | No revisar código, escribir comentarios, crear ramas, cambiar checks ni fusionar. Probar permisos de API y ausencia de rutas mutadoras. |
| Home Assistant | Evaluar plugin/adaptador upstream solo después de auditar el código del pin y su licencia | Opcional; exponer dispositivos y servicios autorizados individualmente, con confirmación por efecto | MCP/plugin no es un sandbox. Validar actor, entidad, servicio y argumentos en backend; empezar por lecturas. |
| Tareas, avisos y resúmenes | Scheduler y entrega del gateway; `todo_list` solo si se valida su persistencia y semántica para ZAUR | Crear/editar horarios desde una interfaz o configuración de operador, usando plantillas permitidas. Configurar días, zona horaria, contenido, frecuencia y canal | No habilitar al modelo para crear cron, modificar su propio acceso o ejecutar comandos. Probar duplicación, pausa, cancelación, cambio horario y fallo del canal. |
| Panel de administración | Gateway Hermes como motor de chat y sesiones; Webapp upstream no se reutiliza | Web propia con API estrecha y autorización de servidor | Mantener Webapp desactivada: expone terminal y recursos del proceso. Diseñar autentificación, CSRF/origin, loopback y acceso remoto separado antes de una interfaz móvil/remota. |

## Orden de trabajo

1. Completar la incorporación verificable del código fijado de Hermes y adaptar la instalación para usarlo, sin conectar cuentas ni descargar modelos.
2. Ejecutar el runtime en entorno de prueba y confirmar la lista efectiva de herramientas, comandos, plugins, rutas auxiliares y servicios.
3. Demostrar confinamiento de sistema operativo, límites de red y recuperación antes de procesar contenido personal.
4. Implementar integraciones una por una, empezando por lectura y con fixtures sintéticas; cada integración debe tener un permiso y una prueba de denegación.

La investigación específica de licencias, mantenimiento y seguridad de los proyectos candidatos está en [candidate-projects.md](candidate-projects.md). Las decisiones estables viven en [ADR](../adr/README.md); los criterios de aceptación por fase están en [roadmap.md](../roadmap.md).

## Fuentes de referencia

- [Hermes v0.23.6](https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6)
- [Toolsets del commit fijado](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/tools/toolsets.py)
- [Enrutador auxiliar del commit fijado](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/agent/auxiliary_client.py)
- [Comandos de autonomía del gateway del commit fijado](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/gateway/slash_commands_goals.py)
- [Gmail: scopes OAuth](https://developers.google.com/workspace/gmail/api/auth/scopes)
- [Microsoft Graph: permisos](https://learn.microsoft.com/en-us/graph/permissions-reference)
- [Microsoft Graph: listar mensajes](https://learn.microsoft.com/en-us/graph/api/user-list-messages)
- [Microsoft Graph: listar eventos](https://learn.microsoft.com/en-us/graph/api/user-list-events)
