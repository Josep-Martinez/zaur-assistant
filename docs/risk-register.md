# Registro de riesgos

| Nivel | Riesgo | Evidencia/impacto | Mitigación y condición para avanzar |
| --- | --- | --- | --- |
| Crítico | Seguridad del runtime frente a contenido hostil con producción sin Docker | Hermes describe el runtime como single-tenant y dice que los filtros de herramientas/prompts no contienen el proceso completo. Correo, web, MCP y plugins pueden contener instrucciones hostiles. | Prueba de confinamiento nativo de proceso en Linux antes de conectar cuentas. Usuario dedicado, systemd y permisos mínimos deben medirse; si no constituyen barrera suficiente, replantear arquitectura o detener integración. |
| Crítico | Toolsets de gateway más amplios que la necesidad | Presets pueden incluir terminal, archivos, código, delegación, generación de imágenes y control de escritorio. Un advisory histórico afectó `/goal gate add` en versiones anteriores. | Fijar release soportada; revisar advisories; bloquear toolsets y validar configuración en runtime. No abrir gateway a usuarios no confiables. |
| Alto | Instalación de Hermes no reproducible por versión | La guía revisada instala stable más reciente y configura extras por defecto; no quedó confirmada selección de tag exacto. | Spike de pin reproducible de código, dependencias y hashes; no producción con `latest` ni `curl | bash` sin inspección. |
| Alto | OAuth de Gmail restringido y tokens temporales | `gmail.readonly` es scope restringido; OAuth Testing puede expirar refresh tokens y la verificación depende del uso/retención. | Probar el modo de cuenta personal y políticas actuales; dejar consentimiento, scopes, revocación y almacenamiento definidos antes de fase de correo. |
| Alto | WhatsApp no cumple simultáneamente oficial/gratis/permisible | Canal predeterminado de Hermes usa Baileys no oficial; plataforma oficial requiere infraestructura web y puede cobrar por mensajes según tarifas vigentes. | Excluir hasta verificar una ruta oficial, permitida y sin coste aplicable. |
| Alto | Apple Calendar no equivale a app Calendar en Linux | En Mint solo hay acceso remoto plausible a calendarios sincronizados por iCloud/CalDAV. Local-only y fuentes de terceros pueden no estar disponibles. | Inventariar calendarios y validar operaciones CalDAV, recurrencia y autorizaciones. No prometer acceso a calendarios que nunca se sincronizan a iCloud. |
| Alto | Scopes Outlook del MCP candidato excesivos | MCP personal revisado declara Mail.ReadWrite, Mail.Send y Calendars.ReadWrite, contrario a reglas ZAUR. | No usar sin retirar escrituras y verificar scopes efectivos; preferir adaptador mínimo con pruebas de no-escritura. |
| Alto | Rendimiento local en 32 GB incierto | Contexto amplio recomendado para agente consume memoria; los modelos/quantizaciones y el Ryzen/iGPU cambian mucho latencia/RAM. | Benchmark en equipo objetivo, no extrapolar desde M5 ni tamaño de modelo. Elegir límites de contexto y concurrencia medidos. |
| Medio | Herramientas de búsqueda web pueden depender de proveedores con clave/coste | IA local no vuelve local la búsqueda ni el tráfico web. | Inventariar proveedor, precio, privacidad, cuota y términos; bloquear proveedores de IA remotos. |
| Medio | Dashboard/admin no cubre todos los controles de ZAUR | Dashboard legado de Hermes deprecado; Webapp actual no debe asumirse como panel de permisos/configuración con paridad. | Evaluar Webapp contra requisitos; construir interfaz pequeña solo para brechas demostradas y mantener loopback/auth. |
| Medio | Teams exige entrada HTTPS y aumenta superficie | Adaptador examinado requiere webhook público/TLS. | Poner en pausa hasta diseño de proxy, autenticación, validación, rate limit y amenaza de red aprobada. |
| Medio | iMessage depende de Mac continuo | BlueBubbles necesita Mac con Messages y servicio disponible, no lo ofrece Linux Mint por sí solo. | Mantener opcional y documentar host externo, credenciales, conectividad y fallos; no prometer instalación solo en mini-PC. |
| Medio | Backups contienen secretos y conversaciones | Backup de Hermes puede incorporar `.env`, logins, memoria, sesiones, skills y trabajos cron. | Backup cifrado fuera del repo, permisos estrictos, retención y restauración probada; nunca logs/backup en Git. |
| Bajo/Medio | Licencias y obligaciones de código externo | TheMachine es AGPL-3.0-only; `python-caldav` ofrece opción Apache-2.0 o GPL. | Inventario de software, conservar notices, elegir explícitamente variante permisiva; revisión legal si se cambia la distribución. |

## Bloqueos actuales

1. Resolver la forma de confinar el proceso Hermes en el host Linux sin usar Docker de producción.
2. Demostrar pin de versión y dependencias de Hermes reproducible.
3. Confirmar política OAuth Gmail para el modo de cuenta personal y almacenamiento local.
4. Medir hardware y fijar política de modelo/contexto/concurrencia.
