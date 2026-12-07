# Roadmap y criterios de aceptación

## Fase 0 — Base de arquitectura y reglas

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación e infraestructura Hermes

**Estado:** parcial. El verificador oficial pasó el 7 de diciembre en una copia limpia temporal: 28.327 archivos upstream, 57 deltas locales (9 adiciones), 44 CRLF normalizados y 28.336 archivos verificados. Durante la Fase 1B se completó el build actual de las tres imágenes `linux/arm64` y pasó el smoke de Compose con persistencia sintética. El build y smoke AMD64 de la ejecución anterior no se repitieron sobre el código actual; la matrix hosted/QEMU, instalación limpia, launchers y rollback nativos siguen pendientes. La correspondencia de contenido no valida la firma del commit.

| Criterio | Estado |
| --- | --- |
| Fuente Hermes bajo `engine/`, pin y cambios de procedencia | Verificado por el verificador oficial en copia limpia: 57 deltas locales y 9 adiciones autorizadas; firma del commit no verificada |
| Instalación sin clone upstream y filtrado de interfaces en el payload | Staging de fuente limpia medido: 11.588 archivos seleccionados para runtime / 97.874.220 bytes de fuente; el árbol staged ocupa 99.557.527 bytes al incluir sus dos archivos de metadatos. El manifiesto de la imagen construida contiene 11.594 archivos runtime. Pruebas y suites siguen en la fuente; faltan instalación limpia, launchers y rollback nativos |
| Simulador, Docker y persistencia | Build/smoke ARM64 del perfil locked pasan; AMD64 nativo y matrix hosted/QEMU siguen pendientes |
| Licencias, activos y SBOM de distribución | Parcial; inventarios de locks, licencias desconocidas y marcas/activos pendientes |
| Confinamiento de producción | No validado en Mint/Ubuntu; no conectar cuentas reales |

La medición de staging se obtuvo de una fuente limpia derivada del árbol Git y del manifiesto de deltas, sin el entorno virtual ni cachés ignorados del checkout. El payload seleccionado contiene 11.588 archivos y 97.874.220 bytes de contenido fuente; el árbol staged ocupa 99.557.527 bytes en 11.590 archivos físicos al incluir `zaur-runtime-payload.json` (1.683.078 bytes) y `.zaur-vendor.json` (229 bytes). La fuente medida contiene 28.336 archivos y 277.048.110 bytes. Estas cifras describen archivos seleccionados, no el tamaño de imagen o dependencias instaladas. El manifiesto del runtime construido en esta revisión registra 11.594 archivos. Se conserva el extra Python `all`; su poda queda pendiente de imports dinámicos y regresiones.

## Fase 1B — Simplificación del motor y puertas de ejecución

**Estado:** completada para el alcance de infraestructura de desarrollo el 7 de diciembre de 2026. La Fase 1C no se ha iniciado y queda pendiente de que el usuario revise estos resultados. No se conectaron cuentas. `qwen3.5:4b` respondió a una prueba sintética con `OLLAMA_NO_CLOUD=1`; el inventario consultado después lo mostraba modificado hace 12 días, aunque el log no contiene una lista previa a la inferencia.

| Área | Implementado en código/documentado | Evidencia ejecutada en esta revisión | Pendiente |
| --- | --- | --- | --- |
| Slash, CLI, RPC, hooks, MCP y cron | `locked-v1` aplica allowlists, valida sobre JSON-RPC, bloquea discovery/registro/reconciliación MCP y deniega scheduler/rutas cron | Runner canónico: 138 regresiones pasan; incluye entrada inválida de método/params y pruebas MCP/cron. Gateway de imagen inició healthy; smoke confirma denegación de CLI clásico | Los canales siguen desactivados; las rutas/hooks de cada conector futuro requieren pruebas propias antes de habilitarlo |
| Plugins/providers | Admisión por identidad exacta; el diagnóstico cuenta imports/handlers efectivos y dependencias | En imagen ARM64 real, aislada sin red y con rootfs ro: el `PluginManager` descubrió 55 manifests y no importó ni inicializó plugins generales; el subsistema provider cargó la excepción `custom` local, `openai` ausente y endpoint loopback | Mantener allowlist vacía; no es aislamiento OS. Reauditar al cambiar plugins/providers o configurar canales |
| Herramientas efectivas | Config de CLI vacía y toolsets denegados por allowlist atómica | Resolver real de `tools.schemas.get_tool_definitions()` devolvió 0 schemas CLI; gateway denegó CLI clásico en el smoke | Cualquier API de administración futura debe aplicar allowlists en servidor |
| Telemetría | Shared metrics con consentimiento explícito; ZAUR mantiene `enabled: false` y `send: false` | Runner canónico pasó 116 pruebas runtime de relay, updates, desktop y migración de configuración; sin sinks externos activos | Sin pendiente de Fase 1B; telemetría sigue apagada por defecto |
| UI Hermes | Webapp/Dashboard no se habilitan; conservar fuente upstream y crear UI propia más adelante | Revisión de Webapp, dependencias y licencias no halló una frontera segura; ningún componente se reutilizó y el payload excluye interfaces desktop/web | No exponer UI upstream. La UI propia corresponde a su fase, tras validar su API |
| Payload y dependencias | Staging filtra Desktop/Electron, `apps/shared`, TUI, Web, Website, `tests/` y `tests-js/`; la fuente completa queda en `engine/` | Manifest del runtime construido: 11.594 archivos. Smoke confirmó ausentes engine source, Desktop, shared, TUI, Web y Website | Python `all` se conserva; medir dependencias instaladas y evaluarlas antes de podar |
| UI reutilizable | No se extrajo ningún componente: el renderer depende de paquetes compartidos, estado/API del Desktop y bridges de host, sin una frontera revisada para ZAUR | Ningún componente reutilizado ni API integrada | Revisar dependencias y licencias cuando se diseñe la UI propia en su fase correspondiente |
| Licencias y procedencia | Manifiesto de deltas, avisos y verificador local mantenidos; inventarios SPDX basados en locks | Verificador oficial de la fuente pasó previamente en copia limpia; no se reutilizaron componentes UI ni assets de Hermes. SBOM exacto de distribución y licencias de algunos assets quedan pendientes antes de distribuir | No distribuir hasta resolver avisos/assets y completar SBOM; firma upstream no verificada |
| Suite, simulador, sesión/persistencia | Regresiones runtime y de seguridad añadidas al árbol | Suite raíz 71/71; runner canónico 138 regresiones + 116 telemetría; payload 6/6; layout 10/10; cleanup 1/1; build de 3 imágenes ARM64 y smoke pasan; auditorías runtime plugin/provider/tools pasan | Python 3.13, AMD64 hosted, Linux nativo y CI completo siguen pendientes fuera de aceptación de infraestructura 1B |

**Criterio de salida 1B:** cumplido para el perfil locked de desarrollo: las regresiones canónicas, gates de telemetría, auditoría efectiva del runtime, build y smoke actual tienen evidencia ejecutada. La prueba directa de Ollama únicamente confirma que el modelo existente responde; no valida el flujo Hermes→Ollama. El aislamiento nativo y licencias/SBOM de distribución permanecen como bloqueos para producción/publicación en las fases correspondientes.

**Validación de esta revisión (7 dic):** suite raíz 71/71; runner canónico Hermes 138 tests de locked/MCP/cron/sesiones/RPC y 116 de telemetría; payload 6/6; layout/preflight 10/10; cleanup 1/1; auditoría config/GitHub/Compose/límites y `git diff --check` pasan. Build ARM64 exit 0 creó Hermes, relay y backup. Smoke Compose exit 0 después de corregir el symlink Python del PM y cambiar el smoke para afirmar el bloqueo CLI esperado y consultar directamente el relay mock. La inspección dinámica real de la imagen registró 55 manifests y 0 imports/inicializaciones por el `PluginManager`; el subsistema provider cargó solo `custom`, con endpoint local y sin fallback. La resolución CLI dio 0 schemas y MCP quedó vacío. La inferencia directa Ollama `qwen3.5:4b` respondió `4` con `OLLAMA_NO_CLOUD=1`. Webapp no tiene frontera visual reutilizable aprobada. Ninguna de estas comprobaciones inicia la Fase 1C.

## Fase 1C — Conversación Hermes con Ollama local

**Estado:** no iniciada; pendiente de que el usuario revise los resultados de la Fase 1B. El 7 de diciembre Ollama respondió directamente a una operación aritmética sintética con `qwen3.5:4b` y `OLLAMA_NO_CLOUD=1`; eso no cuenta como Hermes→Ollama. Una consulta posterior de `ollama list` mostró el modelo modificado hace 12 días, pero el log no registra el inventario previo. El relay mock pasó en smoke. La ruta al Ollama del Mac y la integración Hermes→Ollama quedan fuera de esta fase.

**Aceptación:** Hermes debe completar una conversación sintética usando únicamente Qwen 3.5 4B ya instalado por Ollama en loopback, mantener sesión/persistencia, comprobar la ruta local efectiva y fallar claramente si Ollama cae, sin fallback ni llamada a proveedor externo. No ampliar el bind del host, publicar puertos ni usar túneles. Esta aceptación no se ha ejecutado; espera revisión del usuario de la Fase 1B.

## Fase 2 — Confinamiento Linux y operación reproducible

**Objetivo:** validar usuario de servicio, sistema de archivos y red en una instalación nativa Linux aislada.

Aceptación:

- VM/dispositivo Ubuntu 24.04 y Linux Mint 22.3 limpios en AMD64; instalar, actualizar, rollback, backup/restore y desinstalar conservando datos.
- Probar en proceso real reglas systemd, usuario, capacidades, sockets, permisos de Hermes/Ollama, IPv4/IPv6, logs y persistencia.
- Probar CI de construcción y runtime para ARM64 y AMD64; no se necesitan credenciales ni acceso CI a un repositorio Hermes separado.
- Revisar toolsets con Hermes; intentar llamadas prohibidas y confirmar denegación efectiva.
- Determinar si systemd nativo basta frente a prompt injection; hasta entonces no usar fuentes personales hostiles.

## Fase 3 — ZAUR Web y administración

Aceptación:

- Revisar código exacto de APIs y protocolo gateway de Hermes `v0.23.6` en instalación funcional.
- Diseñar UI ZAUR multiplataforma para chat, modelo, sesiones, integraciones, permisos, cron, respaldos, logs y estado sin terminal rutinaria.
- Backend/puente mínimo solo si el gateway carece de controles de permiso necesarios; nunca duplicar loop de agente.
- Frontend, backend, gateway administrativo y Ollama enlazados solo a loopback o sockets Unix. Sin acceso LAN/remoto, túnel, proxy inverso externo ni Tailscale; conexiones salientes de conectores autorizados con destinos acotados.
- Autenticación local y autorización server-side; pruebas para CSRF, XSS, SSRF, DNS rebinding, Host/Origin hostiles y procesos/páginas locales no autorizados.
- Comprobación de listeners IPv4/IPv6 y prueba desde un segundo dispositivo de que panel y Ollama no son alcanzables. Autenticación y permisos de canales de mensajería independientes de la web.
- La Webapp upstream sigue desactivada hasta que sus capacidades de terminal/host-file se retiren o aíslen en backend.

## Fase 4 — Canales y notificaciones

Evaluar Telegram y Slack primero por allowlist, permiso mínimo y control de operador. Habilitar canal solo con pruebas de identidad/no autorización y tras bloquear los comandos de autonomía del gateway. Teams depende de requisitos de organización; WhatsApp solo con API oficial/condiciones/coste compatible; iMessage depende de un Mac puente continuo. No Siri.

## Fase 5 — Correo de solo lectura y adjuntos

Gmail/Outlook lectura, scopes OAuth mínimos, búsqueda y resúmenes. Adjuntos PDF/Word/imagen con tamaño/tipo permitidos, extractor local y límites de memoria. Pruebas sintéticas contra prompt injection y no-escritura, sin cuentas reales hasta cerrar riesgos.

## Fase 6 — Calendarios, tareas y resúmenes

Outlook/Apple Calendar lectura y detección determinista de fechas/conflictos/tiempo libre. Crear o modificar eventos Apple tras confirmación concreta. Reutilizar el scheduler cron de Hermes solo para jobs configurados por el operador mediante operaciones y plantillas limitadas. Añadir resúmenes configurables por hora, zona, días, frecuencia, canal, fuentes y detalle; el modelo no puede crear jobs ni scripts arbitrarios.

## Fase 7 — Investigación, documentos, archivos y seguimiento

- Navegación web y extracción separadas de conectores que manejan datos personales; dominios/rutas y salida de red acotados.
- Investigación académica/mercado y cambios/precios con fuentes citadas y timestamps.
- Documentos y archivos solo en raíces explícitamente autorizadas.
- GitHub PR/checks read-only; sin revisar código, commits, branches o merges.
- Plataformas educativas por API/mecanismo permitido; Home Assistant scopes/dispositivos permitidos y autorización por efecto.

## Fase 8 — Rendimiento y distribución

Medir en mini-PC AMD64: RAM/CPU/temperatura, latencia, throughput, carga bajo demanda, descarga de memoria, contexto, concurrencia, extracción de documentos y navegador. Elegir modelo/quant solo tras prueba real. Completar update/backup/restore/desinstalación macOS, instalación Mint limpia, inventario licencias y SBOM.

## Fase 9 — Auditoría, endurecimiento y validación integral de seguridad

**Bloqueante antes de publicar ZAUR o utilizarlo en producción con cuentas personales.** La seguridad se implementa en cada fase; esta fase verifica los límites completos y añade endurecimiento con evidencia operacional. No se considera superada mediante revisión estática, CI o escáneres automáticos solamente.

### Alcance obligatorio

- Auditoría completa del código heredado de Hermes, superficie de ataque, capacidades, rutas RPC/slash, hooks, plugins, skills, gateway y componentes no necesarios; eliminación progresiva con licencias, dependencias, delta y regresiones.
- Auditoría de dependencias directas/transitivas, vulnerabilidades, licencias, SBOM y procedencia de artefactos.
- Threat modeling actualizado para operador local, procesos locales, contenido hostil, servicios salientes, intrusos LAN y fallos del host; pentest controlado sin datos personales.
- Pruebas de prompt injection y de denegación para herramientas, aprobación, identidad, permisos, autorización de efectos y canales.
- Confinamiento efectivo de procesos: usuarios/grupos, capacidades, systemd, AppArmor, aislamiento de servicios y protección contra escalada de privilegios; medirlo en Linux Mint 22.3/Ubuntu 24.04 real.
- Protección de credenciales, scopes mínimos, rotación y redacción de logs; seguridad de cada integración y ausencia de escrituras no autorizadas.
- Restricciones del sistema de archivos y red: rutas permitidas, symlinks, permisos, egress autorizado, listeners loopback, sockets y pruebas negativas desde otro dispositivo.
- Seguridad de APIs internas y ZAUR Web: authn/authz server-side, CSRF, XSS, SSRF, DNS rebinding, Host/Origin y sesiones.
- Límites medidos de CPU, RAM, almacenamiento, procesos, concurrencia, tamaño de solicitudes, retención de logs y protección contra denegación de servicio.
- Backups cifrados con integridad, restauración completa verificada y recuperación ante fallos parciales. Actualizaciones fijadas/verificadas, backup previo, rollback y recuperación ante reinicio.
- Prueba continua de al menos 72 horas en el hardware/OS de producción, incluyendo cargas representativas, reinicios, errores de red, Ollama no disponible, disco/recursos agotados y recuperación automática/manual.
- Auditoría de privacidad: no hay datos, prompts, adjuntos, credenciales ni metadatos sensibles en logs, telemetría, CI, reportes o artefactos; probar ausencia de fuga.

### Criterio de aceptación

No quedan hallazgos críticos/altos abiertos sin mitigación aceptada; cada límite de seguridad tiene una prueba ejecutada y evidencia revisable; restore, rollback y recovery pasan; 72 h concluyen sin fuga ni degradación fuera de límites; el acceso al panel desde otro dispositivo falla en IPv4 e IPv6; y no se conectan cuentas reales hasta cerrar y revisar todos los criterios.
