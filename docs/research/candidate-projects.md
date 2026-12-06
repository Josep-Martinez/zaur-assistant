# Revisión de proyectos externos candidatos

**Revisión:** 2026-12-06. Revisión de repositorios, documentación, licencia declarada y señales visibles de mantenimiento. No equivale a una auditoría completa de cada línea de código. Antes de incorporar cualquiera, fijar commit/release y revisar fuente, dependencias, permisos, advisories y compatibilidad real.

| Proyecto | Licencia/estado observado | Evaluación | Decisión propuesta |
| --- | --- | --- | --- |
| [Fardeen26/personal-hermes-agent](https://github.com/Fardeen26/personal-hermes-agent) | MIT; 3 commits observados; requiere macOS nativo, Python 3.11 y fija Hermes `36f2a966c7f9f69987494b867c3dcf96b69a5766` | Aporta patrones útiles: scopes Gmail/calendario de solo lectura, contexto acotado y proceso auxiliar separado. Tiene un parche opcional al core de Hermes y el README advierte que su API de plugins depende del commit fijado. El repo no demuestra mantenimiento o compatibilidad suficientes para adoptar su arquitectura. | **No incorporar como paquete.** Usar patrones como referencia; reimplementar solo requisitos verificados sobre el pin vigente, sin copiar el parche del core. |
| [Salesflare/TheMachine](https://github.com/Salesflare/TheMachine) | AGPL-3.0-only; proyecto orientado a OpenClaw | No es una extensión de Hermes. Cambiaría el runtime y la arquitectura. La licencia copyleft puede ser incompatible con el objetivo de distribución; la compatibilidad legal de una combinación concreta requiere revisión jurídica. | **No reutilizar código.** Leer ideas de producto si son útiles; no adoptar el runtime ni copiar módulos. |
| [Glob0x17/mcp-icloud-caldav](https://github.com/Glob0x17/mcp-icloud-caldav) | MIT; página del repo: 32 commits y 1 estrella; PyPI `0.2.1` (cambios de código descritos en `0.2.0`); requiere Python 3.12+ | Sirve calendarios de iCloud por CalDAV, no calendarios locales de macOS ni todas las cuentas agregadas a Calendar. Por defecto registra `create_event`, `update_event` y `delete_event`; `MCP_ICAL_READ_ONLY=true` los retira. Su contraseña específica de app concede acceso a CalDAV, CardDAV e IMAP. El `uv.lock` actual fija `caldav 3.4.0`, anterior a la corrección DoS documentada por python-caldav en 3.4.1; el README también declara que se resolvió usando un mirror de terceros por HTTP. La suite regular usa CalDAV simulado y los tests live son opt-in. | **No desplegar ni adoptar el lock tal cual.** Podría servir para una prueba aislada después de actualizar y revisar dependencias, validar procedencia del lock, fijar un pin corregido y probar modo read-only, logging y calendario objetivo. Mantener el secreto fuera del proceso del modelo. |
| [python-caldav/caldav](https://github.com/python-caldav/caldav) | `GPL-3.0-or-later OR Apache-2.0`; `3.7.0` observado como release reciente firmada; política de seguridad y advisories visibles | Biblioteca CalDAV, no integración lista. El mantenedor declara mantenimiento de afición y ausencia de garantía LTS. La release 3.4.1/3.5.0 corrige el riesgo de CPU que afecta datos iCalendar hostiles; la compatibilidad iCloud requiere probar recurrencias, zonas y límites. | **Candidato condicionado.** Elegir explícitamente Apache-2.0 si se incorpora, usar versión corregida y fijada, revisar todas las dependencias y probar contenido malicioso y compatibilidad real. |
| [salahawad/outlook-personal-mcp](https://github.com/salahawad/outlook-personal-mcp) | MIT; 30 commits, 2 estrellas observados; `pyproject.toml` declara `0.1.1`; Python 3.10+ y `uv` requerido | MCP stdio para Outlook personal; solicita `Mail.ReadWrite`, `Mail.Send` y `Calendars.ReadWrite` y expone envío, actualización y borrado. El token cache se guarda con modo `600`, pero sigue siendo una credencial. No cumple el permiso de solo lectura exigido. | **No usar como está.** Sirve para estudiar MSAL/MCP; cualquier alternativa debe pedir solo `Mail.Read` y permisos de calendario de lectura apropiados, retirar rutas de escritura y probar las llamadas Graph, no solo los nombres de tools. |
| [AzureAD/microsoft-authentication-library-for-python](https://github.com/AzureAD/microsoft-authentication-library-for-python) | MIT; repositorio oficial activo; release firmada `1.39.0` observada | Cliente de autenticación para Microsoft Entra ID y cuentas Microsoft; no ofrece por sí mismo herramientas de Outlook ni decide scopes. El cache OAuth sigue siendo un secreto que requiere permisos, ciclo de vida y backup definidos. | **Candidato de dependencia** para OAuth Microsoft si se necesita un adaptador propio. Fijar release compatible y revisar seguridad antes de integrar. |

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

El repositorio MCP de iCloud implementa una opción read-only, pero la contraseña específica de app descrita por el proyecto da acceso a otros servicios iCloud y su lock fija `caldav 3.4.0`, afectado por el DoS de CPU corregido upstream. No se habilita hasta actualizar la dependencia, revisar la procedencia de la resolución y demostrar límites ante datos iCalendar hostiles.

## Referencias oficiales y primarias

- [Google Gmail API: OAuth scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
- [Google OAuth: modo Testing y refresh tokens](https://developers.google.com/identity/protocols/oauth2)
- [Microsoft Graph: referencia de permisos](https://learn.microsoft.com/en-us/graph/permissions-reference)
- [Microsoft Graph: listar mensajes](https://learn.microsoft.com/en-us/graph/api/user-list-messages)
- [Microsoft Graph: listar eventos](https://learn.microsoft.com/en-us/graph/api/user-list-events)
- [Meta WhatsApp Business Platform: precios](https://developers.facebook.com/docs/whatsapp/pricing/)
- [Hermes: plataformas de mensajería](https://hermes-agent.nousresearch.com/docs/)
- [python-caldav releases](https://github.com/python-caldav/caldav/releases)
- [python-caldav security policy](https://github.com/python-caldav/caldav/blob/master/SECURITY.md)
- [Security advisory GHSA-5h4q-xm57-3mh5](https://github.com/python-caldav/caldav/security/advisories/GHSA-5h4q-xm57-3mh5)
- [Linux Mint 22.3](https://linuxmint.com/rel_zena.php)
