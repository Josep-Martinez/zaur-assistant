# Roadmap y criterios de aceptación

## Fase 0 — Base de arquitectura y reglas

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1 — Infraestructura inicial y motor Hermes

**Estado:** árbol cotejado y verificador local, suite, smokes Docker y primera ejecución mock pasaron; inferencia directa con Ollama local también pasó, pero el relay Docker no alcanza el bind loopback del Mac. No aceptar como entrega operativa. No conectar cuentas o datos reales.

### Preparado en el repositorio

- Código Hermes presente bajo `engine/`, fijado en `v0.23.6` + SHA completo. La comparación por API con el árbol GitHub se realizó y GitHub no verificó la firma del commit. `python3 scripts/verify_hermes_vendor.py` pasa en macOS: las 44 diferencias iniciales son CRLF de archivos PowerShell y no hay diferencias normalizadas de contenido o modo. Los cinco archivos previamente ignorados ya están rastreados.
- Instalador adaptado para consumir `engine/`, invocar la etapa oficial `python-deps`, omitir Chromium/CUA, publicar launchers desde el código upstream y entregar actualizaciones al instalador externo de ZAUR. Se ejecutó durante builds Docker ARM64/AMD64; una segunda ejecución en contenedor temporal AMD64 confirmó la salida idempotente. Falta validar instalación limpia y ciclo de vida nativo.
- Perfil local sin proveedor/fallback cloud; toolsets atómicos contrastados con el código del pin; sin MCP declarados; controles nativos de aprobación de memoria/skills.
- Relay local mock/Ollama, Dockerfiles y Compose Ubuntu 24.04, límites y volúmenes.
- Scripts para operación, backup/restore, instaladores Linux/macOS, systemd y LaunchAgent opcional.
- CI centralizado en `.github/` raíz: policy/actionlint, ShellCheck, Ruff, tipado, unittest, regresiones de Hermes, dry-run de instaladores, OSV/licencias y build/smoke de Docker ARM64/AMD64. El smoke usa un proyecto temporal con volúmenes aislados, comprueba límites finitos de CPU, RAM y PIDs en el modelo, y compara valores runtime con Docker inspect. En el Mac Apple Silicon, la suite local de 42 pruebas pasa y Docker Desktop pasa los smokes `linux/arm64` y `linux/amd64` (este último bajo emulación). Ollama `0.40.21` respondió directamente usando `qwen3.5:4b`; el relay de Compose en modo Ollama devolvió health 503 al no alcanzar `127.0.0.1` del host. actionlint, ShellCheck, Ruff, ty y el workflow GitHub siguen sin ejecutarse.
- Se generaron cinco inventarios SPDX 2.3 desde locks Python/PNPM/npm en `docs/research/sbom/`. No representan una instalación final; faltan declaraciones de licencia para 1.554 entradas Python/PNPM, cinco entradas npm y recursos binarios/assets, además de revisión del artefacto de distribución.
- Se eliminó `engine/.github/` después de registrar su estado previo. `tests/test_github_layout.py` impide que vuelva a aparecer una carpeta de CI anidada.
- Evaluación de Desktop/Webapp/Dashboard y rutas de ejecución; no se construyen ni exponen. Se retiró configuración CodeRabbit, `engine/.github/` y cinco skills upstream ligadas a revisión/desarrollo por PR están desactivadas en el perfil. En Compose temporal se confirmó estado de toolsets, skills y plugins CLI, además de conversación mock: `hermes skills list` mostró cero skills Hermes instaladas/activas; `hermes plugins list --plain --json` clasificó 53 de 56 plugins bundled como `enabled`, conforme a los tipos que upstream carga por defecto. Esto no es una traza de módulos importados; falta auditar la carga y los efectos reales. Tampoco se validaron rutas webhook/Git, RPC ni slash commands.
- La política permanente de ZAUR Web prohíbe acceso desde LAN/Internet, túneles, proxies inversos externos y Tailscale. Las conexiones salientes autorizadas siguen permitidas. La accesibilidad negativa del panel/Ollama desde un segundo dispositivo aún requiere una UI y un host Linux reales.

### Criterios pendientes

1. **Parcialmente completado:** el árbol retenido se cotejó con el commit oficial vía GitHub y el verificador automatizado pasa tras normalizar CRLF. La firma no está verificada. Revisar assets/licencias, completar el inventario de licencias Python/PNPM y generar SBOM del artefacto distribuido.
2. **Parcialmente completado:** el instalador se ejecutó durante builds Docker ARM64/AMD64 y una repetición dentro de un contenedor temporal AMD64 confirmó que detecta la fuente ya instalada y termina idempotentemente. Pendiente instalación limpia, validación de `python-deps`, launcher y stamp `external`, actualización manual y rollback en macOS/Linux nativo. La descarga de dependencias de paquetes permanece necesaria; solo la descarga de Hermes se eliminó.
3. **Completado en Docker Desktop de macOS:** imágenes ARM64 y AMD64 construidas; smoke pasa en ambas arquitecturas, con AMD64 bajo emulación. Sigue pendiente repetirlo en Linux real y validar el host de producción.
4. **Parcialmente completado, bloqueante:** `hermes tools list` mostró toolsets habilitados/deshabilitados; `hermes skills list` reportó cero skills instaladas/activas. `hermes plugins list --plain --json` clasificó 53 de 56 plugins bundled como `enabled`, según el default-on de bundled backend/platform/model-provider en el código upstream. Falta inventariar módulos/handlers realmente activos y probar efectos, además de inspeccionar schemas, canales, rutas RPC/slash, hooks y catálogo. Bloquear server-side `/goal`, `/loop`, `/refine`, `/review`, `/yolo`, terminal/RPC y rutas no autorizadas; `disabled_toolsets` no los controla a todos.
5. **Parcialmente completado:** conversación sintética Hermes → relay mock (`ZAUR_INFRA_MOCK_OK`) y persistencia de sesión tras recreación pasaron. En el Mac, `qwen3.5:4b` ya instalado respondió un marcador ficticio por Ollama local v0.40.21. En Compose con modo Ollama el gateway dio health 503 porque el listener Mac solo está en `127.0.0.1` y no es accesible por `host.docker.internal`; Hermes no llegó a inferir. Falta diseñar un puente sin exposición LAN y probar fallo cerrado/fallback desde runtime.
6. Ejecutar comandos de administración, persistencia, backup/restore, permisos, acceso negativo y secretos.
7. Ejecutar smoke en macOS nativo y en Ubuntu/Mint nativo, con launchd/systemd según corresponda.
8. Ejecutar workflow CI real; no hay resultado porque no se publicó ni se abrió PR.

**Bloqueo de dependencias:** la etapa upstream `python-deps` conserva `[all]` (`cron`, `pty`, `mcp`, `uvloop`, `sms`, `acp`, `google`, `web`, `youtube`); `--skip-browser`/`--skip-computer-use` solo excluyen Chromium/CUA. Hermes se instaló dentro de las imágenes Docker, pero no se midieron tamaño/footprint de paquetes. No sustituir por extras reducidos hasta mapear imports dinámicos y pasar regresiones.

## Fase 1B — Simplificación del motor y puertas de ejecución

**Estado:** activa, con cambios de código en curso. El modelo elegido para la siguiente prueba es `qwen3.5:4b`; el id se suministra por configuración/entorno, no se descarga. `config/hermes.yaml` declara el perfil `zaur.security_profile: locked-v1` y el verificador de configuración lo exige.

### Cambios de esta fase

- Auditar y cerrar en backend comandos slash y RPC de ejecución, instalación de extensiones, cron con scripts y hooks ejecutables; preservar conversación, sesiones, aprobaciones y memoria local.
- Hacer que `plugins.enabled: []` deniegue realmente carga e importación de plugins bundled y providers no autorizados. Se permite solo el provider `custom` requerido por el endpoint local configurado; no se añade a la lista de plugins.
- Resolver el papel de cada interfaz: la Webapp de navegador de `apps/desktop` es la mejor referencia y fuente de componentes presentacionales; `engine/web` es un Dashboard distinto, con chat PTY y administración amplia. No activar ninguna como aplicación ZAUR. La Webapp actual necesita una nueva API con allowlist server-side; Electron queda fuera de ejecución/build de ZAUR.
- Inventariar tamaño, dependencias, licencias y rutas dinámicas antes de podar. Los locks contienen 338 dependencias Python, 1.211 entradas PNPM y 1.435 entradas npm; hay licencias sin declarar y fonts/assets por resolver. No se han retirado dependencias todavía porque Hermes instala el extra `[all]` y el descubrimiento dinámico requiere regresiones.

### Criterios de salida

1. Las pruebas negativas llaman a los puntos reales de despacho/carga y confirman que no hay efecto, proceso, import o registro no autorizado.
2. Se distingue en una ejecución real qué plugins se descubren, importan, inicializan y registran; `hermes plugins list` por sí solo no cuenta como traza.
3. Las pruebas de regresión existentes pasan y el informe anota qué pruebas no pueden ejecutarse en el sandbox y por qué.
4. Se documenta qué fuente visual de Desktop/Webapp puede reaprovecharse y qué API nueva hará falta; no se expone el Webapp ni el Dashboard actuales.
5. Se compara el footprint antes/después. Si la poda de dependencias o interfaces no puede justificarse con dependencias dinámicas y pruebas, se registra como pendiente con el riesgo concreto.
6. El inventario de licencias separa código Hermes, dependencias instaladas, lockfiles, fuentes, marcas y assets; el SBOM de locks no se presenta como SBOM de distribución.

**Pendiente bloqueante para dar 1B por completada:** ejecutar las nuevas regresiones en la terminal nativa o CI, inspeccionar import/registro efectivo con el perfil locked, y decidir/validar una poda segura del payload instalado. Los análisis estáticos y los mocks no prueban confinamiento del proceso.

## Fase 1C — Prueba integrada con Ollama local

Solo se declara completada cuando Hermes genera una respuesta por el endpoint local de Ollama usando `qwen3.5:4b` ya instalado, sin fallback ni otro proveedor. La inferencia directa con Ollama ya pasó, pero Hermes→relay→Ollama no: el relay Docker no llega al listener de macOS en loopback. Resolverlo no permite ampliar el bind a LAN, `0.0.0.0` ni añadir túneles; se debe usar una ruta de desarrollo local que conserve el límite loopback o dejarlo pendiente.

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
