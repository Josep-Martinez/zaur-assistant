# Roadmap y criterios de aceptación

## Fase 0 — Arquitectura y planificación

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación de Hermes

**Estado:** parcial. Snapshot actual: HEAD `ae6caaf6246151491de9f359dabd543ca1760797`, tree HEAD `5f526722846e510a47834d54f798f82f60a35ee3`. La procedencia se verificó contra objetos oficiales en el archive limpio del HEAD anterior `3d724ab` (28.327 archivos upstream, 74 exclusiones, 71 deltas, 44 CRLF normalizados, cero diferencias inesperadas); en esta continuación se actualizaron hashes declarados de tres deltas Hermes por cambios Ruff equivalentes, pero el verificador volvió a fallar antes de compararlos porque el `engine/` vivo contiene artefactos ignorados (`.hermes`, `.pytest_cache`, `.ruff_cache`, `.venv`). La correspondencia del contenido actual requiere revalidación en archive limpio. La firma del pin no es verificable. OSV se mantiene en 60 advisories canónicos (2 críticas/33 altas/20 moderadas/5 bajas; 10 filas placeholder, quedan 57 filas atribuibles); no se cambiaron locks y no se redujo el riesgo. Quedan licencias, SBOM de instalado/artefacto, build Nix y CI hosted.

| Criterio | Estado |
| --- | --- |
| Fuente Hermes, pin y delta ZAUR identificados | Pasado para correspondencia del contenido: tag `v0.23.6` objeto `da946250c0b2007b2a0b04efe51815849fa63ed3` → commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141` → tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`; 9 adiciones, 62 modificaciones y 74 exclusiones deliberadas (71 deltas declarados). Autenticidad criptográfica pendiente: `git verify-tag` devolvió `error: no signature found`. |
| Rutas, modos, contenido, EOL, ignored files y árbol limpio | Pasado en archive limpio: 28.327 archivos upstream + 9 adiciones autorizadas = 28.336 archivos / 277.050.746 bytes; 71 deltas totales (9/62), 44 EOL normalizados, cero divergencias inesperadas; 5 rutas previamente ignoradas están rastreadas y coinciden con blobs oficiales; 0 gitlinks/symlinks/LFS en las extracciones. Symlinks de `.venv` del checkout se preservaron y no son parte del archive. |
| Instalación sin clone/submodules y sin construir UI | Evidencia previa del 7 dic: la instalación experimental desde un `git archive` utilizó `engine/` y launchers, sin clonar Hermes ni construir Web/Desktop/Website. No fue offline; descargó bootstrap y dependencias fijadas. El árbol de instalación de esta revisión no se reinstaló. |
| CI/CD, pins y layout | Pasado localmente: validador de política actualizado a la SHA oficial de QEMU v4.4.0, acción fijada por SHA completo; `actionlint` 1.7.12 temporal se verificó por checksum y pasó; workflow YAML/policy y `engine/.github/` ausente comprobados. ShellCheck no disponible en este Mac y GitHub Actions hosted no se ejecutó. |
| Tests, build/runtime, compatibilidad | En la continuación actual: raíz **136/136**, Hermes locked **138/138**, telemetría **116/116**, Ruff motor/scripts/tests y ty scripts pasan; evidencia persistente en `.zaur/dev-evidence/` referida por [testing-and-ci.md](testing-and-ci.md). Build/smoke ARM64 y AMD64 emulado pasan en esta sesión. El formato global Ruff falla en 13 archivos existentes y no se ejecutó hosted CI. Python 3.13 hosted, AMD64 físico y Linux nativo siguen pendientes. |
| Dependencias, licencias, plugins, skills y recursos | Parcial: 7 SBOM SPDX de locks. El rescan OSV posterior a los updates encontró 164 ocurrencias; al deduplicar aliases y paquetes quedan 67 filas/60 advisories canónicos y 16 package@version. Diez filas corresponden al root placeholder `hermes-agent==0.0.0`; 57 son atribuibles a dependencias (50 advisories: 2 críticas, 32 altas, 15 moderadas, 1 baja). Los 60 IDs se cotejaron con la API OSV. Los dos críticos `cross-spawn@7.0.6` y `websocket-driver@0.7.5` siguen pendientes. npm ci dry-run pasó; Nix no está instalado y su build/hash fixed-output quedan sin verificar. Licencias y SBOM instalado/imagen/distribución siguen parciales. Photon/eSpeak/WhatsApp/assets aún tienen dudas de licencia; falta SBOM de instalación/imagen/distribución y CI hosted.
| Instalación/operación Linux y confinamiento | Pendiente de Fase 2; no se validó Mint/Ubuntu, systemd/AppArmor, actualización/rollback ni confinamiento de host. No conectar cuentas reales. |

La medición de staging (11.588 archivos de payload) pertenece a la ejecución histórica de 1B; el árbol Git verificado el 8 dic contiene 28.336 archivos y 277.050.746 bytes (71 deltas: 9 adiciones y 62 modificaciones). El payload seleccionado contiene 97.874.220 bytes de fuente; el árbol staged mide 99.557.527 bytes y el manifiesto de imagen histórico 11.594 archivos. Estas cifras no representan dependencias instaladas ni tamaño de imagen. Se conserva el extra Python `all`; su poda queda pendiente.

## Fase 1B — Simplificación del motor

**Estado:** completada para el alcance de infraestructura de desarrollo el 7 de diciembre de 2026. La Fase 1C comenzó después de esa revisión y sigue en curso. No se conectaron cuentas. La prueba de Fase 1B con Ollama directo no se usa como sustituto de la conversación Hermes→Ollama, que ahora tiene su propia evidencia en la sección 1C.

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

**Criterio de salida 1B:** cumplido para el perfil locked de desarrollo: las regresiones canónicas, gates de telemetría, auditoría efectiva del runtime, build y smoke actual tienen evidencia ejecutada. La prueba directa incluida en esta fase solo confirma que Ollama responde; la conversación real Hermes→Ollama está registrada por separado en Fase 1C. El aislamiento nativo y licencias/SBOM de distribución permanecen como bloqueos para producción/publicación en las fases correspondientes.

**Validación de la Fase 1B (7 dic):** suite raíz 71/71; runner canónico Hermes 138 tests de locked/MCP/cron/sesiones/RPC y 116 de telemetría; payload 6/6; layout/preflight 10/10; cleanup 1/1; auditoría config/GitHub/Compose/límites y `git diff --check` pasan. Build ARM64 exit 0 creó Hermes, relay y backup. Smoke Compose exit 0 después de corregir el symlink Python del PM y cambiar el smoke para afirmar el bloqueo CLI esperado y consultar directamente el relay mock. La inspección dinámica real de la imagen registró 55 manifests y 0 imports/inicializaciones por el `PluginManager`; el subsistema provider cargó solo `custom`, con endpoint local y sin fallback. La resolución CLI dio 0 schemas y MCP quedó vacío. La inferencia directa Ollama `qwen3.5:4b` respondió `4` con `OLLAMA_NO_CLOUD=1`. Esa evidencia pertenece a 1B; la conversación real se registra por separado en 1C.

## Fase 1C — Inferencia local real

**Estado:** en curso; no se declara completada. La instalación y conversación real desde un gateway Hermes `locked-v1` hacia Ollama constan en los registros del 7 de diciembre, pero no se repitieron sobre el árbol actual. La prueba usó un cliente temporal cuyo SHA difiere del cliente versionado actual. En esta continuación no se inició ZAUR ni se realizó inferencia: el proceso Ollama observado declara `OLLAMA_NO_CLOUD=0`, y no existe confinamiento macOS adecuado. `start`/`restart` siguen fallando cerrados con exit 65 y `--enable-launchd` con exit 17.

| Criterio | Estado y evidencia verificable (incluye registros previos) |
| --- | --- |
| 1. Instalación experimental y arranque reproducible | Parcial: instalación limpia anterior desde `git archive HEAD` utilizó código `engine/` y dependencias fijadas sin clonar Hermes. No existe todavía un launcher de arranque confinado repetible; `start`/`restart` se deniegan con exit 65. El entorno dev se reconstruyó con `uv sync --locked --group dev --no-install-project`, pero el motor no se arrancó en esta continuación. |
| 2–3. Conexión de ZAUR con Ollama y uso efectivo del modelo | Evidencia previa ejecutada: cliente ZAUR → WebSocket gateway Hermes → provider `custom` → Ollama loopback → `qwen3.5:4b`, con fallback nulo; no revalidado con el cliente/fingerprint actual. |
| 4. Conversaciones reales de varios turnos | Evidencia previa: diálogo sintético en español e inglés, seguimiento de instrucciones y cuatro turnos reales; ejecución actual pendiente por falta de confinamiento verificable. |
| 5. Contexto, persistencia y sesiones independientes | Evidencia previa con límites: transcript reanudado tras reinicio y sesiones separadas; el modelo recordó `PLUM-CEDAR-872` en un caso y falló recuperación semántica en otro. No acredita memoria de largo plazo ni revalidación actual. |
| 6. Respuestas estructuradas | Parcial: el modelo devolvió JSON válido en una prueba y JSON dentro de fences en otra; el cliente transmite texto y aún no valida un esquema estructurado en servidor. |
| 7. Herramientas autorizadas y memoria | Pendiente: no hay herramienta permitida ni perfil sintético de tool-call; cero schemas es el estado seguro de referencia. La regresión de memoria confirma denegación si falta el módulo de aprobación, pero no hay prueba de memoria larga/runtime. |
| 8–9. Sin fallback cloud y controles 1B durante inferencia | Evidencia anterior parcial: proceso Ollama controlado llevaba `OLLAMA_NO_CLOUD=1`; provider `custom`, fallback vacío, MCP vacío, cero schemas y `yolo=false`; Seatbelt denegó una IP externa. Comprobación actual de solo lectura encontró que el servidor Ollama GUI tiene `OLLAMA_NO_CLOUD=0`, por lo que la inferencia se bloqueó. Plugins/hooks/cron no se auditaron desde runtime macOS actual. Loopback general previo no constituye sandbox. |
| 10. Recuperación ante errores | Parcial: timeout real pidió cancelar la admisión y la sesión pudo reanudarse; con Ollama detenido hubo reintentos locales, sin fallback, y el límite de cliente canceló tras 30 s. Reinicio del gateway, dos peticiones simultáneas y cola de Ollama también se probaron. Falta validar respuesta final legible ante modelo ausente, contexto excesivo, JSON inválido, cancelación confirmada en todos los estados y todos los ciclos de recuperación. |
| 11. Mediciones reales de rendimiento | Parcial: tres repeticiones por contexto 4096/8192, una fría y dos calientes; los resultados y límites están en [testing-and-ci.md](testing-and-ci.md). Muestra corta, solo M5/Metal/MLX, no es baseline de producción. |
| 12. Regresiones | En esta continuación: raíz 136/136, Hermes locked 138/138, telemetría 116/116, todas exit 0 con evidencia persistente en `.zaur/dev-evidence/`. No equivalen a CI hosted ni a integración real repetida. |
| 13. Comandos de operación | Parcial: `ollama-check`, `health`, `chat`, `logs` y `status` están documentados. `start`/`restart` fallan cerrados (65); `--enable-launchd`/generación del LaunchAgent falla (17). `stop` ahora limita `launchctl bootout` al LaunchAgent exacto de ZAUR, tiene timeouts y falla si no puede verificar el job; no detiene gateways manuales ni ofrece un ciclo completo. El comportamiento se cubre en `tests/test_macos_zaur_cli.py`. |
| 14. Roadmap | Actualizado con el estado y evidencias reales; 1C sigue abierta. |

No se descargaron modelos. La inferencia y mediciones disponibles son históricas, únicamente con `qwen3.5:4b`. El cierre de servicios de esta ejecución se registra en [testing-and-ci.md](testing-and-ci.md). La Fase 2 permanece pendiente y no se inicia.

## Fase 2 — Confinamiento y operación

**Objetivo:** validar usuario de servicio, sistema de archivos y red en una instalación nativa Linux aislada.

Aceptación:

- VM/dispositivo Ubuntu 24.04 y Linux Mint 22.3 limpios en AMD64; instalar, actualizar, rollback, backup/restore y desinstalar conservando datos.
- Probar en proceso real reglas systemd, usuario, capacidades, sockets, permisos de Hermes/Ollama, IPv4/IPv6, logs y persistencia.
- Probar CI de construcción y runtime para ARM64 y AMD64; no se necesitan credenciales ni acceso CI a un repositorio Hermes separado.
- Revisar toolsets con Hermes; intentar llamadas prohibidas y confirmar denegación efectiva.
- Determinar si systemd nativo basta frente a prompt injection; hasta entonces no usar fuentes personales hostiles.

## Fase 3 — ZAUR Web

Aceptación:

- Revisar código exacto de APIs y protocolo gateway de Hermes `v0.23.6` en instalación funcional.
- Diseñar UI ZAUR multiplataforma para chat, modelo, sesiones, integraciones, permisos, cron, respaldos, logs y estado sin terminal rutinaria.
- Backend/puente mínimo solo si el gateway carece de controles de permiso necesarios; nunca duplicar loop de agente.
- Frontend, backend, gateway administrativo y Ollama enlazados solo a loopback o sockets Unix. Sin acceso LAN/remoto, túnel, proxy inverso externo ni Tailscale; conexiones salientes de conectores autorizados con destinos acotados.
- Autenticación local y autorización server-side; pruebas para CSRF, XSS, SSRF, DNS rebinding, Host/Origin hostiles y procesos/páginas locales no autorizados.
- Comprobación de listeners IPv4/IPv6 y prueba desde un segundo dispositivo de que panel y Ollama no son alcanzables. Autenticación y permisos de canales de mensajería independientes de la web.
- La Webapp upstream sigue desactivada hasta que sus capacidades de terminal/host-file se retiren o aíslen en backend.

## Fase 4 — Canales de comunicación

Evaluar Telegram y Slack primero por allowlist, permiso mínimo y control de operador. Habilitar canal solo con pruebas de identidad/no autorización y tras bloquear los comandos de autonomía del gateway. Teams depende de requisitos de organización; WhatsApp solo con API oficial/condiciones/coste compatible; iMessage depende de un Mac puente continuo. No Siri.

## Fase 5 — Correo electrónico

Gmail/Outlook lectura, scopes OAuth mínimos, búsqueda y resúmenes. Adjuntos PDF/Word/imagen con tamaño/tipo permitidos, extractor local y límites de memoria. Pruebas sintéticas contra prompt injection y no-escritura, sin cuentas reales hasta cerrar riesgos.

## Fase 6 — Calendarios y automatizaciones

Outlook/Apple Calendar lectura y detección determinista de fechas/conflictos/tiempo libre. Crear o modificar eventos Apple tras confirmación concreta. Reutilizar el scheduler cron de Hermes solo para jobs configurados por el operador mediante operaciones y plantillas limitadas. Añadir resúmenes configurables por hora, zona, días, frecuencia, canal, fuentes y detalle; el modelo no puede crear jobs ni scripts arbitrarios.

## Fase 7 — Investigación e integraciones

- Navegación web y extracción separadas de conectores que manejan datos personales; dominios/rutas y salida de red acotados.
- Investigación académica/mercado y cambios/precios con fuentes citadas y timestamps.
- Documentos y archivos solo en raíces explícitamente autorizadas.
- GitHub PR/checks read-only; sin revisar código, commits, branches o merges.
- Plataformas educativas por API/mecanismo permitido; Home Assistant scopes/dispositivos permitidos y autorización por efecto.

## Fase 8 — Modelos y rendimiento

Medir en mini-PC AMD64: RAM/CPU/temperatura, latencia, throughput, carga bajo demanda, descarga de memoria, contexto, concurrencia, extracción de documentos y navegador. Elegir modelo/quant solo tras prueba real. Completar update/backup/restore/desinstalación macOS, instalación Mint limpia, inventario licencias y SBOM.

## Fase 9 — Auditoría integral de seguridad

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
- Auditoría de privacidad: no hay datos, prompts, adjuntos, credenciales ni metadatos sensibles en logs, telemetría, CI, reportes o artefactos; probar ausencia de fuga.

### Criterio de aceptación

No quedan hallazgos críticos/altos abiertos sin mitigación aceptada; cada límite de seguridad tiene una prueba ejecutada y evidencia revisable; restore, rollback y recovery pasan; el acceso al panel desde otro dispositivo falla en IPv4 e IPv6; y no se conectan cuentas reales hasta cerrar y revisar esta fase y la Fase 10.

## Fase 10 — Validación 24/7

**Estado:** pendiente; bloqueante antes de producción y publicación estable.

**Criterio de aceptación:** completar una prueba continua de al menos 72 horas en el hardware y sistema operativo de producción, con cargas representativas, reinicios, Ollama no disponible, errores de red, agotamiento de disco/recursos, recuperación automática/manual y comprobaciones de privacidad. Deben conservarse métricas, logs redactados, eventos de reinicio y pruebas negativas. No sustituir por CI o Docker.

## Fase 11 — Publicación

**Estado:** pendiente; no iniciar hasta superar las fases obligatorias previas.

**Criterio de aceptación:** revisar licencia y atribuciones de cada componente redistribuido, SBOM exacto, procedencia verificable de fuentes y artefactos, build reproducible y firmado, instaladores/actualización/rollback, documentación y avisos, matriz de compatibilidad real y revisión final de seguridad. Publicar solo tras aprobación explícita del usuario; no está autorizada ninguna publicación en esta ejecución.
