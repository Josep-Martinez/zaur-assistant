# Roadmap y criterios de aceptación

## Fase 0 — Base de arquitectura y reglas

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación e infraestructura Hermes

**Estado:** parcial. El verificador oficial pasó el 7 de diciembre en una copia limpia temporal: 28.327 archivos upstream, 57 deltas locales (9 adiciones), 44 CRLF normalizados y 28.336 archivos verificados. El build manual inicial construyó `zaur-backup` y `zaur-llm-gateway`; Hermes falló primero por un `COPY` ausente y, tras corregirlo, por permisos de la ruta Python predeterminada de uv. El Dockerfile y el cleanup del wrapper ya se corrigieron; aún falta construir tras ambos arreglos. Los smokes Docker ARM64 y AMD64 y la persistencia siguen siendo evidencia previa. La correspondencia de contenido no valida la firma del commit.

| Criterio | Estado |
| --- | --- |
| Fuente Hermes bajo `engine/`, pin y cambios de procedencia | Verificado por el verificador oficial en copia limpia: 57 deltas locales y 9 adiciones autorizadas; firma del commit no verificada |
| Instalación sin clone upstream y filtrado de interfaces en el payload | Staging actual: 11.588 archivos runtime / 97.874.220 bytes de fuente; el árbol staged ocupa 99.557.527 bytes al incluir sus dos archivos de metadatos. Pruebas y suites siguen en la fuente; faltan instalación limpia, launchers y rollback nativos |
| Simulador, Docker multiarch y persistencia | Pasaron en ejecución previa; pendiente rerun tras cambios locked |
| Licencias, activos y SBOM de distribución | Parcial; inventarios de locks, licencias desconocidas y marcas/activos pendientes |
| Confinamiento de producción | No validado en Mint/Ubuntu; no conectar cuentas reales |

La medición actual se obtuvo de una fuente limpia derivada del árbol Git y del manifiesto de deltas, sin el entorno virtual ni cachés ignorados del checkout. El payload contiene 11.588 archivos runtime y 97.874.220 bytes de contenido fuente; el árbol staged ocupa 99.557.527 bytes en 11.590 archivos físicos al incluir `zaur-runtime-payload.json` (1.683.078 bytes) y `.zaur-vendor.json` (229 bytes). La fuente medida contiene 28.336 archivos y 277.048.110 bytes. Estas cifras describen archivos seleccionados, no el tamaño de imagen o dependencias instaladas. Se conserva el extra Python `all`; su poda queda pendiente de imports dinámicos y regresiones.

## Fase 1B — Simplificación del motor y puertas de ejecución

**Estado:** código de bloqueo y regresiones implementados; Fase 1B sigue abierta. El modelo previsto es `qwen3.5:4b`, ya instalado; no se descargó ningún modelo. La inferencia local sintética directa respondió correctamente con `OLLAMA_NO_CLOUD=1`, pero no se integró Hermes con Ollama. La configuración selecciona provider `custom` con URL/modelo por entorno; su URL efectiva aún debe comprobarse desde el runtime.

| Área | Implementado en código/documentado | Evidencia ejecutada en esta revisión | Pendiente |
| --- | --- | --- | --- |
| Slash, CLI, RPC, hooks, MCP y cron | `locked-v1` aplica allowlists, valida el sobre JSON-RPC, bloquea discovery/registro/reconciliación MCP y deniega scheduler y rutas cron | Regresiones seleccionadas de MCP, cron, sesiones y WebSocket JSON-RPC pasaron; las cinco pruebas de `cron_fire_control` pasaron 5/5 en ejecución manual en el host. El gateway real no arrancó en el sandbox por el socket de control | Arrancar gateway en runner compatible; cubrir entradas RPC/stream-json desde runtime |
| Plugins/providers | Admisión por identidad exacta de `plugins.enabled`; los diagnósticos inspeccionan registros efectivos y dependencias | Pasó la regresión de política; CLI temporal listó 56/56 plugins como `not enabled` y todos los toolsets CLI como desactivados | Obtener traza del gateway instalado sobre imports, handlers, hooks y dependencias; el listado CLI no la sustituye |
| Telemetría | Perfil/config y código de shared metrics preparados para denegar envío/colección | Sin evidencia de ejecución de los nuevos gates | Probar configuración migrada con opt-in y comprobar ausencia de envío |
| UI Hermes | No se habilita; Dashboard/PTY con gate en código; fuente Webapp/Desktop retenida | La revisión de dependencias no encontró un componente UI extraíble con frontera ZAUR segura; no se ejecutó el mount | Probar mount legacy y RPC nativo por separado; diseñar UI propia en su fase |
| Payload y dependencias | Staging excluye Desktop/Electron, `apps/shared`, TUI, Web, Website, `tests/` y `tests-js/`; la fuente queda en `engine/` | Medición reproducida: 11.588 archivos runtime / 97.874.220 bytes de fuente; árbol staged 99.557.527 bytes; tests de payload 6/6 | Medir instalación/dependencias; Python `all` sigue igual |
| UI reutilizable | No se extrajo ningún componente: el renderer depende de paquetes compartidos, estado/API del Desktop y bridges de host, sin una frontera revisada para ZAUR | Ningún componente reutilizado ni API integrada | Revisar dependencias y licencias cuando se diseñe la UI propia en su fase correspondiente |
| Licencias y procedencia | Manifiesto de deltas y verificador local mantenidos; inventarios SPDX de locks | Verificador oficial pasó en copia limpia con 57 deltas; licencias y SBOM final siguen incompletos | Resolver avisos/assets y generar SBOM del artefacto; firma upstream no verificada |
| Suite, simulador, sesión/persistencia | Regresiones runtime y de seguridad añadidas al árbol | Suite raíz 71/71; subset Hermes 133 passed; cron manual 5/5; payload 6/6; Docker layout/preflight 10/10; cleanup 1/1; CLI Hermes temporal lista plugins/toolsets bajo locked-v1 | Runner canónico Hermes y gateway real bloqueados por sockets; build posterior a ambos fixes y smoke de las tres imágenes |

**Criterio de salida 1B:** no se cumple todavía. Faltan runner canónico y pruebas bloqueadas por sockets, auditoría de carga efectiva del gateway, build/smoke Docker actuales y revisión final de licencias/aislamiento. Las regresiones aprobadas y el listado CLI prueban guards y estado declarado; no demuestran confinamiento del proceso ni imports efectivos.

**Validación de esta revisión (7 dic):** suite raíz 71/71; subset Hermes seleccionado 133 passed (40 warnings), incluida la regresión de política de plugins y los casos NaN/Infinity anidados; cron manual 5/5; payload 6/6; Docker layout/preflight 10/10; cleanup 1/1; auditoría de configuración, política GitHub, Compose estático, límites de recursos, sintaxis Bash/Python y `git diff --check` pasaron. El runner canónico Hermes no llegó a colección por `/var/tmp/hermes-pytest-*`. El CLI real de Hermes corrió en Python 3.14.2 aislado: 56 plugins `not enabled`, toolsets CLI desactivados. `gateway run` falló antes del arranque porque el sandbox denegó el socket Unix de control. El verificador oficial pasó en una copia limpia temporal. La inferencia directa con `qwen3.5:4b` pasó; Hermes→Ollama no se probó. El build manual inicial construyó backup y relay, pero Hermes falló por un `COPY` ausente; tras corregirlo, Hermes falló al descargar Python 3.14 en la ruta uv no escribible. El Dockerfile y el wrapper ya se corrigieron, pero aún no se ha ejecutado otro build ni smoke. No se observó carga efectiva de plugins.

## Fase 1C — Conversación Hermes con Ollama local

**Estado:** no completada. El 7 de diciembre Ollama respondió directamente al prompt sintético con `qwen3.5:4b` y `OLLAMA_NO_CLOUD=1`; esa prueba no cuenta como Hermes→Ollama. El relay Compose había devuelto HTTP 503 en evidencia previa. Los builds manuales construyeron backup y relay, pero la etapa Hermes falló primero por un `COPY` ausente y después por permisos en la ruta Python de uv. Ambos fallos se corrigieron en código; falta repetir el build y el smoke. La Fase 1C no se inicia formalmente hasta revisar los resultados de la Fase 1B.

**Aceptación:** Hermes debe completar una conversación sintética usando únicamente Qwen 3.5 4B ya instalado por Ollama en loopback, mantener sesión/persistencia, comprobar la ruta local efectiva y fallar claramente si Ollama cae, sin fallback ni llamada a proveedor externo. No ampliar el bind del host, publicar puertos ni usar túneles. La ejecución actual queda pendiente de la salida del runner y la revisión de seguridad.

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
