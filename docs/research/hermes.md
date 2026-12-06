# Evaluación de Hermes Agent

**Revisión documental:** 2026-12-06. La versión estable observada durante la revisión fue `v0.23.6` (release del 2026-12-01). Esto es una fotografía, no una fijación de dependencia. Antes de implementar debe revisarse la última release estable, cambios de configuración y avisos de seguridad.

## Conclusión

Hermes es una base plausible para el loop de agente, registro de herramientas, sesiones, memoria acotada, cron y canales de mensajería. No es por sí solo el sistema de permisos de ZAUR: upstream lo describe como single-tenant y recomienda aislamiento a nivel de proceso/sistema operativo para consumir correo o web hostil. La restricción de no usar Docker en producción hace de ese confinamiento una prueba de bloqueo antes de conectar datos personales.

## Qué reutilizar y qué falta

| Área | Reusar | Configurar/adaptar | Desarrollar en ZAUR si no hay solución nativa suficiente |
| --- | --- | --- | --- |
| Loop y herramientas | Resolver común CLI/gateway/cron/ACP, registry y toolsets | Fijar versión; desactivar toolsets y herramientas innecesarios | Puente mínimo de política/autorización, no un segundo loop |
| Proveedor | Integración compatible con Ollama/OpenAI local | Endpoint local explícito y sin proveedor/fallback cloud | Comprobación de inicio y error cerrado si Ollama no responde |
| Mensajería | Adaptadores que cumplan requisitos: Telegram, Slack; evaluación de Teams/BlueBubbles | Allowlist de usuarios, autenticación y exposición de red | UX de administración solo para funciones ausentes |
| Correo | No asumir que el canal email lee un buzón | El gateway email es canal conversacional, no lectura personal de Gmail/Outlook | Conectores de buzón de lectura mínima, solo si no existe herramienta adecuada y segura |
| Calendario | Cron y herramientas de calendario upstream si la semántica y permisos cumplen | Separar Outlook read-only e iCloud con escritura aprobada | Capa de confirmación y adaptador con operaciones limitadas |
| Memoria/sesiones | Sesiones SQLite FTS5 y memoria/USER acotadas | Revisar retención, contenido y backups | Persistencia personal estructurada solo si hay necesidad no cubierta |
| Cron/tareas | Scheduler y TODO nativos | Limitar el toolset de trabajos y bloquear código arbitrario | UI de configuración de resúmenes, solo si Webapp no lo ofrece |
| MCP/plugins/skills | MCP y plugins como mecanismos de extensión | Instalación estática por operador; revisar cada extensión | Conectores pequeños solo cuando aporten límites mejores |
| Dashboard | Evaluar Webapp actual para chat/estado | No basarse en dashboard legado deprecado | Panel ZAUR para permisos/horarios/estado si queda una brecha concreta |
| Búsqueda/web | Herramientas de extracción/búsqueda existentes | Verificar proveedor, coste, privacidad, clave y condiciones | Adaptador de búsqueda compatible con requisitos si falta una alternativa apropiada |

## Configuración y herramientas

Hermes documenta un registro central con más de 70 herramientas, 28 toolsets y más de 25 adaptadores de mensajería en la arquitectura revisada; estos conteos cambian entre releases. Los presets de plataforma no son perfiles mínimos: los presets documentados para CLI y algunos gateways habilitan grupos extensos, incluidos terminal, archivos, navegador, visión, generación de imágenes, TODO, TTS, delegación, ejecución de código, cron, búsqueda de sesiones y control de escritorio. La clave documentada `agent.disabled_toolsets` permite retirar grupos; hay filtros de herramientas por toolset. Debe comprobarse la combinación efectiva contra la versión fijada.

La política del proyecto es comenzar con cero capacidades de shell, ejecución de código, delegación, generación de imágenes, instalación de extensiones, gestión de conexiones y acceso general a archivos. Las herramientas de consulta se añaden una por una después de una revisión. Las allowlists de Hermes reducen la superficie, pero no constituyen una frontera de seguridad.

## Ollama y portabilidad

Hermes documenta proveedor Ollama mediante endpoint compatible con OpenAI. Su guía de modelos locales recomienda contexto amplio para tareas de agente; esa recomendación puede aumentar memoria y latencia. Deben medirse modelos y cuantizaciones en el equipo objetivo, y no seleccionar un modelo por tamaño teórico solamente.

Hermes documenta Linux/WSL2 x86_64 y aarch64 y ejecución Docker en ambas arquitecturas. Esto respalda investigar Mint/Ubuntu AMD64 de producción y Ubuntu ARM64 del contenedor dev; no certifica que cada dependencia opcional o plugin funcione en ambas.

## Seguridad, plugins y contenido externo

- La política oficial llama a Hermes single-tenant: los controles prompt/approval, redacción y escaneo de patrones son heurísticos; el aislamiento de terminal no encierra otros toolsets, MCP, plugins, hooks ni skills.
- La documentación recomienda envolver el proceso completo para fuentes no confiables y producción. Los plugins de terceros corren in-process con privilegios del proceso.
- Canales de gateway requieren allowlists; usuarios en un mismo adaptador pueden tener nivel de confianza equivalente. Separar instancias puede ser necesario para capacidades distintas.
- Deshabilitar instalación lazy y herramientas de administración desde el agente; las extensiones se revisan y fijan por un operador.
- Tratar todos los resultados externos como datos no confiables y validar acciones con código determinista.

Durante la revisión se encontraron, entre otros, los advisories oficiales `GHSA-8hwc-9vw4-p6q9` (corregido en 0.21.1) y `GHSA-p22p-9ph6-gmrh` (corregido en 0.23.2). La release estable observada `0.23.6` es posterior a esas correcciones. Esto no sustituye la revisión de advisories aplicables a cada actualización.

## Memoria, sesiones, cron y skills

- La arquitectura describe almacenamiento de sesiones SQLite con búsqueda FTS5.
- La documentación revisada acota `MEMORY.md` a 2.200 caracteres y `USER.md` a 1.375; son archivos breves para contexto/preferencias, no una base de datos autoritativa para compromisos. Verificar límites con el pin elegido.
- Cron puede ejecutar trabajos con agente o scripts. Los trabajos de script no son compatibles con la restricción de que ZAUR no programe ni ejecute código autónomamente. Cualquier resumen programado debe usar plantillas de tarea permitidas, herramientas mínimas y control humano del horario/canal.
- Skills se descubren desde espacios de usuario/proyecto y paquetes instalados; algunas herramientas permiten escritura/gestión. Para ZAUR, skills curadas son contenido estático del operador; el agente no las instala ni cambia. La clave de seguridad documentada para impedir instalaciones lazy es `security.allow_lazy_installs: false`; comprobar que se mantiene en el pin y también deshabilitar herramientas de gestión desde el agente.
- `hermes backup` incluye estado sensible, como `.env`, logins, memoria, sesiones y trabajos; `hermes import` restaura un backup. El backup debe cifrarse y guardarse fuera de Git.

## Gateway y panel

Hermes ofrece numerosos adaptadores, pero algunos requieren condiciones externas. Telegram y Slack son candidatos a evaluar primero con allowlist. WhatsApp predeterminado en Hermes se apoya en Baileys/WhatsApp Web y no satisface el requisito de integración oficial; Teams necesita webhook HTTPS público/TLS; BlueBubbles requiere un Mac con Messages y servicio continuo.

La documentación declara deprecado el comando/dashboard legado y dirige a Hermes Webapp/Desktop. La Webapp se sirve en loopback por defecto; el acceso remoto requiere autenticación. La interfaz actual sirve para capacidades de interacción, pero no se debe asumir que cubre administración de permisos, canal, horarios y contenido de ZAUR. Confirmar brecha antes de diseñar otro panel.

## Instalación reproducible

La documentación del instalador fuente descarga la versión estable más reciente, instala un conjunto amplio de extras (incluye Chromium y Computer Use por defecto salvo flags para omitirlos) y presenta `--channel main` como canal de desarrollo. No se encontró en la guía revisada una opción clara que seleccione una release exacta. La fase de implementación debe probar cómo fijar commit/tag, reproducir dependencias y verificar hashes sin parchear el núcleo ni aceptar `latest` en producción.

La configuración local documentada usa el proveedor `ollama`, un endpoint compatible como `http://127.0.0.1:11434` y no requiere clave de API para el servidor local. Es un patrón confirmado de documentación, no configuración escrita en este repositorio; contrastarlo con el pin antes de adoptarlo. En el contenedor dev el host Ollama es accesible mediante el nombre de host interno que provee Docker, no mediante una dirección pública.

La instalación de Hermes puede ejecutar setup interactivo y configurar Gateway. El instalador de ZAUR deberá inspeccionar cada paso, decidir qué omitir y no ejecutar scripts upstream sin versión y procedencia fijadas.

## Fuentes primarias

- [Repositorio Hermes Agent](https://github.com/NousResearch/hermes-agent)
- [Release v0.23.6](https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6)
- [Arquitectura](https://hermes-agent.nousresearch.com/docs/developer-guide/architecture)
- [Documentación oficial](https://hermes-agent.nousresearch.com/docs/)
- [Política de seguridad](https://github.com/NousResearch/hermes-agent/blob/main/SECURITY.md)
- [Advisories del repositorio](https://github.com/NousResearch/hermes-agent/security/advisories)
- [Instalación](https://hermes-agent.nousresearch.com/docs/user-guide/installation)
