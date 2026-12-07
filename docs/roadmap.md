# Roadmap y criterios de aceptación

## Fase 0 — Arquitectura y planificación

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación de Hermes

**Estado:** parcial. El 7 de diciembre el tag/commit/tree y blobs Git oficiales se cotejaron contra una extracción limpia: 28.327 archivos upstream, 74 exclusiones deliberadas, 58 deltas locales (9 adiciones, 49 modificaciones), 44 EOL normalizados y 28.336 archivos verificados sin diferencias inesperadas de rutas/contenido/modos; tamaño verificado actual 277.048.108 bytes. La copia limpia de `git archive HEAD` instaló Hermes en macOS ARM64 sin volver a clonar Hermes. Sigue abierta la revisión de licencias/SBOM/vulnerabilidades; el tag no tiene firma verificable.

| Criterio | Estado |
| --- | --- |
| Fuente Hermes, pin y delta ZAUR identificados | Pasado para correspondencia del contenido: tag `v0.23.6` objeto `da946250c0b2007b2a0b04efe51815849fa63ed3` → commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141` → tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`; 9 adiciones, 49 modificaciones, dos exclusiones deliberadas. Autenticidad criptográfica pendiente: `git verify-tag` devolvió `error: no signature found`. |
| Rutas, modos, contenido, EOL, ignored files y árbol limpio | Pasado en archive limpio: 28.327 upstream + 58 deltas = 28.336 archivos / 277.048.108 bytes verificados; 44 EOL normalizados; cero divergencias inesperadas; 5 rutas previamente ignoradas están rastreadas y coinciden con blobs oficiales; 0 gitlinks/symlinks/LFS en las extracciones. Symlinks de `.venv` del checkout se preservaron y no son parte del archive. |
| Instalación sin clone/submodules y sin construir UI | Pasado experimentalmente desde `git archive HEAD`: instaló payload filtrado de `engine/` y launchers; no necesitó repositorio Hermes remoto ni construyó Web/Desktop/Website. Instalación desde checkout vivo falla con exit 4 ante symlinks ignorados; la instalación limpia no es offline (descarga bootstraps y dependencias fijadas). Instalador no hace autostart. |
| CI/CD, pins y layout | Pasado localmente: validador de política actualizado a la SHA oficial de QEMU v4.4.0, acción fijada por SHA completo; `actionlint` 1.7.12 temporal se verificó por checksum y pasó; workflow YAML/policy y `engine/.github/` ausente comprobados. ShellCheck no disponible en este Mac y GitHub Actions hosted no se ejecutó. |
| Tests, build/runtime, compatibilidad | Pasado en este árbol: suite raíz 115/115, Hermes 138/138, telemetría 116/116; el build/smoke ARM64 de 1B pasó con runtime Dockerfiles/Compose/scripts/tests comparables al árbol actual. La discrepancia de commits se documenta más abajo. El registro de build no contiene tree hash del artefacto. Python hosted 3.13, AMD64 físico, Linux nativo y CI hosted siguen pendientes. |
| Dependencias, licencias, plugins, skills y recursos | Parcial: los lockfiles se inventariaron en SBOM SPDX; OSV-Scanner encontró alertas que requieren triage y la clasificación local resolvió algunos paquetes/assets, pero siguen licencias `NOASSERTION` y componentes opcionales con licencias/avisos incompletos. No eliminar fuentes UI que se quieren evaluar en Fase 3. SBOM exacto de runtime/distribución pendiente. |
| Instalación/operación Linux y confinamiento | Pendiente de Fase 2; no se validó Mint/Ubuntu, systemd/AppArmor, actualización/rollback ni confinamiento de host. No conectar cuentas reales. |

La medición de staging se obtuvo de una fuente limpia derivada del árbol Git y del manifiesto de deltas, sin el entorno virtual ni cachés ignorados del checkout. El payload seleccionado contiene 11.588 archivos y 97.874.220 bytes de contenido fuente; el árbol staged ocupa 99.557.527 bytes en 11.590 archivos físicos al incluir `zaur-runtime-payload.json` (1.683.078 bytes) y `.zaur-vendor.json` (229 bytes). La verificación actual del árbol completo contiene 28.336 archivos y 277.048.108 bytes; `styles.css` de Desktop queda fuera del payload, así que las cifras de staging siguen vigentes. Estas cifras describen archivos seleccionados, no el tamaño de imagen o dependencias instaladas. El manifiesto del runtime construido en esta revisión registra 11.594 archivos. Se conserva el extra Python `all`; su poda queda pendiente de imports dinámicos y regresiones.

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

**Estado:** en curso; no se declara completada. El 7 de diciembre de 2026 una instalación experimental desde un `git archive` limpio pasó en macOS Apple Silicon y un gateway Hermes bajo el perfil `locked-v1` completó conversaciones reales por el cliente RPC temporal de ZAUR hacia Ollama local. Se conservaron los fallos cerrados de operación sin un confinador persistente: el CLI administrativo rechaza `start`/`restart` y el instalador rechaza `--enable-launchd`.

| Criterio | Estado y evidencia de esta ejecución |
| --- | --- |
| 1. Instalación experimental y arranque reproducible | Parcial: `./install.sh` desde `git archive HEAD` instaló el árbol `engine/` y dependencias fijadas sin clonar Hermes; el gateway experimental arrancó manualmente bajo Seatbelt con HOME/estado sintéticos. No existe todavía un launcher de arranque confinado repetible; `start`/`restart` se deniegan con exit 65. |
| 2–3. Conexión de ZAUR con Ollama y uso efectivo del modelo | Pasado: cliente ZAUR → WebSocket gateway Hermes → proveedor `custom` → `http://127.0.0.1:11434/v1` → `qwen3.5:4b`; respuestas registran el modelo/provider efectivo y `fallback_model=null`. |
| 4. Conversaciones reales de varios turnos | Pasado: conversación sintética en español e inglés, instrucciones exactas y cuatro turnos en una misma sesión con inferencia del modelo. |
| 5. Contexto, persistencia y sesiones independientes | Pasado con límite: el transcript se reanudó tras reiniciar el gateway y se recuperó `PLUM-CEDAR-872`; otra conversación aislada no expuso ese marcador. Un primer intento distinto no recordó su dato, así que la recuperación semántica del modelo no es determinista. |
| 6. Respuestas estructuradas | Parcial: el modelo devolvió JSON válido en una prueba y JSON dentro de fences en otra; el cliente transmite texto y aún no valida un esquema estructurado en servidor. |
| 7. Herramientas autorizadas y memoria | Pendiente: `tools.show` efectivo devolvió cero schemas; no se habilitó ninguna herramienta, y la memoria larga está desactivada. No se amplió el runtime para probar llamadas. |
| 8–9. Sin fallback cloud y controles 1B durante inferencia | Parcial: proceso server Ollama iniciado con `OLLAMA_NO_CLOUD=1`, log `cloud disabled`, listener IPv4 `127.0.0.1:11434`, sin listener IPv6; config Hermes `custom` + fallback vacío; health runtime `tools=0 mcp=0 yolo=false`; plugin allowlist vacía, cron/MCP apagados. Seatbelt denegó socket externo con `EPERM`. El 0 imports de 55 plugins corresponde a una inspección separada de la imagen Docker en 1B, no se midieron imports durante esta sesión host-local; loopback general permitido por Seatbelt no es egress de producción ni prueba desde segundo dispositivo. |
| 10. Recuperación ante errores | Parcial: timeout real pidió cancelar la admisión y la sesión pudo reanudarse; con Ollama detenido hubo reintentos locales, sin fallback, y el límite de cliente canceló tras 30 s. Reinicio del gateway, dos peticiones simultáneas y cola de Ollama también se probaron. Falta validar respuesta final legible ante modelo ausente, contexto excesivo, JSON inválido, cancelación confirmada en todos los estados y todos los ciclos de recuperación. |
| 11. Mediciones reales de rendimiento | Parcial: tres repeticiones por contexto 4096/8192, una fría y dos calientes; los resultados y límites están en [testing-and-ci.md](testing-and-ci.md). Muestra corta, solo M5/Metal/MLX, no es baseline de producción. |
| 12. Regresiones | Pasado en el árbol actual: suite raíz 115/115, cliente ZAUR 30/30, regresiones canónicas Hermes 138/138, telemetría 116/116; detalle y comandos en [testing-and-ci.md](testing-and-ci.md). |
| 13. Comandos de operación | Parcial: `ollama-check`, `health`, `chat`, `logs` y `status` están documentados; `start` y `restart` fallan cerrados por falta de confinamiento macOS. El stop del gateway experimental se realizó mediante señal ordenada al proceso de prueba, no como comando administrativo estable. |
| 14. Roadmap | Actualizado con el estado y evidencias reales; 1C sigue abierta. |

No se descargaron modelos; el único modelo de inferencia fue `qwen3.5:4b`. El modelo se detuvo mediante `ollama stop` después de las mediciones. La secuencia de cierre y los comandos reproducibles aparecen en [testing-and-ci.md](testing-and-ci.md). No se inicia la Fase 2.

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
