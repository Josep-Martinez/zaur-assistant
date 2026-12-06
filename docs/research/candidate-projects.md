# Revisión de proyectos externos candidatos

**Revisión:** 2026-12-06. Revisión de repositorios, documentación, licencia declarada y señales visibles de mantenimiento. No equivale a una auditoría completa de cada línea de código. Antes de incorporar cualquiera, fijar commit/release y revisar fuente, dependencias, permisos, advisories y compatibilidad real.

| Proyecto | Licencia/estado observado | Evaluación | Decisión propuesta |
| --- | --- | --- | --- |
| [Fardeen26/personal-hermes-agent](https://github.com/Fardeen26/personal-hermes-agent) | MIT; repositorio pequeño (3 commits observados), orientado a macOS; probado contra un commit específico de Hermes | Buenas ideas para scopes Gmail readonly, rutas acotadas, rutas deterministas y tratar mensajes de gateway como entrada no confiable. No ofrece base madura/portable; compatibilidad atada a una versión del runtime; parte de su parche modifica Hermes core. | **No incorporar como paquete.** Usar patrones como referencia; reimplementar solo requisitos comprobados y probar en el pin vigente, sin parches al core. |
| [Salesflare/TheMachine](https://github.com/Salesflare/TheMachine) | AGPL-3.0-only; proyecto amplio, con OpenClaw como runtime requerido | No es una extensión de Hermes. Cambiaría runtime y arquitectura; integrar código AGPL en el repositorio MIT puede imponer obligaciones incompatibles con la distribución deseada. | **No reutilizar código.** Leer ideas de producto si son útiles; no adoptar el runtime ni copiar módulos. Revisar con asesoría de licencia si cambia la intención de distribución. |
| [Glob0x17/mcp-icloud-caldav](https://github.com/Glob0x17/mcp-icloud-caldav) | MIT; actividad pequeña (32 commits, sin releases y 1 estrella observados); servidor MCP para iCloud | Funciona con calendarios alojados en iCloud vía CalDAV; no expone automáticamente calendarios locales de macOS ni todos los calendarios que la app Calendar agrega desde otros servicios. Incluye list/read/create/update/move/delete; el modo read-only depende de variable y el modo normal permite más. Contraseña específica de app puede dar acceso también a servicios iCloud asociados; revisar alcance y logging. | **No conectar tal cual.** Puede informar una prueba de interoperabilidad. Si se usa, auditoría completa y wrapper que exponga únicamente operaciones aprobadas; preferir read-only y autorización explícita para crear/actualizar. |
| [python-caldav/caldav](https://github.com/python-caldav/caldav) | Dual: GPL-3.0-or-later **o** Apache-2.0; proyecto maduro, con actividad y `SECURITY.md` visibles | Biblioteca Python para CalDAV, no integración lista para ZAUR. Elegir explícitamente el camino Apache-2.0 si se incorpora a este proyecto; revisar dependencias y cambios de API. | **Candidato de biblioteca**, condicionado a prueba con iCloud, compatibilidad del servidor y pin de versión. Incluir licencia y avisos de terceros. |
| [salahawad/outlook-personal-mcp](https://github.com/salahawad/outlook-personal-mcp) | MIT; repo pequeño (30 commits, 2 estrellas, sin release observada); MCP stdio | El cache MSAL se protege con permisos locales, pero los permisos Microsoft declarados incluyen `Mail.ReadWrite`, `Mail.Send` y `Calendars.ReadWrite`; herramientas incluyen operaciones de escritura y borrado. Viola explícitamente el alcance de ZAUR para correo/Outlook Calendar. | **No usar como está.** Sirve para estudiar MSAL/MCP. Cualquier fork tendría que retirar operaciones y declarar scopes mínimos (`Mail.Read` y `Calendars.Read` donde baste), con prueba de que no existe ruta de escritura. |
| [AzureAD/microsoft-authentication-library-for-python](https://github.com/AzureAD/microsoft-authentication-library-for-python) | MIT; biblioteca oficial de Microsoft, mantenimiento y releases recientes observados | Cliente de autenticación OAuth/MSAL; no ofrece por sí mismo herramientas para Outlook. El cache de tokens sigue siendo material sensible que requiere permisos, ciclo de vida y backup definidos. | **Candidato de dependencia** para OAuth Microsoft si un adaptador propio es necesario. Fijar release compatible y revisar seguridad antes de integrar. |

## Condiciones externas que afectan los candidatos

### Gmail

Google clasifica `gmail.readonly` como scope restringido. `gmail.metadata` reduce lo que puede leer, pero no permite recuperar cuerpos y adjuntos que ZAUR necesita. Las apps OAuth en modo Testing pueden emitir refresh tokens con vigencia limitada; para una cuenta personal existe un modo de uso personal, pero hay que verificar comportamiento, avisos y política aplicables antes de decidir. La revisión de verificación y evaluación de seguridad puede cambiar según el modo de almacenamiento y uso de los datos. Mantener el acceso a un solo buzón, limitar scopes y no enviar contenido a IA remota no elimina las condiciones de OAuth.

### WhatsApp

El canal incorporado de Hermes basado en Baileys es una integración no oficial con WhatsApp Web y no satisface “oficial, gratuito y permitido”. La plataforma oficial Business usa webhooks HTTPS y su modelo de precios depende del tipo/volumen de mensajes y reglas vigentes; no se ha verificado una ruta que cumpla simultáneamente oficial + gratuita + uso personal permitido. Por ahora se excluye WhatsApp del alcance implementable.

### iMessage y Teams

- BlueBubbles requiere un Mac con Messages conectado y en funcionamiento. Un mini-PC Linux solo no cubre esa dependencia; sería una integración opcional con otro host y una superficie adicional.
- Teams requiere webhook accesible por HTTPS público y TLS en el adaptador examinado. Debe diseñarse una entrada endurecida y revisar exposición antes de habilitarlo; no exponer el panel de ZAUR para resolverlo.

### Apple Calendar en Linux

En Mint, la ruta plausible es acceder a calendarios de iCloud mediante CalDAV; no se ejecuta la app Apple Calendar. Hay que comprobar qué calendarios son realmente de iCloud, si un token de aplicación tiene el alcance adecuado y cómo se presentan recurrencias, zonas horarias, invitaciones y conflictos.

## Referencias oficiales y primarias

- [Google Gmail API: OAuth scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
- [Google OAuth: modo Testing y refresh tokens](https://developers.google.com/identity/protocols/oauth2)
- [Meta WhatsApp Business Platform: precios](https://developers.facebook.com/docs/whatsapp/pricing/)
- [Hermes: plataformas de mensajería](https://hermes-agent.nousresearch.com/docs/)
- [Linux Mint 22.3](https://linuxmint.com/rel_zena.php)
