# Roadmap y criterios de aceptación

## Fase 0 — Base de arquitectura y reglas

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación e infraestructura Hermes

**Estado:** parcial. Evidencia previa del 6 de diciembre de 2026, en sesiones macOS/Docker Desktop: Hermes v0.23.6 respondió al mock, hubo persistencia tras recrear un contenedor, los builds/smokes Docker ARM64 y AMD64 pasaron (AMD64 emulado), y una ejecución de verificación contra la línea base local normalizó CRLF. No se repitió esta evidencia sobre los cambios actuales. La correspondencia no valida la firma del commit.

| Criterio | Estado |
| --- | --- |
| Fuente Hermes bajo `engine/`, pin y cambios de procedencia | Preparado; el estado actual debe cotejarse de nuevo y registrar los deltas locales |
| Instalación sin clone upstream y filtrado de interfaces en el payload | Código preparado y payload medido en staging; falta instalación limpia, launchers y rollback nativos |
| Simulador, Docker multiarch y persistencia | Pasaron en ejecución previa; pendiente rerun tras cambios locked |
| Licencias, activos y SBOM de distribución | Parcial; inventarios de locks, licencias desconocidas y marcas/activos pendientes |
| Confinamiento de producción | No validado en Mint/Ubuntu; no conectar cuentas reales |

En la medición del payload de esta revisión, el staging filtrado contiene 21.356 archivos y 184.749.775 bytes de contenido. La línea base de fuente medida contiene 28.334 archivos y 276.996.670 bytes. La diferencia describe archivos seleccionados para el payload, no una reducción del tamaño de imagen, dependencias instaladas o bloques de disco. Se conserva el extra Python `all`; su poda queda pendiente de imports dinámicos y regresiones.

## Fase 1B — Simplificación del motor y puertas de ejecución

**Estado:** código de bloqueo y regresiones preparado; validación final de esta revisión pendiente. El modelo previsto es `qwen3.5:4b`, ya instalado en la evidencia previa; no se descargará otro. La configuración selecciona provider `custom` con URL/modelo por entorno para hablar con el endpoint local compatible de Ollama. La URL efectiva debe comprobarse en runtime.

| Área | Implementado en código/documentado | Probado antes de esta revisión | Pendiente |
| --- | --- | --- | --- |
| Slash, CLI, RPC, hooks y cron | Perfil `locked-v1` y guardas deterministas en puntos de carga, CLI y gateway | No hay evidencia de ejecución para el código actual | Ejecutar pruebas negativas reales, incluida invocación directa del RPC y rutas `stream-json` |
| Plugins/providers | Allowlist y guardas preparadas; la configuración vacía no demuestra que los plugins bundled no se importen | El listado del 6 dic mostró 53/56 plugins bundled como `enabled`; no midió imports y no se repitió en esta revisión | Ejecutar runtime y contar descubrimientos/imports/inicios/handlers/herramientas y dependencias; probar denegaciones |
| Telemetría | Perfil/config y código de shared metrics preparados para denegar envío/colección | Sin evidencia de ejecución de los nuevos gates | Probar configuración migrada con opt-in y comprobar ausencia de envío |
| UI Hermes | No se habilita; Dashboard/PTY con gate en código; fuente Webapp/Desktop retenida | Inventario previo de capacidades | Probar mount legacy y RPC nativo por separado |
| Payload y dependencias | Staging excluye Desktop/Electron, apps/shared, TUI, Web y Website; la fuente queda en `engine/` | Stage verificado: 21.356 archivos / 184.749.775 B de contenido; fuente: 28.334 / 276.996.670 B | Medir instalación/dependencias; Python `all` sigue igual |
| UI reutilizable | Desktop Webapp/renderer y componentes compartidos son candidatos; nada extraído aún | Ningún componente reutilizado ni API integrada | Verificar licencias/deps y seleccionar módulos solo para una fase de UI posterior |
| Licencias y procedencia | SBOM de locks e inventario existente | Evidencia previa, incompleta | Actualizar manifiesto de deltas y licencias; el SBOM de locks no es el del artefacto |
| Suite, simulador, sesión/persistencia | Fixtures y regresiones añadidas al árbol | Suite histórica no cubre cambios actuales | Runner canónico de Hermes, suite root y smoke del simulador después de estos cambios |

**Criterio de salida 1B:** no se cumple hasta que pasen las pruebas actuales por los runners requeridos, se documenten llamadas permitidas y denegadas desde entradas reales, se observe la carga efectiva en runtime y se revisen procedencia/licencias. Los mocks y análisis estáticos no demuestran aislamiento del proceso.

**Validación de esta revisión (7 dic):** pasaron `python3 scripts/config_audit.py config/hermes.yaml`, `PYTHONDONTWRITEBYTECODE=1 python3 tests/test_hermes_runtime_payload.py` (6), `python3 -m unittest discover -s tests -p test_docker_runtime_layout.py -v` (2), `bash -n scripts/compose-smoke.sh` y `git diff --check`. La suite raíz ejecutó 58 pruebas (53 correctas, 5 errores al denegarse `socket.bind` en el sandbox); el runner canónico Hermes falló antes de colección al no poder crear `/var/tmp/hermes-pytest-*`. No se ejecutaron las regresiones de RPC/sesiones ni el inventario real de plugins. Docker, Ollama y GitHub no fueron accesibles en esta sesión; la imagen multi-stage solo pasó una inspección estructural y no se construyó.

## Fase 1C — Conversación Hermes con Ollama local

**Estado:** no completada. Evidencia previa del 6 de diciembre: Ollama v0.40.21 respondió directamente con `qwen3.5:4b` y marcador sintético; el relay Compose en modo Ollama devolvió HTTP 503 por el bind loopback del Mac, y Hermes no llegó a inferir. Esa prueba directa no cuenta como Hermes→Ollama. El 7 de diciembre el sandbox no permitió acceder al loopback/Ollama; no se ejecutó una conversación integrada sobre los cambios actuales.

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
