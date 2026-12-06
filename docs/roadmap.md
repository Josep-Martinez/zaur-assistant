# Roadmap y criterios de aceptación

## Fase 0 — Base de arquitectura y reglas

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1 — Infraestructura inicial y motor Hermes

**Estado:** implementación parcial; no aceptar como entregada. No conectar cuentas o datos reales.

### Preparado en el repositorio

- Pin Hermes `v0.23.6` + commit completo, instalador que verifica tag y launcher, con navegador/Computer Use omitidos.
- Perfil local sin proveedor/fallback cloud; toolsets atómicos contrastados con el código del pin; sin MCP declarados; controles nativos de aprobación de memoria/skills.
- Relay local mock/Ollama, Dockerfiles y Compose Ubuntu 24.04, límites y volúmenes.
- Scripts para operación, backup/restore, instaladores Linux/macOS, systemd y LaunchAgent opcional.
- Pruebas stdlib, análisis de secretos y workflow CI con builds AMD64/ARM64 y prueba Compose.
- Evaluación de Desktop/Webapp/Dashboard; Webapp upstream se deja apagado.
- Pruebas offline: 22 pasan; 5 pruebas HTTP no pueden enlazar loopback en este sandbox. Bash, config/secretos, Compose estático y dry-run macOS pasan.

### Criterios pendientes

1. Incorporar el árbol completo de Hermes `v0.23.6` / `a6d60eda2aa6d0bf59189a79647ca8e35600a141` como archivos normales en `engine/`; verificar integridad, licencias, atribuciones, conteo/tamaño y ausencia de `.git`. El shell de este entorno no resuelve `github.com`, por lo que la importación sigue pendiente.
2. Adaptar el instalador para usar `engine/` sin clonar upstream ni actualizar Hermes automáticamente; validar instalación offline respecto al motor y documentar actualización/rollback manual.
3. Construir imágenes desde cero y arrancar Hermes con logs/healthchecks reales en Docker ARM64 y AMD64.
4. Confirmar toolsets y plugins efectivos contra runtime exacto, incluidos plugins bundled, `skill_manage`, defaults de catálogo y efectos de instalación/arranque; comprobar las denegaciones, no solo el YAML. Desactivar y probar `/goal`, `/loop`, `/refine`, `/review` y cualquier ruta de ejecución arbitraria, que no se controla con `disabled_toolsets`.
5. Probar respuesta del mock a través de Hermes, acceso Ollama por el endpoint local y ausencia de fallback en rutas principales y auxiliares; inferencia real solo con un modelo que ya exista.
6. Ejecutar comandos de administración, persistencia, backup/restore, permisos, acceso negativo y secretos.
7. Ejecutar smoke en macOS nativo y en Ubuntu/Mint nativo, con launchd/systemd según corresponda.
8. Ejecutar workflow CI real; no hay resultado porque no se publicó ni se abrió PR.

**Bloqueo de dependencias:** la instalación completa del SHA sincroniza `[all]` (`cron`, `pty`, `mcp`, `uvloop`, `sms`, `acp`, `google`, `web`, `youtube`); los flags `--skip-browser`/`--skip-computer-use` solo excluyen Chromium/CUA. PM ofrece `--extra`, pero usarlo en lugar de la etapa completa del instalador no se ha validado. No se instaló Hermes ni se midió el tamaño; probar una selección explícita antes de aceptar el footprint.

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
- Pruebas server-side de autenticación, permisos, CSRF/origin, loopback y acceso remoto HTTPS/VPN separado.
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
